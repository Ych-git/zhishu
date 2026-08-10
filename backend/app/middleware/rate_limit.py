"""接口限流中间件 — PRD 10.2 节"""

import time
from collections import defaultdict
from fastapi import FastAPI, Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

# 限流配置: path_prefix → (max_requests, window_seconds)
RATE_LIMITS = {
    "/api/v1/auth/login": (5, 60),            # 登录: 5次/分钟
    "/api/v1/tickets": (10, 60),              # 创建工单: 10次/分钟
    "/api/v1/payment/create": (10, 60),       # 支付发起: 10次/分钟
}

# 内存计数 (生产环境替换为 Redis)
_window: dict[str, list[float]] = defaultdict(list)


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        from app.config import settings
        if settings.DEBUG:
            return await call_next(request)  # 开发模式跳过限流

        path = request.url.path
        limit = None
        for prefix, cfg in RATE_LIMITS.items():
            if path.startswith(prefix):
                limit = cfg
                break

        if limit:
            max_req, window = limit
            client_ip = request.client.host if request.client else "unknown"
            key = f"{client_ip}:{path}"
            now = time.time()

            # 清理过期记录
            _window[key] = [t for t in _window[key] if now - t < window]

            if len(_window[key]) >= max_req:
                return JSONResponse(
                    status_code=429,
                    content={"code": 429, "flag": False, "message": "操作太频繁，请稍后再试", "data": None},
                )

            _window[key].append(now)

        return await call_next(request)


def setup_rate_limit(app: FastAPI):
    app.add_middleware(RateLimitMiddleware)
