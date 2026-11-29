#!/usr/bin/env bash
# Run the concurrent load / financial-integrity test against the live backend.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
exec .venv/bin/python tests/load/load_test.py "$@"
