"""接龙消息规则解析（基于真实群聊语法，见 docs/ORDER_SYNTAX.md）。"""

from __future__ import annotations

import re
from dataclasses import dataclass

from analyzer.syntax import ANNOUNCEMENT, CN_NUM, ORDER_HINT, PRICE_NOISE, QTY, SKIP_PREFIXES, UNITS, count_qty_unit_spans, normalize_units
from analyzer.quantity import COUNT_UNITS
from analyzer.text_clean import normalize_product_name_for_match, strip_at_mentions
from analyzer.cancel import is_cancel_message

_SEGMENT_SPLIT = re.compile(r"[，,]+")  # 顿号「、」用于连接商品，不拆段
_TAIL_RE = re.compile(rf"^(?P<product>.+?)(?P<qty_raw>{QTY})(?P<unit>{UNITS})$")
_HEAD_RE = re.compile(rf"^(?P<qty_raw>{QTY})(?P<unit>{UNITS})(?P<product>.+)$")
_CIRCLED_DIGIT = r"[\u2460-\u2473]"
_VARIANT_ONLY = re.compile(rf"^(?:{_CIRCLED_DIGIT}|[①②③④⑤⑥⑦⑧⑨⑩]|\d+)$")
_GE_RE = re.compile(rf"^(?P<products>.+?)各(?P<qty_raw>{QTY})(?P<unit>{UNITS})$")
_CONCAT_RE = re.compile(r"([\u4e00-\u9fa5A-Za-z·\d]+?)(\d+)(?=[\u4e00-\u9fa5A-Za-z·]|$)")
_BARE_END_RE = re.compile(r"^(.+?)(\d+)$")
_YAO_RE = re.compile(rf"^要(?P<qty_raw>{QTY})(?P<unit>{UNITS})(?P<product>.+)?$")
_PLUS_RE = re.compile(r"[+加]\s*(\d+)\s*(份|个|斤|盒|袋|瓶)?")
# 市两：二两肥肠 / 要2两冷吃猪肝（数量里的「两」与单位「两」不同）
_LIANG_QTY = r"[二两三俩\d]+"
_LIANG_WEIGHT_RE = re.compile(rf"^(?P<qty_raw>{_LIANG_QTY})两(?P<product>.+)$")
_VERB_PREFIX_RE = re.compile(r"^(?:给我来|我要来|给我|我要|先来|再来|还要|再要|要|订|来)")


@dataclass(frozen=True)
class RuleOrderDraft:
    buyer_nickname: str
    product_name: str
    quantity: float
    unit: str
    confidence: float
    needs_review: bool


_QUESTION = re.compile(r"多少|怎么卖|多少钱|怎么[卖买]|什么价|报量|吗[？?]?$|[？?]$|多余|有没有|还有吗")


def looks_like_order(text: str) -> bool:
    body = normalize_units(text)
    if not body or any(body.startswith(p) for p in SKIP_PREFIXES):
        return False
    if _QUESTION.search(body):
        return False
    if re.fullmatch(r"[\d\s\.\-+]+", body):
        return False
    if is_cancel_message(body) and "要" not in body and not re.search(rf"{QTY}(?:{UNITS})", body):
        return False
    if ANNOUNCEMENT.search(body):
        return False
    if PRICE_NOISE.search(body) and not ORDER_HINT.search(body):
        return False
    if len(body) > 80 and not ORDER_HINT.search(body):
        return False
    if ORDER_HINT.search(body):
        return True
    # 灰棕2 / 酱肉包1 — 仅短句
    if len(body) <= 24 and (_BARE_END_RE.match(body) or _CONCAT_RE.search(body)):
        return True
    return False


def parse_order_text(text: str, buyer_nickname: str) -> list[RuleOrderDraft]:
    body = _clean_body(text)
    if not looks_like_order(body):
        return []

    drafts: list[RuleOrderDraft] = []
    for seg in _SEGMENT_SPLIT.split(body):
        seg = seg.strip()
        if not seg:
            continue
        drafts.extend(_parse_segment(seg, buyer_nickname))

    if not drafts and body:
        drafts.extend(_parse_segment(body, buyer_nickname))
    return _dedupe(drafts)


def is_rules_incomplete(text: str, drafts: list[RuleOrderDraft]) -> bool:
    """逗号/空格多品时，若仍有片段规则解析不出且像下单，应交给 LLM。"""
    body = _clean_body(text)
    hint_n = count_qty_unit_spans(body)
    if hint_n >= 2 and len(drafts) < hint_n:
        return True
    segments = [s.strip() for s in _SEGMENT_SPLIT.split(body) if s.strip()]
    if len(segments) <= 1 or not drafts:
        return False
    for seg in segments:
        if _parse_segment(seg, "_"):
            continue
        seg_body = _strip_verb_prefix(seg)
        if looks_like_order(seg_body) or looks_like_order(seg):
            return True
    return False


def _clean_body(text: str) -> str:
    body = normalize_units(text)
    if body.startswith("↳"):
        body = re.sub(r"^↳\s*回复[^:]+:\s*", "", body).strip()
    return re.sub(r"@\S+", "", body).strip()


def _strip_verb_prefix(seg: str) -> str:
    return _VERB_PREFIX_RE.sub("", seg.strip()).strip()


def _parse_segment(seg: str, buyer: str) -> list[RuleOrderDraft]:
    seg = _strip_verb_prefix(seg.strip())
    if not seg:
        return []

    space_drafts = _try_space_split(seg, buyer)
    if space_drafts:
        return space_drafts

    dunhao_drafts = _try_dunhao_split(seg, buyer)
    if dunhao_drafts:
        return dunhao_drafts

    return _parse_segment_flat(seg, buyer)


def _try_dunhao_split(seg: str, buyer: str) -> list[RuleOrderDraft] | None:
    """馒头一份、虾肉馄饨一盒 — 顿号多品且各段自带数量（见 ORDER_SYNTAX §1.6）。"""
    if "、" not in seg or "各" in seg:
        return None
    parts = [p.strip() for p in seg.split("、") if p.strip()]
    if len(parts) < 2:
        return None
    all_drafts: list[RuleOrderDraft] = []
    for part in parts:
        chunk = _parse_segment_flat(part, buyer)
        if not chunk:
            return None
        all_drafts.extend(chunk)
    return all_drafts if len(all_drafts) >= 2 else None


def _try_space_split(seg: str, buyer: str) -> list[RuleOrderDraft] | None:
    """芒果2斤 菠萝饭两个 → 按空格拆成多品（每段须能独立解析）。"""
    if not re.search(r"\s", seg):
        return None
    parts = [p for p in re.split(r"\s+", seg) if p]
    if len(parts) < 2:
        return None
    all_drafts: list[RuleOrderDraft] = []
    for part in parts:
        chunk = _parse_segment_flat(part, buyer)
        if not chunk:
            return None
        all_drafts.extend(chunk)
    return all_drafts if len(all_drafts) >= 2 else None


def _parse_segment_flat(seg: str, buyer: str) -> list[RuleOrderDraft]:
    seg = seg.strip()
    if not seg:
        return []

    m = _LIANG_WEIGHT_RE.match(seg)
    if m:
        product = (m.group("product") or "").strip()
        qty = _parse_qty(m.group("qty_raw") or "")
        if product and qty and len(product) >= 2:
            return [_draft(buyer, product, qty, "两", 0.86, False)]

    m = _YAO_RE.match(seg)
    if m:
        product = (m.group("product") or "").strip() or "未命名"
        qty = _parse_qty(m.group("qty_raw") or "")
        unit = _normalize_unit(m.group("unit"))
        if qty and unit:
            return [_draft(buyer, product, qty, unit, 0.85, not bool(m.group("product")))]

    m = _PLUS_RE.search(seg)
    if m:
        unit = m.group(2) or "份"
        return [_draft(buyer, "加单", float(m.group(1)), unit, 0.7, True)]

    # 李子也还要半公斤（须在 TAIL_RE 前，避免「还要」+半+公斤误拆）
    m = re.match(r"^(?P<product>.+?)(?:也)?还要半(?P<base>公斤|斤|千克)\.?$", seg)
    if m:
        prod = re.sub(r"^(?:昨天买的|前天买的|上次买的)", "", m.group("product")).strip()
        if len(prod) >= 2:
            return [_draft(buyer, prod, 0.5, _normalize_unit(m.group("base")), 0.88, False)]

    m = _GE_RE.match(seg)
    if m:
        names = _expand_shared_qty_products(re.split(r"[、,，]", m.group("products")))
        qty = _parse_qty(m.group("qty_raw"))
        unit = _normalize_unit(m.group("unit"))
        if qty and unit:
            return [
                _draft(buyer, n.strip(), qty, unit, 0.85, False)
                for n in names
                if n.strip() and len(n.strip()) >= 2
            ]

    # 商品 1 份（数字与单位之间多空格）
    m = re.compile(rf"^(?P<product>.+?)\s+(?P<qty_raw>{QTY})\s+(?P<unit>{UNITS})$").match(seg)
    if m:
        product = m.group("product").strip()
        qty = _parse_qty(m.group("qty_raw") or "")
        unit = _normalize_unit(m.group("unit"))
        if product and qty and unit:
            return [_draft(buyer, product, qty, unit, 0.86, False)]

    m = _TAIL_RE.match(seg) or _HEAD_RE.match(seg)
    if m:
        product = (m.group("product") or "").strip()
        qty = _parse_qty(m.group("qty_raw") or "")
        unit = _normalize_unit(m.group("unit"))
        if product and qty and unit:
            conf = 0.88 if unit in COUNT_UNITS or unit in ("斤", "公斤") else 0.75
            return [_draft(buyer, product, qty, unit, conf, conf < 0.8)]
        # 仅「两公斤」无量词商品名 → 不产行，交给上下文/LLM
        if not product and qty and unit:
            return []

    # 糖腿1银丝卷1 / 酱肉包1牛肉包1
    concat = _CONCAT_RE.findall(seg)
    if len(concat) >= 2:
        return [_draft(buyer, p, float(n), "份", 0.8, False) for p, n in concat if p and int(n) > 0]

    # 灰棕2 / 粽子1
    m = _BARE_END_RE.match(seg)
    if m and len(m.group(1)) >= 2:
        return [_draft(buyer, m.group(1).strip(), float(m.group(2)), "份", 0.75, True)]

    return []


def _product_base_prefix(name: str) -> str:
    """包子① → 包子；无编号后缀则返回整名。"""
    m = re.match(rf"^(.+?)(?:{_CIRCLED_DIGIT}|[①②③④⑤⑥⑦⑧⑨⑩]|\d+)$", name.strip())
    return m.group(1) if m else name.strip()


def _expand_shared_qty_products(names: list[str]) -> list[str]:
    """包子①、⑦各一份 → [包子①, 包子⑦]（省略共用的品名前缀）。"""
    cleaned = [n.strip() for n in names if n and n.strip()]
    if not cleaned:
        return []
    base = _product_base_prefix(cleaned[0])
    out: list[str] = [cleaned[0]]
    for part in cleaned[1:]:
        if _VARIANT_ONLY.match(part) and base:
            out.append(f"{base}{part}")
        else:
            out.append(part)
            maybe_base = _product_base_prefix(part)
            if maybe_base and maybe_base != part:
                base = maybe_base
    return out


def _normalize_unit(unit: str) -> str:
    u = (unit or "份").strip()
    if re.fullmatch(r"(?i)kg", u):
        return "公斤"
    if u == "千克":
        return "公斤"
    return u


def _parse_qty(raw: str) -> float | None:
    s = raw.strip()
    if re.fullmatch(r"\d+(?:\.\d+)?", s):
        v = float(s)
        return v if v > 0 else None
    if s == "半":
        return 0.5
    if len(s) == 1 and s in CN_NUM:
        v = CN_NUM[s]
        return v if v > 0 else None
    if s.startswith("十"):
        rest = s[1:]
        if not rest:
            return 10.0
        if rest in CN_NUM:
            return 10.0 + CN_NUM[rest]
    return None


def _draft(
    buyer: str,
    product: str,
    qty: float,
    unit: str,
    conf: float,
    review: bool,
) -> RuleOrderDraft:
    product = normalize_product_name_for_match(strip_at_mentions(product.strip()))
    qty_out: int | float = int(qty) if qty.is_integer() else qty
    return RuleOrderDraft(
        buyer_nickname=buyer,
        product_name=product,
        quantity=qty_out,
        unit=unit,
        confidence=conf,
        needs_review=review,
    )


def _dedupe(drafts: list[RuleOrderDraft]) -> list[RuleOrderDraft]:
    seen: set[tuple] = set()
    out: list[RuleOrderDraft] = []
    for d in drafts:
        key = (d.product_name, d.quantity, d.unit)
        if key in seen:
            continue
        seen.add(key)
        out.append(d)
    return out
