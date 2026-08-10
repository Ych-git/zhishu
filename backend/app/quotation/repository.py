"""报价单数据访问层"""

from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.quotation.models import ServiceQuotation


class QuotationRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, q: ServiceQuotation) -> ServiceQuotation:
        self.db.add(q)
        await self.db.flush()
        return q

    async def get_by_id(self, qid: str) -> ServiceQuotation | None:
        stmt = select(ServiceQuotation).where(ServiceQuotation.id == qid)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id_for_update(self, quotation_id: str) -> ServiceQuotation | None:
        """查询报价单并加行锁（SELECT FOR UPDATE）"""
        stmt = select(ServiceQuotation).where(ServiceQuotation.id == quotation_id).with_for_update()
        r = await self.db.execute(stmt)
        return r.scalar_one_or_none()

    async def get_by_ticket(self, ticket_id: str, qtype: str | None = None) -> list[ServiceQuotation]:
        stmt = select(ServiceQuotation).where(ServiceQuotation.ticket_id == ticket_id)
        if qtype:
            stmt = stmt.where(ServiceQuotation.quotation_type == qtype)
        stmt = stmt.order_by(ServiceQuotation.created_at.desc())
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def save(self, q: ServiceQuotation) -> ServiceQuotation:
        await self.db.flush()
        return q

    async def list_all(self, page: int = 1, size: int = 20, status: str | None = None, ticket_id: str | None = None, creator_id: str | None = None) -> tuple[list[ServiceQuotation], int]:
        offset = (page - 1) * size
        conditions = []
        if status:
            conditions.append(ServiceQuotation.status == status)
        if ticket_id:
            conditions.append(ServiceQuotation.ticket_id == ticket_id)
        if creator_id:
            conditions.append(ServiceQuotation.creator_id == creator_id)

        if conditions:
            where_clause = and_(*conditions)
            count_stmt = select(func.count(ServiceQuotation.id)).where(where_clause)
            stmt = select(ServiceQuotation).where(where_clause).order_by(ServiceQuotation.created_at.desc()).offset(offset).limit(size)
        else:
            count_stmt = select(func.count(ServiceQuotation.id))
            stmt = select(ServiceQuotation).order_by(ServiceQuotation.created_at.desc()).offset(offset).limit(size)

        total = (await self.db.execute(count_stmt)).scalar() or 0
        rows = (await self.db.execute(stmt)).scalars().all()
        return list(rows), total

    async def get_pending_by_ticket(self, ticket_id: str) -> ServiceQuotation | None:
        stmt = (select(ServiceQuotation)
                .where(ServiceQuotation.ticket_id == ticket_id)
                .where(ServiceQuotation.status == "pending"))
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()
