import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from shared.db.base import Base
from shared.db.tables import AUTH_USERS, CHAT_GROUPS, CHAT_SUBSCRIPTIONS


class ChatSubscription(Base):
    """用户订阅的微信群；collector 仅轮询 enabled=true 的记录。"""

    __tablename__ = CHAT_SUBSCRIPTIONS
    __table_args__ = (UniqueConstraint("user_id", "chat_id", name="uq_chat_subscriptions_user_chat"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey(f"{AUTH_USERS}.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chat_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey(f"{CHAT_GROUPS}.id", ondelete="CASCADE"), nullable=False, index=True
    )
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    short_name: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    backfill_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7)
    catalog_auto_sync: Mapped[bool | None] = mapped_column(nullable=True, default=None)
    subscribed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
