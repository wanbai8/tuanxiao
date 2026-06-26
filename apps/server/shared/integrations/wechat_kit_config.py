"""WechatKit HTTP 桥接配置（config/.env）。"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from shared.config import get_settings


@dataclass(frozen=True)
class WechatKitConfig:
    base_url: str
    api_secret: str
    api_key_id: str | None = None
    webhook_secret: str | None = None
    force_send: bool = True
    callback_url: str | None = None
    request_timeout_sec: int = 120


@lru_cache
def get_wechat_kit_config() -> WechatKitConfig | None:
    s = get_settings()
    base = (s.wechat_kit_base_url or "").strip().rstrip("/")
    secret = (s.wechat_kit_api_secret or "").strip()
    if not base or not secret:
        return None
    webhook = (s.wechat_kit_webhook_secret or "").strip() or secret
    callback = (s.wechat_kit_callback_url or "").strip() or None
    return WechatKitConfig(
        base_url=base,
        api_secret=secret,
        api_key_id=(s.wechat_kit_api_key_id or "").strip() or None,
        webhook_secret=webhook,
        force_send=s.wechat_kit_force_send,
        callback_url=callback,
        request_timeout_sec=max(10, int(s.wechat_kit_timeout_sec or 120)),
    )


def wechat_kit_enabled() -> bool:
    return get_wechat_kit_config() is not None
