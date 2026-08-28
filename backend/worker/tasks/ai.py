"""Celery AI tasks. The task owns its DB session and is safe to retry."""

import asyncio
import logging

from worker.async_runner import run_async_task
from worker.celery_app import celery_app

logger = logging.getLogger("zhishu.worker.ai")


async def _diagnose(ticket_id: str) -> str:
    from sqlalchemy import select
    from app.ai.service import AIService
    from app.shared.database import async_session_factory
    from app.ticket.models import ServiceTicket

    async with async_session_factory() as db:
        ticket = await db.scalar(select(ServiceTicket).where(ServiceTicket.id == ticket_id))
        if not ticket:
            return "missing"
        if ticket.ai_analysis and not ticket.ai_analysis.get("degraded"):
            return "already-diagnosed"
        result = await AIService(db).diagnosis(
            ticket.id, ticket.title or "", ticket.description or ""
        )
        await db.commit()
        if result.get("degraded"):
            raise RuntimeError(result.get("reason") or "AI diagnosis degraded")
        return "diagnosed"


@celery_app.task(
    bind=True,
    name="zhishu.ai.diagnose_ticket",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
)
def diagnose_ticket(self, ticket_id: str) -> str:
    return run_async_task(_diagnose(ticket_id))


async def _summarize(ticket_id: str) -> str:
    from sqlalchemy import select
    from app.ai.graphs import run_knowledge_summary
    from app.knowledge.candidate_service import KnowledgeCandidateService
    from app.knowledge.candidate_models import KnowledgeCandidate
    from app.shared.database import async_session_factory
    from app.ticket.models import ServiceTicket

    async with async_session_factory() as db:
        ticket = await db.scalar(select(ServiceTicket).where(ServiceTicket.id == ticket_id))
        if not ticket:
            return "missing"
        # Unique source_ticket_id makes retries idempotent.
        existing = await db.scalar(
            select(KnowledgeCandidate).where(KnowledgeCandidate.source_ticket_id == ticket_id)
        )
        if existing:
            return existing.id
        graph_result = await asyncio.to_thread(
            run_knowledge_summary, ticket_id, ticket.description or "", ticket.report_content or ""
        )
        candidate = await KnowledgeCandidateService(db).create_from_proposal(
            ticket_id=ticket_id,
            proposal=graph_result.get("proposal", {}),
            references=graph_result.get("references", []),
            summary=graph_result.get("summary", {}),
        )
        ticket.ai_summary = {
            "workflow": "langgraph",
            "references": graph_result.get("references", []),
            "proposal": graph_result.get("proposal", {}),
        }
        await db.commit()
        return candidate.id


@celery_app.task(
    bind=True,
    name="zhishu.ai.summarize_ticket",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
)
def summarize_ticket(self, ticket_id: str) -> str:
    return run_async_task(_summarize(ticket_id))


def enqueue_summary(ticket_id: str) -> bool:
    """Queue task; return False when Celery is unavailable so caller can log/degrade."""
    try:
        summarize_ticket.delay(ticket_id)
        return True
    except Exception as exc:
        logger.warning("Celery summary enqueue failed: %s", exc)
        return False
