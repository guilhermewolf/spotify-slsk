"""AcoustID fingerprint verification (importer/fingerprint.py): the verdict
table, fail-open on infrastructure errors, the import rejection and the
library-scan cache. fpcalc and the HTTP lookup are always mocked."""
import logging
import subprocess

import pytest

from spotify_slsk import config, db
from spotify_slsk.importer import fingerprint as fpmod
from spotify_slsk.importer import process as importer_process
from spotify_slsk.library import health

KEY = "acoustid-key-not-real-123"


def rec(title, artist, score=0.95, length=200, mbid="m1"):
    return {"score": score, "title": title, "artist": artist, "length": length, "mbid": mbid}


class TestJudge:
    @pytest.mark.parametrize("recordings,expected", [
        # Same song, different spelling/suffixes.
        ([rec("Heart to Find (Original Mix)", "Mat.Joe")], "match"),
        ([rec("Heart To Find - Radio Edit", "Mat Joe feat. Someone")], "match"),
        # Any matching recording wins over junk in the same cluster.
        ([rec("Eyes On Fire", "Blue Foundation"), rec("Heart To Find", "Mat Joe")], "match"),
        # Another song by another artist (the audit's wrong-song shape).
        ([rec("Eyes On Fire", "Blue Foundation")], "mismatch"),
        # Same title, another artist: a cover.
        ([rec("Heart To Find", "Zedd")], "mismatch"),
        # A remix of the requested original.
        ([rec("Heart To Find (Mefjus Remix)", "Mat Joe")], "mismatch"),
        # Weak AcoustID score: no verdict.
        ([rec("Eyes On Fire", "Blue Foundation", score=0.6)], "unknown"),
        # Nothing known for this fingerprint.
        ([], "unknown"),
        # Non-Latin names can't be compared letter by letter.
        ([rec("ハートを探して", "マット・ジョー")], "unknown"),
        # Shares title words but isn't the same title: uncertain.
        ([rec("Find Your Heart", "Mat Joe")], "unknown"),
        # Same artist, another of their songs.
        ([rec("Eyes On Fire", "Mat Joe")], "mismatch"),
    ])
    def test_verdicts(self, recordings, expected):
        verdict, ev = fpmod.judge(recordings, "Heart To Find", "Mat Joe", 200.0)
        assert verdict == expected
        assert ev["verdict"] == expected

    @pytest.mark.parametrize("title,artist,found,expected", [
        # MusicBrainz keeps live/named-mix info out of the recording title:
        # the right recording reads plain, so no verdict - never a rejection.
        ("Hotel California - Live", "Eagles", rec("Hotel California", "Eagles"), "unknown"),
        ("Bohemian Rhapsody - Live Aid", "Queen", rec("Bohemian Rhapsody", "Queen"), "unknown"),
        ("Come Together - 2019 Mix", "The Beatles", rec("Come Together", "The Beatles"), "unknown"),
        # Both live: a match.
        ("Hotel California - Live", "Eagles", rec("Hotel California (live)", "Eagles"), "match"),
        # A version the expected title lacks still rejects.
        ("Hotel California", "Eagles", rec("Hotel California (live)", "Eagles"), "mismatch"),
        ("Hotel California - Live", "Eagles", rec("Hotel California (remix)", "Eagles"), "mismatch"),
        # A live title by another artist is still another recording.
        ("Hotel California - Live", "Eagles", rec("Hotel California", "Gipsy Kings"), "mismatch"),
    ])
    def test_versions_missing_from_the_recording_title(self, title, artist, found, expected):
        assert fpmod.judge([found], title, artist, 200.0)[0] == expected

    def test_length_contradiction_downgrades_a_mismatch(self):
        # A 3:20 file "identified" as a 10-minute recording: fingerprint collision.
        verdict, ev = fpmod.judge([rec("Eyes On Fire", "Blue Foundation", length=600)],
                                  "Heart To Find", "Mat Joe", 200.0)
        assert verdict == "unknown"
        assert ev["reason"] == "length contradicts the fingerprint"
        # Within max(60 s, 35 %) it still rejects.
        verdict, _ = fpmod.judge([rec("Eyes On Fire", "Blue Foundation", length=250)],
                                 "Heart To Find", "Mat Joe", 200.0)
        assert verdict == "mismatch"

    def test_mismatch_evidence_names_the_recording(self):
        _, ev = fpmod.judge([rec("Eyes On Fire", "Blue Foundation", mbid="abc")],
                            "Heart To Find", "Mat Joe", 200.0)
        assert (ev["title"], ev["artist"], ev["score"], ev["mbid"]) == (
            "Eyes On Fire", "Blue Foundation", 0.95, "abc")
        assert fpmod.describe(ev) == "fingerprint: is 'Eyes On Fire' by 'Blue Foundation'"


class FakeResponse:
    def __init__(self, body, status=200):
        self.body, self.status_code = body, status

    def json(self):
        return self.body


@pytest.fixture
def enabled(monkeypatch):
    monkeypatch.setattr(config, "ACOUSTID_API_KEY", KEY)
    monkeypatch.setattr(config, "ACOUSTID_ENABLED", True)
    monkeypatch.setattr(fpmod, "MIN_INTERVAL", 0)


@pytest.fixture
def fpcalc(monkeypatch):
    def _run(cmd, **kw):
        assert cmd[:2] == ["fpcalc", "-json"]
        return subprocess.CompletedProcess(cmd, 0, b'{"duration": 200.4, "fingerprint": "AQAA"}', b"")
    monkeypatch.setattr(fpmod.subprocess, "run", _run)


def _acoustid(monkeypatch, body, status=200):
    calls = []

    def _post(url, **kw):
        calls.append(kw)
        return FakeResponse(body, status)
    monkeypatch.setattr(fpmod.requests, "post", _post)
    return calls


def _body(title, artist, score=0.95):
    return {"status": "ok", "results": [{"id": "r", "score": score, "recordings": [
        {"id": "mb", "title": title, "duration": 200, "artists": [{"name": artist}]}]}]}


class TestVerify:
    def test_lookup_request_and_parse(self, monkeypatch, enabled, fpcalc):
        calls = _acoustid(monkeypatch, _body("Heart To Find", "Mat Joe"))
        verdict, ev = fpmod.verify("/x.flac", "Heart To Find", "Mat Joe")
        assert verdict == "match" and ev["mbid"] == "mb"
        sent = calls[0]
        assert sent["data"] == {"client": KEY, "duration": 200, "fingerprint": "AQAA",
                                "meta": "recordings", "format": "json"}
        assert sent["timeout"] == 15
        assert sent["headers"]["User-Agent"].startswith("spotify-slsk/")

    def test_disabled_without_a_key(self, monkeypatch):
        monkeypatch.setattr(config, "ACOUSTID_API_KEY", "")
        assert not fpmod.enabled()
        monkeypatch.setattr(config, "ACOUSTID_API_KEY", KEY)
        monkeypatch.setattr(config, "ACOUSTID_ENABLED", False)
        assert not fpmod.enabled()

    def test_missing_fpcalc_is_unknown(self, monkeypatch, enabled):
        def _run(*a, **k):
            raise FileNotFoundError("fpcalc")
        monkeypatch.setattr(fpmod.subprocess, "run", _run)
        verdict, ev = fpmod.verify("/x.flac", "Heart To Find", "Mat Joe")
        assert verdict == "unknown" and ev["error"] is True

    @pytest.mark.parametrize("body,status,reason", [
        ({"status": "error", "error": {"code": 4, "message": "invalid API key"}}, 400, "invalid API key"),
        ({"status": "error", "error": {"code": 14, "message": "rate limit"}}, 429, "rate limited"),
        ("not json at all", 502, "lookup error (code None)"),
    ])
    def test_api_errors_are_unknown(self, monkeypatch, enabled, fpcalc, body, status, reason):
        _acoustid(monkeypatch, body, status)
        verdict, ev = fpmod.verify("/x.flac", "Heart To Find", "Mat Joe")
        assert (verdict, ev["reason"], ev["error"]) == ("unknown", reason, True)

    @pytest.mark.parametrize("results", [
        [{"score": 0.9, "recordings": [{"title": "x", "artists": ["Mat Joe"]}]}],
        [{"score": "high", "recordings": []}],
        ["not a dict"],
    ])
    def test_malformed_response_is_unknown(self, monkeypatch, enabled, fpcalc, results):
        _acoustid(monkeypatch, {"status": "ok", "results": results})
        verdict, ev = fpmod.verify("/x.flac", "Heart To Find", "Mat Joe")
        assert verdict == "unknown"
        assert ev["error"] is True

    def test_null_artist_name_is_tolerated(self, monkeypatch, enabled, fpcalc):
        _acoustid(monkeypatch, {"status": "ok", "results": [{"score": 0.9, "recordings": [
            {"title": "Heart To Find", "artists": [{"name": None}]}]}]})
        assert fpmod.verify("/x.flac", "Heart To Find", "Mat Joe")[0] == "unknown"

    def test_network_error_is_unknown_and_never_logs_the_key(self, monkeypatch, enabled, fpcalc, caplog):
        def _post(url, **kw):
            raise fpmod.requests.ConnectionError(f"{url}?client={KEY}")
        monkeypatch.setattr(fpmod.requests, "post", _post)
        with caplog.at_level(logging.DEBUG):
            verdict, _ = fpmod.verify("/x.flac", "Heart To Find", "Mat Joe")
            _acoustid(monkeypatch, {"status": "error", "error": {"code": 4}}, 400)
            fpmod._warned.discard("key")
            fpmod.verify("/x.flac", "Heart To Find", "Mat Joe")
        assert verdict == "unknown"
        assert caplog.records
        assert KEY not in caplog.text


@pytest.fixture
def conn(tmp_path):
    c = db.create_connection(str(tmp_path / "t.db"))
    db.upsert_playlist_meta(c, "pid", "pl_x", "X", "snap")
    db.create_table(c, "pl_x")
    db.insert_track(c, "pl_x", ("t1", "Heart To Find", "Mat Joe", "Alb", 200_000, None))
    yield c
    c.close()


SOURCE = {"user": "peer", "filename": "@@a\\Mat Joe - Heart To Find.mp3", "size": 5}


class TestImport:
    @pytest.fixture(autouse=True)
    def _tags(self, monkeypatch, enabled):
        monkeypatch.setattr(importer_process, "extract_metadata_from_file",
                            lambda p: ("Heart To Find", "Mat Joe", "Alb"))
        monkeypatch.setattr(importer_process, "tag_audio_file", lambda *a, **k: True)

    def _import(self, conn, downloads):
        f = downloads / "Mat Joe - Heart To Find.mp3"
        f.write_bytes(b"audio")
        return f, importer_process.process_downloaded_file(
            str(f), "pl_x", conn, track_id="t1", source=SOURCE)

    def test_mismatch_rejects_for_this_track_only(self, conn, monkeypatch, sandbox_dirs):
        monkeypatch.setattr(fpmod, "verify", lambda p, t, a: fpmod.judge(
            [rec("Eyes On Fire", "Blue Foundation")], t, a, 200.0))
        downloads, _ = sandbox_dirs
        f, (ok, final) = self._import(conn, downloads)
        assert (ok, final) == (False, None)
        assert not f.exists()
        assert not db.is_blocklisted(conn, "peer", SOURCE["filename"])
        assert "Mat Joe - Heart To Find.mp3" in db.get_tried_files(conn, "pl_x", "t1")
        rejected = db.list_history(conn, event="import_rejected")[0]
        assert rejected["data"]["reason"] == "fingerprint: is 'Eyes On Fire' by 'Blue Foundation'"

    @pytest.mark.parametrize("verdict", ["match", "unknown"])
    def test_match_or_unknown_imports_and_is_recorded(self, conn, monkeypatch, sandbox_dirs, verdict):
        monkeypatch.setattr(fpmod, "verify", lambda p, t, a: (verdict, {"verdict": verdict, "reason": "x"}))
        downloads, _ = sandbox_dirs
        _, (ok, final) = self._import(conn, downloads)
        assert ok is True
        assert db.list_history(conn, event="imported")[0]["data"]["fingerprint"] == verdict
        cached = db.get_file_check(conn, "pl_x", "t1")["evidence"]["fingerprint"]
        assert cached["verdict"] == verdict and cached["path"] == final

    def test_reconcile_never_fingerprints(self, conn, monkeypatch, sandbox_dirs):
        monkeypatch.setattr(fpmod, "verify", lambda *a: pytest.fail("fingerprinted on reconcile"))
        _, playlists = sandbox_dirs
        (playlists / "pl_x").mkdir()
        f = playlists / "pl_x" / "Mat Joe - Heart To Find.mp3"
        f.write_bytes(b"audio")
        importer_process.process_downloaded_file(str(f), "pl_x", conn, reconcile=True)


class TestScan:
    @pytest.fixture
    def library(self, conn, monkeypatch, sandbox_dirs, enabled):
        monkeypatch.setattr(health, "extract_metadata_from_file", lambda p: ("Heart To Find", "Mat Joe", None))
        monkeypatch.setattr(health, "audio_length_seconds", lambda p: 200.0)
        monkeypatch.setattr(health, "read_isrc", lambda p: None)
        _, pl = sandbox_dirs
        f = pl / "a.mp3"
        f.write_bytes(b"audio")
        db.update_download_status(conn, "t1", "pl_x", success=True, file_path=str(f))
        return f

    def _count(self, monkeypatch, verdict):
        calls = []

        def _verify(p, t, a):
            calls.append(p)
            v, ev = fpmod.judge([rec("Eyes On Fire", "Blue Foundation")], t, a, 200.0) \
                if verdict == "mismatch" else (verdict, {"verdict": verdict, "reason": "x", "error": True})
            return v, {**ev, "rules": fpmod.RULES_VERSION}
        monkeypatch.setattr(fpmod, "verify", _verify)
        return calls

    def test_mismatch_is_a_wrong_song_problem_and_cached(self, conn, monkeypatch, library):
        calls = self._count(monkeypatch, "mismatch")
        assert health.scan_step(conn) == (1, True)
        check = db.get_file_check(conn, "pl_x", "t1")
        assert check["problems"] == ["fingerprint_mismatch"]
        assert check["evidence"]["reasons"]["fingerprint_mismatch"].startswith("fingerprint: is 'Eyes On Fire'")
        assert health.PROBLEM_LABELS["fingerprint_mismatch"] == "Wrong song: fingerprint"
        # Unchanged file: current, not fingerprinted again - even under new rules.
        assert health.scan_step(conn) == (0, True)
        monkeypatch.setattr(health, "RULES_VERSION", health.RULES_VERSION + 1)
        assert health.scan_step(conn) == (1, True)
        assert len(calls) == 1
        # New judging rules re-fingerprint: an old false mismatch can't stick.
        monkeypatch.setattr(fpmod, "RULES_VERSION", fpmod.RULES_VERSION + 1)
        assert health.scan_step(conn) == (1, True)
        assert len(calls) == 2
        # A changed file is.
        library.write_bytes(b"other audio")
        health.scan_step(conn)
        assert len(calls) == 3

    def test_enabling_the_key_rescans_and_failures_retry_later(self, conn, monkeypatch, library):
        monkeypatch.setattr(config, "ACOUSTID_API_KEY", "")
        calls = self._count(monkeypatch, "unknown")
        assert health.scan_step(conn) == (1, True)
        assert calls == []
        monkeypatch.setattr(config, "ACOUSTID_API_KEY", KEY)
        assert health.scan_step(conn) == (1, True)
        assert health.scan_step(conn) == (0, True)  # failure cached for a while
        assert db.get_file_check(conn, "pl_x", "t1")["problems"] == []
        monkeypatch.setattr(health, "FINGERPRINT_RETRY_SECONDS", -1)
        assert health.scan_step(conn) == (1, True)
        assert len(calls) == 2
