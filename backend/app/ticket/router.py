"""客户端工单路由 — 客户视角"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared import get_db, APIResponse
from app.shared.response import PageResponse
from app.auth.dependencies import get_current_user
from app.ticket.schemas import (
    TicketCreateRequest, TicketConfirmRequest,
    TicketBrief, TicketDetailResponse,
)
from app.ticket.service import TicketService
from app.exception import ForbiddenException

router = APIRouter()


@router.post("/tickets", response_model=APIResponse[TicketDetailResponse])
async def create_ticket(
    request: TicketCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    svc = TicketService(db)
    ticket = await svc.create_ticket(current_user, request.title, request.description, request.category)
    await db.commit()
    await svc.publish_ticket_created(ticket, request.title, request.description)
    return APIResponse.ok(data=ticket, message="工单提交成功")


@router.get("/tickets/my", response_model=APIResponse[PageResponse[TicketBrief]])
async def list_my_tickets(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    status: str | None = Query(None),
    search: str | None = Query(None, max_length=200),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    svc = TicketService(db)
    rows, total = await svc.get_client_tickets(
        current_user.id,
        page,
        size,
        status=status,
        search=search,
    )
    return APIResponse.ok(data=PageResponse(total=total, page=page, size=size, rows=rows))


@router.get("/tickets/{ticket_id}", response_model=APIResponse[TicketDetailResponse])
async def get_ticket_detail(
    ticket_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    svc = TicketService(db)
    if current_user.role == "admin":
        ticket = await svc.get_ticket_detail(ticket_id)
    elif current_user.role == "engineer":
        ticket = await svc.get_engineer_ticket_detail(ticket_id, current_user)
    else:
        ticket = await svc.get_ticket_detail(ticket_id)
        if ticket.creator_id != current_user.id:
            raise ForbiddenException("只能查看自己的工单")
    return APIResponse.ok(data=ticket)


@router.post("/tickets/{ticket_id}/confirm", response_model=APIResponse[TicketDetailResponse])
async def confirm_ticket(
    ticket_id: str,
    request: TicketConfirmRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    svc = TicketService(db)
    ticket, rating = await svc.confirm_and_rate(ticket_id, current_user, request.score, request.comment)
    return APIResponse.ok(data=ticket, message="已确认完成")


@router.post("/tickets/{ticket_id}/cancel", response_model=APIResponse[TicketDetailResponse])
async def cancel_ticket(
    ticket_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    svc = TicketService(db)
    ticket = await svc.cancel_ticket(ticket_id, current_user)
    return APIResponse.ok(data=ticket, message="工单已取消")
