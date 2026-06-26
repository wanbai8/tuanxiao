#!/usr/bin/env bash
# wechat 统一命令探活（读 sessions + 写 doctor）
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/env.sh
source "$ROOT/scripts/lib/env.sh"
WECHAT="${WECHAT_BIN:-$(command -v wechat || true)}"
WECHAT="${WECHAT:-$HOME/.local/bin/wechat}"

if [[ ! -x "$WECHAT" ]]; then
  echo "FAIL: 未找到 wechat"
  echo "安装: cd ../wechat-kit && bash scripts/install.sh"
  exit 1
fi

echo "==> binary: $WECHAT"
"$WECHAT" read status --pretty 2>&1 | head -3

echo "==> sessions (group)"
OUT="$("$WECHAT" sessions --limit 3 --type-filter group 2>&1)" || {
  echo "$OUT"
  echo "FAIL: sessions 失败。若缺 key: ~/.local/share/wechat-cli/wxkey bootstrap"
  exit 1
}

if ! echo "$OUT" | python3 -c "import json,sys; p=json.load(sys.stdin); assert p.get('ok') is True, p" 2>/dev/null; then
  echo "$OUT"
  echo "FAIL: 期望 {\"ok\":true,...} envelope"
  exit 1
fi

echo "OK: wechat 读侧可用"
