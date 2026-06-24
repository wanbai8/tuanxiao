"""群聊展示名：优先用户维护的简称。"""

from __future__ import annotations

import re

_EMOJI_RE = re.compile(
    r"[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0000FE00-\U0000FEFF"
    r"\U0001F000-\U0001F02F\U0000200D\U000020E3]+",
    re.UNICODE,
)


def fallback_short_name(full_name: str, *, max_len: int = 8) -> str:
    plain = _EMOJI_RE.sub("", full_name or "")
    plain = re.sub(r"[^\u4e00-\u9fa5a-zA-Z0-9]", "", plain)
    if not plain:
        plain = (full_name or "").strip()
    if len(plain) > max_len:
        return f"{plain[:max_len]}…"
    return plain or "群聊"


def chat_display_name(full_name: str, short_name: str | None = "") -> str:
    s = (short_name or "").strip()
    if s:
        return s
    return fallback_short_name(full_name)
