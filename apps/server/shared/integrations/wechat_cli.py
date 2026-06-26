"""r266 wechat-cli 会话列表（短时缓存，避免阻塞 API 线程池）。"""

from __future__ import annotations

import threading
import time
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status

from shared.integrations.wechat_cli_core import DEFAULT_TIMEOUT_SEC, WechatCliError, run_cli_data
from shared.integrations.wechat_kit_client import WechatKitError, get_wechat_kit_client

SESSION_CACHE_TTL_SEC = 45
DEFAULT_LIMIT = 40
# API 搜群：比 collector 默认 120s 短，避免线程池长时间阻塞
CLI_TIMEOUT_SEC = min(DEFAULT_TIMEOUT_SEC, 60)

_cli_lock = threading.Lock()
_session_cache: tuple[float, list[dict]] | None = None


def _fetch_sessions(*, limit: int) -> list[dict]:
    client = get_wechat_kit_client()
    if client is not None:
        try:
            payload = client.sessions(limit=limit, type_filter="group")
        except WechatKitError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=str(exc),
            ) from exc
        rows = payload.get("sessions") or []
        return [_normalize_session_from_kit(row) for row in rows if isinstance(row, dict)]

    try:
        data = run_cli_data(
            ["sessions", "--limit", str(limit), "--type-filter", "group"],
            timeout=CLI_TIMEOUT_SEC,
        )
    except WechatCliError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    rows = _extract_session_rows(data)
    return [_normalize_session(row) for row in rows if _is_group_session(row)]


def _extract_session_rows(data: Any) -> list[Any]:
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("sessions", "items", "rows"):
            rows = data.get(key)
            if isinstance(rows, list):
                return rows
    return []


def _is_group_session(raw: dict[str, Any]) -> bool:
    if raw.get("is_group") is True:
        return True
    chat_type = (raw.get("chat_type") or raw.get("type") or "").strip().lower()
    if chat_type in {"group", "chatroom", "room"}:
        return True
    username = (raw.get("username") or raw.get("talker") or "").strip()
    return username.endswith("@chatroom")


def _normalize_session_from_kit(raw: dict[str, Any]) -> dict[str, Any]:
    chat = raw.get("name") or raw.get("display_name") or ""
    username = raw.get("username") or ""
    return {
        "chat": str(chat).strip(),
        "username": str(username).strip(),
        "is_group": True,
        "last_message": "",
        "timestamp": None,
    }


def _normalize_session(raw: dict[str, Any]) -> dict[str, Any]:
    chat = (
        raw.get("chat")
        or raw.get("display_name")
        or raw.get("title")
        or raw.get("name")
        or ""
    )
    username = raw.get("username") or raw.get("talker") or ""
    last_message = (
        raw.get("last_message")
        or raw.get("preview")
        or raw.get("snippet")
        or raw.get("last_message_preview")
        or ""
    )
    ts = raw.get("timestamp")
    if ts is None:
        ts = raw.get("last_time") or raw.get("time")
    if ts is None and isinstance(raw.get("last_time_iso"), str):
        try:
            ts = datetime.fromisoformat(raw["last_time_iso"]).timestamp()
        except ValueError:
            ts = None
    return {
        "chat": str(chat).strip(),
        "username": str(username).strip(),
        "is_group": True,
        "last_message": str(last_message).strip(),
        "timestamp": ts,
    }


def _cached_sessions(*, limit: int) -> list[dict]:
    global _session_cache
    now = time.monotonic()
    with _cli_lock:
        if _session_cache and now - _session_cache[0] < SESSION_CACHE_TTL_SEC:
            return _session_cache[1]
        groups = _fetch_sessions(limit=limit)
        _session_cache = (now, groups)
        return groups


def invalidate_session_cache() -> None:
    global _session_cache
    with _cli_lock:
        _session_cache = None


def list_group_sessions(*, query: str = "", limit: int = DEFAULT_LIMIT) -> list[dict]:
    keyword = query.strip().lower()
    if not keyword:
        return []
    client = get_wechat_kit_client()
    if client is not None:
        try:
            payload = client.sessions(keyword=query.strip(), limit=limit, type_filter="group")
        except WechatKitError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=str(exc),
            ) from exc
        rows = payload.get("sessions") or []
        return [_normalize_session_from_kit(row) for row in rows if isinstance(row, dict)]
    groups = _cached_sessions(limit=limit)
    return [
        g
        for g in groups
        if keyword in (g.get("chat") or "").lower()
        or keyword in (g.get("last_message") or "").lower()
    ]


def session_timestamp(raw: dict) -> datetime | None:
    ts = raw.get("timestamp")
    if not isinstance(ts, (int, float)):
        return None
    return datetime.fromtimestamp(ts, tz=timezone.utc)
