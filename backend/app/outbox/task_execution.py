"""Persist Celery execution state for failure inspection and retry."""

import json
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.outbox.models import CeleryTaskExecution


def _json_safe(value):
    return json.loads(json.dumps(value, default=str))


class TaskExecutionService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def queue(
        self,
        task_id: str,
        task_name: str,
        task_args=(),
        task_kwargs=None,
        outbox_event_id: str | None = None,
    ) -> CeleryTaskExecution:
        execution = await self.by_task_id(task_id)
        if execution:
            return execution
        execution = CeleryTaskExecution(
            task_id=task_id,
            task_name=task_name,
            status="queued",
            task_args=_json_safe(list(task_args)),
            task_kwargs=_json_safe(task_kwargs or {}),
            outbox_event_id=outbox_event_id,
        )
        self.db.add(execution)
        await self.db.flush()
        return execution

    async def mark(
        self,
        task_id: str,
        status: str,
        *,
        task_name: str | None = None,
        task_args=(),
        task_kwargs=None,
        result=None,
        error: str | None = None,
        retries: int = 0,
    ) -> CeleryTaskExecution:
        execution = await self.by_task_id(task_id)
        if not execution:
            execution = await self.queue(task_id, task_name or "unknown", task_args, task_kwargs)
        execution.status = status
        execution.retries = retries
        if status == "started":
            execution.started_at = execution.started_at or datetime.now()
            execution.completed_at = None
            execution.error = None
        elif status == "retrying":
            execution.error = (error or "")[:4000] or None
            execution.completed_at = None
        elif status in {"succeeded", "failed"}:
            execution.completed_at = datetime.now()
            execution.result = _json_safe(result) if status == "succeeded" else None
            execution.error = (error or "")[:4000] or None
        await self.db.flush()
        return execution

    async def by_task_id(self, task_id: str) -> CeleryTaskExecution | None:
        return await self.db.scalar(
            select(CeleryTaskExecution).where(CeleryTaskExecution.task_id == task_id)
        )
