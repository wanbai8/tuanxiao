"""r266 wechat-cli timeline 拉取与解析。"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

from shared.integrations.wechat_cli_core import WechatCliError

_CN_TZ = ZoneInfo("Asia/Shanghai")
_VOICE_PLACEHOLDERS = frozenset({"[语音]", "[voice]", "[Voice]"})


@dataclass(frozen=True)
class ParsedChatMessage:
    external_msg_id: str
    sender_nickname: str
    sender_wxid: str
    content: str
    sent_at: datetime
    msg_type: str


def fetch_timeline_raw(
    chat_name: str,
    *,
    limit: int = 200,
    timeout: int = 120,
) -> Any:
    """拉取 timeline 原始载荷（供公告配图等脚本复用）。"""
    del timeout
    from shared.integrations.wechat_kit_bridge import timeline as bridge_timeline

    return bridge_timeline(chat_name, limit=limit, display_order="desc")


def fetch_history(
    chat_name: str,
    *,
    limit: int = 200,
    start_time: str | None = None,
    end_time: str | None = None,
    timeout: int = 120,
) -> list[ParsedChatMessage]:
    del end_time, timeout
    from shared.integrations.wechat_kit_bridge import timeline as bridge_timeline

    payload = bridge_timeline(chat_name, limit=limit, display_order="desc")
    parsed = parse_timeline_payload(payload.get("messages") or payload)
    if start_time:
        since = _parse_start_boundary(start_time)
        parsed = [m for m in parsed if m.sent_at >= since]
    return parsed


def fetch_tail(
    chat_name: str,
    *,
    cursor: str = "",
    since_local_id: int | None = None,
    limit: int = 50,
) -> tuple[list[ParsedChatMessage], str]:
    """增量拉取新消息，返回 (messages, next_cursor)。"""
    from shared.integrations.wechat_kit_bridge import tail as bridge_tail

    payload = bridge_tail(
        chat_name,
        cursor=cursor,
        since_local_id=since_local_id,
        limit=limit,
    )
    messages = parse_tail_events(payload.get("events") or [])
    next_cursor = str(payload.get("cursor") or cursor or "")
    return messages, next_cursor


def parse_tail_events(events: list[Any]) -> list[ParsedChatMessage]:
    parsed: list[ParsedChatMessage] = []
    for ev in events:
        if not isinstance(ev, dict) or ev.get("type") != "message":
            continue
        raw = ev.get("message")
        if not isinstance(raw, dict):
            continue
        item = parse_timeline_message(raw)
        if item is not None:
            parsed.append(item)
    parsed.sort(key=lambda m: m.sent_at)
    return parsed


def enrich_voice_transcript(chat_name: str, msg: ParsedChatMessage) -> ParsedChatMessage:
    if msg.msg_type != "voice" or has_voice_transcript(msg.content):
        return msg
    local_id = _local_id_from_external(msg.external_msg_id)
    if local_id is None:
        return msg
    from shared.integrations.wechat_kit_bridge import voice_transcript

    transcript = voice_transcript(chat_name, local_id, wait_sec=5)
    if not transcript:
        return msg
    return ParsedChatMessage(
        external_msg_id=msg.external_msg_id,
        sender_nickname=msg.sender_nickname,
        sender_wxid=msg.sender_wxid,
        content=transcript,
        sent_at=msg.sent_at,
        msg_type=msg.msg_type,
    )


def _local_id_from_external(external_msg_id: str) -> int | None:
    ext = (external_msg_id or "").strip()
    if not ext.startswith("local:"):
        return None
    try:
        return int(ext.split(":", 1)[1])
    except (TypeError, ValueError):
        return None


def parse_timeline_payload(data: Any) -> list[ParsedChatMessage]:
    rows = _extract_messages(data)
    parsed: list[ParsedChatMessage] = []
    for raw in rows:
        if not isinstance(raw, dict):
            continue
        item = parse_timeline_message(raw)
        if item is not None:
            parsed.append(item)
    parsed.sort(key=lambda m: m.sent_at)
    return parsed


def parse_timeline_message(raw: dict[str, Any]) -> ParsedChatMessage | None:
    sender = (raw.get("sender") or "").strip()
    if not sender and not raw.get("is_from_me"):
        sender = "未知"

    sent_at = _parse_time(raw)
    if sent_at is None:
        return None

    kind = (raw.get("kind") or "text").strip().lower()
    msg_type = _kind_to_msg_type(kind)
    content = _message_content(raw, kind)
    external = _external_id(raw, sent_at, sender, content)
    sender_wxid = (raw.get("sender_wxid") or "").strip()
    return ParsedChatMessage(
        external_msg_id=external,
        sender_nickname=sender or "我",
        sender_wxid=sender_wxid,
        content=content,
        sent_at=sent_at,
        msg_type=msg_type,
    )


def has_voice_transcript(content: str | None) -> bool:
    text = (content or "").strip()
    if not text or text in _VOICE_PLACEHOLDERS:
        return False
    if text.startswith("[语音]") and len(text) <= 24:
        return False
    return True


def _extract_messages(data: Any) -> list[Any]:
    if isinstance(data, list):
        return data
    if not isinstance(data, dict):
        return []
    for key in ("messages", "items", "rows"):
        rows = data.get(key)
        if isinstance(rows, list):
            return rows
    return []


def _message_content(raw: dict[str, Any], kind: str) -> str:
    if kind == "voice":
        transcript = _voice_transcript(raw)
        if transcript:
            return transcript
    text = raw.get("text")
    if isinstance(text, str) and text.strip():
        return text.strip()
    return f"[{kind}]" if kind and kind != "text" else ""


def _voice_transcript(raw: dict[str, Any]) -> str:
    voice = raw.get("voice")
    if isinstance(voice, dict):
        transcript = voice.get("transcript")
        if isinstance(transcript, str) and transcript.strip():
            return transcript.strip()
    nested = raw.get("voice.transcript")
    if isinstance(nested, str) and nested.strip():
        return nested.strip()
    return ""


def _kind_to_msg_type(kind: str) -> str:
    mapping = {
        "text": "text",
        "image": "image",
        "video": "video",
        "voice": "voice",
        "file": "file",
        "link": "link",
        "location": "location",
        "system": "system",
        "revoke": "system",
        "pat": "system",
        "solitaire": "text",
    }
    return mapping.get(kind, "system" if kind else "text")


def _parse_time(raw: dict[str, Any]) -> datetime | None:
    iso = raw.get("time_iso")
    if isinstance(iso, str) and iso.strip():
        try:
            return datetime.fromisoformat(iso.strip()).astimezone(timezone.utc)
        except ValueError:
            pass
    ts = raw.get("time") or raw.get("create_time")
    if isinstance(ts, (int, float)) and ts > 0:
        return datetime.fromtimestamp(ts, tz=timezone.utc)
    return None


def _parse_start_boundary(start_time: str) -> datetime:
    value = start_time.strip()
    if not value:
        return datetime.min.replace(tzinfo=timezone.utc)
    if len(value) == 10:
        dt = datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=_CN_TZ)
        return dt.astimezone(timezone.utc)
    for fmt in ("%Y-%m-%d %H:%M",):
        try:
            dt = datetime.strptime(value, fmt).replace(tzinfo=_CN_TZ)
            return dt.astimezone(timezone.utc)
        except ValueError:
            pass
    try:
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=_CN_TZ)
        return dt.astimezone(timezone.utc)
    except ValueError as exc:
        raise WechatCliError(f"无法解析 start_time: {start_time}") from exc


def _external_id(raw: dict[str, Any], sent_at: datetime, sender: str, body: str) -> str:
    msg_id = raw.get("id")
    if isinstance(msg_id, dict):
        local_id = msg_id.get("local_id")
        if local_id is not None:
            return f"local:{local_id}"
        server_id = msg_id.get("server_id_str") or msg_id.get("server_id")
        if server_id:
            return f"server:{server_id}"
    digest = hashlib.sha256(f"{sent_at.isoformat()}|{sender}|{body}".encode()).hexdigest()[:24]
    return f"hash:{digest}"
