"""支付异步任务：payment.success -> 绑定工程师并推进工单。"""

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import TicketStatus as TS
from app.quotation.models import ServiceQuotation
from app.shared.database import async_session_factory
from app.ticket.models import ServiceTicket
from app.ticket.service import SystemOperator, TicketService
from tasks.consumer import on

logger = logging.getLogger("zhishu.payment_tasks")


async def apply_payment_success(db: AsyncSession, payload: dict) -> None:
    """支付成功后的核心副作用：绑定工程师并推进工单到处理中。"""
    ticket_id = payload.get("ticket_id")
    if not ticket_id:
        return

    stmt = select(ServiceTicket).where(ServiceTicket.id == ticket_id)
    r = await db.execute(stmt)
    ticket = r.scalar_one_or_none()
    if not ticket:
        logger.warning(f"Ticket {ticket_id} not found")
        return

    if not ticket.assignee_id and ticket.quotation_id:
        q_stmt = select(ServiceQuotation).where(ServiceQuotation.id == ticket.quotation_id)
        q_r = await db.execute(q_stmt)
        quotation = q_r.scalar_one_or_none()
        if quotation:
            engineer_id = quotation.engineer_id or quotation.creator_id
            if engineer_id:
                ticket.assignee_id = engineer_id
                await db.flush()
                logger.info(f"Ticket {ticket_id}: assignee_id set to {engineer_id} from quotation")

    if not ticket.assignee_id:
        logger.error(f"Ticket {ticket_id} has no assignee - cannot dispatch, need manual intervention")
        return

    tsvc = TicketService(db)
    await tsvc.transition_status(
        ticket,
        TS.PROCESSING,
        SystemOperator("payment_success"),
        "payment_success",
        "支付成功，工单进入处理中",
    )


@on("payment.success", ["payment.success"])
async def handle_payment_success(payload: dict, routing_key: str):
    """MQ consumer 入口：支付成功后推进工单处理链路。"""
    ticket_id = payload.get("ticket_id")
    if not ticket_id:
        return

    async with async_session_factory() as db:
        try:
            await apply_payment_success(db, payload)
            await db.commit()
            logger.info(f"Payment success: ticket {ticket_id} -> processing")
        except Exception as e:
            await db.rollback()
            logger.error(f"Payment success handler failed for ticket {ticket_id}: {e}")
