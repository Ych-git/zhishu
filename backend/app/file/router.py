"""文件上传路由"""

from fastapi import APIRouter, Depends, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared import get_db, APIResponse
from app.auth.dependencies import get_current_user
from app.file.service import FileService
from app.file.schemas import FileAttachmentResponse

router = APIRouter()


@router.get("/files/by-ticket/{ticket_id}", response_model=APIResponse[list[FileAttachmentResponse]])
async def list_files_by_ticket(ticket_id: str, db: AsyncSession = Depends(get_db)):
    svc = FileService(db)
    files = await svc.list_by_ticket(ticket_id)
    return APIResponse.ok(
        data=[FileAttachmentResponse.model_validate(f) for f in files],
        message=f"共 {len(files)} 个附件",
    )


@router.post("/files/upload", response_model=APIResponse[FileAttachmentResponse])
async def upload(
    file: UploadFile = File(...),
    ticket_id: str | None = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    data = await file.read()
    svc = FileService(db)
    attachment = await svc.upload(file.filename, file.content_type or "application/octet-stream",
                                   data, current_user.id, ticket_id=ticket_id)
    # 在 session 内预序列化，避免 MissingGreenlet
    return APIResponse.ok(
        data=FileAttachmentResponse.model_validate(attachment),
        message="上传成功",
    )


@router.get("/files/{file_id}", response_model=APIResponse[FileAttachmentResponse])
async def get_file(file_id: str, db: AsyncSession = Depends(get_db)):
    svc = FileService(db)
    f = await svc.get(file_id)
    return APIResponse.ok(data=FileAttachmentResponse.model_validate(f))


@router.delete("/files/{file_id}")
async def delete_file(
    file_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    svc = FileService(db)
    await svc.delete(file_id)
    return APIResponse.ok(message="已删除")
