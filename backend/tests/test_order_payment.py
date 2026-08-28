"""订单+支付 集成测试"""

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models.base import Base
from app.user.models import User
from app.ticket.models import ServiceTicket, TicketLog, TicketComment, TicketRating, AuditLog
from app.quotation.models import ServiceQuotation
from app.order.models import ServiceOrder, PaymentRecord
from app.outbox.models import OutboxEvent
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
async def test_create_order_from_quotation():
    await _seed()
    async with _client() as c:
        ct = await _get_token(c, "cus1")
        et = await _get_token(c, "eng1")

        # 创建工单
        r = await c.post("/api/v1/tickets", json={"title": "test", "description": "desc"},
                          headers={"Authorization": f"Bearer {ct}"})
        tid = r.json()["data"]["id"]

        # 创建报价
        r = await c.post("/api/v1/engineer/quotations", json={
            "ticket_id": tid, "service_fee": 10000, "repair_fee": 0, "parts_fee": 0,
        }, headers={"Authorization": f"Bearer {et}"})
        qid = r.json()["data"]["id"]
        assert r.json()["data"]["total_amount"] == 10000  # 100元

        # 确认报价
        await c.post(f"/api/v1/client/quotations/{qid}/confirm", headers={"Authorization": f"Bearer {ct}"})

        # 创建订单
        r = await c.post("/api/v1/client/orders", json={"quotation_id": qid},
                          headers={"Authorization": f"Bearer {ct}"})
        assert r.status_code == 200
        data = r.json()["data"]
        assert data["status"] == "pending"
        assert data["total_amount"] == 10000
        oid = data["id"]

        return oid


@pytest.mark.asyncio
async def test_payment_flow():
    await _seed()
    async with _client() as c:
        ct = await _get_token(c, "cus1")
        et = await _get_token(c, "eng1")

        # 准备订单
        r = await c.post("/api/v1/tickets", json={"title": "test", "description": "desc"},
                          headers={"Authorization": f"Bearer {ct}"})
        tid = r.json()["data"]["id"]
        r = await c.post("/api/v1/engineer/quotations", json={
            "ticket_id": tid, "service_fee": 5000, "repair_fee": 0, "parts_fee": 0,
        }, headers={"Authorization": f"Bearer {et}"})
        qid = r.json()["data"]["id"]
        await c.post(f"/api/v1/client/quotations/{qid}/confirm", headers={"Authorization": f"Bearer {ct}"})
        r = await c.post("/api/v1/client/orders", json={"quotation_id": qid},
                          headers={"Authorization": f"Bearer {ct}"})
        oid = r.json()["data"]["id"]

        # 发起支付
        r = await c.post(f"/api/v1/payment/create/{oid}", json={"channel": "wechat"},
                          headers={"Authorization": f"Bearer {ct}"})
        assert r.status_code == 200
        pay_no = r.json()["data"]["pay_no"]

        # Mock 支付回调
        r = await c.post("/api/v1/payment/callback/wechat", json={
            "pay_no": pay_no, "amount": 5000, "transaction_id": "txn_mock_001",
        })
        assert r.status_code == 200

        # 验证订单已支付
        r = await c.get(f"/api/v1/client/orders/{oid}", headers={"Authorization": f"Bearer {ct}"})
        assert r.json()["data"]["status"] == "paid"


@pytest.mark.asyncio
async def test_customer_cannot_view_others_order_detail():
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
        ct = await _get_token(c, "cus1")
        other_token = await _get_token(c, "cus2")
        et = await _get_token(c, "eng1")

        r = await c.post("/api/v1/tickets", json={"title": "private order", "description": "desc"},
                          headers={"Authorization": f"Bearer {ct}"})
        tid = r.json()["data"]["id"]
        r = await c.post("/api/v1/engineer/quotations", json={
            "ticket_id": tid, "service_fee": 5000, "repair_fee": 0, "parts_fee": 0,
        }, headers={"Authorization": f"Bearer {et}"})
        qid = r.json()["data"]["id"]
        await c.post(f"/api/v1/client/quotations/{qid}/confirm", headers={"Authorization": f"Bearer {ct}"})
        r = await c.post("/api/v1/client/orders", json={"quotation_id": qid},
                          headers={"Authorization": f"Bearer {ct}"})
        oid = r.json()["data"]["id"]

        r = await c.get(f"/api/v1/client/orders/{oid}", headers={"Authorization": f"Bearer {other_token}"})
        assert r.status_code == 403
        r = await c.get(f"/api/v1/payment/status/{oid}", headers={"Authorization": f"Bearer {other_token}"})
        assert r.status_code == 403
        r = await c.get(f"/api/v1/payment/status/{oid}", headers={"Authorization": f"Bearer {ct}"})
        assert r.status_code == 200


@pytest.mark.asyncio
async def test_payment_idempotent():
    """重复回调应幂等"""
    await _seed()
    async with _client() as c:
        ct = await _get_token(c, "cus1")
        et = await _get_token(c, "eng1")

        r = await c.post("/api/v1/tickets", json={"title": "test", "description": "desc"},
                          headers={"Authorization": f"Bearer {ct}"})
        tid = r.json()["data"]["id"]
        r = await c.post("/api/v1/engineer/quotations", json={
            "ticket_id": tid, "service_fee": 3000, "repair_fee": 0, "parts_fee": 0,
        }, headers={"Authorization": f"Bearer {et}"})
        qid = r.json()["data"]["id"]
        await c.post(f"/api/v1/client/quotations/{qid}/confirm", headers={"Authorization": f"Bearer {ct}"})
        r = await c.post("/api/v1/client/orders", json={"quotation_id": qid},
                          headers={"Authorization": f"Bearer {ct}"})
        oid = r.json()["data"]["id"]

        r = await c.post(f"/api/v1/payment/create/{oid}", json={"channel": "wechat"},
                          headers={"Authorization": f"Bearer {ct}"})
        pay_no = r.json()["data"]["pay_no"]

        # 第一次回调
        await c.post("/api/v1/payment/callback/wechat", json={
            "pay_no": pay_no, "amount": 3000, "transaction_id": "txn_001",
        })
        # 第二次重复回调
        r = await c.post("/api/v1/payment/callback/wechat", json={
            "pay_no": pay_no, "amount": 3000, "transaction_id": "txn_001",
        })
        assert r.status_code == 200  # 幂等成功
        assert r.json()["data"]["status"] == "paid"


@pytest.mark.asyncio
async def test_amount_mismatch_rejected():
    """支付金额与服务端不一致应被拒绝"""
    await _seed()
    async with _client() as c:
        ct = await _get_token(c, "cus1")
        et = await _get_token(c, "eng1")

        r = await c.post("/api/v1/tickets", json={"title": "test", "description": "desc"},
                          headers={"Authorization": f"Bearer {ct}"})
        tid = r.json()["data"]["id"]
        r = await c.post("/api/v1/engineer/quotations", json={
            "ticket_id": tid, "service_fee": 5000, "repair_fee": 0, "parts_fee": 0,
        }, headers={"Authorization": f"Bearer {et}"})
        qid = r.json()["data"]["id"]
        await c.post(f"/api/v1/client/quotations/{qid}/confirm", headers={"Authorization": f"Bearer {ct}"})
        r = await c.post("/api/v1/client/orders", json={"quotation_id": qid},
                          headers={"Authorization": f"Bearer {ct}"})
        oid = r.json()["data"]["id"]

        r = await c.post(f"/api/v1/payment/create/{oid}", json={"channel": "wechat"},
                          headers={"Authorization": f"Bearer {ct}"})
        pay_no = r.json()["data"]["pay_no"]

        # 篡改金额
        r = await c.post("/api/v1/payment/callback/wechat", json={
            "pay_no": pay_no, "amount": 100,  # should be 5000
        })
        assert r.status_code == 400


@pytest.mark.asyncio
async def test_payment_callback_falls_back_when_redis_lock_unavailable(monkeypatch):
    class BrokenRedis:
        async def set(self, *args, **kwargs):
            raise RuntimeError("redis down")

        async def eval(self, *args, **kwargs):
            raise RuntimeError("redis down")

    async def noop_publish(*args, **kwargs):
        return None

    await _seed()
    monkeypatch.setattr("app.payment.service.redis_client", BrokenRedis())

    async with _factory() as s:
        customer = (await s.execute(select(User).where(User.username == "cus1"))).scalar_one()
        engineer = (await s.execute(select(User).where(User.username == "eng1"))).scalar_one()
        ticket = ServiceTicket(
            title="redis lock fallback",
            description="desc",
            creator_id=customer.id,
            status="paying",
            priority="P3",
        )
        s.add(ticket)
        await s.flush()
        quotation = ServiceQuotation(
            ticket_id=ticket.id,
            quotation_no="Q-REDIS-FALLBACK",
            quotation_type="main",
            service_fee=1000,
            repair_fee=0,
            parts_fee=0,
            total_amount=1000,
            creator_id=engineer.id,
            status="confirmed",
        )
        s.add(quotation)
        await s.flush()
        order = ServiceOrder(
            order_no="ORD-REDIS-FALLBACK",
            ticket_id=ticket.id,
            quotation_id=quotation.id,
            customer_id=customer.id,
            total_amount=1000,
            status="pending",
        )
        s.add(order)
        await s.flush()
        record = PaymentRecord(
            order_id=order.id,
            pay_no="PAY-REDIS-FALLBACK",
            amount=1000,
            channel="wechat",
            trade_no="prepay",
            status="processing",
        )
        s.add(record)
        await s.flush()

        from app.payment.service import PaymentService
        paid_order = await PaymentService(s).handle_callback("wechat", {
            "pay_no": record.pay_no,
            "amount": 1000,
            "transaction_id": "txn-redis-fallback",
        })
        assert paid_order.status == "paid"
        assert record.status == "success"


@pytest.mark.asyncio
async def test_payment_success_event_persisted_with_commit(monkeypatch):
    class BrokenRedis:
        async def set(self, *args, **kwargs):
            raise RuntimeError("redis down")

        async def eval(self, *args, **kwargs):
            raise RuntimeError("redis down")

    await _seed()
    monkeypatch.setattr("app.payment.service.redis_client", BrokenRedis())

    async with _factory() as s:
        customer = (await s.execute(select(User).where(User.username == "cus1"))).scalar_one()
        engineer = (await s.execute(select(User).where(User.username == "eng1"))).scalar_one()
        ticket = ServiceTicket(
            title="commit before event",
            description="desc",
            creator_id=customer.id,
            status="paying",
            priority="P3",
        )
        s.add(ticket)
        await s.flush()
        quotation = ServiceQuotation(
            ticket_id=ticket.id,
            quotation_no="Q-COMMIT-BEFORE-EVENT",
            quotation_type="main",
            service_fee=1000,
            repair_fee=0,
            parts_fee=0,
            total_amount=1000,
            creator_id=engineer.id,
            status="confirmed",
        )
        s.add(quotation)
        await s.flush()
        order = ServiceOrder(
            order_no="ORD-COMMIT-BEFORE-EVENT",
            ticket_id=ticket.id,
            quotation_id=quotation.id,
            customer_id=customer.id,
            total_amount=1000,
            status="pending",
        )
        s.add(order)
        await s.flush()
        record = PaymentRecord(
            order_id=order.id,
            pay_no="PAY-COMMIT-BEFORE-EVENT",
            amount=1000,
            channel="wechat",
            trade_no="prepay",
            status="processing",
        )
        s.add(record)
        await s.commit()

        from app.payment.service import PaymentService
        paid_order = await PaymentService(s).handle_callback("wechat", {
            "pay_no": record.pay_no,
            "amount": 1000,
            "transaction_id": "txn-commit-before-event",
        })

    assert paid_order.status == "paid"
    async with _factory() as verify_session:
        stored_order = await verify_session.get(ServiceOrder, paid_order.id)
        stored_record = (await verify_session.execute(
            select(PaymentRecord).where(PaymentRecord.order_id == paid_order.id)
        )).scalar_one()
        event = (await verify_session.execute(
            select(OutboxEvent).where(
                OutboxEvent.event_type == "payment.success",
                OutboxEvent.payload["order_id"].as_string() == paid_order.id,
            )
        )).scalar_one()
        assert stored_order.status == "paid"
        assert stored_record.status == "success"
        assert event.status == "pending"


@pytest.mark.asyncio
async def test_missing_amount_rejected():
    """回调缺少金额字段应被拒绝"""
    await _seed()
    async with _client() as c:
        ct = await _get_token(c, "cus1")
        et = await _get_token(c, "eng1")
        r = await c.post("/api/v1/tickets", json={"title": "test", "description": "desc"},
                          headers={"Authorization": f"Bearer {ct}"})
        r = await c.post("/api/v1/engineer/quotations", json={
            "ticket_id": r.json()["data"]["id"], "service_fee": 5000, "repair_fee": 0, "parts_fee": 0,
        }, headers={"Authorization": f"Bearer {et}"})
        await c.post(f"/api/v1/client/quotations/{r.json()['data']['id']}/confirm",
                      headers={"Authorization": f"Bearer {ct}"})
        r = await c.post("/api/v1/client/orders", json={"quotation_id": r.json()["data"]["id"]},
                          headers={"Authorization": f"Bearer {ct}"})
        r = await c.post(f"/api/v1/payment/create/{r.json()['data']['id']}", json={"channel": "wechat"},
                          headers={"Authorization": f"Bearer {ct}"})
        # 回调无 amount 字段
        r = await c.post("/api/v1/payment/callback/wechat", json={
            "pay_no": r.json()["data"]["pay_no"], "transaction_id": "txn",
        })
        assert r.status_code == 400  # 缺少金额字段


@pytest.mark.asyncio
async def test_payment_success_handler_is_idempotent(monkeypatch):
    async def noop_publish(*args, **kwargs):
        return None

    await _seed()
    monkeypatch.setattr("app.shared.es_sync.publish_sync", noop_publish)

    async with _factory() as s:
        customer = (await s.execute(select(User).where(User.username == "cus1"))).scalar_one()
        engineer = (await s.execute(select(User).where(User.username == "eng1"))).scalar_one()
        ticket = ServiceTicket(
            title="idempotent payment event",
            description="desc",
            creator_id=customer.id,
            assignee_id=engineer.id,
            status="paying",
            priority="P3",
        )
        s.add(ticket)
        await s.flush()

        from app.payment.service import apply_payment_success

        payload = {"ticket_id": ticket.id}
        await apply_payment_success(s, payload)
        await apply_payment_success(s, payload)
        assert ticket.status == "processing"
