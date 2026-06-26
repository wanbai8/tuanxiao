from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field


class AvailableChatOut(BaseModel):
    chat_id: str
    name: str
    short_name: str = ""
    display_name: str = ""
    last_message_preview: str = ""
    subscribed: bool = False


class AvailableChatsResponse(BaseModel):
    items: list[AvailableChatOut]


class SubscriptionOut(BaseModel):
    id: str
    chat_id: str
    name: str
    short_name: str = ""
    display_name: str = ""
    status: str
    last_message_at: str
    last_message_preview: str
    catalog_auto_sync: bool | None = None


class SubscriptionCatalogAutoSyncUpdate(BaseModel):
    enabled: bool | None = Field(
        default=None,
        description="true/false 覆盖群级开关；null 表示跟随团长总开关",
    )


class SubscriptionListResponse(BaseModel):
    items: list[SubscriptionOut]


class SubscriptionShortNameUpdate(BaseModel):
    short_name: str = Field(default="", max_length=64)


class CreateSubscriptionsRequest(BaseModel):
    chat_ids: list[str] = Field(min_length=1)
    backfill_days: int = Field(default=7, ge=0, le=90)


class StatsSummaryRowOut(BaseModel):
    chat_name: str
    product: str
    cover_image: str = ""
    spec: str = ""
    unit: str = "份"
    unit_price: float = 0
    quantity: float = 0
    buyer_count: int = 0
    amount: float = 0


class HomeSummaryOut(BaseModel):
    today_orders: int = 0
    today_income: float = 0
    pending_review: int = 0
    product_rows: list[StatsSummaryRowOut] = Field(default_factory=list)


class StatsSyncOut(BaseModel):
    ran_collect: bool = False
    skipped_recent: bool = False
    ran_analyze: bool = False
    messages_inserted: int = 0
    messages_fetched: int = 0
    parsed: int = 0
    order_lines: int = 0
    pending_remaining: int = 0
    errors: list[str] = []


class StatsReparseOut(BaseModel):
    messages_queued: int = 0
    parsed: int = 0
    skipped: int = 0
    failed: int = 0
    order_lines: int = 0
    deleted_lines: int = 0
    background: bool = False


class StatsSummaryOut(BaseModel):
    rows: list[StatsSummaryRowOut]
    total_amount: float = 0
    pending_review_count: int = 0
    parse_pending_count: int = 0
    parse_pending_in_range: int = 0
    sync: StatsSyncOut | None = None


class OrderLineOut(BaseModel):
    id: str
    chat_id: str
    chat_name: str
    buyer_nickname: str
    buyer_avatar_url: str = ""
    product_name: str
    spec: str = ""
    quantity: float
    unit: str
    raw_text: str = ""
    confidence: str = "high"
    confidence_score: float = Field(ge=0, le=1, description="识别可信度 0~1")
    parse_source: str = ""
    review_status: str = ""
    match_note: str | None = None
    message_at: str
    is_manual: bool = False
    order_source: str = ""
    buyer_phone: str = ""
    payment_status: str = ""
    seller_user_id: str = ""


class OrderLineBundleOut(BaseModel):
    """同一条聊天消息拆出的多行订单（编辑页一次改完）。"""

    items: list[OrderLineOut]
    raw_text: str = ""


class OrderListResponse(BaseModel):
    items: list[OrderLineOut]
    total: int
    stats_stale: bool = False
    products: list[str] = Field(default_factory=list)


class OrderLineCreate(BaseModel):
    chat_id: str
    buyer_nickname: str = Field(min_length=1, max_length=128)
    product_name: str = Field(min_length=1, max_length=256)
    quantity: int = Field(ge=1, le=9999)
    unit: str = Field(default="份", max_length=32)
    remark: str = ""


class OrderLineUpdate(BaseModel):
    chat_id: str | None = None
    buyer_nickname: str | None = None
    product_name: str | None = None
    quantity: float | None = Field(default=None, gt=0, le=99999)
    unit: str | None = None
    remark: str | None = None


class StatsFilterQuery(BaseModel):
    chat_ids: list[UUID] = Field(default_factory=list)
    date_from: date
    date_to: date
    product: str | None = None


class ExportPreviewOut(BaseModel):
    group_count: int
    from_: str = Field(serialization_alias="from")
    to: str
    estimated_rows: int

    model_config = {"populate_by_name": True}


class ExportResponse(BaseModel):
    download_url: str
    filename: str


class BroadcastCreateRequest(BaseModel):
    chat_ids: list[str] = Field(min_length=1)
    type: str = Field(pattern="^(text|image)$")
    content: str = ""
    image_url: str | None = None


class BroadcastJobItemOut(BaseModel):
    chat_id: str
    chat_name: str
    status: str
    error: str | None = None


class BroadcastJobOut(BaseModel):
    id: str
    type: str
    content: str
    status: str
    progress: int
    total: int
    items: list[BroadcastJobItemOut]
    created_at: str


class BroadcastRecordOut(BaseModel):
    id: str
    sent_at: str
    group_count: int
    status: str
    type: str = "text"
    preview: str = ""


class BroadcastListResponse(BaseModel):
    items: list[BroadcastRecordOut]
