"""支付路由"""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.shared import get_db, APIResponse
from app.auth.dependencies import get_current_user
from app.order.schemas import PaymentCreateRequest, PaymentCallbackRequest
from app.payment.service import PaymentService, PaymentException

router = APIRouter()


@router.post("/payment/create/{order_id}")
async def create_payment(
    order_id: str,
    request: PaymentCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    svc = PaymentService(db)
    result = await svc.create_payment(order_id, request.channel, current_user.id)
    return APIResponse.ok(data=result, message="支付已发起")


@router.post("/payment/callback/{channel}")
async def payment_callback(
    channel: str,
    request: Request,
    callback_data: PaymentCallbackRequest,
    db: AsyncSession = Depends(get_db),
):
    """支付回调——无需认证（第三方调用），生产环境校验 IP 白名单"""
    # IP 白名单校验（生产环境强制，sandbox/mock 跳过）
    whitelist = settings.PAY_CALLBACK_IP_WHITELIST.strip()
    if whitelist and not settings.is_pay_mock:
        client_ip = request.client.host if request.client else ""
        allowed_ips = [ip.strip() for ip in whitelist.split(",") if ip.strip()]
        if allowed_ips and client_ip not in allowed_ips:
            raise PaymentException(f"回调 IP 不在白名单: {client_ip}")

    svc = PaymentService(db)
    order = await svc.handle_callback(channel, callback_data.model_dump())
    return APIResponse.ok(data={"order_id": order.id, "status": order.status}, message="回调处理成功")


@router.get("/payment/status/{order_id}")
async def payment_status(
    order_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    svc = PaymentService(db)
    result = await svc.get_status(order_id, current_user.id, current_user.role)
    return APIResponse.ok(data=result)
