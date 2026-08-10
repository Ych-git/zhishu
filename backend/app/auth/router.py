"""认证模块路由"""

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, Header, Body
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared import get_db, APIResponse
from app.shared.redis import get_redis
from app.auth.schemas import (
    LoginRequest,
    RegisterRequest,
    RefreshRequest,
    TokenResponse,
    UserBrief,
    SendSmsRequest,
    SmsLoginRequest,
)
from app.auth.service import AuthService
from app.auth.dependencies import get_current_user
from app.auth.utils import verify_password, hash_password
from app.exception import UnauthorizedException, BusinessException


router = APIRouter()


# ── 登录 ──────────────────────────────────────────

@router.post("/login", response_model=APIResponse[TokenResponse])
async def login(request: LoginRequest, db: AsyncSession = Depends(get_db)):
    """密码登录 — 支持用户名或手机号"""
    auth_service = AuthService(db)
    result = await auth_service.login(request.username, request.password)
    return APIResponse.ok(data=result, message="登录成功")


@router.post("/login/sms", response_model=APIResponse[TokenResponse])
async def login_by_sms(request: SmsLoginRequest, db: AsyncSession = Depends(get_db), redis: aioredis.Redis = Depends(get_redis)):
    """短信验证码登录"""
    auth_service = AuthService(db)
    result = await auth_service.login_by_sms(request.phone_number, request.verify_code, redis)
    return APIResponse.ok(data=result, message="登录成功")


# ── 短信验证码 ──────────────────────────────────────

@router.post("/send-sms")
async def send_sms(request: SendSmsRequest, redis: aioredis.Redis = Depends(get_redis)):
    """发送短信验证码"""
    auth_service = AuthService(None)
    await auth_service.send_sms_code(request.phone_number, request.scene, redis)
    return APIResponse.ok(message="验证码已发送")


# ── 注册 ──────────────────────────────────────────

@router.post("/register", response_model=APIResponse[TokenResponse])
async def register(request: RegisterRequest, db: AsyncSession = Depends(get_db), redis: aioredis.Redis = Depends(get_redis)):
    """客户自助注册 — 短信验证码 + 密码"""
    auth_service = AuthService(db)
    result = await auth_service.register(
        username=request.username,
        phone=request.phone,
        verify_code=request.verify_code,
        redis=redis,
        password=request.password,
        confirm_password=request.confirm_password,
    )
    return APIResponse.ok(data=result, message="注册成功")


# ── 登出 ──────────────────────────────────────────

@router.post("/logout")
async def logout(
    authorization: str = Header(..., description="Bearer Token"),
    refresh_token: str | None = Body(None, description="Refresh Token（可选，传入则同步撤销）"),
    redis: aioredis.Redis = Depends(get_redis),
):
    """退出登录 — 将 Access Token 加入黑名单；若提供 Refresh Token 则同步撤销"""
    if not authorization.startswith("Bearer "):
        raise UnauthorizedException("认证格式错误")
    token = authorization.removeprefix("Bearer ").strip()
    auth_service = AuthService(None)  # logout 不需要 db
    await auth_service.logout(token, redis, refresh_token)
    return APIResponse.ok(message="已退出登录")


# ── Token 刷新 ──────────────────────────────────────

@router.post("/refresh", response_model=APIResponse[TokenResponse])
async def refresh(request: RefreshRequest, db: AsyncSession = Depends(get_db)):
    auth_service = AuthService(db)
    result = await auth_service.refresh_token(request.refresh_token)
    return APIResponse.ok(data=result, message="Token 刷新成功")


# ── 个人中心 ──────────────────────────────────────

@router.get("/me", response_model=APIResponse[UserBrief])
async def get_me(current_user=Depends(get_current_user)):
    return APIResponse.ok(
        data=UserBrief(
            id=current_user.id,
            username=current_user.username,
            real_name=current_user.real_name,
            role=current_user.role,
            phone=current_user.phone,
            email=current_user.email,
        )
    )


@router.put("/me/password")
async def change_password(
    old_password: str = Body(...),
    new_password: str = Body(..., min_length=8),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """修改当前用户密码"""
    if not await verify_password(old_password, current_user.password_hash):
        raise BusinessException("旧密码不正确")
    if old_password == new_password:
        raise BusinessException("新密码不能与旧密码相同")
    current_user.password_hash = await hash_password(new_password)
    await db.flush()
    return APIResponse.ok(message="密码已修改")


@router.put("/me/profile")
async def update_profile(
    real_name: str | None = Body(None, min_length=1, max_length=50),
    phone: str | None = Body(None),
    email: str | None = Body(None),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """修改当前用户个人信息"""
    if real_name is not None:
        current_user.real_name = real_name
    if phone is not None:
        # 手机号唯一性校验（排除自身）
        from app.auth.repository import UserRepository
        repo = UserRepository(db)
        existing = await repo.get_by_phone(phone)
        if existing and existing.id != current_user.id:
            raise BusinessException("该手机号已被其他账号绑定")
        current_user.phone = phone
    if email is not None:
        current_user.email = email
    await db.flush()
    return APIResponse.ok(data=UserBrief(
        id=current_user.id,
        username=current_user.username,
        real_name=current_user.real_name,
        role=current_user.role,
        phone=current_user.phone,
        email=current_user.email,
    ), message="个人信息已更新")
