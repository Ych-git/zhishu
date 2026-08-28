"""订单路由 — 客户端 + 管理端"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.shared import get_db, APIResponse
from app.shared.response import PageResponse
from app.auth.dependencies import get_current_user, RequireAdmin
from app.order.schemas import OrderCreateRequest, OrderBrief, OrderDetail
from app.order.service import OrderService
from app.order.models import ServiceOrder
from app.quotation.repository import QuotationRepository
from app.user.models import User
from app.ticket.models import ServiceTicket
from app.quotation.models import ServiceQuotation
from app.exception import NotFoundException, ForbiddenException

router = APIRouter()


# ========== 客户端 ==========
@router.get("/client/orders", response_model=APIResponse[PageResponse[OrderBrief]])
async def my_orders(
    status: str | None = Query(None, description="状态筛选"),
    search: str | None = Query(None, description="订单号搜索", max_length=200),
    page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    svc = OrderService(db)
    rows, total = await svc.get_customer_orders(current_user.id, page, size, status=status, search=search)
    return APIResponse.ok(data=PageResponse(total=total, page=page, size=size, rows=rows))


@router.get("/client/orders/{order_id}", response_model=APIResponse[OrderDetail])
async def order_detail(
    order_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    svc = OrderService(db)
    o = await svc.get_detail(order_id)
    if o.customer_id != current_user.id:
        raise ForbiddenException("只能查看自己的订单")
    return APIResponse.ok(data=o)


@router.post("/client/orders", response_model=APIResponse[OrderDetail])
async def create_order(
    request: OrderCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    qrepo = QuotationRepository(db)
    quotation = await qrepo.get_by_id(request.quotation_id)
    svc = OrderService(db)
    order = await svc.create_from_quotation(quotation, current_user.id)
    return APIResponse.ok(data=order, message="订单已创建")


# ========== 管理端 ==========
@router.get("/admin/orders", response_model=APIResponse[PageResponse[OrderBrief]])
async def list_all(
    status: str | None = Query(None, description="状态筛选"),
    search: str | None = Query(None, description="订单号搜索"),
    page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    svc = OrderService(db)
    rows, total = await svc.get_all(page, size, status=status, search=search)

    # 批量查用户名和工单标题
    user_ids = {o.customer_id for o in rows}
    ticket_ids = {o.ticket_id for o in rows}
    user_names: dict[str, str] = {}
    ticket_titles: dict[str, str] = {}
    if user_ids:
        u_stmt = select(User.id, User.real_name).where(User.id.in_(user_ids))
        user_names = {uid: uname for uid, uname in (await db.execute(u_stmt)).all()}
    if ticket_ids:
        t_stmt = select(ServiceTicket.id, ServiceTicket.title).where(ServiceTicket.id.in_(ticket_ids))
        ticket_titles = {tid: ttitle for tid, ttitle in (await db.execute(t_stmt)).all()}

    # 批量查报价类型
    q_ids = {o.quotation_id for o in rows}
    q_types: dict[str, str] = {}
    if q_ids:
        q_stmt = select(ServiceQuotation.id, ServiceQuotation.quotation_type).where(ServiceQuotation.id.in_(q_ids))
        q_types = {qid: qtype for qid, qtype in (await db.execute(q_stmt)).all()}

    result_rows = []
    for o in rows:
        item = OrderBrief.model_validate(o)
        item.customer_name = user_names.get(o.customer_id)
        item.ticket_title = ticket_titles.get(o.ticket_id)
        item.quotation_type = q_types.get(o.quotation_id)
        result_rows.append(item)

    return APIResponse.ok(data=PageResponse(total=total, page=page, size=size, rows=result_rows))


@router.get("/admin/orders/{order_id}", response_model=APIResponse[OrderDetail])
async def admin_detail(
    order_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    svc = OrderService(db)
    o = await svc.get_detail(order_id)
    return APIResponse.ok(data=o)


@router.get("/admin/orders/{order_id}/sub", response_model=APIResponse[list[OrderBrief]])
async def sub_orders(
    order_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    svc = OrderService(db)
    rows = await svc.get_sub_orders(order_id)
    return APIResponse.ok(data=rows)


# ========== 取消订单 ==========
@router.post("/client/orders/{order_id}/cancel", response_model=APIResponse[OrderBrief])
async def cancel_order_client(
    order_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """客户取消未支付订单"""
    svc = OrderService(db)
    order = await svc.repo.get_by_id(order_id)
    if not order:
        raise NotFoundException("订单", order_id)
    if order.customer_id != current_user.id:
        raise ForbiddenException("只能取消自己的订单")
    order = await svc.cancel(order_id)
    return APIResponse.ok(data=order, message="订单已取消")


@router.put("/admin/orders/{order_id}/cancel", response_model=APIResponse[OrderBrief])
async def cancel_order_admin(
    order_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    """管理员取消订单"""
    svc = OrderService(db)
    order = await svc.cancel(order_id)
    return APIResponse.ok(data=order, message="订单已取消")
