"""add auth_users.trial_ends_at + activate pending leaders

Revision ID: 006
Revises: 005
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "006"
down_revision: Union[str, None] = "005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "auth_users",
        sa.Column("trial_ends_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_auth_users_trial_ends_at", "auth_users", ["trial_ends_at"])
    # 存量待审核团长 → 直接激活并赠送 7 天试用
    op.execute(
        sa.text(
            """
            UPDATE auth_users
            SET status = 'active',
                trial_ends_at = now() + interval '7 days'
            WHERE status = 'pending' AND role IN ('leader', 'partner')
            """
        )
    )
    # 超管不限期
    op.execute(
        sa.text(
            """
            UPDATE auth_users
            SET trial_ends_at = NULL
            WHERE role = 'super_admin'
            """
        )
    )


def downgrade() -> None:
    op.drop_index("ix_auth_users_trial_ends_at", table_name="auth_users")
    op.drop_column("auth_users", "trial_ends_at")
