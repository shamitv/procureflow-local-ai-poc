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
  echo ">> Created .env from .env.example"
fi

# Ensure JWT_SECRET is real — regenerate if missing or a known placeholder
JWT_CURRENT="$(grep -E '^JWT_SECRET=' .env | head -1 | cut -d= -f2- || true)"
if [ -z "${JWT_CURRENT//[[:space:]]/}" ] || [ "$JWT_CURRENT" = "change-me-in-production-use-a-long-random-string" ] || [ "${JWT_CURRENT,,}" = "change-me" ] || [ "${JWT_CURRENT,,}" = "secret" ] || [ "${JWT_CURRENT,,}" = "changeme" ]; then
  NEW_SECRET="$(openssl rand -hex 32)"
  "$PY" - "$ROOT/.env" "$NEW_SECRET" << 'PYEOF'
import sys, pathlib
p = pathlib.Path(sys.argv[1])
secret = sys.argv[2]
lines = p.read_text().splitlines() if p.exists() else []
out, replaced = [], False
for line in lines:
    if line.strip().upper().startswith("JWT_SECRET="):
        out.append(f"JWT_SECRET={secret}")
        replaced = True
    else:
        out.append(line)
if not replaced:
    out.append(f"JWT_SECRET={secret}")
p.write_text("\n".join(out) + "\n")
PYEOF
  echo ">> Generated a fresh random JWT_SECRET in .env (do NOT commit it)"
fi
chmod 600 .env
echo ">> .env permissions set to 600"

mkdir -p data screenshots reports docs

echo ">> Seeding demo database (destructive — opt-in via PROCFLOW_ALLOW_SEED)"
( cd backend && PROCFLOW_ALLOW_SEED=true "$PY" -m app.seed_data )

echo ">> Setup complete. Start services with: scripts/run_backend.sh"
