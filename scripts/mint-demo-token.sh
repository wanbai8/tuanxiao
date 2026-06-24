#!/usr/bin/env bash
# 为体验版演示生成 7 天有效 JWT，写入 apps/mini/.env.production 的 VITE_DEMO_TOKEN
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
USER_ID="${DEMO_USER_ID:-8932acca-33ea-4dfd-9982-924781e090e0}"
OPENID="${DEMO_OPENID:-ol7113cPFrBVnHsDcryLrJAN6XLw}"
HOURS="${DEMO_TOKEN_HOURS:-168}"

cd "$ROOT/apps/server"
TOKEN=$(PYTHONPATH=. .venv/bin/python - <<PY
from uuid import UUID
from shared.services.jwt_service import create_access_token
token, _ = create_access_token(
    user_id=UUID("$USER_ID"),
    openid="$OPENID",
    expire_hours=$HOURS,
)
print(token)
PY
)

ENV_FILE="$ROOT/apps/mini/.env.production"
if grep -q '^VITE_DEMO_TOKEN=' "$ENV_FILE" 2>/dev/null; then
  sed -i '' "s|^VITE_DEMO_TOKEN=.*|VITE_DEMO_TOKEN=$TOKEN|" "$ENV_FILE"
else
  printf '\nVITE_DEMO_TOKEN=%s\n' "$TOKEN" >> "$ENV_FILE"
fi

echo "已更新 $ENV_FILE"
echo "用户: $USER_ID ($OPENID)"
echo "有效期: ${HOURS} 小时"
echo "Token: $TOKEN"
