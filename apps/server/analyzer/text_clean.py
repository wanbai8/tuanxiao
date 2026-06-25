"""接龙文本清洗（@提及、编号前缀、口语尾缀等）。"""

from __future__ import annotations

import re

_AT_MENTION_RE = re.compile(r"@\S+")
_MARKER_CHAR = r"[\u2460-\u2473①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳]"
_LEADING_MARKER_RE = re.compile(rf"^({_MARKER_CHAR}|\d{{1,2}})\s*(.+)$")
_TRAILING_NOISE_RE = re.compile(r"(?:订|定|一下|来了|呗|啊|哦|吧|呢|哈|喽|呀|咯)$")


def strip_at_mentions(text: str) -> str:
    """去掉 @团长/@店铺 等微信提及。"""
    s = _AT_MENTION_RE.sub(" ", text or "")
    return re.sub(r"\s+", " ", s).strip()


def split_leading_marker(name: str) -> tuple[str, str]:
    """①嘎洒酸笋鱼 → ('①', '嘎洒酸笋鱼')。"""
    m = _LEADING_MARKER_RE.match((name or "").strip())
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return "", (name or "").strip()


def strip_trailing_order_noise(name: str) -> str:
    """老酱鱼订 → 老酱鱼。"""
    s = (name or "").strip()
    while True:
        n = _TRAILING_NOISE_RE.sub("", s).strip()
        if n == s:
            return s
        s = n


def normalize_product_name_for_match(name: str) -> str:
    """比对产品库前的品名规范化。"""
    _, rest = split_leading_marker(name)
    return strip_trailing_order_noise(rest)


def match_name_candidates(raw_name: str) -> list[str]:
    """生成比对候选（原串 + 规范化 + 去编号）。"""
    raw = (raw_name or "").strip()
    if not raw:
        return []
    out: list[str] = []

    def add(s: str) -> None:
        t = (s or "").strip()
        if t and t not in out:
            out.append(t)

    add(raw)
    norm = normalize_product_name_for_match(raw)
    add(norm)
    _marker, rest = split_leading_marker(raw)
    add(rest)
    return out


# ponytail: @店铺名 不得进 product_name
assert strip_at_mentions("@②土特产店-小毛 泡鲁达") == "泡鲁达"
assert strip_at_mentions("@小丸子 肥肠") == "肥肠"
assert normalize_product_name_for_match("①嘎洒酸笋鱼") == "嘎洒酸笋鱼"
assert normalize_product_name_for_match("老酱鱼订") == "老酱鱼"
assert split_leading_marker("①嘎洒酸笋鱼") == ("①", "嘎洒酸笋鱼")
