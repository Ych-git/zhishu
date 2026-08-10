"""ES 全量同步脚本 — 将 MySQL 现有数据批量索引到 Elasticsearch

用法: python -m sync_es
"""

import asyncio
import sys

from app.shared.database import async_session_factory
from app.shared.es_sync import ensure_indexes, index_document


async def sync_knowledge():
    """全量同步知识库文章"""
    from sqlalchemy import select
    from app.knowledge.models import KnowledgeArticle

    async with async_session_factory() as db:
        stmt = select(KnowledgeArticle)
        rows = (await db.execute(stmt)).scalars().all()

        for article in rows:
            doc = {
                "title": article.title,
                "content": article.content,
                "category_id": article.category_id,
                "tags": article.tags or [],
                "status": article.status,
                "view_count": article.view_count or 0,
                "author_id": article.author_id,
                "created_at": str(article.created_at),
            }
            await index_document("knowledge_articles", article.id, doc)
            print(f"  [knowledge] {article.id[:8]} — {article.title}")

        print(f"知识库文章同步完成: {len(rows)} 篇")


async def sync_tickets():
    """全量同步工单"""
    from sqlalchemy import select
    from app.ticket.models import ServiceTicket

    async with async_session_factory() as db:
        stmt = select(ServiceTicket)
        rows = (await db.execute(stmt)).scalars().all()

        for ticket in rows:
            doc = {
                "title": ticket.title,
                "description": ticket.description,
                "category": ticket.category,
                "priority": ticket.priority,
                "status": ticket.status,
                "creator_id": ticket.creator_id,
                "assignee_id": ticket.assignee_id,
                "created_at": str(ticket.created_at),
            }
            await index_document("tickets", ticket.id, doc)
            print(f"  [ticket] {ticket.id[:8]} — {ticket.title}")

        print(f"工单同步完成: {len(rows)} 条")


async def main():
    print("正在创建 ES 索引...")
    await ensure_indexes()
    print()

    print("同步知识库文章...")
    await sync_knowledge()
    print()

    print("同步工单...")
    await sync_tickets()
    print()

    print("全量同步完成！")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:
        print(f"同步失败（需要 ES 和 MySQL 运行）：{e}", file=sys.stderr)
        sys.exit(1)
