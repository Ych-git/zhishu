"""操作审计工具 — 装饰器/上下文管理器

捕获操作前后状态变化，写入 audit_log 表。
"""

import json
from functools import wraps
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.ticket.models import AuditLog


async def write_audit(
    db: AsyncSession,
    operator_id: str,
    action: str,
    target_type: str,
    target_id: str | None = None,
    detail: dict | None = None,
    ip: str | None = None,
):
    """写入审计日志"""
    log = AuditLog(
        operator_id=operator_id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        detail=detail,
        ip=ip,
    )
    db.add(log)
    await db.flush()
