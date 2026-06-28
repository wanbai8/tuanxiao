"""按订阅群采集微信消息入库。"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from shared.integrations.wechat_history import (
    ParsedChatMessage,
    enrich_voice_transcript,
    fetch_history,
    fetch_tail,
    has_voice_transcript,
)
from shared.models.chat import Chat
from shared.models.message import Message, SyncCursor
from shared.models.subscription import ChatSubscription


@dataclass
class CollectorRunResult:
    chats_polled: int
    messages_fetched: int
    messages_inserted: int
    errors: list[str]


class CollectorService:
    def __init__(self, db: Session):
        self.db = db

    def poll_all(self, *, limit_per_chat: int = 300) -> CollectorRunResult:
        chats = self._enabled_chats()
        return self._poll_chat_list(chats, limit_per_chat=limit_per_chat)

    def poll_chats(
        self,
        chat_ids: list[uuid.UUID],
        *,
        limit_per_chat: int = 300,
        history_timeout: int = 120,
    ) -> CollectorRunResult:
        if not chat_ids:
            return CollectorRunResult(0, 0, 0, [])
        allowed = {c.id: bf for c, bf in self._enabled_chats()}
        chats = [(self.db.get(Chat, cid), allowed[cid]) for cid in chat_ids if cid in allowed]
        chats = [(c, bf) for c, bf in chats if c is not None]
        return self._poll_chat_list(
            chats, limit_per_chat=limit_per_chat, history_timeout=history_timeout
        )

    def _poll_chat_list(
        self,
        chats: list[tuple[Chat, int]],
        *,
        limit_per_chat: int,
        history_timeout: int = 120,
    ) -> CollectorRunResult:
        fetched = 0
        inserted = 0
        errors: list[str] = []
        for chat, backfill_days in chats:
            try:
                n_fetch, n_ins = self._poll_chat(
                    chat,
                    backfill_days=backfill_days,
                    limit=limit_per_chat,
                    history_timeout=history_timeout,
                )
                fetched += n_fetch
                inserted += n_ins
                self.db.commit()
            except Exception as exc:
                self.db.rollback()
                errors.append(f"{chat.name}: {exc}")
        return CollectorRunResult(
            chats_polled=len(chats),
            messages_fetched=fetched,
            messages_inserted=inserted,
            errors=errors,
        )

    def _enabled_chats(self) -> list[tuple[Chat, int]]:
        rows = self.db.execute(
            select(Chat, func.max(ChatSubscription.backfill_days))
            .join(ChatSubscription, ChatSubscription.chat_id == Chat.id)
            .where(ChatSubscription.enabled.is_(True))
            .group_by(Chat.id)
        ).all()
        return [(chat, int(backfill or 7)) for chat, backfill in rows]

    def _poll_chat(
        self,
        chat: Chat,
        *,
        backfill_days: int,
        limit: int,
        history_timeout: int = 120,
    ) -> tuple[int, int]:
        cursor_row = self.db.get(SyncCursor, chat.id)
        cursor_value = (cursor_row.cursor_value if cursor_row else "") or ""
        messages: list[ParsedChatMessage]
        next_cursor = cursor_value

        if cursor_value.startswith("local_id:"):
            try:
                messages, next_cursor = fetch_tail(chat.name, cursor=cursor_value, limit=limit)
            except Exception:
                messages = fetch_history(
                    chat.name, limit=limit, start_time=self._start_time_for_chat(chat.id, backfill_days), timeout=history_timeout
                )
                next_cursor = cursor_value
        else:
            start_time = self._start_time_for_chat(chat.id, backfill_days)
            messages = fetch_history(
                chat.name, limit=limit, start_time=start_time, timeout=history_timeout
            )
            if messages:
                latest_local = _max_local_id(messages)
                if latest_local is not None:
                    next_cursor = f"local_id:{latest_local}"

        messages = [enrich_voice_transcript(chat.name, m) for m in messages]
        inserted = self._store_messages(chat.id, messages)
        if messages:
            latest_msg = max(messages, key=lambda m: m.sent_at)
            latest = latest_msg.sent_at
            self._touch_cursor(chat.id, next_cursor or latest.isoformat())
            self._touch_chat_preview(chat, latest_msg)
        else:
            self._touch_cursor(chat.id, next_cursor or None)
        return len(messages), inserted

    def _touch_chat_preview(self, chat: Chat, msg: ParsedChatMessage) -> None:
        chat.last_message_at = msg.sent_at
        text = (msg.content or "").strip()
        if msg.msg_type == "voice" and has_voice_transcript(text):
            pass
        elif msg.msg_type != "text":
            text = text or f"[{msg.msg_type}]"
        chat.last_message_preview = text[:500]

    def _start_time_for_chat(self, chat_id: uuid.UUID, backfill_days: int) -> str:
        cursor = self.db.get(SyncCursor, chat_id)
        if cursor and cursor.cursor_value:
            return cursor.cursor_value[:10]  # YYYY-MM-DD from ISO
        since = datetime.now(timezone.utc) - timedelta(days=backfill_days)
        return since.astimezone(timezone.utc).strftime("%Y-%m-%d")

    def _store_messages(self, chat_id: uuid.UUID, messages: list[ParsedChatMessage]) -> int:
        if not messages:
            return 0
        inserted = 0
        for msg in messages:
            values = {
                "id": uuid.uuid4(),
                "chat_id": chat_id,
                "external_msg_id": msg.external_msg_id,
                "sender_nickname": msg.sender_nickname,
                "sender_external_id": msg.sender_wxid or None,
                "msg_type": msg.msg_type,
                "content": msg.content,
                "parse_status": "pending",
                "sent_at": msg.sent_at,
            }
            stmt = (
                insert(Message)
                .values(**values)
                .on_conflict_do_update(
                    index_elements=["chat_id", "external_msg_id"],
                    set_={
                        "sender_nickname": msg.sender_nickname,
                        "sender_external_id": msg.sender_wxid or None,
                    },
                )
            )
            res = self.db.execute(stmt)
            if res.rowcount:
                inserted += 1
        return inserted

    def _touch_cursor(self, chat_id: uuid.UUID, cursor_value: str | None) -> None:
        now = datetime.now(timezone.utc)
        row = self.db.get(SyncCursor, chat_id)
        if row is None:
            row = SyncCursor(chat_id=chat_id, cursor_value=cursor_value or "", last_synced_at=now)
            self.db.add(row)
        else:
            if cursor_value:
                row.cursor_value = cursor_value
            row.last_synced_at = now


def _max_local_id(messages: list[ParsedChatMessage]) -> int | None:
    best: int | None = None
    for msg in messages:
        ext = (msg.external_msg_id or "").strip()
        if not ext.startswith("local:"):
            continue
        try:
            lid = int(ext.split(":", 1)[1])
        except (TypeError, ValueError):
            continue
        if best is None or lid > best:
            best = lid
    return best
