"""chat_subscriptions.catalog_auto_sync per-chat override

Revision ID: 016
Revises: 015
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "016"
down_revision: Union[str, None] = "015"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "chat_subscriptions",
        sa.Column("catalog_auto_sync", sa.Boolean(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("chat_subscriptions", "catalog_auto_sync")
