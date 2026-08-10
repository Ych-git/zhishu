"""Redis 客户端"""

import redis.asyncio as aioredis

from app.config import settings

pool = aioredis.ConnectionPool.from_url(
    settings.REDIS_URL,
    encoding="utf-8",
    decode_responses=True,
    max_connections=20,
)
redis_client = aioredis.Redis(connection_pool=pool)


async def get_redis() -> aioredis.Redis:
    """FastAPI 依赖注入：获取 Redis 客户端"""
    return redis_client
