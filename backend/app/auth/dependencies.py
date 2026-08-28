"""Authentication dependencies: current user lookup and RBAC."""

import hashlib
import json
import logging

import redis.asyncio as aioredis
from fastapi import Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.repository import UserRepository
from app.auth.utils import decode_token
from app.exception import ForbiddenException, UnauthorizedException
from app.shared import get_db
from app.shared.redis import get_redis

logger = logging.getLogger("zhishu.auth")


async def get_current_user(
    authorization: str = Header(..., description="Bearer Token"),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    """Validate access token and return the DB-bound current user."""
    if not authorization.startswith("Bearer "):
        raise UnauthorizedException("认证格式错误，需要 Bearer Token")

    token = authorization.removeprefix("Bearer ").strip()

    token_hash = hashlib.sha256(token.encode()).hexdigest()
    try:
        if await redis.exists(f"token_blacklist:{token_hash}"):
            raise UnauthorizedException("Token 已失效，请重新登录")
    except UnauthorizedException:
        raise
    except Exception as exc:
        # Redis outage should not break JWT validation; token expiry still applies.
        logger.warning("Token blacklist check skipped because Redis is unavailable: %s", exc)

    try:
        payload = decode_token(token)
    except ValueError:
        raise UnauthorizedException("Token 无效或已过期")

    if payload.get("type") != "access":
        raise UnauthorizedException("无效的 Access Token")

    user_id = payload["sub"]
    user_repo = UserRepository(db)
    user = await user_repo.get_by_id(user_id)
    if not user:
        raise UnauthorizedException("用户不存在")
    if user.status != 1:
        raise UnauthorizedException("账号已被禁用")

    try:
        await redis.set(
            f"user_cache:{user_id}",
            json.dumps(
                {
                    "id": user.id,
                    "username": user.username,
                    "real_name": user.real_name,
                    "role": user.role,
                    "phone": user.phone,
                    "email": user.email,
                    "status": user.status,
                },
                ensure_ascii=False,
            ),
            ex=60,
        )
    except Exception as exc:
        logger.debug("User cache write skipped: user_id=%s, error=%s", user_id, exc)

    return user


def require_role(*roles: str):
    """Role-based access dependency factory."""

    async def role_checker(current_user=Depends(get_current_user)):
        if current_user.role not in roles:
            role_names = {"customer": "客户", "engineer": "工程师", "admin": "管理员"}
            allowed = "/".join(role_names.get(r, r) for r in roles)
            raise ForbiddenException(f"仅 {allowed} 可执行此操作")
        return current_user

    return role_checker


RequireCustomer = require_role("customer")
RequireEngineer = require_role("engineer")
RequireAdmin = require_role("admin")
