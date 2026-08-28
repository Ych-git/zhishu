"""支付中心业务逻辑：创建支付、幂等回调、金额校验和支付成功事件。"""

import logging
import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import OrderStatus as OS, TicketStatus as TS
from app.config import settings
from app.exception import BusinessException, NotFoundException, PaymentException
from app.order.models import PaymentRecord, ServiceOrder
from app.order.service import OrderService
from app.payment.mock_clients import MockAlipay, MockWechatPay
from app.quotation.models import ServiceQuotation
from app.shared.audit import write_audit
from app.shared.redis import redis_client
from app.ticket.models import ServiceTicket
from app.ticket.service import SystemOperator, TicketService

logger = logging.getLogger("zhishu.payment")

PAY_CLIENTS = {"wechat": MockWechatPay, "alipay": MockAlipay}


async def apply_payment_success(db: AsyncSession, payload: dict) -> None:
    """绑定报价工程师，并将已支付工单推进到处理中。"""
    ticket_id = payload.get("ticket_id")
    if not ticket_id:
        return

    ticket = await db.scalar(select(ServiceTicket).where(ServiceTicket.id == ticket_id))
    if not ticket:
        logger.warning("Ticket %s not found", ticket_id)
        return

    if ticket.status in {
        TS.PROCESSING.value,
        TS.CONFIRMING.value,
        TS.COMPLETED.value,
    }:
        logger.info("Payment success already applied to ticket %s", ticket_id)
        return

    if not ticket.assignee_id and ticket.quotation_id:
        quotation = await db.scalar(
            select(ServiceQuotation).where(ServiceQuotation.id == ticket.quotation_id)
        )
        if quotation:
            ticket.assignee_id = quotation.engineer_id or quotation.creator_id
            await db.flush()

    if not ticket.assignee_id:
        logger.error("Ticket %s has no assignee; manual intervention required", ticket_id)
        return

    await TicketService(db).transition_status(
        ticket,
        TS.PROCESSING,
        SystemOperator("payment_success"),
        "payment_success",
        "支付成功，工单进入处理中",
    )


class PaymentService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.order_svc = OrderService(db)

    async def create_payment(self, order_id: str, channel: str, customer_id: str) -> dict:
        """创建支付记录并返回 mock 支付参数。"""
        if channel not in PAY_CLIENTS:
            raise BusinessException(f"不支持的支付渠道: {channel}")

        order = await self.order_svc.repo.get_by_id(order_id)
        if not order:
            raise NotFoundException("订单", order_id)
        if order.status != OS.PENDING.value:
            raise BusinessException(f"订单状态不可支付（当前: {order.status}）")
        if order.customer_id != customer_id:
            raise BusinessException("只能支付自己的订单")

        client = PAY_CLIENTS[channel]
        desc = f"智枢-工单服务费-{order.order_no}"
        result = await client.create_payment(order.order_no, order.total_amount, desc, "")

        record = PaymentRecord(
            order_id=order_id,
            pay_no=self._gen_pay_no(),
            amount=order.total_amount,
            channel=channel,
            trade_no=result.get("prepay_id") or result.get("trade_no") or f"mock-trade-{uuid.uuid4().hex[:8]}",
            status="processing",
        )
        self.db.add(record)
        await self.db.flush()

        pay_result = {"pay_no": record.pay_no, **result}

        if settings.is_pay_mock:
            try:
                await self.handle_callback(channel, {
                    "pay_no": record.pay_no,
                    "out_trade_no": record.pay_no,
                    "trade_no": record.trade_no,
                    "amount": order.total_amount,
                })
            except Exception as e:
                logger.error(f"Mock callback failed: {e}", exc_info=True)

        return pay_result

    async def handle_callback(self, channel: str, callback_data: dict) -> ServiceOrder:
        """处理支付回调：先验签和验金额，再做幂等短路。"""
        client = PAY_CLIENTS.get(channel)
        if not client:
            raise PaymentException(f"未知支付渠道: {channel}")
        if not await client.verify_callback(callback_data):
            raise PaymentException("支付验签失败")

        pay_no = callback_data.get("out_trade_no") or callback_data.get("pay_no")
        if not pay_no:
            raise PaymentException("回调数据缺少支付流水号")

        lock_key = f"payment:lock:{pay_no}"
        holder = uuid.uuid4().hex
        lock_acquired = False
        lock_available = True
        try:
            lock_acquired = bool(await redis_client.set(lock_key, holder, nx=True, ex=30))
        except Exception as lock_err:
            lock_available = False
            logger.warning(
                f"Payment callback Redis lock unavailable, fallback to DB idempotency: pay_no={pay_no}, error={lock_err}"
            )

        if lock_available and not lock_acquired:
            import asyncio

            await asyncio.sleep(1)
            stmt = select(PaymentRecord).where(PaymentRecord.pay_no == pay_no)
            r = await self.db.execute(stmt)
            record = r.scalar_one_or_none()
            if record and record.status == "success":
                return await self.order_svc.repo.get_by_id(record.order_id)
            raise PaymentException(f"支付回调并发冲突: {pay_no}")

        try:
            stmt = select(PaymentRecord).where(PaymentRecord.pay_no == pay_no)
            r = await self.db.execute(stmt)
            record = r.scalar_one_or_none()
            if not record:
                raise PaymentException(f"未找到支付记录: {pay_no}")

            order = await self.order_svc.repo.get_by_id(record.order_id)
            callback_amount = callback_data.get("amount") or callback_data.get("total_fee")
            if callback_amount is None:
                raise PaymentException("回调数据缺少金额字段")
            try:
                callback_amount_int = int(callback_amount)
            except (ValueError, TypeError):
                raise PaymentException(f"无效的金额格式: {callback_amount}")
            if callback_amount_int != order.total_amount:
                raise PaymentException(
                    f"支付金额与服务端不一致: callback={callback_amount_int}, server={order.total_amount}"
                )

            if record.status == "success":
                return order

            transaction_id = callback_data.get("transaction_id") or callback_data.get("trade_no", "")
            order = await self.order_svc.mark_paid(
                record.order_id,
                channel,
                str(transaction_id),
                order.total_amount,
            )

            if order.quotation_id:
                from app.quotation.service import QuotationService

                qsvc = QuotationService(self.db)
                await qsvc.lock(order.quotation_id)

            record.status = "success"
            record.trade_no = str(transaction_id)
            record.callback_data = callback_data

            await write_audit(
                self.db,
                "system",
                "支付回调",
                "payment",
                record.id,
                detail={"pay_no": pay_no, "channel": channel, "amount": record.amount},
            )

            event_payload = {
                "order_id": record.order_id,
                "ticket_id": order.ticket_id,
                "amount": record.amount,
                "channel": channel,
                "user_id": order.customer_id,
            }

            from app.config import settings
            from app.outbox import OutboxService
            await OutboxService(self.db).add(
                "payment.success",
                event_payload,
                f"payment.success:{record.id}",
            )
            await self.db.commit()

            if settings.is_development:
                await apply_payment_success(self.db, event_payload)
                await self.db.commit()

            return order
        finally:
            release_script = (
                "if redis.call('get',KEYS[1])==ARGV[1] "
                "then return redis.call('del',KEYS[1]) else return 0 end"
            )
            try:
                if lock_acquired:
                    await redis_client.eval(release_script, 1, lock_key, holder)
            except Exception as exc:
                logger.debug("Payment callback lock release skipped: pay_no=%s, error=%s", pay_no, exc)

    async def get_status(self, order_id: str, requester_id: str, requester_role: str) -> dict:
        order = await self.order_svc.repo.get_by_id(order_id)
        if not order:
            raise NotFoundException("订单", order_id)
        if requester_role != "admin" and order.customer_id != requester_id:
            from app.exception import ForbiddenException

            raise ForbiddenException("只能查看自己的支付状态")

        stmt = (
            select(PaymentRecord)
            .where(PaymentRecord.order_id == order_id)
            .order_by(PaymentRecord.created_at.desc())
        )
        r = await self.db.execute(stmt)
        records = list(r.scalars().all())
        payments = [
            {
                "pay_no": rec.pay_no,
                "amount": rec.amount,
                "channel": rec.channel,
                "status": rec.status,
                "created_at": str(rec.created_at),
            }
            for rec in records
        ]
        return {"order_status": order.status, "payments": payments}

    def _gen_pay_no(self) -> str:
        return f"PAY{datetime.now().strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:8].upper()}"
