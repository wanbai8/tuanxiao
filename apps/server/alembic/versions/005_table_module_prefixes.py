"""rename tables with module prefixes

Revision ID: 005
Revises: 004
"""

from typing import Sequence, Union

from alembic import op

revision: str = "005"
down_revision: Union[str, None] = "004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# (old_name, new_name) — order does not matter for PostgreSQL RENAME
_RENAMES: list[tuple[str, str]] = [
    ("system_settings", "sys_settings"),
    ("users", "auth_users"),
    ("admin_accounts", "auth_admin_accounts"),
    ("chats", "chat_groups"),
    ("messages", "msg_messages"),
    ("sync_cursors", "msg_sync_cursors"),
    ("campaigns", "camp_campaigns"),
    ("products", "camp_products"),
    ("order_line_audits", "order_audits"),
    ("broadcast_jobs", "bc_jobs"),
]


def upgrade() -> None:
    for old, new in _RENAMES:
        op.rename_table(old, new)


def downgrade() -> None:
    for old, new in reversed(_RENAMES):
        op.rename_table(new, old)
