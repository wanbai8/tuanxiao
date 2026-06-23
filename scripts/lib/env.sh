# 各 dev 脚本 source；API_PORT 默认 8088（避开本机 8080 常见占用）
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
if [[ -f "$ROOT/config/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$ROOT/config/.env"
  set +a
fi
API_PORT="${API_PORT:-8088}"
API_URL="http://127.0.0.1:${API_PORT}"
