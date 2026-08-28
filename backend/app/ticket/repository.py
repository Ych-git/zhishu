"""工单数据访问层"""

from datetime import datetime
from typing import Sequence

from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.ticket.models import ServiceTicket, TicketLog, TicketComment, TicketRating, TicketDispatch


class TicketRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, ticket: ServiceTicket) -> ServiceTicket:
        self.db.add(ticket)
        await self.db.flush()
        return ticket

    async def get_by_id(self, ticket_id: str, load_relations: bool = False) -> ServiceTicket | None:
        stmt = select(ServiceTicket).where(ServiceTicket.id == ticket_id)
        if load_relations:
            stmt = stmt.options(selectinload(ServiceTicket.logs), selectinload(ServiceTicket.comments))
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id_for_update(self, ticket_id: str) -> ServiceTicket | None:
        """查询工单并加行锁（SELECT FOR UPDATE）"""
        stmt = select(ServiceTicket).where(ServiceTicket.id == ticket_id).with_for_update()
        r = await self.db.execute(stmt)
        return r.scalar_one_or_none()

    async def get_by_creator(
        self,
        user_id: str,
        page: int = 1,
        size: int = 20,
        status: str | None = None,
        search: str | None = None,
    ) -> tuple[list[ServiceTicket], int]:
        offset = (page - 1) * size
        conditions = [ServiceTicket.creator_id == user_id]
        if status:
            conditions.append(ServiceTicket.status == status)
        if search:
            conditions.append(or_(
                ServiceTicket.title.contains(search),
                ServiceTicket.description.contains(search),
            ))
        where_clause = and_(*conditions)
        count_stmt = select(func.count(ServiceTicket.id)).where(where_clause)
        total = (await self.db.execute(count_stmt)).scalar() or 0
        stmt = (select(ServiceTicket).where(where_clause)
                .order_by(ServiceTicket.created_at.desc()).offset(offset).limit(size))
        rows = (await self.db.execute(stmt)).scalars().all()
        return list(rows), total

    async def get_by_assignee(self, user_id: str, page: int = 1, size: int = 20, status: str | None = None, priority: str | None = None, search: str | None = None) -> tuple[list[ServiceTicket], int]:
        offset = (page - 1) * size
        conditions = [ServiceTicket.assignee_id == user_id]
        if status:
            conditions.append(ServiceTicket.status == status)
        if priority:
            conditions.append(ServiceTicket.priority == priority)
        if search:
            from app.shared.es_sync import search_index
            es_result = await search_index("tickets", search, ["title^2", "description"], from_=0, size=100)
            if es_result["total"] > 0:
                search_ids = [item["id"] for item in es_result["items"]]
                conditions.append(ServiceTicket.id.in_(search_ids))
            else:
                # MySQL 降级
                conditions.append(or_(
                    ServiceTicket.title.contains(search),
                    ServiceTicket.description.contains(search),
                ))
        where_clause = and_(*conditions)
        count_stmt = select(func.count(ServiceTicket.id)).where(where_clause)
        total = (await self.db.execute(count_stmt)).scalar() or 0
        stmt = (select(ServiceTicket).where(where_clause)
                .order_by(ServiceTicket.created_at.desc()).offset(offset).limit(size))
        rows = (await self.db.execute(stmt)).scalars().all()
        return list(rows), total

    async def get_by_dispatch(self, engineer_id: str, page: int = 1, size: int = 20) -> tuple[list[ServiceTicket], int]:
        """返回工程师有 pending dispatch 的工单（待报价）"""
        offset = (page - 1) * size
        where_clause = and_(
            TicketDispatch.engineer_id == engineer_id,
            TicketDispatch.status == "pending",
            ServiceTicket.id == TicketDispatch.ticket_id,
        )
        count_stmt = select(func.count(func.distinct(ServiceTicket.id))).where(where_clause)
        total = (await self.db.execute(count_stmt)).scalar() or 0
        stmt = (select(ServiceTicket).where(where_clause).distinct()
                .order_by(ServiceTicket.created_at.desc()).offset(offset).limit(size))
        rows = (await self.db.execute(stmt)).scalars().all()
        return list(rows), total

    async def list_all(
        self, status: str | None = None, priority: str | None = None, page: int = 1, size: int = 20, search: str | None = None
    ) -> tuple[list[ServiceTicket], int]:
        offset = (page - 1) * size
        conditions = []
        if status:
            conditions.append(ServiceTicket.status == status)
        if priority:
            conditions.append(ServiceTicket.priority == priority)
        if search:
            from app.shared.es_sync import search_index
            es_result = await search_index("tickets", search, ["title^2", "description"], from_=0, size=100)
            if es_result["total"] > 0:
                search_ids = [item["id"] for item in es_result["items"]]
                conditions.append(ServiceTicket.id.in_(search_ids))
            else:
                # MySQL 降级
                conditions.append(or_(
                    ServiceTicket.title.contains(search),
                    ServiceTicket.description.contains(search),
                ))
        count_stmt = select(func.count(ServiceTicket.id))
        if conditions:
            count_stmt = count_stmt.where(and_(*conditions))
        total = (await self.db.execute(count_stmt)).scalar() or 0
        stmt = select(ServiceTicket)
        if conditions:
            stmt = stmt.where(and_(*conditions))
        stmt = stmt.order_by(ServiceTicket.created_at.desc()).offset(offset).limit(size)
        rows = (await self.db.execute(stmt)).scalars().all()
        return list(rows), total

    async def save(self, ticket: ServiceTicket) -> ServiceTicket:
        await self.db.flush()
        return ticket


class TicketLogRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, log: TicketLog) -> TicketLog:
        self.db.add(log)
        await self.db.flush()
        return log


class TicketCommentRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, comment: TicketComment) -> TicketComment:
        self.db.add(comment)
        await self.db.flush()
        return comment

    async def get_by_ticket(self, ticket_id: str) -> list[TicketComment]:
        stmt = select(TicketComment).where(TicketComment.ticket_id == ticket_id).order_by(TicketComment.created_at)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())


class TicketRatingRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, rating: TicketRating) -> TicketRating:
        self.db.add(rating)
        await self.db.flush()
        return rating


class TicketDispatchRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, dispatch: "TicketDispatch") -> "TicketDispatch":
        self.db.add(dispatch)
        await self.db.flush()
        return dispatch

    async def get_by_ticket(self, ticket_id: str) -> list["TicketDispatch"]:
        from app.ticket.models import TicketDispatch
        stmt = select(TicketDispatch).where(TicketDispatch.ticket_id == ticket_id).order_by(TicketDispatch.created_at)
        r = await self.db.execute(stmt)
        return list(r.scalars().all())

    async def get_by_engineer(self, engineer_id: str, status: str | None = None) -> list["TicketDispatch"]:
        from app.ticket.models import TicketDispatch
        from sqlalchemy.orm import selectinload
        stmt = (select(TicketDispatch)
                .where(TicketDispatch.engineer_id == engineer_id)
                .options(selectinload(TicketDispatch.ticket)))
        if status:
            stmt = stmt.where(TicketDispatch.status == status)
        stmt = stmt.order_by(TicketDispatch.created_at.desc())
        r = await self.db.execute(stmt)
        return list(r.scalars().all())

    async def get_pending_expired(self) -> list["TicketDispatch"]:
        from datetime import datetime
        from app.ticket.models import TicketDispatch
        stmt = select(TicketDispatch).where(
            TicketDispatch.status == "pending",
            TicketDispatch.expire_time.isnot(None),
            TicketDispatch.expire_time < datetime.now(),
        )
        r = await self.db.execute(stmt)
        return list(r.scalars().all())

    async def save(self, dispatch: "TicketDispatch") -> "TicketDispatch":
        await self.db.flush()
        return dispatch

    async def bulk_update_status(self, ticket_id: str, from_status: str, to_status: str):
        from app.ticket.models import TicketDispatch
        from sqlalchemy import update
        await self.db.execute(
            update(TicketDispatch)
            .where(TicketDispatch.ticket_id == ticket_id, TicketDispatch.status == from_status)
            .values(status=to_status)
        )
