"""认证模块业务逻辑"""

import hashlib
import logging
import re

import redis.asyncio as aioredis
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.schemas import TokenResponse, UserBrief
from app.auth.utils import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.auth.repository import UserRepository
from app.config import settings
from app.exception import BusinessException, UnauthorizedException
from app.shared.sms import get_sms_client

logger = logging.getLogger("zhishu.auth")


def _is_phone_format(s: str) -> bool:
    """判断字符串是否为手机号格式（11位，1开头）"""
    return bool(re.match(r"^1[3-9]\d{9}$", s))


class AuthService:
    def __init__(self, db: AsyncSession | None):
        self.db = db
        self.user_repo = UserRepository(db) if db is not None else None

    @staticmethod
    def _build_token_response(user) -> TokenResponse:
        """为指定用户生成 Token 响应"""
        access_token = create_access_token(user.id, user.role)
        refresh_token = create_refresh_token(user.id)
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            user=UserBrief(
                id=user.id,
                username=user.username,
                real_name=user.real_name,
                role=user.role,
                phone=user.phone,
                email=user.email,
            ),
        )

    # ── 短信验证码 ──────────────────────────────────

    async def send_sms_code(self, phone_number: str, scene: str, redis: aioredis.Redis) -> None:
        """发送短信验证码 — 带 60s 发送间隔限制，验证码存入 Redis"""
        cooldown_key = f"sms:cooldown:{phone_number}:{scene}"
        try:
            if await redis.exists(cooldown_key):
                ttl = await redis.ttl(cooldown_key)
                raise BusinessException(f"验证码已发送，请{ttl}秒后再试")
        except BusinessException:
            raise
        except Exception as exc:
            # Redis 不可用时跳过冷却检查，继续发送
            logger.warning(
                "SMS cooldown check skipped: phone=%s, scene=%s, error=%s",
                phone_number, scene, exc,
            )

        sms_client = get_sms_client()
        code = await sms_client.send_verify_code(phone_number, scene)

        # 验证码存入 Redis，TTL=300s（与短信有效期一致）
        code_key = f"sms:code:{phone_number}:{scene}"
        try:
            await redis.setex(code_key, settings.SMS_CODE_TTL, code)
        except Exception as exc:
            # Redis 不可用时验证码仅存在于短信通道，走阿里云 API 校验
            logger.warning(
                "SMS code cache write skipped: phone=%s, scene=%s, error=%s",
                phone_number, scene, exc,
            )

        # 记录发送冷却
        try:
            await redis.setex(cooldown_key, settings.SMS_CODE_COOLDOWN, "1")
        except Exception as exc:
            logger.debug(
                "SMS cooldown cache write skipped: phone=%s, scene=%s, error=%s",
                phone_number, scene, exc,
            )

    async def _verify_sms_code(self, phone_number: str, code: str, scene: str, redis: aioredis.Redis) -> bool:
        """校验短信验证码 — 优先比对 Redis 中的验证码，其次走阿里云 API"""
        code_key = f"sms:code:{phone_number}:{scene}"
        try:
            stored = await redis.get(code_key)
        except Exception as exc:
            logger.warning(
                "SMS code cache read skipped: phone=%s, scene=%s, error=%s",
                phone_number, scene, exc,
            )
            stored = None

        if stored:
            if stored == code:
                try:
                    await redis.delete(code_key)  # 一次性使用
                except Exception as exc:
                    logger.debug(
                        "SMS code delete skipped after Redis verification: phone=%s, scene=%s, error=%s",
                        phone_number, scene, exc,
                    )
                return True
            return False

        # Redis 中没有，降级走阿里云 CheckSmsVerifyCode API
        sms_client = get_sms_client()
        ok = await sms_client.check_verify_code(phone_number, code)
        if ok:
            try:
                await redis.delete(code_key)
            except Exception as exc:
                logger.debug(
                    "SMS code delete skipped after provider verification: phone=%s, scene=%s, error=%s",
                    phone_number, scene, exc,
                )
        return ok

    # ── 登录 ──────────────────────────────────

    async def login(self, username: str, password: str) -> TokenResponse:
        """用户登录 — 支持用户名或手机号+密码"""
        user = await self.user_repo.get_by_username(username)

        # 用户名未匹配，尝试按手机号查找
        if not user and _is_phone_format(username):
            user = await self.user_repo.get_by_phone(username)
            if not user:
                raise UnauthorizedException("用户名或密码错误")
        elif not user:
            raise UnauthorizedException("用户名或密码错误")

        if user.status != 1:
            raise UnauthorizedException("账号已被禁用")

        if not await verify_password(password, user.password_hash):
            raise UnauthorizedException("用户名或密码错误")

        return self._build_token_response(user)

    async def login_by_sms(self, phone_number: str, verify_code: str, redis: aioredis.Redis) -> TokenResponse:
        """短信验证码登录"""
        # 校验验证码
        ok = await self._verify_sms_code(phone_number, verify_code, "login", redis)
        if not ok:
            raise BusinessException("验证码错误")

        user = await self.user_repo.get_by_phone(phone_number)
        if not user:
            raise BusinessException("该手机号未注册")

        if user.status != 1:
            raise UnauthorizedException("账号已被禁用")

        return self._build_token_response(user)

    # ── 注册 ──────────────────────────────────

    async def register(
        self,
        username: str,
        phone: str,
        verify_code: str,
        password: str,
        confirm_password: str,
        redis: aioredis.Redis,
    ) -> TokenResponse:
        """客户自助注册 — 短信验证码 + 密码，注册后自动登录"""

        # 1. 校验确认密码
        if password != confirm_password:
            raise BusinessException("两次输入的密码不一致")

        # 2. 校验短信验证码
        ok = await self._verify_sms_code(phone, verify_code, "register", redis)
        if not ok:
            raise BusinessException("验证码错误")

        # 3. 检查用户名唯一
        existing_user = await self.user_repo.get_by_username(username)
        if existing_user:
            raise BusinessException("用户名已被占用")

        # 4. 检查手机号唯一
        existing_phone = await self.user_repo.get_by_phone(phone)
        if existing_phone:
            raise BusinessException("该手机号已被注册")

        from app.user.models import User

        user = User(
            username=username,
            real_name=username,  # 默认以用户名为真实姓名，后续可在个人资料中修改
            password_hash=await hash_password(password),
            role="customer",
            phone=phone,
            status=1,
        )
        user = await self.user_repo.create(user)
        return self._build_token_response(user)

    # ── Token 刷新 ──────────────────────────────────

    async def refresh_token(self, refresh_token_str: str) -> TokenResponse:
        """刷新 Token"""
        try:
            payload = decode_token(refresh_token_str)
        except ValueError:
            raise UnauthorizedException("Token 无效或已过期")

        if payload.get("type") != "refresh":
            raise UnauthorizedException("无效的 Refresh Token")

        user_id = payload["sub"]
        user = await self.user_repo.get_by_id(user_id)
        if not user or user.status != 1:
            raise UnauthorizedException("用户不存在或已禁用")

        return self._build_token_response(user)

    # ── 用户查询 ──────────────────────────────────

    async def get_me(self, user_id: str) -> UserBrief:
        """获取当前用户信息"""
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise BusinessException("用户不存在")
        return UserBrief(
            id=user.id,
            username=user.username,
            real_name=user.real_name,
            role=user.role,
            phone=user.phone,
            email=user.email,
        )

    # ── 登出 ──────────────────────────────────

    async def logout(self, token: str, redis: aioredis.Redis, refresh_token: str | None = None) -> None:
        """退出登录 — 将 Access Token 加入黑名单，可选择同步撤销 Refresh Token"""
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        key = f"token_blacklist:{token_hash}"
        ttl = settings.JWT_ACCESS_EXPIRE_MINUTES * 60
        await redis.setex(key, ttl, "1")

        # 同步撤销 Refresh Token
        if refresh_token:
            refresh_hash = hashlib.sha256(refresh_token.encode()).hexdigest()
            refresh_key = f"token_blacklist:{refresh_hash}"
            refresh_ttl = settings.JWT_REFRESH_EXPIRE_DAYS * 86400
            await redis.setex(refresh_key, refresh_ttl, "1")
