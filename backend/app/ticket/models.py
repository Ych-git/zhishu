"""工单核心模型 — PRD 6.1 节"""

from sqlalchemy import String, Integer, DateTime, ForeignKey, Text, JSON, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel


class ServiceTicket(BaseModel):
    __tablename__ = "service_ticket"

    title: Mapped[str] = mapped_column(String(200), nullable=False, comment="工单标题")
    description: Mapped[str] = mapped_column(Text, nullable=False, comment="故障描述")
    category: Mapped[str | None] = mapped_column(String(50), comment="故障分类")
    priority: Mapped[str] = mapped_column(String(10), default="P3", comment="优先级: P1/P2/P3")
    status: Mapped[str] = mapped_column(String(30), default="pending", comment="状态")
    is_locked: Mapped[int] = mapped_column(Integer, default=0, comment="是否锁定: 0否 1是")
    creator_id: Mapped[str] = mapped_column(String(36), ForeignKey("sys_user.id"), comment="提交人ID")
    assignee_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("sys_user.id"), comment="指派工程师ID")
    quotation_id: Mapped[str | None] = mapped_column(String(36), comment="关联主报价单ID")
    order_id: Mapped[str | None] = mapped_column(String(36), comment="关联主订单ID")
    ai_analysis: Mapped[dict | None] = mapped_column(JSON, comment="AI故障分析结果")
    ai_dispatch: Mapped[dict | None] = mapped_column(JSON, comment="AI派单推荐结果")
    ai_summary: Mapped[dict | None] = mapped_column(JSON, comment="AI工单总结结果")
    report_content: Mapped[str | None] = mapped_column(Text, comment="处理报告内容")
    report_status: Mapped[str] = mapped_column(String(20), default="draft", comment="报告状态: draft草稿/submitted已提交")
    accept_time: Mapped[DateTime | None] = mapped_column(DateTime, comment="受理时间")
    resolve_time: Mapped[DateTime | None] = mapped_column(DateTime, comment="解决时间")
    close_time: Mapped[DateTime | None] = mapped_column(DateTime, comment="关闭时间")

    # 关系
    creator = relationship("User", foreign_keys=[creator_id])
    assignee = relationship("User", foreign_keys=[assignee_id])
    logs: Mapped[list["TicketLog"]] = relationship("TicketLog", back_populates="ticket", order_by="TicketLog.created_at")
    comments: Mapped[list["TicketComment"]] = relationship("TicketComment", back_populates="ticket", order_by="TicketComment.created_at")

    __table_args__ = (
        Index("ix_ticket_creator_created", "creator_id", "created_at"),
        Index("ix_ticket_assignee_status_created", "assignee_id", "status", "created_at"),
        Index("ix_ticket_status", "status"),
    )


class TicketLog(BaseModel):
    __tablename__ = "ticket_log"

    ticket_id: Mapped[str] = mapped_column(String(36), ForeignKey("service_ticket.id"), nullable=False, comment="工单ID")
    operator_id: Mapped[str] = mapped_column(String(36), nullable=False, comment="操作人ID（含系统操作'system'）")
    action: Mapped[str] = mapped_column(String(50), nullable=False, comment="操作类型")
    content: Mapped[str | None] = mapped_column(Text, comment="操作内容/处理说明")
    attachments: Mapped[list | None] = mapped_column(JSON, comment="附件OSS链接数组")

    ticket: Mapped["ServiceTicket"] = relationship("ServiceTicket", back_populates="logs")

    __table_args__ = (
        Index("ix_ticket_log_ticket_id", "ticket_id"),
    )


class TicketComment(BaseModel):
    __tablename__ = "ticket_comment"

    ticket_id: Mapped[str] = mapped_column(String(36), ForeignKey("service_ticket.id"), nullable=False, comment="工单ID")
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("sys_user.id"), nullable=False, comment="评论人ID")
    content: Mapped[str] = mapped_column(Text, nullable=False, comment="评论内容")

    ticket: Mapped["ServiceTicket"] = relationship("ServiceTicket", back_populates="comments")
    user = relationship("User", foreign_keys=[user_id])

    __table_args__ = (
        Index("ix_ticket_comment_ticket_id", "ticket_id"),
    )


class TicketRating(BaseModel):
    __tablename__ = "ticket_rating"

    ticket_id: Mapped[str] = mapped_column(String(36), ForeignKey("service_ticket.id"), unique=True, nullable=False, comment="工单ID")
    score: Mapped[int] = mapped_column(Integer, nullable=False, comment="评分: 1-5")
    comment: Mapped[str | None] = mapped_column(String(500), comment="评价内容")


class TicketDispatch(BaseModel):
    """工单派发记录 — 多方报价模式下派发给工程师的报价任务"""
    __tablename__ = "ticket_dispatch"

    ticket_id: Mapped[str] = mapped_column(String(36), ForeignKey("service_ticket.id"), nullable=False, comment="工单ID")
    engineer_id: Mapped[str] = mapped_column(String(36), ForeignKey("sys_user.id"), nullable=False, comment="工程师ID")
    quotation_id: Mapped[str | None] = mapped_column(String(36), comment="关联报价单ID（工程师报价后回填）")
    status: Mapped[str] = mapped_column(String(20), default="pending", comment="pending待报价/quoted已报价/accepted已选中/rejected未选中/timeout超时/cancelled已取消")
    expire_time: Mapped[DateTime | None] = mapped_column(DateTime, comment="报价截止时间，按优先级设定")

    ticket = relationship("ServiceTicket", foreign_keys=[ticket_id])
    engineer = relationship("User", foreign_keys=[engineer_id])

    __table_args__ = (
        UniqueConstraint("ticket_id", "engineer_id", name="uq_ticket_dispatch_engineer"),
    )


class AuditLog(BaseModel):
    __tablename__ = "audit_log"

    operator_id: Mapped[str] = mapped_column(String(36), nullable=False, comment="操作人ID（含系统操作'system'）")
    action: Mapped[str] = mapped_column(String(50), nullable=False, comment="操作类型")
    target_type: Mapped[str] = mapped_column(String(30), nullable=False, comment="目标类型")
    target_id: Mapped[str | None] = mapped_column(String(36), comment="目标ID")
    detail: Mapped[dict | None] = mapped_column(JSON, comment="操作详情(变更前后对比)")
    ip: Mapped[str | None] = mapped_column(String(45), comment="操作IP")
