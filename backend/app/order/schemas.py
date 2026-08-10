"""订单/支付 Schemas"""

from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


# ============================================================
# 订单
# ============================================================
class OrderCreateRequest(BaseModel):
    quotation_id: str


class OrderBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    order_no: str
    ticket_id: str
    total_amount: int
    pay_amount: int | None
    pay_channel: str | None
    status: str
    customer_id: str
    customer_name: str | None = None
    ticket_title: str | None = None
    quotation_type: str | None = None
    parent_order_id: str | None
    created_at: datetime
    pay_time: datetime | None


class OrderDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    order_no: str
    ticket_id: str
    quotation_id: str
    parent_order_id: str | None
    customer_id: str
    total_amount: int
    pay_amount: int | None
    pay_channel: str | None
    status: str
    transaction_id: str | None
    pay_time: datetime | None
    created_at: datetime


# ============================================================
# 支付
# ============================================================
class PaymentCreateRequest(BaseModel):
    channel: str = Field(..., pattern="^(wechat|alipay)$")


class PaymentCallbackRequest(BaseModel):
    out_trade_no: str | None = None
    pay_no: str | None = None
    amount: int | None = None
    transaction_id: str | None = None
    trade_no: str | None = None
    total_fee: int | None = None
