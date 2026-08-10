"""工程师自助管理路由 — 查看/更新自己的工程师档案"""

from fastapi import APIRouter, Depends, Body
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.shared import get_db, APIResponse
from app.auth.dependencies import RequireEngineer
from app.user.models import EngineerProfile
from app.user.router import build_engineer_profile_brief
from app.exception import NotFoundException

router = APIRouter()


@router.get("/engineer/profile")
async def get_my_profile(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireEngineer),
):
    """查看自己的工程师档案"""
    stmt = select(EngineerProfile).where(EngineerProfile.user_id == current_user.id)
    r = await db.execute(stmt)
    profile = r.scalar_one_or_none()
    if not profile:
        raise NotFoundException("工程师档案", f"user_id={current_user.id}")
    return APIResponse.ok(data=await build_engineer_profile_brief(db, profile))


@router.put("/engineer/profile")
async def update_my_profile(
    skill_tags: str | None = Body(None, description="技能标签"),
    level: str | None = Body(None, description="级别: 一线/二线/专家"),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(RequireEngineer),
):
    """更新自己的工程师档案（技能标签/级别）"""
    stmt = select(EngineerProfile).where(EngineerProfile.user_id == current_user.id)
    r = await db.execute(stmt)
    profile = r.scalar_one_or_none()
    if not profile:
        raise NotFoundException("工程师档案", f"user_id={current_user.id}")

    if skill_tags is not None:
        profile.skill_tags = skill_tags
    if level is not None:
        profile.level = level
    await db.flush()
    return APIResponse.ok(data=await build_engineer_profile_brief(db, profile), message="档案已更新")
