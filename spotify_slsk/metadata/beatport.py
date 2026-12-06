"""Beatport as a second metadata source (modelled on SoulSync core/beatport, MIT).

There is no official API: a www.beatport.com search page embeds its results
in <script id="__NEXT_DATA__">, under props.pageProps.dehydratedState.queries,
picked by queryKey text ("search-tracks"), never by index.

A Beatport track counts for a Spotify row only on an equal ISRC, or the same
title words + every Spotify artist credited + the same version keywords.
Never a guess: no match means no Beatport data, and every use of it is
optional (unknown = today's behaviour).

Lookups run on the daemon thread only, at most once per track: matches are
cached for good in `beatport_tracks`, a miss for MISS_TTL. Cloudflare
(403/503), a timeout or an unparsable page is "unavailable": nothing is
cached and Beatport is left alone for UNAVAILABLE_BACKOFF. Never raises.

With FLARESOLVERR_URL set, a Cloudflare answer (403/503) is retried through
FlareSolverr (a headless browser that passes the challenge, ~10 s a search).
Its clearance cookie is not reused: Cloudflare ties it to the browser's TLS
fingerprint, and a plain GET carrying it was still refused (measured live).
"""
from __future__ import annotations

import json
import logging
import re
import sqlite3
import time
from typing import Any, TypedDict, cast

import requests

from .. import __version__, config, db
from ..importer.tags import Tags, normalize_isrc
from ..matching.normalize import (
    ARTIST_SPLIT_RE,
    BRACKETS_RE,
    FEAT_RE,
    credited_names,
    expected_title_tokens,
    version_mismatch,
    version_tier,
)
from ..slskd import client as slskd_client

SEARCH_URL = "https://www.beatport.com/search/tracks"
USER_AGENT = f"spotify-slsk/{__version__} (+https://github.com/guilhermewolf/spotify-slsk)"
TIMEOUT = 10  # not interruptible: keeps a SIGTERM mid-request inside the 15 s stop budget
MIN_INTERVAL = 2.0
MISS_TTL = 6 * 3600
UNAVAILABLE_BACKOFF = 1800
SOLVER_TIMEOUT = 60  # a challenge solve takes seconds; a SIGTERM mid-solve only loses that search

_NEXT_DATA_RE = re.compile(
    r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.DOTALL
)
_last_request = 0.0
_unavailable_until = 0.0


class BeatportTrack(TypedDict):
    beatport_id: int
    title: str
    mix_name: str
    artists: list[str]  # artists and remixers
    length_ms: int | None
    bpm: float | None
    key: str | None  # "G Minor"
    genre: str | None
    label: str | None
    isrc: str | None
    catalog_number: str | None


def _name(value: Any, key: str) -> str | None:
    if isinstance(value, list):
        value = value[0] if value else None
    if isinstance(value, dict):
        value = value.get(key)
    return str(value).strip() or None if value else None


def parse_track(raw: Any) -> BeatportTrack | None:
    """One search result, or None when it lacks an id or a title."""
    if not isinstance(raw, dict) or not raw.get("track_id") or not raw.get("track_name"):
        return None
    try:
        length = int(raw["length"]) if raw.get("length") else None
        bpm = float(raw["bpm"]) if raw.get("bpm") else None
    except (TypeError, ValueError):
        length = bpm = None
    return {
        "beatport_id": int(raw["track_id"]),
        "title": str(raw["track_name"]).strip(),
        "mix_name": str(raw.get("mix_name") or "").strip(),
        "artists": [
            str(a["artist_name"]) for a in raw.get("artists") or []
            if isinstance(a, dict) and a.get("artist_name")
        ],
        "length_ms": length,
        "bpm": bpm,
        "key": _name(raw.get("key_name"), ""),
        "genre": _name(raw.get("genre"), "genre_name"),
        "label": _name(raw.get("label"), "label_name"),
        "isrc": normalize_isrc(raw.get("isrc")),
        "catalog_number": _name(raw.get("catalog_number"), ""),
    }


def parse_search_page(html: str) -> list[BeatportTrack] | None:
    """Tracks of a search page; None when the page has no search query
    (blocked, or Beatport changed its markup)."""
    m = _NEXT_DATA_RE.search(html or "")
    try:
        queries = json.loads(m.group(1))["props"]["pageProps"]["dehydratedState"]["queries"] if m else None
    except (ValueError, KeyError, TypeError):
        queries = None
    for q in queries if isinstance(queries, list) else []:
        key = q.get("queryKey") if isinstance(q, dict) else None
        if not str(key[0] if isinstance(key, list) and key else key).startswith("search-tracks"):
            continue
        data = (q.get("state") or {}).get("data")
        results = data.get("data") if isinstance(data, dict) else None
        if isinstance(results, list):
            return [t for t in map(parse_track, results) if t]
    return None


def search_query(artists: str, title: str) -> str:
    """First artist + the title without bracketed parts, feat. credits or a
    " - Extended Mix" style suffix."""
    first = ARTIST_SPLIT_RE.split(artists or "")[0]
    core = re.split(r"\s+[-–—]\s+", BRACKETS_RE.sub(" ", FEAT_RE.sub(" ", title or "")))[0]
    return " ".join(f"{first} {core}".split())


def search(artists: str, title: str) -> list[BeatportTrack] | None:
    """Throttled search; None when Beatport is unavailable."""
    global _last_request, _unavailable_until
    now = time.monotonic()
    if now < _unavailable_until:
        return None
    if slskd_client.interruptible_sleep(max(0.0, _last_request + MIN_INTERVAL - now)) \
            or slskd_client.shutting_down():
        return None
    _last_request = time.monotonic()
    try:
        status, html = _fetch(SEARCH_URL, {"q": search_query(artists, title)})
        tracks = parse_search_page(html) if status == 200 else None
        why = f"HTTP {status}" if status != 200 else "no search results on the page"
    except Exception as e:
        tracks = None
        why = str(e) if str(e).startswith("FlareSolverr:") else type(e).__name__
    if tracks is None and not slskd_client.shutting_down():
        logging.warning(f"Beatport unavailable ({why}); not asking again for {UNAVAILABLE_BACKOFF // 60} min")
        _unavailable_until = time.monotonic() + UNAVAILABLE_BACKOFF
    return tracks


def _fetch(url: str, params: dict[str, str]) -> tuple[int, str]:
    """GET a Beatport page directly, then through FlareSolverr when
    Cloudflare refuses and FLARESOLVERR_URL is set."""
    resp = requests.get(
        url, params=params, headers={"User-Agent": USER_AGENT},
        timeout=TIMEOUT, allow_redirects=False,
    )
    solver = (config.FLARESOLVERR_URL or "").rstrip("/")
    if resp.status_code not in (403, 503) or not solver:
        return resp.status_code, resp.text
    full_url = requests.Request("GET", url, params=params).prepare().url
    solved = requests.post(
        f"{solver}/v1", timeout=SOLVER_TIMEOUT + 5,
        json={"cmd": "request.get", "url": full_url, "maxTimeout": SOLVER_TIMEOUT * 1000},
    ).json()
    solution = solved.get("solution") or {}
    if solved.get("status") != "ok" or not solution.get("response"):
        # Not "HTTP 403": the log must tell a failed solve from no solver.
        raise RuntimeError(f"FlareSolverr: {str(solved.get('message') or solved.get('status'))[:120]}")
    return int(solution.get("status") or 200), solution["response"]


def matches(track: BeatportTrack, row: dict[str, Any]) -> bool:
    """Is this Beatport track the Spotify row's recording (or a cut of it)?"""
    isrc = normalize_isrc(row.get("isrc"))
    if isrc and track["isrc"] == isrc:
        return True
    full = f"{track['title']} ({track['mix_name']})" if track["mix_name"] else track["title"]
    if expected_title_tokens(row.get("name")) != expected_title_tokens(full):
        return False
    # Whole credited names only: "Above" is not "Above & Beyond".
    credited = {(credited_names(a) or [""])[0] for a in track["artists"]}
    wanted = row.get("artist_list") or credited_names(row.get("artists"))[1:] or credited_names(row.get("artists"))
    if not wanted or not all((credited_names(a) or [""])[0] in credited for a in wanted):
        return False
    return not version_mismatch(row.get("name") or "", full, row.get("artists") or "")


def lookup(conn: sqlite3.Connection, table_name: str, track_id: str) -> list[dict[str, Any]]:
    """The Beatport tracks matching a Spotify row (cached; fetched at most
    once per track and MISS_TTL). [] = unknown. Daemon thread only."""
    if not config.BEATPORT_ENABLED:
        return []
    try:
        cached = db.get_beatport(conn, track_id)
        hits = [r for r in cached if r["beatport_id"]]
        if hits or (cached and time.time() - cached[0]["fetched_at"] < MISS_TTL):
            return hits
        row = db.get_track(conn, table_name, track_id)
        found = search(row["artists"], row["name"]) if row else None
        if row is None or found is None:
            return []
        matched = cast(list[dict[str, Any]], [t for t in found if matches(t, row)])
        logging.info(
            f"Beatport: {len(matched)} of {len(found)} results match "
            f"'{row['name']}' by '{row['artists']}'"
        )
        db.save_beatport(conn, track_id, matched)
        return matched
    except Exception as e:
        logging.warning(f"Beatport lookup failed for {track_id}: {type(e).__name__}")
        return []


def mix_tier(mix_name: str | None) -> int:
    """version_tier of a Beatport mix name ("Extended" = "Extended Mix")."""
    name = (mix_name or "").strip()
    return version_tier(f"{name} Mix" if name.lower() in ("extended", "original") else name)


def mix_lengths(rows: list[dict[str, Any]]) -> dict[int, list[float]]:
    """Known lengths in seconds per version tier (0 Extended, 1 Original)."""
    out: dict[int, list[float]] = {}
    for r in rows:
        if r.get("beatport_id") and r.get("length_ms"):
            out.setdefault(mix_tier(r.get("mix_name")), []).append(r["length_ms"] / 1000)
    return out


def _initial_key(key: str) -> str:
    """"G Minor" -> "Gm", "Eb Major" -> "Eb" (the ID3 TKEY / INITIALKEY form)."""
    note, _, scale = key.partition(" ")
    return note + ("m" if scale.lower().startswith("min") else "")


def file_tags(rows: list[dict[str, Any]], file_name: str, isrc: str | None) -> Tags:
    """BPM / key / genre / label / catalog number for a file: from the
    Beatport track with the file's ISRC, else the mix the file names, else
    any match - and only when those candidates agree on BPM and key. Genre,
    label and catalog number are written only where every candidate agrees
    (a compilation copy of the same mix carries another label)."""
    rows = [r for r in rows if r.get("beatport_id")]
    pick = (
        [r for r in rows if isrc and r.get("isrc") == isrc]
        or [r for r in rows if mix_tier(r.get("mix_name")) == version_tier(file_name)]
        or rows
    )
    if not pick or len({(r.get("bpm"), r.get("key")) for r in pick}) > 1:
        return {}
    r = pick[0]

    def agreed(key: str) -> str:
        found = {p.get(key) or "" for p in pick}
        return found.pop() if len(found) == 1 else ""

    values = {
        "bpm": str(round(r["bpm"])) if r.get("bpm") else "",
        "initial_key": _initial_key(r["key"]) if r.get("key") else "",
        "genre": agreed("genre"),
        "label": agreed("label"),
        "catalog_number": agreed("catalog_number"),
    }
    return {k: [v] for k, v in values.items() if v}
