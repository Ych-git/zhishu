"""文件上传服务 — 本地存储 + 魔法数字检测"""

import uuid
import os
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.file.models import FileAttachment
from app.config import settings
from app.exception import BusinessException, NotFoundException

# PRD 要求：工单附件仅允许故障截图；通用上传接口允许安全的文档类型。
IMAGE_TYPES = {
    "image/jpeg", "image/png", "image/gif", "image/webp",
}
GENERAL_ALLOWED_TYPES = IMAGE_TYPES | {
    "text/plain",
    "application/pdf",
}
MAX_SIZE = 10 * 1024 * 1024  # 10MB（故障截图）
SAFE_EXTENSIONS = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/gif": ".gif",
    "image/webp": ".webp",
    "text/plain": ".txt",
    "application/pdf": ".pdf",
}


class FileService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def upload(self, filename: str, content_type: str, file_data: bytes, uploader_id: str,
                     ticket_id: str | None = None, log_id: str | None = None) -> FileAttachment:
        allowed_types = IMAGE_TYPES if ticket_id else GENERAL_ALLOWED_TYPES
        if content_type not in allowed_types:
            raise BusinessException(f"不支持的文件类型: {content_type}")
        if len(file_data) > MAX_SIZE:
            raise BusinessException(f"文件大小超过{MAX_SIZE // (1024*1024)}MB限制")

        # 魔法数字检测 — 防止伪造 Content-Type 上传可执行文件
        if not self._verify_magic_bytes(file_data, content_type):
            raise BusinessException(f"文件内容与声明的类型不符: {content_type}")

        # 保存到本地
        ext = SAFE_EXTENSIONS[content_type]
        oss_key = f"{datetime.now().strftime('%Y/%m/%d')}/{uuid.uuid4().hex}{ext}"
        full_path = os.path.join(settings.UPLOAD_DIR_ABS, oss_key)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, "wb") as f:
            f.write(file_data)

        attachment = FileAttachment(
            ticket_id=ticket_id, log_id=log_id,
            file_name=filename, file_type=content_type,
            file_size=len(file_data), oss_key=oss_key,
            oss_url=f"/uploads/{oss_key}", uploader_id=uploader_id,
        )
        self.db.add(attachment)
        await self.db.flush()
        return attachment

    async def get(self, file_id: str) -> FileAttachment:
        stmt = select(FileAttachment).where(FileAttachment.id == file_id)
        r = await self.db.execute(stmt)
        f = r.scalar_one_or_none()
        if not f:
            raise NotFoundException("文件", file_id)
        return f

    async def list_by_ticket(self, ticket_id: str) -> list[FileAttachment]:
        """查询工单的所有附件（按上传时间倒序）"""
        stmt = (select(FileAttachment)
                .where(FileAttachment.ticket_id == ticket_id)
                .order_by(FileAttachment.created_at.desc()))
        r = await self.db.execute(stmt)
        return list(r.scalars().all())

    async def delete(self, file_id: str):
        f = await self.get(file_id)
        full_path = os.path.join(settings.UPLOAD_DIR_ABS, f.oss_key)
        if os.path.exists(full_path):
            os.remove(full_path)
        await self.db.delete(f)
        await self.db.flush()

    @staticmethod
    def can_access(file: FileAttachment, current_user, ticket=None) -> bool:
        if current_user.role == "admin" or file.uploader_id == current_user.id:
            return True
        return bool(ticket and current_user.id in {ticket.creator_id, ticket.assignee_id})

    @staticmethod
    def _verify_magic_bytes(data: bytes, declared_type: str) -> bool:
        """通过文件头魔数验证真实文件类型"""
        if len(data) < 4:
            return False

        magic_map = {
            "image/jpeg": [b"\xFF\xD8\xFF"],
            "image/png": [b"\x89PNG"],
            "image/gif": [b"GIF8"],
            "image/webp": [b"RIFF"],
        }

        expected = magic_map.get(declared_type)
        if expected is None:
            return True  # 不在映射表中的类型跳过检查

        return any(data.startswith(m) for m in expected)
