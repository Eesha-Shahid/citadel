from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.deps import OrgContext, SessionDep, require_role
from app.models import Role
from app.schemas.documents import DocumentCreate, DocumentOut
from app.services import documents as document_service

router = APIRouter(prefix="/orgs/{org_id}/documents", tags=["documents"])

CanRead = Annotated[OrgContext, Depends(require_role(Role.VIEWER))]
CanWrite = Annotated[OrgContext, Depends(require_role(Role.MEMBER))]


@router.get("", response_model=list[DocumentOut])
async def list_documents(ctx: CanRead, session: SessionDep) -> list[DocumentOut]:
    documents = await document_service.list_documents(session, ctx)
    return [DocumentOut.model_validate(d) for d in documents]


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def create_document(data: DocumentCreate, ctx: CanWrite, session: SessionDep) -> DocumentOut:
    document = await document_service.create_document(session, ctx, data.title)
    return DocumentOut.model_validate(document)
