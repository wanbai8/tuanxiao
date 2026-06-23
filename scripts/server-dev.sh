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
cd "$ROOT/apps/server"
exec "$VENV" api.main:app --reload --host 0.0.0.0 --port "$API_PORT"
