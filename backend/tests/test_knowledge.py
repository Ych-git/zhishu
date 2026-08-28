"""知识库 + 文件测试"""

import pytest, io
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models.base import Base
from app.user.models import User
from app.ticket.models import ServiceTicket, TicketLog, TicketComment, TicketRating, AuditLog
from app.knowledge.models import KnowledgeCategory, KnowledgeArticle
from app.outbox.models import OutboxEvent
from app.file.models import FileAttachment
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
            User(username="cus2", real_name="客户B", password_hash=await hash_password("Test123456"), role="customer"),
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


@pytest.mark.asyncio
async def test_create_article():
    await _seed()
    async with _client() as c:
        at = await _get_token(c, "adm1")
        r = await c.post("/api/v1/admin/knowledge", json={
            "title": "Redis连接超时排查", "content": "### 问题描述...", "tags": ["Redis", "连接超时"], "status": 1,
        }, headers={"Authorization": f"Bearer {at}"})
        assert r.status_code == 200
        assert r.json()["data"]["title"] == "Redis连接超时排查"


@pytest.mark.asyncio
async def test_list_and_search():
    await _seed()
    async with _client() as c:
        at = await _get_token(c, "adm1")
        await c.post("/api/v1/admin/knowledge", json={
            "title": "MySQL慢查询优化", "content": "优化索引", "tags": ["MySQL"], "status": 1,
        }, headers={"Authorization": f"Bearer {at}"})

        r = await c.get("/api/v1/knowledge", params={"page": 1, "size": 10})
        assert r.status_code == 200
        assert r.json()["data"]["total"] >= 1

        r = await c.get("/api/v1/knowledge/search", params={"q": "MySQL", "page": 1, "size": 10})
        assert r.status_code == 200
        assert r.json()["data"]["total"] >= 1

        r = await c.get("/api/v1/admin/knowledge", params={"search": "MySQL", "page": 1, "size": 10},
                        headers={"Authorization": f"Bearer {at}"})
        assert r.status_code == 200
        assert r.json()["data"]["total"] >= 1


@pytest.mark.asyncio
async def test_published_article_enqueues_vector_index_lifecycle():
    await _seed()
    async with _client() as c:
        at = await _get_token(c, "adm1")
        headers = {"Authorization": f"Bearer {at}"}
        created = await c.post("/api/v1/admin/knowledge", json={
            "title": "向量索引生命周期",
            "content": "第一版内容",
            "status": 1,
        }, headers=headers)
        assert created.status_code == 200
        article_id = created.json()["data"]["id"]

        updated = await c.put(f"/api/v1/admin/knowledge/{article_id}", json={
            "content": "第二版内容",
        }, headers=headers)
        assert updated.status_code == 200
        assert updated.json()["data"]["current_version"] == 2

        deleted = await c.delete(f"/api/v1/admin/knowledge/{article_id}", headers=headers)
        assert deleted.status_code == 200

    async with _factory() as session:
        events = list((await session.execute(select(OutboxEvent))).scalars())
        article_events = [event for event in events if event.payload.get("article_id") == article_id]
        assert [event.event_type for event in article_events] == [
            "knowledge.index_article",
            "knowledge.index_article",
            "knowledge.delete_article",
        ]

@pytest.mark.asyncio
async def test_file_upload():
    await _seed()
    async with _client() as c:
        ct = await _get_token(c, "cus1")
        f = io.BytesIO(b"test file content")
        r = await c.post("/api/v1/files/upload", files={"file": ("unsafe.html", f, "text/plain")},
                          headers={"Authorization": f"Bearer {ct}"})
        assert r.status_code == 200
        assert r.json()["data"]["file_name"] == "unsafe.html"
        assert r.json()["data"]["oss_key"].endswith(".txt")
        file_id = r.json()["data"]["id"]

        outsider_token = await _get_token(c, "cus2")
        outsider_headers = {"Authorization": f"Bearer {outsider_token}"}
        assert (await c.get(f"/api/v1/files/{file_id}", headers=outsider_headers)).status_code == 403
        assert (await c.delete(f"/api/v1/files/{file_id}", headers=outsider_headers)).status_code == 403

        unauthenticated = await c.get("/api/v1/files/by-ticket/not-a-ticket")
        assert unauthenticated.status_code == 422


@pytest.mark.asyncio
async def test_file_upload_ticket_scope():
    await _seed()
    async with _client() as c:
        ct = await _get_token(c, "cus1")
        headers = {"Authorization": f"Bearer {ct}"}
        ticket = await c.post(
            "/api/v1/tickets",
            json={"title": "附件权限", "description": "scope"},
            headers=headers,
        )
        ticket_id = ticket.json()["data"]["id"]
        forged = await c.post(
            "/api/v1/files/upload",
            data={"ticket_id": "not-a-ticket"},
            files={"file": ("x.txt", io.BytesIO(b"safe"), "text/plain")},
            headers=headers,
        )
        assert forged.status_code == 400
