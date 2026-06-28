"""从管理端 system_settings 读取 WechatKit 配置（方式二）。"""

from __future__ import annotations

import time

_CACHE_TTL_SEC = 30.0
_cache_at: float = 0.0
_cache_values: dict[str, str] | None = None


def load_kit_values_from_db(*, force: bool = False) -> dict[str, str]:
    global _cache_at, _cache_values
    now = time.monotonic()
    if not force and _cache_values is not None and now - _cache_at < _CACHE_TTL_SEC:
        return dict(_cache_values)

    from shared.db.session import get_session_factory
    from shared.services.settings_service import SettingsService

    db = get_session_factory()()
    try:
        SettingsService(db).ensure_seed()
        values = SettingsService(db).get_plain_values("wechat_kit")
    finally:
        db.close()

    _cache_at = now
    _cache_values = dict(values)
    return dict(values)


def invalidate_kit_settings_cache() -> None:
    global _cache_at, _cache_values
    _cache_at = 0.0
    _cache_values = None
