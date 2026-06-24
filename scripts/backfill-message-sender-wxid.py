#!/usr/bin/env python3
"""用 wechat-cli timeline 回填 msg_messages.sender_external_id（已有消息无 wxid 时）。

匹配策略：
1. external_msg_id 精确匹配
2. 同群 + 昵称 + 发送时间（秒级）匹配（兼容 hash: 旧 ID）

用法（需 apps/server venv）：
  apps/server/.venv/bin/python scripts/backfill-message-sender-wxid.py --user-id <uuid> --days 30
"""
from __future__ import annotations

import argparse
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "server"))

from sqlalchemy import or_, select

from shared.db.session import get_session_factory
from shared.integrations.wechat_history import fetch_history
from shared.models.chat import Chat
from shared.models.message import Message
from shared.models.subscription import ChatSubscription


def _second_key(nickname: str, sent_at: datetime) -> tuple[str, datetime]:
    nick = nickname.strip()
    ts = sent_at.astimezone(timezone.utc).replace(microsecond=0)
    return nick, ts


def main() -> int:
    parser = argparse.ArgumentParser(description="回填消息 sender_external_id")
    parser.add_argument("--user-id", required=True)
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--limit", type=int, default=800)
    args = parser.parse_args()
    user_id = uuid.UUID(args.user_id)
    since = datetime.now(timezone.utc) - timedelta(days=args.days)

    db = get_session_factory()()
    try:
        chat_ids = list(
            db.execute(
                select(ChatSubscription.chat_id).where(
                    ChatSubscription.user_id == user_id,
                    ChatSubscription.enabled.is_(True),
                )
            ).scalars()
        )
        updated = 0
        for chat_id in chat_ids:
            chat = db.get(Chat, chat_id)
            if chat is None:
                continue
            timeline = fetch_history(chat.name, limit=args.limit, start_time=since.strftime("%Y-%m-%d"))
            by_ext: dict[str, str] = {}
            by_nick_time: dict[tuple[str, datetime], str] = {}
            for m in timeline:
                wxid = (m.sender_wxid or "").strip()
                if not wxid:
                    continue
                by_ext[m.external_msg_id] = wxid
                by_nick_time[_second_key(m.sender_nickname, m.sent_at)] = wxid

            rows = list(
                db.execute(
                    select(Message).where(
                        Message.chat_id == chat_id,
                        Message.sent_at >= since,
                        or_(Message.sender_external_id.is_(None), Message.sender_external_id == ""),
                    )
                ).scalars()
            )
            for row in rows:
                wxid = by_ext.get(row.external_msg_id, "")
                if not wxid:
                    wxid = by_nick_time.get(_second_key(row.sender_nickname, row.sent_at), "")
                if wxid:
                    row.sender_external_id = wxid
                    updated += 1
        db.commit()
        print(f"updated {updated} messages")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
