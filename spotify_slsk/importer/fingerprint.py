"""Audio-fingerprint identity check via AcoustID.

Chromaprint's `fpcalc` fingerprints the file, AcoustID's lookup names the
recordings that fingerprint belongs to, and `judge` compares them with the
track we asked for. Modelled on SoulSync's core/matching/audio_verification.py
(MIT), with this repo's normalisation helpers.

Fail open: a missing fpcalc, no API key, a network error, a rate limit, an
unknown fingerprint or a weak result all give "unknown", which never rejects.
Only a confident "mismatch" does. The API key goes in the POST body only and
is never logged; errors log the exception type, not its text.
"""
from __future__ import annotations

import difflib
import json
import logging
import subprocess
import threading
import time
from typing import Any

import requests

from .. import __version__, config
from ..matching.normalize import (
    BRACKETS_RE,
    FEAT_RE,
    credited_names,
    expected_title_tokens,
    fold,
    version_keywords,
)

MATCH, MISMATCH, UNKNOWN = "match", "mismatch", "unknown"
# Bump when `judge` changes: the scan re-fingerprints verdicts from older rules.
RULES_VERSION = 1

API_URL = "https://api.acoustid.org/v2/lookup"
USER_AGENT = f"spotify-slsk/{__version__} (+https://github.com/guilhermewolf/spotify-slsk)"
HTTP_TIMEOUT = 15
FPCALC_TIMEOUT = 60
MIN_INTERVAL = 1 / 3  # AcoustID allows 3 requests per second per application

MIN_SCORE = 0.80        # weaker AcoustID results give no verdict
TITLE_MATCH = 0.70
ARTIST_MATCH = 0.60
ARTIST_MISMATCH = 0.30

# ponytail: one process-wide lock; per-key buckets if several keys ever exist.
_rate_lock = threading.Lock()
_last_request = 0.0
_warned: set[str] = set()


def enabled() -> bool:
    return bool(config.ACOUSTID_ENABLED and config.ACOUSTID_API_KEY)


def _warn_once(key: str, message: str) -> None:
    if key not in _warned:
        _warned.add(key)
        logging.warning(message)


def fingerprint(path: str) -> tuple[str, float] | None:
    """(fingerprint, duration seconds) from `fpcalc -json`, or None."""
    try:
        proc = subprocess.run(
            ["fpcalc", "-json", path], capture_output=True, timeout=FPCALC_TIMEOUT, check=False,
        )
    except FileNotFoundError:
        _warn_once("fpcalc", "fpcalc (chromaprint) is not installed: fingerprint checks give no verdict")
        return None
    except (OSError, subprocess.SubprocessError) as e:
        logging.warning(f"fpcalc failed on {path}: {type(e).__name__}")
        return None
    if proc.returncode != 0:
        logging.info(f"fpcalc could not fingerprint {path} (exit {proc.returncode})")
        return None
    try:
        data = json.loads(proc.stdout)
        return str(data["fingerprint"]), float(data["duration"])
    except (ValueError, KeyError, TypeError):
        return None


def lookup(fp: str, duration: float) -> tuple[list[dict[str, Any]] | None, str]:
    """Ask AcoustID who `fp` is. Returns (recordings, status); recordings is
    None on any failure. Each recording: score, title, artist, length, mbid."""
    global _last_request
    with _rate_lock:
        wait = _last_request + MIN_INTERVAL - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last_request = time.monotonic()
        try:
            resp = requests.post(
                API_URL,
                data={
                    "client": config.ACOUSTID_API_KEY, "duration": int(duration),
                    "fingerprint": fp, "meta": "recordings", "format": "json",
                },
                headers={"User-Agent": USER_AGENT},
                timeout=HTTP_TIMEOUT,
                allow_redirects=False,
            )
            body = resp.json()
        except (requests.RequestException, ValueError) as e:
            logging.warning(f"AcoustID lookup failed: {type(e).__name__}")
            return None, f"lookup failed ({type(e).__name__})"
    if not isinstance(body, dict) or body.get("status") != "ok":
        err = body.get("error") if isinstance(body, dict) else None
        code = err.get("code") if isinstance(err, dict) else None
        if code == 4:
            _warn_once("key", "AcoustID rejected ACOUSTID_API_KEY (invalid application key)")
            return None, "invalid API key"
        if code == 14:
            logging.warning("AcoustID rate limit hit")
            return None, "rate limited"
        logging.warning(f"AcoustID lookup error (HTTP {resp.status_code}, code {code})")
        return None, f"lookup error (code {code})"
    recordings = []
    try:
        for result in body.get("results") or []:
            score = float(result.get("score") or 0)
            for rec in result.get("recordings") or []:
                if not isinstance(rec, dict):
                    continue
                recordings.append({
                    "score": score,
                    "title": str(rec.get("title") or ""),
                    "artist": ", ".join(str(a.get("name") or "") for a in rec.get("artists") or []),
                    "length": rec.get("duration"),
                    "mbid": rec.get("id"),
                })
    except (AttributeError, TypeError, ValueError) as e:
        logging.warning(f"AcoustID response malformed: {type(e).__name__}")
        return None, "bad response"
    return recordings, "ok"


def _core(title: str) -> str:
    """Folded title without feat. credits, brackets or a " - Suffix"."""
    t = BRACKETS_RE.sub(" ", FEAT_RE.sub(" ", title or ""))
    return fold(t.split(" - ")[0])


def _sim(a: str, b: str) -> float:
    return difflib.SequenceMatcher(a=a, b=b).ratio() if a and b else 0.0


def _title_sim(expected: str, found: str) -> float:
    return max(_sim(fold(expected), fold(found)), _sim(_core(expected), _core(found)))


def _artist_sim(expected: str, found: str) -> float:
    return max(
        (_sim(a, b) for a in credited_names(expected) for b in credited_names(found)),
        default=0.0,
    )


def _latin(*texts: str) -> bool:
    """Every text folds to ASCII. A CJK/Cyrillic name and its romanisation
    share no letters, so dissimilarity there is no evidence."""
    return all(fold(t).isascii() for t in texts)


def _classify(rec: dict[str, Any], title: str, artists: str) -> str:
    t = _title_sim(title, rec["title"])
    a = _artist_sim(artists, rec["artist"])
    expected_kw = version_keywords(title, artists)
    found_kw = version_keywords(rec["title"], artists)
    # A version the expected title lacks (a remix of the original) rejects.
    # The reverse proves nothing: MusicBrainz keeps "live", "2019 Mix" etc.
    # in the disambiguation, not the title, so the right recording reads plain.
    if t >= TITLE_MATCH and found_kw - expected_kw:
        return MISMATCH
    if t >= TITLE_MATCH and a >= ARTIST_MATCH:
        return UNKNOWN if expected_kw - found_kw else MATCH
    if not _latin(title, artists, rec["title"], rec["artist"]):
        return UNKNOWN
    if t >= TITLE_MATCH and a < ARTIST_MISMATCH and rec["artist"]:
        return MISMATCH
    # No title word in common (difflib alone scores unrelated titles ~0.5).
    if t < TITLE_MATCH and not expected_title_tokens(title) & expected_title_tokens(rec["title"]):
        return MISMATCH
    return UNKNOWN


def _length_contradicts(rec: dict[str, Any], file_length: float | None) -> bool:
    length = rec.get("length")
    if not length or not file_length:
        return False
    return abs(length - file_length) > max(60.0, 0.35 * file_length)


def _evidence(verdict: str, rec: dict[str, Any] | None, reason: str) -> dict[str, Any]:
    ev: dict[str, Any] = {"verdict": verdict, "reason": reason}
    if rec:
        ev.update(title=rec["title"], artist=rec["artist"], score=round(rec["score"], 2), mbid=rec["mbid"])
    return ev


def judge(
    recordings: list[dict[str, Any]], title: str, artists: str, file_length: float | None,
) -> tuple[str, dict[str, Any]]:
    """Verdict for AcoustID's recordings against the expected track.
    Any matching recording -> match. Otherwise any confident mismatch ->
    mismatch, unless every mismatching recording's length contradicts the
    file's (a fingerprint collision) -> unknown."""
    confident = [r for r in recordings if r["score"] >= MIN_SCORE and r["title"]]
    if not confident:
        best = max(recordings, key=lambda r: r["score"], default=None)
        return UNKNOWN, _evidence(UNKNOWN, best, "no confident fingerprint result")
    confident.sort(key=lambda r: -r["score"])
    verdicts = [(r, _classify(r, title, artists)) for r in confident]
    for rec, v in verdicts:
        if v == MATCH:
            return MATCH, _evidence(MATCH, rec, "fingerprint matches")
    mismatches = [r for r, v in verdicts if v == MISMATCH]
    if not mismatches:
        return UNKNOWN, _evidence(UNKNOWN, confident[0], "inconclusive")
    if all(_length_contradicts(r, file_length) for r in mismatches):
        return UNKNOWN, _evidence(UNKNOWN, mismatches[0], "length contradicts the fingerprint")
    return MISMATCH, _evidence(MISMATCH, mismatches[0], "fingerprint is another recording")


def verify(path: str, title: str, artists: str) -> tuple[str, dict[str, Any]]:
    """Fingerprint `path` and judge it against the expected track. Never
    raises. evidence["error"] marks an infrastructure failure (retry later);
    evidence["rules"] is the RULES_VERSION that judged it."""
    verdict, ev = _verify(path, title, artists)
    ev["rules"] = RULES_VERSION
    return verdict, ev


def _verify(path: str, title: str, artists: str) -> tuple[str, dict[str, Any]]:
    if not enabled():
        return UNKNOWN, {"verdict": UNKNOWN, "reason": "disabled", "error": True}
    fp = fingerprint(path)
    if fp is None:
        return UNKNOWN, {"verdict": UNKNOWN, "reason": "no fingerprint", "error": True}
    recordings, status = lookup(*fp)
    if recordings is None:
        return UNKNOWN, {"verdict": UNKNOWN, "reason": status, "error": True}
    return judge(recordings, title, artists, fp[1])


def describe(evidence: dict[str, Any]) -> str:
    """The rejection reason for a mismatch."""
    return f"fingerprint: is '{evidence.get('title')}' by '{evidence.get('artist')}'"
