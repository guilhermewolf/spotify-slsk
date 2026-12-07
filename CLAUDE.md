# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running

Production/dev runs via Docker Compose:

```bash
docker compose up --build
```

The stack brings up both the daemon and a colocated `slskd` instance, plus the web UI on `http://127.0.0.1:8000` (daemon port; loopback-bound).

Local (non-Docker) run requires a `.env` sourced into the shell and a reachable `slskd`:

```bash
pip install -r requirements.txt
python -m spotify_slsk
```

## Quality gate

`make check` is the single gate, and `.github/workflows/ci.yaml` calls the same
targets — if `make check` passes locally, CI should agree.

```bash
make install                         # runtime + dev dependencies
make check                           # compile + lint + typecheck + test + audit
make check PYTHON=.venv/bin/python   # against a virtualenv
```

Python **3.12** (`requires-python` in `pyproject.toml`, the Docker base image
and CI all agree; the Makefile defaults to `python3.12`). Individual targets:
`make compile`, `make lint`, `make typecheck`, `make test`, `make audit`,
`make docker-build`.

- `make lint` — ruff with `E,F,W,I,B,UP` (config in `pyproject.toml`). Fix
  findings rather than adding ignores.
- `make typecheck` — mypy over `spotify_slsk/` (`ignore_missing_imports`,
  `check_untyped_defs`). Every public function is annotated; keep it that way.
- `make test` — ~1040 tests. Fast (~10s); no network, no external services. The
  real-FLAC decode tests need the `flac` CLI (CI apt-installs it) and skip with
  a reason without it.
- `make audit` — `pip-audit` against the pinned `requirements.txt`. Advisories
  fail CI, so dependency CVEs surface on a PR rather than in production.
- `make smoke` — builds the image and boots it with **no secrets and no
  slskd** (`scripts/smoke.sh`): uid 1000, numpy/flac present, no `.env` /
  `data/` / `playlists/` / `slsk_app/` leaked into it, `/healthz` and the main
  pages return 200, SIGTERM exits 0 within 15s. Needs Docker.
- CI additionally runs Trivy on that image: fixable CRITICALs fail, HIGHs are
  reported to code scanning.

### CI and releases

- `ci.yaml` — `quality-gate` (make check) + `container` (make smoke, Trivy) on
  PRs and non-main pushes; also a reusable workflow. Superseded runs are
  cancelled, never on main or tags.
- `release.yaml` — on push to main / `v*` tags: calls `ci.yaml`, then
  release-please (main only), then publishes multi-arch images with SBOM,
  provenance and an attestation. Nothing publishes if CI fails. release-please
  tags with `GITHUB_TOKEN`, which triggers no workflow, so release images are
  built in the *same* run from its `release_created`/`tag_name` outputs; a
  human-pushed tag (RCs) takes the `tags:` path and gets its GitHub release
  created there.
- Tags: main → `:main :edge :sha-*`; `vX.Y.Z` → `:X.Y.Z :X.Y :X :latest :beta`;
  `vX.Y.Z-rc.N` → `:X.Y.Z-rc.N :beta`. `:latest` only moves on stable releases.
- **Commits on main must be Conventional Commits** — release-please derives
  the version and CHANGELOG.md from them. Never add a `!`/`BREAKING CHANGE`
  unless it really is one: it bumps the major.
- The version is single-sourced in `spotify_slsk/__init__.py`
  (`# x-release-please-version`); pyproject reads it, /system/status shows it.
  Config: `release-please-config.json`, `.release-please-manifest.json`.
- Actions are pinned to commit SHAs with a version comment; Dependabot
  (`.github/dependabot.yml`) bumps pip, actions and the base image weekly.
- `labeler.yaml` uses `pull_request_target` (write token): it must never check
  out or run PR code.

`pyproject.toml` holds project metadata and tool config; `requirements.txt` /
`requirements-dev.txt` remain the **pinned lock** used by the Dockerfile,
`make install` and `pip-audit`. Bump pins there.

`test.py` at the repo root is a gitignored scratchpad.

## Test isolation (important)

`tests/conftest.py` makes the suite **incapable of reaching production**, and
this is deliberate — do not weaken it:

- Environment values are **overridden, not defaulted**. The test modules'
  `os.environ.setdefault(...)` calls are no-ops when the developer's shell
  already exports real values; before conftest existed, running `pytest` with a
  sourced `.env` pointed the suite at the real slskd and at the real music
  library — the directory `importer.process._reject_and_log` will `os.remove` from.
- `SLSKD_DOWNLOADS_DIR`, `SLSKD_PLAYLISTS_DIR`, `HEARTBEAT_FILE` and the
  spotipy cache all point into a per-session temp tree.
- Constructing a real `slskd_api.SlskdClient` raises, as does any real outbound
  HTTP request. Tests that need those boundaries mock them explicitly
  (usually `slskd.client.get_client`).
- Monkeypatch **where a name is looked up**, not where it is defined. Modules
  in `slskd/` reach the client through the module (`slskd_client.get_client()`,
  `slskd_client.interruptible_sleep()`), so one patch of `spotify_slsk.slskd.client`
  covers every caller; names imported with `from x import y` (e.g.
  `importer.process.tag_audio_file`) must be patched on the importing module.
- `tests/test_isolation.py` asserts all of the above, so weakening conftest
  fails the suite rather than silently re-pointing it at production.

Use the `sandbox_dirs` fixture for anything touching the filesystem.

## Layout

```
spotify_slsk/
  __main__.py          entrypoint: python -m spotify_slsk -> daemon.main
  daemon.py            main(), startup order, cycle loop, heartbeat, signals, wake
  config.py            every tunable: env defaults, reload(conn), SETTINGS_SPEC
  tasks.py             the periodic-task registry (/system/tasks) and is_due
  healthchecks.py      structured health checks (/healthz `checks`, /system/status)
  notifications.py     events -> ntfy / webhook, Subsonic rescan, batching, backoff
  backup.py            DB backups (online backup API) and daily housekeeping
  models.py            Track + shared type aliases (Candidate, IsBlocked)
  runtime_state.py     in-process observability + the UI -> daemon request queues
  log_config.py utils.py
  db/                  SQLite: connection (+migrations), playlists, tracks,
                       settings, cycles, blocklist, history, tasks; re-exported by db/__init__
  spotify/             client.py (client + name lookup), sync.py (fetch/diff/insert)
  slskd/               models.py (typed JSON), client.py, search.py, transfers.py
  matching/            normalize.py (shared), candidates.py (search phase),
                       tracks.py (local phase), quality.py (quality ladder + profile)
  importer/            tags.py (the one tagger: Spotify tags, read/diff, ISRC, audio length),
                       artwork.py (cached cover fetch), process.py (verify, tag, name,
                       move, reject/delete/blocklist), audio_check.py (fake lossless),
                       fingerprint.py (AcoustID identity check)
  library/             acquire.py (link or download + upgrade a track), reconcile.py
                       (startup_check), health.py (scan, quarantine, recycle bin),
                       naming.py (FILE_NAME_TEMPLATE), rename.py (rename existing files),
                       playlist_files.py (<name>.m3u8 + cover.jpg)
  metadata/            beatport.py (scraped Beatport search: parse, strict match, cache, DJ tags)
  webui/               app factory + blueprints (templates/, static/)
tests/                 pytest suite (conftest.py enforces isolation)
  fixtures/slskd/      slskd payloads in the real wire shape
  fixtures/beatport/   a real (trimmed) Beatport search page with a decoy query
  fixtures/audio/      tiny silent mp3/flac/m4a/aiff + a cover, for real tag round trips
```

Dependency direction: `daemon` → `library`/`importer`/`spotify`/`slskd` →
`matching` → `config`/`db`/`models`. Nothing imports `daemon` or `webui`;
`webui` reaches the daemon only through `runtime_state` and the
`wake_callback`. Imports between modules are relative (`from ..db import ...`).
`from spotify_slsk import db` keeps working: `db/__init__.py` re-exports every
public name. The daemon resolves `./data/playlist_tracks.db`
relative to the working directory — run it from the repo root, which is what
the container does (`WORKDIR /app`).

## Architecture

Single long-running process (`spotify_slsk/daemon.py::main`) with two threads:

1. **Daemon thread** (main) — loops over enabled playlists: fetch/diff from Spotify, download pending tracks, tag, move. Interruptible by SIGTERM via `_shutdown` Event.
2. **Web UI thread** — Flask app from `spotify_slsk/webui/` serving the dashboard. Each request opens its own SQLite connection; WAL mode makes concurrent reads alongside the daemon's writer safe.

Startup order in `main()` matters and is load-bearing:

1. Install SIGTERM/SIGINT handlers → `_shutdown` threading.Event; start
   listening to history for notifications (`notifications.install`); touch the
   heartbeat (so the first health check doesn't report a missing one).
2. Open the DB. `create_connection` probes the connection before returning it —
   `sqlite3.connect` succeeds on a corrupt file and every helper swallows
   `sqlite3.Error`, so without the probe callers get a connection on which
   nothing works.
3. Build the Spotify client. Returns `None` rather than raising if credentials
   are missing, so the UI still comes up.
4. First boot: if `playlists_meta` is empty and `SPOTIFY_PLAYLIST_URLS` env is set, import the URLs into the DB. Then `config.ensure_quality_profile(conn)` freezes the quality profile on the first boot of Tier 4 (see Quality under Gotchas) and `config.reload(conn)` runs once.
5. **Start the web UI thread** if `UI_ENABLED=1` — *before* waiting on slskd.
   Then run the `health_checks` task once, so /healthz and /system/status say
   why during a long slskd wait; it is queued again as soon as slskd is healthy.
6. `block_until_slskd_healthy()` retries indefinitely, heartbeating while it
   waits. It does not raise: an slskd outage must not take down the dashboard
   the operator needs to diagnose it. Cycles do not start until slskd is
   healthy, because every download would fail and two failures suspend a track
   for two days — turning a brief outage into a self-inflicted backlog. This
   includes a missing `SLSKD_API_KEY` (slskd-api raises `ValueError` building
   the client): the client is built inside the retry loop.
7. One-shot on-disk reconciliation (`startup_check`) — matches existing files to DB rows so they aren't re-downloaded.
8. Enter the cycle loop: `_touch_heartbeat()` → `config.reload(conn)` →
   `_run_cycle`: drain the UI's queues (`_drain_queues`: quarantines, renames,
   manual grabs, upgrade checks) and run due/requested scheduled tasks
   (`_run_scheduled`); then each enabled playlist, **each followed by
   `_between_playlists`** (notification flush, queues, scheduled tasks, and a
   small library-scan / quality-backfill step: 50 files / 30 s — a cycle with a
   download backlog runs for hours, and a scan that only ran at the end of it
   starved); then the full-budget scan and backfill, scheduled tasks, the
   `cycle_summary` event, a flush and the Subsonic rescan. The cycle is recorded
   as the `spotify_sync` task. On any unhandled exception, log and back off `CYCLE_ERROR_BACKOFF_SECONDS`. Between cycles, `_wake_event.wait(CYCLE_INTERVAL_SECONDS)` — interruptible by the UI's `wake_now()`.
9. On shutdown, close the SQLite connection in a `finally`.

Docker `HEALTHCHECK` compares `HEARTBEAT_FILE` mtime against `HEARTBEAT_STALE_SECONDS` (default 900s). The heartbeat is touched **per playlist and per track**, not once per cycle: one track can occupy minutes (60s search + up to 300s transfer + 60s post-processing per candidate), so a coarser touch made a busy daemon indistinguishable from a wedged one.

### Module responsibilities

- **`daemon.py`** — `main()` and the startup order above; `_run_cycle`, `process_playlist` (sync → pending downloads → throttled upgrade pass), `_drain_queues`/`_between_playlists`, `SCHEDULED` + `_run_scheduled`/`_run_task` (what each task does), `_run_startup_reconciliation`, `block_until_slskd_healthy`, the `_shutdown`/`_wake_event` Events, `wake_now()` and the heartbeat. The only module allowed to drive downloads and imports.
- **`config.py`** — single source of truth for tunables. Deploy-time values are read from env once; UI-editable ones are module attributes rebound by `reload(conn)` at each cycle start, so **read them as `config.NAME` at call time**, never `from .config import NAME`. Also holds `SETTINGS_SPEC` + `validate_setting` (used by the settings page), `normalize_ext_list`, the quality profile (`QUALITY_PROFILE`, `load_quality_profile`, `ensure_quality_profile`) and the release terms (`REQUIRED_TERMS`/`IGNORED_TERMS`, `parse_terms`, `first_term`).
- **`spotify/`** — `client.setup_spotify_client()` (returns `None` without credentials; token cache at `SPOTIPY_CACHE_PATH`), `client.fetch_playlist_name` (web UI, retries transport errors); `sync.fetch_and_compare_tracks` (snapshot short-circuit, diff, insert, duration backfill), `sync.migrate_env_playlists` (first boot).
- **`slskd/models.py`** — tolerant typed views of slskd JSON: `SearchResponse`/`PeerFile` (camelCase in; `ext` from the filename because `extension` is often `""`; `lockedFiles` kept separate and never offered), `Search`, `Transfer` with `outcome` (`TransferOutcome` or `None` while pending) and `peer_fault`. All slskd JSON is read through these. `remote_basename` lives here.
- **`slskd/client.py`** — `get_client()` (lazy, shared by the daemon thread), `new_client()` (for other threads), shutdown wiring (`set_shutdown_event`, `interruptible_sleep`, `shutting_down`), `wait_for_slskd_healthy`.
- **`slskd/search.py`** — query waterfall (multi-query + CJK passthrough; neutral release segments like "Radio Edit" / "Remastered 2011" are stripped from the title first, and every variant must keep a core title word — the album-stripping variant once produced "radio edit reber"), `_run_one_search` (server-side `responseLimit` early stop; the search is **always deleted in `finally`**), `search_and_download` (falls through on no *usable* candidates; records per-query search history), `download_and_verify`, and `interactive_search` (read-only, collect-everything, own client).
- **`slskd/transfers.py`** — `grab_candidate`, the single enqueue/wait/verify step shared by auto and manual grabs (tried + history on any failure; blocklist only on definitive peer faults; a raised API error records nothing permanent), `wait_for_completion`, completion grace, `last_download`.
- **`matching/`** — see "Matchers" under Gotchas. `normalize.py` (folding, artist splitting, version keywords/tiers — shared), `candidates.py` (`evaluate_candidates`: blocklist + release terms + quality profile + fixed 320 floor for MP3s with a known bitrate + effective-bitrate floor + FLAC plausibility + duration vs Spotify + the strict name rules in `filename_match`; returns every file with `accepted`, a human `reason`, `quality` and `quality_label`; `sort_candidates`: see Quality below), `tracks.py` (`score_track_match`, `_looks_like_match`, difflib helpers), `quality.py` (the ladder, `classify`, `quality_of_file`, `effective_quality`, `QualityProfile`; imports nothing from the package so `config` can use it).
- **`importer/`** — `tags.py` is the single tagger: `spotify_tags(row, isrc)` builds a format-neutral `{key: [values]}` from a DB row (title, artists multi-value, album, album artist, track n/total, disc, release date, ISRC, Spotify track id; unknown fields are left out so nothing is blanked), `write_tags(path, tags, cover)` (raises; UI re-tag) maps it to Vorbis comments (FLAC + picture), ID3v2.4 (MP3/AIFF, APIC, `TXXX:SPOTIFY_TRACK_ID`) or MP4 atoms (M4A, `covr`, freeform ISRC/id), `tag_audio_file` (never raises; daemon), `read_tags`/`tag_diff` (the track page's preview), `extract_metadata_from_file`, `audio_length_seconds`, `read_isrc`/`normalize_isrc`. Imports are tagged from the verified Spotify row, not the peer's tags; on an ISRC conflict the file's ISRC is kept. `artwork.py`: `fetch_image(url, key)` — https on Spotify's image CDNs only (`*.scdn.co`, `*.spotifycdn.com`), no redirects, 10 s timeout, 10 MB cap, JPEG/PNG only, cached under `ARTWORK_CACHE_DIR` (default `./data/artwork`; conftest sandboxes it) with LRU eviction beyond 200 MB, failures negative-cached for 24 h (`<key>.fail`), never raises; `album_cover(row)`. `process.py`: `process_downloaded_file` (verify against the requested track, ISRC check, untagged filename+duration fallback, lossless check, tag, move, record verdict) and `_reject_and_log` (the only place a downloaded file is deleted). `audio_check.py`: the fake-lossless detector (see Validation below). `fingerprint.py`: AcoustID identity check (see Fingerprint below).
- **`library/`** — `acquire.py`: `link_existing_copy` (cross-playlist dedupe, below), `handle_track_download`, `try_upgrade_track` (better version tier; below-cutoff quality upgrade; replaces a *suspect* lossless file with a lossless copy). `reconcile.py`: `startup_check` and its local file index (non-destructive). `health.py`: `verify_file`/`scan_step` (the report-only library health scan), `quarantine_track` and `retire_replaced_file` (daemon only), `purge_recycle_bin`, `backfill_qualities` (bounded per-cycle quality read). `naming.py`: `file_name(template, row, original, quality)`, `validate_template`, `safe_name`. `rename.py`: `rename_plan` (preview) and `apply_rename` (daemon only). `playlist_files.py`: `write_playlist_files` (daemon, after each playlist; never raises).
- **`tasks.py`**, **`healthchecks.py`**, **`notifications.py`**, **`backup.py`** — see "Operations" below.
- **`db/`** — SQLite persistence, split by table family and re-exported from `db/__init__.py`. WAL mode + `busy_timeout=5000` + `PRAGMA user_version` migrations (`db/connection.py`). Per-playlist dynamic tables (`pl_<sanitized_name>` + `pl_<…>_tried`) plus a global `playlists_meta` catalogue keyed by Spotify id, a global `settings` key-value bag, a global `blocklist` (peer files, or whole peers when `filename` is NULL), a global `history` event log and a global `file_checks` table (validation verdicts, `db/checks.py`). `get_setting(conn, key, default)` prefers DB, falls back to env, then default — so any env var becomes a mutable setting for free.
- **`spotify_slsk/webui/`** — Flask dashboard (see next section).
- **`spotify_slsk/runtime_state.py`** — in-process observability: thread-safe current-activity dict, a bounded log ring buffer (fed by a handler installed in `log_config`), per-track slskd search history (with accepted/rejected counts and reasons), interactive-search results keyed by (playlist_id, track_id) with a 10-minute TTL, the manual-grab and quarantine queues the UI fills and the daemon drains, and `touch_heartbeat()` (shared by the daemon and the importer). All of it is per-process and resets on restart — deliberately not persisted.
- **`spotify_slsk/utils.py`** — `sanitize_table_name`, `get_playlist_id`, `fmt_duration`.
- **`spotify_slsk/log_config.py`** — timezone-aware logging; `LIB_LOGLEVEL` (default WARNING) silences noisy third-party loggers independently of app `LOGLEVEL`.

### Web UI

Flask + Jinja2 + Pico.css + htmx. **Assets are self-hosted** in `spotify_slsk/webui/static/`
(Pico 2.0.6, htmx 1.9.12) — not on a CDN. A compromised CDN could drive the
unauthenticated mutating routes, and self-hosting is what allows the CSP to stay
at `script-src 'self'`. No web fonts either: the type is a system-UI stack.

**Design system** — `spotify_slsk/webui/static/app.css` ("booth at night": slate
surfaces, warm off-white text, one waveform-cyan accent for what you can act on).
Section 1 holds every token: colours as `--c-*` for light (`:root:not([data-theme=dark])`)
and dark (`prefers-color-scheme` *and* `:root[data-theme=dark]`, so the
`static/theme.js` toggle and the OS setting agree), spacing `--s-1..7`, type
`--t-xs..2xl`, radii `--r-*`; Pico's `--pico-*` variables are re-pointed at them.
Never hard-code a colour in a template or a later section — add a token.
Component conventions:
- Status pills: `.badge badge-<state>` (downloaded/ok, pending/queued, retrying/suspect/warn,
  suspended/fake/failed/rejected, quarantined/info, active = pulsing). Sentence case, dot + word.
- Tables: wrap in `.table-wrap` (`.scroll-y` adds a sticky header); `.track-table`, `.num` for
  right-aligned tabular numbers, `.file-cell`/`.path` cut long paths (put the full one in `title`),
  `.actions-col` pins the action column with an opaque background.
- Progress is the segmented level meter `.progress > .progress-bar` (`.is-active`, `.thin`).
- Destructive or bulk actions use the no-JS confirm `<details class="confirm">` with
  `<summary role="button">` and the real submit inside.
- Page header: `.page-head` (title + `.subtle`) with `.page-actions` on the right;
  toolbars are `.filter-form`; sub-pages use `.tabs`, filter chips `.filters`.
- Classless Pico ships **no** `.secondary`/`.outline`; `app.css` defines them, and
  also neutralises Pico's full-width submit buttons and `[role=search]` pill groups.

**Navigation** (`base.html`): a left sidebar grouped Library (Dashboard, Wanted,
Library health, Rename files) · Activity (Queue, History, Blocklist) · System
(Status, Tasks, Logs, Settings). Templates mark the current item with
`{% set active_page = ... %}` (plus `system_tab` for Status/Tasks). The sidebar
foot shows the health badge (`helpers.shell_health`: the worst of the `/system/status` checks, cached remote results only, plus a stale heartbeat as an error; "Healthy" / "Attention (n)" / "Problem (n)", links to `/system/status`), what the daemon is doing
(`shell_activity` from the context processor, refreshed by `static/shell.js`
from `/activity.json`), the theme toggle and Log out. Below 52rem it becomes a top
bar; "Menu" targets the fixed `#menu` anchor and CSS opens the panel with
`#menu:target ~ .shell` — no JS, no scroll jump. `login.html` overrides
`{% block body %}` to render without the shell.

`webui/__init__.py::create_app` owns everything cross-cutting (secret key,
cookie flags, CSRF guard, security headers/CSP, per-request DB connection, the
sidebar health badge and activity) and registers one blueprint per area: `playlists`
(dashboard, playlist page, playlist mutations), `tracks` (track page,
retry/re-tag, interactive search/grab), `wanted` (wanted, history, blocklist),
`health` (library health report, scan/quarantine/ignore), `library` (rename preview/apply),
`queue` (live slskd transfers, cancel), `auth` (optional login), `settings`
(settings, notification tests), `system` (file, logs, activity, healthz, status, tasks).
Endpoints are blueprint-qualified — templates use `url_for('playlists.dashboard')`,
not `url_for('dashboard')`. URLs are pinned by
`test_url_map_is_unchanged_by_the_blueprint_split`.

Routes:
- `GET /` — dashboard: library totals, playlist rows with level meters, health summary (the `/system/status` checks) and recent cycles (htmx-refreshed every 15s as one swap); with no playlists the empty state is the add-playlist form
- `GET /playlist/<id>` — track list with status filter + `?q=` search
- `GET /track/<pid>/<tid>` — per-track state, search history with rejection reasons, persistent history, rejected filenames, interactive search
- `POST /track/<pid>/<tid>/search` · `GET /track/<pid>/<tid>/search` (htmx partial, polls while running) · `POST /track/<pid>/<tid>/grab` — interactive search and manual grab. A grab must name a result of that track's own search; grabbing a rejected one renders `grab_confirm.html` and needs `force=1`
- `GET /wanted` · `POST /wanted/search` — missing tracks across enabled playlists; bulk re-queue (selected, or `all=1` behind a `<details>` confirm)
- `GET /wanted/cutoff` · `POST /wanted/cutoff/search` — downloaded tracks below the quality cutoff or suspect lossless; queues upgrade checks for the daemon (selected, or `all=1`), bypassing `UPGRADE_CHECK_INTERVAL_HOURS`
- `GET /history?event=&playlist=&before_id=` — persistent events, 200 per page
- `GET /blocklist` · `POST /blocklist/<id>/delete` · `POST /blocklist/ban-user`
- `GET /library-health?problem=&playlist=&ignored=` · `POST /library-health/scan` · `POST /library-health/quarantine` (`only=pid:tid` or checked `tracks`) · `POST /library-health/ignore[?undo=1]` — scan findings with evidence; scan and quarantine are queued for the daemon
- `GET /library/rename?playlist=` · `POST /library/rename` — old → new names for the current `FILE_NAME_TEMPLATE`, per playlist. A POST without `confirm=1` renders `rename_confirm.html` (the no-JS confirm step); with it, the selected renames are queued for the daemon. Names are recomputed server-side; the form carries only `pid:tid` keys
- `GET /settings` — grouped, validated tunables · `POST /settings/quality` — the quality profile editor (checkbox + numeric order per quality, cutoff select, upgrades toggle; validated as a whole)
- `GET /logs` · `GET /logs.json?since=&limit=` · `GET /activity.json` — live log tail and current daemon phase
- `GET /file?rel=` — serves a downloaded file for the in-browser audio preview; `rel` is resolved against the playlists root and re-checked with `commonpath` after symlink normalisation
- `GET /healthz` — JSON health (schema version, heartbeat age, reason, and `checks`; status code from `ok` only)
- `GET /system/status` — checks, version, uptime, schema, DB size, disk space, backups (+ Backup now)
- `GET /system/tasks` · `POST /system/tasks/<name>/run` (`next=status` returns to the status page) — scheduled tasks and Run now
- `GET /queue` (htmx-polled every 3 s) · `POST /queue/cancel` (`username`, `id`, optional `blocklist=1`)
- `GET /login` · `POST /login` · `POST /logout` — only meaningful when UI auth is configured
- `POST /playlists` · `POST /playlist/<id>/{toggle,delete,refresh}` (delete requires `confirm=1`, sent by the dashboard's `<details>` confirm) · `POST /track/<pid>/<tid>/retry` · `POST /track/<pid>/<tid>/retag` · `POST /settings/test-notification/<ntfy|webhook|subsonic>`

**Only the daemon thread downloads, moves files or imports.** The interactive
search runs on a UI background thread with its own slskd client (not the
daemon's shared session) and a blocklist snapshot, and never writes. A grab is
queued in `runtime_state`; so are quarantines, renames and Cutoff-unmet
searches. The daemon drains all four (`daemon._drain_queues`, in that order)
at the top of each cycle and after each playlist. "Scan library" only sets the
`_library_scan_pending` settings flag that `daemon._run_library_scan` reads
after each playlist (small step) and at the end of the cycle; "Run now" only
sets `tasks.queued_at`. The queue page's Cancel is the one slskd write the UI
makes (own `new_client`, 5 s timeout).

**Two constraints any new UI code must respect:**
1. **Every POST needs `csrf_token()` in its form** — the app-level `before_request` guard (it covers every blueprint) rejects tokenless requests with 400.
2. **No inline `<script>`** — the CSP is `script-src 'self'`. The theme toggle, the log tail, toasts and the sidebar activity line live in `static/theme.js`, `static/logs.js`, `static/toast.js` and `static/shell.js` for exactly this reason. Inline handlers fail silently in the browser, not in tests.

Feedback: `helpers.notify_user(message, category)` — an htmx request gets a
toast (`HX-Trigger: {"toast": {"items": [...]}}`, added in `create_app`'s
after_request, rendered by `toast.js`, text only); anything else gets a flash.
htmx forms keep `method`/`action`, so they work as plain POST + redirect too.
An htmx action route renders the page it would redirect to (the form's
`hx-select` picks the fragment) instead of redirecting.

### Security boundary

**The UI has no authentication by default.** Compose binds it to loopback;
exposing it to a LAN means setting `UI_AUTH_USERNAME` + `UI_AUTH_PASSWORD`
(below) or a reverse proxy with auth in front. Either way the browser is the
confused deputy, so:

- **Every mutating route requires a session-backed CSRF token.** Loopback
  binding does not mitigate CSRF — the browser is inside the trust boundary. A
  token is used rather than an Origin/Referer check so reverse-proxy
  deployments keep working. Templates render it via `csrf_token()`.
- The Flask secret key comes from `UI_SECRET_KEY`, else a generated key
  persisted in the `settings` table under `_ui_secret_key` (not in
  `SETTINGS_SPEC`, so it never renders on the settings page). It must be stable
  across restarts or CSRF tokens in open pages break.
- Session cookie is HttpOnly + SameSite=Lax; set `UI_COOKIE_SECURE=1` when a
  proxy terminates TLS (forcing it would break plain-http loopback).
- CSP plus `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`.
- **Optional login** (`webui/auth.py`): on when both a username and a password
  are set (env, or /settings). The password is only ever a salted werkzeug
  hash — env value hashed in memory at startup, a /settings value stored as
  `_ui_auth_password_hash` (wins over env). A before_request guard (after the
  DB opens) covers every route but `/healthz`, `/login` and `static`; htmx
  requests get 401 + `HX-Redirect`. Login clears the session (no fixation),
  rate-limits 5 failures per IP per 15 min in memory (expired entries pruned,
  at most 1000 IPs, LRU; behind a proxy that is one IP unless
  `UI_TRUST_PROXY=1`, which applies werkzeug `ProxyFix(x_for=1)`), only follows local `?next=` paths, and stores a fingerprint of the
  hash so a password change logs other sessions out. Lockout recovery:
  `DELETE FROM settings WHERE key IN ('UI_AUTH_USERNAME','_ui_auth_password_hash')`.
- **Secrets in settings** (`kind` `secret`/`password`: `WEBHOOK_HEADER_VALUE`,
  `SUBSONIC_PASSWORD`, `ACOUSTID_API_KEY`, `UI_AUTH_PASSWORD`) are never rendered (password input,
  `••••`, blank keeps, explicit clear checkbox) and never logged. Notification
  failures log the HTTP status or the exception *type* only
  (`notifications.safe_error`): requests' messages contain the full URL, and
  webhook/Subsonic URLs carry tokens.
- **`/logs` exposes the daemon's log tail** to anyone who can reach the UI
  (no auth by default). Keep credentials out of log messages — that page is the
  easiest way for them to leak if the UI is ever exposed beyond loopback.
- **`.dockerignore` is load-bearing.** The Dockerfile does `COPY . /app/`;
  without it, a local `docker compose up --build` bakes `.env`, the production
  DB, the music library and slskd's keys into image layers. CI asserts none of
  those paths exist in the built image.

Verified-and-mitigated (do not "fix" again without reading the reasoning):
`sanitize_table_name` collapses every non-word character to `_`, so no quote,
semicolon or comment delimiter can reach a table-name f-string — the dynamic
SQL is **not** injectable. Jinja autoescaping neutralises Spotify-supplied
metadata in templates. Peer-supplied filenames never reach a local path
unnormalised.

### Operations (Tier 6)

- **Scheduler** (`tasks.py`, `db/tasks.py`, schema v9 `tasks` table). A
  registry of `Task(name, label, interval)`: `spotify_sync` (every cycle),
  `library_scan` (`LIBRARY_SCAN_INTERVAL_HOURS`, or on demand),
  `quality_backfill` (every cycle), `recycle_purge` (daily when retention >
  0), `db_backup` (daily when `BACKUP_RETENTION` > 0), `housekeeping`
  (daily), `db_integrity` (daily `PRAGMA quick_check`), `health_checks`
  (5 min). The daemon maps names to functions in `daemon.SCHEDULED` (the
  cycle-driven three are recorded where they run) and records every run
  (last run, duration, result, ok). "Run now" sets `queued_at` only when it
  is NULL — repeated clicks collapse into one run; `library_scan` uses its
  own `_library_scan_pending` flag instead. A failing task is recorded, never
  raised. No general command framework, on purpose.
- **Health checks** (`healthchecks.py`), each `{name, status: ok|warn|error,
  message}`. Local, run per request (cheap): `downloads_dir`/`playlists_dir`
  (exist + writable), `disk_space` (`MIN_FREE_SPACE_GB`), `heartbeat`,
  `last_cycle` (warn after 48 h — backlog cycles are long), `flac_binary`
  (when the lossless check is on), `fpcalc_binary` (when AcoustID is on), `db_integrity` (the daily task's last
  result), `ui_auth` (warn: bound beyond loopback with no login — the
  in-container 0.0.0.0 default included, since only the port mapping decides
  reachability). Remote, daemon only (`refresh_remote`, uses the daemon's
  client): `slskd` (connected + logged in), `spotify` (token fetch). Messages
  carry exception *types*, never their text. /healthz's `ok` and status code
  are unchanged (schema + heartbeat); `checks` is informational.
- **Notifications** (`notifications.py`). History events (grabbed, imported,
  upgraded, download_failed, import_rejected, quarantined) arrive through
  `db.add_history_listener`; the daemon `emit`s playlist_synced, cycle_summary
  (only when something was added/downloaded/failed), health_issue and
  health_restored (only on a status change; the last statuses persist in
  `_health_state`, so a restart is silent). Events queue in memory and the
  daemon `flush`es after each playlist, after health checks and at the end of
  a cycle; history events are batched per (event, playlist), 25 tracks listed.
  Providers: ntfy, webhook (`{event, ts, data}` JSON, optional header, no
  redirects), each with its own event list; 10 s timeout; a failure pauses
  that provider (1 min doubling to 1 h, events dropped meanwhile). Subsonic
  `startScan` (salted token, never the password) runs once per cycle and only
  if something was imported or upgraded since the last scan. The Test buttons
  bypass queue and backoff.
- **Queue page** (`webui/queue.py`): `get_all_downloads` with a per-request
  `new_client(timeout=5)`; rows are joined to tracks via
  `runtime_state.get_current_transfer()` (set by `grab_candidate` while it
  waits) and recent grabbed/download_failed history. Cancel → slskd
  `cancel_download`; the waiting daemon sees "Completed, Cancelled" (not a peer
  fault). Cancel + blocklist adds the file slskd reports for that id. Pending
  UI requests are shown with `runtime_state.peek_*` (non-consuming).
- **Backups and housekeeping** (`backup.py`). `create_backup`:
  `conn.backup()` into `<db dir>/backups/playlist_tracks-YYYYMMDD-HHMMSS.db.partial`,
  `journal_mode=DELETE`, `integrity_check`, then rename. Backups hold the
  settings table (secrets, login hash, `_ui_secret_key`): the dir is 0700 and
  each file is created 0600 before SQLite writes to it. Retention deletes only
  names matching that pattern. `housekeeping`: history prune, VACUUM when ≥ 25%
  of ≥ 1000 pages are free, `PRAGMA optimize`, and deletes only our own
  expired temp files (artwork `.fail` past TTL, `.tmp`, backup `.partial`).
  Partial files in slskd's `incomplete/` are **reported only** — slskd owns
  them. Nothing here touches library files.

### State machine per track

`downloaded`, `attempts`, `suspended_until`, `path`, `last_upgrade_check`, `duration_ms` (Spotify, v5), `isrc` (Spotify, v6), `quality` (the file's quality key, v7; NULL = not read yet, `''` = unreadable).

1. New Spotify track → row inserted with `downloaded=0`.
2. `startup_check` (one-shot) matches against files already on disk.
3. `get_pending_tracks` returns rows where `downloaded=0` AND suspension elapsed
   AND the track is still in the Spotify playlist (`position` not NULL; the
   sync NULLs it for rows that left, never on an empty fetch).
4. On failure, `update_download_status(success=False)` increments `attempts`; at `MAX_ATTEMPTS_BEFORE_SUSPEND` (2) the row is suspended for 2 days.
5. On verified success, `clear_tried_entries` deletes that track's rows from
   `pl_<…>_tried`, so a filename rejected once isn't blacklisted forever.
6. **Blocklist policy.** Every failure goes to the track's `_tried` list and
   history. Only a *definitive peer-file fault* also adds the peer file to the
   global `blocklist` (which survives retries and success): slskd reporting the
   transfer failed/errored/rejected/aborted (`candidate["peer_fault"]`), or a
   post-download rejection of the file itself — no usable tags, unreadable
   audio, a real length far from what the peer advertised, or a 24-bit file
   that is padded 16-bit audio (`padded_16`, an exact test). A `fake` or
   `upsampled` spectrum verdict deletes the file and goes to `_tried` + history
   only: those rest on ~3-5 dB margins, and a false positive must cost one track
   a re-search, not ban a good file for every track. Our wait timeout,
   "Queued, Remotely" stalls, slskd not listing the transfer yet, a file not
   found afterwards, a wrong-track mismatch ("no match"/"low score"/filename or
   Spotify-duration miss, a fingerprint mismatch), shutdown and reconcile never blocklist: the same file
   can be right for another track, and a global ban would hide it there.
7. **Completion grace.** slskd can report "Completed, Succeeded" while the file
   is still under `/downloads/incomplete/`. `find_file_in_downloads` never
   searches `incomplete`, and `wait_for_completion` polls for the finished file
   for up to `COMPLETION_GRACE_SECONDS` (30 s, 1 s steps, shutdown-interruptible)
   before calling it "file not found after download".
8. A download with no title/artist tags is accepted only when the daemon knows
   the expected track AND the file's name passes the strict candidate rules
   (`matching.candidates.filename_match`, peer path preferred so its folder can supply
   the artist) AND the real (mutagen) duration is within
   `SLSKD_MAX_DURATION_DIFF_SECONDS` of Spotify's. Unknown durations, or the
   setting at 0, mean reject.
9. A manual grab that fails does not increment `attempts`.
10. **Quarantine** (`library.health.quarantine_track`, daemon only, requested
    from /library-health): the file moves to
    `<playlists_root>/.quarantine/<table>/<basename>` (" (2)" etc. on a
    collision; never deleted), the row goes back to `downloaded=0` with no path,
    attempts or pause, its basename joins `_tried`, its `file_checks` row is
    dropped and history records `quarantined`. The quarantine dir is outside
    every `<root>/<table>` that `startup_check` indexes and the scan walks DB
    rows, so nothing re-imports it. Purging is manual (README). The request
    carries the path the operator saw flagged: if the row points at another
    file by the time the daemon runs, or the file resolves (realpath +
    commonpath) outside the playlists root, nothing moves and history records
    `quarantine_skipped` with the reason.
11. **Replaced files are never deleted.** When an upgrade or a manual grab
    lands on the track, the previous file moves to
    `<playlists_root>/.quarantine/<table>/replaced/` (collision-safe) and
    history records `replaced_file` (`library.health.retire_replaced_file`).
    A file outside the playlists root is left in place. The retirement time
    goes to the `recycle_bin` table (`db.recycle`), not the file's mtime.
12. **Recycle bin vs quarantine.** `.quarantine/<table>/replaced/` is the
    recycle bin: with `RECYCLE_BIN_RETENTION_DAYS` > 0, the `recycle_purge` task
    (daily, last run in the `tasks` table) deletes files there retired more
    than N days ago (`health.purge_recycle_bin`, history `recycle_purged`,
    symlinks not followed). Retention is read from `recycle_bin.retired_at`,
    never mtime: a file with no record is registered as retired on first
    sight, so a failed record can only delay a purge, never hasten it. Files the operator quarantined (`.quarantine/<table>/` itself)
    are **never** purged automatically. Default 0 keeps everything.
13. **Naming.** `FILE_NAME_TEMPLATE` names *newly imported* files only
    (`process_downloaded_file`, `link_existing_copy`); existing files change
    only via /library/rename. Tokens: `{artist} {title} {album} {album_artist}
    {track} {disc} {year} {playlist_index} {isrc} {quality} {original_filename}`,
    numeric ones with a pad width (`{track:02}`); the extension is the file's
    own. The default `{original_filename}` returns the peer basename
    **untouched** (exactly the pre-template behaviour). Other templates are
    sanitised like Lidarr's `CleanFileName`: `: `→` - `, `:`→`-`, `/ \`→`+`,
    `?`→`!`, `*`→`-`, `< > | "` and control chars dropped, CON/NUL/COM1…
    get `_`, leading/trailing dots and spaces trimmed, 200-byte cap. Empty
    tokens don't leave dangling ` - `. Every placement in the library — import,
    link, rename — goes through `utils.free_path`: **nothing is overwritten**
    (" (2)"); before Tier 5 a same-named import replaced the existing file.
14. **Cross-playlist dedupe** (`library.acquire.link_existing_copy`, first step
    of `handle_track_download`): a pending track whose Spotify id — else ISRC —
    is downloaded in another catalogued playlist is hardlinked
    (`LINK_MODE=hardlink`; copy on EXDEV/unsupported), copied (`copy`) or
    downloaded as before (`off`). The source file must pass
    `health.identity_problem` first (name + Spotify length; a downloaded source
    row proves nothing — legacy imports and the old reconcile put wrong songs
    on rows and linking spread them). The row gets its own path, the source's
    quality, history `linked`. A hardlink is an independent name: quarantine,
    replace, rename and the scan all act on the row's own path, so one
    playlist's copy never affects another's (`tests/test_link.py`).
    **Exception: tags.** A hardlink shares its data, so Re-tag (or any tag
    write) on one playlist's name changes every playlist's copy. That is
    benign — linked rows are the same track (Spotify id or ISRC), so the tags
    are identical — and it is why `link_existing_copy` doesn't re-tag. With
    `LINK_MODE=copy` each copy is tagged independently.
15. **Playlist files.** After each playlist pass `<root>/<table>/<playlist
    name>.m3u8` (UTF-8 `#EXTM3U`, `#EXTINF:<s>,Artist - Title`, relative paths,
    Spotify order from the v8 `position` column, downloaded rows only) and
    `cover.jpg` (Spotify playlist image, `playlists_meta.cover_url`) are
    rewritten when changed (`WRITE_M3U`, `WRITE_PLAYLIST_COVER`). A
    `#SPOTIFY-SLSK:<playlist id>` line lets a renamed playlist remove its own
    old m3u8 (name compared case-insensitively); an m3u8 without the marker is
    never overwritten (ours goes to `<name> (spotify-slsk).m3u8`). The cover is
    written as cover.jpg/cover.png by content and replaced only when it still
    has the sha256 we last wrote (`_playlist_cover_sha256:<id>` setting). `startup_check` indexes
    audio extensions only and scan/rename work from DB rows, so neither file
    is ever matched.

Files enter via the shared `/downloads` volume, then move to `/playlists/<table>/` after tagging.

### Environment knobs

Deploy-time / infra (env only):
- `SPOTIPY_CLIENT_ID`, `SPOTIPY_CLIENT_SECRET`, `SLSKD_API_KEY`
- `SLSKD_HOST_URL`, `SLSKD_URL_BASE`, `SLSKD_DOWNLOADS_DIR`, `SLSKD_PLAYLISTS_DIR`
- `CYCLE_INTERVAL_SECONDS` (300), `CYCLE_ERROR_BACKOFF_SECONDS` (60), `SLSKD_HTTP_TIMEOUT` (30)
- `HEARTBEAT_FILE`, `HEARTBEAT_STALE_SECONDS`
- `LOGLEVEL`, `LIB_LOGLEVEL`, `TIMEZONE`
- `PUID`/`PGID` (compose user override; the image itself is `USER 1000:1000`)
- `UI_ENABLED` (1), `UI_BIND_ADDR` (0.0.0.0), `UI_PORT` (8000), `UI_SECRET_KEY`, `UI_COOKIE_SECURE` (0), `UI_TRUST_PROXY` (0)
- `UI_AUTH_PASSWORD` — env form of the login password (hashed in memory; a
  password saved on /settings wins)
- `SPOTIFY_PLAYLIST_URLS` — read **only on first boot** to seed the DB

UI-editable (env is a default; DB override wins). All are validated on save —
see `SETTINGS_SPEC` and `validate_setting` in `spotify_slsk/config.py`:
- `MIN_MATCH_SCORE` (0.62), `SLSKD_MIN_PEER_UPLOAD_SPEED` (0),
  `SLSKD_MIN_EFFECTIVE_MP3_KBPS` (280), `SLSKD_EARLY_STOP_RESPONSES` (20),
  `SLSKD_MAX_DURATION_DIFF_SECONDS` (15; 0 disables the duration filter and the
  untagged fallback), `SLSKD_WAIT_TIMEOUT` (60), `HISTORY_RETENTION_DAYS` (90,
  pruned by the daily housekeeping task), `UPGRADE_CHECK_INTERVAL_HOURS` (168),
  `LOSSLESS_CHECK_ENABLED` (1, kind `bool`), `LOSSLESS_FAKE_CUTOFF_HZ` (19500),
  `LOSSLESS_MIN_DROP_DB` (15), `LIBRARY_SCAN_INTERVAL_HOURS` (0 = manual only),
  `ACOUSTID_ENABLED` (1, kind `bool`), `ACOUSTID_API_KEY` (empty = off; `secret`),
  `REQUIRED_TERMS` / `IGNORED_TERMS` (empty; kind `terms`), `EMBED_COVER_ART` (1),
  `FILE_NAME_TEMPLATE` (`{original_filename}`; kind `template`, unknown token →
  error, example rendered on /settings), `LINK_MODE` (hardlink; kind
  `choice:hardlink|copy|off`), `WRITE_M3U` (1), `WRITE_PLAYLIST_COVER` (1),
  `RECYCLE_BIN_RETENTION_DAYS` (0 = keep forever), `BEATPORT_ENABLED` (1, kind
  `bool`; conftest forces it off — tests/test_beatport.py turns it on with
  `requests.get` mocked on the module), `FLARESOLVERR_URL` (empty; kind `url`)
- Notifications: `NTFY_URL`, `NTFY_TOPIC` (kinds `url`/`text`; env still
  works as the default), `NTFY_EVENTS` (playlist_synced, cycle_summary,
  health_issue, health_restored), `WEBHOOK_URL`, `WEBHOOK_HEADER_NAME` (kind
  `header`), `WEBHOOK_HEADER_VALUE` (`secret`), `WEBHOOK_EVENTS` (all; kind
  `events`), `SUBSONIC_URL`, `SUBSONIC_USERNAME`, `SUBSONIC_PASSWORD` (`secret`)
- System: `UI_AUTH_USERNAME`, `UI_AUTH_PASSWORD` (kind `password`: stored as
  `_ui_auth_password_hash`, never as itself), `MIN_FREE_SPACE_GB` (5; 0 = off),
  `BACKUP_RETENTION` (7; 0 = no automatic backups, nothing deleted)
- `QUALITY_PROFILE` — JSON, **not** in `SETTINGS_SPEC` (own form, so the main
  form never clears it); validated by `matching.quality.make_profile`.
- `SLSKD_PREFERRED_FORMATS` — **deprecated**: only seeds the first profile
  (`ensure_quality_profile` drops its DB override; the env var logs a warning
  every boot). `library/reconcile.py` still reads the env var for which local
  extensions `startup_check` indexes — unchanged on purpose.

Every `SETTINGS_SPEC` key must be placed in a group in `settings.html`: the
form clears every key it doesn't send (`test_every_setting_is_rendered`).

The MP3 floors are two rules: an MP3 whose reported (or filename-inferred)
bitrate is known and below 320 is **always** rejected (hardcoded, by design);
`SLSKD_MIN_EFFECTIVE_MP3_KBPS` only bounds the size/duration-derived bitrate.

`SLSKD_MAX_RETRIES` was removed: it was refreshed every cycle and exposed in the
UI, but nothing ever read it, and neither did the `max_attempts` parameter
threaded through the download call chain. The real per-track cap is
`db.MAX_ATTEMPTS_BEFORE_SUSPEND`.

### Gotchas

- **Table names come from Spotify playlist titles.** `sanitize_table_name` is lossy-but-stable; changing its output orphans existing rows. **Colliding sanitized names share a table** (`"Chill"` and `"chill"` both → `pl_chill`), which also means deleting one playlist drops the other's rows. Known, unfixed — a fix needs a migration.
- **Matchers are not unified by design.** Token rules in `matching/candidates.py` (search results, judged by file *name*) vs difflib in `matching/tracks.py` (local files / DB, judged by *tags*) serve different phases. `tracks.py` has two matchers of its own: `score_track_match` (threshold-based, gates a *destructive* accept/delete) and `_looks_like_match` (plausibility; reconcile's check of a row's *stored* path). Reconcile *relocation* and cross-playlist links use `library.health.identity_problem` instead (strict `filename_match` on the basename, artist included; Spotify's length required and the real one within `MAX_DURATION_DIFF_SECONDS`, no long-cut allowance — stricter than a download, because refusing only costs a download) — tags can't clear a library file, because every import writes the Spotify row's tags into it. Reconcile never gives one file to two rows. The differing risk profiles are why they haven't been merged. They *do* share the normalisation helpers in `matching/normalize.py` (`fold`, `ARTIST_SPLIT_RE`, `credited_names`, `version_keywords`). There is no rapidfuzz any more.
- **Wrong-song guards (do not loosen without a regression case).** ~15% of downloads once pointed at the wrong song; `tests/test_wrong_song_regressions.py` holds the real cases. The rules:
  - slskd peer paths use **backslashes** — always `remote_basename` (or `PeerFile.basename`), never `os.path.basename`. Candidates keep the full peer path in `filename` (slskd needs it to enqueue) and the real basename in `basename` (what `_tried` stores).
  - Candidate title evidence comes from the **basename only**: every expected title word (minus feat. credits, neutral words, years) must be present and make up ≥ `MIN_TITLE_COVERAGE` of the basename's title-ish words. Artist evidence must be a **whole name** (`artist_in`), and may come from the peer's folders (shares are `Artist\Album\NN - Title`). The title must also be named **outside the artist credit** (`_title_outside_credit`: artist "Don't Look Back" never makes "Don't Look Back (Movement 9)" the track "Back 2 Back"); title words that are artist words (a remixer) are exempt.
  - Artist credits split on `,` `;` `&` feat./ft. `x` (also Cyrillic `х`, `×`) vs. with and,
    a spaced ` / ` and the fullwidth `／`; a bare `/` is part of a name (AC/DC, Tri/xon).
    `score_track_match` also accepts a whole credited name inside the other side's credit
    (`artist_in`: "Wina Mochakk" for "Mochakk, Wina"). `fold` maps Ø/Æ/ß/Ł… that NFKD
    keeps. `version_tier`: any "extended" (also bare "(Extended)", underscores as spaces) is 0.
  - Versions are compared **symmetrically** (`version_keywords`: remix, dub, vip, club mix, live, acoustic, instrumental, karaoke, cover, sped up, slowed, nightcore, 8d, bootleg, rework, flip, named "X Mix"/"X Edit"...). Original/Extended Mix, Radio Edit, Album Version and Remastered are neutral so `version_tier` can still prefer the Extended Mix. **Remixers** are compared too (`version_credits`/`remixer_mismatch`, inside `version_mismatch`): the words before the last Remix/Mix/Edit/Rework/VIP/Dub of each bracket or " - " segment, neutral/version words and "'s" trimmed, split on &/and/x/,; as whole names — "Gabe" is not "Gabe Gurnsey", "Super Flu Extended Remix" is "Super Flu". Each expected segment's names must be a file segment (or all of them one segment), so a title never mismatches itself. An unbracketed segment may lead with the expected core title ("Mantra Super Flu RMX"). A side that names nobody gives no verdict.
  - `score_track_match` requires an **artist overlap** and the same version (remixer included); there is no title-only accept.
  - A download is verified against the **requested track only** (`process_downloaded_file(..., track_id=)`); it is never re-homed onto another row. Only track-less calls (reconcile) use the playlist-wide `find_closest_match`.
- **`startup_check` passes `destructive=False`** so a bad match never deletes an existing library file — regular downloads *do* delete on mismatch. There are tests pinning both halves; keep them.
- **Validated settings matter**: `config.reload` silently keeps the previous value when a stored value won't parse, so an unvalidated save would report success for a setting that never applies.
- **slskd versions.** Compose pins the slskd server at **0.26.1** (0.26 moved `global`/`groups` under `transfers` and renamed `integration` → `integrations`; README has the migration). `slskd-api==0.2.4` is a thin HTTP wrapper; the transfer-state strings come from the **server**. `Transfer.outcome` treats any `"Completed, X"` other than `"Completed, Succeeded"` as a failure (Rejected, TimedOut, Errored, Aborted, Cancelled); only Errored/Rejected/Aborted (and "failed") are a peer fault. `tests/test_slskd_contract.py` pins every production state plus 401/404/500/connection/timeout handling at every call site — run it when bumping either.
- **slskd fields are camelCase** (`bitRate`, `bitDepth`, `sampleRate`, `isVariableBitRate`, `uploadSpeed`). A lowercase `bitrate` read silently returned None for years. Read slskd JSON only through `slskd/models.py`; `tests/fixtures/slskd/` holds payloads in the real shape.
- **slskd HTTP timeout.** `new_client` passes `timeout=SLSKD_HTTP_TIMEOUT` (default 30s) to `SlskdClient`; slskd-api's default is none, and a slskd that accepts but never answers would otherwise block the daemon thread until the healthcheck restarts the container. Every slskd call is a short request, so 30s is generous.
- **SQLite WAL mode** means the DB file is always accompanied by `-wal` and `-shm` files. A hand-made copy must capture all three or run `PRAGMA wal_checkpoint(TRUNCATE)` first; the `db_backup` task uses the online backup API and writes a self-contained (rollback-journal) file, so it needs neither.
- **Tracks removed from a Spotify playlist upstream are kept locally** — the library is append-only. `tests/test_pipeline.py` pins this so a change is deliberate. A *pending* removed track is no longer searched for (user decision 2026-12: rotating "new releases" playlists shed hundreds a week, and hunting them forever was where most wrong songs came from).
- **Validation (Tier 3).** `importer/audio_check.py` decodes 3 x 10 s windows
  (middle 80%) with the `flac` CLI (WAV via stdlib), Welch-averages Hann frames
  (4096, silent frames dropped), smooths to ~170 Hz and finds the steepest drop
  above 11 kHz (mean 0.2-1 kHz below f minus 0.2-1 kHz above). `fake` also
  needs consistency: each third of the sampled audio must classify fake on its
  own with cutoffs within 1 kHz, else it is downgraded to suspect. fake /
  upsampled / padded_16 reject (only padded_16 blocklists, see Blocklist policy); suspect (19.5-20.5 kHz, MP3-320 vs brickwalled masters)
  and unknown never do. Margins are ~3-5 dB, so thresholds are settings; AAC-256
  transcodes are undetectable. Before download, `evaluate_candidates` rejects a
  16-bit FLAC under 400 kbps and demotes (`note`, sorted last within its format)
  a 24-bit >= 88.2 kHz FLAC under 1200 kbps. ISRC: equal -> overrides a low
  tag score, never a version mismatch; different -> **never rejects on its
  own** (singles/albums/remasters/compilations differ), only logged + recorded
  (`isrc_mismatch` on the `imported` event), and appended to the reason when
  another failure rejects (low score, version mismatch, real duration off via
  `_duration_off`). In the scan it is `evidence["isrc_note"]`: info only, not a
  problem, never in a bulk quarantine.
  Verdicts live in `file_checks` (one global table keyed by
  `(table_name, track_id)`, not columns on every pl_ table: one query for the
  health page, scan bookkeeping out of the track rows). Imports store theirs with
  `rules_version` 0; the scan (`health.RULES_VERSION`, bump it when the identity
  rules change) re-verifies identity and reuses an unchanged file's spectrum
  verdict. The scan is resumable without a cursor: a check matching path, size,
  mtime, RULES_VERSION and `audio_check.rules_key()` (the LOSSLESS_* thresholds +
  a logic version) is skipped, so changing a threshold and pressing Scan
  re-decodes and re-classifies. An `ignored` mark survives only while the
  file is the same. Tags can't clear a file (imports write the Spotify tags),
  so when the length is off (`_duration_off`, longer-cut allowance) the
  basename is checked with `filename_match` too: a failure flags
  `version_mismatch` or `title_artist_mismatch` ("filename: ..."); a name that only omits the artist,
  or has no words ("a.flac"), does not. Either signal alone never flags.
  A tags-only version mismatch is dropped when the file name passes `filename_match`
  (legacy imports kept peer tags that omit the remix) (RULES_VERSION 4). `filename_match` checks the version before the artist
  for this.
- **Fingerprint (AcoustID).** `importer/fingerprint.py`, on when
  `ACOUSTID_ENABLED` and `ACOUSTID_API_KEY` are set (`fingerprint.enabled()`).
  `fpcalc -json` (60 s timeout) -> POST api.acoustid.org/v2/lookup (key in the
  body only, 15 s timeout, one process-wide lock at 3 req/s, generic
  User-Agent). `judge`: recordings scoring < 0.80 are ignored; any recording
  with title >= 0.70 (difflib on folded titles, also without feat./brackets/
  " - suffix") and artist >= 0.60 (best pair of `credited_names`) and the
  same `version_keywords` -> match. A recording with a version keyword the
  expected title lacks (a remix of the original) -> mismatch; the reverse
  ("X - Live", "X - 2019 Mix" vs plain "X", same artist) -> unknown, because
  MusicBrainz keeps live/mix info in the disambiguation, not the title.
  Otherwise mismatch when a recording is the same title by an artist < 0.30 (a cover), or a
  title sharing no `expected_title_tokens` word (difflib alone scores
  unrelated titles ~0.5); the last two only when every name folds to ASCII
  (a CJK name vs its romanisation is no evidence). A mismatch whose every
  recording length contradicts the file by > max(60 s, 35 %) is a
  fingerprint collision -> unknown. Everything else, and every
  infrastructure failure (no fpcalc, network, code 4 bad key, code 14 rate
  limit), is unknown and never rejects; errors log the exception type,
  never the key. Import: last identity check before tagging, a mismatch
  rejects with "fingerprint: is '<title>' by '<artist>'" (`_tried` +
  history, never blocklist); the `imported` event carries `fingerprint`.
  Reconcile never fingerprints. Scan: problem `fingerprint_mismatch`; the
  verdict is cached in `file_checks.evidence["fingerprint"]` with the file's
  path/size/mtime and `rules` (`fingerprint.RULES_VERSION`; bump it when
  `judge` changes) - the import stores one too - and reused while all match,
  even across a health RULES_VERSION bump. A malformed AcoustID body is an
  infrastructure failure ("bad response"); an infrastructure failure is retried after
  24 h (`FINGERPRINT_RETRY_SECONDS`). With the feature on, a check without a
  usable cached verdict is not current, so adding a key and pressing Scan
  fingerprints the library. No schema change.
- **Quality (Tier 4).** `matching/quality.py` ladder, best first: FLAC 24-bit
  (one rung for every sample rate: peers mislabel rates, an upsampled CD rip
  *claims* 96 kHz, and the real defect is caught by the plausibility demotion
  and the `upsampled` verdict), FLAC 16-bit, ALAC, AIFF, WAV, MP3 320 (or
  unknown bitrate), MP3 V0, AAC 256+, OGG/Opus, AAC <256, MP3 <320. MP3 V0 and
  MP3 <320 exist only to be named: the fixed 320 floor rejects them whatever
  the profile says (user decision — a profile may only be stricter).
  `effective_quality` applies the lossless verdict: suspect → MP3 320, fake →
  MP3 <320, upsampled/padded_16 → FLAC 16-bit; a likely-upsampled candidate
  ranks as 16-bit. **Profile** (`QualityProfile`): ordered `allowed` (the
  ranking; anything else is rejected "quality not allowed by profile: X",
  checked before the 320 floor), `cutoff`, `upgrades_allowed`. `rank` puts
  disallowed qualities after every allowed one, so a disallowed file is
  always below the cutoff. **Migration** (`ensure_quality_profile`, first
  boot): each SLSKD_PREFERRED_FORMATS format becomes its rungs in format order
  (minus the floor-blocked ones, which were rejected anyway), cutoff = lowest
  allowed, upgrades **off** — the accepted set and order are unchanged and
  nothing already downloaded is "cutoff unmet" (prod `flac` → [FLAC 24-bit,
  FLAC 16-bit], cutoff FLAC 16-bit). Per-playlist profiles are not
  implemented. **Ranking** (`sort_candidates`, Lidarr's
  DownloadDecisionComparer adapted): version tier > profile index >
  likely-upsampled demotion > free upload slot (unknown = not free) > shorter queue (log2 bucket; unknown queue after every known one)
  > faster peer (log2 bucket of KiB/s) > size closest to the quality's
  `preferred_kbps`. **Upgrades** (`try_upgrade_track`, rate limit unchanged):
  a strictly better version tier at the same or a better profile quality
  (`current_quality`: a version upgrade **never lowers quality**, "lower
  quality than the current file (X)"; unknown quality of a lossless-extension
  file → lossless candidates only; unknown otherwise → as before), or — with
  `upgrades_allowed` and the effective quality below the cutoff — the same
  tier in a strictly better profile quality (`better_quality_than`); the
  suspect-lossless path is unchanged and independent of the toggle. The
  `quality` column is written on import, reset when the row's file changes,
  and backfilled lazily (at upgrade time and `health.backfill_qualities`, 500
  header reads per cycle). **Terms** apply to the full peer path right after
  the blocklist: plain terms are case-insensitive substrings (Lidarr parity:
  `live` matches `Oliver`), `/regex/` a case-insensitive search; commas inside
  a regex are kept. Paths are matched with `\` normalised to `/` (a regex
  also sees the raw path); an invalid regex in the env logs an error at import.
- **Image.** The Dockerfile `apk add`s `flac` and `chromaprint` (fpcalc) and strips numpy's bundled test
  suite; numpy (+ its OpenBLAS) is most of the ~76 MB the image grew in Tier 3.
- **Beatport** (`metadata/beatport.py`, `db/beatport.py`). No API: the
  `__NEXT_DATA__` JSON of `www.beatport.com/search/tracks?q=<first artist +
  title without brackets/feat./" - " suffix>`, the query whose queryKey
  starts with `search-tracks` (never by index). Generic User-Agent, 2 s
  throttle (shutdown-interruptible; nothing is fetched once shutting down),
  10 s timeout (keeps SIGTERM inside the 15 s stop budget), no redirects.
  Cloudflare refuses plain requests from many networks (the prod NAS gets
  403): with `FLARESOLVERR_URL` set, a 403/503 is retried through
  FlareSolverr's `POST /v1 {"cmd": "request.get"}` (60 s solve, ~10 s
  measured; a SIGTERM mid-solve only loses that search). Its `cf_clearance`
  cookie is **not** reused: it is bound to the browser's TLS fingerprint and
  a plain GET carrying it was still refused (measured). A result counts for a Spotify row
  only on an equal ISRC, or equal `expected_title_tokens` of `"<track_name>
  (<mix_name>)"`, every Spotify artist equal to a whole credited name (remixers
  included, "(OZ)" disambiguators dropped; "Above" is not "Above & Beyond") and no `version_mismatch` — never a
  guess. `lookup` (daemon thread only: `search_and_download` before the
  waterfall, `process_downloaded_file` on import) caches matches for good and
  a miss (beatport_id 0 row) for 6 h; 403/503/timeout/unparsable page caches
  nothing and backs off 30 min in memory; never raises. Uses: (1)
  `_duration_off(mix_diffs=)` — a file whose version_tier is longer than the
  Spotify title's (Extended/Original Mix) and runs more than the tolerance
  over Spotify's length must be within the tolerance of a Beatport length of
  *that* mix (`mix_lengths`: tier → seconds); unknown mix → the old "any
  longer" allowance. Only ever tightens. The track page's interactive search
  reads the cache only, and only while `BEATPORT_ENABLED`. The health scan asks Beatport
  (`lookup`, so a never-searched track is fetched) only for a file whose length is off: a
  Beatport cut within the tolerance of the file's length clears `duration_off`. (2) `file_tags`:
  BPM (integer), initial key ("G Minor" → "Gm"), genre, label, catalog
  number — from the ISRC-equal match, else the mix the file names, else any
  match, and only if those agree on BPM and key; genre, label and catalog number
  only where they all agree (compilation copies differ); absent keys are never
  written. Tags: Vorbis BPM/INITIALKEY/GENRE/LABEL/CATALOGNUMBER, ID3
  TBPM/TKEY/TCON/TPUB/TXXX:CATALOGNUMBER, MP4 tmpo/©gen + iTunes freeform
  initialkey/LABEL/CATALOGNUMBER; the track page's tag preview shows them.
- **Schema version is 10.** v10 adds the global `beatport_tracks` cache
  (`CREATE TABLE IF NOT EXISTS`, no resync; `test_v9_db_upgrades_to_v10`).
  v9 adds the `tasks` table (`CREATE TABLE IF NOT
  EXISTS`, no resync; `test_v8_database_gains_the_table_without_a_resync`).
  v8 adds the Spotify tagging columns to every
  catalogued per-playlist table — `album_artist`, `artist_names` (JSON list),
  `track_number`, `track_total`, `disc_number`, `release_date`, `album_id`,
  `cover_url`, `position` (`_TRACK_COLUMNS`; `db.SPOTIFY_COLUMNS` lists what
  the sync fills) — and `cover_url` to `playlists_meta` (ALTER guard), and
  clears snapshots so the next sync backfills them (`spotify.sync.track_fields`
  + `db.backfill_spotify_fields`, COALESCE except `position`, which follows the
  playlist order). `TestSchemaMigrations.test_v7_db_upgrades_to_v8` builds a real
  v7 DB. v7 adds `quality` to every catalogued per-playlist
  table (same `_migrate_track_columns` path, but without clearing snapshots:
  quality comes from the file, not Spotify); `TestSchemaMigrations.test_v6_db_upgrades_to_v7`
  (now `test_v6_db_upgrades_to_current`) builds a real v6 DB. v6 adds `isrc` to every catalogued per-playlist
  table at connect time and clears snapshots so the next sync backfills it
  (same mechanism as v5, `_migrate_track_columns`; now `backfill_spotify_fields`), plus `file_checks` (`CREATE TABLE IF NOT EXISTS`).
  `TestSchemaMigrations.test_v5_db_upgrades_to_v6` builds a real v5 DB. v5 (`db/connection.py::_migrate_track_columns`, run from `_ensure_schema_version`) adds `duration_ms` to every catalogued per-playlist table at connect time — not lazily in `create_table`, because the UI reads tables of playlists the daemon hasn't synced since the upgrade — and clears every stored `snapshot_id` so the next sync re-reads Spotify and backfills durations. `blocklist` and `history` are `CREATE TABLE IF NOT EXISTS`. `TestSchemaMigrations.test_v4_db_upgrades_to_v5` builds a real v4 DB. Upgrading from an older DB is automatic and tested (`TestSchemaMigrations`): the ALTER TABLE guards in `_ensure_playlists_meta_table` handle v2 DBs, `create_table` adds `last_upgrade_check` to older per-playlist tables, `CREATE TABLE IF NOT EXISTS` handles settings, and v4 added `cycle_history` (one row per completed cycle, capped to ~200 rows by `db.record_cycle`). The `tried_files` column on per-playlist tables is dead — nothing reads it; it is retained only so existing DBs need no migration.
