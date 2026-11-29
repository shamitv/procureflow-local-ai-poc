#!/usr/bin/env bash
# Container entrypoint for ProcureFlow.
# Starts the mock supplier service (loopback only) in the background, then runs
# uvicorn in the foreground so Docker signals reach this shell as PID 1 and can be
# trapped to stop both processes cleanly. Do NOT exec uvicorn here — that would
# replace the shell with uvicorn and lose the trap + mock-supplier cleanup.
set -uo pipefail

BACKEND_PORT="${BACKEND_PORT:-8100}"
MOCK_SUPPLIER_PORT="${MOCK_SUPPLIER_PORT:-8102}"

cd /app/backend || { echo "FATAL: cannot cd to /app/backend" >&2; exit 1; }

MOCK_PID=""
BACKEND_PID=""

cleanup() {
    [ -n "$BACKEND_PID" ] && kill -TERM "$BACKEND_PID" 2>/dev/null
    [ -n "$MOCK_PID" ] && kill -TERM "$MOCK_PID" 2>/dev/null
    wait 2>/dev/null
}
trap cleanup TERM INT

echo ">> Starting mock supplier on 127.0.0.1:${MOCK_SUPPLIER_PORT} (loopback only, not published)"
python /app/mock-supplier/app/main.py &
MOCK_PID=$!

# Bounded wait for the mock supplier health endpoint (up to ~15s). It is optional —
# quotations degrade gracefully without it — so a timeout here must NOT abort startup.
for i in $(seq 1 30); do
    if python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:${MOCK_SUPPLIER_PORT}/health', timeout=2)" >/dev/null 2>&1; then
        echo ">> Mock supplier healthy (pid ${MOCK_PID})"
        break
    fi
    sleep 0.5
done

echo ">> Starting ProcureFlow backend on 0.0.0.0:${BACKEND_PORT}"
python -m uvicorn app.main:app --host 0.0.0.0 --port "${BACKEND_PORT}" &
BACKEND_PID=$!

wait "$BACKEND_PID"
EXIT_CODE=$?

kill -TERM "$MOCK_PID" 2>/dev/null || true
exit "$EXIT_CODE"
