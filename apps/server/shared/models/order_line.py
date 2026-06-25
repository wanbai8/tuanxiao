import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from shared.db.base import Base
from shared.db.tables import (
    AUTH_USERS,
    CAMP_CAMPAIGNS,
    CAMP_PRODUCTS,
    CATALOG_LISTINGS,
    CATALOG_VARIANTS,
    CHAT_GROUPS,
    MSG_MESSAGES,
    ORDER_AUDITS,
    ORDER_LINES,
)


class OrderLine(Base):
    """解析或人工补录的接龙订单行。"""

    __tablename__ = ORDER_LINES

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    chat_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey(f"{CHAT_GROUPS}.id", ondelete="CASCADE"), nullable=True, index=True
    )
    seller_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey(f"{AUTH_USERS}.id", ondelete="SET NULL"), nullable=True, index=True
    )
    campaign_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey(f"{CAMP_CAMPAIGNS}.id", ondelete="SET NULL"), nullable=True, index=True
    )
    product_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey(f"{CAMP_PRODUCTS}.id", ondelete="SET NULL"), nullable=True
    )
    catalog_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("catalog_products.id", ondelete="SET NULL"), nullable=True, index=True
    )
    catalog_listing_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey(f"{CATALOG_LISTINGS}.id", ondelete="SET NULL"), nullable=True, index=True
    )
    catalog_variant_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey(f"{CATALOG_VARIANTS}.id", ondelete="SET NULL"), nullable=True, index=True
    )
    message_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey(f"{MSG_MESSAGES}.id", ondelete="SET NULL"), nullable=True
    )
    buyer_nickname: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    buyer_phone: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    product_name: Mapped[str] = mapped_column(String(256), nullable=False)
    order_source: Mapped[str] = mapped_column(String(32), nullable=False, default="wechat_group", index=True)
    payment_status: Mapped[str] = mapped_column(String(32), nullable=False, default="none")
    payment_trade_no: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    spec: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False, default=1)
    unit: Mapped[str] = mapped_column(String(32), nullable=False, default="份")
    amount_est: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    confidence: Mapped[str] = mapped_column(String(16), nullable=False, default="high", index=True)
    parse_source: Mapped[str] = mapped_column(String(16), nullable=False, default="rule", index=True)
    review_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending", index=True)
    match_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    needs_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    is_manual: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    deleted_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey(f"{AUTH_USERS}.id", ondelete="SET NULL"), nullable=True
    )
    delete_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    message_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class OrderLineAudit(Base):
    """订单明细变更审计。"""

    __tablename__ = ORDER_AUDITS

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    order_line_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey(f"{ORDER_LINES}.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey(f"{AUTH_USERS}.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    before_after: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
