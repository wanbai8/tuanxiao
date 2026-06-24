#!/usr/bin/env bash
# 本地开发：API + PC 管理端（各开 watch）
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/env.sh
source "$ROOT/scripts/lib/env.sh"
cd "$ROOT"

cleanup() {
  jobs -p | xargs kill 2>/dev/null || true
}
trap cleanup EXIT INT TERM

api_up() {
  curl -sf "${API_URL}/health" 2>/dev/null | grep -q '"service":"tuanxiao-api"'
}

echo "==> 团效助手 dev"
echo "    API:   ${API_URL}/docs"
echo "    Admin: http://127.0.0.1:5173"
echo ""

if api_up; then
  echo "[api] 已在 :${API_PORT} 运行，跳过启动"
  echo "[api] 后端错误日志: ${ROOT}/logs/server-dev.log  （或单独开终端: npm run server:dev）"
else
  echo "[api] 准备数据库..."
  npm run docker:up
  npm run server:migrate >/dev/null
  echo "[api] 启动 uvicorn :${API_PORT}..."
  mkdir -p "$ROOT/logs"
  echo "[api] 日志: $ROOT/logs/server-dev.log"
  npm run server:dev >>"$ROOT/logs/server-dev.log" 2>&1 &
  for _ in $(seq 1 60); do
    if api_up; then
      echo "[api] 就绪"
      break
    fi
    sleep 1
  done
  if ! api_up; then
    echo "[api] 启动超时，请检查日志" >&2
    exit 1
  fi
fi

echo "[admin] 启动 Vite..."
npm run admin:dev
