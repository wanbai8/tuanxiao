"""同步团效订阅群到 WechatKit Webhook 订阅。"""

from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from shared.integrations.wechat_kit_bridge import get_client, get_config
from shared.integrations.wechat_kit_client import WechatKitClientError
from shared.integrations.wechat_kit_settings import invalidate_kit_settings_cache
from shared.models.chat import Chat
from shared.models.subscription import ChatSubscription
from shared.schemas.settings import SettingGroupUpdate
from shared.services.settings_service import SettingsService

log = logging.getLogger(__name__)


class WechatKitSubscriptionSync:
    def __init__(self, db: Session):
        self.db = db
        self.settings = SettingsService(db)

    def callback_url(self) -> str:
        app_cfg = self.settings.get_plain_values("app")
        base = (app_cfg.get("tunnel_public_url") or "").strip().rstrip("/")
        if not base:
            raise WechatKitClientError("未配置 app.tunnel_public_url，无法注册 Webhook")
        return f"{base}/api/v1/hooks/wechat-kit"

    def _enabled_chat_names(self) -> list[str]:
        rows = self.db.execute(
            select(Chat.name)
            .join(ChatSubscription, ChatSubscription.chat_id == Chat.id)
            .where(ChatSubscription.enabled.is_(True))
            .distinct()
            .order_by(Chat.name)
        ).all()
        return [str(name).strip() for name, in rows if str(name).strip()]

    def sync(self) -> str | None:
        invalidate_kit_settings_cache()
        config = get_config()
        client = get_client()
        if not client:
            return None
        chats = self._enabled_chat_names()
        if not chats:
            sub_id = config.subscription_id
            if sub_id:
                try:
                    client.patch_subscription(sub_id, {"enabled": False})
                except WechatKitClientError as exc:
                    log.warning("停用 WechatKit 订阅失败: %s", exc)
            return sub_id or None

        callback_url = self.callback_url()
        webhook_secret = config.webhook_verify_secret
        body = {
            "chats": chats,
            "callback_url": callback_url,
            "subscription_type": "message",
            "delivery": "batch",
            "poll_interval_sec": 2,
            "from_me": False,
            "enabled": True,
            "webhook_secret": webhook_secret,
        }
        kit_cfg = self.settings.get_plain_values("wechat_kit")
        sub_id = (kit_cfg.get("subscription_id") or config.subscription_id or "").strip()
        try:
            if sub_id:
                client.patch_subscription(sub_id, body)
            else:
                payload = client.create_subscription(body)
                sub = payload.get("subscription")
                if isinstance(sub, dict):
                    sub_id = str(sub.get("id") or "").strip()
                else:
                    sub_id = str(payload.get("id") or "").strip()
                if sub_id:
                    self.settings.update_group(
                        "wechat_kit",
                        SettingGroupUpdate(values={"subscription_id": sub_id}),
                    )
                    invalidate_kit_settings_cache()
            log.info("WechatKit 订阅已同步 chats=%s sub=%s", len(chats), sub_id)
            return sub_id or None
        except WechatKitClientError as exc:
            log.warning("WechatKit 订阅同步失败: %s", exc)
            return sub_id or None
