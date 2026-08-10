"""文件附件模型"""

from sqlalchemy import String, Integer, BigInteger, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import BaseModel


class FileAttachment(BaseModel):
    __tablename__ = "file_attachment"

    ticket_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("service_ticket.id"), comment="关联工单ID")
    log_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("ticket_log.id"), comment="关联处理日志ID")
    article_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("knowledge_article.id"), comment="关联知识库文章ID")
    file_name: Mapped[str] = mapped_column(String(255), nullable=False, comment="原始文件名")
    file_type: Mapped[str] = mapped_column(String(50), nullable=False, comment="MIME类型")
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="文件大小(字节)")
    oss_key: Mapped[str] = mapped_column(String(500), nullable=False, comment="存储路径")
    oss_url: Mapped[str | None] = mapped_column(String(500), comment="访问URL")
    uploader_id: Mapped[str] = mapped_column(String(36), ForeignKey("sys_user.id"), nullable=False, comment="上传人ID")
