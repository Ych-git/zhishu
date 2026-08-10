from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ticket.models import ServiceTicket, TicketDispatch


ACTIVE_TICKET_STATUSES = ("processing", "confirming")


async def get_engineer_realtime_loads(db: AsyncSession, engineer_ids: list[str]) -> dict[str, int]:
    if not engineer_ids:
        return {}

    pending_stmt = (
        select(TicketDispatch.engineer_id, func.count(TicketDispatch.id))
        .where(
            TicketDispatch.engineer_id.in_(engineer_ids),
            TicketDispatch.status == "pending",
        )
        .group_by(TicketDispatch.engineer_id)
    )
    pending_r = await db.execute(pending_stmt)
    pending_counts = {row[0]: row[1] for row in pending_r.all()}

    active_stmt = (
        select(ServiceTicket.assignee_id, func.count(ServiceTicket.id))
        .where(
            ServiceTicket.assignee_id.in_(engineer_ids),
            ServiceTicket.status.in_(ACTIVE_TICKET_STATUSES),
        )
        .group_by(ServiceTicket.assignee_id)
    )
    active_r = await db.execute(active_stmt)
    active_counts = {row[0]: row[1] for row in active_r.all()}

    return {
        engineer_id: pending_counts.get(engineer_id, 0) + active_counts.get(engineer_id, 0)
        for engineer_id in engineer_ids
    }
