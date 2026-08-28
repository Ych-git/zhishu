"""AI 服务路由"""

from fastapi import APIRouter, Depends, Body, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_

from app.shared import get_db, APIResponse
from app.shared.response import PageResponse
from app.auth.dependencies import RequireAdmin, get_current_user
from app.ai.service import AIService
from app.ai.models import AITask
from app.ai.schemas import AITaskDetail
from app.exception import ForbiddenException, NotFoundException

router = APIRouter()


async def _get_accessible_ticket(db: AsyncSession, ticket_id: str, current_user):
    from app.ticket.models import ServiceTicket

    ticket = await db.scalar(select(ServiceTicket).where(ServiceTicket.id == ticket_id))
    if not ticket:
        raise NotFoundException("工单", ticket_id)
    if current_user.role != "admin" and current_user.id not in {
        ticket.creator_id,
        ticket.assignee_id,
    }:
        raise ForbiddenException("无权访问该工单的 AI 功能")
    return ticket


@router.post("/ai/diagnosis")
async def diagnosis(
    ticket_id: str = Body(...), title: str = Body(...), description: str = Body(...),
    attachments: list | None = Body(None),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    ticket = await _get_accessible_ticket(db, ticket_id, current_user)
    if ticket.ai_analysis and not ticket.ai_analysis.get("degraded"):
        return APIResponse.ok(data=ticket.ai_analysis, message="AI 诊断结果已存在（幂等）")

    svc = AIService(db)
    result = await svc.diagnosis(ticket_id, ticket.title, ticket.description, attachments)
    return APIResponse.ok(data=result, message="分析完成" if not result.get("degraded") else "AI服务降级")


@router.post("/ai/rag/query")
async def rag_query(
    query: str = Body(...), ticket_id: str | None = Body(None),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    svc = AIService(db)
    result = await svc.rag_query(query, ticket_id)
    return APIResponse.ok(data=result)


@router.post("/ai/summary/{ticket_id}")
async def summary(
    ticket_id: str, description: str = Body(...),
    logs: list = Body(default_factory=list), comments: list = Body(default_factory=list),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    ticket = await _get_accessible_ticket(db, ticket_id, current_user)

    # 拼接处理日志和评论为 report 字符串
    def _extract_text(item, default: str = "") -> str:
        if isinstance(item, dict):
            return item.get("content", "") or item.get("summary", "") or default
        return str(item) if item else default

    report_parts = [_extract_text(log) for log in logs] + [_extract_text(c) for c in comments]
    report = "\n".join(p for p in report_parts if p)

    svc = AIService(db)
    result = await svc.summary(ticket_id, ticket.description, report)
    return APIResponse.ok(data=result, message="总结生成完成" if not result.get("degraded") else "AI服务降级")


# ========== AI 任务历史查询 ==========
@router.get("/ai/tasks", response_model=APIResponse[PageResponse[AITaskDetail]])
async def list_ai_tasks(
    type: str | None = Query(None, description="任务类型: diagnosis/dispatch/rag/summary"),
    status: int | None = Query(None, description="状态: 0处理中 1成功 2失败"),
    business_id: str | None = Query(None, description="关联工单ID"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    """AI 任务历史记录"""
    offset = (page - 1) * size
    conditions = []
    if type:
        conditions.append(AITask.type == type)
    if status is not None:
        conditions.append(AITask.status == status)
    if business_id:
        conditions.append(AITask.business_id == business_id)

    base = select(AITask)
    total_stmt = select(func.count(AITask.id))
    if conditions:
        where_clause = and_(*conditions)
        base = base.where(where_clause)
        total_stmt = total_stmt.where(where_clause)
    total = (await db.execute(total_stmt)).scalar() or 0

    stmt = base.order_by(AITask.created_at.desc()).offset(offset).limit(size)
    rows = (await db.execute(stmt)).scalars().all()
    return APIResponse[PageResponse[AITaskDetail]].ok(
        data=PageResponse[AITaskDetail](total=total, page=page, size=size, rows=rows)
    )
