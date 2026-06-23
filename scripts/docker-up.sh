#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/env.sh
source "$ROOT/scripts/lib/env.sh"
COMPOSE="docker compose -f $ROOT/infra/docker-compose.yml"

try_docker() {
  if command -v colima &>/dev/null && ! colima status &>/dev/null 2>&1; then
    echo "==> 启动 Colima..."
    colima start
  fi
  if [[ -z "${DOCKER_HOST:-}" ]] && [[ -S "${HOME}/.colima/default/docker.sock" ]]; then
    export DOCKER_HOST="unix://${HOME}/.colima/default/docker.sock"
  fi
  docker info &>/dev/null
}

if try_docker 2>/dev/null; then
  echo "==> Docker: postgres + redis"
  $COMPOSE up -d postgres redis
  echo "    Postgres :5433  Redis :6380"
  echo "    请确保 config/.env DATABASE_URL 指向 127.0.0.1:5433"
  exit 0
fi

echo "==> Docker 不可用，改用本机 Postgres"
bash "$ROOT/scripts/postgres-dev.sh"
echo "    请确保 config/.env DATABASE_URL 指向 127.0.0.1:5432"
