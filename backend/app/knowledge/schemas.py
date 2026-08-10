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
