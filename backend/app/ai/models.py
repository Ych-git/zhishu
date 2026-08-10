"""AI 任务记录模型 — PRD 6.1 节"""

from sqlalchemy import String, Integer, JSON
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class AITask(BaseModel):
    __tablename__ = "ai_task"

    type: Mapped[str] = mapped_column(String(20), nullable=False, comment="类型: diagnosis/dispatch/rag/summary")
    business_id: Mapped[str] = mapped_column(String(36), nullable=False, comment="关联业务ID(工单ID)")
    inputs: Mapped[dict | None] = mapped_column(JSON, comment="输入参数")
    outputs: Mapped[dict | None] = mapped_column(JSON, comment="输出结果")
    status: Mapped[int] = mapped_column(Integer, default=0, comment="状态: 0处理中 1成功 2失败")
    error_msg: Mapped[str | None] = mapped_column(String(500), comment="错误信息")
