from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from shared.schemas.auth import UserPublic


class AdminUserUpdate(BaseModel):
    status: Literal["pending", "active", "rejected"] | None = None
    role: Literal["leader", "partner", "super_admin"] | None = None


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


class ReviewQueueItem(BaseModel):
    id: str
    chat_name: str
    message_text: str
    parsed_summary: str = ""
    confidence: float = 0.0
    created_at: datetime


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
