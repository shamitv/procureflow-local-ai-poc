#!/usr/bin/env bash
# Run independent REST API functional tests against the live backend (port from BACKEND_PORT or 8100).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
exec .venv/bin/python -m pytest tests/functional/ -q "$@"
