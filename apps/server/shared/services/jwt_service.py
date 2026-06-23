from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt

from shared.config import get_settings


def create_access_token(*, user_id: UUID, openid: str, expire_hours: int = 168) -> tuple[str, int]:
    settings = get_settings()
    expires_delta = timedelta(hours=expire_hours)
    expire = datetime.now(timezone.utc) + expires_delta
    payload = {
        "sub": str(user_id),
        "openid": openid,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
    }
    token = jwt.encode(payload, settings.app_secret, algorithm="HS256")
    return token, int(expires_delta.total_seconds())


def decode_access_token(token: str) -> dict:
    settings = get_settings()
    return jwt.decode(token, settings.app_secret, algorithms=["HS256"])
