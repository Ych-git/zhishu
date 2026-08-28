"""add celery task execution

Revision ID: e2f3a4b5c6d7
Revises: d9e5f6a7b8c9
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e2f3a4b5c6d7"
down_revision: Union[str, None] = "d9e5f6a7b8c9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "celery_task_execution",
        sa.Column("task_id", sa.String(50), nullable=False),
        sa.Column("task_name", sa.String(150), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("task_args", sa.JSON(), nullable=True),
        sa.Column("task_kwargs", sa.JSON(), nullable=True),
        sa.Column("result", sa.JSON(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("retries", sa.Integer(), nullable=False),
        sa.Column("outbox_event_id", sa.String(36), nullable=True),
        sa.Column("retried_task_id", sa.String(50), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["outbox_event_id"], ["outbox_event.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("task_id", name="uq_celery_task_execution_task_id"),
    )
    op.create_index(
        "ix_celery_task_execution_task_id", "celery_task_execution", ["task_id"]
    )
    op.create_index(
        "ix_celery_task_execution_task_name", "celery_task_execution", ["task_name"]
    )
    op.create_index(
        "ix_celery_task_execution_status", "celery_task_execution", ["status"]
    )
    op.create_index(
        "ix_celery_task_execution_outbox_event_id",
        "celery_task_execution",
        ["outbox_event_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_celery_task_execution_outbox_event_id",
        table_name="celery_task_execution",
    )
    op.drop_index("ix_celery_task_execution_status", table_name="celery_task_execution")
    op.drop_index("ix_celery_task_execution_task_name", table_name="celery_task_execution")
    op.drop_index("ix_celery_task_execution_task_id", table_name="celery_task_execution")
    op.drop_table("celery_task_execution")
