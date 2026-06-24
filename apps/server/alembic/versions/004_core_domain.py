"""core business schema: chats, messages, orders, stats, broadcasts

Revision ID: 004
Revises: 003
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "004"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "chats",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=512), nullable=False),
        sa.Column("external_key", sa.String(length=256), nullable=True),
        sa.Column("last_message_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_message_preview", sa.Text(), server_default="", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index("ix_chats_name", "chats", ["name"])
    op.create_index("ix_chats_external_key", "chats", ["external_key"])

    op.create_table(
        "chat_subscriptions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chat_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("backfill_days", sa.Integer(), server_default="7", nullable=False),
        sa.Column("subscribed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["chat_id"], ["chats.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "chat_id", name="uq_chat_subscriptions_user_chat"),
    )
    op.create_index("ix_chat_subscriptions_user_id", "chat_subscriptions", ["user_id"])
    op.create_index("ix_chat_subscriptions_chat_id", "chat_subscriptions", ["chat_id"])
    op.create_index(
        "ix_chat_subscriptions_enabled",
        "chat_subscriptions",
        ["enabled"],
        postgresql_where=sa.text("enabled = true"),
    )

    op.create_table(
        "messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chat_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("external_msg_id", sa.String(length=128), nullable=False),
        sa.Column("sender_nickname", sa.String(length=128), server_default="", nullable=False),
        sa.Column("sender_external_id", sa.String(length=128), nullable=True),
        sa.Column("msg_type", sa.String(length=32), server_default="text", nullable=False),
        sa.Column("content", sa.Text(), server_default="", nullable=False),
        sa.Column("raw_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("parse_status", sa.String(length=32), server_default="pending", nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["chat_id"], ["chats.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("chat_id", "external_msg_id", name="uq_messages_chat_external"),
    )
    op.create_index("ix_messages_chat_id", "messages", ["chat_id"])
    op.create_index("ix_messages_chat_sent_at", "messages", ["chat_id", "sent_at"])
    op.create_index("ix_messages_parse_status", "messages", ["parse_status"])

    op.create_table(
        "sync_cursors",
        sa.Column("chat_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("cursor_value", sa.String(length=256), server_default="", nullable=False),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["chat_id"], ["chats.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("chat_id"),
    )

    op.create_table(
        "campaigns",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chat_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_message_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(length=256), server_default="", nullable=False),
        sa.Column("announcement", sa.Text(), server_default="", nullable=False),
        sa.Column("status", sa.String(length=32), server_default="active", nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["chat_id"], ["chats.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_message_id"], ["messages.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_campaigns_chat_id", "campaigns", ["chat_id"])
    op.create_index("ix_campaigns_status", "campaigns", ["status"])

    op.create_table(
        "products",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("campaign_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=256), nullable=False),
        sa.Column("spec", sa.String(length=128), server_default="", nullable=False),
        sa.Column("unit_price", sa.Numeric(12, 2), server_default="0", nullable=False),
        sa.Column("unit", sa.String(length=32), server_default="份", nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_products_campaign_id", "products", ["campaign_id"])

    op.create_table(
        "order_lines",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chat_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("campaign_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("message_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("buyer_nickname", sa.String(length=128), server_default="", nullable=False),
        sa.Column("product_name", sa.String(length=256), nullable=False),
        sa.Column("spec", sa.String(length=128), server_default="", nullable=False),
        sa.Column("unit_price", sa.Numeric(12, 2), server_default="0", nullable=False),
        sa.Column("quantity", sa.Integer(), server_default="1", nullable=False),
        sa.Column("unit", sa.String(length=32), server_default="份", nullable=False),
        sa.Column("amount_est", sa.Numeric(12, 2), server_default="0", nullable=False),
        sa.Column("raw_text", sa.Text(), server_default="", nullable=False),
        sa.Column("confidence", sa.String(length=16), server_default="high", nullable=False),
        sa.Column("needs_review", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("is_manual", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("delete_reason", sa.Text(), nullable=True),
        sa.Column("message_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["chat_id"], ["chats.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["deleted_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["message_id"], ["messages.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_order_lines_chat_id", "order_lines", ["chat_id"])
    op.create_index("ix_order_lines_chat_message_at", "order_lines", ["chat_id", "message_at"])
    op.create_index("ix_order_lines_campaign_id", "order_lines", ["campaign_id"])
    op.create_index("ix_order_lines_confidence", "order_lines", ["confidence"])
    op.create_index("ix_order_lines_needs_review", "order_lines", ["needs_review"])
    op.create_index("ix_order_lines_deleted_at", "order_lines", ["deleted_at"])
    op.create_index(
        "ix_order_lines_active_chat_time",
        "order_lines",
        ["chat_id", "message_at"],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    op.create_table(
        "order_line_audits",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("order_line_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("before_after", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["order_line_id"], ["order_lines.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_order_line_audits_order_line_id", "order_line_audits", ["order_line_id"])

    op.create_table(
        "stat_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chat_ids", postgresql.ARRAY(postgresql.UUID(as_uuid=True)), nullable=False),
        sa.Column("date_from", sa.Date(), nullable=False),
        sa.Column("date_to", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="fresh", nullable=False),
        sa.Column("summary_json", postgresql.JSONB(astext_type=sa.Text()), server_default="{}", nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_stat_snapshots_user_id", "stat_snapshots", ["user_id"])
    op.create_index(
        "ix_stat_snapshots_user_range",
        "stat_snapshots",
        ["user_id", "date_from", "date_to"],
    )
    op.create_index("ix_stat_snapshots_status", "stat_snapshots", ["status"])

    op.create_table(
        "broadcast_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("msg_type", sa.String(length=16), server_default="text", nullable=False),
        sa.Column("content", sa.Text(), server_default="", nullable=False),
        sa.Column("image_url", sa.String(length=1024), nullable=True),
        sa.Column("status", sa.String(length=32), server_default="pending", nullable=False),
        sa.Column("chat_ids", postgresql.JSONB(astext_type=sa.Text()), server_default="[]", nullable=False),
        sa.Column("results", postgresql.JSONB(astext_type=sa.Text()), server_default="[]", nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_broadcast_jobs_user_id", "broadcast_jobs", ["user_id"])
    op.create_index("ix_broadcast_jobs_status", "broadcast_jobs", ["status"])
    op.create_index("ix_broadcast_jobs_created_at", "broadcast_jobs", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_broadcast_jobs_created_at", table_name="broadcast_jobs")
    op.drop_index("ix_broadcast_jobs_status", table_name="broadcast_jobs")
    op.drop_index("ix_broadcast_jobs_user_id", table_name="broadcast_jobs")
    op.drop_table("broadcast_jobs")

    op.drop_index("ix_stat_snapshots_status", table_name="stat_snapshots")
    op.drop_index("ix_stat_snapshots_user_range", table_name="stat_snapshots")
    op.drop_index("ix_stat_snapshots_user_id", table_name="stat_snapshots")
    op.drop_table("stat_snapshots")

    op.drop_index("ix_order_line_audits_order_line_id", table_name="order_line_audits")
    op.drop_table("order_line_audits")

    op.drop_index("ix_order_lines_active_chat_time", table_name="order_lines")
    op.drop_index("ix_order_lines_deleted_at", table_name="order_lines")
    op.drop_index("ix_order_lines_needs_review", table_name="order_lines")
    op.drop_index("ix_order_lines_confidence", table_name="order_lines")
    op.drop_index("ix_order_lines_campaign_id", table_name="order_lines")
    op.drop_index("ix_order_lines_chat_message_at", table_name="order_lines")
    op.drop_index("ix_order_lines_chat_id", table_name="order_lines")
    op.drop_table("order_lines")

    op.drop_index("ix_products_campaign_id", table_name="products")
    op.drop_table("products")

    op.drop_index("ix_campaigns_status", table_name="campaigns")
    op.drop_index("ix_campaigns_chat_id", table_name="campaigns")
    op.drop_table("campaigns")

    op.drop_table("sync_cursors")

    op.drop_index("ix_messages_parse_status", table_name="messages")
    op.drop_index("ix_messages_chat_sent_at", table_name="messages")
    op.drop_index("ix_messages_chat_id", table_name="messages")
    op.drop_table("messages")

    op.drop_index("ix_chat_subscriptions_enabled", table_name="chat_subscriptions")
    op.drop_index("ix_chat_subscriptions_chat_id", table_name="chat_subscriptions")
    op.drop_index("ix_chat_subscriptions_user_id", table_name="chat_subscriptions")
    op.drop_table("chat_subscriptions")

    op.drop_index("ix_chats_external_key", table_name="chats")
    op.drop_index("ix_chats_name", table_name="chats")
    op.drop_table("chats")
