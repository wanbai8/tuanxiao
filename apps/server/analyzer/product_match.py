"""产品库匹配：群聊品名 → 标准 catalog。"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from analyzer.quantity import COUNT_UNITS, is_fen_generic_unit, normalize_unit
from analyzer.text_clean import match_name_candidates, split_leading_marker
from analyzer.trust import REVIEW_AUTO_OK, REVIEW_PENDING
from shared.integrations.catalog_variants import normalize_marker, split_base_and_marker
from shared.models.product_catalog import CatalogProductVariant, ProductAlias, ProductCatalog
from shared.models.parser_rule import ParserRule

_WEIGHT_UNITS = frozenset({"斤", "公斤", "千克", "克", "两"})


@dataclass(frozen=True)
class ProductMatchResult:
    catalog_id: uuid.UUID
    canonical_name: str
    unit: str
    unit_price: Decimal
    match_note: str
    review_status: str | None = None
    catalog_variant_id: uuid.UUID | None = None
    variant_name: str | None = None


@dataclass(frozen=True)
class CatalogAssessResult:
    matched: ProductMatchResult | None
    needs_review: bool
    reason: str | None = None


def units_compatible(order_unit: str, catalog_unit: str) -> bool:
    ou = normalize_unit(order_unit)
    cu = normalize_unit(catalog_unit)
    if ou == cu:
        return True
    if ou in _WEIGHT_UNITS and cu in _WEIGHT_UNITS:
        return True
    if ou in COUNT_UNITS and cu in COUNT_UNITS:
        return True
    return False


def assess_catalog_match(
    db: Session,
    user_id: uuid.UUID,
    raw_name: str,
    order_unit: str,
    *,
    order_qty: float | None = None,
) -> CatalogAssessResult:
    """品名 + 单位与产品库比对；对不上则 needs_review。"""
    matched = match_product(db, user_id, raw_name)
    if matched is None:
        return CatalogAssessResult(None, True, "unknown_product")

    reasons: list[str] = []
    if matched.review_status == REVIEW_PENDING:
        reasons.append("fuzzy_name")
    unit_ok = units_compatible(order_unit, matched.unit)
    if not unit_ok and not (
        is_fen_generic_unit(order_unit) and normalize_unit(matched.unit) in COUNT_UNITS
    ):
        reasons.append("unit_mismatch")
    if reasons:
        return CatalogAssessResult(matched, True, ";".join(reasons))
    return CatalogAssessResult(matched, False, None)


def assess_catalog_for_subscribers(
    db: Session,
    user_ids: list[uuid.UUID],
    raw_name: str,
    order_unit: str,
    *,
    prefer_user_id: uuid.UUID | None = None,
    order_qty: float | None = None,
) -> tuple[uuid.UUID | None, CatalogAssessResult]:
    """多订阅账号时逐个团长产品库比对，优先用 prefer 且无需复核的命中。"""
    seen: set[uuid.UUID] = set()
    ordered: list[uuid.UUID] = []
    if prefer_user_id is not None:
        ordered.append(prefer_user_id)
        seen.add(prefer_user_id)
    for uid in user_ids:
        if uid not in seen:
            ordered.append(uid)
            seen.add(uid)
    if not ordered:
        return None, CatalogAssessResult(None, True, "unknown_product")

    best_uid: uuid.UUID | None = None
    best: CatalogAssessResult | None = None
    for uid in ordered:
        assess = assess_catalog_match(db, uid, raw_name, order_unit, order_qty=order_qty)
        if assess.matched and not assess.needs_review:
            return uid, assess
        if assess.matched and best is None:
            best_uid, best = uid, assess
    if best is not None:
        return best_uid, best
    return ordered[0], assess_catalog_match(
        db, ordered[0], raw_name, order_unit, order_qty=order_qty
    )


def match_product(db: Session, user_id: uuid.UUID, raw_name: str) -> ProductMatchResult | None:
    name = (raw_name or "").strip()
    if not name or not user_id:
        return None

    marker, hint = split_leading_marker(name)
    if marker:
        by_marker = _match_by_marker(db, user_id, marker, hint)
        if by_marker:
            return by_marker

    base, trail_marker = split_base_and_marker(name)
    if trail_marker:
        by_marker = _match_by_marker(db, user_id, trail_marker, base or name)
        if by_marker:
            return by_marker

    for candidate in match_name_candidates(name):
        hit = _match_product_by_name(db, user_id, candidate)
        if hit:
            return hit
    return None


def _marker_keys(marker: str) -> set[str]:
    keys: set[str] = set()
    m = (marker or "").strip()
    if not m:
        return keys
    keys.add(m)
    norm = normalize_marker(m)
    if norm:
        keys.add(norm)
    if len(m) == 1 and "\u2460" <= m <= "\u2473":
        keys.add(str(ord(m) - 0x2460 + 1))
    elif m.isdigit():
        n = int(m)
        if 1 <= n <= 20:
            keys.add(chr(0x2460 + n - 1))
    return keys


def _hint_matches_catalog(hint: str, canonical: str, variant_name: str) -> bool:
    names = {n for n in (canonical, variant_name) if n}
    if not hint or not names:
        return True
    if any(hint in n or n in hint for n in names):
        return True
    # 包子⑦ → base「包子」应对齐鲜肉包等父品
    if len(hint) >= 2 and hint.endswith("子"):
        stem = hint[:-1]
        if stem and any(n.endswith(stem) for n in names):
            return True
    return False


def _match_by_marker(
    db: Session,
    user_id: uuid.UUID,
    marker: str,
    hint: str,
) -> ProductMatchResult | None:
    keys = _marker_keys(marker)
    if not keys:
        return None
    hint_n = (hint or "").strip()
    rows = db.execute(
        select(CatalogProductVariant, ProductCatalog)
        .join(ProductCatalog, ProductCatalog.id == CatalogProductVariant.catalog_id)
        .where(
            CatalogProductVariant.user_id == user_id,
            CatalogProductVariant.enabled.is_(True),
            ProductCatalog.enabled.is_(True),
        )
    ).all()
    hits: list[tuple[CatalogProductVariant, ProductCatalog]] = []
    for variant, cat in rows:
        vm = normalize_marker(variant.marker or "")
        if vm not in keys and (variant.marker or "") not in keys:
            continue
        if hint_n:
            if not _hint_matches_catalog(hint_n, cat.canonical_name, variant.variant_name):
                continue
        hits.append((variant, cat))
    if len(hits) == 1:
        variant, cat = hits[0]
    elif not hits:
        return None
    else:
        # 多个编号 SKU 且 hint 未筛出唯一项时，用 hint 对标准名精确匹配
        exact = [
            (v, c)
            for v, c in hits
            if hint_n and (hint_n == c.canonical_name or hint_n == v.variant_name)
        ]
        if len(exact) != 1:
            return None
        variant, cat = exact[0]

    return _variant_match_result(variant, cat, note=f"marker:{marker}")


def _catalog_only_match(
    cat: ProductCatalog,
    *,
    note: str,
) -> ProductMatchResult:
    return ProductMatchResult(
        catalog_id=cat.id,
        canonical_name=cat.canonical_name,
        unit=cat.unit,
        unit_price=cat.unit_price,
        match_note=note,
        review_status=REVIEW_AUTO_OK,
    )


def _enrich_with_variant(
    db: Session,
    user_id: uuid.UUID,
    name: str,
    cat: ProductCatalog,
    *,
    note: str,
) -> ProductMatchResult:
    """parser_rule / 无 variant 的 alias 命中后，再试口味后缀与编号。"""
    suffix_row = _match_variant_suffix(db, user_id, name)
    if suffix_row:
        variant, hit_cat = suffix_row
        if hit_cat.id == cat.id:
            return _variant_match_result(variant, hit_cat, note=note)
    base, mk = split_base_and_marker(name)
    if mk:
        by_marker = _match_by_marker(db, user_id, mk, base or cat.canonical_name)
        if by_marker and by_marker.catalog_id == cat.id:
            return by_marker
    return _catalog_only_match(cat, note=note)


def _fuzzy_match_catalog(
    db: Session,
    user_id: uuid.UUID,
    name: str,
) -> ProductMatchResult | None:
    rows = list(
        db.execute(
            select(ProductCatalog).where(
                ProductCatalog.user_id == user_id,
                ProductCatalog.enabled.is_(True),
            )
        ).scalars()
    )
    hits = [r for r in rows if name in r.canonical_name or r.canonical_name in name]
    if not hits:
        return None
    if len(hits) > 1:
        suffix_hits = [r for r in hits if r.canonical_name.endswith(name) or name in r.canonical_name]
        if len(suffix_hits) == 1:
            hits = suffix_hits
        else:
            return None
    row = hits[0]
    review = REVIEW_AUTO_OK if (name in row.canonical_name and name != row.canonical_name) else REVIEW_PENDING
    note = f"fuzzy_suffix:{name}" if review == REVIEW_AUTO_OK else f"fuzzy:{name}"
    return ProductMatchResult(
        catalog_id=row.id,
        canonical_name=row.canonical_name,
        unit=row.unit,
        unit_price=row.unit_price,
        match_note=note,
        review_status=review,
    )


def _match_product_by_name(db: Session, user_id: uuid.UUID, name: str) -> ProductMatchResult | None:
    if not name:
        return None

    rules = db.execute(
        select(ParserRule)
        .where(
            ParserRule.user_id == user_id,
            ParserRule.enabled.is_(True),
            ParserRule.rule_type == "alias",
            ParserRule.pattern == name,
        )
        .order_by(ParserRule.priority.desc())
        .limit(1)
    ).scalar_one_or_none()
    if rules and rules.catalog_id:
        cat = db.get(ProductCatalog, rules.catalog_id)
        if cat and cat.enabled:
            return _enrich_with_variant(
                db, user_id, name, cat, note=f"parser_rule:{name}"
            )

    alias_row = _match_alias_rows(db, user_id, name)
    if alias_row:
        alias, cat = alias_row
        note = f"alias:{alias.alias}"
        if name != alias.alias:
            note = f"alias_suffix:{alias.alias}"
        result = _alias_match_result(alias, cat, db, note=note)
        if result.catalog_variant_id:
            return result
        base, mk = split_base_and_marker(name)
        if mk:
            by_marker = _match_by_marker(db, user_id, mk, base or cat.canonical_name)
            if by_marker and by_marker.catalog_id == cat.id:
                return by_marker
        return result

    variant_row = db.execute(
        select(CatalogProductVariant, ProductCatalog)
        .join(ProductCatalog, ProductCatalog.id == CatalogProductVariant.catalog_id)
        .where(
            CatalogProductVariant.user_id == user_id,
            CatalogProductVariant.variant_name == name,
            CatalogProductVariant.enabled.is_(True),
            ProductCatalog.enabled.is_(True),
        )
        .limit(1)
    ).first()
    if variant_row:
        variant, cat = variant_row
        return _variant_match_result(variant, cat, note=f"variant:{name}")

    suffix_row = _match_variant_suffix(db, user_id, name)
    if suffix_row:
        variant, cat = suffix_row
        return _variant_match_result(variant, cat, note=f"variant_suffix:{name}")

    cat = db.execute(
        select(ProductCatalog).where(
            ProductCatalog.user_id == user_id,
            ProductCatalog.enabled.is_(True),
            ProductCatalog.canonical_name == name,
        ).limit(1)
    ).scalar_one_or_none()
    if cat:
        return ProductMatchResult(
            catalog_id=cat.id,
            canonical_name=cat.canonical_name,
            unit=cat.unit,
            unit_price=cat.unit_price,
            match_note="canonical_exact",
            review_status=REVIEW_AUTO_OK,
        )

    fuzzy = _fuzzy_match_catalog(db, user_id, name)
    if fuzzy:
        return fuzzy
    return None


def _variant_match_result(
    variant: CatalogProductVariant,
    cat: ProductCatalog,
    *,
    note: str,
) -> ProductMatchResult:
    unit = variant.unit or cat.unit
    price = variant.unit_price if variant.unit_price > 0 else cat.unit_price
    return ProductMatchResult(
        catalog_id=cat.id,
        canonical_name=cat.canonical_name,
        unit=unit,
        unit_price=price,
        match_note=note,
        review_status=REVIEW_AUTO_OK,
        catalog_variant_id=variant.id,
        variant_name=variant.variant_name,
    )


def _match_variant_suffix(
    db: Session,
    user_id: uuid.UUID,
    name: str,
) -> tuple[CatalogProductVariant, ProductCatalog] | None:
    """牛肉包 → 麻辣牛肉包（口味名后缀）。"""
    if len(name) < 2:
        return None
    rows = db.execute(
        select(CatalogProductVariant, ProductCatalog)
        .join(ProductCatalog, ProductCatalog.id == CatalogProductVariant.catalog_id)
        .where(
            CatalogProductVariant.user_id == user_id,
            CatalogProductVariant.enabled.is_(True),
            ProductCatalog.enabled.is_(True),
        )
    ).all()
    best: tuple[CatalogProductVariant, ProductCatalog] | None = None
    best_len = 0
    for variant, cat in rows:
        vn = (variant.variant_name or "").strip()
        if not vn.endswith(name) or vn == name:
            continue
        extra = vn[: -len(name)]
        if extra and len(extra) > 6:
            continue
        if len(vn) > best_len:
            best_len = len(vn)
            best = (variant, cat)
    return best


def _match_alias_rows(
    db: Session,
    user_id: uuid.UUID,
    name: str,
) -> tuple[ProductAlias, ProductCatalog] | None:
    """精确别名优先，再试群聊全称后缀（如 观音山老酱鱼 → 老酱鱼）。"""
    exact = db.execute(
        select(ProductAlias, ProductCatalog)
        .join(ProductCatalog, ProductCatalog.id == ProductAlias.catalog_id)
        .where(
            ProductAlias.user_id == user_id,
            ProductAlias.alias == name,
            ProductCatalog.enabled.is_(True),
        )
        .limit(1)
    ).first()
    if exact:
        return exact

    rows = db.execute(
        select(ProductAlias, ProductCatalog)
        .join(ProductCatalog, ProductCatalog.id == ProductAlias.catalog_id)
        .where(
            ProductAlias.user_id == user_id,
            ProductCatalog.enabled.is_(True),
        )
    ).all()
    best: tuple[ProductAlias, ProductCatalog] | None = None
    best_len = 0
    for alias, cat in rows:
        a = (alias.alias or "").strip()
        if len(a) < 3 or name == a or not name.endswith(a):
            continue
        extra = name[: -len(a)]
        if extra and len(extra) > 8:
            continue
        if len(a) > best_len:
            best_len = len(a)
            best = (alias, cat)
    return best


def _alias_match_result(
    alias: ProductAlias,
    cat: ProductCatalog,
    db: Session,
    *,
    note: str,
) -> ProductMatchResult:
    variant_id = alias.catalog_variant_id
    variant_name: str | None = None
    unit = cat.unit
    price = cat.unit_price
    display = cat.canonical_name
    if variant_id:
        variant = db.get(CatalogProductVariant, variant_id)
        if variant and variant.enabled:
            variant_name = variant.variant_name
            display = variant.variant_name
            if variant.unit:
                unit = variant.unit
            if variant.unit_price and variant.unit_price > 0:
                price = variant.unit_price
    return ProductMatchResult(
        catalog_id=cat.id,
        canonical_name=display,
        unit=unit,
        unit_price=price,
        match_note=note,
        review_status=REVIEW_AUTO_OK,
        catalog_variant_id=variant_id if variant_name else None,
        variant_name=variant_name,
    )


def order_fields_from_match(
    db: Session,
    matched: ProductMatchResult,
    *,
    fallback_name: str,
) -> tuple[str, str, uuid.UUID | None, uuid.UUID | None]:
    """命中 SKU 后统一写 SPU 品名 + spec(口味)。"""
    cid = matched.catalog_id
    variant_id = matched.catalog_variant_id
    cat = db.get(ProductCatalog, cid) if cid else None
    if variant_id and cat:
        variant = db.get(CatalogProductVariant, variant_id)
        if variant:
            return cat.canonical_name, variant.variant_name, cid, variant_id
    if cat:
        spec = ""
        if matched.variant_name and matched.variant_name != cat.canonical_name:
            spec = matched.variant_name
        return cat.canonical_name, spec, cid, variant_id
    return (matched.canonical_name or fallback_name), "", cid, variant_id


def apply_match_to_draft(db: Session, user_id: uuid.UUID, raw_name: str) -> ProductMatchResult | None:
    try:
        return match_product(db, user_id, raw_name)
    except Exception:
        return None


# ponytail: 重量互通；个/份/盒 1:1 互通
assert units_compatible("斤", "公斤")
assert units_compatible("份", "盒")
assert units_compatible("个", "份")
assert units_compatible("份", "袋")
assert units_compatible("份", "瓶")
assert not units_compatible("份", "斤")
