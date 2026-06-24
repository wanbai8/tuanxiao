#!/usr/bin/env bash
# 清理误解析 + 重跑近 7 天消息（Cursor Agent 主路径）
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DAYS="${1:-7}"
cd "$ROOT/apps/server"

echo "==> 清理可疑 order_lines（近 ${DAYS} 天）"
PYTHONPATH=. .venv/bin/python -m analyzer.purge_bad_lines --since "$(date -v-${DAYS}d +%Y-%m-%d 2>/dev/null || date -d "${DAYS} days ago" +%Y-%m-%d)"

echo "==> Agent 重解析近 ${DAYS} 天 skipped/failed"
PYTHONPATH=. .venv/bin/python -m analyzer.main --once --days "$DAYS"

echo "==> 完成"
