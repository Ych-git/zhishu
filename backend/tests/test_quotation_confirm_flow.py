import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.auth.utils import hash_password
from app.models.base import Base
from app.quotation.models import ServiceQuotation
from app.shared.database import get_db
from app.ticket.models import ServiceTicket
from app.user.models import User


TEST_DB_URL = "sqlite+aiosqlite://"
_engine = create_async_engine(TEST_DB_URL, echo=False)
_factory = async_sessionmaker(_engine, class_=AsyncSession, expire_on_commit=False)


async def _seed():
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with _factory() as s:
        if (await s.execute(select(User).where(User.username == "cus_confirm"))).scalar_one_or_none():
            return
        s.add_all([
            User(
                username="cus_confirm",
                real_name="Customer Confirm",
                password_hash=await hash_password("Test123456"),
                role="customer",
            ),
            User(
                username="eng_confirm",
                real_name="Engineer Confirm",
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
@pytest.mark.parametrize("action", ["confirm", "select"])
async def test_quotation_selection_links_order_and_moves_ticket_to_paying(action):
    await _seed()
    async with _factory() as s:
        customer = (await s.execute(select(User).where(User.username == "cus_confirm"))).scalar_one()
        engineer = (await s.execute(select(User).where(User.username == "eng_confirm"))).scalar_one()
        ticket = ServiceTicket(
            title="confirm quotation",
            description="confirm quotation",
            creator_id=customer.id,
            status="quoting",
        )
        s.add(ticket)
        await s.flush()
        quotation = ServiceQuotation(
            ticket_id=ticket.id,
            quotation_no=f"Q-CONFIRM-FLOW-{action}",
            quotation_type="main",
            service_fee=1000,
            repair_fee=0,
            parts_fee=0,
            total_amount=1000,
            creator_id=engineer.id,
            engineer_id=engineer.id,
            status="pending",
        )
        s.add(quotation)
        await s.commit()
        ticket_id = ticket.id
        quotation_id = quotation.id

    async with _client() as c:
        token = await _get_token(c, "cus_confirm")
        r = await c.post(f"/api/v1/client/quotations/{quotation_id}/{action}",
                         headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        order_id = r.json()["data"]["order"]["id"]

    async with _factory() as s:
        ticket = await s.get(ServiceTicket, ticket_id)
        assert ticket.status == "paying"
        assert ticket.order_id == order_id
