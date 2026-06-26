"""重置重跑进度：Redis pub/sub + 快照，供 WebSocket 推送给小程序。"""

from __future__ import annotations

import json
import logging
from datetime import date
from uuid import UUID

import redis

from shared.config import get_settings

log = logging.getLogger("reparse_progress")

_SNAPSHOT_TTL_SEC = 3600


def channel_for_user(user_id: UUID) -> str:
    return f"reparse:progress:{user_id}"


def _snapshot_key(user_id: UUID) -> str:
    return f"reparse:progress:snapshot:{user_id}"


def _payload(
    *,
    total: int,
    done: int,
    pending: int,
    status: str,
    date_from: date | None,
    date_to: date | None,
) -> dict:
    return {
        "total": int(total),
        "done": int(done),
        "pending": int(pending),
        "status": status,
        "from": str(date_from) if date_from else "",
        "to": str(date_to) if date_to else "",
    }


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
    body = _payload(
        total=total,
        done=done,
        pending=pending,
        status=status,
        date_from=date_from,
        date_to=date_to,
    )
    data = json.dumps(body, ensure_ascii=False)
    try:
        r = redis.from_url(get_settings().redis_url, socket_connect_timeout=2)
        pipe = r.pipeline()
        pipe.set(_snapshot_key(user_id), data, ex=_SNAPSHOT_TTL_SEC)
        pipe.publish(channel_for_user(user_id), data)
        pipe.execute()
        r.close()
    except Exception:
        log.warning("reparse progress publish failed user=%s", user_id, exc_info=True)


def load_snapshot(user_id: UUID) -> dict | None:
    try:
        r = redis.from_url(get_settings().redis_url, socket_connect_timeout=2)
        raw = r.get(_snapshot_key(user_id))
        r.close()
        if not raw:
            return None
        return json.loads(raw)
    except Exception:
        log.warning("reparse progress snapshot load failed user=%s", user_id, exc_info=True)
        return None
