"""服务报价单模型 — PRD 6.1 节"""

from datetime import datetime

from sqlalchemy import String, Integer, BigInteger, DateTime, ForeignKey, Text, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel


class ServiceQuotation(BaseModel):
    __tablename__ = "service_quotation"

    ticket_id: Mapped[str] = mapped_column(String(36), ForeignKey("service_ticket.id"), nullable=False, comment="关联工单ID")
    parent_quotation_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("service_quotation.id"), comment="父报价单ID(追加报价)")
    quotation_no: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, comment="报价单号")
    quotation_type: Mapped[str] = mapped_column(String(20), default="main", comment="类型: main/additional")

    # 金额（单位：分）
    service_fee: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0, comment="上门/基础服务费")
    repair_fee: Mapped[int] = mapped_column(BigInteger, default=0, comment="维修工时费")
    parts_fee: Mapped[int] = mapped_column(BigInteger, default=0, comment="配件费用")
    total_amount: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="报价总金额(分)")

    remark: Mapped[str | None] = mapped_column(String(500), comment="报价备注")
    creator_id: Mapped[str] = mapped_column(String(36), ForeignKey("sys_user.id"), nullable=False, comment="报价创建人ID")
    engineer_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("sys_user.id"), comment="指派工程师ID（管理员派单时填写）")

    is_locked: Mapped[int] = mapped_column(Integer, default=0, comment="是否锁定: 0否 1是")
    status: Mapped[str] = mapped_column(String(20), default="draft", comment="状态")
    expire_time: Mapped[datetime | None] = mapped_column(DateTime, comment="有效期(追加报价默认24h)")
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime, comment="客户确认时间")

    # 关系
    ticket = relationship("ServiceTicket", foreign_keys=[ticket_id])
    creator = relationship("User", foreign_keys=[creator_id])
    children: Mapped[list["ServiceQuotation"]] = relationship(
        "ServiceQuotation", backref="parent", remote_side="ServiceQuotation.id"
    )

    __table_args__ = (
        Index("ix_quotation_ticket_created", "ticket_id", "created_at"),
    )
