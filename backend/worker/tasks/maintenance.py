"""Periodic expiry scans run by Celery Beat."""

from worker.async_runner import run_async_task
from worker.celery_app import celery_app


@celery_app.task(name="zhishu.quotation.expiry_scan")
def quotation_expiry_scan() -> None:
    from app.quotation.expiry import check_expired_quotations

    run_async_task(check_expired_quotations())


@celery_app.task(name="zhishu.dispatch.expiry_scan")
def dispatch_expiry_scan() -> None:
    from app.ticket.expiry import check_expired_dispatches

    run_async_task(check_expired_dispatches())
