"""WechatKit 统一桥接：本机 wechat-kit 包 / 远程 HTTP API / 旧版 wechat-cli 回退。"""

from __future__ import annotations

import base64
import logging
import tempfile
from pathlib import Path
from typing import Any

from shared.integrations.wechat_kit_client import WechatKitClient, WechatKitClientError
from shared.integrations.wechat_kit_config import WechatKitConfig, load_wechat_kit_config

log = logging.getLogger(__name__)


def get_config(db_values: dict[str, str] | None = None) -> WechatKitConfig:
    return load_wechat_kit_config(db_values)


def get_client(db_values: dict[str, str] | None = None) -> WechatKitClient | None:
    return WechatKitClient.from_config(get_config(db_values))


def _local_read():
    try:
        from wechat_kit import read

        return read
    except ImportError:
        return None


def _local_wechat_api():
    try:
        from wechat_kit.console import wechat_api

        return wechat_api
    except ImportError:
        return None


def health(db_values: dict[str, str] | None = None) -> dict[str, Any]:
    client = get_client(db_values)
    if client:
        return client.health()
    read = _local_read()
    if read:
        try:
            payload = read.run_cli_json(["status"], timeout=15)
            return {"ok": payload.get("ok") is True, "mode": "local", "service": "wechat-kit"}
        except Exception as exc:
            return {"ok": False, "mode": "local", "error": str(exc)}
    from shared.integrations.wechat_cli_core import resolve_cli

    try:
        resolve_cli()
        return {"ok": True, "mode": "cli", "service": "wechat-cli"}
    except Exception as exc:
        return {"ok": False, "mode": "cli", "error": str(exc)}


def list_sessions(
    *,
    keyword: str = "",
    limit: int = 200,
    type_filter: str = "group",
    offset: int = 0,
    db_values: dict[str, str] | None = None,
) -> dict[str, Any]:
    client = get_client(db_values)
    if client:
        return client.list_sessions(
            keyword=keyword, limit=limit, type_filter=type_filter, offset=offset
        )
    api = _local_wechat_api()
    if api:
        payload = api.list_wechat_sessions(
            keyword=keyword, limit=limit, type_filter=type_filter, offset=offset
        )
        return {"ok": True, **payload}
    from shared.integrations.wechat_cli_core import run_cli_data

    data = run_cli_data(
        ["sessions", "--limit", str(limit), "--type-filter", type_filter],
        timeout=60,
    )
    sessions = data.get("sessions") if isinstance(data, dict) else data
    return {"ok": True, "sessions": sessions or [], "count": len(sessions or [])}


def timeline(
    chat: str,
    *,
    limit: int = 20,
    offset: int = 0,
    display_order: str = "desc",
    db_values: dict[str, str] | None = None,
) -> dict[str, Any]:
    client = get_client(db_values)
    if client:
        return client.timeline(chat, limit=limit, offset=offset, display_order=display_order)
    read = _local_read()
    if read:
        data = read.timeline_messages(
            chat, limit=limit, offset=offset, display_order=display_order, timeout=120
        )
        return {"ok": True, "chat": chat, **data}
    from shared.integrations.wechat_cli_core import run_cli_data

    args = ["timeline", chat.strip(), "--limit", str(limit)]
    if offset > 0:
        args.extend(["--offset", str(offset)])
    data = run_cli_data(args, timeout=120)
    messages = data.get("messages") if isinstance(data, dict) else data
    return {"ok": True, "chat": chat, "messages": messages or [], "count": len(messages or [])}


def tail(
    chat: str,
    *,
    cursor: str = "",
    since_local_id: int | None = None,
    limit: int = 50,
    db_values: dict[str, str] | None = None,
) -> dict[str, Any]:
    client = get_client(db_values)
    if client:
        return client.tail(
            chat, cursor=cursor, since_local_id=since_local_id, limit=limit, mode="messages"
        )
    read = _local_read()
    if read:
        data = read.tail_events(
            chat,
            cursor=cursor or None,
            since_local_id=since_local_id,
            limit=limit,
            timeout=60,
        )
        return {"ok": True, "chat": chat, **data}
    raise WechatKitClientError("tail 增量拉取需要 wechat-kit 或远程 WechatKit API")


def batch_avatars(wxids: list[str], *, fmt: str = "jpeg", db_values: dict[str, str] | None = None) -> dict[str, Any]:
    client = get_client(db_values)
    if client:
        return client.batch_avatars(wxids, fmt=fmt)
    try:
        from wechat_kit.integrations.wechat_avatar import batch_contact_avatars

        return {"ok": True, **batch_contact_avatars(wxids, fmt=fmt)}
    except ImportError:
        pass
    raise WechatKitClientError("批量头像需要 wechat-kit 或远程 WechatKit API")


def fetch_avatar_jpeg(wxid: str, db_values: dict[str, str] | None = None) -> bytes | None:
    try:
        payload = batch_avatars([wxid], fmt="jpeg", db_values=db_values)
    except WechatKitClientError:
        from shared.integrations.wechat_avatar import fetch_small_head_jpeg_legacy

        return fetch_small_head_jpeg_legacy(wxid)
    for item in payload.get("avatars") or []:
        if not isinstance(item, dict) or item.get("wxid") != wxid:
            continue
        if not item.get("found"):
            return None
        raw = item.get("data_base64")
        if isinstance(raw, str) and raw:
            return base64.standard_b64decode(raw)
    return None


def resolve_image_path(
    chat_name: str,
    local_id: int,
    *,
    min_bytes: int = 40_000,
    db_values: dict[str, str] | None = None,
) -> str | None:
    client = get_client(db_values)
    if client:
        try:
            payload = client.media(chat_name, local_id, min_bytes=min_bytes, delivery="base64")
        except WechatKitClientError:
            return None
        if payload.get("found") and payload.get("acceptable"):
            raw = payload.get("data_base64")
            if isinstance(raw, str) and raw:
                out = Path(tempfile.gettempdir()) / f"wx-media-{local_id}.jpg"
                out.write_bytes(base64.standard_b64decode(raw))
                return str(out)
        path = payload.get("path")
        if isinstance(path, str) and path:
            return path
        return None
    try:
        from wechat_kit.integrations.wechat_media import resolve_image_path as kit_resolve

        path, _md5, _row = kit_resolve(chat_name, local_id, min_bytes=min_bytes)
        return path
    except ImportError:
        from shared.integrations.wechat_media import resolve_image_path_legacy

        return resolve_image_path_legacy(chat_name, local_id)


def voice_transcript(
    chat: str,
    local_id: int,
    *,
    wait_sec: int = 5,
    db_values: dict[str, str] | None = None,
) -> str | None:
    client = get_client(db_values)
    if client:
        try:
            payload = client.voice_transcript(chat, local_id, wait_sec=wait_sec)
        except WechatKitClientError:
            return None
        transcript = payload.get("transcript")
        return transcript.strip() if isinstance(transcript, str) and transcript.strip() else None
    api = _local_wechat_api()
    if api:
        try:
            payload = api.voice_message_transcript(chat, local_id, wait_sec=wait_sec)
        except Exception:
            return None
        transcript = payload.get("transcript")
        return transcript.strip() if isinstance(transcript, str) and transcript.strip() else None
    return None


def send_text(contact: str, content: str, *, force: bool = False, db_values: dict[str, str] | None = None) -> tuple[bool, str]:
    config = get_config(db_values)
    client = get_client(db_values)
    if client:
        try:
            payload = client.send_text(contact, content, force=force or config.force_send)
            sent = bool(payload.get("sent"))
            err = payload.get("error")
            return sent, "" if sent else str(err or "发送失败")
        except WechatKitClientError as exc:
            return False, str(exc)
    try:
        from wechat_rpa.automation import send_message

        result = send_message(contact, content)
        sent = bool(getattr(result, "sent", False))
        detail = getattr(result, "detail", None) or getattr(result, "message", "")
        return sent, "" if sent else str(detail or "发送失败")
    except ImportError:
        from shared.integrations.wechat_ops import send_text_legacy

        return send_text_legacy(contact, content, force=force)


def send_image(contact: str, image_path: str, *, force: bool = False, db_values: dict[str, str] | None = None) -> tuple[bool, str]:
    config = get_config(db_values)
    client = get_client(db_values)
    if client:
        try:
            payload = client.send_image(contact, image_path, force=force or config.force_send)
            sent = bool(payload.get("sent"))
            err = payload.get("error")
            return sent, "" if sent else str(err or "发送失败")
        except WechatKitClientError as exc:
            return False, str(exc)
    try:
        from wechat_rpa.automation import send_image as rpa_send_image

        result = rpa_send_image(contact, Path(image_path))
        sent = bool(getattr(result, "sent", False))
        detail = getattr(result, "detail", None) or getattr(result, "message", "")
        return sent, "" if sent else str(detail or "发送失败")
    except ImportError:
        from shared.integrations.wechat_ops import send_image_legacy

        return send_image_legacy(contact, image_path, force=force)
