"""Knowledge candidates separate AI output, human review, and vector indexing."""

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.ai.graphs import run_knowledge_summary
from app.knowledge.candidate_models import KnowledgeCandidate
from app.knowledge.candidate_service import KnowledgeCandidateService
from app.knowledge.models import KnowledgeArticle
from app.models.base import Base
from app.outbox import OutboxService
from app.ticket.models import ServiceTicket
from app.user.models import User


@pytest.mark.asyncio
async def test_candidate_is_idempotent_and_only_approval_creates_article(monkeypatch):
    monkeypatch.setattr("app.ai.graphs.knowledge_summary.settings.AI_MODE", "mock")
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)

    async with sessions() as db:
        customer = User(
            username="candidate-customer", real_name="客户", password_hash="x", role="customer"
        )
        admin = User(
            username="candidate-admin", real_name="管理员", password_hash="x", role="admin"
        )
        db.add_all([customer, admin])
        await db.flush()
        ticket = ServiceTicket(
            title="Redis超时", description="Redis连接超时", creator_id=customer.id,
            status="completed", report_content="检查端口并修复连接池",
        )
        db.add(ticket)
        await db.flush()

        result = run_knowledge_summary(ticket.id, ticket.description, ticket.report_content)
        service = KnowledgeCandidateService(db)
        proposal = {**result["proposal"], "proposal_type": "merge", "target_article_id": "article title"}
        first = await service.create_from_proposal(
            ticket.id, proposal, result["references"], summary={"root_cause": "连接池"}
        )
        second = await service.create_from_proposal(
            ticket.id, result["proposal"], result["references"], summary={}
        )
        assert first.id == second.id
        assert first.proposal_type == "review"
        assert first.target_article_id is None
        assert await db.get(KnowledgeArticle, first.id) is None

        article = await service.approve(first.id, admin.id, {})
        assert first.review_status == "approved"
        assert article.status == 1
        assert article.index_status == "pending"
        assert article.source_ticket_id == ticket.id

        first_event = await OutboxService(db).add(
            "knowledge.index_article", {"article_id": article.id}, f"index:{article.id}:1"
        )
        second_event = await OutboxService(db).add(
            "knowledge.index_article", {"article_id": article.id}, f"index:{article.id}:1"
        )
        assert first_event.id == second_event.id

    await engine.dispose()


@pytest.mark.asyncio
async def test_rejected_candidate_is_retained():
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)

    async with sessions() as db:
        candidate = KnowledgeCandidate(
            source_ticket_id="ticket-rejected", proposal_type="skip",
            title="无需沉淀", content="已有知识完整覆盖", review_status="pending",
        )
        db.add(candidate)
        await db.flush()
        await KnowledgeCandidateService(db).reject(candidate.id, "admin-id", "重复知识")
        assert candidate.review_status == "rejected"
        assert candidate.review_note == "重复知识"
        assert await db.get(KnowledgeCandidate, candidate.id) is candidate

    await engine.dispose()
