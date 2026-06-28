"""WechatKit 对接配置：优先管理端 system_settings（方式二），环境变量作补全。"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class WechatKitConfig:
    base_url: str = ""
    api_secret: str = ""
    webhook_secret: str = ""
    api_key_id: str = ""
    force_send: bool = False
    enabled: bool = False
    subscription_id: str = ""
    source: str = "off"  # admin | env | off

    @property
    def is_remote(self) -> bool:
        return bool(self.enabled and self.base_url and self.api_secret)

    @property
    def webhook_verify_secret(self) -> str:
        return self.webhook_secret or self.api_secret


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name, "").strip().lower()
    if not raw:
        return default
    return raw not in ("0", "false", "no", "")


def _db_bool(raw: str | None) -> bool:
    return (raw or "").strip().lower() in ("1", "true", "yes", "on")


def _pick(db_val: str | None, env_val: str) -> str:
    db = (db_val or "").strip()
    if db:
        return db
    return env_val.strip()


def load_wechat_kit_config(db_values: dict[str, str] | None = None) -> WechatKitConfig:
    if db_values is None:
        from shared.integrations.wechat_kit_settings import load_kit_values_from_db

        db_values = load_kit_values_from_db()

    values = db_values
    admin_enabled = _db_bool(values.get("enabled"))

    base_url = _pick(values.get("base_url"), os.environ.get("WECHAT_KIT_BASE_URL", "")).rstrip("/")
    api_secret = _pick(
        values.get("api_secret"),
        os.environ.get("WECHAT_KIT_API_SECRET", "") or os.environ.get("BILL_API_SECRET", ""),
    )
    webhook_secret = _pick(values.get("webhook_secret"), os.environ.get("WECHAT_KIT_WEBHOOK_SECRET", ""))
    api_key_id = _pick(values.get("api_key_id"), os.environ.get("WECHAT_KIT_API_KEY_ID", ""))

    # 方式二：管理端 enabled 为总开关；未显式开启时不走远程（即使 .env 有值）
    env_enabled = _env_bool("WECHAT_KIT_ENABLED")
    if admin_enabled:
        enabled = bool(base_url and api_secret)
        source = "admin"
    elif env_enabled and not values.get("enabled"):
        enabled = bool(base_url and api_secret)
        source = "env"
    else:
        enabled = False
        source = "off"

    force_send = (
        _db_bool(values.get("force_send"))
        or _env_bool("WECHAT_KIT_FORCE")
        or _env_bool("BILL_API_FORCE")
    )
    subscription_id = (values.get("subscription_id") or "").strip()

    return WechatKitConfig(
        base_url=base_url,
        api_secret=api_secret,
        webhook_secret=webhook_secret,
        api_key_id=api_key_id,
        force_send=force_send,
        enabled=enabled,
        subscription_id=subscription_id,
        source=source,
    )
