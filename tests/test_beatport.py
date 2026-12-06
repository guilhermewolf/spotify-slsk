"""Beatport as a second metadata source (metadata.beatport).

The fixture is a real www.beatport.com search page ("Fisher Losing It",
fetched 2026-12) trimmed to four results, plus a decoy query placed before
the search query: results are picked by queryKey, never by index.
"""
from __future__ import annotations

import pathlib
import shutil
import time

import pytest

from spotify_slsk import config, db
from spotify_slsk.importer import process as importer_process
from spotify_slsk.importer import tags
from spotify_slsk.matching import candidates as matching_candidates
from spotify_slsk.metadata import beatport
from spotify_slsk.slskd import search as slskd_search

FIXTURES = pathlib.Path(__file__).parent / "fixtures"
PAGE = (FIXTURES / "beatport" / "search_tracks.html").read_text()
AUDIO = FIXTURES / "audio"

LOSING_IT = {
    "id": "sp1", "name": "Losing It", "artists": "FISHER", "artist_list": ["FISHER"],
    "isrc": None,
}


@pytest.fixture
def conn(tmp_path):
    c = db.create_connection(str(tmp_path / "t.db"))
    db.create_table(c, "pl_x")
    db.insert_track(c, "pl_x", ("sp1", "Losing It", "FISHER", "Losing It", 180_000, None))
    yield c
    c.close()


class _Resp:
    def __init__(self, status=200, text=PAGE):
        self.status_code, self.text = status, text


@pytest.fixture
def http(monkeypatch):
    """Beatport on, no throttle/backoff, requests.get recorded."""
    calls = []
    responses = []
    monkeypatch.setattr(config, "BEATPORT_ENABLED", True)
    monkeypatch.setattr(beatport, "MIN_INTERVAL", 0.0)
    monkeypatch.setattr(beatport, "_unavailable_until", 0.0)
    monkeypatch.setattr(config, "FLARESOLVERR_URL", "")

    def fake_get(url, **kw):
        calls.append((url, kw))
        return responses.pop(0) if responses else _Resp()

    monkeypatch.setattr(beatport.requests, "get", fake_get)
    return calls, responses


def _parsed():
    tracks = beatport.parse_search_page(PAGE)
    assert tracks is not None
    return {t["beatport_id"]: t for t in tracks}


class TestParse:
    def test_search_page(self):
        tracks = _parsed()
        assert sorted(tracks) == [9882082, 10766349, 16674122, 18667295]  # decoy skipped
        assert tracks[10766349] == {
            "beatport_id": 10766349, "title": "Losing It", "mix_name": "Extended",
            "artists": ["FISHER (OZ)"], "length_ms": 400509, "bpm": 125.0,
            "key": "G Major", "genre": "Tech House", "label": "Catch & Release",
            "isrc": "CA5KR1821203", "catalog_number": "CR001B",
        }
        assert tracks[18667295]["artists"] == ["Bob Marley & The Wailers", "FISHER (OZ)", "FISHER (OZ)"]

    def test_unusable_pages(self):
        assert beatport.parse_search_page("<html>Just a moment...</html>") is None
        assert beatport.parse_search_page(
            '<script id="__NEXT_DATA__" type="application/json">{"props": {}}</script>'
        ) is None
        assert beatport.parse_track({"track_name": "no id"}) is None

    def test_search_query(self):
        assert beatport.search_query("FISHER, Chris Lake", "Losing It - Radio Edit") == "FISHER Losing It"
        assert beatport.search_query("A & B", "Song (feat. C) [VIP]") == "A Song"


class TestMatches:
    def test_strict_identity(self):
        t = _parsed()
        assert beatport.matches(t[10766349], LOSING_IT)  # "(OZ)" dropped, Extended neutral
        assert beatport.matches(t[10766349], {**LOSING_IT, "name": "Losing It - Extended Mix"})
        assert not beatport.matches(t[9882082], LOSING_IT)  # another title
        # Every Spotify artist must be credited.
        assert not beatport.matches(t[10766349], {**LOSING_IT, "artist_list": ["FISHER", "Chris Lake"]})

    def test_wrong_mix_is_not_the_track(self):
        rework = _parsed()[18667295]  # Jamming (FISHER Rework)
        plain = {"id": "x", "name": "Jamming", "artists": "Bob Marley & The Wailers", "isrc": None}
        assert not beatport.matches(rework, plain)
        assert beatport.matches(rework, {
            **plain, "name": "Jamming - FISHER Rework",
            "artist_list": ["Bob Marley & The Wailers", "FISHER"],
        })

    def test_a_piece_of_a_duo_is_not_the_duo(self):
        # "Above" (or "Beyond") must not borrow Above & Beyond's track.
        duo = {**_parsed()[10766349], "artists": ["Above & Beyond"]}
        assert not beatport.matches(duo, {**LOSING_IT, "artists": "Above", "artist_list": ["Above"]})
        assert beatport.matches(duo, {**LOSING_IT, "artists": "Above & Beyond", "artist_list": ["Above & Beyond"]})

    def test_equal_isrc_is_enough(self):
        stop_it = _parsed()[9882082]
        assert beatport.matches(stop_it, {**LOSING_IT, "isrc": "GB-KQU-17-92956"})


class TestLookupCache:
    def test_hit_is_cached(self, conn, http):
        calls, _ = http
        rows = beatport.lookup(conn, "pl_x", "sp1")
        assert [r["beatport_id"] for r in rows] == [10766349]
        assert calls[0][1]["params"] == {"q": "FISHER Losing It"}
        assert calls[0][1]["timeout"] == beatport.TIMEOUT == 10
        assert calls[0][1]["headers"]["User-Agent"].startswith("spotify-slsk/")
        again = beatport.lookup(conn, "pl_x", "sp1")
        assert len(calls) == 1
        assert (again[0]["length_ms"], again[0]["key"]) == (400509, "G Major")

    def test_miss_is_cached_for_six_hours(self, conn, http):
        calls, _ = http
        db.insert_track(conn, "pl_x", ("sp2", "Unknown Song", "Nobody", "Alb", 1, None))
        assert beatport.lookup(conn, "pl_x", "sp2") == []
        assert beatport.lookup(conn, "pl_x", "sp2") == []
        assert len(calls) == 1
        conn.execute("UPDATE beatport_tracks SET fetched_at = ?", (time.time() - 7 * 3600,))
        assert beatport.lookup(conn, "pl_x", "sp2") == []
        assert len(calls) == 2

    def test_cloudflare_is_unavailable_not_a_miss(self, conn, http, monkeypatch):
        calls, responses = http
        monkeypatch.setattr(beatport, "UNAVAILABLE_BACKOFF", 1800)
        responses.append(_Resp(403, "<html>Just a moment...</html>"))
        assert beatport.lookup(conn, "pl_x", "sp1") == []
        assert db.get_beatport(conn, "sp1") == []  # nothing cached
        assert beatport.lookup(conn, "pl_x", "sp1") == []  # backing off
        assert len(calls) == 1

    def test_network_error_never_raises(self, conn, http, monkeypatch):
        def boom(url, **kw):
            raise beatport.requests.Timeout("slow")
        monkeypatch.setattr(beatport.requests, "get", boom)
        assert beatport.lookup(conn, "pl_x", "sp1") == []

    def test_shutdown_makes_no_request_and_no_backoff(self, conn, http, monkeypatch):
        calls, _ = http
        monkeypatch.setattr(beatport.slskd_client, "shutting_down", lambda: True)
        assert beatport.search("FISHER", "Losing It") is None
        assert calls == [] and beatport._unavailable_until == 0.0

    def test_disabled_makes_no_request(self, conn, http, monkeypatch):
        calls, _ = http
        monkeypatch.setattr(config, "BEATPORT_ENABLED", False)
        assert beatport.lookup(conn, "pl_x", "sp1") == []
        assert calls == []


class TestLongerCutLength:
    """The 'longer cut is fine' allowance: with Beatport's length of the
    claimed mix, the file must be that long (within the tolerance)."""

    LENGTHS = {0: [400.509]}  # Losing It (Extended), Beatport

    def _judge(self, length, mix_lengths, name="FISHER - Losing It (Extended Mix).flac"):
        return matching_candidates.evaluate_candidates(
            [{"username": "u", "uploadSpeed": 1, "files": [{
                "filename": name, "size": 50_000_000, "length": length}]}],
            "Losing It", "FISHER", expected_duration_ms=180_000, mix_lengths=mix_lengths,
        )[0]

    def test_extended_of_beatport_length_is_accepted(self, monkeypatch):
        monkeypatch.setattr(config, "MAX_DURATION_DIFF_SECONDS", 15)
        assert self._judge(405, self.LENGTHS)["accepted"] is True

    def test_extended_far_from_beatport_length_is_rejected(self, monkeypatch):
        monkeypatch.setattr(config, "MAX_DURATION_DIFF_SECONDS", 15)
        assert self._judge(330, self.LENGTHS)["reason"] == "duration 5:30 vs 3:00"

    def test_unknown_keeps_todays_allowance(self, monkeypatch):
        monkeypatch.setattr(config, "MAX_DURATION_DIFF_SECONDS", 15)
        assert self._judge(330, None)["accepted"] is True
        # Only the Original Mix length is known: the Extended file is unbounded.
        assert self._judge(330, {1: [300.0]})["accepted"] is True
        # Within Spotify's own tolerance stays accepted whatever Beatport says.
        assert self._judge(190, self.LENGTHS)["accepted"] is True

    def test_mix_lengths_ignores_miss_marker(self):
        rows = [
            {"beatport_id": 0, "mix_name": None, "length_ms": None},
            {"beatport_id": 1, "mix_name": "Extended", "length_ms": 400509},
            {"beatport_id": 2, "mix_name": "Original Mix", "length_ms": 300000},
            {"beatport_id": 3, "mix_name": "Radio Edit", "length_ms": 180000},
        ]
        assert beatport.mix_lengths(rows) == {0: [400.509], 1: [300.0], 2: [180.0]}

    def test_search_phase_uses_the_lookup(self, conn, monkeypatch):
        monkeypatch.setattr(config, "MAX_DURATION_DIFF_SECONDS", 15)
        monkeypatch.setattr(beatport, "lookup", lambda c, t, i: [
            {"beatport_id": 1, "mix_name": "Extended", "length_ms": 400509}])
        results = [{"username": "u", "uploadSpeed": 1, "files": [{
            "filename": "FISHER - Losing It (Extended Mix).flac",
            "size": 50_000_000, "length": 330}]}]
        seen = []
        monkeypatch.setattr(slskd_search, "_run_one_search", lambda q, timeout=60: results)
        monkeypatch.setattr(
            slskd_search, "download_and_verify",
            lambda **kw: seen.extend(kw["evaluated"]) or None,
        )
        slskd_search.search_and_download(
            artist="FISHER", title="Losing It", conn=conn, playlist_name="pl_x",
            track_id="sp1", duration_ms=180_000,
        )
        assert seen and not any(c["accepted"] for c in seen)


ROWS = [
    {"beatport_id": 10766349, "mix_name": "Extended", "length_ms": 400509, "bpm": 125.0,
     "key": "G Major", "genre": "Tech House", "label": "Catch & Release",
     "isrc": "CA5KR1821203", "catalog_number": "CR001B"},
]


class TestFileTags:
    def test_values(self):
        assert beatport.file_tags(ROWS, "Losing It (Extended Mix).flac", None) == {
            "bpm": ["125"], "initial_key": ["G"], "genre": ["Tech House"],
            "label": ["Catch & Release"], "catalog_number": ["CR001B"],
        }
        minor = [{**ROWS[0], "key": "Eb Minor"}]
        assert beatport.file_tags(minor, "x.flac", None)["initial_key"] == ["Ebm"]

    def test_disagreeing_mixes_give_nothing(self):
        rows = ROWS + [{**ROWS[0], "beatport_id": 2, "mix_name": "Original Mix", "bpm": 124.0, "isrc": None}]
        assert beatport.file_tags(rows, "Losing It.flac", None) == {}  # no guess
        # The file names its mix, or carries an ISRC: that one is used.
        assert beatport.file_tags(rows, "Losing It (Original Mix).flac", None)["bpm"] == ["124"]
        assert beatport.file_tags(rows, "Losing It.flac", "CA5KR1821203")["bpm"] == ["125"]
        assert beatport.file_tags([], "x.flac", None) == {}

    def test_compilation_copy_keeps_only_what_agrees(self):
        # Same mix on another label: BPM/key agree, label/catalog don't.
        rows = ROWS + [{**ROWS[0], "beatport_id": 2, "label": "Comp Label", "catalog_number": "COMP01", "isrc": None}]
        assert beatport.file_tags(rows, "Losing It (Extended Mix).flac", None) == {
            "bpm": ["125"], "initial_key": ["G"], "genre": ["Tech House"],
        }

    @pytest.mark.parametrize("ext", ["mp3", "flac", "m4a", "aiff"])
    def test_written_and_read_back_per_format(self, tmp_path, ext):
        path = tmp_path / f"song.{ext}"
        shutil.copy(AUDIO / f"silence.{ext}", path)
        wanted = beatport.file_tags(ROWS, path.name, None)
        tags.write_tags(str(path), {"title": ["Losing It"], **wanted})
        got, _ = tags.read_tags(str(path))
        assert {k: got.get(k) for k in wanted} == wanted
        # A later write without Beatport data leaves them alone.
        tags.write_tags(str(path), {"title": ["Losing It"]})
        got, _ = tags.read_tags(str(path))
        assert {k: got.get(k) for k in wanted} == wanted

    def test_import_adds_them_to_the_spotify_tags(self, conn, monkeypatch, sandbox_dirs):
        downloads, _ = sandbox_dirs
        monkeypatch.setattr(beatport, "lookup", lambda c, t, i: ROWS)
        monkeypatch.setattr(importer_process, "extract_metadata_from_file", lambda p: ("Losing It", "FISHER", "A"))
        monkeypatch.setattr(importer_process, "read_isrc", lambda p: None)
        monkeypatch.setattr(config, "LOSSLESS_CHECK_ENABLED", False)
        monkeypatch.setattr(config, "EMBED_COVER_ART", False)
        written = []
        monkeypatch.setattr(
            importer_process, "tag_audio_file",
            lambda path, t, cover=None: written.append(t) or True,
        )
        f = downloads / "FISHER - Losing It (Extended Mix).mp3"
        f.write_bytes(b"audio")
        ok, _ = importer_process.process_downloaded_file(str(f), "pl_x", conn, track_id="sp1")
        assert ok is True
        assert written[0]["title"] == ["Losing It"]
        assert (written[0]["bpm"], written[0]["initial_key"]) == (["125"], ["G"])


class TestImportIsrcConflictLength:
    """ISRC conflict + an Extended file: at import, Beatport's Extended length
    bounds the 'longer cut' allowance just as in the search phase."""

    def _import(self, conn, monkeypatch, downloads, length):
        db.insert_track(conn, "pl_x", ("sp2", "Losing It", "FISHER", "Losing It", 180_000, "CA5KR1821203"))
        monkeypatch.setattr(config, "MAX_DURATION_DIFF_SECONDS", 15)
        monkeypatch.setattr(config, "LOSSLESS_CHECK_ENABLED", False)
        monkeypatch.setattr(config, "EMBED_COVER_ART", False)
        monkeypatch.setattr(beatport, "lookup", lambda c, t, i: ROWS)
        monkeypatch.setattr(importer_process, "extract_metadata_from_file", lambda p: ("Losing It", "FISHER", "A"))
        monkeypatch.setattr(importer_process, "read_isrc", lambda p: "GBXXX0000001")
        monkeypatch.setattr(importer_process, "audio_length_seconds", lambda p: length)
        monkeypatch.setattr(importer_process, "tag_audio_file", lambda path, t, cover=None: True)
        f = downloads / "FISHER - Losing It (Extended Mix).mp3"
        f.write_bytes(b"audio")
        ok, _ = importer_process.process_downloaded_file(str(f), "pl_x", conn, track_id="sp2")
        return ok, f

    def test_extended_of_beatport_length_is_imported(self, conn, monkeypatch, sandbox_dirs):
        ok, _ = self._import(conn, monkeypatch, sandbox_dirs[0], 405.0)
        assert ok is True

    def test_extended_far_from_beatport_length_is_rejected(self, conn, monkeypatch, sandbox_dirs):
        ok, f = self._import(conn, monkeypatch, sandbox_dirs[0], 330.0)
        assert ok is False and not f.exists()
        assert db.list_blocklist(conn) == []
        assert db.list_history(conn, event="import_rejected")[0]["data"]["reason"] == (
            "duration 5:30 vs 3:00 + ISRC mismatch (file GBXXX0000001, expected CA5KR1821203)"
        )


class _SolverResp:
    def __init__(self, body):
        self.body = body

    def json(self):
        return self.body


class TestFlareSolverr:
    SOLVED = {"status": "ok", "solution": {
        "status": 200, "response": PAGE, "userAgent": "Mozilla/5.0 solver",
        "cookies": [{"name": "cf_clearance", "value": "abc"}],
    }}

    @pytest.fixture
    def solver(self, http, monkeypatch):
        calls, responses = http
        posts = []
        replies = []
        monkeypatch.setattr(config, "FLARESOLVERR_URL", "http://flaresolverr:8191/")

        def fake_post(url, **kw):
            posts.append((url, kw))
            return _SolverResp(replies.pop(0) if replies else self.SOLVED)

        monkeypatch.setattr(beatport.requests, "post", fake_post)
        return calls, responses, posts, replies

    def test_cloudflare_refusal_is_solved(self, solver):
        calls, responses, posts, _ = solver
        responses.append(_Resp(403, "challenge"))
        assert beatport.search("FISHER", "Losing It")
        url, kw = posts[0]
        assert url == "http://flaresolverr:8191/v1"
        assert kw["json"]["cmd"] == "request.get"
        assert kw["json"]["url"].startswith(beatport.SEARCH_URL + "?q=FISHER")

    def test_a_direct_answer_needs_no_solver(self, solver):
        _, _, posts, _ = solver
        assert beatport.search("FISHER", "Losing It")
        assert posts == []

    def test_without_solver_a_refusal_backs_off(self, http, monkeypatch):
        _, responses = http
        posted = []
        monkeypatch.setattr(beatport.requests, "post", lambda *a, **k: posted.append(a))
        responses.append(_Resp(403, "challenge"))
        assert beatport.search("FISHER", "Losing It") is None
        assert posted == [] and beatport._unavailable_until > 0

    def test_solver_failure_is_unavailable_not_an_error(self, solver, caplog):
        _, responses, _, replies = solver
        responses.append(_Resp(503, "challenge"))
        replies.append({"status": "error", "message": "Challenge not solved"})
        with caplog.at_level("WARNING"):
            assert beatport.search("FISHER", "Losing It") is None
        assert "FlareSolverr: Challenge not solved" in caplog.text
        assert beatport._unavailable_until > 0

    def test_solver_down_never_raises(self, solver, monkeypatch):
        _, responses, _, _ = solver
        responses.append(_Resp(403, "challenge"))

        def down(*a, **k):
            raise beatport.requests.ConnectionError("refused")

        monkeypatch.setattr(beatport.requests, "post", down)
        assert beatport.search("FISHER", "Losing It") is None
