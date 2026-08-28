"""派单超时处理。"""

import logging
from datetime import datetime

from sqlalchemy import select

from app.common.enums import TicketStatus as TS
from app.shared.database import async_session_factory
from app.ticket.models import ServiceTicket, TicketDispatch
from app.ticket.service import SystemOperator, TicketService

logger = logging.getLogger("zhishu.dispatch_timeout")


async def _move_to_manual_dispatch(db, ticket: ServiceTicket) -> None:
    await TicketService(db).transition_status(
        ticket,
        TS.MANUAL_DISPATCH,
        SystemOperator("dispatch_timeout"),
        "dispatch_timeout",
        "多方报价超时，无工程师提交报价，转人工派单",
    )


async def handle_dispatch_timeout(payload: dict) -> None:
    """处理一条由 Celery countdown 触发的派单超时任务。"""
    dispatch_id = payload.get("dispatch_id")
    ticket_id = payload.get("ticket_id")
    if not dispatch_id or not ticket_id:
        raise ValueError("dispatch timeout payload requires dispatch_id and ticket_id")

    async with async_session_factory() as db:
        try:
            dispatch = await db.scalar(
                select(TicketDispatch).where(TicketDispatch.id == dispatch_id).with_for_update()
            )
            if not dispatch or dispatch.status != "pending":
                return

            dispatch.status = "timeout"
            has_quoted = await db.scalar(
                select(TicketDispatch.id).where(
                    TicketDispatch.ticket_id == ticket_id,
                    TicketDispatch.status == "quoted",
                )
            )
            has_pending = await db.scalar(
                select(TicketDispatch.id).where(
                    TicketDispatch.ticket_id == ticket_id,
                    TicketDispatch.status == "pending",
                )
            )
            if has_quoted or has_pending:
                await db.commit()
                return

            ticket = await db.scalar(
                select(ServiceTicket).where(ServiceTicket.id == ticket_id)
            )
            if ticket and ticket.status in (TS.QUOTING.value, TS.QUOTED.value):
                await _move_to_manual_dispatch(db, ticket)
            await db.commit()
        except Exception:
            await db.rollback()
            logger.exception("Dispatch timeout task failed")
            raise

async def check_expired_dispatches() -> int:
    """扫描过期派单，补偿丢失或延迟的 countdown 任务。"""
    async with async_session_factory() as db:
        try:
            expired = list((await db.scalars(
                select(TicketDispatch).where(
                    TicketDispatch.status == "pending",
                    TicketDispatch.expire_time.isnot(None),
                    TicketDispatch.expire_time < datetime.now(),
                ).with_for_update(skip_locked=True)
            )).all())
            by_ticket: dict[str, list[TicketDispatch]] = {}
            for dispatch in expired:
                by_ticket.setdefault(dispatch.ticket_id, []).append(dispatch)

            for ticket_id, dispatches in by_ticket.items():
                ticket = await db.scalar(
                    select(ServiceTicket).where(ServiceTicket.id == ticket_id)
                )
                if not ticket or ticket.status not in (TS.QUOTING.value, TS.QUOTED.value):
                    continue

                has_quoted = await db.scalar(
                    select(TicketDispatch.id).where(
                        TicketDispatch.ticket_id == ticket_id,
                        TicketDispatch.status == "quoted",
                    )
                )
                for dispatch in dispatches:
                    dispatch.status = "timeout"
                if has_quoted:
                    continue

                await db.flush()
                has_pending = await db.scalar(
                    select(TicketDispatch.id).where(
                        TicketDispatch.ticket_id == ticket_id,
                        TicketDispatch.status == "pending",
                    )
                )
                if not has_pending:
                    await _move_to_manual_dispatch(db, ticket)

            await db.commit()
        except Exception:
            await db.rollback()
            logger.exception("Dispatch expiry scan failed")
            raise

    return len(expired)
