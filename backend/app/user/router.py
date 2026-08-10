"""用户管理路由 — 管理员 CRUD + 客户自助注册"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_
from sqlalchemy.orm import selectinload

from app.shared import get_db, APIResponse
from app.shared.response import PageResponse
from app.auth.dependencies import get_current_user, RequireAdmin
from app.auth.utils import hash_password
from app.auth.repository import UserRepository
from app.user.models import User, EngineerProfile
from app.user.profile_metrics import get_engineer_realtime_loads
from app.exception import BusinessException, NotFoundException


router = APIRouter()


# ================================================================
# 用户列表 Schema（内联）和响应
# ================================================================


class EngineerProfileBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    skill_tags: str | None = None
    level: str | None = None
    rating: float = 5.0
    total_resolved: int = 0
    current_load: int = 0
    avg_resolve_time: int | None = None


async def build_engineer_profile_brief(
    db: AsyncSession,
    profile: EngineerProfile,
    realtime_loads: dict[str, int] | None = None,
) -> EngineerProfileBrief:
    if realtime_loads is None:
        realtime_loads = await get_engineer_realtime_loads(db, [profile.user_id])
    result = EngineerProfileBrief.model_validate(profile)
    result.current_load = realtime_loads.get(profile.user_id, 0)
    return result


class UserListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    username: str
    real_name: str
    role: str
    phone: str | None = None
    email: str | None = None
    status: int
    created_at: datetime
    engineer_profile: EngineerProfileBrief | None = None


class UserDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    username: str
    real_name: str
    role: str
    phone: str | None = None
    email: str | None = None
    status: int
    created_at: datetime
    engineer_profile: EngineerProfileBrief | None = None


class UserCreateRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=50)
    real_name: str = Field(..., min_length=1, max_length=50)
    password: str = Field(..., min_length=8, max_length=100)
    role: str = Field(..., pattern="^(customer|engineer|admin)$")
    phone: str | None = None
    email: str | None = None
    skill_tags: str | None = None
    level: str | None = None

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("密码至少8位")
        if not any(c.isupper() for c in v):
            raise ValueError("密码必须包含大写字母")
        if not any(c.islower() for c in v):
            raise ValueError("密码必须包含小写字母")
        if not any(c.isdigit() for c in v):
            raise ValueError("密码必须包含数字")
        return v


class UserUpdateRequest(BaseModel):
    real_name: str | None = Field(None, min_length=1, max_length=50)
    phone: str | None = None
    email: str | None = None
    skill_tags: str | None = None
    level: str | None = None
    rating: float | None = Field(None, ge=1.0, le=5.0)


class ResetPasswordRequest(BaseModel):
    new_password: str = Field(..., min_length=8, max_length=100)

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("密码至少8位")
        if not any(c.isupper() for c in v):
            raise ValueError("密码必须包含大写字母")
        if not any(c.islower() for c in v):
            raise ValueError("密码必须包含小写字母")
        if not any(c.isdigit() for c in v):
            raise ValueError("密码必须包含数字")
        return v


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=50)
    real_name: str = Field(..., min_length=1, max_length=50)
    password: str = Field(..., min_length=8, max_length=100)
    phone: str | None = None
    email: str | None = None


# ================================================================
# 公开端点
# ================================================================

@router.post("/auth/register", response_model=APIResponse[UserListItem])
async def register(
    request: RegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    """客户自助注册"""
    user_repo = UserRepository(db)
    existing = await user_repo.get_by_username(request.username)
    if existing:
        raise BusinessException("用户名已被占用")

    user = User(
        username=request.username,
        real_name=request.real_name,
        password_hash=await hash_password(request.password),
        role="customer",
        phone=request.phone,
        email=request.email,
        status=1,
    )
    user = await user_repo.create(user)
    return APIResponse.ok(data=user, message="注册成功")


# ================================================================
# 管理端 CRUD
# ================================================================

@router.get("/admin/users", response_model=APIResponse[PageResponse[UserListItem]])
async def list_users(
    role: str | None = Query(None, description="角色筛选"),
    status: int | None = Query(None, description="状态 1正常/0禁用/2已删除"),
    keyword: str | None = Query(None, description="用户名/姓名模糊搜索"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    """管理员查看用户列表"""
    offset = (page - 1) * size
    conditions = []
    if role:
        conditions.append(User.role == role)
    if status is not None:
        conditions.append(User.status == status)
    else:
        conditions.append(User.status != 2)  # 默认过滤已删除用户
    if keyword:
        conditions.append(
            or_(User.username.contains(keyword), User.real_name.contains(keyword))
        )

    base = select(User).options(selectinload(User.engineer_profile))
    if conditions:
        base = base.where(and_(*conditions))

    total_stmt = select(func.count(User.id))
    if conditions:
        total_stmt = total_stmt.where(and_(*conditions))
    total = (await db.execute(total_stmt)).scalar() or 0

    stmt = base.order_by(User.created_at.desc()).offset(offset).limit(size)
    rows = (await db.execute(stmt)).scalars().all()
    engineer_ids = [u.id for u in rows if u.role == "engineer" and u.engineer_profile]
    realtime_loads = await get_engineer_realtime_loads(db, engineer_ids)

    # 为 engineer 用户附加 profile
    result_rows = []
    for u in rows:
        profile = None
        if u.role == "engineer" and u.engineer_profile:
            profile = await build_engineer_profile_brief(db, u.engineer_profile, realtime_loads)
        item = UserListItem(
            id=u.id,
            username=u.username,
            real_name=u.real_name,
            role=u.role,
            phone=u.phone,
            email=u.email,
            status=u.status,
            created_at=u.created_at,
            engineer_profile=profile,
        )
        result_rows.append(item)

    return APIResponse.ok(data=PageResponse(total=total, page=page, size=size, rows=result_rows))


@router.get("/admin/users/{user_id}", response_model=APIResponse[UserDetail])
async def get_user_detail(
    user_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    """管理员查看用户详情"""
    user_repo = UserRepository(db)
    user = await user_repo.get_by_id(user_id)
    if not user:
        raise NotFoundException("用户", user_id)

    # 查询工程师档案（避免触发懒加载）
    profile = None
    if user.role == "engineer":
        stmt = select(EngineerProfile).where(EngineerProfile.user_id == user_id)
        r = await db.execute(stmt)
        eng_profile = r.scalar_one_or_none()
        if eng_profile:
            profile = await build_engineer_profile_brief(db, eng_profile)
    result = UserDetail(
        id=user.id,
        username=user.username,
        real_name=user.real_name,
        role=user.role,
        phone=user.phone,
        email=user.email,
        status=user.status,
        created_at=user.created_at,
        engineer_profile=profile,
    )
    return APIResponse.ok(data=result)


@router.post("/admin/users", response_model=APIResponse[UserListItem])
async def create_user(
    request: UserCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    """管理员创建用户（支持创建工程师并附带技能标签）"""
    user_repo = UserRepository(db)
    existing = await user_repo.get_by_username(request.username)
    if existing:
        raise BusinessException("用户名已被占用")

    user = User(
        username=request.username,
        real_name=request.real_name,
        password_hash=await hash_password(request.password),
        role=request.role,
        phone=request.phone,
        email=request.email,
        status=1,
    )
    user = await user_repo.create(user)

    profile = None
    if request.role == "engineer":
        eng = EngineerProfile(
            user_id=user.id,
            skill_tags=request.skill_tags,
            level=request.level,
        )
        db.add(eng)
        await db.flush()
        profile = await build_engineer_profile_brief(db, eng)

    result = UserListItem(
        id=user.id,
        username=user.username,
        real_name=user.real_name,
        role=user.role,
        phone=user.phone,
        email=user.email,
        status=user.status,
        created_at=user.created_at,
        engineer_profile=profile,
    )
    return APIResponse.ok(data=result, message="用户已创建")


@router.put("/admin/users/{user_id}", response_model=APIResponse[UserDetail])
async def update_user(
    user_id: str,
    request: UserUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    """管理员编辑用户信息"""
    user_repo = UserRepository(db)
    user = await user_repo.get_by_id(user_id)
    if not user:
        raise NotFoundException("用户", user_id)

    # 更新基础字段
    update_data = request.model_dump(exclude={"skill_tags", "level", "rating"}, exclude_none=True)
    for field, val in update_data.items():
        if hasattr(user, field):
            setattr(user, field, val)
    await db.flush()

    # 更新工程师档案
    if user.role == "engineer":
        if request.skill_tags is not None or request.level is not None or request.rating is not None:
            stmt = select(EngineerProfile).where(EngineerProfile.user_id == user_id)
            r = await db.execute(stmt)
            profile = r.scalar_one_or_none()
            if profile:
                if request.skill_tags is not None:
                    profile.skill_tags = request.skill_tags
                if request.level is not None:
                    profile.level = request.level
                if request.rating is not None:
                    profile.rating = request.rating
                await db.flush()

    # 重新查询带 profile 的用户
    profile = None
    if user.role == "engineer":
        stmt = select(EngineerProfile).where(EngineerProfile.user_id == user_id)
        r = await db.execute(stmt)
        eng_profile = r.scalar_one_or_none()
        if eng_profile:
            profile = await build_engineer_profile_brief(db, eng_profile)
    result = UserDetail(
        id=user.id,
        username=user.username,
        real_name=user.real_name,
        role=user.role,
        phone=user.phone,
        email=user.email,
        status=user.status,
        created_at=user.created_at,
        engineer_profile=profile,
    )
    return APIResponse.ok(data=result, message="已更新")


@router.put("/admin/users/{user_id}/status")
async def toggle_user_status(
    user_id: str,
    status: int = Query(..., ge=0, le=1, description="1启用 0禁用"),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    """管理员启用/禁用用户"""
    user_repo = UserRepository(db)
    user = await user_repo.get_by_id(user_id)
    if not user:
        raise NotFoundException("用户", user_id)
    user.status = status
    await db.flush()
    return APIResponse.ok(message="已启用" if status == 1 else "已禁用")


@router.put("/admin/users/{user_id}/reset-password")
async def reset_password(
    user_id: str,
    request: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    """管理员重置用户密码"""
    user_repo = UserRepository(db)
    user = await user_repo.get_by_id(user_id)
    if not user:
        raise NotFoundException("用户", user_id)
    user.password_hash = await hash_password(request.new_password)
    await db.flush()
    return APIResponse.ok(message="密码已重置")


@router.delete("/admin/users/{user_id}")
async def delete_user(
    user_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireAdmin),
):
    """管理员删除用户（软删除：设置 status=2）"""
    user_repo = UserRepository(db)
    user = await user_repo.get_by_id(user_id)
    if not user:
        raise NotFoundException("用户", user_id)
    if user.id == current_user.id:
        raise BusinessException("不能删除自己")
    user.status = 2  # 2=已删除
    await db.flush()
    return APIResponse.ok(message="用户已删除")
