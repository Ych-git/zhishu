"""Transactional outbox writer and concurrent event claiming."""

from datetime import datetime, timedelta

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.outbox.models import OutboxEvent


class OutboxService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def add(self, event_type: str, payload: dict, dedup_key: str) -> OutboxEvent:
        existing = await self.db.scalar(
            select(OutboxEvent).where(OutboxEvent.dedup_key == dedup_key)
        )
        if existing:
            return existing
        event = OutboxEvent(event_type=event_type, payload=payload, dedup_key=dedup_key)
        self.db.add(event)
        await self.db.flush()
        return event

    async def claim(
        self, worker_id: str, limit: int, lock_seconds: int, max_attempts: int
    ) -> list[OutboxEvent]:
        now = datetime.now()
        stmt = (
            select(OutboxEvent)
            .where(
                or_(
                    OutboxEvent.status == "pending",
                    and_(
                        OutboxEvent.status == "processing",
                        OutboxEvent.locked_until <= now,
                    ),
                ),
                OutboxEvent.attempts < max_attempts,
            )
            .order_by(OutboxEvent.created_at)
            .with_for_update(skip_locked=True)
            .limit(limit)
        )
        events = list((await self.db.execute(stmt)).scalars())
        for event in events:
            event.status = "processing"
            event.worker_id = worker_id
            event.locked_until = now + timedelta(seconds=lock_seconds)
            event.attempts += 1
        await self.db.flush()
        return events

    async def retry(self, event_id: str) -> OutboxEvent | None:
        event = await self.db.get(OutboxEvent, event_id)
        if not event:
            return None
        event.status = "pending"
        event.attempts = 0
        event.last_error = None
        event.locked_until = None
        event.worker_id = None
        event.published_at = None
        await self.db.flush()
        return event
