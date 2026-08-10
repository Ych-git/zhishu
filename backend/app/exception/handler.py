"""全局异常处理器"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.exception.base import AppException
from app.config import settings


def _cors_response(request: Request, status_code: int, content: dict) -> JSONResponse:
    """返回带 CORS header 的 JSON 响应"""
    origin = request.headers.get("origin", "")
    headers = {}
    if origin in settings.CORS_ORIGINS or "*" in settings.CORS_ORIGINS:
        headers["Access-Control-Allow-Origin"] = origin
        headers["Access-Control-Allow-Credentials"] = "true"
    return JSONResponse(status_code=status_code, content=content, headers=headers)


def register_exception_handlers(app: FastAPI):
    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException):
        return _cors_response(request,
            status_code=getattr(exc, "http_status_code", 400),
            content={
                "code": exc.code,
                "flag": False,
                "message": exc.message,
                "data": None,
                "request_id": getattr(request.state, "request_id", None),
            },
        )

    @app.exception_handler(ValidationError)
    async def validation_exception_handler(request: Request, exc: ValidationError):
        errors = exc.errors()
        messages = [f"{e['loc'][-1]}: {e['msg']}" for e in errors]
        return _cors_response(request,
            status_code=422,
            content={
                "code": 422,
                "flag": False,
                "message": "参数校验失败：" + "; ".join(messages),
                "data": None,
                "request_id": getattr(request.state, "request_id", None),
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        import logging
        logger = logging.getLogger("zhishu")
        logger.exception(f"Unhandled exception: {exc}")

        return _cors_response(request,
            status_code=500,
            content={
                "code": 500,
                "flag": False,
                "message": "服务器内部错误" if not settings.DEBUG else f"服务器内部错误: {str(exc)}",
                "data": None,
                "request_id": getattr(request.state, "request_id", None),
            },
        )
