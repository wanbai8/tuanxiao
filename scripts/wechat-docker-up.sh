#!/usr/bin/env bash
# 启动 Postgres/Redis/API + Linux 微信容器 + 密钥侧车
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
COMPOSE_BASE="$ROOT/infra/docker-compose.yml"
COMPOSE_WECHAT="$ROOT/infra/docker-compose.wechat.yml"

try_docker() {
  if docker info &>/dev/null 2>&1; then return 0; fi
  if [[ -z "${DOCKER_HOST:-}" ]] && [[ -S "${HOME}/.colima/default/docker.sock" ]]; then
    export DOCKER_HOST="unix://${HOME}/.colima/default/docker.sock"
  fi
  docker info &>/dev/null
}

if ! try_docker; then
  echo "FAIL: Docker 未运行。请先启动 Docker Desktop 或 colima。"
  exit 1
fi

echo "==> 启动全栈（DB + API + 微信容器）"
docker compose -f "$COMPOSE_BASE" -f "$COMPOSE_WECHAT" up -d --build

echo ""
echo "==> 访问方式"
echo "  微信 Web UI:  http://127.0.0.1:${WECHAT_WEB_PORT:-5800}"
echo "  API 文档:     http://127.0.0.1:${API_PORT:-8088}/docs"
echo "  密钥侧车日志: docker logs -f tuanxiao-wechat-keyagent"
echo ""
echo "首次使用：浏览器打开微信 UI → 扫码登录 → 打开任意群聊"
echo "等待 keyagent 解密成功后，collector 才能读 Linux 微信数据（见 docs/WECHAT_DOCKER.md）"
