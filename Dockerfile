# Minor version pinned; the patch level floats so base-image security fixes
# land on rebuild. Must match requires-python in pyproject.toml and CI.
FROM python:3.15-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV HEARTBEAT_FILE=/tmp/heartbeat
ENV HEARTBEAT_STALE_SECONDS=900

WORKDIR /app

# flac decodes the sampled window for the fake-lossless check
# (importer/audio_check.py); without it every FLAC is judged "unknown".
# chromaprint (community repo) provides /usr/bin/fpcalc for the AcoustID
# fingerprint check (importer/fingerprint.py); without it: no verdict.
RUN apk add --no-cache flac chromaprint

# Dependencies first: this layer is cached unless requirements.txt changes,
# so an application-code edit rebuilds in seconds.
COPY requirements.txt /app/
# numpy ships ~20 MB of its own test suite; nothing imports it at runtime.
RUN pip install --no-cache-dir -r requirements.txt \
    && find /usr/local/lib/python3.12/site-packages/numpy -type d -name tests -prune -exec rm -rf {} +

COPY . /app/

# Drop root in the image itself. docker-compose overrides this with
# user: "${PUID:-1000}:${PGID:-1000}" to match the host owner of the mounted
# volumes, but anyone running the published image directly (docker run,
# Kubernetes) previously got a root process — a needlessly wide blast radius
# for a daemon that parses audio files supplied by anonymous Soulseek peers.
USER 1000:1000

# Marks container unhealthy if the main loop hasn't touched the heartbeat
# file within HEARTBEAT_STALE_SECONDS (default 15 min). The daemon touches it
# per playlist and per track, so this distinguishes "wedged" from "slow", and
# keeps it fresh while waiting for an unreachable slskd so a dependency
# outage doesn't restart us.
HEALTHCHECK --interval=60s --timeout=10s --start-period=120s --retries=3 \
    CMD [ -f "$HEARTBEAT_FILE" ] && \
        [ $(( $(date +%s) - $(stat -c %Y "$HEARTBEAT_FILE") )) -lt "$HEARTBEAT_STALE_SECONDS" ] \
        || exit 1

# Exec form (no shell) so PID 1 is python itself and receives SIGTERM
# directly — spotify_slsk.daemon installs the handler that drives the
# graceful shutdown. Run as a module so WORKDIR stays /app and the
# daemon's relative "./data/playlist_tracks.db" keeps resolving.
CMD ["python", "-m", "spotify_slsk"]
