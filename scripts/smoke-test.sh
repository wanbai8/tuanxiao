#!/usr/bin/env bash
# ponytail: 冒烟测试；API 已运行则直接验，否则自动起库 + API
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
# shellcheck source=lib/env.sh
source "$ROOT/scripts/lib/env.sh"
VENV="$ROOT/apps/server/.venv"

fail() { echo "FAIL: $*" >&2; exit 1; }
ok() { echo "  ✓ $*"; }

api_up() {
  curl -sf "${API_URL}/health" 2>/dev/null | grep -q '"service":"tuanxiao-api"'
}

echo "==> smoke: 根 package scripts"
node -e "const s=JSON.parse(require('fs').readFileSync('package.json','utf8')).scripts; if(!s['server:dev']) process.exit(1)"
ok "package.json scripts 可读"

echo "==> smoke: admin build"
npm run admin:build >/dev/null
test -f apps/admin/dist/index.html || fail "admin dist 缺失"
ok "admin build"

echo "==> smoke: import-settings.py"
test -x "$VENV/bin/python" || fail "先运行 npm run init"
"$VENV/bin/python" -m py_compile scripts/import-settings.py
ok "import-settings.py"

STARTED_API=0
cleanup() {
  if [[ "$STARTED_API" == 1 ]]; then
    jobs -p | xargs kill 2>/dev/null || true
  fi
}
trap cleanup EXIT

if api_up; then
  ok "API 已在 :${API_PORT}"
else
  echo "==> smoke: 启动数据库"
  npm run docker:up
  npm run server:migrate >/dev/null
  ok "migrate"

  if lsof -i :"${API_PORT}" -sTCP:LISTEN -t &>/dev/null; then
    fail ":${API_PORT} 被非团效 API 占用，请改 config/.env 中 API_PORT"
  fi
  npm run server:dev &
  STARTED_API=1
  for _ in $(seq 1 30); do
    api_up && break
    sleep 1
  done
  api_up || fail "API 启动失败"
  ok "API 启动 :${API_PORT}"
fi

curl -sf "${API_URL}/docs" >/dev/null || fail "/docs 不可达"
ok "/docs"

curl -sf "${API_URL}/health" | grep -q '"status":"ok"' || fail "/health 异常"
ok "/health"

echo "PASS: 全量冒烟完成"
