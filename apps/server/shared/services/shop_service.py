from __future__ import annotations

import secrets
import uuid
from datetime import date, datetime, time, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from shared.models.product_catalog import CatalogListing, CatalogProductVariant, ProductCatalog
from shared.models.shop_storefront import ShopResellLink, ShopStorefront
from shared.models.user import User, UserStatus
from shared.services.catalog_service import CatalogService
from shared.services.storefront_token_service import create_storefront_sid


def _day_bounds(d: date) -> tuple[datetime, datetime]:
    start = datetime.combine(d, time.min, tzinfo=timezone.utc)
    end = datetime.combine(d, time.max, tzinfo=timezone.utc)
    return start, end


class ShopService:
    def __init__(self, db: Session):
        self.db = db

    def get_storefront_by_id(self, storefront_id: uuid.UUID) -> ShopStorefront:
        row = self.db.get(ShopStorefront, storefront_id)
        if row is None or row.status != "active":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="店铺不存在或已关闭")
        return row

    def get_or_create_storefront(self, user: User) -> ShopStorefront:
        existing = self.db.execute(
            select(ShopStorefront).where(ShopStorefront.user_id == user.id)
        ).scalar_one_or_none()
        if existing:
            if not existing.shop_name:
                existing.shop_name = f"{user.nickname or '团长'}的小店"
            if not existing.shop_avatar and user.avatar_url:
                existing.shop_avatar = user.avatar_url
            self.db.commit()
            self.db.refresh(existing)
            return existing
        row = ShopStorefront(
            id=uuid.uuid4(),
            user_id=user.id,
            share_code=secrets.token_urlsafe(8)[:12],
            shop_name=f"{user.nickname or '团长'}的小店",
            shop_avatar=user.avatar_url or "",
            status="active",
        )
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return row

    def sid_for_user(self, user: User) -> str:
        sf = self.get_or_create_storefront(user)
        return create_storefront_sid(storefront_id=sf.id, user_id=user.id)

    def resolve_sid(self, sid: str) -> ShopStorefront:
        from shared.services.storefront_token_service import decode_storefront_sid

        try:
            sf_id, uid = decode_storefront_sid(sid)
        except Exception:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="无效的店铺链接") from None
        sf = self.get_storefront_by_id(sf_id)
        if sf.user_id != uid:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="店铺令牌无效")
        return sf

    def update_settings(
        self,
        user_id: uuid.UUID,
        *,
        payment_enabled: bool | None = None,
        shop_name: str | None = None,
    ) -> ShopStorefront:
        sf = self.db.execute(
            select(ShopStorefront).where(ShopStorefront.user_id == user_id)
        ).scalar_one_or_none()
        if sf is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="店铺未开通")
        if payment_enabled is not None:
            sf.payment_enabled = payment_enabled
        if shop_name is not None:
            sf.shop_name = shop_name.strip()[:128]
        self.db.commit()
        self.db.refresh(sf)
        return sf

    def list_today_listings(self, seller_user_id: uuid.UUID, day: date) -> list[tuple[CatalogListing, ProductCatalog]]:
        start, end = _day_bounds(day)
        rows = self.db.execute(
            select(CatalogListing, ProductCatalog)
            .join(ProductCatalog, ProductCatalog.id == CatalogListing.catalog_id)
            .where(
                CatalogListing.user_id == seller_user_id,
                CatalogListing.status == "active",
                CatalogListing.published_at.isnot(None),
                CatalogListing.published_at >= start,
                CatalogListing.published_at <= end,
            )
            .order_by(CatalogListing.published_at.desc())
        ).all()
        return list(rows)

    def listing_detail(
        self, seller_user_id: uuid.UUID, listing_id: uuid.UUID
    ) -> tuple[CatalogListing, ProductCatalog, list[CatalogProductVariant]]:
        listing = self.db.get(CatalogListing, listing_id)
        if listing is None or listing.user_id != seller_user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="商品不存在")
        product = self.db.get(ProductCatalog, listing.catalog_id)
        if product is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="产品不存在")
        variants = list(
            self.db.execute(
                select(CatalogProductVariant)
                .where(
                    CatalogProductVariant.catalog_id == product.id,
                    CatalogProductVariant.enabled.is_(True),
                )
                .order_by(CatalogProductVariant.sort_order)
            ).scalars()
        )
        return listing, product, variants

    def can_resell(self, child_user: User, parent_user_id: uuid.UUID) -> bool:
        if child_user.status != UserStatus.ACTIVE:
            return False
        sf = self.db.execute(
            select(ShopStorefront).where(ShopStorefront.user_id == child_user.id)
        ).scalar_one_or_none()
        if sf is None:
            return True
        return sf.parent_user_id in (None, parent_user_id)

    def fork_for_resell(
        self,
        child_user: User,
        *,
        parent_user_id: uuid.UUID,
        source_listing_id: uuid.UUID,
    ) -> tuple[ShopResellLink, ProductCatalog, CatalogListing]:
        listing, product, variants = self.listing_detail(parent_user_id, source_listing_id)
        existing = self.db.execute(
            select(ShopResellLink).where(
                ShopResellLink.child_user_id == child_user.id,
                ShopResellLink.source_listing_id == source_listing_id,
            )
        ).scalar_one_or_none()
        if existing:
            child_product = self.db.get(ProductCatalog, existing.child_catalog_id)
            if child_product is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="帮卖产品不存在")
            return existing, child_product, listing

        catalog = CatalogService(self.db)
        child_product = catalog.create(
            child_user.id,
            canonical_name=product.canonical_name,
            sku_code=product.sku_code,
            spec=product.spec,
            category=product.category,
            unit=product.unit,
            unit_price=float(product.unit_price),
            cost_price=float(product.cost_price),
            cover_image=product.cover_image,
            images=list(product.images or []),
            short_desc=product.short_desc,
            detail=product.detail,
            tags=list(product.tags or []),
            is_weighted=product.is_weighted,
            min_qty=product.min_qty,
            step_qty=product.step_qty,
            max_qty_per_user=product.max_qty_per_user,
            status="draft",
        )
        child_product.source_catalog_id = product.id
        child_product.detail_layout = dict(product.detail_layout or {})
        self.db.commit()

        for v in variants:
            self.db.add(
                CatalogProductVariant(
                    id=uuid.uuid4(),
                    user_id=child_user.id,
                    catalog_id=child_product.id,
                    marker=v.marker,
                    variant_name=v.variant_name,
                    spec=v.spec,
                    unit=v.unit,
                    unit_price=v.unit_price,
                    cost_price=v.cost_price,
                    cover_image=v.cover_image,
                    sku_code=v.sku_code,
                    sort_order=v.sort_order,
                    source="resell",
                )
            )

        child_sf = self.get_or_create_storefront(child_user)
        child_sf.parent_user_id = parent_user_id

        link = ShopResellLink(
            id=uuid.uuid4(),
            parent_user_id=parent_user_id,
            child_user_id=child_user.id,
            source_catalog_id=product.id,
            child_catalog_id=child_product.id,
            source_listing_id=listing.id,
        )
        self.db.add(link)
        self.db.commit()
        self.db.refresh(link)
        self.db.refresh(child_product)
        return link, child_product, listing

    def child_user_ids(self, parent_user_id: uuid.UUID) -> list[uuid.UUID]:
        rows = self.db.execute(
            select(ShopResellLink.child_user_id).where(ShopResellLink.parent_user_id == parent_user_id)
        ).scalars()
        return list(rows)

    def increment_sold_qty(self, listing_id: uuid.UUID, qty: Decimal) -> CatalogListing:
        listing = self.db.get(CatalogListing, listing_id)
        if listing is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="发布不存在")
        listing.sold_qty = int(listing.sold_qty or 0) + int(qty)
        if listing.max_total_qty is not None and listing.sold_qty >= listing.max_total_qty:
            listing.status = "sold_out"
        self.db.commit()
        self.db.refresh(listing)
        return listing
