"""知识库 Pydantic Schemas"""

from datetime import datetime
from pydantic import BaseModel, ConfigDict


class KnowledgeCategoryBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    parent_id: str | None
    sort: int
    status: int
    created_at: datetime


class KnowledgeArticleBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    title: str
    category_id: str | None
    tags: list | None
    author_id: str
    status: int
    view_count: int
    created_at: datetime
    updated_at: datetime | None
    current_version: int = 1
    index_status: str = "pending"


class KnowledgeArticleDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    title: str
    category_id: str | None
    content: str
    tags: list | None
    source_ticket_id: str | None
    author_id: str
    status: int
    view_count: int
    created_at: datetime
    updated_at: datetime | None
    current_version: int = 1
    indexed_version: int | None = None
    index_status: str = "pending"
    embedding_model: str | None = None
    index_error: str | None = None


class KnowledgeCandidateDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    source_ticket_id: str
    proposal_type: str
    target_article_id: str | None
    title: str
    content: str
    tags: list | None
    references: list | None
    confidence: float
    review_status: str
    review_note: str | None
    reviewed_by: str | None
    reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime | None


class CandidateApproveRequest(BaseModel):
    proposal_type: str | None = None
    target_article_id: str | None = None
    title: str | None = None
    content: str | None = None
    category_id: str | None = None
    tags: list[str] | None = None
    review_note: str | None = None


class CandidateRejectRequest(BaseModel):
    review_note: str
