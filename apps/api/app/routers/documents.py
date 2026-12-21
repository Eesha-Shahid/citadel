import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile, status

from app.config import get_settings
from app.deps import OrgContext, SessionDep, require_role
from app.models import DocumentStatus, Role
from app.queue import JobQueue, get_queue
from app.schemas.documents import DocumentOut
from app.services import documents as document_service
from app.services.documents import (
    DuplicateDocumentError,
    NotRetryableError,
    UnsupportedFileError,
)
from app.storage import Storage, get_storage

router = APIRouter(prefix="/orgs/{org_id}/documents", tags=["documents"])

CanRead = Annotated[OrgContext, Depends(require_role(Role.VIEWER))]
CanWrite = Annotated[OrgContext, Depends(require_role(Role.MEMBER))]
StorageDep = Annotated[Storage, Depends(get_storage)]
QueueDep = Annotated[JobQueue, Depends(get_queue)]


@router.get("", response_model=list[DocumentOut])
async def list_documents(ctx: CanRead, session: SessionDep) -> list[DocumentOut]:
    documents = await document_service.list_documents(session, ctx)
    return [DocumentOut.model_validate(d) for d in documents]


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    ctx: CanWrite,
    session: SessionDep,
    storage: StorageDep,
    queue: QueueDep,
    file: UploadFile,
    title: Annotated[str | None, Form(max_length=300)] = None,
) -> DocumentOut:
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    # Read one byte past the limit. If we get it, the file is too big.
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Files can be up to {get_settings().max_upload_mb} MB.",
        )

    try:
        document = await document_service.upload_document(
            session, ctx, storage, queue, filename=file.filename or "upload", data=data, title=title
        )
    except UnsupportedFileError as exc:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=str(exc)
        ) from exc
    except DuplicateDocumentError as exc:
        detail = f'This file is already in this workspace as "{exc.existing.title}".'
        if exc.existing.status == DocumentStatus.FAILED:
            # Uploading again won't help. Point to the thing that will.
            detail += " Reading it failed, so use Try again on it instead."
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail) from exc

    return DocumentOut.model_validate(document)


@router.post("/{document_id}/retry", response_model=DocumentOut)
async def retry_document(
    document_id: uuid.UUID, ctx: CanWrite, session: SessionDep, queue: QueueDep
) -> DocumentOut:
    try:
        document = await document_service.retry_document(session, ctx, queue, document_id)
    except NotRetryableError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only documents that couldn't be read can be tried again.",
        ) from exc
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    return DocumentOut.model_validate(document)
