"""用户与工程师模型 — PRD 6.1 节"""

from sqlalchemy import String, Integer, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel


class User(BaseModel):
    __tablename__ = "sys_user"

    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, comment="账号")
    real_name: Mapped[str] = mapped_column(String(50), nullable=False, comment="真实姓名")
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False, comment="密码哈希")
    role: Mapped[str] = mapped_column(String(20), nullable=False, comment="角色: customer/engineer/admin")
    phone: Mapped[str | None] = mapped_column(String(20), unique=True, comment="联系电话")
    email: Mapped[str | None] = mapped_column(String(100), comment="邮箱")
    status: Mapped[int] = mapped_column(Integer, default=1, comment="状态: 1正常 0禁用")

    # 关联
    engineer_profile: Mapped["EngineerProfile | None"] = relationship(
        "EngineerProfile", back_populates="user", uselist=False
    )


class EngineerProfile(BaseModel):
    __tablename__ = "engineer_profile"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("sys_user.id"), unique=True, nullable=False, comment="关联用户ID"
    )
    skill_tags: Mapped[str | None] = mapped_column(Text, comment="技能标签JSON")
    level: Mapped[str | None] = mapped_column(String(20), comment="级别: 一线/二线/专家")
    rating: Mapped[float] = mapped_column(default=5.0, comment="综合评分 1.0-5.0")
    total_resolved: Mapped[int] = mapped_column(Integer, default=0, comment="累计解决工单数")
    avg_resolve_time: Mapped[int | None] = mapped_column(Integer, comment="平均解决时长(分钟)")
    current_load: Mapped[int] = mapped_column(Integer, default=0, comment="当前待处理工单数")

    user: Mapped["User"] = relationship("User", back_populates="engineer_profile")
