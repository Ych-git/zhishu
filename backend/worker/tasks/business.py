"""Celery tasks for payment, dispatch timeout, and Elasticsearch sync."""

from worker.async_runner import run_async_task
from worker.celery_app import celery_app


async def _payment_success(payload: dict) -> str:
    from app.shared.database import async_session_factory
    from app.payment.service import apply_payment_success

    async with async_session_factory() as db:
        await apply_payment_success(db, payload)
        await db.commit()
    return "processed"


@celery_app.task(
    bind=True,
    name="zhishu.payment.success",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 5},
)
def payment_success(self, payload: dict) -> str:
    return run_async_task(_payment_success(payload))


async def _dispatch_timeout(payload: dict) -> str:
    from app.ticket.expiry import handle_dispatch_timeout

    await handle_dispatch_timeout(payload)
    return "processed"


@celery_app.task(
    bind=True,
    name="zhishu.dispatch.timeout",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 5},
)
def dispatch_timeout(self, payload: dict) -> str:
    return run_async_task(_dispatch_timeout(payload))


async def _es_sync(payload: dict) -> str:
    from app.shared.es_sync import delete_document, index_document

    index_map = {"ticket": "tickets", "knowledge_article": "knowledge_articles"}
    index = index_map.get(payload.get("entity_type"))
    if not index:
        return "skipped"
    if payload.get("action") == "delete":
        await delete_document(index, payload["entity_id"])
    else:
        await index_document(index, payload["entity_id"], payload.get("data") or {})
    return "processed"


@celery_app.task(
    bind=True,
    name="zhishu.es.sync",
    ignore_result=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 5},
)
def es_sync(self, payload: dict) -> str:
    return run_async_task(_es_sync(payload))
