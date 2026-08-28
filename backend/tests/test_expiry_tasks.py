"""Celery expiry business logic tests."""

from datetime import datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.auth.utils import hash_password
from app.quotation.models import ServiceQuotation
from app.ticket.models import ServiceTicket, TicketDispatch
from app.user.models import User


@pytest.mark.asyncio
async def test_dispatch_timeout_moves_ticket_to_manual_dispatch(test_engine, monkeypatch):
    factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)

    async def noop(*args, **kwargs):
        return None

    monkeypatch.setattr("app.ticket.expiry.async_session_factory", factory)
    monkeypatch.setattr("app.shared.es_sync.publish_sync", noop)

    async with factory() as db:
        customer = User(
            username="expiry-customer",
            real_name="Expiry Customer",
            password_hash=await hash_password("Test123456"),
            role="customer",
        )
        db.add(customer)
        await db.flush()
        ticket = ServiceTicket(
            title="dispatch timeout",
            description="no engineer quoted",
            creator_id=customer.id,
            status="quoting",
            priority="P3",
        )
        db.add(ticket)
        await db.flush()
        dispatch = TicketDispatch(
            ticket_id=ticket.id,
            engineer_id=customer.id,
            status="pending",
            expire_time=datetime.now() - timedelta(minutes=1),
        )
        db.add(dispatch)
        await db.commit()
        ticket_id = ticket.id
        dispatch_id = dispatch.id

    from app.ticket.expiry import handle_dispatch_timeout

    await handle_dispatch_timeout({"ticket_id": ticket_id, "dispatch_id": dispatch_id})

    async with factory() as db:
        assert (await db.get(TicketDispatch, dispatch_id)).status == "timeout"
        assert (await db.get(ServiceTicket, ticket_id)).status == "manual_dispatch"


@pytest.mark.asyncio
async def test_quotation_expiry_scan_expires_stale_additional_quote(test_engine, monkeypatch):
    factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    monkeypatch.setattr("app.quotation.expiry.async_session_factory", factory)

    async with factory() as db:
        customer = User(
            username="quote-expiry-customer",
            real_name="Quote Expiry Customer",
            password_hash=await hash_password("Test123456"),
            role="customer",
        )
        db.add(customer)
        await db.flush()
        ticket = ServiceTicket(
            title="quotation timeout",
            description="additional quote unpaid",
            creator_id=customer.id,
            status="processing",
            priority="P3",
        )
        db.add(ticket)
        await db.flush()
        quotation = ServiceQuotation(
            ticket_id=ticket.id,
            quotation_no="Q-EXPIRY-TASK",
            quotation_type="additional",
            service_fee=1000,
            repair_fee=0,
            parts_fee=0,
            total_amount=1000,
            creator_id=customer.id,
            status="pending",
            created_at=datetime.now() - timedelta(days=2),
        )
        db.add(quotation)
        await db.commit()
        quotation_id = quotation.id

    from app.quotation.expiry import check_expired_quotations

    assert await check_expired_quotations() == 1
    async with factory() as db:
        assert (await db.get(ServiceQuotation, quotation_id)).status == "expired"
