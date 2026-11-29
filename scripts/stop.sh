#!/usr/bin/env bash
# Stop backend + mock supplier services started by run_backend.sh.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
for name in frontend backend mock-supplier; do
  pidfile="$ROOT/logs/${name}.pid"
  if [ -f "$pidfile" ]; then
    pid="$(cat "$pidfile")"
    if kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
      echo ">> Stopped ${name} (pid ${pid})"
    fi
    rm -f "$pidfile"
  fi
done
