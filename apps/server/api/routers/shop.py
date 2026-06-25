"""C 端团购公开 API（sid 鉴权，无需团长 JWT）。"""

from __future__ import annotations

from datetime import date as date_type
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from api.deps import get_current_leader, get_current_leader_optional, get_database
from shared.models.user import User
from shared.schemas.shop import (
    ShopLayoutGenerateOut,
    ShopListingDetailOut,
    ShopListingItemOut,
    ShopOrderCreate,
    ShopOrderCreateOut,
    ShopOrderLineOut,
    ShopPrepayIn,
    ShopResellForkIn,
    ShopResellForkOut,
    ShopShareOut,
    ShopStorefrontOut,
    ShopStorefrontSettingsUpdate,
    ShopVariantOut,
)
from shared.services.product_layout_service import ProductLayoutService
from shared.services.shop_order_service import ShopOrderService
from shared.services.shop_service import ShopService
from shared.services.wechat_pay_service import WechatPayService

router = APIRouter(prefix="/shop", tags=["shop"])


def _listing_item(
    listing,
    product,
    variants=None,
) -> ShopListingItemOut:
    variants = variants or []
    return ShopListingItemOut(
        id=str(listing.id),
        catalog_id=str(listing.catalog_id),
        list_price=float(listing.list_price or product.unit_price),
        max_total_qty=listing.max_total_qty,
        sold_qty=int(listing.sold_qty or 0),
        max_qty_per_user=listing.max_qty_per_user,
        status=listing.status,
        pickup_note=listing.pickup_note or "",
        canonical_name=product.canonical_name,
        spec=product.spec or "",
        unit=product.unit or "份",
        cover_image=product.cover_image or "",
        short_desc=product.short_desc or "",
        min_qty=int(product.min_qty or 1),
        step_qty=int(product.step_qty or 1),
        variants=[
            ShopVariantOut(
                id=str(v.id),
                variant_name=v.variant_name,
                marker=v.marker or "",
                spec=v.spec or "",
                unit=v.unit or "份",
                unit_price=float(v.unit_price),
                cover_image=v.cover_image or "",
            )
            for v in variants
        ],
    )


@router.get("/storefront", response_model=ShopStorefrontOut)
def get_storefront(
    sid: str = Query(min_length=10),
    day_str: str | None = Query(default=None, alias="date", description="YYYY-MM-DD，默认今天"),
    db: Session = Depends(get_database),
    user: User | None = Depends(get_current_leader_optional),
) -> ShopStorefrontOut:
    svc = ShopService(db)
    sf = svc.resolve_sid(sid)
    day = date_type.fromisoformat(day_str) if day_str else date_type.today()
    pairs = svc.list_today_listings(sf.user_id, day)
    items: list[ShopListingItemOut] = []
    for listing, product in pairs:
        _, _, variants = svc.listing_detail(sf.user_id, listing.id)
        items.append(_listing_item(listing, product, variants))
    can_resell = False
    if user is not None:
        can_resell = svc.can_resell(user, sf.user_id) and user.id != sf.user_id
    return ShopStorefrontOut(
        sid=sid,
        shop_name=sf.shop_name,
        shop_avatar=sf.shop_avatar,
        payment_enabled=sf.payment_enabled,
        seller_user_id=str(sf.user_id),
        parent_user_id=str(sf.parent_user_id) if sf.parent_user_id else None,
        date=day.isoformat(),
        listings=items,
        can_resell=can_resell,
    )


def _default_layout(product, listing) -> dict:
    blocks = [
        {"type": "hero", "image_index": 0},
        {"type": "price_tag", "emphasis": True},
    ]
    if product.detail:
        blocks.append({"type": "rich_text", "content": product.detail})
    elif product.short_desc:
        blocks.append({"type": "rich_text", "content": product.short_desc})
    return {
        "theme": "warm_grocery",
        "themes_available": ["minimal", "warm_grocery", "editorial"],
        "blocks": blocks,
    }


@router.get("/listings/{listing_id}", response_model=ShopListingDetailOut)
def get_listing_detail(
    listing_id: str,
    sid: str = Query(min_length=10),
    db: Session = Depends(get_database),
    user: User | None = Depends(get_current_leader_optional),
) -> ShopListingDetailOut:
    svc = ShopService(db)
    sf = svc.resolve_sid(sid)
    listing, product, variants = svc.listing_detail(sf.user_id, UUID(listing_id))
    layout = dict(product.detail_layout or {})
    if not layout.get("blocks"):
        layout = _default_layout(product, listing)
    can_resell = False
    if user is not None:
        can_resell = svc.can_resell(user, sf.user_id) and user.id != sf.user_id
    return ShopListingDetailOut(
        listing=_listing_item(listing, product, variants),
        detail=product.detail or "",
        detail_layout=layout,
        images=list(product.images or []),
        can_resell=can_resell,
        parent_user_id=str(sf.parent_user_id) if sf.parent_user_id else None,
    )


@router.post("/orders", response_model=ShopOrderCreateOut)
def create_shop_orders(
    body: ShopOrderCreate,
    sid: str = Query(min_length=10),
    db: Session = Depends(get_database),
) -> ShopOrderCreateOut:
    svc = ShopService(db)
    sf = svc.resolve_sid(sid)
    lines = ShopOrderService(db).create_orders(
        sf,
        buyer_nickname=body.buyer_nickname,
        buyer_phone=body.buyer_phone,
        remark=body.remark,
        items=[i.model_dump() for i in body.items],
    )
    out_lines = [
        ShopOrderLineOut(
            id=str(ln.id),
            product_name=ln.product_name,
            quantity=float(ln.quantity),
            unit=ln.unit,
            unit_price=float(ln.unit_price),
            amount_est=float(ln.amount_est),
            payment_status=ln.payment_status,
            message_at=ln.message_at.isoformat(),
        )
        for ln in lines
    ]
    payment_required = sf.payment_enabled and WechatPayService(db).is_globally_enabled()
    return ShopOrderCreateOut(
        orders=out_lines,
        payment_required=payment_required,
        prepay=None,
    )


@router.get("/orders", response_model=list[ShopOrderLineOut])
def list_shop_orders_by_phone(
    sid: str = Query(min_length=10),
    phone: str = Query(min_length=11, max_length=11),
    db: Session = Depends(get_database),
) -> list[ShopOrderLineOut]:
    sf = ShopService(db).resolve_sid(sid)
    lines = ShopOrderService(db).list_by_phone(sf, phone)
    return [
        ShopOrderLineOut(
            id=str(ln.id),
            product_name=ln.product_name,
            quantity=float(ln.quantity),
            unit=ln.unit,
            unit_price=float(ln.unit_price),
            amount_est=float(ln.amount_est),
            payment_status=ln.payment_status,
            message_at=ln.message_at.isoformat(),
        )
        for ln in lines
    ]


@router.post("/pay/prepay")
async def shop_prepay(
    body: ShopPrepayIn,
    db: Session = Depends(get_database),
):
    from shared.services.wx_auth_service import WxAuthService

    sf = ShopService(db).resolve_sid(body.sid)
    if not sf.payment_enabled:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该店铺未开启支付")
    openid = await WxAuthService(db).openid_from_code(body.wx_code)
    result = WechatPayService(db).create_jsapi_prepay(
        sf,
        order_ids=[UUID(oid) for oid in body.order_ids],
        openid=openid,
    )
    return result


@router.post("/resell/fork", response_model=ShopResellForkOut)
def resell_fork(
    body: ShopResellForkIn,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> ShopResellForkOut:
    svc = ShopService(db)
    sf = svc.resolve_sid(body.sid)
    if not svc.can_resell(user, sf.user_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无法帮卖此商品")
    link, child_product, _listing = svc.fork_for_resell(
        user,
        parent_user_id=sf.user_id,
        source_listing_id=UUID(body.listing_id),
    )
    return ShopResellForkOut(
        link_id=str(link.id),
        child_catalog_id=str(child_product.id),
        child_product_name=child_product.canonical_name,
    )


@router.get("/share", response_model=ShopShareOut)
def get_share_link(
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> ShopShareOut:
    svc = ShopService(db)
    sid = svc.sid_for_user(user)
    sf = svc.get_or_create_storefront(user)
    return ShopShareOut(
        sid=sid,
        path=f"/pages/shop/index?sid={sid}",
        payment_enabled=sf.payment_enabled,
    )


@router.put("/storefront/settings")
def update_storefront_settings(
    body: ShopStorefrontSettingsUpdate,
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
):
    sf = ShopService(db).update_settings(
        user.id,
        payment_enabled=body.payment_enabled,
        shop_name=body.shop_name,
    )
    return {
        "payment_enabled": sf.payment_enabled,
        "shop_name": sf.shop_name,
    }


@router.post("/pay/notify")
async def shop_pay_notify(
    db: Session = Depends(get_database),
):
    return WechatPayService(db).handle_notify(b"{}")


@router.post("/catalog/{catalog_id}/layout", response_model=ShopLayoutGenerateOut)
def generate_product_layout(
    catalog_id: str,
    announcement: str = Query(default=""),
    db: Session = Depends(get_database),
    user: User = Depends(get_current_leader),
) -> ShopLayoutGenerateOut:
    from shared.models.product_catalog import ProductCatalog

    product = db.get(ProductCatalog, UUID(catalog_id))
    if product is None or product.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="产品不存在")
    layout = ProductLayoutService(db).generate(UUID(catalog_id), announcement=announcement)
    return ShopLayoutGenerateOut(detail_layout=layout)
