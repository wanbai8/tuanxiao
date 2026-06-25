"""catalog auto sync toggle + sync logs

Revision ID: 014
Revises: 013
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "014"
down_revision: Union[str, None] = "013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "auth_users",
        sa.Column("catalog_auto_sync", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column(
        "auth_users",
        sa.Column("catalog_auto_sync_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "catalog_sync_logs",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("message_id", sa.UUID(), nullable=True),
        sa.Column("chat_id", sa.UUID(), nullable=True),
        sa.Column("catalog_id", sa.UUID(), nullable=True),
        sa.Column("listing_id", sa.UUID(), nullable=True),
        sa.Column("action", sa.String(32), server_default="skipped", nullable=False),
        sa.Column("changed_fields", postgresql.JSONB(), server_default="[]", nullable=False),
        sa.Column("error", sa.Text(), server_default="", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["auth_users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["message_id"], ["msg_messages.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["chat_id"], ["chat_groups.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["catalog_id"], ["catalog_products.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["listing_id"], ["catalog_listings.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_catalog_sync_logs_user_id", "catalog_sync_logs", ["user_id"])
    op.create_index("ix_catalog_sync_logs_created_at", "catalog_sync_logs", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_catalog_sync_logs_created_at", table_name="catalog_sync_logs")
    op.drop_index("ix_catalog_sync_logs_user_id", table_name="catalog_sync_logs")
    op.drop_table("catalog_sync_logs")
    op.drop_column("auth_users", "catalog_auto_sync_at")
    op.drop_column("auth_users", "catalog_auto_sync")
