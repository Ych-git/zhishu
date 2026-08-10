"""工单模块 Pydantic Schemas"""

from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


# ============================================================
# 请求
# ============================================================
class TicketCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field(..., min_length=1, max_length=5000)
    category: str | None = None


class TicketProcessRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=5000)
    attachments: list[str] | None = None


class TicketSubmitRequest(BaseModel):
    summary: str = Field(..., min_length=1, max_length=5000)


class TicketConfirmRequest(BaseModel):
    score: int = Field(..., ge=1, le=5)
    comment: str | None = Field(None, max_length=500)


class TicketDispatchRequest(BaseModel):
    engineer_id: str = Field(..., min_length=1)
    service_fee: int = Field(0, ge=0, description="上门/基础服务费(分)")
    repair_fee: int = Field(0, ge=0, description="维修工时费(分)")
    parts_fee: int = Field(0, ge=0, description="配件费用(分)")
    remark: str | None = Field(None, max_length=500, description="报价备注")


class TicketCloseRequest(BaseModel):
    reason: str = Field(..., min_length=1, max_length=500)


class CommentCreateRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=2000)


# ============================================================
# 响应
# ============================================================
class TicketBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    title: str
    category: str | None
    priority: str
    status: str
    creator_id: str
    assignee_id: str | None
    creator_name: str | None = None
    assignee_name: str | None = None
    is_locked: int
    created_at: datetime
    accept_time: datetime | None
    close_time: datetime | None


class TicketLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    ticket_id: str
    operator_id: str
    action: str
    content: str | None
    attachments: list | None
    created_at: datetime


class TicketCommentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    ticket_id: str
    user_id: str
    content: str
    created_at: datetime


class TicketRatingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    ticket_id: str
    score: int
    comment: str | None
    created_at: datetime


class TicketDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    title: str
    description: str
    category: str | None
    priority: str
    status: str
    is_locked: int
    creator_id: str
    assignee_id: str | None
    quotation_id: str | None
    order_id: str | None
    ai_analysis: dict | None
    ai_dispatch: dict | None
    ai_summary: dict | None = None
    report_content: str | None = None
    report_status: str = "draft"
    created_at: datetime
    accept_time: datetime | None
    resolve_time: datetime | None
    close_time: datetime | None
