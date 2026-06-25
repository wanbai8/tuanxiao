"""产品库匹配：群聊品名 → 标准 catalog。"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from analyzer.quantity import normalize_unit
from analyzer.trust import REVIEW_AUTO_OK, REVIEW_PENDING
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
    return ou in _WEIGHT_UNITS and cu in _WEIGHT_UNITS


def assess_catalog_match(
    db: Session,
    user_id: uuid.UUID,
    raw_name: str,
    order_unit: str,
) -> CatalogAssessResult:
    """品名 + 单位与产品库比对；对不上则 needs_review。"""
    matched = match_product(db, user_id, raw_name)
    if matched is None:
        return CatalogAssessResult(None, True, "unknown_product")

    reasons: list[str] = []
    if matched.review_status == REVIEW_PENDING:
        reasons.append("fuzzy_name")
    if not units_compatible(order_unit, matched.unit):
        reasons.append("unit_mismatch")
    if reasons:
        return CatalogAssessResult(matched, True, ";".join(reasons))
    return CatalogAssessResult(matched, False, None)


def match_product(db: Session, user_id: uuid.UUID, raw_name: str) -> ProductMatchResult | None:
    name = (raw_name or "").strip()
    if not name or not user_id:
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
            return ProductMatchResult(
                catalog_id=cat.id,
                canonical_name=cat.canonical_name,
                unit=cat.unit,
                unit_price=cat.unit_price,
                match_note=f"parser_rule:{name}",
                review_status=REVIEW_AUTO_OK,
            )

    alias_row = db.execute(
        select(ProductAlias, ProductCatalog)
        .join(ProductCatalog, ProductCatalog.id == ProductAlias.catalog_id)
        .where(
            ProductAlias.user_id == user_id,
            ProductAlias.alias == name,
            ProductCatalog.enabled.is_(True),
        )
        .limit(1)
    ).first()
    if alias_row:
        alias, cat = alias_row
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
            match_note=f"alias:{alias.alias}",
            review_status=REVIEW_AUTO_OK,
            catalog_variant_id=variant_id if variant_name else None,
            variant_name=variant_name,
        )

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

    fuzzy = db.execute(
        select(ProductCatalog).where(
            ProductCatalog.user_id == user_id,
            ProductCatalog.enabled.is_(True),
        )
    ).scalars()
    for row in fuzzy:
        if name in row.canonical_name or row.canonical_name in name:
            return ProductMatchResult(
                catalog_id=row.id,
                canonical_name=row.canonical_name,
                unit=row.unit,
                unit_price=row.unit_price,
                match_note=f"fuzzy:{name}",
                review_status=REVIEW_PENDING,
            )
    return None


def apply_match_to_draft(db: Session, user_id: uuid.UUID, raw_name: str) -> ProductMatchResult | None:
    try:
        return match_product(db, user_id, raw_name)
    except Exception:
        return None


# ponytail: 重量单位互通；份/个等不互认
assert units_compatible("斤", "公斤")
assert not units_compatible("份", "个")
