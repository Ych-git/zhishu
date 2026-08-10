"""报价超时监控 — 追加报价 24h 未支付 → 自动作废"""

import logging
from datetime import datetime, timedelta
from sqlalchemy import select
from app.shared.database import async_session_factory
from app.shared.event_publisher import publish_event, publish_delayed_event
from app.quotation.models import ServiceQuotation
from app.ticket.models import ServiceTicket
from app.common.enums import QuotationStatus
from tasks.consumer import on

logger = logging.getLogger("zhishu.quotation_tasks")

ADDITIONAL_EXPIRE_SECONDS = 24 * 3600  # 24 小时


async def _delayed_expiry(quotation_id: str, ticket_id: str | None, delay_seconds: int):
    """追加报价超时 — 使用 DLX 延迟消息替代 asyncio.sleep"""
    await publish_delayed_event("quotation.expired", {
        "quotation_id": quotation_id,
        "ticket_id": ticket_id,
    }, ttl_ms=delay_seconds * 1000)


@on("quotation.additional.created", ["quotation.additional.created"])
async def handle_quotation_additional_created(payload: dict, routing_key: str):
    quotation_id = payload.get("quotation_id")
    ticket_id = payload.get("ticket_id")
    if not quotation_id:
        return

    # 调度 24h 后自动过期（DLX 延迟消息；消费者重启后由 check_expired_quotations 兜底）
    await _delayed_expiry(quotation_id, ticket_id, ADDITIONAL_EXPIRE_SECONDS)
    logger.info(f"Additional quotation expiry scheduled: {quotation_id} (ticket={ticket_id}), expires in 24h")


@on("quotation.expired", ["quotation.expired"])
async def handle_quotation_expired(payload: dict, routing_key: str):
    quotation_id = payload.get("quotation_id")
    if not quotation_id:
        return

    async with async_session_factory() as db:
        try:
            stmt = select(ServiceQuotation).where(ServiceQuotation.id == quotation_id)
            r = await db.execute(stmt)
            quotation = r.scalar_one_or_none()
            if not quotation:
                return

            # 只作废仍为待支付的追加报价
            if quotation.quotation_type != "additional" or quotation.status != QuotationStatus.PENDING.value:
                logger.debug(f"ServiceQuotation {quotation_id} not eligible for expiry")
                return

            quotation.status = QuotationStatus.EXPIRED.value
            await db.commit()
            logger.info(f"Additional quotation expired: {quotation_id}")
        except Exception as e:
            await db.rollback()
            logger.error(f"ServiceQuotation expiry handler failed for {quotation_id}: {e}")


# 定时检查：启动时扫描所有超时的追加报价
async def check_expired_quotations():
    async with async_session_factory() as db:
        try:
            cutoff = datetime.now() - timedelta(seconds=ADDITIONAL_EXPIRE_SECONDS)
            stmt = select(ServiceQuotation).where(
                ServiceQuotation.quotation_type == "additional",
                ServiceQuotation.status == QuotationStatus.PENDING.value,
                ServiceQuotation.created_at < cutoff,
            )
            r = await db.execute(stmt)
            expired = list(r.scalars().all())
            for q in expired:
                q.status = QuotationStatus.EXPIRED.value
                logger.info(f"Startup check: expired quotation {q.id}")
            await db.commit()
            if expired:
                logger.info(f"Expired {len(expired)} stale additional quotations on startup")
        except Exception as e:
            await db.rollback()
            logger.error(f"Check expired quotations failed: {e}")
