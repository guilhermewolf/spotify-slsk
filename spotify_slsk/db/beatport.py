"""Beatport metadata cache (schema v10), keyed by Spotify track id.

One row per Beatport track that matched the Spotify track (several mixes
can: Original and Extended). A row with beatport_id 0 is a negative cache
entry: searched, nothing matched (metadata.beatport decides when it expires).
"""
from __future__ import annotations

import logging
import sqlite3
import time
from typing import Any

_COLUMNS = (
    "beatport_id", "mix_name", "length_ms", "bpm", "key", "genre", "label",
    "isrc", "catalog_number",
)


def get_beatport(conn: sqlite3.Connection, spotify_id: str) -> list[dict[str, Any]]:
    """Cached rows for a track (the miss marker included); [] = never looked up."""
    try:
        rows = conn.execute(
            f"SELECT {', '.join(_COLUMNS)}, fetched_at FROM beatport_tracks "
            "WHERE spotify_id = ? ORDER BY beatport_id",
            (spotify_id,),
        ).fetchall()
    except sqlite3.Error as e:
        logging.error(f"Could not read Beatport cache for {spotify_id}: {e}")
        return []
    return [dict(zip((*_COLUMNS, "fetched_at"), r, strict=True)) for r in rows]


def save_beatport(
    conn: sqlite3.Connection, spotify_id: str, tracks: list[dict[str, Any]]
) -> None:
    """Replace a track's cache with `tracks` ([] stores a miss marker)."""
    now = time.time()
    rows = tracks or [{"beatport_id": 0}]
    try:
        with conn:
            conn.execute("DELETE FROM beatport_tracks WHERE spotify_id = ?", (spotify_id,))
            conn.executemany(
                f"INSERT OR REPLACE INTO beatport_tracks (spotify_id, {', '.join(_COLUMNS)}, "
                f"fetched_at) VALUES (?, {', '.join('?' * len(_COLUMNS))}, ?)",
                [(spotify_id, *(t.get(c) for c in _COLUMNS), now) for t in rows],
            )
    except sqlite3.Error as e:
        logging.error(f"Could not save Beatport cache for {spotify_id}: {e}")
