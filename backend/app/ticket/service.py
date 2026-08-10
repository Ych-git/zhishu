"""工单核心业务逻辑"""

import uuid
from datetime import datetime

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import TicketPriority, TicketStatus as TS
from app.ticket.models import ServiceTicket, TicketLog, TicketComment, TicketRating
from app.ticket.repository import (
    TicketRepository, TicketLogRepository, TicketCommentRepository, TicketRatingRepository,
)
from app.ticket.state_machine import check_transition, is_terminal
from app.exception import (
    StateTransitionException, NotFoundException, ForbiddenException, OperationLockedException, BusinessException,
)
from app.shared.audit import write_audit
from app.user.models import User


# ============================================================
# 系统操作者 — MQ 消费者 / 定时任务等自动触发的操作使用此身份
# ============================================================
class SystemOperator:
    """系统自动操作的身份标识，role="system" 可触发 TRANSITION_ROLES 中标记为 system 的跳转"""
    id = "system"
    real_name = "系统"
    role = "system"

    def __init__(self, action: str = "system"):
        self.action = action


class TicketService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.ticket_repo = TicketRepository(db)
        self.log_repo = TicketLogRepository(db)
        self.rating_repo = TicketRatingRepository(db)

    async def _ensure_engineer_can_view(self, ticket: ServiceTicket, engineer: User) -> None:
        if ticket.assignee_id == engineer.id:
            return

        from app.ticket.models import TicketDispatch

        stmt = select(TicketDispatch.id).where(
            TicketDispatch.ticket_id == ticket.id,
            TicketDispatch.engineer_id == engineer.id,
        )
        r = await self.db.execute(stmt)
        if r.scalar_one_or_none():
            return

        raise ForbiddenException("only assigned engineer can view this ticket")

    def _ensure_assigned_engineer(self, ticket: ServiceTicket, engineer: User) -> None:
        if ticket.assignee_id != engineer.id:
            raise ForbiddenException("only assigned engineer can process this ticket")

    # ================================================================
    # 创建工单
    # ================================================================
    async def create_ticket(self, creator: User, title: str, description: str, category: str | None = None) -> ServiceTicket:
        ticket = ServiceTicket(
            title=title, description=description, category=category,
            priority=TicketPriority.P3.value, status=TS.PENDING.value, creator_id=creator.id,
        )
        ticket = await self.ticket_repo.create(ticket)

        # 记录创建日志
        await self.log_repo.create(TicketLog(
            ticket_id=ticket.id, operator_id=creator.id,
            action="create", content=f"客户 {creator.real_name} 提交了工单",
        ))

        # 审计
        await write_audit(self.db, creator.id, "创建工单", "ticket", ticket.id,
                          detail={"title": title, "status": "pending"})

        # 外部事件必须在调用方提交事务后发布，避免消费者读到未提交数据。
        return ticket

    async def publish_ticket_created(self, ticket: ServiceTicket, title: str, description: str) -> None:
        from app.shared.es_sync import publish_sync
        es_data = {
            "title": ticket.title, "description": ticket.description,
            "category": ticket.category, "priority": ticket.priority,
            "status": ticket.status, "creator_id": ticket.creator_id,
            "assignee_id": ticket.assignee_id, "created_at": str(ticket.created_at),
        }
        await publish_sync("ticket", ticket.id, "create", es_data)

        # 发布 MQ 事件 → 触发 AI 故障诊断（异步，不阻塞请求返回）
        from app.shared.event_publisher import publish_event
        await publish_event("ticket.created", {
            "ticket_id": ticket.id,
            "title": title,
            "description": description,
            "creator_id": ticket.creator_id,
        })

    # ================================================================
    # 状态跳转（核心方法）
    # ================================================================
    async def transition_status(
        self, ticket: ServiceTicket, to_status: TS, operator: User | SystemOperator, action: str, content: str | None = None
    ) -> ServiceTicket:
        # 重新加锁查询，防止并发状态跳转
        ticket = await self.ticket_repo.get_by_id_for_update(ticket.id)
        if not ticket:
            raise NotFoundException("工单不存在")
        from_status = TS(ticket.status)

        if ticket.is_locked == 1 and operator.role not in ("admin", "system"):
            raise OperationLockedException(ticket.id)

        err = check_transition(from_status, to_status, operator.role)
        if err:
            raise StateTransitionException(from_status.value, to_status.value)

        old_status = ticket.status
        ticket.status = to_status.value

        # 状态关联时间戳
        if to_status == TS.PROCESSING and not ticket.accept_time:
            ticket.accept_time = datetime.now()
        if to_status == TS.COMPLETED:
            ticket.resolve_time = datetime.now()
            ticket.close_time = datetime.now()
        if to_status == TS.CANCELLED:
            ticket.close_time = datetime.now()
            # 取消所有待报价的派发记录
            from app.ticket.models import TicketDispatch
            from sqlalchemy import update
            await self.db.execute(
                update(TicketDispatch)
                .where(TicketDispatch.ticket_id == ticket.id, TicketDispatch.status == "pending")
                .values(status="cancelled")
            )

        await self.ticket_repo.save(ticket)

        # 异步同步到 ES（属性必须在 await 前读取）
        from app.shared.es_sync import publish_sync
        es_data = {
            "title": ticket.title, "description": ticket.description,
            "category": ticket.category, "priority": ticket.priority,
            "status": ticket.status, "creator_id": ticket.creator_id,
            "assignee_id": ticket.assignee_id, "created_at": str(ticket.created_at),
        }
        await publish_sync("ticket", ticket.id, "update", es_data)

        # 操作日志
        await self.log_repo.create(TicketLog(
            ticket_id=ticket.id, operator_id=operator.id,
            action=action, content=content or f"{old_status} → {to_status.value}",
        ))

        # 审计
        await write_audit(self.db, operator.id, action, "ticket", ticket.id,
                          detail={"from": old_status, "to": to_status.value, "operator": operator.id})

        # 发布状态变更 MQ 事件
        from app.shared.event_publisher import publish_event

        if to_status == TS.PROCESSING:
            await publish_event("ticket.processing", {
                "ticket_id": ticket.id, "title": ticket.title,
                "creator_id": ticket.creator_id, "assignee_id": ticket.assignee_id,
            })
        if to_status == TS.CONFIRMING:
            await publish_event("ticket.confirming", {
                "ticket_id": ticket.id, "title": ticket.title,
                "creator_id": ticket.creator_id, "assignee_id": ticket.assignee_id,
            })
        if to_status == TS.COMPLETED:
            # ticket.completed → 通知客户; ticket.closed → AI 工单总结（不同 payload，不同消费者）
            await publish_event("ticket.completed", {
                "ticket_id": ticket.id, "title": ticket.title,
                "creator_id": ticket.creator_id,
            })

        # 终态 → AI 工单总结
        if to_status in (TS.COMPLETED, TS.CANCELLED):
            await publish_event("ticket.closed", {
                "ticket_id": ticket.id,
                "description": ticket.description,
                "report": ticket.report_content or "",
                "creator_id": ticket.creator_id,
            })

        return ticket

    # ================================================================
    # 工程师操作
    # ================================================================
    async def accept_ticket(self, ticket_id: str, engineer: User) -> ServiceTicket:
        ticket = await self.ticket_repo.get_by_id_for_update(ticket_id)
        if not ticket:
            raise NotFoundException("工单", ticket_id)
        ticket.assignee_id = engineer.id
        return await self.transition_status(ticket, TS.PROCESSING, engineer, "accept", f"工程师 {engineer.real_name} 受理工单")

    async def add_process_log(self, ticket_id: str, engineer: User, content: str, attachments: list | None = None) -> TicketLog:
        ticket = await self.ticket_repo.get_by_id(ticket_id)
        if not ticket:
            raise NotFoundException("工单", ticket_id)
        self._ensure_assigned_engineer(ticket, engineer)
        if ticket.is_locked == 1:
            raise OperationLockedException(ticket_id)
        if ticket.status != TS.PROCESSING.value:
            raise ForbiddenException("工单不在处理中状态")
        log = await self.log_repo.create(TicketLog(
            ticket_id=ticket_id, operator_id=engineer.id,
            action="process", content=content, attachments=attachments,
        ))
        return log

    # ================================================================
    # 处理报告
    # ================================================================
    async def save_report(self, ticket_id: str, engineer: User, content: str) -> ServiceTicket:
        """保存处理报告（草稿）— 不改变工单状态"""
        ticket = await self.ticket_repo.get_by_id(ticket_id)
        if not ticket:
            raise NotFoundException("工单", ticket_id)
        self._ensure_assigned_engineer(ticket, engineer)
        if ticket.is_locked == 1:
            raise OperationLockedException(ticket_id)
        if ticket.status != TS.PROCESSING.value:
            raise ForbiddenException("工单不在处理中状态")
        ticket.report_content = content
        ticket.report_status = "draft"
        await self.ticket_repo.save(ticket)
        return ticket

    async def submit_report(self, ticket_id: str, engineer: User, content: str) -> ServiceTicket:
        """提交处理报告 → 工单进入 confirming"""
        ticket = await self.ticket_repo.get_by_id_for_update(ticket_id)
        if not ticket:
            raise NotFoundException("工单", ticket_id)
        self._ensure_assigned_engineer(ticket, engineer)
        if ticket.is_locked == 1:
            raise OperationLockedException(ticket_id)
        if ticket.status != TS.PROCESSING.value:
            raise ForbiddenException("工单不在处理中状态")
        if ticket.report_status == "submitted":
            raise BusinessException("报告已提交，不可重复提交")
        ticket.report_content = content
        ticket.report_status = "submitted"
        return await self.transition_status(ticket, TS.CONFIRMING, engineer, "submit_report", content)

    async def submit_for_confirmation(self, ticket_id: str, engineer: User, summary: str) -> ServiceTicket:
        ticket = await self.ticket_repo.get_by_id(ticket_id)
        if not ticket:
            raise NotFoundException("工单", ticket_id)
        self._ensure_assigned_engineer(ticket, engineer)
        if ticket.is_locked == 1:
            raise OperationLockedException(ticket_id)
        if ticket.status != TS.PROCESSING.value:
            raise ForbiddenException("工单不在处理中状态")
        return await self.transition_status(ticket, TS.CONFIRMING, engineer, "submit", summary)

    # ================================================================
    # 客户操作
    # ================================================================
    async def confirm_and_rate(self, ticket_id: str, customer: User, score: int, comment: str | None = None) -> tuple[ServiceTicket, TicketRating]:
        ticket = await self.ticket_repo.get_by_id_for_update(ticket_id)
        if not ticket:
            raise NotFoundException("工单", ticket_id)
        if ticket.creator_id != customer.id:
            raise ForbiddenException("只能确认自己的工单")
        ticket = await self.transition_status(ticket, TS.COMPLETED, customer, "confirm", "客户确认解决")
        rating = await self.rating_repo.create(TicketRating(
            ticket_id=ticket_id, score=score, comment=comment,
        ))

        # 联动更新关联订单状态为已完成
        if ticket.order_id:
            from app.order.models import ServiceOrder
            stmt = select(ServiceOrder).where(ServiceOrder.id == ticket.order_id)
            r = await self.db.execute(stmt)
            order = r.scalar_one_or_none()
            if order and order.status in ("paid", "processing"):
                order.status = "completed"
                order.completed_at = datetime.now()
                await self.db.flush()

        # 更新工程师画像指标
        await self._update_engineer_profile(ticket)

        return ticket, rating

    # ================================================================
    # 工程师画像更新
    # ================================================================
    async def _update_engineer_profile(self, ticket: ServiceTicket):
        """工单评价验收后，增量更新 assignee 的画像指标"""
        if not ticket.assignee_id:
            return

        # 获取最新评分
        latest_rating = await self.db.execute(
            select(TicketRating.score).where(TicketRating.ticket_id == ticket.id)
        )
        score_row = latest_rating.scalar_one_or_none()
        if score_row is None:
            return
        new_score = score_row

        # 计算解决时长（分钟）
        resolve_minutes = None
        if ticket.accept_time and ticket.close_time:
            delta = ticket.close_time - ticket.accept_time
            resolve_minutes = int(delta.total_seconds() / 60)

        await self._update_engineer_profile_incremental(ticket.assignee_id, new_score, resolve_minutes)

    async def _update_engineer_profile_incremental(self, engineer_id: str, new_score: int, resolve_minutes: int | None):
        """增量更新工程师画像指标"""
        from app.user.models import EngineerProfile

        stmt = select(EngineerProfile).where(EngineerProfile.user_id == engineer_id).with_for_update()
        r = await self.db.execute(stmt)
        profile = r.scalar_one_or_none()
        if not profile:
            return

        old_count = profile.total_resolved or 0
        old_rating = profile.rating or 5.0
        new_count = old_count + 1

        # 增量评分
        new_rating = (old_rating * old_count + new_score) / new_count

        # 增量平均解决时长
        if resolve_minutes is not None and resolve_minutes > 0:
            old_avg_time = profile.avg_resolve_time
            if old_avg_time is None or old_count == 0:
                new_avg_time = resolve_minutes
            else:
                new_avg_time = (old_avg_time * old_count + resolve_minutes) // new_count
            profile.avg_resolve_time = new_avg_time

        profile.total_resolved = new_count
        profile.rating = round(new_rating, 2)
        await self.db.flush()

    async def cancel_ticket(self, ticket_id: str, customer: User) -> ServiceTicket:
        ticket = await self.ticket_repo.get_by_id_for_update(ticket_id)
        if not ticket:
            raise NotFoundException("工单", ticket_id)
        if ticket.creator_id != customer.id:
            raise ForbiddenException("只能取消自己的工单")
        return await self.transition_status(ticket, TS.CANCELLED, customer, "cancel", "客户取消工单")

    # ================================================================
    # 管理员操作
    # ================================================================
    async def close_ticket(self, ticket_id: str, admin: User, reason: str) -> ServiceTicket:
        ticket = await self.ticket_repo.get_by_id(ticket_id)
        if not ticket:
            raise NotFoundException("工单", ticket_id)
        return await self.transition_status(ticket, TS.CANCELLED, admin, "admin_close", reason)

    # ================================================================
    # 查询
    # ================================================================
    async def get_ticket_detail(self, ticket_id: str) -> ServiceTicket:
        ticket = await self.ticket_repo.get_by_id(ticket_id)
        if not ticket:
            raise NotFoundException("工单", ticket_id)
        return ticket

    async def get_engineer_ticket_detail(self, ticket_id: str, engineer: User) -> ServiceTicket:
        ticket = await self.get_ticket_detail(ticket_id)
        await self._ensure_engineer_can_view(ticket, engineer)
        return ticket

    async def get_client_tickets(self, user_id: str, page: int = 1, size: int = 20):
        return await self.ticket_repo.get_by_creator(user_id, page, size)

    async def get_engineer_tickets(self, user_id: str, page: int = 1, size: int = 20, status: str | None = None, priority: str | None = None, search: str | None = None):
        return await self.ticket_repo.get_by_assignee(user_id, page, size, status=status, priority=priority, search=search)

    async def get_all_tickets(
        self, status: str | None = None, priority: str | None = None, page: int = 1, size: int = 20, search: str | None = None
    ):
        return await self.ticket_repo.list_all(status, priority, page, size, search=search)

    async def manual_dispatch(
        self, ticket_id: str, admin: User, engineer_id: str,
        service_fee: int = 0, repair_fee: int = 0, parts_fee: int = 0, remark: str | None = None,
    ) -> ServiceTicket:
        """管理员手动派单 — 仅限待人工派单状态，同时创建报价单并跳转待支付"""
        ticket = await self.ticket_repo.get_by_id_for_update(ticket_id)
        if not ticket:
            raise NotFoundException("工单", ticket_id)
        if ticket.status != TS.MANUAL_DISPATCH.value:
            raise BusinessException("工单不在待人工派单状态")

        total = service_fee + repair_fee + parts_fee
        if total <= 0:
            raise BusinessException("报价金额必须大于0")

        # 不在此处设置 assignee_id，等用户支付后再绑定工程师
        # 先作废该工单下所有未确认的报价单（工程师报价视为超时），再创建管理员报价
        from app.quotation.service import QuotationService
        from app.quotation.models import ServiceQuotation
        from app.common.enums import QuotationType, QuotationStatus as QS
        from sqlalchemy import update
        await self.db.execute(
            update(ServiceQuotation)
            .where(
                ServiceQuotation.ticket_id == ticket_id,
                ServiceQuotation.status.in_([QS.DRAFT.value, QS.PENDING.value]),
            )
            .values(status=QS.EXPIRED.value)
        )

        qsvc = QuotationService(self.db)
        q = ServiceQuotation(
            ticket_id=ticket_id,
            quotation_no=f"Q{datetime.now().strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:6].upper()}",
            quotation_type=QuotationType.MAIN.value,
            service_fee=service_fee, repair_fee=repair_fee, parts_fee=parts_fee,
            total_amount=total, remark=remark, creator_id=admin.id,
            engineer_id=engineer_id,  # 记录指派工程师，支付后绑定到工单
            status=QS.PENDING.value, is_locked=0,
        )
        q = await QuotationService(self.db).repo.create(q)
        ticket.quotation_id = q.id

        # 工单 → 已报价（客户确认后再跳待支付）
        return await self.transition_status(ticket, TS.QUOTED, admin, "manual_dispatch", f"管理员 {admin.real_name} 手动派单并定价 ¥{total/100:.2f}")
