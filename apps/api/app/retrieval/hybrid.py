"""Combining vector search and keyword search into one ranked list."""

import asyncio
import logging
import uuid
from dataclasses import dataclass, replace

from sqlalchemy.ext.asyncio import AsyncSession

from app.ingestion.embedding import Embedder, EmbeddingServiceError
from app.retrieval.rerank import Reranker, RerankerError
from app.retrieval.search import Filters, Hit, keyword_search, vector_search

log = logging.getLogger(__name__)

# The standard value from the paper that introduced RRF. It decides how much
# being ranked 1st beats being ranked 10th. Bigger k flattens the difference.
RRF_K = 60
# How many of the merged results the reranker reorders. More finds more, but
# every extra passage costs time: the reranker reads each one with the question.
RERANK_CANDIDATES = 20


@dataclass(frozen=True)
class SearchOutcome:
    hits: list[Hit]
    # True when only keyword search ran, because the embeddings service was down.
    degraded: bool = False
    # True when the reranker reordered the results.
    reranked: bool = False


def reciprocal_rank_fusion(ranked: dict[str, list[Hit]], k: int = RRF_K) -> list[Hit]:
    """Merge ranked lists by position, not by score.

    A vector similarity of 0.82 and a keyword rank of 0.1 are on different scales,
    so adding them up means nothing. Positions are comparable: 1st is 1st. Each
    list gives every chunk 1 / (k + its position), and the totals decide.
    A chunk near the top of both lists beats one at the top of only one.
    """
    totals: dict[uuid.UUID, float] = {}
    found_by: dict[uuid.UUID, list[str]] = {}
    first_seen: dict[uuid.UUID, Hit] = {}

    for name, hits in ranked.items():
        for position, hit in enumerate(hits, start=1):
            totals[hit.chunk_id] = totals.get(hit.chunk_id, 0.0) + 1 / (k + position)
            found_by.setdefault(hit.chunk_id, []).append(name)
            first_seen.setdefault(hit.chunk_id, hit)

    order = sorted(totals, key=lambda chunk_id: totals[chunk_id], reverse=True)
    return [
        replace(first_seen[chunk_id], score=totals[chunk_id], via=tuple(found_by[chunk_id]))
        for chunk_id in order
    ]


async def hybrid_search(
    session: AsyncSession,
    org_id: uuid.UUID,
    query: str,
    embedder: Embedder,
    limit: int = 8,
    filters: Filters | None = None,
    reranker: Reranker | None = None,
) -> SearchOutcome:
    """Search by meaning and by words, then merge the two lists.

    If the embeddings service is down, search by words alone and say so,
    instead of failing. Worse results beat no results.
    """
    # Ask each search for more than we need. A chunk ranked 15th by meaning but
    # 2nd by words can still win once the lists are merged.
    candidates = max(limit * 4, 20)
    ranked: dict[str, list[Hit]] = {}
    degraded = False

    try:
        # The HTTP call blocks, so it runs in a thread.
        query_embedding = await asyncio.to_thread(embedder.embed_query, query)
    except EmbeddingServiceError:
        # Only this error. A bug anywhere else should still fail loudly.
        log.warning("Embeddings service unavailable. Searching by words only.", exc_info=True)
        degraded = True
    else:
        ranked["meaning"] = await vector_search(
            session, org_id, query_embedding, candidates, filters
        )

    ranked["words"] = await keyword_search(session, org_id, query, candidates, filters)
    merged = reciprocal_rank_fusion(ranked)

    if reranker is None or not merged:
        return SearchOutcome(merged[:limit], degraded)

    pool = merged[:RERANK_CANDIDATES]
    try:
        scores = await asyncio.to_thread(reranker.rerank, query, [hit.text for hit in pool])
    except RerankerError:
        # Worse order beats no answer: keep the merged order.
        log.warning("Reranker unavailable. Keeping the merged order.", exc_info=True)
        return SearchOutcome(merged[:limit], degraded)

    reordered = sorted(
        (replace(hit, score=s) for hit, s in zip(pool, scores, strict=True)),
        key=lambda hit: hit.score,
        reverse=True,
    )
    return SearchOutcome(reordered[:limit], degraded, reranked=True)
