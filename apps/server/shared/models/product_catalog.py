"""团长级产品库主数据 + 发布记录。"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from shared.db.base import Base
from shared.db.tables import (
    AUTH_USERS,
    CATALOG_ALIASES,
    CATALOG_LISTINGS,
    CATALOG_PRODUCTS,
    CATALOG_VARIANTS,
    CHAT_GROUPS,
    MSG_MESSAGES,
)


class ProductCatalog(Base):
    __tablename__ = CATALOG_PRODUCTS

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey(f"{AUTH_USERS}.id", ondelete="CASCADE"), nullable=False, index=True
    )
    canonical_name: Mapped[str] = mapped_column(String(256), nullable=False)
    sku_code: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    spec: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    category: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    unit: Mapped[str] = mapped_column(String(32), nullable=False, default="份")
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    cost_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    cover_image: Mapped[str] = mapped_column(String(1024), nullable=False, default="")
    images: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    short_desc: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    detail: Mapped[str] = mapped_column(Text, nullable=False, default="")
    detail_layout: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    source_catalog_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey(f"{CATALOG_PRODUCTS}.id", ondelete="SET NULL"), nullable=True
    )
    tags: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    is_weighted: Mapped[bool] = mapped_column(default=False, nullable=False)
    min_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    step_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    max_qty_per_user: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active", index=True)
    remark: Mapped[str] = mapped_column(Text, nullable=False, default="")
    enabled: Mapped[bool] = mapped_column(default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    publish_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class CatalogProductVariant(Base):
    """SPU 下具体口味/规格 SKU（如破酥包 ①招牌酱肉包）。"""

    __tablename__ = CATALOG_VARIANTS
    __table_args__ = (
        UniqueConstraint("catalog_id", "variant_name", name="uq_catalog_variants_catalog_name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey(f"{AUTH_USERS}.id", ondelete="CASCADE"), nullable=False, index=True
    )
    catalog_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey(f"{CATALOG_PRODUCTS}.id", ondelete="CASCADE"), nullable=False, index=True
    )
    marker: Mapped[str] = mapped_column(String(8), nullable=False, default="")
    variant_name: Mapped[str] = mapped_column(String(128), nullable=False)
    spec: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    unit: Mapped[str] = mapped_column(String(32), nullable=False, default="份")
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    cost_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    cover_image: Mapped[str] = mapped_column(String(1024), nullable=False, default="")
    sku_code: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    enabled: Mapped[bool] = mapped_column(default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="manual")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class CatalogListing(Base):
    """单次开团/发布记录（承载发布时间、超单、本轮状态）。"""

    __tablename__ = CATALOG_LISTINGS

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey(f"{AUTH_USERS}.id", ondelete="CASCADE"), nullable=False, index=True
    )
    catalog_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey(f"{CATALOG_PRODUCTS}.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chat_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey(f"{CHAT_GROUPS}.id", ondelete="SET NULL"), nullable=True, index=True
    )
    publish_seq: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    list_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    max_total_qty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sold_qty: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_qty_per_user: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft", index=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    pickup_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    source_message_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey(f"{MSG_MESSAGES}.id", ondelete="SET NULL"), nullable=True
    )
    announcement: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class ProductAlias(Base):
    __tablename__ = CATALOG_ALIASES
    __table_args__ = (UniqueConstraint("user_id", "alias", name="uq_catalog_aliases_user_alias"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey(f"{AUTH_USERS}.id", ondelete="CASCADE"), nullable=False, index=True
    )
    catalog_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey(f"{CATALOG_PRODUCTS}.id", ondelete="CASCADE"), nullable=False, index=True
    )
    catalog_variant_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(f"{CATALOG_VARIANTS}.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    alias: Mapped[str] = mapped_column(String(256), nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="manual")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
