"""AI 生成的知识候选：审核通过前不属于正式知识，也不得进入向量索引。"""

from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class KnowledgeCandidate(BaseModel):
    __tablename__ = "knowledge_candidate"
    __table_args__ = (
        UniqueConstraint("source_ticket_id", name="uq_knowledge_candidate_ticket"),
    )

    source_ticket_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("service_ticket.id"), nullable=False, index=True
    )
    proposal_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default="review", comment="create/merge/skip/review"
    )
    target_article_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("knowledge_article.id"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    tags: Mapped[list | None] = mapped_column(JSON, nullable=True)
    summary_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    references: Mapped[list | None] = mapped_column(JSON, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    review_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending", index=True,
        comment="pending/approved/rejected"
    )
    reviewed_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    review_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
