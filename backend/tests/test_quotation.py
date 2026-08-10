"""报价模块测试"""

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models.base import Base
from app.user.models import User
from app.ticket.models import ServiceTicket, TicketLog, TicketComment, TicketRating, AuditLog, TicketDispatch
from app.quotation.models import ServiceQuotation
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


async def _create_ticket(client: AsyncClient, token: str, title: str = "test") -> str:
    r = await client.post("/api/v1/tickets", json={"title": title, "description": "desc"},
                          headers={"Authorization": f"Bearer {token}"})
    return r.json()["data"]["id"]


# ============================================================
@pytest.mark.asyncio
async def test_create_quotation():
    await _seed()
    async with _client() as c:
        et = await _get_token(c, "eng1")
        ct = await _get_token(c, "cus1")
        tid = await _create_ticket(c, ct)

        r = await c.post("/api/v1/engineer/quotations", json={
            "ticket_id": tid, "service_fee": 5000, "repair_fee": 3000, "parts_fee": 2000, "remark": "标准报价",
        }, headers={"Authorization": f"Bearer {et}"})
        assert r.status_code == 200
        data = r.json()["data"]
        assert data["total_amount"] == 10000  # 5000+3000+2000 = 100元
        assert data["status"] == "pending"
        assert data["service_fee"] == 5000


@pytest.mark.asyncio
async def test_confirm_and_lock():
    await _seed()
    async with _client() as c:
        et = await _get_token(c, "eng1")
        ct = await _get_token(c, "cus1")
        tid = await _create_ticket(c, ct)

        # 创建报价
        r = await c.post("/api/v1/engineer/quotations", json={
            "ticket_id": tid, "service_fee": 5000, "repair_fee": 0, "parts_fee": 0,
        }, headers={"Authorization": f"Bearer {et}"})
        qid = r.json()["data"]["id"]

        # 客户确认
        r = await c.post(f"/api/v1/client/quotations/{qid}/confirm",
                          headers={"Authorization": f"Bearer {ct}"})
        assert r.status_code == 200
        assert r.json()["data"]["status"] == "confirmed"


@pytest.mark.asyncio
async def test_reject():
    await _seed()
    async with _client() as c:
        et = await _get_token(c, "eng1")
        ct = await _get_token(c, "cus1")
        tid = await _create_ticket(c, ct)

        r = await c.post("/api/v1/engineer/quotations", json={
            "ticket_id": tid, "service_fee": 1000, "repair_fee": 0, "parts_fee": 0,
        }, headers={"Authorization": f"Bearer {et}"})
        qid = r.json()["data"]["id"]

        r = await c.post(f"/api/v1/client/quotations/{qid}/reject",
                          headers={"Authorization": f"Bearer {ct}"})
        assert r.status_code == 200
        assert r.json()["data"]["status"] == "rejected"


@pytest.mark.asyncio
async def test_customer_cannot_confirm_or_reject_others_quotation():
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
        et = await _get_token(c, "eng1")
        owner_token = await _get_token(c, "cus1")
        other_token = await _get_token(c, "cus2")
        tid = await _create_ticket(c, owner_token)

        r = await c.post("/api/v1/engineer/quotations", json={
            "ticket_id": tid, "service_fee": 1000, "repair_fee": 0, "parts_fee": 0,
        }, headers={"Authorization": f"Bearer {et}"})
        qid = r.json()["data"]["id"]

        r = await c.post(f"/api/v1/client/quotations/{qid}/confirm",
                          headers={"Authorization": f"Bearer {other_token}"})
        assert r.status_code == 403

        r = await c.post(f"/api/v1/client/quotations/{qid}/reject",
                          headers={"Authorization": f"Bearer {other_token}"})
        assert r.status_code == 403


@pytest.mark.asyncio
async def test_state_machine():
    from app.common.enums import QuotationStatus as QS
    from app.quotation.state_machine import can_transition, is_terminal

    # 正常流程
    assert can_transition(QS.DRAFT, QS.PENDING)
    assert can_transition(QS.PENDING, QS.CONFIRMED)
    assert can_transition(QS.CONFIRMED, QS.LOCKED)
    assert can_transition(QS.PENDING, QS.REJECTED)
    assert can_transition(QS.PENDING, QS.EXPIRED)
    assert can_transition(QS.DRAFT, QS.EXPIRED)

    # 终态
    assert is_terminal(QS.LOCKED)
    assert is_terminal(QS.REJECTED)
    assert is_terminal(QS.EXPIRED)

    # 非法
    assert not can_transition(QS.LOCKED, QS.PENDING)
    assert not can_transition(QS.CONFIRMED, QS.PENDING)
    assert not can_transition(QS.REJECTED, QS.PENDING)


@pytest.mark.asyncio
async def test_money_validation():
    """金额为0的报价应被拒绝"""
    await _seed()
    async with _client() as c:
        et = await _get_token(c, "eng1")
        ct = await _get_token(c, "cus1")
        tid = await _create_ticket(c, ct)

        r = await c.post("/api/v1/engineer/quotations", json={
            "ticket_id": tid, "service_fee": 0, "repair_fee": 0, "parts_fee": 0,
        }, headers={"Authorization": f"Bearer {et}"})
        assert r.status_code == 400  # BusinessException: 报价金额必须大于0
