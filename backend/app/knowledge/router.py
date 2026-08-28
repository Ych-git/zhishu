"""知识库路由 — 公开 + 管理"""

from fastapi import APIRouter, Depends, Query, Body
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.shared import get_db, APIResponse
from app.shared.response import PageResponse
from app.auth.dependencies import get_current_user, RequireAdmin
from app.knowledge.service import KnowledgeService
from app.knowledge.models import KnowledgeCategory
from app.knowledge.schemas import (
    CandidateApproveRequest, CandidateRejectRequest, KnowledgeArticleBrief,
    KnowledgeArticleDetail, KnowledgeCandidateDetail, KnowledgeCategoryBrief,
)
from app.knowledge.candidate_service import KnowledgeCandidateService
from app.shared.audit import write_audit
from app.exception import NotFoundException

router = APIRouter()

# ========== 公开 ==========
@router.get("/knowledge", response_model=APIResponse[PageResponse[KnowledgeArticleBrief]])
async def list_articles(
    category_id: str | None = Query(None), page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    svc = KnowledgeService(db)
    rows, total = await svc.list_articles(category_id, page, size)
    return APIResponse.ok(data=PageResponse(total=total, page=page, size=size, rows=rows))


@router.get("/knowledge/search", response_model=APIResponse[PageResponse[KnowledgeArticleBrief]])
async def search(
    q: str = Query(..., min_length=1), category_id: str | None = Query(None),
    page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    svc = KnowledgeService(db)
    rows, total = await svc.search(q, category_id, page, size)
    return APIResponse.ok(data=PageResponse(total=total, page=page, size=size, rows=rows))


@router.get("/knowledge/{article_id}", response_model=APIResponse[KnowledgeArticleDetail])
async def get_article(article_id: str, db: AsyncSession = Depends(get_db)):
    svc = KnowledgeService(db)
    article = await svc.get_article(article_id)
    return APIResponse.ok(data=article)


@router.get("/categories", response_model=APIResponse[list[KnowledgeCategoryBrief]])
async def categories(db: AsyncSession = Depends(get_db)):
    svc = KnowledgeService(db)
    cats = await svc.list_categories()
    return APIResponse.ok(data=cats)


# ========== 管理端 ==========
@router.get("/admin/knowledge", response_model=APIResponse[PageResponse[KnowledgeArticleDetail]])
async def list_admin_articles(
    category_id: str | None = Query(None),
    status: int | None = Query(None, description="筛选状态: 0草稿 1已发布，不传则全部"),
    search: str | None = Query(None, min_length=1, max_length=200),
    page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    """管理员：列出全部文章（含草稿），支持按状态筛选"""
    svc = KnowledgeService(db)
    rows, total = await svc.list_all_articles(category_id=category_id, status=status, search=search, page=page, size=size)
    return APIResponse.ok(data=PageResponse(total=total, page=page, size=size, rows=rows))

@router.post("/admin/knowledge", response_model=APIResponse[KnowledgeArticleDetail])
async def create_article(
    title: str = Body(...), content: str = Body(...),
    category_id: str | None = Body(None), tags: list | None = Body(None), status: int = Body(0),
    db: AsyncSession = Depends(get_db), current_user=Depends(RequireAdmin),
):
    svc = KnowledgeService(db)
    article = await svc.create_article(current_user, title, content, category_id, tags, status)
    return APIResponse.ok(data=article, message="文章已创建")


@router.put("/admin/knowledge/{article_id}", response_model=APIResponse[KnowledgeArticleDetail])
async def update_article(
    article_id: str, title: str | None = Body(None), content: str | None = Body(None),
    category_id: str | None = Body(None), tags: list | None = Body(None), status: int | None = Body(None),
    db: AsyncSession = Depends(get_db), current_user=Depends(RequireAdmin),
):
    svc = KnowledgeService(db)
    data = {k: v for k, v in {"title": title, "content": content, "category_id": category_id,
                               "tags": tags, "status": status}.items() if v is not None}
    article = await svc.update_article(article_id, current_user, data)
    return APIResponse.ok(data=article, message="已更新")


@router.delete("/admin/knowledge/{article_id}")
async def delete_article(article_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(RequireAdmin)):
    svc = KnowledgeService(db)
    await svc.delete_article(article_id, current_user)
    return APIResponse.ok(message="已删除")


# ========== 管理端：分类 CRUD ==========
from pydantic import BaseModel, Field


class CategoryCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    parent_id: str | None = None
    sort: int = Field(0, ge=0)


class CategoryUpdateRequest(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    parent_id: str | None = None
    sort: int | None = Field(None, ge=0)


@router.post("/admin/categories", response_model=APIResponse[KnowledgeCategoryBrief])
async def create_category(
    request: CategoryCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    svc = KnowledgeService(db)
    cat = await svc.create_category(request.name, request.parent_id, current_user)
    if request.sort:
        cat.sort = request.sort
        await db.flush()
    return APIResponse.ok(data=cat, message="分类已创建")


@router.put("/admin/categories/{category_id}", response_model=APIResponse[KnowledgeCategoryBrief])
async def update_category(
    category_id: str,
    request: CategoryUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    stmt = select(KnowledgeCategory).where(KnowledgeCategory.id == category_id)
    r = await db.execute(stmt)
    cat = r.scalar_one_or_none()
    if not cat:
        raise NotFoundException("分类", category_id)

    update_data = request.model_dump(exclude_none=True)
    for field, val in update_data.items():
        if hasattr(cat, field):
            setattr(cat, field, val)
    await db.flush()
    await write_audit(db, current_user.id, "编辑分类", "knowledge_category", category_id)
    return APIResponse.ok(data=cat, message="分类已更新")


@router.delete("/admin/categories/{category_id}")
async def delete_category(
    category_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    stmt = select(KnowledgeCategory).where(KnowledgeCategory.id == category_id)
    r = await db.execute(stmt)
    cat = r.scalar_one_or_none()
    if not cat:
        raise NotFoundException("分类", category_id)
    await db.delete(cat)
    await db.flush()
    await write_audit(db, current_user.id, "删除分类", "knowledge_category", category_id)
    return APIResponse.ok(message="分类已删除")


# ========== 管理端：草稿审核 ==========

@router.get("/admin/knowledge/drafts", response_model=APIResponse[PageResponse[KnowledgeArticleDetail]])
async def list_drafts(
    page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    """列出所有 AI 生成的待审核草稿"""
    svc = KnowledgeService(db)
    rows, total = await svc.list_drafts(page, size)
    return APIResponse.ok(data=PageResponse(total=total, page=page, size=size, rows=rows))


@router.put("/admin/knowledge/drafts/{article_id}/publish", response_model=APIResponse[KnowledgeArticleDetail])
async def publish_draft(
    article_id: str,
    title: str | None = Body(None),
    content: str | None = Body(None),
    category_id: str | None = Body(None),
    tags: list | None = Body(None),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    """发布草稿为正式知识库文章，可同时更新内容"""
    svc = KnowledgeService(db)
    article = await svc.publish_draft(
        article_id, current_user,
        title=title, content=content, category_id=category_id, tags=tags,
    )
    return APIResponse.ok(data=article, message="文章已发布")


@router.delete("/admin/knowledge/drafts/{article_id}")
async def reject_draft(
    article_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    """驳回/删除草稿"""
    svc = KnowledgeService(db)
    await svc.reject_draft(article_id, current_user)
    return APIResponse.ok(message="草稿已删除")


# ========== 管理端：AI 知识候选审核 ==========

@router.get(
    "/admin/knowledge-candidates",
    response_model=APIResponse[PageResponse[KnowledgeCandidateDetail]],
)
async def list_knowledge_candidates(
    page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db), current_user=Depends(RequireAdmin),
):
    rows, total = await KnowledgeCandidateService(db).list_pending(page, size)
    return APIResponse.ok(data=PageResponse(total=total, page=page, size=size, rows=rows))


@router.post(
    "/admin/knowledge-candidates/{candidate_id}/approve",
    response_model=APIResponse[KnowledgeArticleDetail],
)
async def approve_knowledge_candidate(
    candidate_id: str, request: CandidateApproveRequest,
    db: AsyncSession = Depends(get_db), current_user=Depends(RequireAdmin),
):
    article = await KnowledgeCandidateService(db).approve(
        candidate_id, current_user.id, request.model_dump(exclude_none=True)
    )
    from app.outbox import OutboxService
    await OutboxService(db).add(
        "knowledge.index_article",
        {"article_id": article.id, "version": article.current_version},
        f"knowledge.index_article:{article.id}:{article.current_version}",
    )
    await db.commit()
    return APIResponse.ok(data=article, message="知识候选已批准，索引任务已提交")


@router.post(
    "/admin/knowledge-candidates/{candidate_id}/reject",
    response_model=APIResponse[KnowledgeCandidateDetail],
)
async def reject_knowledge_candidate(
    candidate_id: str, request: CandidateRejectRequest,
    db: AsyncSession = Depends(get_db), current_user=Depends(RequireAdmin),
):
    candidate = await KnowledgeCandidateService(db).reject(
        candidate_id, current_user.id, request.review_note
    )
    return APIResponse.ok(data=candidate, message="知识候选已驳回")
