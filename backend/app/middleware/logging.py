"""请求日志中间件"""

import time
import logging

from fastapi import FastAPI, Request
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("zhishu")


class LoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.time()
        response = await call_next(request)
        elapsed = (time.time() - start) * 1000
        logger.info(
            f"{request.method} {request.url.path} {response.status_code} {elapsed:.1f}ms"
        )
        return response


def setup_logging(app: FastAPI):
    app.add_middleware(LoggingMiddleware)
