from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field


class AvailableChatOut(BaseModel):
    chat_id: str
    name: str
    last_message_preview: str = ""
    subscribed: bool = False


class AvailableChatsResponse(BaseModel):
    items: list[AvailableChatOut]


class SubscriptionOut(BaseModel):
    id: str
    chat_id: str
    name: str
    status: str
    last_message_at: str
    last_message_preview: str


class SubscriptionListResponse(BaseModel):
    items: list[SubscriptionOut]


class CreateSubscriptionsRequest(BaseModel):
    chat_ids: list[str] = Field(min_length=1)
    backfill_days: int = Field(default=7, ge=0, le=90)


class HomeSummaryOut(BaseModel):
    today_orders: int = 0
    subscription_count: int = 0
    pending_review: int = 0


class StatsSummaryRowOut(BaseModel):
    chat_name: str
    product: str
    spec: str = ""
    unit: str = "份"
    unit_price: float = 0
    quantity: float = 0
    buyer_count: int = 0
    amount: float = 0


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


class StatsSummaryOut(BaseModel):
    rows: list[StatsSummaryRowOut]
    total_amount: float = 0
    pending_review_count: int = 0
    sync: StatsSyncOut | None = None


class OrderLineOut(BaseModel):
    id: str
    chat_id: str
    chat_name: str
    buyer_nickname: str
    product_name: str
    quantity: int
    unit: str
    raw_text: str = ""
    confidence: str = "high"
    message_at: str
    is_manual: bool = False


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
    quantity: int | None = Field(default=None, ge=1, le=9999)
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
