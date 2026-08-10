"""管理端工单路由"""

from datetime import date, datetime, time as dt_time, timedelta

from pydantic import BaseModel, ConfigDict, Field
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_

from app.shared import get_db, APIResponse
from app.shared.response import PageResponse
from app.auth.dependencies import get_current_user, RequireAdmin
from app.ticket.schemas import (
    TicketDispatchRequest, TicketCloseRequest,
    TicketBrief, TicketDetailResponse,
)
from app.ticket.service import TicketService
from app.ticket.models import AuditLog, ServiceTicket
from app.ticket.repository import TicketRepository
from app.user.models import User
from app.common.enums import TicketStatus
from app.exception import NotFoundException

router = APIRouter()


@router.get("/admin/tickets", response_model=APIResponse[PageResponse[TicketBrief]])
async def list_all_tickets(
    status: str | None = Query(None),
    priority: str | None = Query(None),
    search: str | None = Query(None, description="标题/描述模糊搜索"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    svc = TicketService(db)
    rows, total = await svc.get_all_tickets(status, priority, page, size, search=search)

    # 批量查询用户名称
    user_ids = {t.creator_id for t in rows}
    user_ids.update(t.assignee_id for t in rows if t.assignee_id)
    user_names: dict[str, str] = {}
    if user_ids:
        u_stmt = select(User.id, User.real_name).where(User.id.in_(user_ids))
        u_rows = (await db.execute(u_stmt)).all()
        user_names = {uid: uname for uid, uname in u_rows}

    # 注入姓名到响应
    result_rows = []
    for t in rows:
        item = TicketBrief.model_validate(t)
        item.creator_name = user_names.get(t.creator_id)
        item.assignee_name = user_names.get(t.assignee_id) if t.assignee_id else None
        result_rows.append(item)

    return APIResponse.ok(data=PageResponse(total=total, page=page, size=size, rows=result_rows))


@router.get("/admin/tickets/{ticket_id}", response_model=APIResponse[TicketDetailResponse])
async def get_ticket_detail(
    ticket_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    svc = TicketService(db)
    ticket = await svc.get_ticket_detail(ticket_id)
    return APIResponse.ok(data=ticket)


@router.put("/admin/tickets/{ticket_id}/manual-dispatch", response_model=APIResponse[TicketDetailResponse])
async def manual_dispatch(
    ticket_id: str,
    request: TicketDispatchRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    svc = TicketService(db)
    ticket = await svc.manual_dispatch(
        ticket_id, current_user, request.engineer_id,
        service_fee=request.service_fee, repair_fee=request.repair_fee,
        parts_fee=request.parts_fee, remark=request.remark,
    )
    return APIResponse.ok(data=ticket, message="已手动派单并定价")


@router.put("/admin/tickets/{ticket_id}/close", response_model=APIResponse[TicketDetailResponse])
async def close_ticket(
    ticket_id: str,
    request: TicketCloseRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    svc = TicketService(db)
    ticket = await svc.close_ticket(ticket_id, current_user, request.reason)
    return APIResponse.ok(data=ticket, message="工单已关闭")


# ========== 管理员状态扭转 ==========
class AdminTransitionRequest(BaseModel):
    to_status: str = Field(..., description="目标状态")
    reason: str | None = Field(None, max_length=500, description="操作原因")


@router.put("/admin/tickets/{ticket_id}/transition", response_model=APIResponse[TicketDetailResponse])
async def admin_transition(
    ticket_id: str,
    request: AdminTransitionRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    """管理员手动扭转工单状态（如 quoting→processing / quoted→quoting 等）"""
    repo = TicketRepository(db)
    ticket = await repo.get_by_id(ticket_id)
    if not ticket:
        raise NotFoundException("工单", ticket_id)
    to_status = TicketStatus(request.to_status)
    svc = TicketService(db)
    ticket = await svc.transition_status(
        ticket, to_status, current_user, "admin_transition",
        request.reason or f"管理员将工单扭转为 {to_status.value}"
    )
    return APIResponse.ok(data=ticket, message="状态已更新")


# ========== 审计日志查询 ==========
class AuditLogBrief(BaseModel):
    id: str
    operator_id: str
    operator_name: str | None = None
    action: str
    target_type: str
    target_id: str | None
    detail: dict | None
    ip: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


@router.get("/admin/audit-logs", response_model=APIResponse[PageResponse[AuditLogBrief]])
async def list_audit_logs(
    target_type: str | None = Query(None, description="目标类型: ticket/order/quotation/user/knowledge"),
    action: str | None = Query(None, description="操作类型"),
    operator_id: str | None = Query(None),
    target_id: str | None = Query(None),
    start_date: date | None = Query(None, description="开始日期"),
    end_date: date | None = Query(None, description="结束日期"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    """查询审计日志（支持按类型/操作/操作人/时间范围筛选）"""
    offset = (page - 1) * size
    conditions = []
    if target_type:
        conditions.append(AuditLog.target_type == target_type)
    if action:
        conditions.append(AuditLog.action == action)
    if operator_id:
        conditions.append(AuditLog.operator_id == operator_id)
    if target_id:
        conditions.append(AuditLog.target_id == target_id)
    if start_date:
        conditions.append(AuditLog.created_at >= datetime.combine(start_date, dt_time.min))
    if end_date:
        conditions.append(AuditLog.created_at < datetime.combine(end_date + timedelta(days=1), dt_time.min))

    base = select(AuditLog)
    if conditions:
        base = base.where(and_(*conditions))

    total = (await db.execute(
        select(func.count(AuditLog.id)).where(and_(*conditions)) if conditions
        else select(func.count(AuditLog.id))
    )).scalar() or 0

    stmt = base.order_by(AuditLog.created_at.desc()).offset(offset).limit(size)
    rows = list((await db.execute(stmt)).scalars().all())

    # 批量查询操作人姓名
    operator_ids = list({r.operator_id for r in rows if r.operator_id})
    names: dict[str, str] = {}
    if operator_ids:
        user_stmt = select(User.id, User.real_name).where(User.id.in_(operator_ids))
        user_rows = (await db.execute(user_stmt)).all()
        names = {u_id: u_name for u_id, u_name in user_rows}

    # 组装结果
    result_rows = []
    for r in rows:
        item = AuditLogBrief.model_validate(r)
        item.operator_name = names.get(r.operator_id)
        result_rows.append(item)

    return APIResponse.ok(data=PageResponse(total=total, page=page, size=size, rows=result_rows))
