"""报价模块业务逻辑"""

import uuid
from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import QuotationStatus as QS
from app.common.enums import QuotationType, TicketStatus as TS
from app.quotation.models import ServiceQuotation
from app.quotation.repository import QuotationRepository
from app.quotation.state_machine import check_transition, is_terminal
from app.exception import StateTransitionException, NotFoundException, ForbiddenException, BusinessException
from app.shared.audit import write_audit
from app.user.models import User


class QuotationService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = QuotationRepository(db)

    # ================================================================
    # 创建报价
    # ================================================================
    async def create_main_quotation(
        self, creator: User, ticket_id: str, service_fee: int, repair_fee: int, parts_fee: int, remark: str | None,
        dispatch_id: str | None = None,
    ) -> ServiceQuotation:
        # 校验工单状态 — 已取消的工单不可报价
        from app.ticket.models import ServiceTicket, TicketDispatch
        from app.common.enums import TicketStatus as TS
        from sqlalchemy import select
        ticket_stmt = select(ServiceTicket).where(ServiceTicket.id == ticket_id)
        ticket_r = await self.db.execute(ticket_stmt)
        ticket = ticket_r.scalar_one_or_none()
        if not ticket:
            raise NotFoundException("工单", ticket_id)
        if ticket.status == TS.CANCELLED.value:
            raise BusinessException("工单已取消，无法提交报价")

        dispatch = None
        if dispatch_id:
            d_stmt = select(TicketDispatch).where(TicketDispatch.id == dispatch_id)
            d_r = await self.db.execute(d_stmt)
            dispatch = d_r.scalar_one_or_none()
            if (
                dispatch is None
                or dispatch.ticket_id != ticket_id
                or dispatch.engineer_id != creator.id
            ):
                raise ForbiddenException("无权使用该派单报价")
            if dispatch.status != "pending":
                raise BusinessException("该派单已超时或已处理，无法报价")
        elif ticket.status == TS.QUOTING.value:
            raise ForbiddenException("待报价工单必须使用有效派单报价")

        # 校验派单是否已超时（如果有 dispatch_id）
        if dispatch_id:
            from app.ticket.models import TicketDispatch
            d_stmt = select(TicketDispatch).where(TicketDispatch.id == dispatch_id)
            d_r = await self.db.execute(d_stmt)
            dispatch = d_r.scalar_one_or_none()
            if dispatch and dispatch.status != "pending":
                raise BusinessException("该派单已超时或已处理，无法报价")

        # 校验工程师是否已对该工单提交过报价
        from sqlalchemy import and_
        existing_stmt = select(ServiceQuotation).where(
            and_(
                ServiceQuotation.ticket_id == ticket_id,
                ServiceQuotation.creator_id == creator.id,
                ServiceQuotation.quotation_type == QuotationType.MAIN.value,
                ServiceQuotation.status.notin_([QS.REJECTED.value, QS.EXPIRED.value]),
            )
        )
        existing_r = await self.db.execute(existing_stmt)
        if existing_r.scalar_one_or_none():
            raise BusinessException("您已对该工单提交过报价，请勿重复提交")

        total = service_fee + repair_fee + parts_fee
        if total <= 0:
            raise BusinessException("报价金额必须大于0")

        q = ServiceQuotation(
            ticket_id=ticket_id,
            quotation_no=self._gen_no(),
            quotation_type=QuotationType.MAIN.value,
            service_fee=service_fee, repair_fee=repair_fee, parts_fee=parts_fee,
            total_amount=total, remark=remark, creator_id=creator.id,
            engineer_id=creator.id,
            status=QS.DRAFT.value,
        )
        q = await self.repo.create(q)

        # 推送报价 → status = pending（走状态机校验）
        await self._do_transition(q, QS.PENDING)

        # 关联派发记录（如果有 dispatch_id）
        if dispatch_id:
            if dispatch:
                dispatch.quotation_id = q.id
                dispatch.status = "quoted"
                await self.db.flush()

            # 工单状态 quoting → quoted（首位工程师报价后自动跳转）
            from app.ticket.models import ServiceTicket
            from app.ticket.service import TicketService, SystemOperator
            from app.common.enums import TicketStatus as TS
            t_stmt = select(ServiceTicket).where(ServiceTicket.id == ticket_id)
            tr = await self.db.execute(t_stmt)
            ticket = tr.scalar_one_or_none()
            if ticket and ticket.status == TS.QUOTING.value:
                tsvc = TicketService(self.db)
                await tsvc.transition_status(
                    ticket, TS.QUOTED,
                    SystemOperator("quotation_created"),
                    "quotation_created",
                    f"工程师 {creator.real_name} 已提交报价",
                )

        await write_audit(self.db, creator.id, "创建报价", "quotation", q.id,
                          detail={"ticket_id": ticket_id, "total": total, "type": "main", "dispatch_id": dispatch_id})
        return q

    async def create_additional_quotation(
        self, creator: User, ticket_id: str, parent_quotation_id: str,
        service_fee: int, repair_fee: int, parts_fee: int, remark: str | None,
    ) -> ServiceQuotation:
        total = service_fee + repair_fee + parts_fee
        if total <= 0:
            raise BusinessException("追加报价金额必须大于0")

        # 校验工单状态：仅处理中可追加报价
        from app.ticket.models import ServiceTicket
        ticket = await self.db.get(ServiceTicket, ticket_id)
        if not ticket:
            raise NotFoundException("工单", ticket_id)
        if ticket.status != TS.PROCESSING.value:
            raise BusinessException("工单不在处理中状态，不可追加报价")

        # 验证父报价存在
        parent = await self.repo.get_by_id(parent_quotation_id)
        if not parent:
            raise NotFoundException("父报价单", parent_quotation_id)

        q = ServiceQuotation(
            ticket_id=ticket_id,
            parent_quotation_id=parent_quotation_id,
            quotation_no=self._gen_no(),
            quotation_type=QuotationType.ADDITIONAL.value,
            service_fee=service_fee, repair_fee=repair_fee, parts_fee=parts_fee,
            total_amount=total, remark=remark, creator_id=creator.id,
            status=QS.DRAFT.value,
            expire_time=datetime.now() + timedelta(hours=24),  # 默认24h有效期
        )
        q = await self.repo.create(q)

        # 推送为待确认（走状态机校验）
        await self._do_transition(q, QS.PENDING)

        await write_audit(self.db, creator.id, "创建追加报价", "quotation", q.id,
                          detail={"ticket_id": ticket_id, "parent_id": parent_quotation_id, "total": total})

        # 发布 MQ 事件 → 触发 24h 超时监控 + 通知客户
        from app.shared.event_publisher import publish_event
        await publish_event("quotation.additional.created", {
            "quotation_id": q.id,
            "ticket_id": ticket_id,
            "user_id": ticket.creator_id,
        })
        return q

    # ================================================================
    # 客户操作
    # ================================================================
    async def _ensure_ticket_owner(self, q: ServiceQuotation, customer: User) -> None:
        from app.ticket.models import ServiceTicket
        from sqlalchemy import select

        stmt = select(ServiceTicket.creator_id).where(ServiceTicket.id == q.ticket_id)
        r = await self.db.execute(stmt)
        creator_id = r.scalar_one_or_none()
        if not creator_id:
            raise NotFoundException("宸ュ崟", q.ticket_id)
        if creator_id != customer.id:
            raise ForbiddenException("只能操作自己工单的报价")

    async def confirm(self, quotation_id: str, customer: User) -> ServiceQuotation:
        q = await self.repo.get_by_id_for_update(quotation_id)
        if not q:
            raise NotFoundException("报价单", quotation_id)
        await self._ensure_ticket_owner(q, customer)
        err = check_transition(QS(q.status), QS.CONFIRMED)
        if err:
            raise StateTransitionException(q.status, QS.CONFIRMED.value)
        q.status = QS.CONFIRMED.value
        q.confirmed_at = datetime.now()
        await self.repo.save(q)
        await write_audit(self.db, customer.id, "确认报价", "quotation", q.id)
        return q

    async def reject(self, quotation_id: str, customer: User) -> ServiceQuotation:
        q = await self.repo.get_by_id_for_update(quotation_id)
        if not q:
            raise NotFoundException("报价单", quotation_id)
        await self._ensure_ticket_owner(q, customer)
        err = check_transition(QS(q.status), QS.REJECTED)
        if err:
            raise StateTransitionException(q.status, QS.REJECTED.value)
        q.status = QS.REJECTED.value
        await self.repo.save(q)
        await write_audit(self.db, customer.id, "驳回报价", "quotation", q.id)

        # 工单回退到 pending — 尽力而为，失败不阻塞报价驳回
        try:
            from app.ticket.service import TicketService, SystemOperator
            from app.ticket.models import ServiceTicket
            from sqlalchemy import select
            stmt = select(ServiceTicket).where(ServiceTicket.id == q.ticket_id)
            r = await self.db.execute(stmt)
            ticket = r.scalar_one_or_none()
            if ticket and ticket.status == TS.QUOTING.value:
                tsvc = TicketService(self.db)
                await tsvc.transition_status(
                    ticket, TS.PENDING, SystemOperator("quotation_rejected"),
                    "quotation_rejected", "客户驳回报价，工单退回待受理"
                )
        except Exception as e:
            import logging
            logging.getLogger("zhishu.quotation").warning(
                f"驳回后工单回退失败（非致命）: ticket={q.ticket_id}, error={e}"
            )

        return q

    # ================================================================
    # 内部工具
    # ================================================================
    async def _do_transition(self, q: ServiceQuotation, to_status: QS):
        """统一状态跳转入口，确保所有跳转经状态机校验并持久化"""
        err = check_transition(QS(q.status), to_status)
        if err:
            raise StateTransitionException(q.status, to_status.value)
        q.status = to_status.value
        await self.repo.save(q)

    # ================================================================
    # 锁定 / 过期 — 由订单模块和 MQ 触发
    # ================================================================
    async def lock(self, quotation_id: str) -> ServiceQuotation:
        """订单创建后锁定报价单 — 需通过状态机校验，支持幂等"""
        q = await self.repo.get_by_id_for_update(quotation_id)
        if not q:
            raise NotFoundException("报价单", quotation_id)

        # 幂等：已锁定则直接返回
        if q.is_locked == 1 and q.status == QS.LOCKED.value:
            return q

        # 状态机校验：仅 confirmed → locked
        err = check_transition(QS(q.status), QS.LOCKED)
        if err:
            raise StateTransitionException(q.status, QS.LOCKED.value)

        q.status = QS.LOCKED.value
        q.is_locked = 1
        await self.repo.save(q)
        return q

    async def expire(self, quotation_id: str) -> ServiceQuotation:
        """追加报价24h超时自动作废"""
        q = await self.repo.get_by_id(quotation_id)
        if not q:
            raise NotFoundException("报价单", quotation_id)
        err = check_transition(QS(q.status), QS.EXPIRED)
        if err:
            raise StateTransitionException(q.status, QS.EXPIRED.value)
        q.status = QS.EXPIRED.value
        await self.repo.save(q)
        return q

    async def get_by_ticket(self, ticket_id: str) -> list[ServiceQuotation]:
        return await self.repo.get_by_ticket(ticket_id)

    async def get_all(self, page: int = 1, size: int = 20, status: str | None = None, ticket_id: str | None = None, creator_id: str | None = None):
        return await self.repo.list_all(page, size, status=status, ticket_id=ticket_id, creator_id=creator_id)

    def _gen_no(self) -> str:
        return f"Q{datetime.now().strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:6].upper()}"
