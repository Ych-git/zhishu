"""智枢 (Zhishu) — 应用入口

AI 驱动的企业级售后服务与故障协同平台
"""

import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.exception import register_exception_handlers
from app.middleware import setup_cors, setup_request_id, setup_logging
from app.shared import close_rabbitmq as _close_rabbitmq


async def close_rabbitmq():
    """安全关闭 RabbitMQ 连接（可能未启动）"""
    try:
        await _close_rabbitmq()
    except Exception as exc:
        logging.getLogger("zhishu").debug("RabbitMQ close skipped: %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    logging.basicConfig(
        level=logging.DEBUG if settings.DEBUG else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    logger = logging.getLogger("zhishu")
    logger.info(f"zhishu starting in {settings.APP_ENV} mode")

    # ES 索引
    try:
        from app.shared.es_sync import ensure_indexes
        await ensure_indexes()
        logger.info("ES indexes ready")
    except Exception as e:
        logger.warning(f"ES index init skipped: {e}")

    # MQ 消费者自动启动 — 无需手动 python -m tasks.consumer
    consumer_task = None
    try:
        import tasks.ai_tasks          # noqa: F401
        import tasks.payment_tasks     # noqa: F401
        import tasks.dispatch_tasks    # noqa: F401

        import tasks.quotation_tasks   # noqa: F401
        import tasks.sync_tasks        # noqa: F401
        import tasks.bid_tasks         # noqa: F401
        from tasks.consumer import run_consumer
        consumer_task = asyncio.create_task(run_consumer())
        logger.info("MQ consumer started in background")
    except Exception as e:
        logger.warning(f"MQ consumer start skipped: {e}")

    yield

    # 关闭
    logger.info("zhishu shutting down")
    if consumer_task:
        consumer_task.cancel()
        try:
            await consumer_task
        except asyncio.CancelledError:
            pass
    await close_rabbitmq()
    try:
        from app.ai.service import client as ai_client
        if hasattr(ai_client, 'close'):
            await ai_client.close()
    except Exception as exc:
        logger.debug("AI client close skipped: %s", exc)
    try:
        from app.shared.redis import redis_client
        await redis_client.aclose()
    except Exception as exc:
        logger.debug("Redis client close skipped: %s", exc)
    try:
        from app.shared.elasticsearch import es_client
        await es_client.close()
    except Exception as exc:
        logger.debug("Elasticsearch client close skipped: %s", exc)


app = FastAPI(
    title="智枢 API",
    description="AI 驱动的企业级售后服务与故障协同平台",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# 中间件
setup_cors(app)
setup_request_id(app)
setup_logging(app)
from app.middleware.rate_limit import setup_rate_limit
setup_rate_limit(app)

# 异常处理
register_exception_handlers(app)

# 静态文件服务 — 上传文件通过 /uploads/ 访问
os.makedirs(settings.UPLOAD_DIR_ABS, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR_ABS), name="uploads")


@app.get("/health")
async def health_check():
    """健康检查"""
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "env": settings.APP_ENV,
    }


# 状态跳转校验中间件
from app.middleware.state_check import setup_state_check
setup_state_check(app)

# 路由注册
from app.auth.router import router as auth_router
app.include_router(auth_router, prefix="/api/v1/auth", tags=["认证"])

from app.ticket.router import router as ticket_client_router
from app.ticket.engineer_router import router as ticket_engineer_router
from app.ticket.admin_router import router as ticket_admin_router
app.include_router(ticket_client_router, prefix="/api/v1", tags=["工单-客户端"])
app.include_router(ticket_engineer_router, prefix="/api/v1", tags=["工单-工程师端"])
app.include_router(ticket_admin_router, prefix="/api/v1", tags=["工单-管理端"])

from app.quotation.client_router import router as quotation_client_router
from app.quotation.engineer_router import router as quotation_engineer_router
app.include_router(quotation_client_router, prefix="/api/v1", tags=["报价-客户端"])
app.include_router(quotation_engineer_router, prefix="/api/v1", tags=["报价-工程师端"])

from app.order.router import router as order_router
from app.payment.router import router as payment_router
app.include_router(order_router, prefix="/api/v1", tags=["订单"])
app.include_router(payment_router, prefix="/api/v1", tags=["支付"])

from app.knowledge.router import router as knowledge_router
from app.file.router import router as file_router
app.include_router(knowledge_router, prefix="/api/v1", tags=["知识库"])
app.include_router(file_router, prefix="/api/v1", tags=["文件"])

from app.ai.router import router as ai_router
from app.statistics.router import router as statistics_router
from app.user.router import router as user_router
from app.user.engineer_self_router import router as engineer_self_router
app.include_router(ai_router, prefix="/api/v1", tags=["AI服务"])
app.include_router(statistics_router, prefix="/api/v1", tags=["统计分析"])
app.include_router(user_router, prefix="/api/v1", tags=["用户管理"])
app.include_router(engineer_self_router, prefix="/api/v1", tags=["工程师自助"])
