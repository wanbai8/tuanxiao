"""从团长开团公告解析产品字段与别名。"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

ANNOUNCE_RE = re.compile(
    r"团品|团购价|开团价|福利价|💰|今年首团|美食来喽|到店现砍|活鹅现卤|卤鹅："
)
SUMMARY_RE = re.compile(r"团品汇总|以上团品|群公告\s*\d")
SENDER_MARKERS = ("小毛", "土特产店")

# 品名 → 公告匹配关键词
PRODUCT_KEYWORDS: dict[str, list[str]] = {
    "黄心瓜": ["黄心", "油桃", "厚尊"],
    "泡鲁达": ["泡鲁达", "好鲁达"],
    "香菇卷粉": ["香菇", "董家湾76号小卷粉", "董家湾76号"],
    "混合卷粉": ["混合", "董家湾76号小卷粉", "董家湾76号"],
    "木耳卷粉": ["木耳", "董家湾76号小卷粉", "董家湾76号", "木耳小卷粉"],
    "卷粉": ["凉卷粉", "卷粉"],
    "凉米线": ["凉米线", "火烧肉凉米线"],
    "火烧肉米线": ["火烧肉米线", "火烧肉干拌", "腾冲"],
    "荔枝": ["荔枝", "无核"],
    "莲雾": ["莲雾", "黑金刚"],
    "生蚝": ["生蚝", "鹅蛋"],
    "紫洋芋": ["紫洋芋", "洋芋", "土豆"],
    "李子": ["李子", "五月脆"],
    "芒果": ["芒果", "蜜芒", "太阳蜜"],
    "黄焖鸡": ["黄焖鸡", "辣子鸡", "沾益"],
    "叉烧包": ["叉烧包"],
    "回饼": ["回饼", "冬瓜"],
    "西瓜": ["西瓜", "厚尊"],
    "粽子": ["粽子"],
    "小香粽": ["小香粽", "香粽"],
    "鲜肉包": ["鲜肉包", "鲜肉馅", "世馨", "世鑫", "破酥包", "破酥", "酱肉包", "招牌酱肉"],
    "破酥包": ["破酥包", "破酥", "世馨", "酱肉包", "招牌酱肉", "麻辣牛肉包", "香菇包"],
    "蒜蓉酥皮鸡脚": ["蒜蓉酥皮", "蒜蓉虎皮", "虎皮鸡脚", "酥皮鸡脚", "蒜蓉"],
    "鹅掌": ["鹅掌", "卤鹅", "富民卤鹅", "富民"],
}

EMOJI_RE = re.compile(
    r"[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0000FE00-\U0000FEFF"
    r"\U0001F000-\U0001F02F\U0000200D\U000020E3]+",
    re.UNICODE,
)
PRICE_RE = re.compile(
    r"(?:💰|团购价|开团价|福利价|大果价)?[：:\s]*"
    r"(\d+(?:\.\d+)?)\s*元\s*/?\s*([^\n，,。⏰]+)?",
    re.I,
)
SPEC_RE = re.compile(r"规格[：:]\s*([^\n💰⏰]+)")
BAOZI_SPEC_RE = re.compile(r"包子规格[：:]\s*([^\n]+)")
VARIANT_WEIGHT_RE = re.compile(r"[（(](\d+(?:\.\d+)?\s*克\s*/\s*个)[）)]")
UNIT_ALIASES = {
    "公斤": "公斤",
    "kg": "公斤",
    "斤": "斤",
    "件": "件",
    "盒": "盒",
    "个": "个",
    "份": "份",
    "袋": "袋",
    "只": "只",
    "板": "板",
}


@dataclass
class ParsedAnnouncement:
    raw_text: str
    short_desc: str = ""
    detail: str = ""
    spec: str = ""
    unit_price: float | None = None
    unit: str = ""
    aliases: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)


# 品名 → 至少命中其一才视为匹配（避免「卤鹅」误配鹅掌等）
STRICT_MATCH_KEYWORDS: dict[str, list[str]] = {
    "鹅掌": ["鹅掌", "富民", "富民卤鹅"],
    "鲜肉包": ["鲜肉包", "世馨", "世馨破酥", "破酥包", "破酥", "酱肉包", "招牌酱肉"],
    "破酥包": ["破酥包", "世馨破酥", "世馨", "破酥", "酱肉包"],
    # 董家湾系列：必须命中具体口味，不能仅靠店名
    "混合卷粉": ["混合"],
    "香菇卷粉": ["香菇"],
    "木耳卷粉": ["木耳"],
    "木耳": ["木耳"],
    "泡鲁达": ["泡鲁达", "好鲁达"],
    # 短品名禁止子串误配（土鸡蛋蛋糕、面包配料「新鲜鸡蛋」）
    "鸡蛋": ["散养头生土鸡蛋", "头生土鸡蛋", "鸡蛋1板"],
}

# 董家湾公告口味顺序（与团长文案「混合/香菇/木耳/…/泡鲁达」一致）→ 口味图序号
DONGJIAWAN_FLAVOR_INDEX: dict[str, int] = {
    "混合卷粉": 0,
    "香菇卷粉": 1,
    "木耳卷粉": 2,
    "木耳": 2,
    "泡鲁达": 4,
    "卷粉": 0,
}
DONGJIAWAN_MARKER = "董家湾"


def is_summary_announcement(text: str) -> bool:
    return bool(SUMMARY_RE.search(text))


def is_announcement_sender(sender: str) -> bool:
    return any(m in sender for m in SENDER_MARKERS)


def extract_announcement_product_title(text: str) -> str:
    """开团公告首行品名，如「普洱医院大面包」。"""
    if not ANNOUNCE_RE.search(text) or is_summary_announcement(text):
        return ""
    for raw in text.splitlines()[:8]:
        line = _clean_alias(raw)
        if not line or len(line) < 2:
            continue
        if re.search(r"团品", line) and len(line) <= 16:
            continue
        if re.fullmatch(r"[—\-－]+", line):
            continue
        if re.search(r"元|欢迎|预定|取货|到店|精选|优质", line):
            continue
        if len(line) <= 24:
            return line
    return ""


# 开团标题与 catalog 品名不一致时的桥接（如「世馨破酥包」→ 鲜肉包/破酥包）
TITLE_PRODUCT_BRIDGE: dict[str, list[str]] = {
    "鲜肉包": ["世馨", "破酥", "破酥包", "酱肉包", "招牌酱肉"],
    "破酥包": ["世馨", "破酥", "破酥包", "酱肉包"],
}


def announcement_matches_product(announce_title: str, product_name: str) -> bool:
    """订单品名是否属于该开团公告（含「普洱面包原味」↔「普洱医院大面包」）。"""
    a = _clean_alias(announce_title)
    p = _clean_alias(product_name)
    if not a or not p:
        return False
    if a in p or p in a:
        return True
    for kw in TITLE_PRODUCT_BRIDGE.get(product_name, []):
        if kw in a or kw in announce_title:
            return True
    n = min(len(a), len(p))
    for size in range(n, 1, -1):
        for i in range(len(a) - size + 1):
            sub = a[i : i + size]
            if sub in p:
                return True
    return False


def product_in_text(canonical: str, text: str) -> bool:
    """公告是否属于该产品。优先对开团标题匹配，避免「鸡蛋」误命中面包配料句。"""
    title = extract_announcement_product_title(text)
    if title:
        return announcement_matches_product(title, canonical)
    strict = STRICT_MATCH_KEYWORDS.get(canonical)
    if strict is not None:
        return any(k in text for k in strict)
    if canonical in text:
        return True
    for kw in PRODUCT_KEYWORDS.get(canonical, []):
        if kw in text:
            return True
    return False


def pick_cover_image(canonical: str, image_urls: list[str], *, announcement_text: str = "") -> str:
    """同一公告多口味时，按口味序号选封面，避免全用第一张店招图。"""
    if not image_urls:
        return ""
    is_dongjiawan = (
        DONGJIAWAN_MARKER in announcement_text or canonical in DONGJIAWAN_FLAVOR_INDEX
    )
    if is_dongjiawan and canonical in DONGJIAWAN_FLAVOR_INDEX:
        flavor_idx = DONGJIAWAN_FLAVOR_INDEX[canonical]
        # 第一张多为「董家湾76号」合成店招，口味实拍通常从第二张起
        base = 1 if len(image_urls) > 1 else 0
        slot = base + flavor_idx
        return image_urls[min(slot, len(image_urls) - 1)]
    return image_urls[0]


def _clean_text(s: str) -> str:
    t = EMOJI_RE.sub("", s or "")
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _clean_alias(s: str) -> str:
    t = _clean_text(s)
    t = re.sub(r"[•·—●\-\s\d月日🈷️]+", " ", t)
    t = re.sub(r"\s+", "", t).strip()
    return t


def _normalize_unit(raw: str | None) -> str:
    if not raw:
        return ""
    text = raw.strip().replace("／", "/")
    parts = [p.strip() for p in text.split("/") if p.strip()]
    if "盒" in parts and "公斤" in parts:
        return "盒"
    for p in parts:
        for key, unit in UNIT_ALIASES.items():
            if key in p.lower():
                return unit
    if parts:
        last = parts[-1]
        if last in UNIT_ALIASES.values():
            return last
    return ""


def _is_good_alias(c: str, canonical: str, keywords: list[str]) -> bool:
    if not c or c == canonical or len(c) < 3 or len(c) > 28:
        return False
    if re.search(r"元|欢迎|预定|取货|像|真正|实现|感觉|治愈|疲劳|一口|果冻", c):
        return False
    if re.search(r"(.)\1{2,}", c):
        return False
    roots = [canonical, *[k for k in keywords if len(k) >= 2]]
    if not any(r in c for r in roots):
        return False
    # 过长的营销句不要
    if len(c) > 12 and canonical not in c:
        return False
    return True


def _normalize_spec_text(raw: str) -> str:
    t = EMOJI_RE.sub("", raw or "")
    t = re.sub(r"\s+", " ", t).strip()
    return t[:128]


def _extract_spec(text: str) -> str:
    """提取规格：包子规格行 + 编号口味单独克重。"""
    parts: list[str] = []
    m = BAOZI_SPEC_RE.search(text) or SPEC_RE.search(text)
    if m:
        parts.append(_normalize_spec_text(m.group(1)))

    from shared.integrations.catalog_variants import _VARIANT_LINE, normalize_marker

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        vm = VARIANT_WEIGHT_RE.search(line)
        if not vm:
            continue
        weight = re.sub(r"\s+", "", vm.group(1))
        vm_line = _VARIANT_LINE.match(line)
        name = (vm_line.group("name").strip() if vm_line else "").strip()
        if name:
            marker_m = re.match(r"^([\u2460-\u2473①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳]|\d{1,2})", line)
            marker = normalize_marker(marker_m.group(1)) if marker_m else ""
            label = f"{marker}{name}" if marker else name
            entry = f"{label}：{weight}"
            if entry not in parts:
                parts.append(entry)
    return "；".join(parts)[:256]


def _extract_price_unit(text: str) -> tuple[float | None, str]:
    best_price: float | None = None
    best_unit = ""
    bundle = re.search(r"(\d+(?:\.\d+)?)\s*元\s*(\d+)\s*个", text)
    if bundle:
        try:
            return float(bundle.group(1)), f"{int(bundle.group(2))}个"
        except (TypeError, ValueError):
            pass
    for m in PRICE_RE.finditer(text):
        try:
            price = float(m.group(1))
        except (TypeError, ValueError):
            continue
        unit = _normalize_unit(m.group(2))
        if best_price is None or price > 0:
            best_price = price
            if unit:
                best_unit = unit
    return best_price, best_unit


def _extract_short_desc(text: str, canonical: str) -> str:
    keywords = [canonical, *PRODUCT_KEYWORDS.get(canonical, [])]
    for line in text.splitlines():
        line = _clean_alias(line)
        if not line or len(line) < 4:
            continue
        if re.search(r"元|欢迎|预定|取货|团品", line):
            continue
        if any(k in line for k in keywords):
            return line[:80]
    m = re.search(r"[•·]([^•·\n]{4,40})[•·]", text)
    if m:
        return _clean_alias(m.group(1))[:80]
    return ""


def _format_detail(text: str) -> str:
    lines: list[str] = []
    for raw in text.splitlines():
        line = _clean_alias(raw)
        if not line:
            if lines and lines[-1] != "":
                lines.append("")
            continue
        if re.match(r"^\d+月\d+日", line) and "团品" in line:
            continue
        lines.append(line)
    detail = "\n".join(lines).strip()
    detail = re.sub(r"\n{3,}", "\n\n", detail)
    return detail[:2000]


def _extract_aliases(text: str, canonical: str) -> list[str]:
    keywords = PRODUCT_KEYWORDS.get(canonical, [])
    candidates: set[str] = set()

    for m in re.finditer(r"【([^】]{2,48})】", text):
        candidates.add(_clean_alias(m.group(1)))
    for m in re.finditer(r"[•·]([^•·\n]{2,48})[•·]", text):
        candidates.add(_clean_alias(m.group(1)))
    sm = SPEC_RE.search(text)
    if sm:
        candidates.add(_clean_alias(sm.group(1)))

    # 品类 + 常见修饰
    for kw in keywords:
        if kw != canonical and kw in text:
            candidates.add(kw)
    for pat in (
        rf"有机{re.escape(canonical)}",
        rf"无核{re.escape(canonical)}",
        rf"基地直采.*?{re.escape(canonical)}",
        rf"不用吐核的{re.escape(canonical)}",
    ):
        for m in re.finditer(pat, text):
            candidates.add(_clean_alias(m.group(0)))

    aliases: list[str] = []
    for c in sorted(candidates, key=len, reverse=True):
        if not _is_good_alias(c, canonical, keywords):
            continue
        if c not in aliases:
            aliases.append(c)
    return aliases[:12]


def _extract_tags(canonical: str, text: str) -> list[str]:
    tags: list[str] = []
    mapping = {
        "水果": ("荔枝", "莲雾", "李子", "芒果", "西瓜", "黄心瓜"),
        "蔬菜": ("紫洋芋", "洋芋"),
        "海鲜": ("生蚝",),
        "米线": ("米线", "卷粉"),
        "点心": ("包", "回饼", "粽"),
    }
    for tag, keys in mapping.items():
        if any(k in canonical or k in text for k in keys):
            tags.append(tag)
    if canonical not in tags:
        tags.insert(0, canonical)
    return list(dict.fromkeys(tags))[:6]


def parse_announcement(text: str, canonical: str) -> ParsedAnnouncement:
    raw = text.strip()
    price, unit = _extract_price_unit(raw)
    spec_m = SPEC_RE.search(raw)
    spec = _extract_spec(raw) if (BAOZI_SPEC_RE.search(raw) or spec_m) else ""
    return ParsedAnnouncement(
        raw_text=raw,
        short_desc=_extract_short_desc(raw, canonical),
        detail=_format_detail(raw),
        spec=spec,
        unit_price=price,
        unit=unit,
        aliases=_extract_aliases(raw, canonical),
        tags=_extract_tags(canonical, raw),
    )


if __name__ == "__main__":
    sample = (
        "6🈷️24日团品❸\n🌈普洱医院大面包\n————————————\n"
        "普洱医院大面包，您的健康早餐新选择！\n💰混搭价格:10元3个"
    )
    title = extract_announcement_product_title(sample)
    assert title == "普洱医院大面包", title
    assert announcement_matches_product(title, "普洱面包原味")
    assert announcement_matches_product(title, "面包")
    assert not product_in_text("鸡蛋", sample)
    p = parse_announcement(sample, "面包")
    assert p.unit_price == 10.0 and p.unit == "3个", (p.unit_price, p.unit)
    assert not product_in_text("鸡蛋", "6🈷23日团品汇总：❷🌈个旧下河沟土鸡蛋蛋糕")
    print("ok")
