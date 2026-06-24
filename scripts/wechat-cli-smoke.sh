#!/usr/bin/env bash
# r266 wechat-cli 探活：安装、key、sessions
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/env.sh
source "$ROOT/scripts/lib/env.sh"
CLI="${WECHAT_CLI_BIN:-$HOME/.local/bin/wechat-cli}"

if [[ ! -x "$CLI" ]]; then
  CLI="$HOME/.local/share/wechat-cli/wechat-cli"
fi

if [[ ! -x "$CLI" ]]; then
  echo "FAIL: 未找到 r266 wechat-cli"
  echo "安装: curl -fsSL https://raw.githubusercontent.com/r266-tech/wechat-cli/main/scripts/install-release.sh | zsh"
  exit 1
fi

echo "==> binary: $CLI"
"$CLI" --version 2>&1 || true

echo "==> sessions (group)"
OUT="$("$CLI" sessions --limit 3 --type-filter group 2>&1)" || {
  echo "$OUT"
  echo "FAIL: sessions 命令失败。若缺 key，请运行: ~/.local/share/wechat-cli/wxkey bootstrap"
  exit 1
}

if ! echo "$OUT" | python3 -c "import json,sys; p=json.load(sys.stdin); assert p.get('ok') is True, p" 2>/dev/null; then
  echo "$OUT"
  echo "FAIL: 期望 {\"ok\":true,...} envelope"
  exit 1
fi

echo "OK: r266 wechat-cli 可用"
