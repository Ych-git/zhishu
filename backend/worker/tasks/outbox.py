"""Publish transactional outbox events to their Celery queues."""

from datetime import datetime
import uuid

from app.config import settings
from app.outbox.service import OutboxService
from app.outbox.task_execution import TaskExecutionService
from app.shared.database import async_session_factory
from worker.async_runner import run_async_task
from worker.celery_app import celery_app


def _signature(event):
    if event.event_type == "ai.summarize_ticket":
        from worker.tasks.ai import summarize_ticket
        return summarize_ticket.s(event.payload["ticket_id"])
    if event.event_type == "ai.diagnose_ticket":
        from worker.tasks.ai import diagnose_ticket
        return diagnose_ticket.s(event.payload["ticket_id"])
    if event.event_type == "knowledge.index_article":
        from worker.tasks.knowledge import index_knowledge_article
        return index_knowledge_article.s(event.payload["article_id"])
    if event.event_type == "knowledge.delete_article":
        from worker.tasks.knowledge import delete_knowledge_article
        return delete_knowledge_article.s(event.payload["article_id"])
    if event.event_type == "payment.success":
        from worker.tasks.business import payment_success
        return payment_success.s(event.payload)
    if event.event_type == "dispatch.timeout":
        from worker.tasks.business import dispatch_timeout
        return dispatch_timeout.s(event.payload).set(
            countdown=max(0, int(event.payload.get("delay_seconds", 0)))
        )
    raise ValueError(f"Unsupported outbox event: {event.event_type}")


async def _dispatch(limit: int = 100) -> int:
    worker_id = f"outbox-{uuid.uuid4().hex[:12]}"
    async with async_session_factory() as db:
        events = await OutboxService(db).claim(
            worker_id=worker_id,
            limit=limit,
            lock_seconds=settings.OUTBOX_LOCK_SECONDS,
            max_attempts=settings.OUTBOX_MAX_ATTEMPTS,
        )
        await db.commit()
        sent = 0
        for event in events:
            task_id = None
            try:
                signature = _signature(event)
                task_id = str(uuid.uuid4())
                await TaskExecutionService(db).queue(
                    task_id,
                    signature.task,
                    signature.args,
                    signature.kwargs,
                    outbox_event_id=event.id,
                )
                await db.commit()
                signature.apply_async(task_id=task_id)
                event.status = "published"
                event.published_at = datetime.now()
                event.last_error = None
                event.locked_until = None
                event.worker_id = None
                sent += 1
            except Exception as exc:
                if task_id:
                    await TaskExecutionService(db).mark(
                        task_id,
                        "failed",
                        error=f"Task publish failed: {exc}",
                    )
                event.last_error = str(exc)[:1000]
                event.locked_until = None
                event.worker_id = None
                event.status = (
                    "failed" if event.attempts >= settings.OUTBOX_MAX_ATTEMPTS else "pending"
                )
            await db.commit()
        return sent


@celery_app.task(name="zhishu.outbox.dispatch")
def dispatch_outbox(limit: int = 100) -> int:
    return run_async_task(_dispatch(limit))
