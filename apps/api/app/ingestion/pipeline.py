"""The whole ingestion job: file in, searchable chunks out."""

import asyncio
import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, update

from app.db import SessionLocal
from app.ingestion.chunking import chunk_pages
from app.ingestion.embedding import Embedder
from app.ingestion.extract import ExtractionError, extract_pages
from app.ingestion.quality import ALL_GARBLED, check_pages
from app.models import Chunk, Document, DocumentStatus
from app.rls import set_current_org
from app.storage import Storage

log = logging.getLogger(__name__)

# Usually temporary (a service was down), so the advice is to try the same document again.
SOMETHING_WENT_WRONG = "Something went wrong while reading this file. Try again in a minute."


async def ingest_document(
    document_id: uuid.UUID,
    org_id: uuid.UUID,
    *,
    storage: Storage,
    embedder: Embedder,
    last_try: bool,
) -> None:
    async with SessionLocal() as session:
        # No web request here, so no one set the org for us. Without this line,
        # row-level security would hide the document and we'd find nothing.
        await set_current_org(session, org_id)

        document = await session.get(Document, document_id)
        if document is None or document.status == DocumentStatus.READY:
            # Deleted since the upload, or an earlier try already finished it.
            return

        document.status = DocumentStatus.PROCESSING
        document.error = None
        await session.commit()  # so the app can show "processing" straight away

        try:
            data = await storage.read(document.storage_key)
            # Reading, chunking and embedding are slow and block. Threads keep
            # the worker responsive while they run.
            pages = await asyncio.to_thread(extract_pages, data, document.content_type)

            # Check the text before it's embedded. Garbled pages are skipped, so
            # they can't add noise to search. Glued words are kept, but flagged.
            quality = check_pages(pages)
            if quality.all_unreadable:
                raise ExtractionError(ALL_GARBLED)
            readable = [p for p in pages if p.number not in quality.unreadable_pages]

            drafts = await asyncio.to_thread(chunk_pages, readable, embedder.count_tokens)
            vectors = await asyncio.to_thread(embedder.embed, [d.text for d in drafts])

            # A retry may find chunks from an earlier, half-finished try. Start clean.
            await session.execute(delete(Chunk).where(Chunk.document_id == document.id))
            session.add_all(
                Chunk(
                    org_id=org_id,
                    document_id=document.id,
                    position=draft.position,
                    page=draft.page,
                    text=draft.text,
                    token_count=draft.token_count,
                    embedding=vector,
                )
                for draft, vector in zip(drafts, vectors, strict=True)
            )
            document.status = DocumentStatus.READY
            document.embedding_model = embedder.model
            document.warning = quality.warning()
            document.page_count = pages[-1].number
            document.processed_at = datetime.now(UTC)
            await session.commit()

        except ExtractionError as exc:
            # The file itself is the problem. Trying again won't help.
            await _mark_failed(session, document_id, str(exc))
        except Exception:
            log.exception("Ingesting document %s failed", document_id)
            if last_try:
                await _mark_failed(session, document_id, SOMETHING_WENT_WRONG)
            else:
                raise  # arq will try again


async def _mark_failed(session, document_id: uuid.UUID, message: str) -> None:
    # Whatever broke may have left the session mid-transaction. Throw that away first.
    await session.rollback()
    await session.execute(
        update(Document)
        .where(Document.id == document_id)
        .values(status=DocumentStatus.FAILED, error=message)
    )
    await session.commit()
