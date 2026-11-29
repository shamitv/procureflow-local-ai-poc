#!/usr/bin/env bash
# Install Playwright browsers (first run) and execute the e2e suite.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT/frontend"
if [ ! -d node_modules ]; then npm install; fi
npx playwright install chromium
npx playwright test "$@"
