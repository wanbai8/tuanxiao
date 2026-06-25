"""产品库 CRUD 与别名沉淀。"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from shared.models.parser_rule import ParserRule
from shared.models.product_catalog import CatalogListing, ProductAlias, ProductCatalog


def _coerce_uuid(value: uuid.UUID | str | None) -> uuid.UUID | None:
    if value is None:
        return None
    if isinstance(value, uuid.UUID):
        return value
    return uuid.UUID(str(value))


class CatalogService:
    def __init__(self, db: Session):
        self.db = db

    def list_for_user(self, user_id: uuid.UUID) -> list[ProductCatalog]:
        return list(
            self.db.execute(
                select(ProductCatalog)
                .where(ProductCatalog.user_id == user_id)
                .order_by(
                    ProductCatalog.last_published_at.desc().nullslast(),
                    ProductCatalog.created_at.desc(),
                )
            ).scalars()
        )

    def get_for_admin(self, catalog_id: uuid.UUID) -> ProductCatalog:
        row = self.db.get(ProductCatalog, catalog_id)
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="产品不存在")
        return row

    def create(self, user_id: uuid.UUID, **fields) -> ProductCatalog:
        name = (fields.get("canonical_name") or "").strip()
        if not name:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="品名不能为空")
        row = ProductCatalog(
            id=uuid.uuid4(),
            user_id=user_id,
            canonical_name=name,
            sku_code=(fields.get("sku_code") or "").strip(),
            spec=(fields.get("spec") or "").strip(),
            category=(fields.get("category") or "").strip(),
            unit=(fields.get("unit") or "份").strip() or "份",
            unit_price=Decimal(str(fields.get("unit_price", 0))),
            cost_price=Decimal(str(fields.get("cost_price", 0))),
            cover_image=(fields.get("cover_image") or "").strip(),
            images=list(fields.get("images") or []),
            short_desc=(fields.get("short_desc") or "").strip(),
            detail=(fields.get("detail") or "").strip(),
            tags=list(fields.get("tags") or []),
            is_weighted=bool(fields.get("is_weighted", False)),
            min_qty=int(fields.get("min_qty", 1) or 1),
            step_qty=int(fields.get("step_qty", 1) or 1),
            max_qty_per_user=fields.get("max_qty_per_user"),
            status=(fields.get("status") or "active").strip(),
            remark=(fields.get("remark") or "").strip(),
            enabled=bool(fields.get("enabled", True)),
            sort_order=int(fields.get("sort_order", 0) or 0),
        )
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return row

    def update(self, catalog_id: uuid.UUID, **fields) -> ProductCatalog:
        row = self.get_for_admin(catalog_id)
        decimal_keys = {"unit_price", "cost_price"}
        list_keys = {"images", "tags", "detail_layout"}
        # ponytail: 显式传 None 可清空可空字段（否则 last_published_at 等清不掉）
        nullable_keys = {
            "last_published_at",
            "cover_image",
            "detail",
            "spec",
            "short_desc",
            "remark",
            "max_qty_per_user",
            "category",
        }
        for key, val in fields.items():
            if val is None and key in nullable_keys:
                setattr(row, key, None)
                continue
            if val is None:
                continue
            if key in decimal_keys:
                setattr(row, key, Decimal(str(val)))
            elif key in list_keys:
                setattr(row, key, list(val) if key != "detail_layout" else dict(val))
            elif key == "canonical_name":
                text = str(val).strip()
                if not text:
                    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="品名不能为空")
                row.canonical_name = text
            elif hasattr(row, key):
                setattr(row, key, val)
        self.db.commit()
        self.db.refresh(row)
        return row

    def delete(self, catalog_id: uuid.UUID) -> None:
        row = self.get_for_admin(catalog_id)
        self.db.delete(row)
        self.db.commit()

    def list_aliases(self, catalog_id: uuid.UUID) -> list[ProductAlias]:
        return list(
            self.db.execute(
                select(ProductAlias).where(ProductAlias.catalog_id == catalog_id).order_by(ProductAlias.alias)
            ).scalars()
        )

    def add_alias(
        self,
        user_id: uuid.UUID,
        catalog_id: uuid.UUID,
        alias: str,
        *,
        source: str = "manual",
        order_line_id: uuid.UUID | None = None,
        catalog_variant_id: uuid.UUID | None = None,
    ) -> ProductAlias:
        text = alias.strip()
        if not text:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="别名不能为空")
        existing = self.db.execute(
            select(ProductAlias).where(ProductAlias.user_id == user_id, ProductAlias.alias == text)
        ).scalar_one_or_none()
        if existing:
            existing.catalog_id = catalog_id
            existing.catalog_variant_id = catalog_variant_id
            existing.source = source
            self.db.commit()
            alias_row = existing
        else:
            alias_row = ProductAlias(
                id=uuid.uuid4(),
                user_id=user_id,
                catalog_id=catalog_id,
                catalog_variant_id=catalog_variant_id,
                alias=text,
                source=source,
            )
            self.db.add(alias_row)
            self.db.commit()

        rule = self.db.execute(
            select(ParserRule).where(
                ParserRule.user_id == user_id,
                ParserRule.rule_type == "alias",
                ParserRule.pattern == text,
            )
        ).scalar_one_or_none()
        if rule is None:
            self.db.add(
                ParserRule(
                    id=uuid.uuid4(),
                    user_id=user_id,
                    rule_type="alias",
                    pattern=text,
                    catalog_id=catalog_id,
                    priority=10,
                    source_order_line_id=order_line_id,
                )
            )
        else:
            rule.catalog_id = catalog_id
            rule.enabled = True
            if order_line_id:
                rule.source_order_line_id = order_line_id
        self.db.commit()
        return alias_row

    # --- 发布记录 ---

    def list_listings(
        self,
        user_id: uuid.UUID,
        *,
        catalog_id: uuid.UUID | None = None,
        status: str | None = None,
        limit: int = 100,
    ) -> list[CatalogListing]:
        q = select(CatalogListing).where(CatalogListing.user_id == user_id)
        if catalog_id:
            q = q.where(CatalogListing.catalog_id == catalog_id)
        if status:
            q = q.where(CatalogListing.status == status)
        q = q.order_by(CatalogListing.published_at.desc().nullslast(), CatalogListing.created_at.desc()).limit(limit)
        return list(self.db.execute(q).scalars())

    def get_listing(self, listing_id: uuid.UUID) -> CatalogListing:
        row = self.db.get(CatalogListing, listing_id)
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="发布记录不存在")
        return row

    def create_listing(self, user_id: uuid.UUID, catalog_id: uuid.UUID, **fields) -> CatalogListing:
        product = self.get_for_admin(catalog_id)
        if product.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="产品与团长不匹配")

        seq = (
            self.db.execute(
                select(func.coalesce(func.max(CatalogListing.publish_seq), 0)).where(
                    CatalogListing.catalog_id == catalog_id
                )
            ).scalar_one()
            or 0
        ) + 1

        chat_id = fields.get("chat_id")
        list_price = fields.get("list_price")
        if list_price is None:
            list_price = product.unit_price

        status_val = (fields.get("status") or "draft").strip()
        published_at = fields.get("published_at")
        if status_val == "active" and published_at is None:
            published_at = datetime.now(timezone.utc)

        row = CatalogListing(
            id=uuid.uuid4(),
            user_id=user_id,
            catalog_id=catalog_id,
            chat_id=_coerce_uuid(chat_id),
            publish_seq=int(seq),
            list_price=Decimal(str(list_price)),
            max_total_qty=fields.get("max_total_qty"),
            max_qty_per_user=fields.get("max_qty_per_user"),
            status=status_val,
            published_at=published_at,
            ended_at=fields.get("ended_at"),
            pickup_note=(fields.get("pickup_note") or "").strip(),
            source_message_id=_coerce_uuid(fields.get("source_message_id")),
            announcement=(fields.get("announcement") or "").strip(),
        )
        self.db.add(row)

        if status_val == "active":
            product.publish_count = int(product.publish_count or 0) + 1
            product.last_published_at = published_at
            if product.status == "draft":
                product.status = "active"

        self.db.commit()
        self.db.refresh(row)
        return row

    def update_listing(self, listing_id: uuid.UUID, **fields) -> CatalogListing:
        row = self.get_listing(listing_id)
        product = self.get_for_admin(row.catalog_id)
        old_status = row.status

        if fields.get("chat_id") is not None:
            row.chat_id = _coerce_uuid(fields["chat_id"])
        if fields.get("list_price") is not None:
            row.list_price = Decimal(str(fields["list_price"]))
        if fields.get("max_total_qty") is not None:
            row.max_total_qty = fields["max_total_qty"]
        if fields.get("max_qty_per_user") is not None:
            row.max_qty_per_user = fields["max_qty_per_user"]
        if fields.get("pickup_note") is not None:
            row.pickup_note = fields["pickup_note"].strip()
        if fields.get("announcement") is not None:
            row.announcement = fields["announcement"].strip()
        if fields.get("source_message_id") is not None:
            row.source_message_id = _coerce_uuid(fields["source_message_id"])
        if fields.get("published_at") is not None:
            row.published_at = fields["published_at"]
        if fields.get("ended_at") is not None:
            row.ended_at = fields["ended_at"]
        if fields.get("status") is not None:
            row.status = fields["status"]
            if row.status == "active" and row.published_at is None:
                row.published_at = datetime.now(timezone.utc)

        if old_status != "active" and row.status == "active":
            product.publish_count = int(product.publish_count or 0) + 1
            product.last_published_at = row.published_at
            if product.status == "draft":
                product.status = "active"

        self.db.commit()
        self.db.refresh(row)
        return row
