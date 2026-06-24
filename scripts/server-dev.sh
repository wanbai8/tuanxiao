#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/env.sh
source "$ROOT/scripts/lib/env.sh"
VENV="$ROOT/apps/server/.venv/bin/uvicorn"
if [[ ! -x "$VENV" ]]; then
  echo "缺少 apps/server/.venv，请先运行: npm run init" >&2
  exit 1
fi
LOG_DIR="$ROOT/logs"
LOG_FILE="$LOG_DIR/server-dev.log"
mkdir -p "$LOG_DIR"
echo "==> API 日志: $LOG_FILE"
cd "$ROOT/apps/server"
exec "$VENV" api.main:app --reload --host 0.0.0.0 --port "$API_PORT" --log-level info 2>&1 | tee -a "$LOG_FILE"
