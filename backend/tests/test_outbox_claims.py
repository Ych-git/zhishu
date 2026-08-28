from datetime import datetime, timedelta

import pytest

from app.outbox.models import OutboxEvent
from app.outbox.service import OutboxService


@pytest.mark.asyncio
async def test_outbox_claim_lock_recovery_and_retry(db_session):
    event = OutboxEvent(
        event_type="test.event",
        dedup_key="test.event:1",
        payload={"id": "1"},
        status="pending",
    )
    db_session.add(event)
    await db_session.flush()

    claimed = await OutboxService(db_session).claim("worker-1", 10, 60, 3)
    assert [item.id for item in claimed] == [event.id]
    assert event.status == "processing"
    assert event.attempts == 1

    assert await OutboxService(db_session).claim("worker-2", 10, 60, 3) == []

    event.locked_until = datetime.now() - timedelta(seconds=1)
    await db_session.flush()
    reclaimed = await OutboxService(db_session).claim("worker-2", 10, 60, 3)
    assert [item.id for item in reclaimed] == [event.id]
    assert event.worker_id == "worker-2"
    assert event.attempts == 2

    event.status = "failed"
    event.last_error = "broker unavailable"
    await db_session.flush()
    retried = await OutboxService(db_session).retry(event.id)
    assert retried is event
    assert event.status == "pending"
    assert event.attempts == 0
    assert event.last_error is None
