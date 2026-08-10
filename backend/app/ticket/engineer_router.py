"""工程师端工单路由"""

from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared import get_db, APIResponse
from app.shared.response import PageResponse
from app.auth.dependencies import get_current_user, RequireEngineer
from app.ticket.schemas import (
    TicketProcessRequest, TicketSubmitRequest, CommentCreateRequest,
    TicketBrief, TicketDetailResponse, TicketLogResponse, TicketCommentResponse,
)
from app.ticket.service import TicketService

router = APIRouter()


@router.get("/engineer/tickets/pending-quotation", response_model=APIResponse[PageResponse[TicketBrief]])
async def list_pending_quotation(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireEngineer),
):
    """获取工程师待报价的工单（有 pending dispatch 的工单）"""
    from app.ticket.repository import TicketRepository
    repo = TicketRepository(db)
    rows, total = await repo.get_by_dispatch(current_user.id, page, size)
    return APIResponse.ok(data=PageResponse(total=total, page=page, size=size, rows=rows))


@router.get("/engineer/tickets", response_model=APIResponse[PageResponse[TicketBrief]])
async def list_my_tickets(
    status: str | None = Query(None),
    priority: str | None = Query(None),
    search: str | None = Query(None, description="标题/描述模糊搜索"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireEngineer),
):
    svc = TicketService(db)
    rows, total = await svc.get_engineer_tickets(current_user.id, page, size, status=status, priority=priority, search=search)
    return APIResponse.ok(data=PageResponse(total=total, page=page, size=size, rows=rows))


@router.get("/engineer/tickets/{ticket_id}", response_model=APIResponse[TicketDetailResponse])
async def get_ticket_detail(
    ticket_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireEngineer),
):
    svc = TicketService(db)
    ticket = await svc.get_engineer_ticket_detail(ticket_id, current_user)
    return APIResponse.ok(data=ticket)


@router.put("/engineer/tickets/{ticket_id}/accept", response_model=APIResponse[TicketDetailResponse])
async def accept_ticket(
    ticket_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireEngineer),
):
    svc = TicketService(db)
    ticket = await svc.accept_ticket(ticket_id, current_user)
    return APIResponse.ok(data=ticket, message="已受理工单")


@router.put("/engineer/tickets/{ticket_id}/process", response_model=APIResponse[TicketLogResponse])
async def process_ticket(
    ticket_id: str,
    request: TicketProcessRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireEngineer),
):
    svc = TicketService(db)
    log = await svc.add_process_log(ticket_id, current_user, request.content, request.attachments)
    return APIResponse.ok(data=log, message="处理日志已提交")


@router.put("/engineer/tickets/{ticket_id}/report", response_model=APIResponse[TicketDetailResponse])
async def save_or_submit_report(
    ticket_id: str,
    content: str = Body(..., description="处理报告内容"),
    action: str = Body("save", description="save 保存草稿 / submit 提交报告"),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireEngineer),
):
    svc = TicketService(db)
    if action == "submit":
        ticket = await svc.submit_report(ticket_id, current_user, content)
        return APIResponse.ok(data=ticket, message="报告已提交，等待客户确认")
    else:
        ticket = await svc.save_report(ticket_id, current_user, content)
        return APIResponse.ok(data=ticket, message="报告已保存草稿")


@router.put("/engineer/tickets/{ticket_id}/submit", response_model=APIResponse[TicketDetailResponse])
async def submit_for_confirmation(
    ticket_id: str,
    request: TicketSubmitRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireEngineer),
):
    svc = TicketService(db)
    ticket = await svc.submit_for_confirmation(ticket_id, current_user, request.summary)
    return APIResponse.ok(data=ticket, message="已提交，等待客户确认")


