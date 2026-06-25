"""产品库与发布记录 API 模型。"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

CatalogProductStatus = Literal["draft", "active", "off_shelf", "archived"]
CatalogListingStatus = Literal["draft", "active", "sold_out", "closed"]


class CatalogProductOut(BaseModel):
    id: str
    user_id: str
    canonical_name: str
    sku_code: str = ""
    spec: str = ""
    category: str = ""
    unit: str = "份"
    unit_price: float = 0
    cost_price: float = 0
    cover_image: str = ""
    images: list[str] = Field(default_factory=list)
    short_desc: str = ""
    detail: str = ""
    tags: list[str] = Field(default_factory=list)
    is_weighted: bool = False
    min_qty: int = 1
    step_qty: int = 1
    max_qty_per_user: int | None = None
    status: CatalogProductStatus = "active"
    remark: str = ""
    enabled: bool = True
    sort_order: int = 0
    last_published_at: datetime | None = None
    publish_count: int = 0
    created_at: datetime | None = None
    updated_at: datetime | None = None


class CatalogProductCreate(BaseModel):
    user_id: str
    canonical_name: str = Field(min_length=1, max_length=256)
    sku_code: str = ""
    spec: str = ""
    category: str = ""
    unit: str = "份"
    unit_price: float = 0
    cost_price: float = 0
    cover_image: str = ""
    images: list[str] = Field(default_factory=list)
    short_desc: str = ""
    detail: str = ""
    tags: list[str] = Field(default_factory=list)
    is_weighted: bool = False
    min_qty: int = Field(default=1, ge=1)
    step_qty: int = Field(default=1, ge=1)
    max_qty_per_user: int | None = Field(default=None, ge=1)
    status: CatalogProductStatus = "active"
    remark: str = ""
    enabled: bool = True
    sort_order: int = 0


class CatalogProductUpdate(BaseModel):
    canonical_name: str | None = Field(default=None, min_length=1, max_length=256)
    sku_code: str | None = None
    spec: str | None = None
    category: str | None = None
    unit: str | None = None
    unit_price: float | None = None
    cost_price: float | None = None
    cover_image: str | None = None
    images: list[str] | None = None
    short_desc: str | None = None
    detail: str | None = None
    tags: list[str] | None = None
    is_weighted: bool | None = None
    min_qty: int | None = Field(default=None, ge=1)
    step_qty: int | None = Field(default=None, ge=1)
    max_qty_per_user: int | None = Field(default=None, ge=1)
    status: CatalogProductStatus | None = None
    remark: str | None = None
    enabled: bool | None = None
    sort_order: int | None = None


class CatalogListingOut(BaseModel):
    id: str
    user_id: str
    catalog_id: str
    chat_id: str | None = None
    publish_seq: int = 1
    list_price: float = 0
    max_total_qty: int | None = None
    sold_qty: int = 0
    max_qty_per_user: int | None = None
    status: CatalogListingStatus = "draft"
    published_at: datetime | None = None
    ended_at: datetime | None = None
    pickup_note: str = ""
    source_message_id: str | None = None
    announcement: str = ""
    created_at: datetime | None = None
    updated_at: datetime | None = None


class CatalogListingCreate(BaseModel):
    user_id: str
    catalog_id: str
    chat_id: str | None = None
    list_price: float | None = None
    max_total_qty: int | None = Field(default=None, ge=1)
    max_qty_per_user: int | None = Field(default=None, ge=1)
    status: CatalogListingStatus = "draft"
    published_at: datetime | None = None
    ended_at: datetime | None = None
    pickup_note: str = ""
    source_message_id: str | None = None
    announcement: str = ""


class CatalogListingUpdate(BaseModel):
    chat_id: str | None = None
    list_price: float | None = None
    max_total_qty: int | None = Field(default=None, ge=1)
    max_qty_per_user: int | None = Field(default=None, ge=1)
    status: CatalogListingStatus | None = None
    published_at: datetime | None = None
    ended_at: datetime | None = None
    pickup_note: str | None = None
    source_message_id: str | None = None
    announcement: str | None = None


class AliasCreateRequest(BaseModel):
    alias: str = Field(min_length=1, max_length=256)


class AliasOut(BaseModel):
    id: str
    alias: str
    source: str = "manual"


class CatalogAnnouncementSummary(BaseModel):
    message_id: str
    chat_id: str
    chat_name: str = ""
    title: str
    preview: str = ""
    sent_at: datetime | None = None


class CatalogAnnouncementPreview(BaseModel):
    found: bool
    message_id: str | None = None
    chat_id: str | None = None
    chat_name: str = ""
    sent_at: datetime | None = None
    title: str = ""
    canonical_name: str = ""
    short_desc: str = ""
    detail: str = ""
    spec: str = ""
    unit: str = "份"
    unit_price: float = 0
    tags: list[str] = Field(default_factory=list)
    announcement: str = ""
    cover_image: str = ""
    images: list[str] = Field(default_factory=list)
    variants: list["CatalogVariantOut"] = Field(default_factory=list)


class CatalogVariantOut(BaseModel):
    id: str | None = None
    marker: str = ""
    variant_name: str
    spec: str = ""
    unit: str = "份"
    unit_price: float = 0
    cover_image: str = ""
    sort_order: int = 0
    enabled: bool = True


class CatalogVariantUpdateItem(BaseModel):
    id: str
    variant_name: str | None = Field(default=None, max_length=128)
    cover_image: str | None = Field(default=None, max_length=512)
    spec: str | None = None
    unit: str | None = None
    unit_price: float | None = Field(default=None, ge=0)


class CatalogVariantBatchUpdate(BaseModel):
    variants: list[CatalogVariantUpdateItem] = Field(default_factory=list)


class CatalogProductBody(BaseModel):
    """小程序团长创建产品（user_id 取自登录态）。"""

    canonical_name: str = Field(min_length=1, max_length=256)
    sku_code: str = ""
    spec: str = ""
    category: str = ""
    unit: str = "份"
    unit_price: float = 0
    cost_price: float = 0
    cover_image: str = ""
    images: list[str] = Field(default_factory=list)
    short_desc: str = ""
    detail: str = ""
    tags: list[str] = Field(default_factory=list)
    is_weighted: bool = False
    min_qty: int = Field(default=1, ge=1)
    step_qty: int = Field(default=1, ge=1)
    max_qty_per_user: int | None = Field(default=None, ge=1)
    status: CatalogProductStatus = "active"
    remark: str = ""
    enabled: bool = True
    sort_order: int = 0


class CatalogListingBody(BaseModel):
    """小程序团长创建发布记录。"""

    catalog_id: str
    chat_id: str | None = None
    list_price: float | None = None
    max_total_qty: int | None = Field(default=None, ge=1)
    max_qty_per_user: int | None = Field(default=None, ge=1)
    status: CatalogListingStatus = "draft"
    published_at: datetime | None = None
    ended_at: datetime | None = None
    pickup_note: str = ""
    source_message_id: str | None = None
    announcement: str = ""


class CatalogSyncSummary(BaseModel):
    created: int = 0
    updated: int = 0
    unchanged: int = 0
    listings: int = 0
    skipped: int = 0


class CatalogSyncSettingsOut(BaseModel):
    enabled: bool = False
    enabled_at: datetime | None = None
    last_run_at: datetime | None = None
    last_summary: CatalogSyncSummary | None = None


class CatalogSyncSettingsUpdate(BaseModel):
    enabled: bool


class CatalogSyncRunResult(BaseModel):
    scanned: int = 0
    matched: int = 0
    products_created: int = 0
    products_updated: int = 0
    products_unchanged: int = 0
    listings_created: int = 0
    aliases_added: int = 0
    skipped: int = 0
    errors: list[str] = Field(default_factory=list)


class CatalogSyncLogOut(BaseModel):
    id: str
    action: str
    created_at: datetime
    catalog_id: str | None = None
    catalog_name: str = ""
    chat_id: str | None = None
    message_id: str | None = None
    listing_id: str | None = None
    changed_fields: list[str] = Field(default_factory=list)
    error: str = ""
