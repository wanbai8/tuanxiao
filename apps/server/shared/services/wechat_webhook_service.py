"""WechatKit Webhook 推送消息入库。"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from shared.integrations.wechat_history import (
    ParsedChatMessage,
    enrich_voice_transcript,
    parse_tail_events,
    parse_timeline_message,
)
from shared.models.chat import Chat
from shared.models.message import Message, SyncCursor
from shared.models.subscription import ChatSubscription

log = logging.getLogger(__name__)


class WechatWebhookService:
    def __init__(self, db: Session):
        self.db = db

    def ingest_payload(self, payload: dict) -> int:
        event = str(payload.get("event") or "").strip()
        if event in ("message.batch", "message.new"):
            return self._ingest_messages(payload)
        if event == "subscription.test":
            log.info("WechatKit subscription test ok sub=%s", payload.get("subscription_id"))
            return 0
        if event == "session.batch":
            return 0
        log.warning("未知 WechatKit 事件: %s", event)
        return 0

    def _ingest_messages(self, payload: dict) -> int:
        chat_name = str(payload.get("chat") or "").strip()
        if not chat_name:
            return 0
        chat = self.db.execute(select(Chat).where(Chat.name == chat_name)).scalar_one_or_none()
        if chat is None:
            log.warning("Webhook 群未入库: %s", chat_name)
            return 0
        if not self._chat_enabled(chat.id):
            log.info("Webhook 群未订阅，跳过: %s", chat_name)
            return 0

        raw_messages: list = []
        if payload.get("event") == "message.new":
            one = payload.get("message")
            if isinstance(one, dict):
                raw_messages = [one]
        else:
            raw_messages = list(payload.get("messages") or [])

        parsed: list[ParsedChatMessage] = []
        for raw in raw_messages:
            if not isinstance(raw, dict):
                continue
            item = parse_timeline_message(raw)
            if item is not None:
                parsed.append(enrich_voice_transcript(chat_name, item))
        if not parsed:
            tail_like = parse_tail_events(
                [{"type": "message", "message": m} for m in raw_messages if isinstance(m, dict)]
            )
            parsed = [enrich_voice_transcript(chat_name, m) for m in tail_like]

        inserted = self._store_messages(chat.id, parsed)
        cursor = str(payload.get("cursor") or "").strip()
        if cursor:
            self._touch_cursor(chat.id, cursor)
        elif parsed:
            latest = max(parsed, key=lambda m: m.sent_at)
            self._touch_cursor(chat.id, latest.external_msg_id)
            chat.last_message_at = latest.sent_at
            chat.last_message_preview = (latest.content or "")[:500]
        self.db.commit()
        return inserted

    def _chat_enabled(self, chat_id: uuid.UUID) -> bool:
        row = self.db.execute(
            select(ChatSubscription.id)
            .where(ChatSubscription.chat_id == chat_id, ChatSubscription.enabled.is_(True))
            .limit(1)
        ).scalar_one_or_none()
        return row is not None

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
                        "content": msg.content,
                    },
                )
            )
            res = self.db.execute(stmt)
            if res.rowcount:
                inserted += 1
        return inserted

    def _touch_cursor(self, chat_id: uuid.UUID, cursor_value: str) -> None:
        now = datetime.now(timezone.utc)
        row = self.db.get(SyncCursor, chat_id)
        if row is None:
            self.db.add(
                SyncCursor(chat_id=chat_id, cursor_value=cursor_value, last_synced_at=now)
            )
        else:
            row.cursor_value = cursor_value
            row.last_synced_at = now

    @staticmethod
    def parse_json_body(raw: bytes) -> dict:
        text = raw.decode("utf-8") if raw else ""
        payload = json.loads(text) if text else {}
        return payload if isinstance(payload, dict) else {}
