"""Celery task base that records execution without blocking business tasks."""

import logging

from celery import Task

from app.outbox.task_execution import TaskExecutionService
from app.shared.database import async_session_factory
from worker.async_runner import run_async_task

logger = logging.getLogger("zhishu.worker.tracking")
EPHEMERAL_SUCCESS_TASKS = {
    "zhishu.outbox.dispatch",
    "zhishu.quotation.expiry_scan",
    "zhishu.dispatch.expiry_scan",
}


async def _mark(task_id: str, status: str, **kwargs) -> None:
    async with async_session_factory() as db:
        await TaskExecutionService(db).mark(task_id, status, **kwargs)
        await db.commit()


async def _delete(task_id: str) -> None:
    async with async_session_factory() as db:
        execution = await TaskExecutionService(db).by_task_id(task_id)
        if execution:
            await db.delete(execution)
            await db.commit()


class TrackedTask(Task):
    abstract = True

    def _track(self, coro) -> None:
        try:
            run_async_task(coro)
        except Exception:
            logger.exception("Celery execution tracking failed: task=%s", self.name)

    def before_start(self, task_id, args, kwargs):
        self._track(_mark(
            task_id,
            "started",
            task_name=self.name,
            task_args=args,
            task_kwargs=kwargs,
            retries=self.request.retries,
        ))
        return super().before_start(task_id, args, kwargs)

    def on_retry(self, exc, task_id, args, kwargs, einfo):
        self._track(_mark(
            task_id,
            "retrying",
            task_name=self.name,
            task_args=args,
            task_kwargs=kwargs,
            error=str(exc),
            retries=self.request.retries,
        ))
        return super().on_retry(exc, task_id, args, kwargs, einfo)

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        self._track(_mark(
            task_id,
            "failed",
            task_name=self.name,
            task_args=args,
            task_kwargs=kwargs,
            error=str(exc),
            retries=self.request.retries,
        ))
        return super().on_failure(exc, task_id, args, kwargs, einfo)

    def on_success(self, retval, task_id, args, kwargs):
        if self.name in EPHEMERAL_SUCCESS_TASKS:
            self._track(_delete(task_id))
        else:
            self._track(_mark(
                task_id,
                "succeeded",
                task_name=self.name,
                task_args=args,
                task_kwargs=kwargs,
                result=retval,
                retries=self.request.retries,
            ))
        return super().on_success(retval, task_id, args, kwargs)
