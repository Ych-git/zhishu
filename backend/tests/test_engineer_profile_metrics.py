from datetime import datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models.base import Base
from app.ticket.models import ServiceTicket, TicketDispatch, TicketRating
from app.ticket.service import TicketService
from app.user.models import EngineerProfile, User
from app.user.profile_metrics import get_engineer_realtime_loads


TEST_DB_URL = "sqlite+aiosqlite://"
_engine = create_async_engine(TEST_DB_URL, echo=False)
_factory = async_sessionmaker(_engine, class_=AsyncSession, expire_on_commit=False)


@pytest.mark.asyncio
async def test_realtime_load_uses_dispatch_and_active_tickets_not_profile_cache():
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    async with _factory() as s:
        engineer = User(
            username="metric_eng_load",
            real_name="Metric Engineer Load",
            password_hash="hashed",
            role="engineer",
        )
        customer = User(
            username="metric_customer_load",
            real_name="Metric Customer Load",
            password_hash="hashed",
            role="customer",
        )
        s.add_all([engineer, customer])
        await s.flush()
        s.add(EngineerProfile(user_id=engineer.id, current_load=99))
        active = ServiceTicket(
            title="active",
            description="active",
            creator_id=customer.id,
            assignee_id=engineer.id,
            status="processing",
        )
        confirming = ServiceTicket(
            title="confirming",
            description="confirming",
            creator_id=customer.id,
            assignee_id=engineer.id,
            status="confirming",
        )
        quoted = ServiceTicket(
            title="quoted",
            description="quoted",
            creator_id=customer.id,
            status="quoting",
        )
        s.add_all([active, confirming, quoted])
        await s.flush()
        s.add(TicketDispatch(ticket_id=quoted.id, engineer_id=engineer.id, status="pending"))
        await s.flush()

        loads = await get_engineer_realtime_loads(s, [engineer.id])
        assert loads[engineer.id] == 3


@pytest.mark.asyncio
async def test_engineer_profile_update_ignores_missing_or_invalid_resolve_time():
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    async with _factory() as s:
        engineer = User(
            username="metric_eng_avg",
            real_name="Metric Engineer Avg",
            password_hash="hashed",
            role="engineer",
        )
        customer = User(
            username="metric_customer_avg",
            real_name="Metric Customer Avg",
            password_hash="hashed",
            role="customer",
        )
        s.add_all([engineer, customer])
        await s.flush()
        profile = EngineerProfile(
            user_id=engineer.id,
            rating=5.0,
            total_resolved=1,
            avg_resolve_time=120,
        )
        valid_ticket = ServiceTicket(
            title="valid time",
            description="valid time",
            creator_id=customer.id,
            assignee_id=engineer.id,
            status="completed",
            accept_time=datetime.now() - timedelta(minutes=30),
            close_time=datetime.now(),
        )
        missing_time_ticket = ServiceTicket(
            title="missing time",
            description="missing time",
            creator_id=customer.id,
            assignee_id=engineer.id,
            status="completed",
        )
        s.add_all([profile, valid_ticket, missing_time_ticket])
        await s.flush()
        s.add_all([
            TicketRating(ticket_id=valid_ticket.id, score=4),
            TicketRating(ticket_id=missing_time_ticket.id, score=5),
        ])
        await s.flush()

        svc = TicketService(s)
        await svc._update_engineer_profile(valid_ticket)
        assert profile.total_resolved == 2
        assert profile.avg_resolve_time == 75

        await svc._update_engineer_profile(missing_time_ticket)
        assert profile.total_resolved == 3
        assert profile.avg_resolve_time == 75
