"""order_lines parse_source / review_status / match_note

Revision ID: 007
Revises: 006
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "007"
down_revision: Union[str, None] = "006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "order_lines",
        sa.Column("parse_source", sa.String(16), server_default="rule", nullable=False),
    )
    op.add_column(
        "order_lines",
        sa.Column("review_status", sa.String(16), server_default="pending", nullable=False),
    )
    op.add_column("order_lines", sa.Column("match_note", sa.Text(), nullable=True))
    op.create_index("ix_order_lines_review_status", "order_lines", ["review_status"])
    op.create_index("ix_order_lines_parse_source", "order_lines", ["parse_source"])

    op.execute(
        sa.text(
            """
            UPDATE order_lines
            SET review_status = 'approved', parse_source = 'llm'
            WHERE deleted_at IS NULL AND needs_review = false
            """
        )
    )
    op.execute(
        sa.text(
            """
            UPDATE order_lines
            SET review_status = 'pending', parse_source = 'llm'
            WHERE deleted_at IS NULL AND needs_review = true
            """
        )
    )


def downgrade() -> None:
    op.drop_index("ix_order_lines_parse_source", table_name="order_lines")
    op.drop_index("ix_order_lines_review_status", table_name="order_lines")
    op.drop_column("order_lines", "match_note")
    op.drop_column("order_lines", "review_status")
    op.drop_column("order_lines", "parse_source")
