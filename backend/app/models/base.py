"""SQLAlchemy 模型基类"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class UUIDMixin:
    """UUID 主键 Mixin"""
    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )


class TimestampMixin:
    """时间戳 Mixin — 使用 Python 侧 default 避免 MissingGreenlet

    func.now() 是 SQL 表达式，MySQL 服务端求值后 SQLAlchemy 无法知道返回值，
    必须 SELECT 回取 → 在 async 模式下触发 MissingGreenlet。
    datetime.now 在 Python 侧计算，作为字面量传入 INSERT，无需回查。
    """
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.now,
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now,
    )


class BaseModel(Base, UUIDMixin, TimestampMixin):
    """完整基类 = UUID 主键 + 时间戳"""
    __abstract__ = True
