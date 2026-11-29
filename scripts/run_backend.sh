#!/usr/bin/env bash
# Start the mock supplier service and the ProcureFlow backend (background, logs to logs/).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

source <(grep -v '^#' .env | grep -v '^$' | sed 's/^/export /' || true) 2>/dev/null || true
BACKEND_PORT="${BACKEND_PORT:-8100}"
MOCK_SUPPLIER_PORT="${MOCK_SUPPLIER_PORT:-8102}"
mkdir -p logs data
PY="$ROOT/.venv/bin/python"

if curl -sf "http://127.0.0.1:${MOCK_SUPPLIER_PORT}/health" >/dev/null 2>&1; then
  echo ">> Mock supplier already running on :${MOCK_SUPPLIER_PORT}"
else
  nohup "$PY" mock-supplier/app/main.py > logs/mock-supplier.log 2>&1 &
  echo $! > logs/mock-supplier.pid
  for i in $(seq 1 30); do
    curl -sf "http://127.0.0.1:${MOCK_SUPPLIER_PORT}/health" >/dev/null 2>&1 && break
    sleep 0.5
  done
  echo ">> Mock supplier started (pid $(cat logs/mock-supplier.pid), port ${MOCK_SUPPLIER_PORT})"
fi

if curl -sf "http://127.0.0.1:${BACKEND_PORT}/health" >/dev/null 2>&1; then
  echo ">> Backend already running on :${BACKEND_PORT}"
else
  cd backend
  nohup "$PY" -m uvicorn app.main:app --host 127.0.0.1 --port "${BACKEND_PORT}" > ../logs/backend.log 2>&1 &
  echo $! > ../logs/backend.pid
  for i in $(seq 1 30); do
    curl -sf "http://127.0.0.1:${BACKEND_PORT}/health" >/dev/null 2>&1 && break
    sleep 0.5
  done
  cd ..
  echo ">> Backend started (pid $(cat logs/backend.pid), port ${BACKEND_PORT})"
fi
echo ">> Health: $(curl -s http://127.0.0.1:${BACKEND_PORT}/health)"
