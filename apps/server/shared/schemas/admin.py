from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from shared.schemas.auth import UserPublic


class AdminUserUpdate(BaseModel):
    status: Literal["pending", "active", "rejected"] | None = None
    role: Literal["leader", "partner", "super_admin"] | None = None
    trial_ends_at: datetime | None = None
    extend_trial_days: int | None = Field(default=None, ge=1, le=365)


class AdminUserListResponse(BaseModel):
    items: list[UserPublic]
    total: int


class DashboardOverview(BaseModel):
    pending_users: int = 0
    active_users: int = 0
    rejected_users: int = 0
    pending_reviews: int = 0
    broadcasts_today: int = 0
    subscribed_chats: int = 0
    api_status: str = "ok"
    order_lines_total: int = 0
    rule_auto_ok: int = 0
    llm_pending: int = 0
    unknown_product_pending: int = 0
    rule_auto_ok_pct: float = 0.0
    llm_pending_pct: float = 0.0
    catalog_products: int = 0


class ReviewQueueItem(BaseModel):
    id: str
    order_line_id: str
    chat_name: str
    buyer_nickname: str = ""
    buyer_avatar_url: str = ""
    owner_user_id: str | None = None
    message_text: str
    parsed_summary: str = ""
    product_name: str = ""
    quantity: float = 0
    unit: str = "份"
    parse_source: str = ""
    review_status: str = "pending"
    confidence: float = 0.0
    match_note: str = ""
    catalog_id: str | None = None
    suggested_catalog_id: str | None = None
    auto_matched: bool = False
    created_at: datetime


class ReviewApproveRequest(BaseModel):
    order_line_id: str
    corrected_product: str | None = None
    corrected_quantity: float | None = None
    corrected_unit: str | None = None
    catalog_id: str | None = None
    remember_alias: bool = False
    alias: str | None = None


class ReviewRejectRequest(BaseModel):
    order_line_id: str
    reason: str = ""


class ReviewRequeueLlmRequest(BaseModel):
    order_line_id: str


class ReviewRequeueLlmResponse(BaseModel):
    message_id: str
    order_lines: int
    status: str


class ReviewQueueResponse(BaseModel):
    items: list[ReviewQueueItem]
    total: int


class ReplayRequest(BaseModel):
    chat_names: list[str] = Field(min_length=1)
    date_from: str
    date_to: str


class ReplayResponse(BaseModel):
    task_id: str
    message: str


class ChatAdminItem(BaseModel):
    id: str
    name: str
    subscriber_count: int = 0
    message_count: int = 0
    last_active_at: datetime | None = None


class ChatListResponse(BaseModel):
    items: list[ChatAdminItem]
    total: int


class SubscriptionRow(BaseModel):
    user_id: UUID
    nickname: str
    chat_id: str
    chat_name: str
    subscribed_at: datetime | None = None


class SubscriptionListResponse(BaseModel):
    items: list[SubscriptionRow]
    total: int


class BroadcastAuditItem(BaseModel):
    id: str
    operator_name: str
    chat_count: int
    content_preview: str
    status: str
    created_at: datetime


class BroadcastListResponse(BaseModel):
    items: list[BroadcastAuditItem]
    total: int


class SystemProbe(BaseModel):
    name: str
    status: str
    detail: str


class SystemStatusResponse(BaseModel):
    items: list[SystemProbe]
