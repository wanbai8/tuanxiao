#!/usr/bin/env bash
# WechatKit 缺口 API 冒烟：health / avatars / media / voice
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib/env.sh
source "$ROOT/scripts/lib/env.sh"

BASE_URL="${WECHAT_KIT_BASE_URL:-http://127.0.0.1:8765}"
if [[ -z "${WECHAT_KIT_API_SECRET:-}" ]]; then
  CONF="${HOME}/.local/share/wechat-kit/api.conf"
  if [[ -f "$CONF" ]]; then
    WECHAT_KIT_API_SECRET="$(python3 -c "import json; print(json.load(open('$CONF'))['secret'])")"
    export WECHAT_KIT_API_SECRET
  fi
fi
if [[ -z "${WECHAT_KIT_API_SECRET:-}" ]]; then
  echo "FAIL: 设置 WECHAT_KIT_API_SECRET 或 ~/.local/share/wechat-kit/api.conf"
  exit 1
fi

cd "$ROOT/apps/server"
# shellcheck disable=SC1091
source .venv/bin/activate

export WECHAT_KIT_BASE_URL
python3 << 'PY'
import json
import os
import sys

sys.path.insert(0, ".")
from shared.integrations.wechat_kit_client import WechatKitClient
from shared.integrations.wechat_kit_config import WechatKitConfig

cfg = WechatKitConfig(
    base_url=os.environ["WECHAT_KIT_BASE_URL"],
    api_secret=os.environ["WECHAT_KIT_API_SECRET"],
)
c = WechatKitClient(cfg)
report: dict = {"health": c.health(), "avatars": None, "media": None, "voice": None}

sessions = c.sessions(limit=15).get("sessions") or []
if not sessions:
    print("FAIL: 无群聊")
    sys.exit(1)

wxid = None
for s in sessions:
    chat = s["name"]
    msgs = c.timeline(chat, limit=60).get("messages") or []
    for m in msgs:
        if not wxid and m.get("sender_wxid"):
            wxid = m["sender_wxid"]
        kind = m.get("kind")
        lid = m.get("local_id") or (m.get("id") or {}).get("local_id")
        if kind == "image" and report["media"] is None and lid:
            try:
                med = c.media(chat, int(lid))
                report["media"] = {
                    "chat": chat,
                    "local_id": lid,
                    **{k: med.get(k) for k in ("found", "acceptable", "bytes", "source")},
                }
            except Exception as exc:
                report["media"] = {"chat": chat, "local_id": lid, "error": str(exc)}
        if kind == "voice" and report["voice"] is None and lid:
            vt = c.voice_transcript(chat, int(lid), wait_sec=1)
            report["voice"] = {
                "chat": chat,
                "local_id": lid,
                "transcript_status": vt.get("transcript_status"),
                "has_text": bool(vt.get("transcript")),
            }

if wxid:
    item = (c.contact_avatars([wxid]).get("avatars") or [{}])[0]
    report["avatars"] = {k: item.get(k) for k in ("wxid", "found", "source", "bytes")}

print(json.dumps(report, ensure_ascii=False, indent=2))
if not report["avatars"] or not report["avatars"].get("found"):
    print("WARN: avatars 未命中")
if report["media"] is None:
    print("WARN: 样本群无图片消息，跳过 media")
elif report["media"].get("error"):
    print("WARN: media", report["media"]["error"])
print("OK")
PY
