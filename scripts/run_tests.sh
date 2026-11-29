#!/usr/bin/env bash
# Run the backend pytest suite with coverage.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT/backend"
exec ../.venv/bin/python -m pytest tests/ --cov --cov-report=term-missing "$@"
