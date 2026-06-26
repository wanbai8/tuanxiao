"""重置重跑进度：Redis pub/sub，供 WebSocket 推送给小程序。"""

from __future__ import annotations

import json
import logging
from datetime import date
from uuid import UUID

import redis

from shared.config import get_settings

log = logging.getLogger("reparse_progress")


def channel_for_user(user_id: UUID) -> str:
    return f"reparse:progress:{user_id}"


def publish(
    user_id: UUID,
    *,
    total: int,
    done: int,
    pending: int,
    status: str,
    date_from: date | None = None,
    date_to: date | None = None,
) -> None:
    payload = {
        "total": int(total),
        "done": int(done),
        "pending": int(pending),
        "status": status,
        "from": str(date_from) if date_from else "",
        "to": str(date_to) if date_to else "",
    }
    try:
        r = redis.from_url(get_settings().redis_url, socket_connect_timeout=2)
        r.publish(channel_for_user(user_id), json.dumps(payload, ensure_ascii=False))
        r.close()
    except Exception:
        log.warning("reparse progress publish failed user=%s", user_id, exc_info=True)
