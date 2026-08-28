"""Knowledge candidate lifecycle; candidates are never indexed directly."""

from datetime import datetime
import hashlib

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.knowledge.candidate_models import KnowledgeCandidate
from app.knowledge.models import KnowledgeArticle
from app.exception import BusinessException, NotFoundException


class KnowledgeCandidateService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_from_proposal(
        self, ticket_id: str, proposal: dict, references: list[dict], summary: dict | None = None
    ) -> KnowledgeCandidate:
        """Idempotently persist one candidate per completed ticket."""
        existing = await self.db.scalar(
            select(KnowledgeCandidate).where(KnowledgeCandidate.source_ticket_id == ticket_id)
        )
        if existing:
            return existing

        proposal_type = proposal.get("proposal_type", "review")
        if proposal_type not in {"create", "merge", "skip", "review"}:
            proposal_type = "review"
        target_article_id = proposal.get("target_article_id")
        if proposal_type == "merge" and target_article_id:
            target_article = await self.db.get(KnowledgeArticle, target_article_id)
            if not target_article:
                # AI may return a title or stale ID; keep it reviewable instead of
                # violating the FK and exhausting Celery retries.
                proposal_type = "review"
                target_article_id = None
        candidate = KnowledgeCandidate(
            source_ticket_id=ticket_id,
            proposal_type=proposal_type,
            target_article_id=target_article_id,
            title=(proposal.get("title") or f"工单案例 #{ticket_id[:8]}")[:200],
            content=proposal.get("content") or "",
            tags=proposal.get("tags") or [],
            summary_payload=summary or {},
            references=references or [],
            confidence=float(proposal.get("confidence") or 0.0),
            review_status="pending",
        )
        self.db.add(candidate)
        await self.db.flush()
        return candidate

    async def list_pending(self, page: int = 1, size: int = 20):
        stmt = (
            select(KnowledgeCandidate)
            .where(KnowledgeCandidate.review_status == "pending")
            .order_by(KnowledgeCandidate.created_at.desc())
        )
        rows = list((await self.db.execute(stmt.offset((page - 1) * size).limit(size))).scalars())
        from sqlalchemy import func
        total = await self.db.scalar(
            select(func.count(KnowledgeCandidate.id)).where(
                KnowledgeCandidate.review_status == "pending"
            )
        ) or 0
        return rows, total

    async def approve(self, candidate_id: str, admin_id: str, data: dict) -> KnowledgeArticle:
        candidate = await self.db.get(KnowledgeCandidate, candidate_id)
        if not candidate:
            raise NotFoundException("知识候选", candidate_id)
        if candidate.review_status != "pending":
            raise BusinessException("该知识候选已审核")

        proposal_type = data.get("proposal_type") or candidate.proposal_type
        target_id = data.get("target_article_id") or candidate.target_article_id
        if proposal_type == "skip":
            raise BusinessException("跳过候选不能批准，请改为新增/合并或直接驳回")
        if proposal_type == "merge":
            if not target_id:
                raise BusinessException("合并候选必须指定目标文章")
            article = await self.db.get(KnowledgeArticle, target_id)
            if not article:
                raise NotFoundException("知识文章", target_id)
            article.title = data.get("title") or candidate.title
            article.content = data.get("content") or candidate.content
            article.tags = data.get("tags") or candidate.tags or []
            article.current_version += 1
            article.published_at = article.published_at or datetime.now()
        else:
            article = KnowledgeArticle(
                title=data.get("title") or candidate.title,
                content=data.get("content") or candidate.content,
                category_id=data.get("category_id"),
                tags=data.get("tags") or candidate.tags or [],
                source_ticket_id=candidate.source_ticket_id,
                author_id=admin_id,
                status=1,
                published_at=datetime.now(),
            )
            self.db.add(article)

        article.status = 1
        article.content_hash = hashlib.sha256(article.content.encode()).hexdigest()
        article.index_status = "pending"
        article.index_error = None
        candidate.review_status = "approved"
        candidate.reviewed_by = admin_id
        candidate.review_note = data.get("review_note")
        candidate.reviewed_at = datetime.now()
        await self.db.flush()
        return article

    async def reject(self, candidate_id: str, admin_id: str, note: str) -> KnowledgeCandidate:
        candidate = await self.db.get(KnowledgeCandidate, candidate_id)
        if not candidate:
            raise NotFoundException("知识候选", candidate_id)
        if candidate.review_status != "pending":
            raise BusinessException("该知识候选已审核")
        candidate.review_status = "rejected"
        candidate.reviewed_by = admin_id
        candidate.review_note = note
        candidate.reviewed_at = datetime.now()
        await self.db.flush()
        return candidate
