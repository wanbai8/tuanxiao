#!/usr/bin/env bash
# ponytail: 无 Docker 时用本机 brew postgres@18；已有库则跳过
set -euo pipefail

PG_VER="${POSTGRES_BREW_VERSION:-18}"
PG_PREFIX="${HOMEBREW_PREFIX:-/opt/homebrew}/opt/postgresql@${PG_VER}"
PGDATA="${PGDATA:-${HOMEBREW_PREFIX:-/opt/homebrew}/var/postgresql@${PG_VER}}"
PG_CTL="$PG_PREFIX/bin/pg_ctl"
PSQL="$PG_PREFIX/bin/psql"
PORT="${POSTGRES_DEV_PORT:-5432}"
LOG="/tmp/tuanxiao-pg.log"

if [[ ! -x "$PG_CTL" ]]; then
  echo "未找到 $PG_CTL，请安装: brew install postgresql@${PG_VER}" >&2
  exit 1
fi

if ! pg_isready -h 127.0.0.1 -p "$PORT" &>/dev/null; then
  echo "==> 启动本机 Postgres :${PORT}"
  "$PG_CTL" -D "$PGDATA" -l "$LOG" start
  for _ in $(seq 1 30); do
    pg_isready -h 127.0.0.1 -p "$PORT" &>/dev/null && break
    sleep 1
  done
fi
pg_isready -h 127.0.0.1 -p "$PORT" || { echo "Postgres 启动失败，见 $LOG" >&2; exit 1; }

echo "==> 确保库 tuanxiao 存在"
"$PSQL" postgres -v ON_ERROR_STOP=0 -c \
  "DO \$\$ BEGIN CREATE USER tuanxiao WITH PASSWORD 'tuanxiao' CREATEDB; EXCEPTION WHEN duplicate_object THEN NULL; END \$\$;"
"$PSQL" postgres -v ON_ERROR_STOP=0 -tc "SELECT 1 FROM pg_database WHERE datname='tuanxiao'" | grep -q 1 \
  || "$PSQL" postgres -c "CREATE DATABASE tuanxiao OWNER tuanxiao;"

echo "==> 就绪 postgresql://tuanxiao:***@127.0.0.1:${PORT}/tuanxiao"
