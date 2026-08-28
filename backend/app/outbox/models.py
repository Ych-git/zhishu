"""Events written in the same transaction as business data."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class OutboxEvent(BaseModel):
    __tablename__ = "outbox_event"
    __table_args__ = (UniqueConstraint("dedup_key", name="uq_outbox_event_dedup_key"),)

    event_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    dedup_key: Mapped[str] = mapped_column(String(200), nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", index=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    worker_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class CeleryTaskExecution(BaseModel):
    __tablename__ = "celery_task_execution"
    __table_args__ = (UniqueConstraint("task_id", name="uq_celery_task_execution_task_id"),)

    task_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    task_name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="queued", index=True)
    task_args: Mapped[list | None] = mapped_column(JSON, nullable=True)
    task_kwargs: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    result: Mapped[object | None] = mapped_column(JSON, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    retries: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    outbox_event_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("outbox_event.id", ondelete="SET NULL"), nullable=True, index=True
    )
    retried_task_id: Mapped[str | None] = mapped_column(String(50), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
