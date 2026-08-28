"""知识库业务逻辑 — MySQL 存储 + ES 检索"""

import hashlib
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, update

from app.knowledge.models import KnowledgeCategory, KnowledgeArticle
from app.exception import NotFoundException, BusinessException
from app.shared.audit import write_audit
from app.shared.es_sync import publish_sync, search_index
from app.user.models import User
import logging

logger = logging.getLogger("zhishu.knowledge")


class KnowledgeService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _queue_vector_index(self, article: KnowledgeArticle) -> None:
        from app.outbox import OutboxService
        await OutboxService(self.db).add(
            "knowledge.index_article",
            {"article_id": article.id, "version": article.current_version},
            f"knowledge.index_article:{article.id}:{article.current_version}",
        )

    async def _queue_vector_delete(self, article: KnowledgeArticle) -> None:
        from app.outbox import OutboxService
        await OutboxService(self.db).add(
            "knowledge.delete_article",
            {"article_id": article.id},
            f"knowledge.delete_article:{article.id}:{article.current_version}",
        )

    # ============================================================
    # 分类
    # ============================================================
    async def list_categories(self) -> list[KnowledgeCategory]:
        stmt = select(KnowledgeCategory).where(KnowledgeCategory.status == 1).order_by(KnowledgeCategory.sort)
        r = await self.db.execute(stmt)
        return list(r.scalars().all())

    async def create_category(self, name: str, parent_id: str | None, admin: User) -> KnowledgeCategory:
        cat = KnowledgeCategory(name=name, parent_id=parent_id)
        self.db.add(cat)
        await self.db.flush()
        await write_audit(self.db, admin.id, "创建分类", "knowledge_category", cat.id)
        return cat

    # ============================================================
    # 文章 CRUD
    # ============================================================
    async def create_article(self, author: User, title: str, content: str, category_id: str | None,
                              tags: list | None, status: int = 0) -> KnowledgeArticle:
        article = KnowledgeArticle(
            title=title, content=content, category_id=category_id,
            tags=tags, author_id=author.id, status=status,
            content_hash=hashlib.sha256(content.encode()).hexdigest(),
            index_status="pending" if status == 1 else "stale",
            published_at=datetime.now() if status == 1 else None,
        )
        self.db.add(article)
        await self.db.flush()
        if status == 1:
            await self._queue_vector_index(article)
        await write_audit(self.db, author.id, "创建文章", "knowledge_article", article.id,
                          detail={"title": title})
        # 异步同步到 ES（属性必须在 await 前读取）
        es_data = {
            "title": title, "content": content, "category_id": category_id,
            "tags": tags or [], "status": status, "view_count": 0,
            "author_id": author.id, "created_at": str(article.created_at),
        }
        await publish_sync("knowledge_article", article.id, "create", es_data)
        return article

    async def update_article(self, article_id: str, admin: User, data: dict) -> KnowledgeArticle:
        article = await self._get_article(article_id)
        old_status = article.status
        old_index_data = (article.title, article.content, article.category_id)
        for field, val in data.items():
            if val is not None and hasattr(article, field):
                setattr(article, field, val)
        index_changed = old_index_data != (article.title, article.content, article.category_id)
        if index_changed:
            article.current_version += 1
            article.content_hash = hashlib.sha256(article.content.encode()).hexdigest()
        if article.status == 1 and (old_status != 1 or index_changed):
            article.index_status = "pending"
            article.index_error = None
            article.published_at = article.published_at or datetime.now()
            article.archived_at = None
        elif old_status == 1 and article.status != 1:
            article.index_status = "stale"
            article.archived_at = datetime.now()
        await self.db.flush()
        if article.status == 1 and (old_status != 1 or index_changed):
            await self._queue_vector_index(article)
        elif old_status == 1 and article.status != 1:
            await self._queue_vector_delete(article)
        await write_audit(self.db, admin.id, "编辑文章", "knowledge_article", article_id)
        # 异步同步到 ES（属性必须在 await 前读取）
        es_data = {
            "title": article.title, "content": article.content,
            "category_id": article.category_id, "tags": article.tags or [],
            "status": article.status, "view_count": article.view_count,
            "author_id": article.author_id, "created_at": str(article.created_at),
        }
        await publish_sync("knowledge_article", article_id, "update", es_data)
        return article

    async def delete_article(self, article_id: str, admin: User):
        article = await self._get_article(article_id)
        if article.status == 1:
            await self._queue_vector_delete(article)
        await self.db.delete(article)
        await self.db.flush()
        await write_audit(self.db, admin.id, "删除文章", "knowledge_article", article_id)
        # 异步同步删除到 ES
        await publish_sync("knowledge_article", article_id, "delete")

    async def create_article_draft(
        self, title: str, content: str, category: str | None = None,
        tags: list | None = None, source_ticket_id: str | None = None,
        suggestion: str | None = None,
    ) -> "KnowledgeArticle":
        """系统自动创建知识库草稿（如 AI 总结后生成）

        category 参数接受分类名称（非 UUID），自动查表映射为 category_id。
        未匹配到已有分类时 category_id 留空，管理员发布时可手动选择。
        """
        # 分类名称 → UUID 映射
        category_id: str | None = None
        if category:
            stmt = select(KnowledgeCategory).where(
                KnowledgeCategory.name == category, KnowledgeCategory.status == 1
            )
            r = await self.db.execute(stmt)
            cat = r.scalar_one_or_none()
            if cat:
                category_id = cat.id

        # suggestion 拼入内容顶部，管理员审核时可见
        final_content = content
        if suggestion:
            final_content = f"> **AI 审核建议**: {suggestion}\n\n{content}"

        article = KnowledgeArticle(
            title=title, content=final_content,
            category_id=category_id,
            tags=tags or [],
            source_ticket_id=source_ticket_id,
            author_id="system",
            status=0,  # 草稿
        )
        self.db.add(article)
        await self.db.flush()
        detail = {"title": title, "source_ticket_id": source_ticket_id}
        if suggestion:
            detail["suggestion"] = suggestion
        await write_audit(self.db, "system", "AI生成知识库草稿", "knowledge_article", article.id,
                          detail=detail)
        # 异步同步草稿到 ES
        es_data = {
            "title": title, "content": final_content, "category_id": category_id,
            "tags": tags or [], "status": 0, "view_count": 0,
            "author_id": "system", "created_at": str(article.created_at),
        }
        await publish_sync("knowledge_article", article.id, "create", es_data)
        return article

    async def list_drafts(self, page: int = 1, size: int = 20):
        """列出所有草稿（status=0），按创建时间倒序"""
        offset = (page - 1) * size
        stmt = select(KnowledgeArticle).where(KnowledgeArticle.status == 0).order_by(KnowledgeArticle.created_at.desc())
        total = (await self.db.execute(
            select(func.count(KnowledgeArticle.id)).where(KnowledgeArticle.status == 0)
        )).scalar() or 0
        rows = list((await self.db.execute(stmt.offset(offset).limit(size))).scalars().all())
        return rows, total

    async def publish_draft(
        self, article_id: str, admin: User,
        title: str | None = None, content: str | None = None,
        category_id: str | None = None, tags: list | None = None,
    ) -> "KnowledgeArticle":
        """发布草稿，可选同时更新内容（原子操作）"""
        article = await self._get_article(article_id)
        old_index_data = (article.title, article.content, article.category_id)
        if title is not None:
            article.title = title
        if content is not None:
            article.content = content
        if category_id is not None:
            article.category_id = category_id
        if tags is not None:
            article.tags = tags
        article.status = 1
        article.author_id = admin.id
        if old_index_data != (article.title, article.content, article.category_id):
            article.current_version += 1
        article.content_hash = hashlib.sha256(article.content.encode()).hexdigest()
        article.index_status = "pending"
        article.index_error = None
        article.published_at = datetime.now()
        article.archived_at = None
        await self.db.flush()
        await self._queue_vector_index(article)
        await write_audit(self.db, admin.id, "发布知识库文章", "knowledge_article", article_id)
        es_data = {
            "title": article.title, "content": article.content,
            "category_id": article.category_id, "tags": article.tags or [],
            "status": 1, "view_count": article.view_count,
            "author_id": article.author_id, "created_at": str(article.created_at),
        }
        await publish_sync("knowledge_article", article_id, "update", es_data)
        return article

    async def reject_draft(self, article_id: str, admin: User):
        """驳回/删除草稿"""
        article = await self._get_article(article_id)
        await self.db.delete(article)
        await self.db.flush()
        await write_audit(self.db, admin.id, "驳回知识库草稿", "knowledge_article", article_id)
        await publish_sync("knowledge_article", article_id, "delete")

    # ============================================================
    # 搜索 — 优先 ES，降级 MySQL
    # ============================================================
    async def search(self, query: str, category_id: str | None = None, page: int = 1, size: int = 20):
        # 尝试 ES 搜索
        try:
            result = await search_index(
                "knowledge_articles", query,
                fields=["title^2", "content"],  # title 权重更高
                from_=(page - 1) * size, size=size,
                filter_conditions={"status": 1},
            )
            if result["total"] > 0:
                # 从 MySQL 加载完整对象保持兼容
                ids = [r["id"] for r in result["items"]]
                if ids:
                    stmt = select(KnowledgeArticle).where(KnowledgeArticle.id.in_(ids))
                    rows = list((await self.db.execute(stmt)).scalars().all())
                    # 按 ES 返回顺序排列
                    id_order = {id_: i for i, id_ in enumerate(ids)}
                    rows.sort(key=lambda a: id_order.get(a.id, 999))
                    return rows, result["total"]
            logger.debug("ES returned no results, falling back to MySQL")
        except Exception as e:
            logger.warning(f"ES search failed, falling back to MySQL: {e}")

        # 降级：MySQL LIKE
        offset = (page - 1) * size
        conditions = [KnowledgeArticle.status == 1]
        if category_id:
            conditions.append(KnowledgeArticle.category_id == category_id)
        conditions.append(
            or_(
                KnowledgeArticle.title.contains(query),
                KnowledgeArticle.content.contains(query),
            )
        )
        base = select(KnowledgeArticle).where(and_(*conditions))
        total = (await self.db.execute(select(func.count(KnowledgeArticle.id)).where(and_(*conditions)))).scalar() or 0
        stmt = base.order_by(KnowledgeArticle.view_count.desc(), KnowledgeArticle.created_at.desc()).offset(offset).limit(size)
        rows = (await self.db.execute(stmt)).scalars().all()
        return list(rows), total

    async def list_all_articles(self, category_id: str | None = None, status: int | None = None,
                                 search: str | None = None, page: int = 1, size: int = 20):
        """管理员：列出全部文章（含草稿），支持按状态筛选"""
        offset = (page - 1) * size
        conditions = []
        if category_id:
            conditions.append(KnowledgeArticle.category_id == category_id)
        if status is not None:
            conditions.append(KnowledgeArticle.status == status)
        if search:
            conditions.append(
                or_(
                    KnowledgeArticle.title.contains(search),
                    KnowledgeArticle.content.contains(search),
                )
            )
        where_clause = and_(*conditions) if conditions else None
        total_stmt = select(func.count(KnowledgeArticle.id))
        if conditions:
            total_stmt = total_stmt.where(where_clause)
        total = (await self.db.execute(total_stmt)).scalar() or 0
        stmt = select(KnowledgeArticle)
        if conditions:
            stmt = stmt.where(where_clause)
        stmt = stmt.order_by(KnowledgeArticle.created_at.desc()).offset(offset).limit(size)
        rows = (await self.db.execute(stmt)).scalars().all()
        return list(rows), total

    async def list_articles(self, category_id: str | None = None, page: int = 1, size: int = 20):
        offset = (page - 1) * size
        conditions = [KnowledgeArticle.status == 1]
        if category_id:
            conditions.append(KnowledgeArticle.category_id == category_id)
        total = (await self.db.execute(select(func.count(KnowledgeArticle.id)).where(and_(*conditions)))).scalar() or 0
        stmt = (select(KnowledgeArticle).where(and_(*conditions))
                .order_by(KnowledgeArticle.created_at.desc()).offset(offset).limit(size))
        rows = (await self.db.execute(stmt)).scalars().all()
        return list(rows), total

    async def get_article(self, article_id: str) -> KnowledgeArticle:
        article = await self._get_article(article_id)
        # 原子自增，避免并发下丢失更新
        await self.db.execute(
            update(KnowledgeArticle)
            .where(KnowledgeArticle.id == article_id)
            .values(view_count=KnowledgeArticle.view_count + 1)
        )
        await self.db.flush()
        await self.db.refresh(article, ["view_count"])
        return article

    async def _get_article(self, article_id: str) -> KnowledgeArticle:
        stmt = select(KnowledgeArticle).where(KnowledgeArticle.id == article_id)
        r = await self.db.execute(stmt)
        article = r.scalar_one_or_none()
        if not article:
            raise NotFoundException("知识库文章", article_id)
        return article
