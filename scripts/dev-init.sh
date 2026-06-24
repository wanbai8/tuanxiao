#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ ! -f config/.env ]]; then
  cp config/.env.example config/.env
  echo "已创建 config/.env，请修改 APP_SECRET / ADMIN_USERNAME / ADMIN_PASSWORD"
fi

UV="${UV:-$HOME/.local/bin/uv}"
SERVER="$ROOT/apps/server"

echo ">>> Python 虚拟环境..."
if [[ ! -d "$SERVER/.venv" ]]; then
  "$UV" venv --python 3.12 "$SERVER/.venv"
fi
  "$UV" pip install --python "$SERVER/.venv/bin/python" -e "$SERVER[dev]"

if command -v docker &>/dev/null && docker info &>/dev/null 2>&1; then
  echo ">>> 启动 Postgres + Redis..."
  docker compose -f infra/docker-compose.yml up -d postgres redis
  echo ">>> 等待 Postgres..."
  for i in {1..30}; do
    if docker exec tuanxiao-postgres pg_isready -U tuanxiao -d tuanxiao &>/dev/null; then
      break
    fi
    sleep 1
  done
  echo ">>> 数据库迁移..."
  cd "$SERVER" && .venv/bin/alembic upgrade head
else
  echo ">>> 跳过 Docker：请先启动 Docker Desktop，再执行:"
  echo "    docker compose -f infra/docker-compose.yml up -d postgres redis"
  echo "    cd apps/server && .venv/bin/alembic upgrade head"
fi

echo ""
echo ">>> 启动 API:"
echo "    cd apps/server && .venv/bin/uvicorn api.main:app --reload --port 8088"
echo ""
echo ">>> 管理端登录:"
echo "    POST http://127.0.0.1:8088/api/v1/admin/auth/login"
echo "    账号见 config/.env ADMIN_USERNAME / ADMIN_PASSWORD"
echo ""
echo ">>> 配置 API（需 Bearer JWT）:"
echo "    GET  http://127.0.0.1:8088/api/v1/admin/settings/schema"
echo "    GET  http://127.0.0.1:8088/api/v1/admin/settings"
echo "    PUT  http://127.0.0.1:8088/api/v1/admin/settings/wechat_mini"
