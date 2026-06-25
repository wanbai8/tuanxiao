"""C 端小程序下单。"""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from shared.models.order_line import OrderLine
from shared.models.product_catalog import CatalogListing, CatalogProductVariant, ProductCatalog
from shared.models.shop_storefront import ShopStorefront
from shared.services.shop_service import ShopService
from shared.services.stats_service import StatsService

_PHONE_RE = re.compile(r"^1\d{10}$")
_RATE_WINDOW_SEC = 60
_RATE_MAX_ORDERS = 10


class ShopOrderService:
    def __init__(self, db: Session):
        self.db = db
        self.shop = ShopService(db)

    def _check_rate(self, phone: str, seller_id: uuid.UUID) -> None:
        since = datetime.now(timezone.utc).timestamp() - _RATE_WINDOW_SEC
        since_dt = datetime.fromtimestamp(since, tz=timezone.utc)
        count = self.db.execute(
            select(func.count())
            .select_from(OrderLine)
            .where(
                OrderLine.buyer_phone == phone,
                OrderLine.seller_user_id == seller_id,
                OrderLine.order_source == "mini_shop",
                OrderLine.created_at >= since_dt,
                OrderLine.deleted_at.is_(None),
            )
        ).scalar_one()
        if int(count or 0) >= _RATE_MAX_ORDERS:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="下单过于频繁，请稍后再试")

    def create_orders(
        self,
        sf: ShopStorefront,
        *,
        buyer_nickname: str,
        buyer_phone: str,
        remark: str,
        items: list[dict],
    ) -> list[OrderLine]:
        nick = buyer_nickname.strip()
        phone = buyer_phone.strip()
        if not nick or len(nick) > 32:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请填写有效昵称")
        if not _PHONE_RE.match(phone):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请填写有效手机号")
        if not items:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请选择商品")

        self._check_rate(phone, sf.user_id)
        now = datetime.now(timezone.utc)
        created: list[OrderLine] = []

        for item in items:
            listing_id = uuid.UUID(str(item["listing_id"]))
            qty = Decimal(str(item.get("quantity", 1)))
            variant_id_raw = item.get("variant_id")
            variant_id = uuid.UUID(str(variant_id_raw)) if variant_id_raw else None

            listing = self.db.get(CatalogListing, listing_id)
            if listing is None or listing.user_id != sf.user_id:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="商品无效")
            if listing.status != "active":
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"{listing.id} 已截单或售罄")

            product = self.db.get(ProductCatalog, listing.catalog_id)
            if product is None:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="产品不存在")

            unit_price = Decimal(str(listing.list_price or product.unit_price))
            product_name = product.canonical_name
            spec = product.spec or ""
            unit = product.unit or "份"

            if variant_id:
                variant = self.db.get(CatalogProductVariant, variant_id)
                if variant is None or variant.catalog_id != product.id:
                    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="规格无效")
                product_name = variant.variant_name or product_name
                spec = variant.spec or spec
                unit = variant.unit or unit
                unit_price = Decimal(str(variant.unit_price or unit_price))

            if listing.max_total_qty is not None:
                remaining = int(listing.max_total_qty) - int(listing.sold_qty or 0)
                if qty > remaining:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"{product_name} 仅剩 {remaining}{unit}",
                    )

            if listing.max_qty_per_user is not None:
                bought = self.db.execute(
                    select(func.coalesce(func.sum(OrderLine.quantity), 0))
                    .where(
                        OrderLine.catalog_listing_id == listing.id,
                        OrderLine.buyer_phone == phone,
                        OrderLine.deleted_at.is_(None),
                    )
                ).scalar_one()
                if Decimal(str(bought or 0)) + qty > Decimal(str(listing.max_qty_per_user)):
                    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"{product_name} 超出单人限购")

            amount = unit_price * qty
            line = OrderLine(
                id=uuid.uuid4(),
                chat_id=None,
                seller_user_id=sf.user_id,
                catalog_id=product.id,
                catalog_listing_id=listing.id,
                catalog_variant_id=variant_id,
                buyer_nickname=nick,
                buyer_phone=phone,
                product_name=product_name,
                spec=spec,
                unit_price=unit_price,
                quantity=qty,
                unit=unit,
                amount_est=amount,
                raw_text=remark or "小程序下单",
                confidence="high",
                parse_source="mini_cart",
                review_status="auto_ok",
                needs_review=False,
                is_manual=False,
                order_source="mini_shop",
                payment_status="pending" if sf.payment_enabled else "none",
                message_at=now,
            )
            self.db.add(line)
            created.append(line)
            self.shop.increment_sold_qty(listing.id, qty)

        self.db.commit()
        for line in created:
            self.db.refresh(line)
        StatsService(self.db).mark_stale(sf.user_id)
        return created

    def list_by_phone(self, sf: ShopStorefront, phone: str) -> list[OrderLine]:
        if not _PHONE_RE.match(phone.strip()):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请填写有效手机号")
        return list(
            self.db.execute(
                select(OrderLine)
                .where(
                    OrderLine.seller_user_id == sf.user_id,
                    OrderLine.buyer_phone == phone.strip(),
                    OrderLine.order_source == "mini_shop",
                    OrderLine.deleted_at.is_(None),
                )
                .order_by(OrderLine.created_at.desc())
                .limit(100)
            ).scalars()
        )
