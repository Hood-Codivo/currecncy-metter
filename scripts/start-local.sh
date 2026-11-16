#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -x .venv/bin/python ]]; then
  echo 'Run: python3 -m venv .venv && .venv/bin/pip install -r backend/requirements.lock.txt' >&2
  exit 1
fi
if [[ ! -d frontend/node_modules ]]; then npm --prefix frontend ci; fi
npm --prefix frontend run build
printf '\nDashboard: http://127.0.0.1:8000\nAPI docs: http://127.0.0.1:8000/docs\nNo login required. Press Ctrl+C to stop.\n\n'
exec .venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
