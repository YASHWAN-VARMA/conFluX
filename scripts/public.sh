#!/usr/bin/env bash
# Serve conFluX on a permanent public URL.
#
#   ./scripts/public.sh            # uses your ngrok dev domain
#   ./scripts/public.sh --local    # just the tunnel, server already running
#
# One-time setup (5 minutes, free, no card):
#   1. sign up at https://dashboard.ngrok.com/signup
#   2. copy your authtoken from https://dashboard.ngrok.com/get-started/your-authtoken
#        ngrok config add-authtoken <TOKEN>
#   3. run this script. The URL is printed and never changes.
set -euo pipefail
cd "$(dirname "$0")/.."

PORT=8000
LOG=/tmp/conflux-server.log

if [[ "${1:-}" != "--local" ]]; then
  if ! curl -s --max-time 2 "http://127.0.0.1:$PORT/health" >/dev/null; then
    echo "→ starting the app on :$PORT"
    nohup ./.venv/bin/python -m uvicorn conflux.api:app --host 127.0.0.1 --port "$PORT" \
      > "$LOG" 2>&1 &
    for _ in $(seq 1 20); do
      curl -s --max-time 1 "http://127.0.0.1:$PORT/health" >/dev/null && break
      sleep 0.5
    done
  fi
  echo "→ app is up: $(curl -s "http://127.0.0.1:$PORT/health" | head -c 80)"
fi

if ! ngrok config check >/dev/null 2>&1; then
  echo
  echo "  ngrok is not authenticated yet."
  echo "    1. https://dashboard.ngrok.com/signup"
  echo "    2. copy the authtoken, then:  ngrok config add-authtoken <TOKEN>"
  echo "    3. re-run this script"
  exit 1
fi

echo "→ tunnel"
echo "  permanent URL: https://amuser-eggbeater-evident.ngrok-free.dev"
echo "  (keep this terminal open; Ctrl-C stops the tunnel)"
# Dial the IPv4 literal, never "localhost": on macOS that resolves to ::1 first,
# uvicorn listens on 127.0.0.1 only, and ngrok then reports "failed to open
# private leg" on roughly half its attempts — a tunnel that works intermittently.
UPSTREAM="http://127.0.0.1:$PORT"
if command -v caffeinate >/dev/null 2>&1; then
  # stop the laptop sleeping on us mid-demo
  exec caffeinate -s ngrok http "$UPSTREAM" --log=stdout --log-level=warn
fi
exec ngrok http "$UPSTREAM" --log=stdout --log-level=warn
