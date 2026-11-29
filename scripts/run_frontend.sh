#!/usr/bin/env bash
# Start the React frontend dev server (background, logs to logs/).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT/frontend"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"
mkdir -p ../logs

if curl -sf "http://127.0.0.1:${FRONTEND_PORT}/" >/dev/null 2>&1; then
  echo ">> Frontend already running on :${FRONTEND_PORT}"
else
  nohup npm run dev -- --port "${FRONTEND_PORT}" > ../logs/frontend.log 2>&1 &
  echo $! > ../logs/frontend.pid
  for i in $(seq 1 60); do
    curl -sf "http://127.0.0.1:${FRONTEND_PORT}/" >/dev/null 2>&1 && break
    sleep 0.5
  done
  echo ">> Frontend started (pid $(cat ../logs/frontend.pid), port ${FRONTEND_PORT})"
fi
echo ">> Health: http://127.0.0.1:${FRONTEND_PORT}/"
