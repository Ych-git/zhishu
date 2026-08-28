import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.auth.utils import hash_password
from app.models.base import Base
from app.outbox.models import OutboxEvent
from app.ticket.models import ServiceTicket
from app.ticket.service import TicketService
from app.user.models import User


TEST_DB_URL = "sqlite+aiosqlite://"
_engine = create_async_engine(TEST_DB_URL, echo=False)
_factory = async_sessionmaker(_engine, class_=AsyncSession, expire_on_commit=False)


@pytest.mark.asyncio
async def test_create_ticket_service_does_not_commit_before_caller():
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    async with _factory() as s:
        user = User(
            username="ticket_tx_customer",
            real_name="Ticket Tx Customer",
            password_hash=await hash_password("Test123456"),
            role="customer",
        )
        s.add(user)
        await s.flush()

        ticket = await TicketService(s).create_ticket(user, "tx", "tx desc")
        ticket_id = ticket.id
        await s.rollback()

    async with _factory() as s:
        stored = (await s.execute(
            select(ServiceTicket).where(ServiceTicket.id == ticket_id)
        )).scalar_one_or_none()
        assert stored is None
        outbox = (await s.execute(
            select(OutboxEvent).where(OutboxEvent.dedup_key == f"ai.diagnose_ticket:{ticket_id}")
        )).scalar_one_or_none()
        assert outbox is None
