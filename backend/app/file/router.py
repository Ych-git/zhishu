"""文件上传路由"""

from fastapi import APIRouter, Depends, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared import get_db, APIResponse
from app.auth.dependencies import get_current_user
from app.file.service import FileService
from app.file.schemas import FileAttachmentResponse
from app.exception import ForbiddenException, NotFoundException
from app.ticket.models import ServiceTicket
from sqlalchemy import select

router = APIRouter()


@router.get("/files/by-ticket/{ticket_id}", response_model=APIResponse[list[FileAttachmentResponse]])
async def list_files_by_ticket(
    ticket_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    ticket = await db.scalar(select(ServiceTicket).where(ServiceTicket.id == ticket_id))
    if not ticket:
        raise NotFoundException("工单", ticket_id)
    if current_user.role != "admin" and current_user.id not in {ticket.creator_id, ticket.assignee_id}:
        raise ForbiddenException("无权查看该工单附件")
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
    ticket = None
    if ticket_id:
        ticket = await db.scalar(select(ServiceTicket).where(ServiceTicket.id == ticket_id))
        if not ticket:
            raise NotFoundException("工单", ticket_id)
        if current_user.role != "admin" and current_user.id not in {ticket.creator_id, ticket.assignee_id}:
            raise ForbiddenException("只能向自己负责的工单上传附件")
    data = await file.read()
    svc = FileService(db)
    attachment = await svc.upload(file.filename or "upload", file.content_type or "application/octet-stream",
                                   data, current_user.id, ticket_id=ticket_id)
    # 在 session 内预序列化，避免 MissingGreenlet
    return APIResponse.ok(
        data=FileAttachmentResponse.model_validate(attachment),
        message="上传成功",
    )


@router.get("/files/{file_id}", response_model=APIResponse[FileAttachmentResponse])
async def get_file(file_id: str, db: AsyncSession = Depends(get_db), current_user=Depends(get_current_user)):
    svc = FileService(db)
    f = await svc.get(file_id)
    ticket = await db.scalar(select(ServiceTicket).where(ServiceTicket.id == f.ticket_id)) if f.ticket_id else None
    if not svc.can_access(f, current_user, ticket):
        raise ForbiddenException("无权查看该文件")
    return APIResponse.ok(data=FileAttachmentResponse.model_validate(f))


@router.delete("/files/{file_id}")
async def delete_file(
    file_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    svc = FileService(db)
    f = await svc.get(file_id)
    ticket = await db.scalar(select(ServiceTicket).where(ServiceTicket.id == f.ticket_id)) if f.ticket_id else None
    if not svc.can_access(f, current_user, ticket):
        raise ForbiddenException("无权删除该文件")
    await svc.delete(file_id)
    return APIResponse.ok(message="已删除")
