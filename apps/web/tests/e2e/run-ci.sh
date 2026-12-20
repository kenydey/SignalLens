#!/usr/bin/env bash
# CI 用：迁移 → 启动后端/前端 → Playwright E2E
set -euo pipefail
root="$(cd "$(dirname "$0")/../../../.." && pwd)"
cd "$root"
export DATABASE_URL="sqlite:///$(pwd)/data/e2e-ci.db"
mkdir -p data
rm -f data/e2e-ci.db
python -m alembic -c apps/api/alembic.ini upgrade head
python -m uvicorn signallens.main:app --app-dir apps/api/src --host 127.0.0.1 --port 8000 &
api_pid=$!
(cd apps/web && npm run dev) &
web_pid=$!
trap "kill $api_pid $web_pid 2>/dev/null || true" EXIT
for i in $(seq 1 60); do
  if curl -fsS http://127.0.0.1:8000/healthz >/dev/null 2>&1 && curl -fsS http://127.0.0.1:3000 >/dev/null 2>&1; then
    break
  fi
  sleep 2
done
cd apps/web && npx playwright test --reporter=line
