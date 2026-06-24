"""chat_subscriptions.short_name 群简称

Revision ID: 012
Revises: 011
"""

from alembic import op
import sqlalchemy as sa

revision = "012"
down_revision = "011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "chat_subscriptions",
        sa.Column("short_name", sa.String(64), server_default="", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("chat_subscriptions", "short_name")
