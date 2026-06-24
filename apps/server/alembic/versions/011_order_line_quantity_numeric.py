"""order_lines.quantity 支持 0.5 公斤等小数量

Revision ID: 011
Revises: 010
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "011"
down_revision: Union[str, None] = "010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "order_lines",
        "quantity",
        existing_type=sa.Integer(),
        type_=sa.Numeric(12, 3),
        postgresql_using="quantity::numeric",
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "order_lines",
        "quantity",
        existing_type=sa.Numeric(12, 3),
        type_=sa.Integer(),
        postgresql_using="round(quantity)::integer",
        existing_nullable=False,
    )
