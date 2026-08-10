"""服务订单模型 + 支付记录 — PRD 6.1 节"""

from datetime import datetime

from sqlalchemy import String, Integer, BigInteger, DateTime, ForeignKey, Text, JSON, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel


class ServiceOrder(BaseModel):
    __tablename__ = "service_order"

    order_no: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, comment="订单号")
    ticket_id: Mapped[str] = mapped_column(String(36), ForeignKey("service_ticket.id"), nullable=False, comment="关联工单ID")
    quotation_id: Mapped[str] = mapped_column(String(36), ForeignKey("service_quotation.id"), nullable=False, unique=True, comment="关联报价单ID")
    parent_order_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("service_order.id"), comment="父订单ID(子订单)")
    customer_id: Mapped[str] = mapped_column(String(36), ForeignKey("sys_user.id"), nullable=False, comment="客户ID")

    # 金额（单位：分）
    total_amount: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="订单总金额(分)")
    pay_amount: Mapped[int | None] = mapped_column(BigInteger, comment="实付金额(分)")

    pay_channel: Mapped[str | None] = mapped_column(String(20), comment="支付渠道: wechat/alipay")
    status: Mapped[str] = mapped_column(String(20), default="pending", comment="状态")

    pay_time: Mapped[datetime | None] = mapped_column(DateTime, comment="支付完成时间")
    transaction_id: Mapped[str | None] = mapped_column(String(100), comment="第三方支付流水号")

    # 关系
    ticket = relationship("ServiceTicket", foreign_keys=[ticket_id])
    quotation = relationship("ServiceQuotation", foreign_keys=[quotation_id])
    customer = relationship("User", foreign_keys=[customer_id])
    payment_records: Mapped[list["PaymentRecord"]] = relationship("PaymentRecord", back_populates="order")

    __table_args__ = (
        Index("ix_order_ticket_id", "ticket_id"),
        Index("ix_order_customer_created", "customer_id", "created_at"),
    )


class PaymentRecord(BaseModel):
    __tablename__ = "payment_record"

    order_id: Mapped[str] = mapped_column(String(36), ForeignKey("service_order.id"), nullable=False, comment="关联订单ID")
    pay_no: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, comment="支付流水号")
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="支付金额(分)")
    channel: Mapped[str] = mapped_column(String(20), nullable=False, comment="支付渠道")
    trade_no: Mapped[str | None] = mapped_column(String(100), comment="第三方交易号")
    status: Mapped[str] = mapped_column(String(20), nullable=False, comment="状态: processing/success/fail")
    callback_data: Mapped[dict | None] = mapped_column(JSON, comment="支付回调原始数据")

    order: Mapped["ServiceOrder"] = relationship("ServiceOrder", back_populates="payment_records")
