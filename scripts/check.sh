#!/usr/bin/env bash
# Run from a clean checkout with uv sync --frozen and npm ci already complete.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/.venv/bin:$PATH"
ruff check backend scripts/check_database.py scripts/source_index.py
python scripts/source_index.py --check
python scripts/check_database.py
node --test frontend/tests/*.test.mjs
npm --prefix frontend run typecheck
npm --prefix frontend run build
