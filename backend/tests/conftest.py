"""pytest 配置与共享 fixtures"""

import asyncio
import logging
import os
from typing import AsyncGenerator

# Tests must never call paid/external AI and SMS services from developer .env files.
os.environ["SMS_ENABLED"] = "false"
os.environ["AI_MODE"] = "mock"

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings
from app.models.base import Base
from app.ai.models import AITask  # noqa: F401
from app.file.models import FileAttachment  # noqa: F401
from app.knowledge.models import KnowledgeArticle, KnowledgeCategory  # noqa: F401
from app.knowledge.candidate_models import KnowledgeCandidate  # noqa: F401
from app.order.models import PaymentRecord, ServiceOrder  # noqa: F401
from app.outbox.models import OutboxEvent  # noqa: F401
from app.quotation.models import ServiceQuotation  # noqa: F401
from app.ticket.models import ServiceTicket, TicketDispatch  # noqa: F401
from app.user.models import EngineerProfile, User  # noqa: F401

logger = logging.getLogger(__name__)


# 使用 SQLite 内存数据库进行测试
TEST_DATABASE_URL = "sqlite+aiosqlite://"


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="session")
async def test_engine():
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture(scope="session", autouse=True)
async def close_shared_clients():
    yield
    try:
        from app.shared.elasticsearch import es_client

        await es_client.close()
    except Exception as exc:
        logger.debug("Failed to close Elasticsearch test client: %s", exc)
    try:
        from app.shared.redis import redis_client

        await redis_client.aclose()
    except Exception as exc:
        logger.debug("Failed to close Redis test client: %s", exc)
@pytest_asyncio.fixture
async def db_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    session_factory = async_sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )
    async with session_factory() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture(autouse=True, scope="module", loop_scope="module")
async def dispose_module_engine(request):
    """Close per-module SQLite engines so aiosqlite worker threads can exit."""
    yield
    for name in ("_engine", "_test_engine"):
        engine = getattr(request.module, name, None)
        if engine is not None:
            await engine.dispose()


@pytest_asyncio.fixture
async def async_client() -> AsyncGenerator[AsyncClient, None]:
    from app.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
