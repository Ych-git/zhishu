"""追加报价过期处理。"""

import logging
from datetime import datetime, timedelta

from sqlalchemy import select

from app.common.enums import QuotationStatus
from app.config import settings
from app.quotation.models import ServiceQuotation
from app.shared.database import async_session_factory

logger = logging.getLogger("zhishu.quotation_expiry")


async def check_expired_quotations() -> int:
    """将超过有效期且仍待支付的追加报价标记为已过期。"""
    async with async_session_factory() as db:
        try:
            cutoff = datetime.now() - timedelta(seconds=settings.ADDITIONAL_QUOTATION_EXPIRE)
            expired = list((await db.scalars(
                select(ServiceQuotation).where(
                    ServiceQuotation.quotation_type == "additional",
                    ServiceQuotation.status == QuotationStatus.PENDING.value,
                    ServiceQuotation.created_at < cutoff,
                )
            )).all())
            for quotation in expired:
                quotation.status = QuotationStatus.EXPIRED.value
            await db.commit()
            if expired:
                logger.info("Expired %s stale additional quotations", len(expired))
            return len(expired)
        except Exception:
            await db.rollback()
            logger.exception("Quotation expiry scan failed")
            raise
