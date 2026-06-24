#!/usr/bin/env bash
# 守护进程：轮询微信群新消息 → 自动采集 → LLM/规则解读落库
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/env.sh
source "$ROOT/scripts/lib/env.sh"
PY="$ROOT/apps/server/.venv/bin/python"
cd "$ROOT/apps/server"

INTERVAL="${PIPELINE_INTERVAL:-60}"
EXTRA=()
if [[ "${1:-}" == "--no-llm" ]]; then
  EXTRA+=(--no-llm)
fi

echo "==> 自动解读守护（间隔 ${INTERVAL}s，Ctrl+C 停止）"
"$PY" -m worker.main --interval "$INTERVAL" "${EXTRA[@]}"
