"""工程师端报价路由"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared import get_db, APIResponse
from app.shared.response import PageResponse
from app.auth.dependencies import RequireEngineer
from app.quotation.schemas import QuotationCreateRequest, AdditionalQuotationRequest, QuotationBrief, QuotationDetail
from app.quotation.service import QuotationService
from app.ticket.repository import TicketDispatchRepository
from app.ticket.models import TicketDispatch

router = APIRouter()


@router.post("/engineer/quotations", response_model=APIResponse[QuotationDetail])
async def create_quotation(
    request: QuotationCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireEngineer),
):
    svc = QuotationService(db)
    q = await svc.create_main_quotation(
        current_user, request.ticket_id, request.service_fee, request.repair_fee, request.parts_fee, request.remark,
        dispatch_id=request.dispatch_id,
    )
    return APIResponse.ok(data=q, message="报价单已生成")


@router.post("/engineer/quotations/additional", response_model=APIResponse[QuotationDetail])
async def create_additional(
    request: AdditionalQuotationRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireEngineer),
):
    svc = QuotationService(db)
    q = await svc.create_additional_quotation(
        current_user, request.ticket_id, request.parent_quotation_id,
        request.service_fee, request.repair_fee, request.parts_fee, request.remark,
    )
    return APIResponse.ok(data=q, message="追加报价已生成")


@router.get("/engineer/quotations", response_model=APIResponse[PageResponse[QuotationBrief]])
async def list_my_quotations(
    status: str | None = Query(None, description="状态筛选"),
    ticket_id: str | None = Query(None, description="工单ID筛选"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireEngineer),
):
    svc = QuotationService(db)
    rows, total = await svc.get_all(page, size, status=status, ticket_id=ticket_id, creator_id=current_user.id)
    return APIResponse.ok(data=PageResponse(total=total, page=page, size=size, rows=rows))


@router.get("/engineer/dispatches")
async def list_my_dispatches(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireEngineer),
):
    """工程师多方报价工单列表 — 查看派发给自己的待报价/已报价/已超时工单"""
    repo = TicketDispatchRepository(db)
    # 返回 pending + quoted + timeout，前端根据 status 决定是否显示报价按钮
    dispatches = await repo.get_by_engineer(current_user.id)
    result = []
    for d in dispatches:
        ticket = d.ticket
        result.append({
            "dispatch_id": d.id,
            "ticket_id": d.ticket_id,
            "ticket_title": ticket.title if ticket else "",
            "ticket_description": ticket.description if ticket else "",
            "ticket_category": ticket.category if ticket else "",
            "ticket_priority": ticket.priority if ticket else "P3",
            "ai_analysis": ticket.ai_analysis if ticket else None,
            "status": d.status,
            "expire_time": d.expire_time.isoformat() if d.expire_time else None,
            "created_at": d.created_at.isoformat() if d.created_at else None,
            "quotation_id": d.quotation_id,
        })
    return APIResponse.ok(data=result, message=f"共 {len(result)} 条竞价工单")
