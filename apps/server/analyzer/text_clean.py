"""接龙文本清洗（@提及等）。"""

from __future__ import annotations

import re

_AT_MENTION_RE = re.compile(r"@\S+")


def strip_at_mentions(text: str) -> str:
    """去掉 @团长/@店铺 等微信提及。"""
    s = _AT_MENTION_RE.sub(" ", text or "")
    return re.sub(r"\s+", " ", s).strip()


# ponytail: @店铺名 不得进 product_name
assert strip_at_mentions("@②土特产店-小毛 泡鲁达") == "泡鲁达"
assert strip_at_mentions("@小丸子 肥肠") == "肥肠"
