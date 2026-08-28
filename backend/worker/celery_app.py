"""Celery application; RabbitMQ is the broker and Redis stores task results."""

from celery import Celery

from app.config import settings
from app.ai.models import AITask  # noqa: F401
from app.file.models import FileAttachment  # noqa: F401
from app.knowledge.candidate_models import KnowledgeCandidate  # noqa: F401
from app.knowledge.models import KnowledgeArticle, KnowledgeCategory  # noqa: F401
from app.order.models import PaymentRecord, ServiceOrder  # noqa: F401
from app.outbox.models import CeleryTaskExecution, OutboxEvent  # noqa: F401
from app.quotation.models import ServiceQuotation  # noqa: F401
from app.ticket.models import (  # noqa: F401
    AuditLog,
    ServiceTicket,
    TicketComment,
    TicketDispatch,
    TicketLog,
    TicketRating,
)
from app.user.models import EngineerProfile, User  # noqa: F401

celery_app = Celery(
    "zhishu",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    task_cls="worker.task_base:TrackedTask",
    include=[
        "worker.tasks.ai", "worker.tasks.knowledge", "worker.tasks.outbox",
        "worker.tasks.business", "worker.tasks.maintenance",
    ],
)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Asia/Shanghai",
    enable_utc=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_track_started=True,
    task_publish_retry=False,
    broker_connection_timeout=1,
    worker_prefetch_multiplier=1,
    beat_schedule={
        "dispatch-outbox": {
            "task": "zhishu.outbox.dispatch",
            "schedule": 10.0,
        },
        "quotation-expiry-scan": {
            "task": "zhishu.quotation.expiry_scan",
            "schedule": 60.0,
        },
        "dispatch-expiry-scan": {
            "task": "zhishu.dispatch.expiry_scan",
            "schedule": 30.0,
        },
    },
)
