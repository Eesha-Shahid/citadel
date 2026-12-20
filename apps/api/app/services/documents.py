import hashlib
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import OrgContext
from app.models import Document
from app.queue import JobQueue
from app.storage import Storage

# The file types we can read, and the content type we record for each.
ALLOWED_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".md": "text/markdown",
}


class UnsupportedFileError(Exception):
    """The file isn't one we can read, or isn't what its name claims."""


class DuplicateDocumentError(Exception):
    def __init__(self, existing: Document) -> None:
        self.existing = existing


def check_file(filename: str, data: bytes) -> str:
    """Return the file's extension if we can read it. Raise UnsupportedFileError if not.

    The name and the browser's content type are only claims. We check the bytes too.
    """
    if not data:
        raise UnsupportedFileError("The file is empty.")

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_TYPES:
        raise UnsupportedFileError("Upload a PDF, Word (.docx), text or Markdown file.")

    if ext == ".pdf" and not data.startswith(b"%PDF-"):
        raise UnsupportedFileError("This file is named .pdf but isn't a PDF.")
    if ext == ".docx" and not data.startswith(b"PK\x03\x04"):
        raise UnsupportedFileError("This file is named .docx but isn't a Word file.")
    if ext in (".txt", ".md"):
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise UnsupportedFileError("Text files must be UTF-8.") from exc

    return ext


async def upload_document(
    session: AsyncSession,
    ctx: OrgContext,
    storage: Storage,
    queue: JobQueue,
    *,
    filename: str,
    data: bytes,
    title: str | None = None,
) -> Document:
    # Some browsers send a full path. Keep only the name.
    filename = Path(filename).name
    ext = check_file(filename, data)
    sha256 = hashlib.sha256(data).hexdigest()

    existing = await session.scalar(
        select(Document).where(Document.org_id == ctx.org.id, Document.sha256 == sha256)
    )
    if existing is not None:
        raise DuplicateDocumentError(existing)

    document = Document(
        org_id=ctx.org.id,
        created_by=ctx.user.id,
        title=(title or Path(filename).stem).strip()[:300],
        filename=filename[:255],
        content_type=ALLOWED_TYPES[ext],
        size_bytes=len(data),
        sha256=sha256,
    )
    session.add(document)
    await session.flush()  # sends the INSERT, so Postgres gives us the id

    # Build the storage path from ids we made, never from the user's filename.
    document.storage_key = f"{ctx.org.id}/{document.id}{ext}"
    await storage.save(document.storage_key, data)

    try:
        await session.commit()
    except IntegrityError as exc:
        # Someone uploaded the same file a split second before us.
        await session.rollback()
        await storage.delete(document.storage_key)
        existing = await session.scalar(
            select(Document).where(Document.org_id == ctx.org.id, Document.sha256 == sha256)
        )
        raise DuplicateDocumentError(existing) from exc

    await session.refresh(document)
    # Only after the commit: the worker must be able to see the row when it starts.
    await queue.enqueue("ingest_document", str(document.id), str(ctx.org.id))
    return document


async def list_documents(session: AsyncSession, ctx: OrgContext) -> list[Document]:
    # The WHERE is still here on purpose. RLS is the safety net, not an excuse to skip it.
    result = await session.scalars(
        select(Document)
        .where(Document.org_id == ctx.org.id)
        .order_by(Document.created_at.desc())
    )
    return list(result)
