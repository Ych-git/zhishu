"""文件模块 Schemas"""

from datetime import datetime
from pydantic import BaseModel, ConfigDict


class FileAttachmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    file_name: str
    file_type: str
    file_size: int
    oss_key: str
    oss_url: str | None
    ticket_id: str | None
    uploader_id: str
    created_at: datetime
