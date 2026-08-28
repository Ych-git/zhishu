import pytest

from app.outbox.models import CeleryTaskExecution
from app.outbox.router import CeleryTaskExecutionResponse, retry_celery_task
from app.outbox.task_execution import TaskExecutionService


@pytest.mark.asyncio
async def test_task_execution_records_failure_lifecycle(db_session):
    service = TaskExecutionService(db_session)
    execution = await service.queue(
        "task-1",
        "zhishu.test",
        ["article-1"],
        {"force": True},
    )
    await service.mark(
        "task-1",
        "started",
        task_name="zhishu.test",
        task_args=["article-1"],
        task_kwargs={"force": True},
    )
    await service.mark("task-1", "retrying", error="temporary", retries=1)
    await service.mark("task-1", "failed", error="permanent", retries=3)

    assert execution.status == "failed"
    assert execution.task_args == ["article-1"]
    assert execution.task_kwargs == {"force": True}
    assert execution.error == "permanent"
    assert execution.retries == 3
    assert execution.started_at is not None
    assert execution.completed_at is not None
    assert CeleryTaskExecutionResponse.model_validate(execution).task_id == "task-1"


@pytest.mark.asyncio
async def test_admin_retry_creates_new_queued_execution(db_session, monkeypatch):
    execution = CeleryTaskExecution(
        task_id="failed-task",
        task_name="zhishu.test.retry",
        status="failed",
        task_args=["missing-article"],
        task_kwargs={},
        error="temporary failure",
    )
    db_session.add(execution)
    await db_session.commit()

    published = {}

    from worker.celery_app import celery_app

    def fake_send_task(name, *, args, kwargs, task_id):
        published.update(name=name, args=args, kwargs=kwargs, task_id=task_id)

    monkeypatch.setattr(celery_app, "send_task", fake_send_task)
    response = await retry_celery_task(execution.id, db_session, object())

    assert response.code == 200
    assert execution.status == "retried"
    assert execution.retried_task_id == published["task_id"]
    assert published["name"] == execution.task_name
    assert published["args"] == ["missing-article"]
    new_execution = await TaskExecutionService(db_session).by_task_id(published["task_id"])
    assert new_execution is not None
    assert new_execution.status == "queued"
