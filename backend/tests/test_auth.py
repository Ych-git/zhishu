"""认证模块集成测试"""

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models.base import Base
from app.user.models import User
from app.auth.utils import hash_password, verify_password
from app.shared.database import get_db
from app.shared.redis import get_redis


class _FakeRedis:
    """测试用内存 Redis 替代品"""
    def __init__(self):
        self._store: dict[str, str] = {}

    async def exists(self, key: str) -> int:
        return 1 if key in self._store else 0

    async def setex(self, key: str, ttl: int, value: str) -> None:
        self._store[key] = value

    async def get(self, key: str):
        return self._store.get(key)

_fake_redis = _FakeRedis()


TEST_DB_URL = "sqlite+aiosqlite://"
_test_engine = create_async_engine(TEST_DB_URL, echo=False)
_session_factory = async_sessionmaker(_test_engine, class_=AsyncSession, expire_on_commit=False)

_setup_done = False


async def _ensure_seed():
    """幂等建表 + 种子数据"""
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
            User(username="testuser", real_name="测试用户", password_hash=await hash_password("Test123456"), role="customer"),
            User(username="testengineer", real_name="测试工程师", password_hash=await hash_password("Test123456"), role="engineer"),
            User(username="testadmin", real_name="测试管理员", password_hash=await hash_password("Test123456"), role="admin"),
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


@pytest.mark.asyncio
async def test_login_success():
    await _ensure_seed()
    async with _make_client() as c:
        r = await c.post("/api/v1/auth/login", json={"username": "testuser", "password": "Test123456"})
        assert r.status_code == 200
        d = r.json()
        assert d["data"]["access_token"]
        assert d["data"]["user"]["role"] == "customer"


@pytest.mark.asyncio
async def test_login_wrong_password():
    await _ensure_seed()
    async with _make_client() as c:
        r = await c.post("/api/v1/auth/login", json={"username": "testuser", "password": "WrongPass1"})
        assert r.status_code == 401


@pytest.mark.asyncio
async def test_login_wrong_username():
    await _ensure_seed()
    async with _make_client() as c:
        r = await c.post("/api/v1/auth/login", json={"username": "nobody", "password": "Test123456"})
        assert r.status_code == 401


@pytest.mark.asyncio
async def test_login_disabled_user():
    """禁用用户无法登录"""
    await _ensure_seed()
    # 创建一个禁用用户
    async with _session_factory() as session:
        session.add(User(username="disabled", real_name="禁用", password_hash=await hash_password("Test123456"), role="customer", status=0))
        await session.commit()
    async with _make_client() as c:
        r = await c.post("/api/v1/auth/login", json={"username": "disabled", "password": "Test123456"})
        assert r.status_code == 401


@pytest.mark.asyncio
async def test_get_me_with_token():
    await _ensure_seed()
    async with _make_client() as c:
        r = await c.post("/api/v1/auth/login", json={"username": "testuser", "password": "Test123456"})
        token = r.json()["data"]["access_token"]
        r = await c.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        assert r.json()["data"]["username"] == "testuser"


@pytest.mark.asyncio
async def test_profile_update_persists_when_user_cache_exists():
    await _ensure_seed()
    async with _session_factory() as session:
        existing = (await session.execute(select(User).where(User.username == "cacheprofile"))).scalar_one_or_none()
        if existing is None:
            session.add(User(
                username="cacheprofile",
                real_name="Cache Profile",
                password_hash=await hash_password("Test123456"),
                role="customer",
            ))
        else:
            existing.real_name = "Cache Profile"
            existing.password_hash = await hash_password("Test123456")
        await session.commit()

    async with _make_client() as c:
        r = await c.post("/api/v1/auth/login", json={"username": "cacheprofile", "password": "Test123456"})
        token = r.json()["data"]["access_token"]
        user_id = r.json()["data"]["user"]["id"]
        await _fake_redis.setex(
            f"user_cache:{user_id}",
            60,
            '{"id":"%s","username":"testuser","real_name":"cached","role":"customer","status":1}' % user_id,
        )

        r = await c.put(
            "/api/v1/auth/me/profile",
            json={"real_name": "Updated Name"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 200

    async with _session_factory() as session:
        user = (await session.execute(select(User).where(User.id == user_id))).scalar_one()
        assert user.real_name == "Updated Name"


@pytest.mark.asyncio
async def test_password_update_persists_when_user_cache_exists():
    await _ensure_seed()
    async with _session_factory() as session:
        existing = (await session.execute(select(User).where(User.username == "cachepassword"))).scalar_one_or_none()
        if existing is None:
            session.add(User(
                username="cachepassword",
                real_name="Cache Password",
                password_hash=await hash_password("Test123456"),
                role="customer",
            ))
        else:
            existing.password_hash = await hash_password("Test123456")
        await session.commit()

    async with _make_client() as c:
        r = await c.post("/api/v1/auth/login", json={"username": "cachepassword", "password": "Test123456"})
        token = r.json()["data"]["access_token"]
        user_id = r.json()["data"]["user"]["id"]
        await _fake_redis.setex(
            f"user_cache:{user_id}",
            60,
            '{"id":"%s","username":"testuser","real_name":"cached","role":"customer","status":1}' % user_id,
        )

        r = await c.put(
            "/api/v1/auth/me/password",
            json={"old_password": "Test123456", "new_password": "NewPass123"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 200

    async with _session_factory() as session:
        user = (await session.execute(select(User).where(User.id == user_id))).scalar_one()
        assert await verify_password("NewPass123", user.password_hash)


@pytest.mark.asyncio
async def test_get_me_no_token():
    await _ensure_seed()
    async with _make_client() as c:
        r = await c.get("/api/v1/auth/me")
        assert r.status_code == 422  # FastAPI 缺必要 Header → 422


@pytest.mark.asyncio
async def test_refresh_token():
    await _ensure_seed()
    async with _make_client() as c:
        r = await c.post("/api/v1/auth/login", json={"username": "testuser", "password": "Test123456"})
        refresh = r.json()["data"]["refresh_token"]
        r = await c.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
        assert r.status_code == 200
        assert r.json()["data"]["access_token"]


@pytest.mark.asyncio
async def test_refresh_with_wrong_type():
    """使用 Access Token 冒充 Refresh Token 应被拒绝"""
    await _ensure_seed()
    async with _make_client() as c:
        r = await c.post("/api/v1/auth/login", json={"username": "testuser", "password": "Test123456"})
        access = r.json()["data"]["access_token"]
        r = await c.post("/api/v1/auth/refresh", json={"refresh_token": access})
        assert r.status_code == 401


@pytest.mark.asyncio
async def test_rbac_role():
    await _ensure_seed()
    async with _make_client() as c:
        r = await c.post("/api/v1/auth/login", json={"username": "testadmin", "password": "Test123456"})
        assert r.json()["data"]["user"]["role"] == "admin"
