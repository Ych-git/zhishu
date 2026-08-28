"""AI + 统计测试"""

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models.base import Base
from app.user.models import User, EngineerProfile
from app.ticket.models import ServiceTicket, TicketLog, TicketComment, TicketRating, TicketDispatch, AuditLog
from app.order.models import ServiceOrder, PaymentRecord
from app.quotation.models import ServiceQuotation
from app.ai.models import AITask  # noqa: F401 — 注册到 Base.metadata 以创建表
from app.ai.mock_backend import MockAIBackend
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


async def _override_db():
    async with _factory() as session:
        try: yield session; await session.commit()
        except: await session.rollback(); raise


def _client():
    from app.main import app
    app.dependency_overrides[get_db] = _override_db
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


async def _get_token(client: AsyncClient, u: str) -> str:
    r = await client.post("/api/v1/auth/login", json={"username": u, "password": "Test123456"})
    return r.json()["data"]["access_token"]


# ============================================================

@pytest.fixture(autouse=True)
def _force_mock_ai():
    """强制使用本地 Mock，避免测试依赖外部模型 API。"""
    import app.ai.service as ai_svc
    ai_svc.client = MockAIBackend()


@pytest.mark.asyncio
async def test_ai_diagnosis():
    await _seed()
    async with _client() as c:
        ct = await _get_token(c, "cus1")
        r = await c.post("/api/v1/tickets", json={"title": "test", "description": "desc"},
                          headers={"Authorization": f"Bearer {ct}"})
        tid = r.json()["data"]["id"]
        r = await c.post("/api/v1/ai/diagnosis", json={
            "ticket_id": tid, "title": "Redis连接失败", "description": "无法连接Redis"
        }, headers={"Authorization": f"Bearer {ct}"})
        assert r.status_code == 200
        assert "category" in r.json()["data"]


@pytest.mark.asyncio
async def test_ai_diagnosis_degraded_result_can_retry(monkeypatch):
    class FailingAIBackend:
        async def run_diagnosis(self, title: str, description: str, attachments: list | None = None) -> dict:
            raise RuntimeError("ai backend down")

    await _seed()
    import app.ai.service as ai_svc

    async with _client() as c:
        ct = await _get_token(c, "cus1")
        r = await c.post("/api/v1/tickets", json={"title": "retry", "description": "desc"},
                          headers={"Authorization": f"Bearer {ct}"})
        tid = r.json()["data"]["id"]

        monkeypatch.setattr(ai_svc, "client", FailingAIBackend())
        r = await c.post("/api/v1/ai/diagnosis", json={
            "ticket_id": tid, "title": "Redis down", "description": "cannot connect"
        }, headers={"Authorization": f"Bearer {ct}"})
        assert r.status_code == 200
        assert r.json()["data"]["degraded"] is True

        monkeypatch.setattr(ai_svc, "client", MockAIBackend())
        r = await c.post("/api/v1/ai/diagnosis", json={
            "ticket_id": tid, "title": "Redis down", "description": "cannot connect"
        }, headers={"Authorization": f"Bearer {ct}"})
        assert r.status_code == 200
        assert not r.json()["data"].get("degraded")

    async with _factory() as s:
        ticket = (await s.execute(select(ServiceTicket).where(ServiceTicket.id == tid))).scalar_one()
        assert not ticket.ai_analysis.get("degraded")
        failed_task = (await s.execute(
            select(AITask).where(AITask.business_id == tid, AITask.status == 2)
        )).scalar_one_or_none()
        assert failed_task is not None


@pytest.mark.asyncio
async def test_ai_degraded_backfill_survives_later_rollback(monkeypatch):
    class FailingAIBackend:
        async def run_diagnosis(self, title: str, description: str, attachments: list | None = None) -> dict:
            raise RuntimeError("ai backend down")

    await _seed()
    import app.ai.service as ai_svc
    monkeypatch.setattr(ai_svc, "client", FailingAIBackend())

    async with _factory() as s:
        customer = (await s.execute(select(User).where(User.username == "cus1"))).scalar_one()
        ticket = ServiceTicket(
            title="degraded commit",
            description="desc",
            creator_id=customer.id,
            status="quoted",
            priority="P3",
        )
        s.add(ticket)
        await s.flush()
        tid = ticket.id

        from app.ai.service import AIService
        result = await AIService(s).diagnosis(tid, ticket.title, ticket.description)
        assert result["degraded"] is True

        await s.rollback()

    async with _factory() as s:
        ticket = (await s.execute(select(ServiceTicket).where(ServiceTicket.id == tid))).scalar_one()
        assert ticket.ai_analysis["degraded"] is True
        failed_task = (await s.execute(
            select(AITask).where(AITask.business_id == tid, AITask.status == 2)
        )).scalar_one_or_none()
        assert failed_task is not None


@pytest.mark.asyncio
async def test_dispatch_zero_load_engineer_does_not_divide_by_zero(monkeypatch):
    async def noop(*args, **kwargs):
        return None

    await _seed()
    async with _factory() as s:
        customer = (await s.execute(select(User).where(User.username == "cus1"))).scalar_one()
        engineer = (await s.execute(select(User).where(User.username == "eng1"))).scalar_one()
        profile = (await s.execute(
            select(EngineerProfile).where(EngineerProfile.user_id == engineer.id)
        )).scalar_one_or_none()
        if profile is None:
            s.add(EngineerProfile(
                user_id=engineer.id,
                skill_tags='["system"]',
                rating=5.0,
                avg_resolve_time=60,
            ))

        ticket = ServiceTicket(
            title="dispatch",
            description="zero load",
            creator_id=customer.id,
            status="quoting",
            priority="P3",
            category="system",
        )
        s.add(ticket)
        await s.flush()

        from app.ai.service import AIService
        dispatches = await AIService(s).dispatch_to_engineers(ticket.id, "system", "P3")

        assert len(dispatches) == 1
        assert dispatches[0].engineer_id == engineer.id
        stored = (await s.execute(
            select(TicketDispatch).where(TicketDispatch.ticket_id == ticket.id)
        )).scalars().all()
        assert len(stored) == 1


@pytest.mark.asyncio
async def test_ai_rag():
    await _seed()
    async with _client() as c:
        ct = await _get_token(c, "cus1")
        r = await c.post("/api/v1/ai/rag/query", json={"query": "Redis连接超时怎么办"},
                          headers={"Authorization": f"Bearer {ct}"})
        assert r.status_code == 200
        assert "solution" in r.json()["data"]


@pytest.mark.asyncio
async def test_ai_summary():
    await _seed()
    async with _client() as c:
        ct = await _get_token(c, "cus1")
        r = await c.post("/api/v1/tickets", json={"title": "test", "description": "desc"},
                          headers={"Authorization": f"Bearer {ct}"})
        tid = r.json()["data"]["id"]
        r = await c.post(f"/api/v1/ai/summary/{tid}", json={"description": "故障描述"},
                          headers={"Authorization": f"Bearer {ct}"})
        assert r.status_code == 200
        assert "similarity_score" in r.json()["data"]


@pytest.mark.asyncio
async def test_ai_ticket_scope_and_task_history_permissions():
    await _seed()
    async with _client() as c:
        customer_token = await _get_token(c, "cus1")
        engineer_token = await _get_token(c, "eng1")
        admin_token = await _get_token(c, "adm1")
        customer_headers = {"Authorization": f"Bearer {customer_token}"}
        engineer_headers = {"Authorization": f"Bearer {engineer_token}"}
        admin_headers = {"Authorization": f"Bearer {admin_token}"}

        created = await c.post(
            "/api/v1/tickets",
            json={"title": "scoped", "description": "private ticket"},
            headers=customer_headers,
        )
        ticket_id = created.json()["data"]["id"]

        forbidden = await c.post(
            "/api/v1/ai/diagnosis",
            json={"ticket_id": ticket_id, "title": "forged", "description": "forged"},
            headers=engineer_headers,
        )
        assert forbidden.status_code == 403

        forbidden = await c.post(
            f"/api/v1/ai/summary/{ticket_id}",
            json={"description": "forged"},
            headers=engineer_headers,
        )
        assert forbidden.status_code == 403

        assert (await c.get("/api/v1/ai/tasks", headers=customer_headers)).status_code == 403
        history = await c.get("/api/v1/ai/tasks", headers=admin_headers)
        assert history.status_code == 200
        assert isinstance(history.json()["data"]["rows"], list)


@pytest.mark.asyncio
async def test_statistics():
    await _seed()
    async with _client() as c:
        at = await _get_token(c, "adm1")
        r = await c.get("/api/v1/admin/statistics/overview", headers={"Authorization": f"Bearer {at}"})
        assert r.status_code == 200
        assert "tickets_total" in r.json()["data"]

        r = await c.get("/api/v1/admin/statistics/ticket", headers={"Authorization": f"Bearer {at}"})
        assert r.status_code == 200

        r = await c.get("/api/v1/admin/statistics/finance", headers={"Authorization": f"Bearer {at}"})
        assert r.status_code == 200
