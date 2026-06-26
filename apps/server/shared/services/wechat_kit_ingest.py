"""WechatKit Webhook 入站：验签并写入 msg_messages。"""

from __future__ import annotations

import json
import logging
from typing import Any

from sqlalchemy.orm import Session

from shared.integrations.wechat_history import parse_timeline_message
from shared.integrations.wechat_kit_config import get_wechat_kit_config
from shared.models.chat import Chat
from shared.models.subscription import ChatSubscription
from sqlalchemy import select

log = logging.getLogger(__name__)


def ingest_webhook_payload(db: Session, payload: dict[str, Any]) -> int:
    """解析 message.batch / message.new，返回新入库条数。"""
    event = (payload.get("event") or "").strip()
    if event == "subscription.test":
        return 0
    if event == "message.new":
        chat_name = (payload.get("chat") or "").strip()
        msg = payload.get("message")
        if chat_name and isinstance(msg, dict):
            return _ingest_messages(db, chat_name, [msg])
        return 0
    if event == "message.batch":
        chat_name = (payload.get("chat") or "").strip()
        messages = payload.get("messages")
        if chat_name and isinstance(messages, list):
            return _ingest_messages(db, chat_name, messages)
        return 0
    log.debug("wechat-kit webhook ignored event=%s", event)
    return 0


def _ingest_messages(db: Session, chat_name: str, raw_messages: list[Any]) -> int:
    chat = db.execute(select(Chat).where(Chat.name == chat_name).limit(1)).scalar_one_or_none()
    if chat is None:
        log.warning("wechat-kit webhook unknown chat=%s", chat_name)
        return 0
    sub = db.execute(
        select(ChatSubscription.id)
        .where(ChatSubscription.chat_id == chat.id, ChatSubscription.enabled.is_(True))
        .limit(1)
    ).scalar_one_or_none()
    if sub is None:
        log.debug("wechat-kit webhook chat not subscribed chat=%s", chat_name)
        return 0

    from collector.service import CollectorService

    parsed = []
    for raw in raw_messages:
        if not isinstance(raw, dict):
            continue
        item = parse_timeline_message(raw, chat_name=chat_name)
        if item is not None:
            parsed.append(item)
    if not parsed:
        return 0

    svc = CollectorService(db)
    inserted = svc.store_messages_public(chat.id, chat_name, parsed)
    if parsed:
        latest = max(parsed, key=lambda m: m.sent_at)
        svc.touch_cursor_public(chat.id, latest.sent_at.isoformat())
        svc.touch_chat_preview_public(chat, latest)
    db.commit()
    svc.parse_after_ingest_public(chat.id, hint=max(inserted, len(parsed)))
    return inserted


def verify_webhook_request(timestamp: str, body: str, signature: str) -> bool:
    cfg = get_wechat_kit_config()
    if cfg is None or not cfg.webhook_secret:
        return False
    from shared.integrations.wechat_kit_client import verify_webhook_signature

    return verify_webhook_signature(cfg.webhook_secret, timestamp, body, signature)
