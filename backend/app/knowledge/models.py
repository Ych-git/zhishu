"""知识库模型 — MySQL 是内容事实源，向量索引是可重建派生数据。"""

from datetime import datetime

from sqlalchemy import DateTime, String, Integer, ForeignKey, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel


class KnowledgeCategory(BaseModel):
    __tablename__ = "knowledge_category"

    name: Mapped[str] = mapped_column(String(100), nullable=False, comment="分类名称")
    parent_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("knowledge_category.id"), comment="父分类ID")
    sort: Mapped[int] = mapped_column(Integer, default=0, comment="排序")
    status: Mapped[int] = mapped_column(Integer, default=1, comment="状态: 1正常 0禁用")


class KnowledgeArticle(BaseModel):
    __tablename__ = "knowledge_article"

    title: Mapped[str] = mapped_column(String(200), nullable=False, comment="标题")
    category_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("knowledge_category.id"), comment="分类ID")
    content: Mapped[str] = mapped_column(Text, nullable=False, comment="正文内容")
    tags: Mapped[list | None] = mapped_column(JSON, comment="标签数组")
    source_ticket_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("service_ticket.id"), comment="来源工单ID")
    author_id: Mapped[str] = mapped_column(String(36), ForeignKey("sys_user.id"), nullable=False, comment="作者ID")
    status: Mapped[int] = mapped_column(Integer, default=0, comment="0草稿 1已发布")
    view_count: Mapped[int] = mapped_column(Integer, default=0, comment="浏览量")
    current_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    indexed_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    index_status: Mapped[str] = mapped_column(
        String(20), default="pending", nullable=False,
        comment="pending/indexing/indexed/failed/stale",
    )
    embedding_model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    index_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    category = relationship("KnowledgeCategory", foreign_keys=[category_id])
    author = relationship("User", foreign_keys=[author_id])
