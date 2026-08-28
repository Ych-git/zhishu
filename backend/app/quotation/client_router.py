"""客户端报价路由 — 客户确认报价 → 自动创建订单"""

from fastapi import APIRouter, Depends
import logging
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared import get_db, APIResponse
from app.auth.dependencies import get_current_user
from app.quotation.schemas import QuotationBrief, QuotationDetail
from app.quotation.service import QuotationService
from app.order.schemas import OrderBrief
from app.order.service import OrderService
from app.ticket.service import TicketService, SystemOperator
from app.ticket.models import ServiceTicket
from app.ticket.repository import TicketDispatchRepository
from app.common.enums import TicketStatus as TS
from app.exception import NotFoundException, BusinessException

router = APIRouter()
logger = logging.getLogger("zhishu.quotation")


@router.get("/client/quotations/{ticket_id}", response_model=APIResponse[list[QuotationDetail]])
async def get_ticket_quotations(
    ticket_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    svc = QuotationService(db)
    rows = await svc.get_by_ticket(ticket_id)
    return APIResponse.ok(data=rows)


@router.post("/client/quotations/{quotation_id}/confirm", response_model=APIResponse[dict])
async def confirm(
    quotation_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """客户确认报价 → 自动创建订单 + 工单跳转待支付（追加报价不跳转工单状态）"""
    qsvc = QuotationService(db)
    q = await qsvc.confirm(quotation_id, current_user)

    # 自动创建订单
    osvc = OrderService(db)
    order = await osvc.create_from_quotation(q, current_user.id)

    # 主报价：工单跳转 quoting/quoted → paying
    if q.quotation_type != "additional":
        from sqlalchemy import select
        stmt = select(ServiceTicket).where(ServiceTicket.id == q.ticket_id)
        r = await db.execute(stmt)
        ticket = r.scalar_one_or_none()
        if not ticket:
            raise NotFoundException("工单", q.ticket_id)
        ticket.assignee_id = q.creator_id
        ticket.quotation_id = q.id
        ticket.order_id = order.id
        tsvc = TicketService(db)
        if ticket.status == TS.PENDING.value:
            ticket = await tsvc.transition_status(
                ticket, TS.QUOTING, SystemOperator("confirm_quotation"),
                "confirm_quotation", "客户确认报价"
            )
        if ticket.status == TS.MANUAL_DISPATCH.value:
            ticket = await tsvc.transition_status(
                ticket, TS.QUOTED, SystemOperator("confirm_quotation"),
                "confirm_quotation", "客户确认报价"
            )
        # 兼容：还在 quoting 的先跳 quoted
        if ticket.status == TS.QUOTING.value:
            ticket = await tsvc.transition_status(ticket, TS.QUOTED, SystemOperator("confirm_quotation"),
                                                  "confirm_quotation", "客户确认报价")
        if ticket.status == TS.QUOTED.value:
            ticket = await tsvc.transition_status(ticket, TS.PAYING, current_user, "confirm_quotation", "客户确认报价，订单已生成")

    await db.commit()

    return APIResponse.ok(data={
        "status": q.status,
        "quotation": QuotationDetail.model_validate(q).model_dump(),
        "order": OrderBrief.model_validate(order).model_dump(),
    }, message="报价已确认，订单已生成")


@router.post("/client/quotations/{quotation_id}/reject", response_model=APIResponse[QuotationDetail])
async def reject(
    quotation_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    svc = QuotationService(db)
    q = await svc.reject(quotation_id, current_user)
    return APIResponse.ok(data=q, message="报价已驳回")


@router.post("/client/quotations/{quotation_id}/select", response_model=APIResponse[dict])
async def select_quotation(
    quotation_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """客户从多个报价中选择一个 — 中标报价确认，落选报价自动驳回，工单指派给中标工程师"""
    # 1. 确认选中的报价 + 创建订单
    qsvc = QuotationService(db)
    q = await qsvc.confirm(quotation_id, current_user)

    osvc = OrderService(db)
    order = await osvc.create_from_quotation(q, current_user.id)

    # 追加报价：不跳转工单状态、不处理派发记录
    if q.quotation_type == "additional":
        await db.commit()
        return APIResponse.ok(data={
            "quotation": QuotationDetail.model_validate(q).model_dump(),
            "order": OrderBrief.model_validate(order).model_dump(),
        }, message="追加报价已确认，订单已生成")

    # 2. 工单指派给中标工程师 + 状态跳转（仅主报价/多方报价）
    from sqlalchemy import select
    stmt = select(ServiceTicket).where(ServiceTicket.id == q.ticket_id)
    r = await db.execute(stmt)
    ticket = r.scalar_one_or_none()
    if not ticket:
        raise NotFoundException("工单", q.ticket_id)

    ticket.assignee_id = q.creator_id  # 报价创建者 = 中标的工程师
    ticket.quotation_id = q.id  # 关联主报价单，与 manual_dispatch 对齐
    ticket.order_id = order.id
    tsvc = TicketService(db)

    # 兼容旧工单：还在 quoting 的先跳 quoted
    if ticket.status == TS.QUOTING.value:
        ticket = await tsvc.transition_status(ticket, TS.QUOTED, SystemOperator("select_quotation"),
                                              "select_quotation", "客户选择报价")
    ticket = await tsvc.transition_status(ticket, TS.PAYING, current_user, "select_quotation", "客户选择报价，订单已生成")

    # 3. 中标 d → accepted
    dispatch_repo = TicketDispatchRepository(db)
    all_ds = await dispatch_repo.get_by_ticket(q.ticket_id)
    for d in all_ds:
        if d.quotation_id == quotation_id:
            d.status = "accepted"
        elif d.status == "quoted":
            d.status = "rejected"
    await db.flush()

    # 4. 落选的报价单 → rejected
    for d in all_ds:
        if d.status == "rejected" and d.quotation_id:
            try:
                await qsvc.reject(d.quotation_id, current_user)
            except Exception as exc:
                logger.debug("Rejected quotation skip failed: quotation_id=%s, error=%s", d.quotation_id, exc)

    await db.commit()

    return APIResponse.ok(data={
        "quotation": QuotationDetail.model_validate(q).model_dump(),
        "order": OrderBrief.model_validate(order).model_dump(),
        "assignee_id": ticket.assignee_id,
    }, message="报价已选择，订单已生成")
