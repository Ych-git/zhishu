"""Celery tasks for derived Chroma indexes."""

import asyncio
import logging

from worker.async_runner import run_async_task
from worker.celery_app import celery_app

logger = logging.getLogger("zhishu.worker.knowledge")


async def _index_article(article_id: str) -> str:
    from sqlalchemy import select
    from app.config import settings
    from app.knowledge.models import KnowledgeArticle
    from app.rag.service import RAGService
    from app.shared.database import async_session_factory

    async with async_session_factory() as db:
        article = await db.scalar(select(KnowledgeArticle).where(KnowledgeArticle.id == article_id))
        if not article:
            return "missing"
        if article.status != 1:
            return "skipped"
        if (
            article.index_status == "indexed"
            and article.indexed_version == article.current_version
            and article.embedding_model == settings.EMBEDDING_MODEL
        ):
            return "already-indexed"
        article.index_status = "indexing"
        await db.commit()
        try:
            count = await asyncio.to_thread(RAGService().index_article, {
                "id": article.id, "title": article.title, "content": article.content,
                "category_id": article.category_id, "version": article.current_version,
            })
            article.index_status = "indexed"
            article.indexed_version = article.current_version
            article.embedding_model = settings.EMBEDDING_MODEL
            article.index_error = None
            await db.commit()
            return str(count)
        except Exception as exc:
            await db.rollback()
            article = await db.scalar(select(KnowledgeArticle).where(KnowledgeArticle.id == article_id))
            if article:
                article.index_status = "failed"
                article.index_error = str(exc)[:500]
                await db.commit()
            raise


@celery_app.task(
    bind=True,
    name="zhishu.knowledge.index_article",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 5},
)
def index_knowledge_article(self, article_id: str) -> str:
    return run_async_task(_index_article(article_id))


@celery_app.task(
    bind=True,
    name="zhishu.knowledge.delete_article",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 5},
)
def delete_knowledge_article(self, article_id: str) -> str:
    from app.rag.service import RAGService
    RAGService().delete_article(article_id)
    return "deleted"


def enqueue_index_article(article_id: str) -> bool:
    try:
        index_knowledge_article.delay(article_id)
        return True
    except Exception as exc:
        logger.warning("Celery index enqueue failed: %s", exc)
        return False
