"""接龙文本清洗（@提及、编号前缀、口语尾缀等）。"""

from __future__ import annotations

import re

_AT_MENTION_RE = re.compile(r"@\S+")
_MARKER_CHAR = r"[\u2460-\u2473①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳]"
_LEADING_MARKER_RE = re.compile(rf"^({_MARKER_CHAR}|\d{{1,2}})\s*(.+)$")
_TRAILING_NOISE_RE = re.compile(r"(?:订|定|一下|来了|呗|啊|哦|吧|呢|哈|喽|呀|咯)$")
# 群聊常见笔误（整词）
_KNOWN_TYPOS: dict[str, str] = {
    "生耗": "生蚝",
}
# 单字谐音替换（各替换一次生成候选）
_HOMOPHONE_CHARS: tuple[tuple[str, str], ...] = (("耗", "蚝"),)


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


def apply_typo_variants(name: str) -> list[str]:
    n = (name or "").strip()
    if not n:
        return []
    out: list[str] = []
    fixed = _KNOWN_TYPOS.get(n)
    if fixed:
        out.append(fixed)
    for a, b in _HOMOPHONE_CHARS:
        if a in n:
            out.append(n.replace(a, b, 1))
        if b in n:
            out.append(n.replace(b, a, 1))
    return out


def normalize_product_name_for_match(name: str) -> str:
    """比对产品库前的品名规范化。"""
    _, rest = split_leading_marker(name)
    rest = strip_trailing_order_noise(rest)
    return _KNOWN_TYPOS.get(rest, rest)


def match_name_candidates(raw_name: str) -> list[str]:
    """生成比对候选（原串 + 规范化 + 去编号 + 笔误）。"""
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
    for variant in apply_typo_variants(norm):
        add(variant)
    return out


# ponytail: @店铺名 不得进 product_name
assert strip_at_mentions("@②土特产店-小毛 泡鲁达") == "泡鲁达"
assert strip_at_mentions("@小丸子 肥肠") == "肥肠"
assert normalize_product_name_for_match("①嘎洒酸笋鱼") == "嘎洒酸笋鱼"
assert normalize_product_name_for_match("老酱鱼订") == "老酱鱼"
assert normalize_product_name_for_match("生耗") == "生蚝"
assert "生蚝" in match_name_candidates("生耗")
assert split_leading_marker("①嘎洒酸笋鱼") == ("①", "嘎洒酸笋鱼")
