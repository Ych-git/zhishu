"""统计路由，仅管理员可访问。"""

import hashlib
import json
import logging
from datetime import date

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import RequireAdmin
from app.shared import APIResponse, get_db
from app.shared.redis import get_redis
from app.statistics.service import StatisticsService

router = APIRouter()
logger = logging.getLogger("zhishu.statistics")

STATS_CACHE_TTL = 60


def _stats_cache_key(endpoint: str, start_date: date | None, end_date: date | None) -> str:
    raw = f"{start_date}:{end_date}"
    h = hashlib.md5(raw.encode()).hexdigest()
    return f"stats:{endpoint}:{h}"


async def _get_cached_stats(redis: aioredis.Redis, cache_key: str) -> dict | None:
    try:
        cached = await redis.get(cache_key)
        return json.loads(cached) if cached else None
    except Exception as exc:
        logger.debug("Statistics cache read skipped: key=%s, error=%s", cache_key, exc)
        return None


async def _set_cached_stats(redis: aioredis.Redis, cache_key: str, data: dict) -> None:
    try:
        await redis.set(
            cache_key,
            json.dumps(data, ensure_ascii=False, default=str),
            ex=STATS_CACHE_TTL,
        )
    except Exception as exc:
        logger.debug("Statistics cache write skipped: key=%s, error=%s", cache_key, exc)


@router.get("/admin/statistics/overview")
async def overview(
    start_date: date | None = Query(None, description="统计开始日期"),
    end_date: date | None = Query(None, description="统计结束日期"),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    current_user=Depends(RequireAdmin),
):
    cache_key = _stats_cache_key("overview", start_date, end_date)
    cached = await _get_cached_stats(redis, cache_key)
    if cached:
        return APIResponse.ok(data=cached)

    svc = StatisticsService(db)
    data = await svc.overview(start_date=start_date, end_date=end_date)
    await _set_cached_stats(redis, cache_key, data)
    return APIResponse.ok(data=data)


@router.get("/admin/statistics/ticket")
async def ticket_stats(
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    current_user=Depends(RequireAdmin),
):
    cache_key = _stats_cache_key("ticket", start_date, end_date)
    cached = await _get_cached_stats(redis, cache_key)
    if cached:
        return APIResponse.ok(data=cached)

    svc = StatisticsService(db)
    data = await svc.ticket_stats(start_date=start_date, end_date=end_date)
    await _set_cached_stats(redis, cache_key, data)
    return APIResponse.ok(data=data)


@router.get("/admin/statistics/engineer")
async def engineer_stats(
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    current_user=Depends(RequireAdmin),
):
    cache_key = _stats_cache_key("engineer", start_date, end_date)
    cached = await _get_cached_stats(redis, cache_key)
    if cached:
        return APIResponse.ok(data=cached)

    svc = StatisticsService(db)
    data = await svc.engineer_stats(start_date=start_date, end_date=end_date)
    await _set_cached_stats(redis, cache_key, data)
    return APIResponse.ok(data=data)


@router.get("/admin/statistics/finance")
async def finance_stats(
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    current_user=Depends(RequireAdmin),
):
    cache_key = _stats_cache_key("finance", start_date, end_date)
    cached = await _get_cached_stats(redis, cache_key)
    if cached:
        return APIResponse.ok(data=cached)

    svc = StatisticsService(db)
    data = await svc.finance_stats(start_date=start_date, end_date=end_date)
    await _set_cached_stats(redis, cache_key, data)
    return APIResponse.ok(data=data)
