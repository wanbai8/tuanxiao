"""订单行展示：SPU + 口味(spec)，供统计汇总与列表。"""

from __future__ import annotations

import re
import uuid
from typing import TYPE_CHECKING

from analyzer.text_clean import strip_at_mentions
from shared.integrations.catalog_variants import split_base_and_marker

if TYPE_CHECKING:
    from shared.models.order_line import OrderLine
    from shared.models.product_catalog import CatalogProductVariant, ProductCatalog

# 短名 → 标准口味名（世馨破酥包 SKU）
_FLAVOR_SHORT: dict[str, str] = {
    "酱肉包": "招牌酱肉包",
    "牛肉包": "麻辣牛肉包",
    "牛肉包留": "麻辣牛肉包",
    "花卷": "菠菜红豆花卷",
    "招牌酱肉包": "招牌酱肉包",
    "麻辣牛肉包": "麻辣牛肉包",
    "苏子包": "苏子包",
    "菠菜红豆花卷": "菠菜红豆花卷",
    "玫瑰花卷": "玫瑰花卷",
    "香菇包": "香菇包",
}

_MARKER_FLAVOR = {
    "①": "招牌酱肉包",
    "②": "麻辣牛肉包",
    "③": "香菇包",
    "④": "鲜花豆沙包",
    "⑤": "苏子包",
    "⑥": "玫瑰花卷",
    "⑦": "菠菜红豆花卷",
    "⑧": "回锅肉包",
}


def variant_name_index(
    variants: dict[uuid.UUID, "CatalogProductVariant"],
) -> dict[str, "CatalogProductVariant"]:
    out: dict[str, CatalogProductVariant] = {}
    for v in variants.values():
        name = (v.variant_name or "").strip()
        if name:
            out[name] = v
    return out


def _qty_token(qty: float) -> str:
    if float(qty).is_integer():
        return str(int(qty))
    return str(qty)


def _inferred_flavor_matches_product(product_name: str, short: str, full: str) -> bool:
    """口味推断不得跨品类（凤梨行不能套酱肉包）。"""
    pn = strip_at_mentions(product_name or "").strip()
    if not pn:
        return True
    if full in pn or short in pn:
        return True
    # 破酥包父品行才允许从原文补口味
    if "破酥" in pn or pn in _FLAVOR_SHORT or pn.endswith("包"):
        return True
    return False


def infer_spec_from_raw(raw: str, *, qty: float, unit: str, product_name: str = "") -> str:
    """从接龙原文推断单行口味（仅当该行数量与原文片段一致且品名相符）。"""
    text = strip_at_mentions(raw or "")
    if not text:
        return ""
    unit = (unit or "份").strip()
    q = _qty_token(qty)

    for short, full in _FLAVOR_SHORT.items():
        if short == full and len(short) < 4:
            continue
        patterns = [
            rf"{re.escape(short)}{q}\s*{re.escape(unit)}",
            rf"{re.escape(short)}\s*{q}\s*{re.escape(unit)}",
        ]
        if qty == 1 and unit == "份":
            patterns.extend(
                [
                    rf"一份{re.escape(short)}",
                    rf"1份{re.escape(short)}",
                    rf"各一份.*{re.escape(short)}",
                ]
            )
        if qty == 1 and unit == "盒":
            patterns.append(rf"{re.escape(short)}1\s*盒")
        for pat in patterns:
            if re.search(pat, text) and _inferred_flavor_matches_product(product_name, short, full):
                return full

    base, marker = split_base_and_marker(text)
    if marker in _MARKER_FLAVOR and qty == 1:
        if base == "包子" or re.search(rf"包子\s*{re.escape(marker)}", text):
            flavor = _MARKER_FLAVOR[marker]
            if _inferred_flavor_matches_product(product_name, marker, flavor):
                return flavor

    if qty == 1 and unit == "份" and re.search(r"一份\s*花卷|1份\s*花卷", text):
        if _inferred_flavor_matches_product(product_name, "花卷", "菠菜红豆花卷"):
            return "菠菜红豆花卷"

    return ""


def resolve_order_line_display(
    line: "OrderLine",
    catalogs: dict[uuid.UUID, "ProductCatalog"],
    variants: dict[uuid.UUID, "CatalogProductVariant"],
    *,
    by_variant_name: dict[str, "CatalogProductVariant"] | None = None,
) -> tuple[str, str, uuid.UUID | None]:
    """返回 (SPU品名, 口味spec, catalog_variant_id)。"""
    by_name = by_variant_name or variant_name_index(variants)
    raw_name = strip_at_mentions((line.product_name or "").strip())
    spec = (line.spec or "").strip()
    variant: CatalogProductVariant | None = None

    if line.catalog_variant_id and line.catalog_variant_id in variants:
        variant = variants[line.catalog_variant_id]
        if not spec:
            spec = (variant.variant_name or "").strip()

    if not spec:
        hit = by_name.get(raw_name) or by_name.get(_FLAVOR_SHORT.get(raw_name, ""))
        if hit:
            variant = hit
            spec = hit.variant_name
            raw_name = catalogs[hit.catalog_id].canonical_name if hit.catalog_id in catalogs else raw_name

    if not spec:
        mapped = _FLAVOR_SHORT.get(raw_name)
        if mapped and mapped in by_name:
            variant = by_name[mapped]
            spec = mapped
            if variant.catalog_id in catalogs:
                raw_name = catalogs[variant.catalog_id].canonical_name

    if not spec:
        inferred = infer_spec_from_raw(
            line.raw_text or "",
            qty=float(line.quantity or 0),
            unit=line.unit or "份",
            product_name=raw_name,
        )
        if inferred:
            spec = inferred
            hit = by_name.get(inferred)
            if hit and hit.catalog_id in catalogs:
                parent = catalogs[hit.catalog_id].canonical_name
                if raw_name == parent or "破酥" in raw_name or raw_name in _FLAVOR_SHORT:
                    variant = hit
                    raw_name = parent

    cid = line.catalog_id or (variant.catalog_id if variant else None)
    if cid and cid in catalogs and not spec:
        raw_name = catalogs[cid].canonical_name

    vid = line.catalog_variant_id or (variant.id if variant else None)
    return raw_name, spec, vid


def iter_stats_buckets(
    line: "OrderLine",
    catalogs: dict[uuid.UUID, "ProductCatalog"],
    variants: dict[uuid.UUID, "CatalogProductVariant"],
    *,
    by_variant_name: dict[str, "CatalogProductVariant"] | None = None,
) -> list[tuple[str, str, float, str]]:
    """统计分桶：(SPU, spec, qty, unit)；多编号「各一份」拆成多口味。"""
    by_name = by_variant_name or variant_name_index(variants)
    text = strip_at_mentions(line.raw_text or "")
    qty = float(line.quantity or 0)
    unit = (line.unit or "份").strip()

    if qty == 1 and unit == "份" and re.search(r"各一", text):
        markers = [m for m in re.findall(r"[①②③④⑤⑥⑦⑧]", text) if m in _MARKER_FLAVOR]
        if len(markers) >= 2:
            spu, _, _ = resolve_order_line_display(line, catalogs, variants, by_variant_name=by_name)
            if "破酥" in spu or "包子" in text:
                return [(spu, _MARKER_FLAVOR[m], 1.0, unit) for m in markers]

    spu, spec, _ = resolve_order_line_display(line, catalogs, variants, by_variant_name=by_name)
    return [(spu, spec, qty, unit)]


def dedupe_line_key(line: "OrderLine", *, spec: str = "") -> tuple:
    """统计前去重键。"""
    sp = spec or (line.spec or "").strip()
    return (
        str(line.message_id or ""),
        (line.buyer_nickname or "").strip(),
        strip_at_mentions((line.product_name or "").strip()),
        sp,
        float(line.quantity or 0),
        (line.unit or "份").strip(),
        str(line.catalog_variant_id or ""),
    )
