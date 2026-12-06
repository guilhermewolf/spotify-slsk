"""Getting a track: search slskd, grab, import - for a pending track, or to
replace an existing file with a better version (the upgrade pass).
"""
from __future__ import annotations

import logging
import os
import shutil
import sqlite3

from .. import config
from ..db import (
    add_tried_file,
    clear_tried_entries,
    find_downloaded_copies,
    get_file_check,
    get_track,
    record_history,
    set_track_quality,
    update_download_status,
)
from ..importer.audio_check import SUSPECT
from ..importer.process import process_downloaded_file
from ..matching.normalize import version_tier
from ..matching.quality import describe, effective_quality, quality_of_file
from ..models import Track
from ..slskd import transfers
from ..slskd.search import search_and_download
from ..utils import free_path
from .health import _inside, identity_problem, retire_replaced_file
from .naming import file_name


def link_existing_copy(track: Track, playlist_name: str, conn: sqlite3.Connection) -> bool:
    """Cross-playlist dedupe: when the same recording (Spotify id, else
    ISRC) is already downloaded in another playlist, put it in this
    playlist's folder per LINK_MODE instead of downloading it again.

    A hardlink is a second, independent name for the same data: quarantining,
    replacing, renaming or deleting one playlist's name leaves the other's
    intact. It falls back to a copy across filesystems (EXDEV) or where
    links are unsupported. The new name follows FILE_NAME_TEMPLATE and never
    overwrites. Returns True when the row was marked downloaded."""
    mode = config.LINK_MODE
    if mode not in ("hardlink", "copy"):
        return False
    root = os.getenv("SLSKD_PLAYLISTS_DIR", "/playlists")
    for source_table, source in find_downloaded_copies(conn, track.id, track.isrc, playlist_name):
        src = source["path"]
        if not os.path.isfile(src) or not _inside(src, root):
            continue
        # The source row being "downloaded" proves nothing about its file:
        # older imports and reconciliation put wrong songs on rows, and a
        # link copied each one into every playlist with that track.
        problem = identity_problem(src, track.name, track.artist, track.duration_ms)
        if problem:
            logging.info(f"[link] Not linking {src} for '{track.name}': {problem}")
            continue
        row = get_track(conn, playlist_name, track.id) or {}
        dest_dir = os.path.join(root, playlist_name)
        try:
            os.makedirs(dest_dir, exist_ok=True)
            dest = free_path(
                dest_dir, file_name(config.FILE_NAME_TEMPLATE, row, os.path.basename(src), source["quality"])
            )
            used = mode
            if mode == "hardlink":
                try:
                    os.link(src, dest)
                except OSError as e:
                    logging.info(f"[link] Hardlink not possible ({e}); copying instead")
                    used = "copy"
            if used == "copy":
                shutil.copy2(src, dest)
        except OSError as e:
            logging.warning(f"[link] Could not {mode} {src} into {playlist_name}: {e}")
            continue
        update_download_status(conn, track.id, playlist_name, success=True, file_path=dest)
        set_track_quality(conn, playlist_name, track.id, source["quality"])
        record_history(
            conn, "linked", table_name=playlist_name, track_id=track.id,
            path=dest, source_path=src, source_table=source_table, mode=used,
            match="spotify id" if source["id"] == track.id else "isrc",
        )
        logging.info(f"[link] {track.name} already in {source_table}: {used} {src} -> {dest}")
        return True
    return False


def handle_track_download(track: Track, playlist_name: str, conn: sqlite3.Connection) -> bool:
    """Link an existing copy from another playlist (LINK_MODE), else search
    slskd (with query fall-through) and download the best match."""
    if link_existing_copy(track, playlist_name, conn):
        return True
    file_path = search_and_download(
        artist=track.artist,
        title=track.name,
        conn=conn,
        playlist_name=playlist_name,
        track_id=track.id,
        album=track.album,
        duration_ms=track.duration_ms,
    )

    if file_path:
        verified, _final_path = process_downloaded_file(
            file_path, playlist_name, conn, expected_track=track,
            source=transfers.last_download,
        )
        if verified:
            clear_tried_entries(conn, playlist_name, track.id)
            return True

    update_download_status(conn, track.id, playlist_name, success=False)
    return False


def _current_quality(
    conn: sqlite3.Connection, playlist_name: str, track_id: str, current_path: str | None
) -> str | None:
    """The row's recorded quality, read from the file (and stored) when the
    row predates schema v7 or was reconciled."""
    row = get_track(conn, playlist_name, track_id) or {}
    if row.get("quality"):
        return row["quality"]
    if not current_path or not os.path.isfile(current_path):
        return None
    quality = quality_of_file(current_path)
    set_track_quality(conn, playlist_name, track_id, quality)
    return quality


def try_upgrade_track(
    track: Track, playlist_name: str, conn: sqlite3.Connection, current_path: str | None
) -> bool:
    """Replace the file when slskd has something better:

    * a *strictly better* version tier (Extended Mix > Original Mix > other)
      at the same or a better profile quality - a version upgrade never
      lowers quality (unknown quality of a lossless file: lossless only);
    * with quality upgrades on, a file below the profile cutoff may also be
      replaced by the same version tier in a *strictly better* quality
      (the lossless verdict counts: a suspect FLAC ranks as MP3 320);
    * a file the lossless check called "suspect" (cliff in the MP3-320 band)
      may be replaced by any lossless copy of the same or a better version,
      whatever the profile's upgrade switch says (Tier 3 behaviour); its
      name goes to `_tried` so it is not grabbed again.

    The replaced file is moved to .quarantine/<table>/replaced/, never
    deleted, and only when the import landed on *this* track.

    Failure semantics differ from a fresh download: we never call
    update_download_status(success=False) here because the track is already
    downloaded — incrementing attempts would eventually suspend a row that
    has nothing wrong with it.
    """
    current_basename = os.path.basename(current_path) if current_path else ""
    current_tier = version_tier(current_basename)
    check = get_file_check(conn, playlist_name, track.id)
    verdict = check["audio_check"] if check and check["path"] == current_path else None
    suspect = verdict == SUSPECT
    quality = effective_quality(
        _current_quality(conn, playlist_name, track.id, current_path), verdict
    )
    profile = config.QUALITY_PROFILE
    below_cutoff = (
        not suspect and profile.upgrades_allowed
        and quality is not None and profile.below_cutoff(quality)
    )
    max_tier = current_tier
    if suspect:
        max_tier = current_tier + 1  # same version is fine, if truly lossless
        add_tried_file(conn, playlist_name, track.id, current_basename)
    elif current_tier == 0 and not below_cutoff:
        logging.info(
            f"[upgrade] '{track.name}' already at top tier (Extended Mix) and "
            f"meets the quality cutoff; skipping"
        )
        return False

    logging.info(
        f"[upgrade] Checking '{track.name}' by '{track.artist}' "
        f"(current tier={current_tier}, quality={describe(quality)}, "
        f"file={current_basename or '∅'}"
        f"{', suspect lossless' if suspect else ''}"
        f"{', below cutoff ' + describe(profile.cutoff) if below_cutoff else ''})"
    )

    new_file = search_and_download(
        artist=track.artist,
        title=track.name,
        conn=conn,
        playlist_name=playlist_name,
        track_id=track.id,
        album=track.album,
        max_version_tier=max_tier,
        duration_ms=track.duration_ms,
        # Never trade quality for a version: a better tier must be at the
        # same or a better profile quality. Unknown quality of a lossless
        # file -> lossless candidates only. A suspect file is compared by
        # lossless_only alone (it counts as MP3 320).
        lossless_only=suspect or (
            quality is None
            and os.path.splitext(current_basename)[1].lower() in config.LOSSLESS_EXTS
        ),
        better_quality_than=quality if below_cutoff else None,
        current_quality=None if suspect else quality,
    )
    if not new_file:
        logging.info(f"[upgrade] No better candidate for '{track.name}'")
        return False

    verified, final_path = process_downloaded_file(
        new_file, playlist_name, conn, expected_track=track,
        source=transfers.last_download,
    )
    if not verified or not final_path:
        return False

    # Retire the old file only if the import landed on *this* track (re-read
    # the row, like _process_manual_grabs) and it differs from the new one.
    # The import never overwrites: a winner sharing the old file's name
    # lands as "name (2).ext" and the old file is retired like any other.
    imported = get_track(conn, playlist_name, track.id) or {}
    if (
        imported.get("path") == final_path
        and current_path
        and os.path.isfile(current_path)
        and os.path.abspath(current_path) != os.path.abspath(final_path)
    ):
        retire_replaced_file(
            conn, playlist_name, track.id, current_path, "replaced by upgrade"
        )
    else:
        logging.info(f"[upgrade] Wrote upgraded file: {final_path}")

    record_history(
        conn, "upgraded", table_name=playlist_name, track_id=track.id,
        old_path=current_path, path=final_path,
        old_quality=describe(quality) if quality else None,
        quality=describe(imported.get("quality")) if imported.get("quality") else None,
    )
    clear_tried_entries(conn, playlist_name, track.id)
    return True
