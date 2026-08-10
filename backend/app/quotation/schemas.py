"""报价模块 Pydantic Schemas"""

from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class QuotationCreateRequest(BaseModel):
    ticket_id: str
    dispatch_id: str | None = Field(None, description="竞价记录ID（竞价模式下来自工程师竞价工单）")
    service_fee: int = Field(0, ge=0, description="上门/基础服务费(分)")
    repair_fee: int = Field(0, ge=0, description="维修工时费(分)")
    parts_fee: int = Field(0, ge=0, description="配件费用(分)")
    remark: str | None = Field(None, max_length=500)


class AdditionalQuotationRequest(BaseModel):
    ticket_id: str
    parent_quotation_id: str
    service_fee: int = Field(0, ge=0)
    repair_fee: int = Field(0, ge=0)
    parts_fee: int = Field(0, ge=0)
    remark: str | None = Field(None, max_length=500)


class QuotationModifyRequest(BaseModel):
    service_fee: int | None = Field(None, ge=0)
    repair_fee: int | None = Field(None, ge=0)
    parts_fee: int | None = Field(None, ge=0)
    remark: str | None = Field(None, max_length=500)


class QuotationBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    quotation_no: str
    quotation_type: str
    ticket_id: str
    total_amount: int
    status: str
    is_locked: int
    creator_id: str
    engineer_id: str | None = None
    expire_time: datetime | None
    confirmed_at: datetime | None
    created_at: datetime


class QuotationDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    quotation_no: str
    quotation_type: str
    ticket_id: str
    parent_quotation_id: str | None
    service_fee: int
    repair_fee: int
    parts_fee: int
    total_amount: int
    remark: str | None
    status: str
    is_locked: int
    creator_id: str
    engineer_id: str | None = None
    expire_time: datetime | None
    confirmed_at: datetime | None
    created_at: datetime
