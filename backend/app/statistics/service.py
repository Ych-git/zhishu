"""数据统计服务 — SQL 聚合查询"""

from datetime import date, timedelta

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_

from app.ticket.models import ServiceTicket
from app.common.enums import TicketStatus, TicketPriority
from app.order.models import ServiceOrder
from app.user.models import User


class StatisticsService:
    def __init__(self, db: AsyncSession):
        self.db = db

    @staticmethod
    def _date_filter(model, start_date: date | None, end_date: date | None, field=None):
        """返回日期范围筛选条件（SARGable，避免 func.date() 导致索引失效）"""
        if field is None:
            field = model.created_at
        conds = []
        if start_date:
            conds.append(field >= start_date)
        if end_date:
            conds.append(field < end_date + timedelta(days=1))
        return and_(*conds) if conds else None

    async def overview(self, start_date: date | None = None, end_date: date | None = None) -> dict:
        """数据总览"""
        ticket_date = self._date_filter(ServiceTicket, start_date, end_date)
        order_date = self._date_filter(ServiceOrder, start_date, end_date)

        ticket_stmt = select(func.count(ServiceTicket.id))
        if ticket_date is not None:
            ticket_stmt = ticket_stmt.where(ticket_date)
        tickets_total = (await self.db.execute(ticket_stmt)).scalar() or 0

        completed_stmt = select(func.count(ServiceTicket.id)).where(ServiceTicket.status == "completed")
        if ticket_date is not None:
            completed_stmt = completed_stmt.where(ticket_date)
        tickets_completed = (await self.db.execute(completed_stmt)).scalar() or 0
        tickets_active = tickets_total - tickets_completed

        revenue_stmt = select(func.sum(ServiceOrder.pay_amount)).where(
            ServiceOrder.status.in_(["paid", "completed"])
        )
        if order_date is not None:
            revenue_stmt = revenue_stmt.where(order_date)
        revenue = (await self.db.execute(revenue_stmt)).scalar() or 0

        return {
            "tickets_total": tickets_total,
            "tickets_active": tickets_active,
            "tickets_completed": tickets_completed,
            "total_revenue": revenue or 0,
        }

    async def ticket_stats(self, start_date=None, end_date=None) -> dict:
        """工单统计 — 按状态和优先级分布"""
        base = self._date_filter(ServiceTicket, start_date, end_date)

        # 按状态分组
        status_stmt = select(
            ServiceTicket.status, func.count()
        ).group_by(ServiceTicket.status)
        if base is not None:
            status_stmt = status_stmt.where(base)
        status_r = await self.db.execute(status_stmt)
        by_status = {row[0]: row[1] for row in status_r.all()}

        # 按优先级分组
        priority_stmt = select(
            ServiceTicket.priority, func.count()
        ).group_by(ServiceTicket.priority)
        if base is not None:
            priority_stmt = priority_stmt.where(base)
        priority_r = await self.db.execute(priority_stmt)
        by_priority = {row[0]: row[1] for row in priority_r.all()}

        return {
            "by_status": {s.value: by_status.get(s.value, 0) for s in TicketStatus},
            "by_priority": {p.value: by_priority.get(p.value, 0) for p in TicketPriority},
        }

    async def engineer_stats(self, start_date: date | None = None, end_date: date | None = None) -> list[dict]:
        """工程师绩效 — GROUP BY 单次查询"""
        conds = [ServiceTicket.status == "completed"]
        base = self._date_filter(ServiceTicket, start_date, end_date)
        if base is not None:
            conds.append(base)

        stmt = (
            select(
                User.id.label("engineer_id"),
                User.real_name.label("name"),
                func.count(ServiceTicket.id).label("resolved"),
            )
            .join(ServiceTicket, ServiceTicket.assignee_id == User.id)
            .where(User.role == "engineer", and_(*conds))
            .group_by(User.id)
            .order_by(func.count(ServiceTicket.id).desc())
            .limit(20)
        )
        rows = (await self.db.execute(stmt)).all()
        return [{"engineer_id": r.engineer_id, "name": r.name, "resolved": r.resolved} for r in rows]

    async def finance_stats(self, start_date: date | None = None, end_date: date | None = None) -> dict:
        """财务统计"""
        base = self._date_filter(ServiceOrder, start_date, end_date)

        revenue_stmt = select(func.sum(ServiceOrder.pay_amount)).where(
            ServiceOrder.status.in_(["paid", "completed"])
        )
        if base is not None:
            revenue_stmt = revenue_stmt.where(base)
        total_revenue = (await self.db.execute(revenue_stmt)).scalar() or 0

        order_count_stmt = select(func.count(ServiceOrder.id))
        if base is not None:
            order_count_stmt = order_count_stmt.where(base)
        order_count = (await self.db.execute(order_count_stmt)).scalar() or 0

        return {
            "total_revenue": total_revenue or 0,
            "order_count": order_count,
        }
