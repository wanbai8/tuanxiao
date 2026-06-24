"""product catalog + aliases

Revision ID: 008
Revises: 007
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "008"
down_revision: Union[str, None] = "007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "catalog_products",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("canonical_name", sa.String(256), nullable=False),
        sa.Column("spec", sa.String(128), server_default="", nullable=False),
        sa.Column("unit", sa.String(32), server_default="份", nullable=False),
        sa.Column("unit_price", sa.Numeric(12, 2), server_default="0", nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["auth_users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_catalog_products_user_id", "catalog_products", ["user_id"])

    op.create_table(
        "catalog_aliases",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("catalog_id", sa.UUID(), nullable=False),
        sa.Column("alias", sa.String(256), nullable=False),
        sa.Column("source", sa.String(32), server_default="manual", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["catalog_id"], ["catalog_products.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["auth_users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "alias", name="uq_catalog_aliases_user_alias"),
    )
    op.create_index("ix_catalog_aliases_user_id", "catalog_aliases", ["user_id"])
    op.create_index("ix_catalog_aliases_catalog_id", "catalog_aliases", ["catalog_id"])

    op.add_column("order_lines", sa.Column("catalog_id", sa.UUID(), nullable=True))
    op.create_foreign_key(
        "fk_order_lines_catalog_id",
        "order_lines",
        "catalog_products",
        ["catalog_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_order_lines_catalog_id", "order_lines", ["catalog_id"])

    op.add_column("camp_products", sa.Column("catalog_id", sa.UUID(), nullable=True))
    op.create_foreign_key(
        "fk_camp_products_catalog_id",
        "camp_products",
        "catalog_products",
        ["catalog_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_camp_products_catalog_id", "camp_products", type_="foreignkey")
    op.drop_column("camp_products", "catalog_id")
    op.drop_index("ix_order_lines_catalog_id", table_name="order_lines")
    op.drop_constraint("fk_order_lines_catalog_id", "order_lines", type_="foreignkey")
    op.drop_column("order_lines", "catalog_id")
    op.drop_index("ix_catalog_aliases_catalog_id", table_name="catalog_aliases")
    op.drop_index("ix_catalog_aliases_user_id", table_name="catalog_aliases")
    op.drop_table("catalog_aliases")
    op.drop_index("ix_catalog_products_user_id", table_name="catalog_products")
    op.drop_table("catalog_products")
