#!/usr/bin/env bash
# CI 用：构建前端静态导出 → 由 FastAPI 同源托管 → Playwright E2E（无需 next dev）
set -euo pipefail
root="$(cd "$(dirname "$0")/../../../.." && pwd)"
cd "$root"
export DATABASE_URL="sqlite:///$(pwd)/data/e2e-ci.db"
mkdir -p data
rm -f data/e2e-ci.db
python -m alembic -c apps/api/alembic.ini upgrade head
(cd apps/web && npm run build)
export STATIC_DIR="$root/apps/web/out"
python -m uvicorn signallens.main:app --app-dir apps/api/src --host 127.0.0.1 --port 8000 &
api_pid=$!
trap "kill $api_pid 2>/dev/null || true" EXIT
for i in $(seq 1 90); do
  if curl -fsS http://127.0.0.1:8000/healthz >/dev/null 2>&1; then
    break
  fi
  sleep 2
done
cd apps/web
PW_BASE_URL=http://127.0.0.1:8000 npx playwright test --reporter=line
