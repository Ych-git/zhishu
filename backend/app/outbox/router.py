"""Admin endpoints for failed outbox events."""

from datetime import datetime
from typing import Any
import uuid

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import RequireAdmin
from app.exception import BusinessException, NotFoundException
from app.outbox.models import CeleryTaskExecution, OutboxEvent
from app.outbox.service import OutboxService
from app.outbox.task_execution import TaskExecutionService
from app.shared import APIResponse, get_db
from app.shared.response import PageResponse

router = APIRouter()


class OutboxEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    event_type: str
    dedup_key: str
    payload: dict
    status: str
    attempts: int
    last_error: str | None
    locked_until: datetime | None
    worker_id: str | None
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime | None


class CeleryTaskExecutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    task_id: str
    task_name: str
    status: str
    task_args: list | None
    task_kwargs: dict | None
    result: Any | None
    error: str | None
    retries: int
    outbox_event_id: str | None
    retried_task_id: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime | None


class CeleryTaskRetryResponse(BaseModel):
    execution: CeleryTaskExecutionResponse
    new_execution: CeleryTaskExecutionResponse


@router.get(
    "/admin/outbox-events",
    response_model=APIResponse[PageResponse[OutboxEventResponse]],
)
async def list_outbox_events(
    status: str = Query("failed"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _current_user=Depends(RequireAdmin),
):
    condition = OutboxEvent.status == status
    total = await db.scalar(select(func.count(OutboxEvent.id)).where(condition)) or 0
    rows = list((await db.execute(
        select(OutboxEvent)
        .where(condition)
        .order_by(OutboxEvent.created_at.desc())
        .offset((page - 1) * size)
        .limit(size)
    )).scalars())
    return APIResponse[PageResponse[OutboxEventResponse]].ok(
        data=PageResponse[OutboxEventResponse](total=total, page=page, size=size, rows=rows)
    )


@router.post(
    "/admin/outbox-events/{event_id}/retry",
    response_model=APIResponse[OutboxEventResponse],
)
async def retry_outbox_event(
    event_id: str,
    db: AsyncSession = Depends(get_db),
    _current_user=Depends(RequireAdmin),
):
    event = await OutboxService(db).retry(event_id)
    if not event:
        raise NotFoundException("Outbox event", event_id)
    return APIResponse[OutboxEventResponse].ok(
        data=OutboxEventResponse.model_validate(event),
        message="Outbox event queued for retry",
    )


@router.get(
    "/admin/celery-tasks",
    response_model=APIResponse[PageResponse[CeleryTaskExecutionResponse]],
)
async def list_celery_tasks(
    status: str = Query("failed"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _current_user=Depends(RequireAdmin),
):
    condition = CeleryTaskExecution.status == status
    total = await db.scalar(select(func.count(CeleryTaskExecution.id)).where(condition)) or 0
    rows = list((await db.execute(
        select(CeleryTaskExecution)
        .where(condition)
        .order_by(CeleryTaskExecution.created_at.desc())
        .offset((page - 1) * size)
        .limit(size)
    )).scalars())
    return APIResponse[PageResponse[CeleryTaskExecutionResponse]].ok(
        data=PageResponse[CeleryTaskExecutionResponse](total=total, page=page, size=size, rows=rows)
    )


@router.post(
    "/admin/celery-tasks/{execution_id}/retry",
    response_model=APIResponse[CeleryTaskRetryResponse],
)
async def retry_celery_task(
    execution_id: str,
    db: AsyncSession = Depends(get_db),
    _current_user=Depends(RequireAdmin),
):
    execution = await db.get(CeleryTaskExecution, execution_id)
    if not execution:
        raise NotFoundException("Celery task execution", execution_id)
    if execution.status != "failed":
        raise BusinessException("Only failed Celery tasks can be retried")

    from worker.celery_app import celery_app

    new_task_id = str(uuid.uuid4())
    new_execution = await TaskExecutionService(db).queue(
        new_task_id,
        execution.task_name,
        execution.task_args or [],
        execution.task_kwargs or {},
        outbox_event_id=execution.outbox_event_id,
    )
    execution.status = "retried"
    execution.retried_task_id = new_task_id
    await db.commit()

    try:
        celery_app.send_task(
            execution.task_name,
            args=execution.task_args or [],
            kwargs=execution.task_kwargs or {},
            task_id=new_task_id,
        )
    except Exception as exc:
        execution.status = "failed"
        await TaskExecutionService(db).mark(
            new_task_id,
            "failed",
            error=f"Task retry publish failed: {exc}",
        )
        await db.commit()
        raise BusinessException("Celery task retry could not be published") from exc

    return APIResponse[CeleryTaskRetryResponse].ok(
        data=CeleryTaskRetryResponse(
            execution=execution,
            new_execution=new_execution,
        ),
        message="Celery task queued for retry",
    )
