"""Startup reconciliation: match files already on disk to DB rows.

Non-destructive by design: it only ever *records* a path for a row; it
never moves or deletes a file. A row only gets a file whose name passes the
strict candidate rules and whose length matches Spotify's
(health.identity_problem), and never one another row already points at: the
old fuzzy matcher here pointed "I Need", "I Hear You" and "I M You" at the
one "I Need You" file, with no history to show for it.
"""
from __future__ import annotations

import logging
import os
import sqlite3

from mutagen import File as MutagenFile

from .. import config
from ..db import update_download_status
from ..importer.tags import audio_length_seconds
from ..matching.normalize import expected_title_tokens, fold, strip_web_noise
from ..matching.tracks import _looks_like_match
from ..runtime_state import touch_heartbeat
from .health import identity_problem


def startup_check(conn: sqlite3.Connection, table_name: str) -> None:
    """
    Smart, scoped startup reconciliation for ONE playlist table (table_name).
    """

    playlists_root = os.getenv("SLSKD_PLAYLISTS_DIR", "/playlists")
    playlist_dir = os.path.join(playlists_root, table_name)

    # Use preferred formats from ENV (e.g., "flac,mp3")
    PREFERRED_FORMATS = os.getenv("SLSKD_PREFERRED_FORMATS", "mp3,flac,aiff,wav,m4a,ogg")
    AUDIO_EXTS = tuple(config.normalize_ext_list(PREFERRED_FORMATS))

    if not os.path.isdir(playlist_dir):
        logging.info(f"[startup] Skipping {table_name}: no folder at {playlist_dir}")
        # Extra hint if path missing
        try:
            parent = os.path.dirname(playlist_dir)
            if os.path.isdir(parent):
                logging.info(f"[startup] Parent exists, contents of {parent}: {os.listdir(parent)}")
            else:
                logging.info(f"[startup] Parent does not exist either: {parent}")
        except Exception as e:
            logging.debug(f"[startup] Could not list parent: {e}")
        return

    logging.info(f"[startup] Building local index for {table_name} in {playlist_dir} (exts={AUDIO_EXTS})")
    file_index = _index_playlist_files(playlist_dir, AUDIO_EXTS)

    # NEW: visibility into what we actually found
    try:
        indexed_count = len(file_index)
        logging.info(f"[startup] Indexed {indexed_count} audio file(s) under {playlist_dir}")

        if indexed_count == 0:
            # Dump raw directory listing once (non-recursive) to catch mount or filter issues
            try:
                top_level = os.listdir(playlist_dir)
                logging.info(f"[startup] Directory is accessible but no matching files were indexed. "
                             f"Top-level entries in {playlist_dir}: {top_level}")
                # Show a few recursive entries as a hint
                sample = []
                for r, _, files in os.walk(playlist_dir):
                    for f in files:
                        sample.append(os.path.join(r, f))
                        if len(sample) >= 10:
                            break
                    if len(sample) >= 10:
                        break
                logging.info(f"[startup] Sample of discovered files (unfiltered): {sample}")
                logging.info(f"[startup] If you see your .mp3 files above but index is 0, check SLSKD_PREFERRED_FORMATS={PREFERRED_FORMATS}")
            except Exception as e:
                logging.info(f"[startup] Could not list contents of {playlist_dir}: {e}")
    except Exception as e:
        logging.debug(f"[startup] Could not compute index diagnostics: {e}")

    # Read DB rows: (id, name, artists, album, path, downloaded, duration_ms)
    cursor = conn.cursor()
    try:
        cursor.execute(
            f'SELECT id, name, artists, album, path, downloaded, duration_ms FROM "{table_name}"'
        )
        rows = cursor.fetchall()
    except Exception as e:
        logging.exception(f"[startup] Failed to fetch rows for {table_name}: {e}")
        return

    verified = 0
    updated = 0
    missing = 0
    # A file belongs to at most one row of this playlist.
    claimed = {row[4] for row in rows if row[4]}

    for row in rows:
        # A big playlist takes minutes here, longer than HEARTBEAT_STALE_SECONDS
        # summed over all playlists: without this the healthcheck restarted the
        # container mid-reconcile, forever, and no cycle ever ran.
        touch_heartbeat()
        # tuple indices aligned with the SELECT above
        track_id = row[0]
        track_name = row[1] or ""
        track_artist = row[2] or ""
        # album = row[3]  # not needed for matching here
        file_path = (row[4] or "").strip() if row[4] else ""
        # downloaded = row[5]  # informational

        # 1) If we have a stored path, verify it and do nothing if correct
        if file_path:
            if os.path.isfile(file_path) and _file_matches_track(file_path, track_name, track_artist):
                verified += 1
                continue  # NO DB write when already correct
            # else: either file missing or mismatch -> try to re-locate below

        logging.debug(f"[startup] Trying to reconcile DB row: id={track_id} name='{track_name}' artist='{track_artist}'")
        # 2) Try to find a local match for this track
        match_path = _strict_local_match(file_index, claimed, track_name, track_artist, row[6])
        if match_path:
            claimed.add(match_path)
            logging.info(f"[startup] Reconciled locally: [{track_artist}] {track_name} -> {match_path}")
            try:
                # Your signature: update_download_status(conn, track_id, table_name, success=False, file_path=None)
                update_download_status(conn, track_id, table_name, success=True, file_path=match_path)
                updated += 1
                logging.info(f"[startup] Reconciled locally: [{track_artist}] {track_name} -> {match_path}")
            except Exception as e:
                logging.exception(f"[startup] Failed to update DB for track {track_id} in {table_name}: {e}")
        else:
            logging.debug(f"[startup] No local match found for: [{track_artist}] {track_name}")
            missing += 1  # leave for normal download flow later

    logging.info(f"[startup] {table_name}: verified(no-op)={verified}, updated(from local)={updated}, still-missing={missing}")


def _read_audio_tags_safe(path: str):
    """Return (title, artist) using mutagen; fall back to filename for title."""
    title = ""
    artist = ""
    try:
        mf = MutagenFile(path, easy=True)
        if mf is not None:
            t = mf.get("title", [])
            a = mf.get("artist", [])
            title = t[0] if t else ""
            artist = a[0] if a else ""
    except Exception as e:
        logging.debug(f"Could not read tags from {path}: {e}")
    if not title:
        title = os.path.splitext(os.path.basename(path))[0]
    return title, artist

def _index_playlist_files(playlist_dir: str, audio_exts: tuple):
    """Audio files under playlist_dir with their basename words, for a cheap
    pre-filter before the strict check (which reads the audio header)."""
    index = []
    for root, _, files in os.walk(playlist_dir):
        for f in files:
            if not f.lower().endswith(audio_exts):
                continue
            stem = os.path.splitext(f)[0]
            index.append({
                "path": os.path.join(root, f),
                "words": set(fold(strip_web_noise(stem)).split()),
            })
    return index


def _strict_local_match(file_index, claimed, track_name, track_artist, duration_ms):
    """First unclaimed file that is this track by name and length, or None."""
    wanted = expected_title_tokens(track_name)
    for item in file_index:
        if item["path"] in claimed or not wanted <= item["words"]:
            continue  # filename_match needs every title word in the name
        if "length" not in item:
            item["length"] = audio_length_seconds(item["path"])
        problem = identity_problem(
            item["path"], track_name, track_artist, duration_ms, length=item["length"]
        )
        if problem is None:
            return item["path"]
        logging.debug(f"[startup] {item['path']} is not '{track_name}': {problem}")
    return None


def _file_matches_track(file_path: str, track_name: str, track_artist: str) -> bool:
    """Validate that an existing DB path still corresponds to the intended track."""
    title, artist = _read_audio_tags_safe(file_path)
    stem = os.path.splitext(os.path.basename(file_path))[0]
    return _looks_like_match(track_name, track_artist, title, artist, stem)
