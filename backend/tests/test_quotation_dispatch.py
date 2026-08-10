import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.auth.utils import hash_password
from app.models.base import Base
from app.shared.database import get_db
from app.ticket.models import ServiceTicket, TicketDispatch
from app.user.models import User


TEST_DB_URL = "sqlite+aiosqlite://"
_engine = create_async_engine(TEST_DB_URL, echo=False)
_factory = async_sessionmaker(_engine, class_=AsyncSession, expire_on_commit=False)


async def _seed():
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with _factory() as s:
        if (await s.execute(select(User).where(User.username == "cus_dispatch"))).scalar_one_or_none():
            return
        s.add_all([
            User(
                username="cus_dispatch",
                real_name="Customer Dispatch",
                password_hash=await hash_password("Test123456"),
                role="customer",
            ),
            User(
                username="eng_dispatch_a",
                real_name="Engineer Dispatch A",
                password_hash=await hash_password("Test123456"),
                role="engineer",
            ),
            User(
                username="eng_dispatch_b",
                real_name="Engineer Dispatch B",
                password_hash=await hash_password("Test123456"),
                role="engineer",
            ),
        ])
        await s.commit()


async def _get_token(client: AsyncClient, username: str) -> str:
    r = await client.post("/api/v1/auth/login", json={"username": username, "password": "Test123456"})
    return r.json()["data"]["access_token"]


async def _override_db():
    async with _factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


def _client():
    from app.main import app

    app.dependency_overrides[get_db] = _override_db
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


@pytest.mark.asyncio
async def test_quoting_ticket_requires_valid_dispatch_for_main_quotation():
    await _seed()
    async with _factory() as s:
        customer = (await s.execute(select(User).where(User.username == "cus_dispatch"))).scalar_one()
        engineer_a = (await s.execute(select(User).where(User.username == "eng_dispatch_a"))).scalar_one()
        ticket = ServiceTicket(
            title="quote dispatch",
            description="quote dispatch",
            creator_id=customer.id,
            status="quoting",
        )
        s.add(ticket)
        await s.flush()
        dispatch = TicketDispatch(ticket_id=ticket.id, engineer_id=engineer_a.id, status="pending")
        s.add(dispatch)
        await s.commit()
        ticket_id = ticket.id
        dispatch_id = dispatch.id

    async with _client() as c:
        engineer_a_token = await _get_token(c, "eng_dispatch_a")
        engineer_b_token = await _get_token(c, "eng_dispatch_b")

        no_dispatch = await c.post("/api/v1/engineer/quotations", json={
            "ticket_id": ticket_id,
            "service_fee": 1000,
            "repair_fee": 0,
            "parts_fee": 0,
        }, headers={"Authorization": f"Bearer {engineer_a_token}"})
        assert no_dispatch.status_code == 403

        wrong_engineer = await c.post("/api/v1/engineer/quotations", json={
            "ticket_id": ticket_id,
            "dispatch_id": dispatch_id,
            "service_fee": 1000,
            "repair_fee": 0,
            "parts_fee": 0,
        }, headers={"Authorization": f"Bearer {engineer_b_token}"})
        assert wrong_engineer.status_code == 403

        valid_dispatch = await c.post("/api/v1/engineer/quotations", json={
            "ticket_id": ticket_id,
            "dispatch_id": dispatch_id,
            "service_fee": 1000,
            "repair_fee": 0,
            "parts_fee": 0,
        }, headers={"Authorization": f"Bearer {engineer_a_token}"})
        assert valid_dispatch.status_code == 200
        assert valid_dispatch.json()["data"]["status"] == "pending"
