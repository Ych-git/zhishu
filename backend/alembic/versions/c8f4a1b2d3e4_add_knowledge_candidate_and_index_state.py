"""add knowledge candidate and vector index state

Revision ID: c8f4a1b2d3e4
Revises: 11da8c8c2ed8
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c8f4a1b2d3e4"
down_revision: Union[str, None] = "11da8c8c2ed8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if op.get_bind().info.get("zhishu_fresh_baseline"):
        return
    op.create_table(
        "outbox_event",
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("dedup_key", sa.String(200), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("published_at", sa.DateTime(), nullable=True),
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("dedup_key", name="uq_outbox_event_dedup_key"),
    )
    op.create_index("ix_outbox_event_event_type", "outbox_event", ["event_type"])
    op.create_index("ix_outbox_event_status", "outbox_event", ["status"])

    op.create_table(
        "knowledge_candidate",
        sa.Column("source_ticket_id", sa.String(36), nullable=False),
        sa.Column("proposal_type", sa.String(20), nullable=False),
        sa.Column("target_article_id", sa.String(36), nullable=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("tags", sa.JSON(), nullable=True),
        sa.Column("summary_payload", sa.JSON(), nullable=True),
        sa.Column("references", sa.JSON(), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("review_status", sa.String(20), nullable=False),
        sa.Column("reviewed_by", sa.String(36), nullable=True),
        sa.Column("review_note", sa.String(500), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(), nullable=True),
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["source_ticket_id"], ["service_ticket.id"]),
        sa.ForeignKeyConstraint(["target_article_id"], ["knowledge_article.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_ticket_id", name="uq_knowledge_candidate_ticket"),
    )
    op.create_index("ix_knowledge_candidate_source_ticket_id", "knowledge_candidate", ["source_ticket_id"])
    op.create_index("ix_knowledge_candidate_review_status", "knowledge_candidate", ["review_status"])

    op.add_column("knowledge_article", sa.Column("current_version", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("knowledge_article", sa.Column("indexed_version", sa.Integer(), nullable=True))
    op.add_column("knowledge_article", sa.Column("index_status", sa.String(20), nullable=False, server_default="pending"))
    op.add_column("knowledge_article", sa.Column("embedding_model", sa.String(100), nullable=True))
    op.add_column("knowledge_article", sa.Column("content_hash", sa.String(64), nullable=True))
    op.add_column("knowledge_article", sa.Column("index_error", sa.String(500), nullable=True))
    op.add_column("knowledge_article", sa.Column("published_at", sa.DateTime(), nullable=True))
    op.add_column("knowledge_article", sa.Column("archived_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    for column in ("archived_at", "published_at", "index_error", "content_hash", "embedding_model", "index_status", "indexed_version", "current_version"):
        op.drop_column("knowledge_article", column)
    op.drop_index("ix_knowledge_candidate_review_status", table_name="knowledge_candidate")
    op.drop_index("ix_knowledge_candidate_source_ticket_id", table_name="knowledge_candidate")
    op.drop_table("knowledge_candidate")
    op.drop_index("ix_outbox_event_status", table_name="outbox_event")
    op.drop_index("ix_outbox_event_event_type", table_name="outbox_event")
    op.drop_table("outbox_event")
