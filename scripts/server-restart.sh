#!/usr/bin/env bash
# 停止占用 API 端口的进程并重新启动后端（uvicorn --reload）
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/env.sh
source "$ROOT/scripts/lib/env.sh"

stop_port() {
  local pids
  pids="$(lsof -ti tcp:"$API_PORT" 2>/dev/null || true)"
  if [[ -z "$pids" ]]; then
    echo "==> 端口 ${API_PORT} 无运行中的 API"
    return 0
  fi
  echo "==> 停止端口 ${API_PORT} 上的进程: ${pids//$'\n'/ }"
  # shellcheck disable=SC2086
  kill $pids 2>/dev/null || true
  sleep 1
  pids="$(lsof -ti tcp:"$API_PORT" 2>/dev/null || true)"
  if [[ -n "$pids" ]]; then
    # shellcheck disable=SC2086
    kill -9 $pids 2>/dev/null || true
  fi
}

BG=false
for arg in "$@"; do
  if [[ "$arg" == "--bg" || "$arg" == "-d" ]]; then
    BG=true
  fi
done

stop_port

if [[ "$BG" == true ]]; then
  echo "==> 后台启动 API http://127.0.0.1:${API_PORT}"
  nohup bash "$ROOT/scripts/server-dev.sh" >>"$ROOT/logs/server-dev.log" 2>&1 &
  echo "    pid=$!  日志: logs/server-dev.log"
  for _ in {1..20}; do
    if curl -fsS "$API_URL/health" >/dev/null 2>&1; then
      echo "==> 已就绪"
      exit 0
    fi
    sleep 0.5
  done
  echo "==> 已启动，健康检查未在 10s 内通过，请查看日志" >&2
  exit 0
fi

echo "==> 启动 API http://127.0.0.1:${API_PORT}"
exec bash "$ROOT/scripts/server-dev.sh"
