"""C端团购店铺、帮卖、订单扩展

Revision ID: 015
Revises: 014
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "015"
down_revision: Union[str, None] = "014"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "shop_storefronts",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("parent_user_id", sa.UUID(), nullable=True),
        sa.Column("share_code", sa.String(32), nullable=False),
        sa.Column("payment_enabled", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("shop_name", sa.String(128), server_default="", nullable=False),
        sa.Column("shop_avatar", sa.String(512), server_default="", nullable=False),
        sa.Column("status", sa.String(32), server_default="active", nullable=False),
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
        sa.ForeignKeyConstraint(["user_id"], ["auth_users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["parent_user_id"], ["auth_users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("share_code", name="uq_shop_storefronts_share_code"),
        sa.UniqueConstraint("user_id", name="uq_shop_storefronts_user_id"),
    )
    op.create_index("ix_shop_storefronts_user_id", "shop_storefronts", ["user_id"])

    op.create_table(
        "shop_resell_links",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("parent_user_id", sa.UUID(), nullable=False),
        sa.Column("child_user_id", sa.UUID(), nullable=False),
        sa.Column("source_catalog_id", sa.UUID(), nullable=False),
        sa.Column("child_catalog_id", sa.UUID(), nullable=False),
        sa.Column("source_listing_id", sa.UUID(), nullable=True),
        sa.Column("child_listing_id", sa.UUID(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["parent_user_id"], ["auth_users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["child_user_id"], ["auth_users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_catalog_id"], ["catalog_products.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["child_catalog_id"], ["catalog_products.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_listing_id"], ["catalog_listings.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["child_listing_id"], ["catalog_listings.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "child_user_id",
            "source_listing_id",
            name="uq_shop_resell_child_listing",
        ),
    )
    op.create_index("ix_shop_resell_parent", "shop_resell_links", ["parent_user_id"])
    op.create_index("ix_shop_resell_child", "shop_resell_links", ["child_user_id"])

    op.add_column(
        "catalog_products",
        sa.Column("detail_layout", postgresql.JSONB(), server_default="{}", nullable=False),
    )
    op.add_column(
        "catalog_products",
        sa.Column("source_catalog_id", sa.UUID(), nullable=True),
    )
    op.create_foreign_key(
        "fk_catalog_products_source",
        "catalog_products",
        "catalog_products",
        ["source_catalog_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.alter_column("order_lines", "chat_id", existing_type=sa.UUID(), nullable=True)
    op.add_column(
        "order_lines",
        sa.Column("seller_user_id", sa.UUID(), nullable=True),
    )
    op.add_column(
        "order_lines",
        sa.Column("buyer_phone", sa.String(32), server_default="", nullable=False),
    )
    op.add_column(
        "order_lines",
        sa.Column("order_source", sa.String(32), server_default="wechat_group", nullable=False),
    )
    op.add_column(
        "order_lines",
        sa.Column("payment_status", sa.String(32), server_default="none", nullable=False),
    )
    op.add_column(
        "order_lines",
        sa.Column("payment_trade_no", sa.String(64), server_default="", nullable=False),
    )
    op.create_foreign_key(
        "fk_order_lines_seller",
        "order_lines",
        "auth_users",
        ["seller_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_order_lines_seller_user_id", "order_lines", ["seller_user_id"])
    op.create_index("ix_order_lines_order_source", "order_lines", ["order_source"])


def downgrade() -> None:
    op.drop_index("ix_order_lines_order_source", table_name="order_lines")
    op.drop_index("ix_order_lines_seller_user_id", table_name="order_lines")
    op.drop_constraint("fk_order_lines_seller", "order_lines", type_="foreignkey")
    op.drop_column("order_lines", "payment_trade_no")
    op.drop_column("order_lines", "payment_status")
    op.drop_column("order_lines", "order_source")
    op.drop_column("order_lines", "buyer_phone")
    op.drop_column("order_lines", "seller_user_id")
    op.alter_column("order_lines", "chat_id", existing_type=sa.UUID(), nullable=False)

    op.drop_constraint("fk_catalog_products_source", "catalog_products", type_="foreignkey")
    op.drop_column("catalog_products", "source_catalog_id")
    op.drop_column("catalog_products", "detail_layout")

    op.drop_index("ix_shop_resell_child", table_name="shop_resell_links")
    op.drop_index("ix_shop_resell_parent", table_name="shop_resell_links")
    op.drop_table("shop_resell_links")

    op.drop_index("ix_shop_storefronts_user_id", table_name="shop_storefronts")
    op.drop_table("shop_storefronts")
