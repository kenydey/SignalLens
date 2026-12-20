#!/usr/bin/env bash
# CI 诊断：运行 pytest，失败时把日志推送到 ci-logs 分支
set +e
cd "$GITHUB_WORKSPACE/apps/api"
python -m pytest -x -q > ../pytest-ci.log 2>&1
code=$?
tail -n 150 ../pytest-ci.log
if [ "$code" -ne 0 ]; then
  git config user.email "ci@signallens.local"
  git config user.name "SignalLens CI"
  git add ../pytest-ci.log
  git commit -m "ci pytest log $(date -u +%s)" --allow-empty --quiet || true
  git push origin "HEAD:ci-logs" --force --quiet || true
fi
exit "$code"
