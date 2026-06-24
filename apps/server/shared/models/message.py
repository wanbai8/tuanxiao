import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from shared.db.base import Base
from shared.db.tables import CHAT_GROUPS, MSG_MESSAGES, MSG_SYNC_CURSORS


class Message(Base):
    """采集入库的原始群消息。"""

    __tablename__ = MSG_MESSAGES
    __table_args__ = (
        UniqueConstraint("chat_id", "external_msg_id", name="uq_msg_messages_chat_external"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    chat_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey(f"{CHAT_GROUPS}.id", ondelete="CASCADE"), nullable=False, index=True
    )
    external_msg_id: Mapped[str] = mapped_column(String(128), nullable=False)
    sender_nickname: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    sender_external_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    msg_type: Mapped[str] = mapped_column(String(32), nullable=False, default="text")
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    raw_payload: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    parse_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending", index=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class SyncCursor(Base):
    """collector 对每个群的增量同步游标。"""

    __tablename__ = MSG_SYNC_CURSORS

    chat_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey(f"{CHAT_GROUPS}.id", ondelete="CASCADE"), primary_key=True
    )
    cursor_value: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
