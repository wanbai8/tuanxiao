"""catalog_product_variants + order_lines.catalog_variant_id

Revision ID: 013
Revises: 012
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "013"
down_revision: Union[str, None] = "012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "catalog_product_variants",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("catalog_id", sa.UUID(), nullable=False),
        sa.Column("marker", sa.String(8), server_default="", nullable=False),
        sa.Column("variant_name", sa.String(128), nullable=False),
        sa.Column("spec", sa.String(256), server_default="", nullable=False),
        sa.Column("unit", sa.String(32), server_default="份", nullable=False),
        sa.Column("unit_price", sa.Numeric(12, 2), server_default="0", nullable=False),
        sa.Column("cost_price", sa.Numeric(12, 2), server_default="0", nullable=False),
        sa.Column("cover_image", sa.String(1024), server_default="", nullable=False),
        sa.Column("sku_code", sa.String(64), server_default="", nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("source", sa.String(32), server_default="manual", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["catalog_id"], ["catalog_products.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["auth_users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("catalog_id", "variant_name", name="uq_catalog_variants_catalog_name"),
    )
    op.create_index("ix_catalog_variants_user_id", "catalog_product_variants", ["user_id"])
    op.create_index("ix_catalog_variants_catalog_id", "catalog_product_variants", ["catalog_id"])
    op.create_index(
        "uq_catalog_variants_catalog_marker",
        "catalog_product_variants",
        ["catalog_id", "marker"],
        unique=True,
        postgresql_where=sa.text("marker != ''"),
    )

    op.add_column("catalog_aliases", sa.Column("catalog_variant_id", sa.UUID(), nullable=True))
    op.create_foreign_key(
        "fk_catalog_aliases_variant_id",
        "catalog_aliases",
        "catalog_product_variants",
        ["catalog_variant_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_catalog_aliases_variant_id", "catalog_aliases", ["catalog_variant_id"])

    op.add_column("order_lines", sa.Column("catalog_variant_id", sa.UUID(), nullable=True))
    op.create_foreign_key(
        "fk_order_lines_catalog_variant_id",
        "order_lines",
        "catalog_product_variants",
        ["catalog_variant_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_order_lines_catalog_variant_id", "order_lines", ["catalog_variant_id"])


def downgrade() -> None:
    op.drop_index("ix_order_lines_catalog_variant_id", table_name="order_lines")
    op.drop_constraint("fk_order_lines_catalog_variant_id", "order_lines", type_="foreignkey")
    op.drop_column("order_lines", "catalog_variant_id")

    op.drop_index("ix_catalog_aliases_variant_id", table_name="catalog_aliases")
    op.drop_constraint("fk_catalog_aliases_variant_id", "catalog_aliases", type_="foreignkey")
    op.drop_column("catalog_aliases", "catalog_variant_id")

    op.drop_index("uq_catalog_variants_catalog_marker", table_name="catalog_product_variants")
    op.drop_index("ix_catalog_variants_catalog_id", table_name="catalog_product_variants")
    op.drop_index("ix_catalog_variants_user_id", table_name="catalog_product_variants")
    op.drop_table("catalog_product_variants")
