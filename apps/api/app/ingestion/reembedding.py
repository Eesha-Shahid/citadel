"""Giving existing documents fresh vectors after the embedding model changes.

The text is already chunked, so only the vectors are redone. No reading or
chunking again, and the document stays searchable the whole time.
"""

import asyncio
import uuid

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.db import SessionLocal
from app.ingestion.embedding import Embedder
from app.models import Chunk, Document, DocumentStatus
from app.rls import set_current_org


async def find_stale_documents(
    admin_engine: AsyncEngine, model: str
) -> list[tuple[uuid.UUID, uuid.UUID]]:
    """Ready documents whose vectors came from another model, in every org.

    Looking across all orgs is an operator's job, so this one query uses the
    owner role. The re-embedding itself runs as the app, one org at a time.
    """
    async with admin_engine.connect() as conn:
        rows = await conn.execute(
            text(
                "SELECT id, org_id FROM documents"
                " WHERE status = 'ready' AND embedding_model IS DISTINCT FROM :model"
                " ORDER BY created_at"
            ),
            {"model": model},
        )
        return [(row.id, row.org_id) for row in rows]


async def reembed_document(
    document_id: uuid.UUID, org_id: uuid.UUID, *, embedder: Embedder
) -> None:
    async with SessionLocal() as session:
        await set_current_org(session, org_id)

        document = await session.get(Document, document_id)
        if (
            document is None
            or document.status != DocumentStatus.READY
            or document.embedding_model == embedder.model
        ):
            # Deleted, being read right now, or already done by an earlier try.
            return

        chunks = list(
            await session.scalars(
                select(Chunk).where(Chunk.document_id == document_id).order_by(Chunk.position)
            )
        )
        vectors = await asyncio.to_thread(embedder.embed, [chunk.text for chunk in chunks])
        for chunk, vector in zip(chunks, vectors, strict=True):
            chunk.embedding = vector
        document.embedding_model = embedder.model

        # One transaction: searches see all the old vectors until this commit,
        # then all the new ones. Never a mix, and never a moment with none.
        await session.commit()
