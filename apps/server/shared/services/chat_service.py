from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from shared.integrations.wechat_cli import list_group_sessions, session_timestamp
from shared.models.chat import Chat
from shared.models.message import Message
from shared.models.subscription import ChatSubscription
from shared.chat_display import chat_display_name


class ChatService:
    def __init__(self, db: Session):
        self.db = db

    def upsert_from_session(self, raw: dict) -> Chat:
        name = (raw.get("chat") or "").strip()
        if not name:
            raise ValueError("empty chat name")
        external = (raw.get("username") or "").strip() or None
        chat = self.db.execute(select(Chat).where(Chat.name == name)).scalar_one_or_none()
        preview = (raw.get("last_message") or "")[:500]
        last_at = session_timestamp(raw)
        if chat is None:
            chat = Chat(
                id=uuid.uuid4(),
                name=name,
                external_key=external,
                last_message_preview=preview,
                last_message_at=last_at,
            )
            self.db.add(chat)
        else:
            if external:
                chat.external_key = external
            chat.last_message_preview = preview or chat.last_message_preview
            if last_at:
                chat.last_message_at = last_at
        self.db.flush()
        return chat

    def list_available(self, user_id: uuid.UUID, *, query: str = "") -> list[tuple[Chat, bool, str]]:
        q = (query or "").strip()
        subscribed_ids = set(
            self.db.execute(
                select(ChatSubscription.chat_id).where(
                    ChatSubscription.user_id == user_id,
                    ChatSubscription.enabled.is_(True),
                )
            )
            .scalars()
            .all()
        )
        result: list[tuple[Chat, bool, str]] = []
        seen: set[uuid.UUID] = set()

        if q:
            alias_rows = self.db.execute(
                select(Chat, ChatSubscription.short_name)
                .join(ChatSubscription, ChatSubscription.chat_id == Chat.id)
                .where(
                    ChatSubscription.user_id == user_id,
                    ChatSubscription.enabled.is_(True),
                    ChatSubscription.short_name.ilike(f"%{q}%"),
                )
            ).all()
            for chat, short_name in alias_rows:
                if chat.id in seen:
                    continue
                seen.add(chat.id)
                result.append((chat, chat.id in subscribed_ids, short_name or ""))

        for raw in list_group_sessions(query=q):
            chat = self.upsert_from_session(raw)
            if chat.id in seen:
                continue
            seen.add(chat.id)
            result.append((chat, chat.id in subscribed_ids, ""))
        self.db.commit()
        return result

    def get_owned_chat(self, user_id: uuid.UUID, chat_id: uuid.UUID) -> Chat | None:
        row = self.db.execute(
            select(Chat)
            .join(ChatSubscription, ChatSubscription.chat_id == Chat.id)
            .where(
                ChatSubscription.user_id == user_id,
                ChatSubscription.enabled.is_(True),
                Chat.id == chat_id,
            )
        ).scalar_one_or_none()
        return row

    def get_chat_map_for_user(self, user_id: uuid.UUID, chat_ids: list[uuid.UUID]) -> dict[uuid.UUID, Chat]:
        if not chat_ids:
            return {}
        rows = self.db.execute(
            select(Chat)
            .join(ChatSubscription, ChatSubscription.chat_id == Chat.id)
            .where(
                ChatSubscription.user_id == user_id,
                ChatSubscription.enabled.is_(True),
                Chat.id.in_(chat_ids),
            )
        ).scalars()
        return {c.id: c for c in rows}

    def refresh_preview_from_messages(self, chat_ids: list[uuid.UUID]) -> None:
        """用 msg_messages 最新一条刷新群摘要（首页/订阅列表展示）。"""
        if not chat_ids:
            return
        for cid in chat_ids:
            chat = self.db.get(Chat, cid)
            if chat is None:
                continue
            latest = self.db.execute(
                select(Message)
                .where(Message.chat_id == cid)
                .order_by(Message.sent_at.desc())
                .limit(1)
            ).scalar_one_or_none()
            if latest is None:
                continue
            chat.last_message_at = latest.sent_at
            text = (latest.content or "").strip()
            if latest.msg_type != "text":
                text = text or f"[{latest.msg_type}]"
            chat.last_message_preview = text[:500]
        self.db.flush()
