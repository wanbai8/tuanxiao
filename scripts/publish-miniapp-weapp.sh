#!/usr/bin/env bash
# 生产构建 + 上传微信小程序体验版（默认 API: https://zb.o8o.work，演示 token 见 apps/mini/.env.production）
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MINI="$ROOT/apps/mini"
export WX_PRIVATE_KEY="${WX_PRIVATE_KEY:-$ROOT/config/private.wx654cad5cc16b9668.key}"

echo "==> Upload key: $WX_PRIVATE_KEY"

if [[ ! -f "$WX_PRIVATE_KEY" ]]; then
  echo "未找到上传密钥，请复制到: $ROOT/config/private.wx654cad5cc16b9668.key"
  exit 1
fi

cd "$MINI"

if [[ ! -d node_modules/miniprogram-ci ]]; then
  echo "==> Install miniapp dependencies"
  npm install
fi

echo "==> Refresh demo token (7 days)"
bash "$ROOT/scripts/mint-demo-token.sh"

echo "==> Production build (mp-weixin)"
NODE_ENV=production npm run build:mp-weixin

echo "==> Upload to WeChat"
node scripts/publish-weapp.mjs "$@"

echo "==> Done. 登录 mp.weixin.qq.com → 版本管理 → 选最新上传版设为体验版"
