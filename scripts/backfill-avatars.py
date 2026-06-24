#!/usr/bin/env python3
"""回填 msg_messages.sender_external_id 并同步团员头像缓存。

匹配优先级（同群）：
1. external_msg_id 精确
2. 昵称 + 发送时间（秒级）
3. 昵称 + 消息正文（去空白后精确）
4. 群成员表：nick_name / display_name / remark / alias → username

用法：
  apps/server/.venv/bin/python scripts/backfill-avatars.py --user-id <uuid>
"""
from __future__ import annotations

import argparse
import re
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "server"))

from sqlalchemy import distinct, or_, select

from shared.db.session import get_session_factory
from shared.integrations.wechat_cli_core import WechatCliError, run_cli_data
from shared.integrations.wechat_history import fetch_history
from shared.models.chat import Chat
from shared.models.message import Message
from shared.models.subscription import ChatSubscription
from shared.services.member_avatar_service import MemberAvatarService


def _second_key(nickname: str, sent_at: datetime) -> tuple[str, datetime]:
    return nickname.strip(), sent_at.astimezone(timezone.utc).replace(microsecond=0)


def _content_key(nickname: str, content: str) -> tuple[str, str]:
    return nickname.strip(), (content or "").strip()


def _member_name_map(chat_name: str) -> dict[str, str]:
    """昵称/备注 → wxid（username）。"""
    try:
        data = run_cli_data(["members", chat_name, "--limit", "500"], timeout=120)
    except WechatCliError:
        return {}
    rows = data.get("members") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        return {}
    out: dict[str, str] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        wxid = (row.get("username") or "").strip()
        if not wxid:
            continue
        for key in ("nick_name", "display_name", "remark", "alias"):
            name = (row.get(key) or "").strip()
            if name and name not in out:
                out[name] = wxid
    return out


_LOCAL_ID_RE = re.compile(r"local_id=(\d+)")


def _local_id_from_content(content: str) -> str | None:
    m = _LOCAL_ID_RE.search(content or "")
    if m:
        return f"local:{m.group(1)}"
    return None


def backfill_wxids(db, user_id: uuid.UUID, *, days: int, limit: int) -> int:
    since = datetime.now(timezone.utc) - timedelta(days=days)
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

        timeline = fetch_history(
            chat.name,
            limit=limit,
            start_time=since.strftime("%Y-%m-%d"),
        )
        by_ext: dict[str, str] = {}
        by_nick_time: dict[tuple[str, datetime], str] = {}
        by_nick_content: dict[tuple[str, str], str] = {}
        for m in timeline:
            wxid = (m.sender_wxid or "").strip()
            if not wxid:
                continue
            by_ext[m.external_msg_id] = wxid
            by_nick_time[_second_key(m.sender_nickname, m.sent_at)] = wxid
            body = (m.content or "").strip()
            if body:
                by_nick_content[_content_key(m.sender_nickname, body)] = wxid

        member_names = _member_name_map(chat.name)

        rows = list(
            db.execute(
                select(Message).where(
                    Message.chat_id == chat_id,
                    or_(Message.sender_external_id.is_(None), Message.sender_external_id == ""),
                )
            ).scalars()
        )
        for row in rows:
            wxid = by_ext.get(row.external_msg_id, "")
            if not wxid:
                wxid = by_nick_time.get(_second_key(row.sender_nickname, row.sent_at), "")
            if not wxid:
                body = (row.content or "").strip()
                if body:
                    wxid = by_nick_content.get(_content_key(row.sender_nickname, body), "")
            if not wxid:
                local_ext = _local_id_from_content(row.content or "")
                if local_ext:
                    wxid = by_ext.get(local_ext, "")
            if not wxid:
                local_ext = row.external_msg_id.strip()
                if local_ext.startswith("local:"):
                    wxid = by_ext.get(local_ext, "")
            if not wxid:
                nick = row.sender_nickname.strip()
                wxid = member_names.get(nick, "")
            if wxid:
                row.sender_external_id = wxid
                updated += 1
    db.commit()
    return updated


def sync_all_avatars(db) -> tuple[int, int]:
    wxids = {
        (w or "").strip()
        for w in db.execute(
            select(distinct(Message.sender_external_id)).where(
                Message.sender_external_id.isnot(None),
                Message.sender_external_id != "",
            )
        ).scalars()
        if w
    }
    svc = MemberAvatarService(db)
    cached = svc.sync_wxids(wxids)
    return len(wxids), cached


def main() -> int:
    parser = argparse.ArgumentParser(description="回填 wxid 并同步头像")
    parser.add_argument("--user-id", required=True)
    parser.add_argument("--days", type=int, default=120)
    parser.add_argument("--limit", type=int, default=3000)
    args = parser.parse_args()
    user_id = uuid.UUID(args.user_id)

    db = get_session_factory()()
    try:
        wxid_updates = backfill_wxids(db, user_id, days=args.days, limit=args.limit)
        total_wxids, cached = sync_all_avatars(db)
        print(f"wxid_updated={wxid_updates}")
        print(f"distinct_wxids={total_wxids} avatars_cached={cached}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
