"""比对公告解析结果与产品库当前值，决定是否更新。"""

from __future__ import annotations

from dataclasses import dataclass, field

from shared.integrations.catalog_variants import ParsedVariantRow
from shared.models.product_catalog import CatalogProductVariant, ProductCatalog


def _norm_text(value: str) -> str:
    return " ".join((value or "").split())


def _price_equal(a: float, b: float, tol: float = 0.01) -> bool:
    return abs(float(a or 0) - float(b or 0)) <= tol


def _variant_key(marker: str, name: str) -> tuple[str, str]:
    return (marker or "", name or "")


def _variant_tuple(
    marker: str,
    name: str,
    spec: str,
    unit: str,
    price: float,
) -> tuple[str, str, str, str, float]:
    return (marker or "", name or "", _norm_text(spec), unit or "份", round(float(price or 0), 2))


@dataclass
class DesiredProductState:
    spec: str = ""
    unit: str = "份"
    unit_price: float = 0
    short_desc: str = ""
    detail: str = ""
    cover_image: str = ""
    images: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    variant_rows: list[ParsedVariantRow] = field(default_factory=list)


@dataclass
class ProductDiff:
    changed_fields: list[str] = field(default_factory=list)

    @property
    def is_consistent(self) -> bool:
        return not self.changed_fields


def diff_product(
    product: ProductCatalog,
    variants: list[CatalogProductVariant],
    desired: DesiredProductState,
) -> ProductDiff:
    changed: list[str] = []

    if desired.spec and _norm_text(product.spec or "") != _norm_text(desired.spec):
        changed.append("spec")
    if desired.unit and (product.unit or "份") != desired.unit:
        changed.append("unit")
    if desired.unit_price > 0 and not _price_equal(float(product.unit_price or 0), desired.unit_price):
        changed.append("unit_price")
    if desired.short_desc and _norm_text(product.short_desc or "") != _norm_text(desired.short_desc):
        changed.append("short_desc")
    if desired.detail and _norm_text(product.detail or "") != _norm_text(desired.detail):
        changed.append("detail")
    if desired.cover_image and (product.cover_image or "") != desired.cover_image:
        changed.append("cover_image")
    if desired.images and list(product.images or []) != desired.images:
        changed.append("images")
    if desired.tags and sorted(product.tags or []) != sorted(desired.tags):
        changed.append("tags")

    if desired.variant_rows:
        db_rows = {
            _variant_key(v.marker or "", v.variant_name): _variant_tuple(
                v.marker or "",
                v.variant_name,
                v.spec or "",
                v.unit or "份",
                float(v.unit_price or 0),
            )
            for v in variants
            if v.enabled
        }
        want_rows = {
            _variant_key(r.marker, r.variant_name): _variant_tuple(
                r.marker,
                r.variant_name,
                r.spec,
                r.unit,
                r.unit_price,
            )
            for r in desired.variant_rows
        }
        if set(db_rows.keys()) != set(want_rows.keys()):
            changed.append("variants")
        else:
            for key in want_rows:
                if db_rows[key] != want_rows[key]:
                    changed.append("variants")
                    break

    return ProductDiff(changed_fields=changed)


def build_update_fields(product: ProductCatalog, desired: DesiredProductState, diff: ProductDiff) -> dict:
    """仅包含需要更新的字段。"""
    out: dict = {}
    for name in diff.changed_fields:
        if name == "spec" and desired.spec:
            out["spec"] = desired.spec
        elif name == "unit" and desired.unit:
            out["unit"] = desired.unit
        elif name == "unit_price" and desired.unit_price > 0:
            out["unit_price"] = desired.unit_price
        elif name == "short_desc" and desired.short_desc:
            out["short_desc"] = desired.short_desc
        elif name == "detail" and desired.detail:
            out["detail"] = desired.detail
        elif name == "cover_image" and desired.cover_image:
            out["cover_image"] = desired.cover_image
        elif name == "images" and desired.images:
            out["images"] = desired.images
        elif name == "tags" and desired.tags:
            out["tags"] = desired.tags
    return out
