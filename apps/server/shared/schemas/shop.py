from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field


class ShopVariantOut(BaseModel):
    id: str
    variant_name: str
    marker: str = ""
    spec: str = ""
    unit: str = "份"
    unit_price: float = 0
    cover_image: str = ""


class ShopListingItemOut(BaseModel):
    id: str
    catalog_id: str
    list_price: float
    max_total_qty: int | None = None
    sold_qty: int = 0
    max_qty_per_user: int | None = None
    status: str
    pickup_note: str = ""
    canonical_name: str
    spec: str = ""
    unit: str = "份"
    cover_image: str = ""
    short_desc: str = ""
    min_qty: int = 1
    step_qty: int = 1
    variants: list[ShopVariantOut] = Field(default_factory=list)


class ShopStorefrontOut(BaseModel):
    sid: str
    shop_name: str
    shop_avatar: str = ""
    payment_enabled: bool = False
    seller_user_id: str
    parent_user_id: str | None = None
    date: str
    listings: list[ShopListingItemOut] = Field(default_factory=list)
    can_resell: bool = False


class ShopListingDetailOut(BaseModel):
    listing: ShopListingItemOut
    detail: str = ""
    detail_layout: dict = Field(default_factory=dict)
    images: list[str] = Field(default_factory=list)
    can_resell: bool = False
    parent_user_id: str | None = None


class ShopOrderItemIn(BaseModel):
    listing_id: str
    quantity: float = Field(gt=0, le=9999)
    variant_id: str | None = None


class ShopOrderCreate(BaseModel):
    buyer_nickname: str = Field(min_length=1, max_length=32)
    buyer_phone: str = Field(min_length=11, max_length=11)
    remark: str = Field(default="", max_length=500)
    items: list[ShopOrderItemIn] = Field(min_length=1)


class ShopOrderLineOut(BaseModel):
    id: str
    product_name: str
    quantity: float
    unit: str
    unit_price: float
    amount_est: float
    payment_status: str = "none"
    message_at: str


class ShopOrderCreateOut(BaseModel):
    orders: list[ShopOrderLineOut]
    payment_required: bool = False
    prepay: dict | None = None


class ShopStorefrontSettingsUpdate(BaseModel):
    payment_enabled: bool | None = None
    shop_name: str | None = Field(default=None, max_length=128)


class ShopShareOut(BaseModel):
    sid: str
    path: str
    payment_enabled: bool = False


class ShopResellForkIn(BaseModel):
    sid: str
    listing_id: str


class ShopResellForkOut(BaseModel):
    link_id: str
    child_catalog_id: str
    child_product_name: str


class ShopLayoutGenerateOut(BaseModel):
    detail_layout: dict


class ShopPrepayIn(BaseModel):
    sid: str
    order_ids: list[str] = Field(min_length=1)
    wx_code: str = Field(min_length=1, description="uni.login 获取的 code")
