"""r266 wechat-cli timeline 拉取与解析。"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

from shared.integrations.wechat_cli_core import WechatCliError, run_cli_data
from shared.integrations.wechat_kit_client import WechatKitError, get_wechat_kit_client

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
    """拉取 timeline 原始载荷（CLI 或 WechatKit HTTP）。"""
    client = get_wechat_kit_client()
    if client is not None:
        try:
            return client.timeline(chat_name, limit=limit)
        except WechatKitError as exc:
            raise WechatCliError(str(exc)) from exc
    args = ["timeline", chat_name, "--limit", str(limit)]
    return run_cli_data(args, timeout=timeout)


def fetch_history(
    chat_name: str,
    *,
    limit: int = 200,
    start_time: str | None = None,
    end_time: str | None = None,
    timeout: int = 120,
) -> list[ParsedChatMessage]:
    del end_time  # timeline 按 limit 拉取后在 Python 侧过滤
    data = fetch_timeline_raw(chat_name, limit=limit, timeout=timeout)
    parsed = parse_timeline_payload(data, chat_name=chat_name)
    if start_time:
        since = _parse_start_boundary(start_time)
        parsed = [m for m in parsed if m.sent_at >= since]
    return parsed


def parse_timeline_payload(data: Any, *, chat_name: str | None = None) -> list[ParsedChatMessage]:
    rows = _extract_messages(data)
    parsed: list[ParsedChatMessage] = []
    for raw in rows:
        if not isinstance(raw, dict):
            continue
        item = parse_timeline_message(raw, chat_name=chat_name)
        if item is not None:
            parsed.append(item)
    parsed.sort(key=lambda m: m.sent_at)
    return parsed


def parse_timeline_message(
    raw: dict[str, Any],
    *,
    chat_name: str | None = None,
) -> ParsedChatMessage | None:
    sender = (raw.get("sender") or "").strip()
    if not sender and not raw.get("is_from_me"):
        sender = "未知"

    sent_at = _parse_time(raw)
    if sent_at is None:
        return None

    kind = (raw.get("kind") or "text").strip().lower()
    msg_type = _kind_to_msg_type(kind)
    content = _message_content(raw, kind, chat_name=chat_name)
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


def _message_content(raw: dict[str, Any], kind: str, *, chat_name: str | None = None) -> str:
    if kind == "voice":
        transcript = _voice_transcript(raw)
        if not transcript and chat_name:
            transcript = _voice_transcript_via_api(chat_name, raw)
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
        status = str(voice.get("transcript_status") or "").strip()
        if status == "ok":
            return ""
    nested = raw.get("voice.transcript")
    if isinstance(nested, str) and nested.strip():
        return nested.strip()
    return ""


def _local_id_from_raw(raw: dict[str, Any]) -> int | None:
    lid = raw.get("local_id")
    if isinstance(lid, int) and lid > 0:
        return lid
    msg_id = raw.get("id")
    if isinstance(msg_id, dict):
        inner = msg_id.get("local_id")
        if isinstance(inner, int) and inner > 0:
            return inner
    return None


def _voice_transcript_via_api(chat_name: str, raw: dict[str, Any]) -> str:
    client = get_wechat_kit_client()
    lid = _local_id_from_raw(raw)
    if client is None or lid is None:
        return ""
    try:
        payload = client.voice_transcript(chat_name, lid, wait_sec=2)
    except WechatKitError:
        return ""
    if str(payload.get("transcript_status") or "") != "ok":
        return ""
    text = payload.get("transcript")
    return text.strip() if isinstance(text, str) and text.strip() else ""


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
