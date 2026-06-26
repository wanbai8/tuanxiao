"""将团效订阅群同步到 WechatKit 消息 Webhook 订阅。"""

from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from shared.integrations.wechat_kit_client import WechatKitError, get_wechat_kit_client
from shared.integrations.wechat_kit_config import get_wechat_kit_config
from shared.models.chat import Chat
from shared.models.subscription import ChatSubscription

log = logging.getLogger(__name__)


def sync_message_subscriptions(db: Session) -> None:
    """把全部 enabled 群名注册到 WechatKit subscriptions（需 WECHAT_KIT_CALLBACK_URL）。"""
    cfg = get_wechat_kit_config()
    client = get_wechat_kit_client()
    if cfg is None or client is None or not cfg.callback_url:
        return

    rows = db.execute(
        select(Chat.name)
        .join(ChatSubscription, ChatSubscription.chat_id == Chat.id)
        .where(ChatSubscription.enabled.is_(True))
        .distinct()
    ).scalars()
    chat_names = sorted({(n or "").strip() for n in rows if (n or "").strip()})
    if not chat_names:
        return

    try:
        existing = None
        for sub in client.list_subscriptions():
            if not isinstance(sub, dict):
                continue
            if (sub.get("callback_url") or "").strip() == cfg.callback_url:
                existing = sub
                break
        kind_filter = ["text", "image", "voice"]
        if existing:
            sub_id = str(existing.get("id") or "")
            if sub_id:
                client.patch_subscription(
                    sub_id,
                    chats=chat_names,
                    enabled=True,
                    kind_filter=kind_filter,
                )
                log.info("wechat-kit subscription patched id=%s chats=%d", sub_id, len(chat_names))
        else:
            created = client.create_subscription(
                chats=chat_names,
                callback_url=cfg.callback_url,
                kind_filter=kind_filter,
            )
            log.info(
                "wechat-kit subscription created id=%s chats=%d",
                created.get("subscription_id") or created.get("id"),
                len(chat_names),
            )
    except WechatKitError as exc:
        log.warning("wechat-kit subscription sync failed: %s", exc)
