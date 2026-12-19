#!/usr/bin/env bash
# SignalLens 本地开发（bash / macOS、Linux）
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"
mkdir -p data

if [ ! -d apps/api/.venv ]; then
  python3 -m venv apps/api/.venv
  apps/api/.venv/bin/python -m pip install --upgrade pip
  apps/api/.venv/bin/python -m pip install -e "apps/api[dev]"
fi

(cd apps/api && .venv/bin/python -m alembic upgrade head)

if [ ! -d apps/web/node_modules ]; then
  (cd apps/web && npm install)
fi

apps/api/.venv/bin/python -m uvicorn signallens.main:app --app-dir apps/api/src --host 127.0.0.1 --port 8000 &
api_pid=$!
trap "kill $api_pid 2>/dev/null || true" EXIT
echo "API: http://127.0.0.1:8000 (PID $api_pid)"
cd apps/web && npm run dev