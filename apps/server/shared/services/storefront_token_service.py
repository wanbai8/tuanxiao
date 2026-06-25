"""店铺 sid 令牌签发与校验。"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt

from shared.config import get_settings

_STOREFRONT_TTL_DAYS = 365


def create_storefront_sid(*, storefront_id: UUID, user_id: UUID) -> str:
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(days=_STOREFRONT_TTL_DAYS)
    payload = {
        "typ": "storefront",
        "sub": str(storefront_id),
        "uid": str(user_id),
        "exp": expire,
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, settings.app_secret, algorithm="HS256")


def decode_storefront_sid(sid: str) -> tuple[UUID, UUID]:
    settings = get_settings()
    payload = jwt.decode(sid, settings.app_secret, algorithms=["HS256"])
    if payload.get("typ") != "storefront":
        raise ValueError("invalid storefront token")
    return UUID(payload["sub"]), UUID(payload["uid"])
