"""catalog enrich + listings

Revision ID: 010
Revises: 009
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "010"
down_revision: Union[str, None] = "009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("catalog_products", sa.Column("sku_code", sa.String(64), server_default="", nullable=False))
    op.add_column("catalog_products", sa.Column("category", sa.String(128), server_default="", nullable=False))
    op.add_column(
        "catalog_products", sa.Column("cover_image", sa.String(1024), server_default="", nullable=False)
    )
    op.add_column(
        "catalog_products",
        sa.Column("images", postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
    )
    op.add_column(
        "catalog_products", sa.Column("short_desc", sa.String(512), server_default="", nullable=False)
    )
    op.add_column("catalog_products", sa.Column("detail", sa.Text(), server_default="", nullable=False))
    op.add_column(
        "catalog_products",
        sa.Column("tags", postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
    )
    op.add_column(
        "catalog_products", sa.Column("cost_price", sa.Numeric(12, 2), server_default="0", nullable=False)
    )
    op.add_column(
        "catalog_products",
        sa.Column("is_weighted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column("catalog_products", sa.Column("min_qty", sa.Integer(), server_default="1", nullable=False))
    op.add_column("catalog_products", sa.Column("step_qty", sa.Integer(), server_default="1", nullable=False))
    op.add_column("catalog_products", sa.Column("max_qty_per_user", sa.Integer(), nullable=True))
    op.add_column(
        "catalog_products",
        sa.Column("status", sa.String(32), server_default="active", nullable=False),
    )
    op.add_column("catalog_products", sa.Column("remark", sa.Text(), server_default="", nullable=False))
    op.add_column("catalog_products", sa.Column("last_published_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("catalog_products", sa.Column("publish_count", sa.Integer(), server_default="0", nullable=False))
    op.create_index("ix_catalog_products_status", "catalog_products", ["status"])

    op.create_table(
        "catalog_listings",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("catalog_id", sa.UUID(), nullable=False),
        sa.Column("chat_id", sa.UUID(), nullable=True),
        sa.Column("publish_seq", sa.Integer(), server_default="1", nullable=False),
        sa.Column("list_price", sa.Numeric(12, 2), server_default="0", nullable=False),
        sa.Column("max_total_qty", sa.Integer(), nullable=True),
        sa.Column("sold_qty", sa.Integer(), server_default="0", nullable=False),
        sa.Column("max_qty_per_user", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(32), server_default="draft", nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("pickup_note", sa.Text(), server_default="", nullable=False),
        sa.Column("source_message_id", sa.UUID(), nullable=True),
        sa.Column("announcement", sa.Text(), server_default="", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["catalog_id"], ["catalog_products.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["chat_id"], ["chat_groups.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_message_id"], ["msg_messages.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["auth_users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_catalog_listings_user_id", "catalog_listings", ["user_id"])
    op.create_index("ix_catalog_listings_catalog_id", "catalog_listings", ["catalog_id"])
    op.create_index("ix_catalog_listings_chat_id", "catalog_listings", ["chat_id"])
    op.create_index("ix_catalog_listings_status", "catalog_listings", ["status"])
    op.create_index("ix_catalog_listings_published_at", "catalog_listings", ["published_at"])

    op.add_column("order_lines", sa.Column("catalog_listing_id", sa.UUID(), nullable=True))
    op.create_foreign_key(
        "fk_order_lines_catalog_listing_id",
        "order_lines",
        "catalog_listings",
        ["catalog_listing_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_order_lines_catalog_listing_id", "order_lines", ["catalog_listing_id"])


def downgrade() -> None:
    op.drop_index("ix_order_lines_catalog_listing_id", table_name="order_lines")
    op.drop_constraint("fk_order_lines_catalog_listing_id", "order_lines", type_="foreignkey")
    op.drop_column("order_lines", "catalog_listing_id")

    op.drop_index("ix_catalog_listings_published_at", table_name="catalog_listings")
    op.drop_index("ix_catalog_listings_status", table_name="catalog_listings")
    op.drop_index("ix_catalog_listings_chat_id", table_name="catalog_listings")
    op.drop_index("ix_catalog_listings_catalog_id", table_name="catalog_listings")
    op.drop_index("ix_catalog_listings_user_id", table_name="catalog_listings")
    op.drop_table("catalog_listings")

    op.drop_index("ix_catalog_products_status", table_name="catalog_products")
    op.drop_column("catalog_products", "publish_count")
    op.drop_column("catalog_products", "last_published_at")
    op.drop_column("catalog_products", "remark")
    op.drop_column("catalog_products", "status")
    op.drop_column("catalog_products", "max_qty_per_user")
    op.drop_column("catalog_products", "step_qty")
    op.drop_column("catalog_products", "min_qty")
    op.drop_column("catalog_products", "is_weighted")
    op.drop_column("catalog_products", "cost_price")
    op.drop_column("catalog_products", "tags")
    op.drop_column("catalog_products", "detail")
    op.drop_column("catalog_products", "short_desc")
    op.drop_column("catalog_products", "images")
    op.drop_column("catalog_products", "cover_image")
    op.drop_column("catalog_products", "category")
    op.drop_column("catalog_products", "sku_code")
