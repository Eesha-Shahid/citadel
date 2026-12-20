"""Two ways to find chunks: by meaning (vectors) and by words (keywords).

Both expect the session's org to be set already. Row-level security keeps every
other org's chunks out, and each query also says which org it wants, as a second
lock on the same door.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Chunk, Document, DocumentStatus


@dataclass
class Hit:
    """One chunk that matched, with what an answer needs to cite it."""

    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_title: str
    page: int
    text: str
    score: float  # higher is better; only comparable within one kind of search


def _base_query(org_id: uuid.UUID) -> Select:
    """Chunks of this org's documents that have finished processing."""
    return (
        select(Chunk, Document.title)
        .join(Document, Document.id == Chunk.document_id)
        .where(Chunk.org_id == org_id, Document.status == DocumentStatus.READY)
    )


def _hit(chunk: Chunk, title: str, score: float) -> Hit:
    return Hit(chunk.id, chunk.document_id, title, chunk.page, chunk.text, float(score))


async def vector_search(
    session: AsyncSession, org_id: uuid.UUID, query_embedding: list[float], limit: int = 10
) -> list[Hit]:
    """The chunks whose meaning is closest to the question's."""
    distance = Chunk.embedding.cosine_distance(query_embedding)
    rows = await session.execute(
        _base_query(org_id).add_columns(distance).order_by(distance).limit(limit)
    )
    # Cosine distance is 0 for the same meaning and grows as meanings drift apart.
    # 1 - distance turns it into a similarity, where higher is better.
    return [_hit(chunk, title, 1 - dist) for chunk, title, dist in rows]


async def keyword_search(
    session: AsyncSession, org_id: uuid.UUID, query: str, limit: int = 10
) -> list[Hit]:
    """The chunks that contain the question's words, best matches first."""
    terms = func.websearch_to_tsquery("english", query)
    # ts_rank_cd rewards chunks where the words appear often and close together.
    rank = func.ts_rank_cd(Chunk.search_vector, terms)
    rows = await session.execute(
        _base_query(org_id)
        .add_columns(rank)
        .where(Chunk.search_vector.op("@@")(terms))
        .order_by(rank.desc(), Chunk.id)
        .limit(limit)
    )
    return [_hit(chunk, title, score) for chunk, title, score in rows]
