"""全链路集成测试 — 报障→报价→支付→处理→验收 完整流程"""

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models.base import Base
from app.user.models import User
from app.ticket.models import ServiceTicket, TicketLog, TicketComment, TicketRating, AuditLog
from app.quotation.models import ServiceQuotation
from app.order.models import ServiceOrder, PaymentRecord
from app.knowledge.models import KnowledgeCategory, KnowledgeArticle
from app.file.models import FileAttachment
from app.ai.models import AITask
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


async def _token(c: AsyncClient, u: str) -> str:
    r = await c.post("/api/v1/auth/login", json={"username": u, "password": "Test123456"})
    return r.json()["data"]["access_token"]


# ============================================================
# 全链路：报障 → 报价 → 订单 → 支付 → 处理 → 验收 → 总结
# ============================================================
@pytest.mark.asyncio
async def test_full_flow():
    """标准全链路：客户报障 → 工程师报价 → 客户确认支付 → 工程师处理 → 客户验收"""
    await _seed()
    async with _client() as c:
        ct = await _token(c, "cus1")
        et = await _token(c, "eng1")
        at = await _token(c, "adm1")

        # Step 1: 客户提交工单
        r = await c.post("/api/v1/tickets", json={"title": "Redis连接失败", "description": "生产环境Redis无法连接"},
                          headers={"Authorization": f"Bearer {ct}"})
        assert r.status_code == 200
        tid = r.json()["data"]["id"]
        assert r.json()["data"]["status"] == "pending"

        # Step 2: AI 诊断
        r = await c.post("/api/v1/ai/diagnosis", json={"ticket_id": tid, "title": "Redis连接失败", "description": "无法连接"},
                          headers={"Authorization": f"Bearer {ct}"})
        assert r.status_code == 200
        assert "category" in r.json()["data"]

        # Step 3: 工程师创建报价
        r = await c.post("/api/v1/engineer/quotations", json={
            "ticket_id": tid, "service_fee": 10000, "repair_fee": 5000, "parts_fee": 0,
        }, headers={"Authorization": f"Bearer {et}"})
        assert r.status_code == 200
        qid = r.json()["data"]["id"]
        assert r.json()["data"]["total_amount"] == 15000  # 150元

        # Step 4: 客户确认报价
        r = await c.post(f"/api/v1/client/quotations/{qid}/confirm", headers={"Authorization": f"Bearer {ct}"})
        assert r.status_code == 200
        assert r.json()["data"]["status"] == "confirmed"

        # Step 5: 创建订单
        r = await c.post("/api/v1/client/orders", json={"quotation_id": qid},
                          headers={"Authorization": f"Bearer {ct}"})
        assert r.status_code == 200
        oid = r.json()["data"]["id"]
        assert r.json()["data"]["status"] == "pending"

        # Step 6: 发起支付
        r = await c.post(f"/api/v1/payment/create/{oid}", json={"channel": "wechat"},
                          headers={"Authorization": f"Bearer {ct}"})
        assert r.status_code == 200
        pay_no = r.json()["data"]["pay_no"]

        # Step 7: Mock 支付回调
        r = await c.post("/api/v1/payment/callback/wechat", json={
            "pay_no": pay_no, "amount": 15000, "transaction_id": "txn_001",
        })
        assert r.status_code == 200
        assert r.json()["data"]["status"] == "paid"

        # Step 8: 支付成功后工单已在 processing，工程师直接处理
        r = await c.get(f"/api/v1/tickets/{tid}", headers={"Authorization": f"Bearer {et}"})
        assert r.status_code == 200
        assert r.json()["data"]["status"] == "processing"

        # Step 9: 工程师提交处理日志
        r = await c.put(f"/api/v1/engineer/tickets/{tid}/process", json={"content": "已排查Redis配置，调整连接池参数"},
                          headers={"Authorization": f"Bearer {et}"})
        assert r.status_code == 200

        # Step 10: 工程师提交确认
        r = await c.put(f"/api/v1/engineer/tickets/{tid}/submit", json={"summary": "调大连接池，重启服务后恢复"},
                          headers={"Authorization": f"Bearer {et}"})
        assert r.status_code == 200
        assert r.json()["data"]["status"] == "confirming"

        # Step 11: 客户验收评分
        r = await c.post(f"/api/v1/tickets/{tid}/confirm", json={"score": 5, "comment": "处理及时"},
                          headers={"Authorization": f"Bearer {ct}"})
        assert r.status_code == 200
        assert r.json()["data"]["status"] == "completed"

        # Step 12: AI 工单总结
        r = await c.post(f"/api/v1/ai/summary/{tid}", json={"description": "Redis故障"},
                          headers={"Authorization": f"Bearer {ct}"})
        assert r.status_code == 200
        assert "similarity_score" in r.json()["data"]

        # Step 13: 统计验证
        r = await c.get("/api/v1/admin/statistics/overview", headers={"Authorization": f"Bearer {at}"})
        assert r.status_code == 200
        assert r.json()["data"]["tickets_completed"] >= 1


# ============================================================
async def _force_status(ticket_id: str, status: str):
    async with _factory() as s:
        from sqlalchemy import update
        await s.execute(update(ServiceTicket).where(ServiceTicket.id == ticket_id).values(status=status))
        await s.commit()
