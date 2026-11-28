#!/usr/bin/env bash
# Keep the public demo reachable.
#
#   ./scripts/keep-public.sh          # foreground; Ctrl-C to stop
#   nohup ./scripts/keep-public.sh > /tmp/keep-public.log 2>&1 &
#
# ngrok on a free plan drops its session when the network hiccups (we saw a DNS
# outage and, separately, roughly 1 in 4 requests failing at the edge). This
# watchdog does two things, once a minute:
#
#   1. restarts the local app if it has died
#   2. restarts the tunnel if the PUBLIC URL stops answering
#
# It dials 127.0.0.1 explicitly — never `localhost`, which resolves to ::1 on
# macOS and fails because uvicorn binds IPv4 only.
set -uo pipefail
cd "$(dirname "$0")/.."

PORT="${PORT:-8000}"
URL="${PUBLIC_URL:-https://amuser-eggbeater-evident.ngrok-free.dev}"
INTERVAL="${INTERVAL:-60}"
LOG=/tmp/keep-public.log

say() { printf '%s  %s\n' "$(date '+%H:%M:%S')" "$*" | tee -a "$LOG"; }

app_up() {
  curl -s --max-time 3 "http://127.0.0.1:$PORT/health" >/dev/null 2>&1
}

start_app() {
  say "app is down — starting it"
  nohup ./.venv/bin/python -m uvicorn conflux.api:app \
    --host 127.0.0.1 --port "$PORT" >/tmp/conflux-server.log 2>&1 &
  for _ in $(seq 1 20); do app_up && return 0; sleep 0.5; done
  say "app did not come up; see /tmp/conflux-server.log"
  return 1
}

start_tunnel() {
  pkill -f "ngrok http" 2>/dev/null
  sleep 2
  say "restarting tunnel → http://127.0.0.1:$PORT"
  if command -v caffeinate >/dev/null 2>&1; then
    nohup caffeinate -s ngrok http "http://127.0.0.1:$PORT" \
      --log=/tmp/ngrok-watch.log --log-level=warn >/dev/null 2>&1 &
  else
    nohup ngrok http "http://127.0.0.1:$PORT" \
      --log=/tmp/ngrok-watch.log --log-level=warn >/dev/null 2>&1 &
  fi
  sleep 8
}

say "watching $URL (every ${INTERVAL}s)"
fails=0
while true; do
  sleep "$INTERVAL"

  app_up || start_app || true

  code=$(curl -s -o /dev/null -w '%{http_code}' \
    -H 'ngrok-skip-browser-warning: 1' --max-time 12 "$URL/health" 2>/dev/null)

  if [ "$code" = "200" ]; then
    [ "$fails" -gt 0 ] && say "recovered after $fails failed check(s)"
    fails=0
    continue
  fi

  fails=$((fails + 1))
  say "public check failed ($code), attempt $fails"
  # two consecutive failures before restarting: a single blip usually recovers
  if [ "$fails" -ge 2 ]; then
    start_tunnel
    fails=0
  fi
done
