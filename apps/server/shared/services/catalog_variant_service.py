"""产品口味 SKU（catalog_product_variants）维护。"""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from shared.integrations.catalog_announcement import _extract_spec
from shared.integrations.catalog_variants import ParsedVariantRow, parse_variant_rows_from_announcement
from shared.models.product_catalog import CatalogProductVariant, ProductCatalog


class CatalogVariantService:
    def __init__(self, db: Session):
        self.db = db

    def list_for_product(self, catalog_id: uuid.UUID) -> list[CatalogProductVariant]:
        return list(
            self.db.execute(
                select(CatalogProductVariant)
                .where(CatalogProductVariant.catalog_id == catalog_id)
                .order_by(CatalogProductVariant.sort_order, CatalogProductVariant.created_at)
            ).scalars()
        )

    def upsert_from_announcement(
        self,
        user_id: uuid.UUID,
        catalog_id: uuid.UUID,
        announcement: str,
        *,
        image_urls: list[str] | None = None,
        source: str = "announcement",
    ) -> list[CatalogProductVariant]:
        product = self.db.get(ProductCatalog, catalog_id)
        if product is None or product.user_id != user_id:
            return []

        default_spec = _extract_spec(announcement).split("；")[0].strip()
        parsed_rows = parse_variant_rows_from_announcement(announcement, default_spec=default_spec)
        if not parsed_rows:
            return []

        existing = {
            (v.marker or "", v.variant_name): v
            for v in self.list_for_product(catalog_id)
        }
        out: list[CatalogProductVariant] = []
        imgs = list(image_urls or [])

        for i, row in enumerate(parsed_rows):
            key = (row.marker, row.variant_name)
            cover = imgs[i] if i < len(imgs) else ""
            hit = existing.get(key)
            if hit is None:
                hit = CatalogProductVariant(
                    id=uuid.uuid4(),
                    user_id=user_id,
                    catalog_id=catalog_id,
                    marker=row.marker,
                    variant_name=row.variant_name,
                    spec=row.spec,
                    unit=row.unit,
                    unit_price=Decimal(str(row.unit_price)),
                    cover_image=cover,
                    sort_order=row.sort_order,
                    source=source,
                )
                self.db.add(hit)
            else:
                hit.marker = row.marker
                if hit.source != "manual":
                    hit.variant_name = row.variant_name
                    hit.spec = row.spec
                    hit.unit = row.unit
                    hit.unit_price = Decimal(str(row.unit_price))
                    if cover:
                        hit.cover_image = cover
                hit.sort_order = row.sort_order
                hit.source = source if hit.source != "manual" else hit.source
            out.append(hit)

        prices = [float(r.unit_price) for r in parsed_rows if r.unit_price > 0]
        if prices and product.unit_price == 0:
            product.unit_price = Decimal(str(min(prices)))
        if default_spec and not product.spec:
            product.spec = default_spec[:128]

        self.db.flush()
        return out

    def update_manual(
        self,
        user_id: uuid.UUID,
        catalog_id: uuid.UUID,
        items: list[dict],
    ) -> list[CatalogProductVariant]:
        product = self.db.get(ProductCatalog, catalog_id)
        if product is None or product.user_id != user_id:
            return []
        by_id = {str(v.id): v for v in self.list_for_product(catalog_id)}
        out: list[CatalogProductVariant] = []
        for item in items:
            vid = str(item.get("id") or "")
            row = by_id.get(vid)
            if row is None:
                continue
            if item.get("variant_name") is not None:
                name = str(item["variant_name"]).strip()
                if name:
                    row.variant_name = name[:128]
            if item.get("cover_image") is not None:
                row.cover_image = str(item["cover_image"]).strip()[:512]
            if item.get("spec") is not None:
                row.spec = str(item["spec"]).strip()[:256]
            if item.get("unit") is not None:
                unit = str(item["unit"]).strip()
                if unit:
                    row.unit = unit[:32]
            if item.get("unit_price") is not None:
                row.unit_price = Decimal(str(item["unit_price"]))
            row.source = "manual"
            out.append(row)
        if out:
            self.db.commit()
            for row in out:
                self.db.refresh(row)
        return out

    def rows_to_dicts(self, variants: list[CatalogProductVariant]) -> list[dict]:
        return [
            {
                "id": str(v.id),
                "marker": v.marker,
                "variant_name": v.variant_name,
                "spec": v.spec,
                "unit": v.unit,
                "unit_price": float(v.unit_price or 0),
                "cover_image": v.cover_image or "",
                "sort_order": int(v.sort_order or 0),
                "enabled": bool(v.enabled),
            }
            for v in variants
        ]

    @staticmethod
    def preview_rows(announcement: str, image_urls: list[str] | None = None) -> list[dict]:
        default_spec = _extract_spec(announcement).split("；")[0].strip()
        rows = parse_variant_rows_from_announcement(announcement, default_spec=default_spec)
        imgs = list(image_urls or [])
        return [
            {
                "marker": r.marker,
                "variant_name": r.variant_name,
                "spec": r.spec,
                "unit": r.unit,
                "unit_price": r.unit_price,
                "cover_image": imgs[i] if i < len(imgs) else "",
                "sort_order": r.sort_order,
            }
            for i, r in enumerate(rows)
        ]
