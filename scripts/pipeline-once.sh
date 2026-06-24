#!/usr/bin/env bash
# 采集 + 解析一轮（完整闭环单次执行）
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/env.sh
source "$ROOT/scripts/lib/env.sh"
PY="$ROOT/apps/server/.venv/bin/python"
cd "$ROOT/apps/server"

echo "==> 1/2 采集消息"
"$PY" -m collector.main --once

echo "==> 2/2 解析落库（LLM 主路径，规则兜底）"
"$PY" -m analyzer.main --once

echo "==> 完成"
