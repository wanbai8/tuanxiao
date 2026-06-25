"""从开团公告 / 产品库文案解析 ①②⑦ 等编号对应的真实品名。"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from shared.integrations.catalog_announcement import (
    ANNOUNCE_RE,
    extract_announcement_product_title,
    is_announcement_sender,
    product_in_text,
)
from shared.models.message import Message
from shared.models.product_catalog import CatalogListing, CatalogProductVariant, ProductCatalog

_CN_TZ = timezone(timedelta(hours=8))

# ①②…⑳ + Unicode circled digits ⓪-⑳
_MARKER_CHAR = r"[\u2460-\u2473①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳]"
_MARKER_ONLY = re.compile(rf"^(?:{_MARKER_CHAR}|\d{{1,2}})$")
_BASE_MARKER = re.compile(rf"^(.+?)({_MARKER_CHAR}|\d{{1,2}})$")

# 公告行：①凉拌藕片:.元/两  /  ②木姜子鸡脚
_VARIANT_LINE = re.compile(
    rf"^(?P<marker>{_MARKER_CHAR}|\d{{1,2}})\s*"
    rf"(?P<name>[^\n：:元\d]{{2,32}}?)"
    rf"(?:\s*[:：.]|\s+\d|元|$)",
)

# 同行多编号：①酱肉②牛肉（较少见）
_VARIANT_INLINE = re.compile(
    rf"(?P<marker>{_MARKER_CHAR}|\d{{1,2}})"
    rf"(?P<name>[^\d{_MARKER_CHAR}、,，元：:{{2,24}}]+)",
)

_VARIANT_PRICE_LINE = re.compile(
    rf"^(?P<marker>{_MARKER_CHAR}|\d{{1,2}})\s*"
    rf"(?P<name>[^\n：:元\d]{{2,32}}?)"
    rf"\s*(?P<price>\d+(?:\.\d+)?)\s*元\s*/\s*(?P<unit>盒|个|份|斤|两|件|袋|只|板)",
    re.I,
)

_VARIANT_WEIGHT_RE = re.compile(r"[（(](\d+(?:\.\d+)?\s*克\s*/\s*个)[）)]")


@dataclass
class ParsedVariantRow:
    marker: str
    variant_name: str
    spec: str
    unit: str
    unit_price: float
    sort_order: int = 0


def _marker_sort_key(marker: str) -> int:
    m = normalize_marker(marker)
    if m and "\u2460" <= m <= "\u2473":
        return ord(m) - 0x2460 + 1
    if m.isdigit():
        return int(m)
    return 99


def parse_variant_rows_from_announcement(text: str, *, default_spec: str = "") -> list[ParsedVariantRow]:
    """从公告编号行解析口味 SKU（名称、价、单位、规格）。"""
    if not text or not text.strip():
        return []
    base_spec = (default_spec or "").strip()
    rows: list[ParsedVariantRow] = []
    seen: set[str] = set()
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        m = _VARIANT_PRICE_LINE.match(line)
        if not m:
            continue
        marker = normalize_marker(m.group("marker"))
        name = _clean_variant_name(m.group("name"))
        if not marker or not name or marker in seen:
            continue
        try:
            price = float(m.group("price"))
        except (TypeError, ValueError):
            price = 0.0
        unit = (m.group("unit") or "份").strip()
        spec = base_spec
        wm = _VARIANT_WEIGHT_RE.search(line)
        if wm:
            spec = re.sub(r"\s+", "", wm.group(1))
        rows.append(
            ParsedVariantRow(
                marker=marker,
                variant_name=name,
                spec=spec,
                unit=unit,
                unit_price=price,
                sort_order=_marker_sort_key(marker),
            )
        )
        seen.add(marker)
    default_unit = rows[0].unit if rows else "份"
    for marker, name in parse_variant_index_from_announcement(text).items():
        if not marker or marker in seen:
            continue
        rows.append(
            ParsedVariantRow(
                marker=marker,
                variant_name=name,
                spec=base_spec,
                unit=default_unit,
                unit_price=0.0,
                sort_order=_marker_sort_key(marker),
            )
        )
        seen.add(marker)
    rows.sort(key=lambda r: r.sort_order)
    return rows


def normalize_marker(marker: str) -> str:
    """统一编号键，便于 ⑦ / 7 互查。"""
    m = (marker or "").strip()
    if not m:
        return ""
    if len(m) == 1 and "\u2460" <= m <= "\u2473":
        return m
    if m.isdigit():
        n = int(m)
        if 1 <= n <= 20:
            return chr(0x2460 + n - 1)
        return m
    return m


def split_base_and_marker(product_name: str) -> tuple[str, str]:
    """包子⑦ → ('包子', '⑦')；仅编号 → ('', '⑦')；无编号 → ('', '')。"""
    name = (product_name or "").strip()
    if not name:
        return "", ""
    if _MARKER_ONLY.match(name):
        return "", normalize_marker(name)
    m = _BASE_MARKER.match(name)
    if m:
        return m.group(1).strip(), normalize_marker(m.group(2))
    return "", ""


def _clean_variant_name(raw: str) -> str:
    t = re.sub(r"[\[【（(].*?[\]】）)]", "", raw or "")
    t = re.sub(r"[•·—\-－\s]+", "", t).strip()
    t = re.sub(r"[:：.。]+$", "", t).strip()
    return t


def parse_variant_index_from_announcement(text: str) -> dict[str, str]:
    """从公告正文提取 { '⑦': '蒜蓉虎皮鸡脚', ... }。"""
    if not text or not text.strip():
        return {}
    out: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        m = _VARIANT_LINE.match(line)
        if m:
            marker = normalize_marker(m.group("marker"))
            name = _clean_variant_name(m.group("name"))
            if marker and name and len(name) >= 2:
                out[marker] = name
                continue
        for im in _VARIANT_INLINE.finditer(line):
            marker = normalize_marker(im.group("marker"))
            name = _clean_variant_name(im.group("name"))
            if marker and name and len(name) >= 2:
                out.setdefault(marker, name)
    return out


def announcement_matches_base(text: str, base_hint: str) -> bool:
    """公告是否属于该品类（包子、鸡脚等）。"""
    hint = (base_hint or "").strip()
    if not hint or not text:
        return False
    title = extract_announcement_product_title(text)
    if title and (hint in title or title in hint):
        return True
    if hint in text:
        return True
    return product_in_text(hint, text)


def resolve_variant_product_name(
    raw_name: str,
    variant_map: dict[str, str],
    *,
    base_hint: str = "",
) -> str:
    """用公告编号表把 包子⑦ 解析为真实品名；无匹配则返回原名。"""
    if not variant_map:
        return raw_name
    base, marker = split_base_and_marker(raw_name)
    if not marker:
        return raw_name
    hint = base or base_hint
    keys = [marker]
    if marker.isdigit() or ("\u2460" <= marker <= "\u2473"):
        digit = str(ord(marker) - 0x2460 + 1) if "\u2460" <= marker <= "\u2473" else marker
        keys.extend([digit, normalize_marker(digit)])
    seen: set[str] = set()
    for key in keys:
        if not key or key in seen:
            continue
        seen.add(key)
        resolved = variant_map.get(key) or variant_map.get(normalize_marker(key))
        if resolved:
            return resolved
    return raw_name


def _select_primary_listing(
    listings: list[CatalogListing],
    base_hint: str,
) -> CatalogListing | None:
    """取与本单品类最相关的最近一次开团 listing，避免多场团编号冲突。"""
    if not listings:
        return None
    hint = (base_hint or "").strip()
    if hint:
        for row in listings:
            if announcement_matches_base(row.announcement or "", hint):
                return row
    for row in listings:
        if re.search(_MARKER_CHAR, row.announcement or ""):
            return row
    return listings[0]


def _variant_map_from_db(
    db: Session,
    user_id: uuid.UUID,
    *,
    catalog_id: uuid.UUID | None = None,
    base_hint: str = "",
) -> dict[str, str]:
    merged: dict[str, str] = {}
    hint = (base_hint or "").strip()
    var_q = (
        select(CatalogProductVariant, ProductCatalog)
        .join(ProductCatalog, ProductCatalog.id == CatalogProductVariant.catalog_id)
        .where(
            CatalogProductVariant.user_id == user_id,
            CatalogProductVariant.enabled.is_(True),
            ProductCatalog.enabled.is_(True),
        )
    )
    if catalog_id is not None:
        var_q = var_q.where(CatalogProductVariant.catalog_id == catalog_id)
    for variant, cat in db.execute(var_q).all():
        if catalog_id is None and hint:
            blob = f"{cat.canonical_name}\n{cat.detail or ''}"
            if hint not in cat.canonical_name and cat.canonical_name not in hint and hint not in blob:
                continue
        if variant.marker:
            merged.setdefault(variant.marker, variant.variant_name)
        merged.setdefault(variant.variant_name, variant.variant_name)
    return merged


def load_variant_map_for_order(
    db: Session,
    user_id: uuid.UUID,
    chat_id: uuid.UUID,
    *,
    before: datetime | None = None,
    base_hint: str = "",
    window_hours: int = 48,
) -> dict[str, str]:
    """优先用本群最近一次相关开团 listing 的编号表，避免 48h 内多场团 marker 串台。"""
    at = before or datetime.now(_CN_TZ)
    hint = (base_hint or "").strip()

    listing_q = (
        select(CatalogListing)
        .where(
            CatalogListing.user_id == user_id,
            CatalogListing.chat_id == chat_id,
            CatalogListing.announcement != "",
        )
        .order_by(CatalogListing.published_at.desc().nullslast(), CatalogListing.created_at.desc())
        .limit(8)
    )
    if before:
        listing_q = listing_q.where(
            (CatalogListing.published_at.is_(None)) | (CatalogListing.published_at <= before)
        )
    listings = list(db.execute(listing_q).scalars())
    primary = _select_primary_listing(listings, hint)

    if primary and (primary.announcement or "").strip():
        merged = parse_variant_index_from_announcement(primary.announcement)
        merged.update(
            _variant_map_from_db(
                db, user_id, catalog_id=primary.catalog_id, base_hint=hint
            )
        )
        return merged

    texts: list[str] = []
    cat_q = select(ProductCatalog).where(
        ProductCatalog.user_id == user_id,
        ProductCatalog.enabled.is_(True),
    )
    if hint:
        for cat in db.execute(cat_q).scalars():
            blob = f"{cat.detail}\n{cat.short_desc}"
            if hint in cat.canonical_name or cat.canonical_name in hint or hint in blob:
                if blob.strip():
                    texts.append(blob)
    else:
        for cat in db.execute(cat_q.limit(40)).scalars():
            blob = cat.detail or ""
            if re.search(_MARKER_CHAR, blob):
                texts.append(blob)

    since = at - timedelta(hours=window_hours)
    for msg in db.execute(
        select(Message)
        .where(
            Message.chat_id == chat_id,
            Message.msg_type == "text",
            Message.sent_at >= since,
            Message.sent_at <= at,
        )
        .order_by(Message.sent_at.desc())
        .limit(20)
    ).scalars():
        body = (msg.content or "").strip()
        if not body or not ANNOUNCE_RE.search(body):
            continue
        if not is_announcement_sender(msg.sender_nickname or "") and not re.search(_MARKER_CHAR, body):
            continue
        texts.append(body)

    merged: dict[str, str] = {}
    for text in texts:
        if hint and not announcement_matches_base(text, hint):
            continue
        for key, val in parse_variant_index_from_announcement(text).items():
            merged.setdefault(key, val)
    merged.update(_variant_map_from_db(db, user_id, base_hint=hint))
    return merged


def resolve_draft_product_names(
    db: Session,
    user_id: uuid.UUID,
    chat_id: uuid.UUID,
    *,
    before: datetime | None,
    product_names: list[str],
) -> dict[str, str]:
    """批量解析：{ '包子⑦': '蒜蓉虎皮鸡脚', ... }。"""
    if not product_names:
        return {}
    bases = {split_base_and_marker(n)[0] for n in product_names}
    bases = {b for b in bases if b}
    base_hint = next(iter(bases), "") if len(bases) == 1 else ""
    if not base_hint:
        for n in product_names:
            b, mk = split_base_and_marker(n)
            if b:
                base_hint = b
                break
    variant_map = load_variant_map_for_order(
        db, user_id, chat_id, before=before, base_hint=base_hint
    )
    if not variant_map:
        return {}
    out: dict[str, str] = {}
    for raw in product_names:
        resolved = resolve_variant_product_name(raw, variant_map, base_hint=base_hint)
        if resolved != raw:
            out[raw] = resolved
    return out
