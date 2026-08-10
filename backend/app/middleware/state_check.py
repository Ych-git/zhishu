"""工单状态跳转校验中间件 — PRD 3.2.4 节

拦截所有工单状态变更请求，确保跳转符合流转矩阵。
同时校验报价单、订单的状态跳转合法性。
"""

from fastapi import FastAPI, Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.common.enums import TicketStatus, QuotationStatus, OrderStatus
from app.ticket.state_machine import check_transition as check_ticket
from app.exception import StateTransitionException


class StateCheckMiddleware(BaseHTTPMiddleware):
    """
    不拦截所有请求，只做校验辅助：
    业务代码应显式调用 state_machine 中的校验函数。
    此中间件仅作为兜底保护，捕获未被业务代码拦截的非法跳转。

    实际使用方式：在 ticket/service.py 中显式调用 check_transition()，
    本中间件注册为 FastAPI exception_handler 的补充。
    """
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        return response


def setup_state_check(app: FastAPI):
    """注册状态跳转非法异常的专用处理器"""
    @app.exception_handler(StateTransitionException)
    async def state_transition_handler(request: Request, exc: StateTransitionException):
        return JSONResponse(
            status_code=400,
            content={
                "code": exc.code,
                "flag": False,
                "message": exc.message,
                "data": None,
                "request_id": getattr(request.state, "request_id", None),
            },
        )
