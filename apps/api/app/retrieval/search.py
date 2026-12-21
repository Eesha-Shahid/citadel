"""Two ways to find chunks: by meaning (vectors) and by words (keywords).

Both expect the session's org to be set already. Row-level security keeps every
other org's chunks out, and each query also says which org it wants, as a second
lock on the same door.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import ColumnElement, Select, cast, func, literal, select, text
from sqlalchemy.dialects.postgresql import TSQUERY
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
    # Which searches found it: "meaning", "words" or both. Filled in by hybrid search.
    via: tuple[str, ...] = ()


@dataclass
class Filters:
    """Narrow a search down. Anything left as None means "don't filter on this"."""

    document_ids: list[uuid.UUID] | None = None
    content_types: list[str] | None = None
    added_after: datetime | None = None


def _base_query(org_id: uuid.UUID, filters: Filters | None) -> Select:
    """Chunks of this org's documents that have finished processing, filtered."""
    query = (
        select(Chunk, Document.title)
        .join(Document, Document.id == Chunk.document_id)
        .where(Chunk.org_id == org_id, Document.status == DocumentStatus.READY)
    )
    if filters is None:
        return query
    if filters.document_ids is not None:
        query = query.where(Chunk.document_id.in_(filters.document_ids))
    if filters.content_types is not None:
        query = query.where(Document.content_type.in_(filters.content_types))
    if filters.added_after is not None:
        query = query.where(Document.created_at >= filters.added_after)
    return query


def _hit(chunk: Chunk, title: str, score: float) -> Hit:
    return Hit(chunk.id, chunk.document_id, title, chunk.page, chunk.text, float(score))


async def vector_search(
    session: AsyncSession,
    org_id: uuid.UUID,
    query_embedding: list[float],
    limit: int = 10,
    filters: Filters | None = None,
) -> list[Hit]:
    """The chunks whose meaning is closest to the question's."""
    # The HNSW index hands back its closest few dozen chunks, and only then do our
    # filters run. If the filters throw most of those away, you ask for 10 and get 2.
    # An iterative scan tells the index to keep walking until enough survive.
    # "relaxed_order" lets results come back slightly out of order, so we re-sort below.
    await session.execute(text("SET LOCAL hnsw.iterative_scan = relaxed_order"))

    distance = Chunk.embedding.cosine_distance(query_embedding)
    rows = await session.execute(
        _base_query(org_id, filters).add_columns(distance).order_by(distance).limit(limit)
    )
    # Cosine distance is 0 for the same meaning and grows as meanings drift apart.
    # 1 - distance turns it into a similarity, where higher is better.
    hits = [_hit(chunk, title, 1 - dist) for chunk, title, dist in rows]
    return sorted(hits, key=lambda hit: hit.score, reverse=True)


async def any_word_query(session: AsyncSession, query: str) -> ColumnElement | None:
    """A Postgres search that matches *any* of the question's words, or None.

    Postgres search normally requires *every* word. Real questions ("how long do
    refunds take?") almost never appear word for word in one chunk, so that finds
    nothing. Instead: reduce the question to its search words (dropping filler like
    "how" and "do", and stemming "refunds" to "refund"), then match any of them.
    None means the question was only filler words, so there's nothing to match.
    """
    words = await session.scalar(select(func.tsvector_to_array(func.to_tsvector("english", query))))
    if not words:
        return None
    any_word = " | ".join("'" + word.replace("'", "''") + "'" for word in words)
    return cast(literal(any_word), TSQUERY)


async def keyword_search(
    session: AsyncSession,
    org_id: uuid.UUID,
    query: str,
    limit: int = 10,
    filters: Filters | None = None,
) -> list[Hit]:
    """The chunks that contain any of the question's words, best matches first."""
    terms = await any_word_query(session, query)
    if terms is None:
        return []  # only filler words, nothing to search for

    # ts_rank_cd rewards chunks that contain more of the words, often and close together.
    rank = func.ts_rank_cd(Chunk.search_vector, terms)
    rows = await session.execute(
        _base_query(org_id, filters)
        .add_columns(rank)
        .where(Chunk.search_vector.op("@@")(terms))
        # Ties are common: short questions often match several chunks equally.
        # Break them by place in the document, which stays the same when a
        # document is read again. Ids don't: they're new every time.
        .order_by(rank.desc(), Chunk.position, Chunk.id)
        .limit(limit)
    )
    return [_hit(chunk, title, score) for chunk, title, score in rows]
