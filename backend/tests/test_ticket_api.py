"""工单 API 测试"""

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models.base import Base
from app.user.models import User
from app.ticket.models import ServiceTicket, TicketLog, TicketComment, TicketRating, AuditLog, TicketDispatch
from app.auth.utils import hash_password
from app.shared.database import get_db


TEST_DB_URL = "sqlite+aiosqlite://"
_engine = create_async_engine(TEST_DB_URL, echo=False)
_factory = async_sessionmaker(_engine, class_=AsyncSession, expire_on_commit=False)


async def _seed():
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with _factory() as s:
        from sqlalchemy import select
        if (await s.execute(select(User).limit(1))).scalar_one_or_none():
            return
        s.add_all([
            User(username="cus1", real_name="客户A", password_hash=await hash_password("Test123456"), role="customer"),
            User(username="eng1", real_name="张工", password_hash=await hash_password("Test123456"), role="engineer"),
            User(username="adm1", real_name="李管理", password_hash=await hash_password("Test123456"), role="admin"),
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


# ============================================================
@pytest.mark.asyncio
async def test_create_ticket():
    await _seed()
    async with _client() as c:
        token = await _get_token(c, "cus1")
        r = await c.post("/api/v1/tickets", json={"title": "Redis故障", "description": "连接失败"},
                          headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        data = r.json()["data"]
        assert data["status"] == "pending"
        assert data["title"] == "Redis故障"
        assert data["priority"] == "P3"


@pytest.mark.asyncio
async def test_my_tickets():
    await _seed()
    async with _client() as c:
        token = await _get_token(c, "cus1")
        r = await c.get("/api/v1/tickets/my", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        assert "rows" in r.json()["data"]


@pytest.mark.asyncio
async def test_ticket_detail():
    await _seed()
    async with _client() as c:
        token = await _get_token(c, "cus1")
        r = await c.post("/api/v1/tickets", json={"title": "test", "description": "test"},
                          headers={"Authorization": f"Bearer {token}"})
        tid = r.json()["data"]["id"]
        r = await c.get(f"/api/v1/tickets/{tid}", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        assert r.json()["data"]["id"] == tid


@pytest.mark.asyncio
async def test_customer_cannot_view_others_ticket_detail():
    await _seed()
    async with _factory() as s:
        other = (await s.execute(select(User).where(User.username == "cus2"))).scalar_one_or_none()
        if other is None:
            s.add(User(
                username="cus2",
                real_name="Customer B",
                password_hash=await hash_password("Test123456"),
                role="customer",
            ))
            await s.commit()

    async with _client() as c:
        token1 = await _get_token(c, "cus1")
        token2 = await _get_token(c, "cus2")
        r = await c.post("/api/v1/tickets", json={"title": "private", "description": "private"},
                          headers={"Authorization": f"Bearer {token1}"})
        tid = r.json()["data"]["id"]

        r = await c.get(f"/api/v1/tickets/{tid}", headers={"Authorization": f"Bearer {token2}"})
        assert r.status_code == 403


@pytest.mark.asyncio
async def test_cancel_ticket():
    await _seed()
    async with _client() as c:
        token = await _get_token(c, "cus1")
        r = await c.post("/api/v1/tickets", json={"title": "test", "description": "test"},
                          headers={"Authorization": f"Bearer {token}"})
        tid = r.json()["data"]["id"]
        r = await c.post(f"/api/v1/tickets/{tid}/cancel", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        assert r.json()["data"]["status"] == "cancelled"


@pytest.mark.asyncio
async def test_illegal_transition_rejected():
    await _seed()
    async with _client() as c:
        token = await _get_token(c, "cus1")
        r = await c.post("/api/v1/tickets", json={"title": "test", "description": "test"},
                          headers={"Authorization": f"Bearer {token}"})
        tid = r.json()["data"]["id"]
        # pending 不能直接 confirm
        r = await c.post(f"/api/v1/tickets/{tid}/confirm", json={"score": 5},
                          headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 400


@pytest.mark.asyncio
async def test_admin_list():
    await _seed()
    async with _client() as c:
        token = await _get_token(c, "adm1")
        r = await c.get("/api/v1/admin/tickets", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200


@pytest.mark.asyncio
async def test_engineer_cannot_process_others_assigned_ticket():
    await _seed()
    async with _factory() as s:
        eng2 = (await s.execute(select(User).where(User.username == "eng2"))).scalar_one_or_none()
        if eng2 is None:
            s.add(User(
                username="eng2",
                real_name="Engineer B",
                password_hash=await hash_password("Test123456"),
                role="engineer",
            ))
            await s.commit()

    async with _client() as c:
        eng1_token = await _get_token(c, "eng1")
        eng2_token = await _get_token(c, "eng2")

        async with _factory() as s:
            customer = (await s.execute(select(User).where(User.username == "cus1"))).scalar_one()
            eng1 = (await s.execute(select(User).where(User.username == "eng1"))).scalar_one()
            ticket = ServiceTicket(
                title="assigned",
                description="assigned",
                creator_id=customer.id,
                assignee_id=eng1.id,
                status="processing",
            )
            s.add(ticket)
            await s.commit()
            tid = ticket.id

        r = await c.put(f"/api/v1/engineer/tickets/{tid}/process",
                         json={"content": "wrong engineer"},
                         headers={"Authorization": f"Bearer {eng2_token}"})
        assert r.status_code == 403

        r = await c.put(f"/api/v1/engineer/tickets/{tid}/report",
                         json={"content": "wrong engineer", "action": "save"},
                         headers={"Authorization": f"Bearer {eng2_token}"})
        assert r.status_code == 403

        r = await c.put(f"/api/v1/engineer/tickets/{tid}/report",
                         json={"content": "owner engineer", "action": "save"},
                         headers={"Authorization": f"Bearer {eng1_token}"})
        assert r.status_code == 200


@pytest.mark.asyncio
async def test_engineer_detail_requires_assignment_or_dispatch():
    await _seed()
    async with _factory() as s:
        eng2 = (await s.execute(select(User).where(User.username == "eng2"))).scalar_one_or_none()
        if eng2 is None:
            eng2 = User(
                username="eng2",
                real_name="Engineer B",
                password_hash=await hash_password("Test123456"),
                role="engineer",
            )
            s.add(eng2)
            await s.flush()
        customer = (await s.execute(select(User).where(User.username == "cus1"))).scalar_one()
        eng1 = (await s.execute(select(User).where(User.username == "eng1"))).scalar_one()
        ticket = ServiceTicket(
            title="dispatch visible",
            description="dispatch visible",
            creator_id=customer.id,
            assignee_id=None,
            status="quoting",
        )
        s.add(ticket)
        await s.flush()
        s.add(TicketDispatch(ticket_id=ticket.id, engineer_id=eng1.id, status="pending"))
        await s.commit()
        tid = ticket.id

    async with _client() as c:
        eng1_token = await _get_token(c, "eng1")
        eng2_token = await _get_token(c, "eng2")

        r = await c.get(f"/api/v1/engineer/tickets/{tid}",
                         headers={"Authorization": f"Bearer {eng1_token}"})
        assert r.status_code == 200

        r = await c.get(f"/api/v1/engineer/tickets/{tid}",
                         headers={"Authorization": f"Bearer {eng2_token}"})
        assert r.status_code == 403
