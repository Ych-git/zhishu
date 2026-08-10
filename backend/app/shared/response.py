"""统一 API 响应格式 — PRD 7.1 节"""

from typing import Any, Generic, TypeVar
from uuid import uuid4

from pydantic import BaseModel

T = TypeVar("T")


class APIResponse(BaseModel, Generic[T]):
    code: int = 200
    flag: bool = True
    message: str = "操作成功"
    data: T | None = None
    request_id: str | None = None

    @classmethod
    def ok(cls, data: T = None, message: str = "操作成功") -> "APIResponse[T]":
        return cls(code=200, flag=True, message=message, data=data, request_id=str(uuid4()))

    @classmethod
    def fail(cls, code: int, message: str, data: T = None) -> "APIResponse[T]":
        return cls(code=code, flag=False, message=message, data=data, request_id=str(uuid4()))


class PageResponse(BaseModel, Generic[T]):
    """分页响应"""
    total: int
    page: int
    size: int
    rows: list[T]


class APIListResponse(APIResponse[T]):
    data: PageResponse | None = None
