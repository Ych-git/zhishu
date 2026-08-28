"""harden outbox claims

Revision ID: d9e5f6a7b8c9
Revises: c8f4a1b2d3e4
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d9e5f6a7b8c9"
down_revision: Union[str, None] = "c8f4a1b2d3e4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if op.get_bind().info.get("zhishu_fresh_baseline"):
        return
    op.add_column("outbox_event", sa.Column("locked_until", sa.DateTime(), nullable=True))
    op.add_column("outbox_event", sa.Column("worker_id", sa.String(100), nullable=True))
    op.create_index("ix_outbox_event_locked_until", "outbox_event", ["locked_until"])


def downgrade() -> None:
    op.drop_index("ix_outbox_event_locked_until", table_name="outbox_event")
    op.drop_column("outbox_event", "worker_id")
    op.drop_column("outbox_event", "locked_until")
