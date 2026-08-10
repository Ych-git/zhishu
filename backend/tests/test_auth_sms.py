"""短信认证模块集成测试"""

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models.base import Base
from app.user.models import User
from app.auth.utils import hash_password
from app.shared.database import get_db
from app.shared.redis import get_redis


class _FakeRedis:
    """测试用内存 Redis 替代品"""

    def __init__(self):
        self._store: dict[str, str] = {}
        self._ttl: dict[str, int] = {}

    async def exists(self, key: str) -> int:
        return 1 if key in self._store else 0

    async def setex(self, key: str, ttl: int, value: str) -> None:
        self._store[key] = value
        self._ttl[key] = ttl

    async def ttl(self, key: str) -> int:
        return self._ttl.get(key, -1)


_fake_redis = _FakeRedis()

TEST_DB_URL = "sqlite+aiosqlite://"
_test_engine = create_async_engine(TEST_DB_URL, echo=False)
_session_factory = async_sessionmaker(_test_engine, class_=AsyncSession, expire_on_commit=False)

_setup_done = False


async def _ensure_seed():
    """幂等建表 + 种子数据（含手机号）"""
    global _setup_done
    async with _test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    if _setup_done:
        return
    async with _session_factory() as session:
        from sqlalchemy import select

        existing = await session.execute(select(User).limit(1))
        if existing.scalar_one_or_none():
            _setup_done = True
            return
        session.add_all([
            User(
                username="testuser", real_name="测试用户",
                password_hash=await hash_password("Test123456"), role="customer",
                phone="13800000001",
            ),
            User(
                username="testengineer", real_name="测试工程师",
                password_hash=await hash_password("Test123456"), role="engineer",
                phone="13800000002",
            ),
            User(
                username="testadmin", real_name="测试管理员",
                password_hash=await hash_password("Test123456"), role="admin",
                phone="13800000003",
            ),
        ])
        await session.commit()
    _setup_done = True


async def _override_db():
    async with _session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def _override_redis():
    return _fake_redis


def _make_client():
    from app.main import app

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_redis] = _override_redis
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


# ─── 发送短信验证码 ──────────────────────────────────

@pytest.mark.asyncio
async def test_send_sms_login():
    """发送登录验证码"""
    await _ensure_seed()
    async with _make_client() as c:
        r = await c.post("/api/v1/auth/send-sms", json={
            "phone_number": "13800000001",
            "scene": "login",
        })
        assert r.status_code == 200
        d = r.json()
        assert d["flag"] is True
        assert d["message"] == "验证码已发送"


@pytest.mark.asyncio
async def test_send_sms_register():
    """发送注册验证码（新手机号也可以发送）"""
    await _ensure_seed()
    async with _make_client() as c:
        r = await c.post("/api/v1/auth/send-sms", json={
            "phone_number": "13900000001",
            "scene": "register",
        })
        assert r.status_code == 200
        assert r.json()["flag"] is True


@pytest.mark.asyncio
async def test_send_sms_invalid_phone():
    """无效手机号应被拒绝"""
    await _ensure_seed()
    async with _make_client() as c:
        r = await c.post("/api/v1/auth/send-sms", json={
            "phone_number": "12345",
            "scene": "login",
        })
        assert r.status_code == 422


# ─── 短信验证码登录 ──────────────────────────────────

@pytest.mark.asyncio
async def test_login_by_sms_success():
    """短信验证码登录 — Mock 模式验证码为 000000"""
    await _ensure_seed()
    async with _make_client() as c:
        r = await c.post("/api/v1/auth/login/sms", json={
            "phone_number": "13800000001",
            "verify_code": "000000",
        })
        assert r.status_code == 200
        d = r.json()
        assert d["data"]["access_token"]
        assert d["data"]["user"]["username"] == "testuser"
        assert d["data"]["user"]["role"] == "customer"


@pytest.mark.asyncio
async def test_login_by_sms_wrong_code():
    """错误验证码登录失败"""
    await _ensure_seed()
    async with _make_client() as c:
        r = await c.post("/api/v1/auth/login/sms", json={
            "phone_number": "13800000001",
            "verify_code": "123456",
        })
        assert r.status_code == 400


@pytest.mark.asyncio
async def test_login_by_sms_unregistered_phone():
    """未注册手机号无法登录"""
    await _ensure_seed()
    async with _make_client() as c:
        r = await c.post("/api/v1/auth/login/sms", json={
            "phone_number": "13999999999",
            "verify_code": "000000",
        })
        assert r.status_code == 400


# ─── 密码登录（向后兼容） ────────────────────────────

@pytest.mark.asyncio
async def test_login_by_username():
    """用户名+密码登录 — 向后兼容"""
    await _ensure_seed()
    async with _make_client() as c:
        r = await c.post("/api/v1/auth/login", json={
            "username": "testuser",
            "password": "Test123456",
        })
        assert r.status_code == 200
        d = r.json()
        assert d["data"]["user"]["username"] == "testuser"


@pytest.mark.asyncio
async def test_login_by_phone_password():
    """手机号+密码登录"""
    await _ensure_seed()
    async with _make_client() as c:
        r = await c.post("/api/v1/auth/login", json={
            "username": "13800000001",
            "password": "Test123456",
        })
        assert r.status_code == 200
        d = r.json()
        assert d["data"]["user"]["username"] == "testuser"


# ─── 短信注册 ────────────────────────────────────────

@pytest.mark.asyncio
async def test_register_with_sms():
    """短信验证码注册完整流程 — Mock 验证码 000000"""
    await _ensure_seed()
    async with _make_client() as c:
        r = await c.post("/api/v1/auth/register", json={
            "username": "newuser",
            "phone": "13900000100",
            "verify_code": "000000",
            "password": "Test123456",
            "confirm_password": "Test123456",
        })
        assert r.status_code == 200
        d = r.json()
        assert d["data"]["access_token"]
        assert d["data"]["user"]["username"] == "newuser"

        # 注册后自动登录，可用返回的 token 访问 /me
        token = d["data"]["access_token"]
        r = await c.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        assert r.json()["data"]["username"] == "newuser"


@pytest.mark.asyncio
async def test_register_password_mismatch():
    """两次密码不一致应被拒绝"""
    await _ensure_seed()
    async with _make_client() as c:
        r = await c.post("/api/v1/auth/register", json={
            "username": "baduser",
            "phone": "13900000200",
            "verify_code": "000000",
            "password": "Test123456",
            "confirm_password": "Test654321",
        })
        assert r.status_code == 422


@pytest.mark.asyncio
async def test_register_duplicate_username():
    """重复用户名应被拒绝"""
    await _ensure_seed()
    async with _make_client() as c:
        # 第一次注册
        r = await c.post("/api/v1/auth/register", json={
            "username": "dupuser",
            "phone": "13900000300",
            "verify_code": "000000",
            "password": "Test123456",
            "confirm_password": "Test123456",
        })
        assert r.status_code == 200

        # 第二次同用户名注册
        r = await c.post("/api/v1/auth/register", json={
            "username": "dupuser",
            "phone": "13900000400",
            "verify_code": "000000",
            "password": "Test123456",
            "confirm_password": "Test123456",
        })
        assert r.status_code == 400


@pytest.mark.asyncio
async def test_register_duplicate_phone():
    """重复手机号应被拒绝"""
    await _ensure_seed()
    async with _make_client() as c:
        # 第一次注册
        r = await c.post("/api/v1/auth/register", json={
            "username": "phoneuser1",
            "phone": "13900000500",
            "verify_code": "000000",
            "password": "Test123456",
            "confirm_password": "Test123456",
        })
        assert r.status_code == 200

        # 第二次同手机号注册
        r = await c.post("/api/v1/auth/register", json={
            "username": "phoneuser2",
            "phone": "13900000500",
            "verify_code": "000000",
            "password": "Test123456",
            "confirm_password": "Test123456",
        })
        assert r.status_code == 400


@pytest.mark.asyncio
async def test_register_wrong_verify_code():
    """错误验证码注册失败"""
    await _ensure_seed()
    async with _make_client() as c:
        r = await c.post("/api/v1/auth/register", json={
            "username": "badcode",
            "phone": "13900000600",
            "verify_code": "999999",
            "password": "Test123456",
            "confirm_password": "Test123456",
        })
        assert r.status_code == 400
