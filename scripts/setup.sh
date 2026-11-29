#!/usr/bin/env bash
# ProcureFlow one-shot setup: Python venv + backend deps + mock supplier deps + seed data.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ ! -d .venv ]; then
  echo ">> Creating virtual environment (.venv)"
  python3 -m venv .venv
fi
PY="$ROOT/.venv/bin/python"
PIP="$ROOT/.venv/bin/pip"

echo ">> Installing backend dependencies"
"$PIP" install --quiet --upgrade pip
"$PIP" install --quiet -r backend/requirements-dev.txt
"$PIP" install --quiet -r mock-supplier/requirements.txt

if [ ! -f .env ]; then
  cp .env.example .env
  echo ">> Created .env from .env.example — EDIT JWT_SECRET before any real deployment"
fi

mkdir -p data screenshots reports docs

echo ">> Seeding demo database"
( cd backend && "$PY" -m app.seed_data )

echo ">> Setup complete. Start services with: scripts/run_backend.sh"
