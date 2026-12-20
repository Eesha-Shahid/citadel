"""Hybrid search: merging rankings, filtering, and the HNSW filtering trap."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text

from app.db import SessionLocal
from app.ingestion.embedding import EmbeddingServiceError
from app.retrieval.hybrid import hybrid_search, reciprocal_rank_fusion
from app.retrieval.search import Filters, Hit, vector_search
from app.rls import set_current_org
from tests.test_rls import create_org
from tests.test_search import REFUNDS, add_chunk, direction, handbook


def hit(name: str) -> Hit:
    """A stand-in hit. Only the id matters for merging."""
    return Hit(uuid.uuid5(uuid.NAMESPACE_DNS, name), uuid.uuid4(), name, 1, name, 0.0)


# --- Reciprocal Rank Fusion on its own ---------------------------------------


def test_a_chunk_both_searches_like_beats_one_only_one_loves():
    meaning = [hit("A"), hit("B"), hit("C")]
    words = [hit("D"), hit("B"), hit("E")]

    merged = reciprocal_rank_fusion({"meaning": meaning, "words": words})

    # B is 2nd in both lists. A and D are 1st in only one.
    assert merged[0].document_title == "B"
    assert merged[0].via == ("meaning", "words")
    assert {merged[1].document_title, merged[2].document_title} == {"A", "D"}


def test_scores_come_from_positions_only():
    merged = reciprocal_rank_fusion({"meaning": [hit("A"), hit("B")]}, k=60)

    assert merged[0].score == 1 / 61
    assert merged[1].score == 1 / 62
    assert merged[0].via == ("meaning",)


def test_nothing_in_nothing_out():
    assert reciprocal_rank_fusion({"meaning": [], "words": []}) == []


# --- Hybrid search against the database --------------------------------------


class QuestionEmbedder:
    """Pretends to embed the question, pointing it wherever the test says."""

    def __init__(self, vector: list[float]) -> None:
        self.vector = vector

    def embed_query(self, text: str) -> list[float]:
        return self.vector


async def hybrid_as(org_id, query, vector, **kwargs):
    async with SessionLocal() as session:
        await set_current_org(session, org_id)
        outcome = await hybrid_search(session, org_id, query, QuestionEmbedder(vector), **kwargs)
        assert not outcome.degraded
        return outcome.hits


class DownEmbedder:
    """Plays an embeddings service that is down."""

    def embed_query(self, text: str) -> list[float]:
        raise EmbeddingServiceError("Embeddings service failed: ConnectError")


async def test_search_falls_back_to_words_when_embeddings_are_down(admin_engine):
    acme = await create_org(admin_engine, "acme")
    await handbook(admin_engine, acme)

    async with SessionLocal() as session:
        await set_current_org(session, acme)
        outcome = await hybrid_search(session, acme, "how long do refunds take", DownEmbedder())

    assert outcome.degraded
    assert [hit.text for hit in outcome.hits] == ["Refunds take fourteen days."]
    assert outcome.hits[0].via == ("words",)


async def test_other_errors_are_not_hidden(admin_engine):
    acme = await create_org(admin_engine, "acme")

    class BuggyEmbedder:
        def embed_query(self, text: str) -> list[float]:
            raise ValueError("a bug, not an outage")

    async with SessionLocal() as session:
        await set_current_org(session, acme)
        with pytest.raises(ValueError):
            await hybrid_search(session, acme, "refunds", BuggyEmbedder())


async def test_hybrid_finds_what_either_search_finds(admin_engine):
    acme = await create_org(admin_engine, "acme")
    await handbook(admin_engine, acme)

    # The question's meaning points at refunds, but it also names an exact badge code.
    hits = await hybrid_as(acme, "refunds and badge SKU-4471", REFUNDS)

    by_text = {h.text: h for h in hits}
    assert by_text["Refunds take fourteen days."].via == ("meaning", "words")
    assert "words" in by_text["Badge SKU-4471 opens the server room."].via
    # Found by both searches, so it comes first.
    assert hits[0].text == "Refunds take fourteen days."


async def test_hybrid_respects_the_limit(admin_engine):
    acme = await create_org(admin_engine, "acme")
    await handbook(admin_engine, acme)

    assert len(await hybrid_as(acme, "refunds", REFUNDS, limit=2)) == 2


# --- Filters ------------------------------------------------------------------


async def add_typed_doc(admin_engine, org_id, title, content_type, created_at=None) -> uuid.UUID:
    async with admin_engine.begin() as conn:
        return await conn.scalar(
            text(
                "INSERT INTO documents (org_id, title, status, content_type, created_at)"
                " VALUES (:org, :title, 'ready', :type, coalesce(:at, now())) RETURNING id"
            ),
            {"org": org_id, "title": title, "type": content_type, "at": created_at},
        )


async def two_documents(admin_engine, org_id):
    old_pdf = await add_typed_doc(
        admin_engine,
        org_id,
        "Old policy",
        "application/pdf",
        datetime.now(UTC) - timedelta(days=400),
    )
    new_md = await add_typed_doc(admin_engine, org_id, "New FAQ", "text/markdown")
    await add_chunk(admin_engine, org_id, old_pdf, "Refunds took 30 days.", REFUNDS)
    await add_chunk(admin_engine, org_id, new_md, "Refunds take 14 days.", REFUNDS)
    return old_pdf, new_md


async def titles(org_id, filters):
    hits = await hybrid_as(org_id, "refunds", REFUNDS, filters=filters)
    return sorted({h.document_title for h in hits})


async def test_filter_by_document(admin_engine):
    acme = await create_org(admin_engine, "acme")
    old_pdf, _ = await two_documents(admin_engine, acme)

    assert await titles(acme, Filters(document_ids=[old_pdf])) == ["Old policy"]


async def test_filter_by_file_type(admin_engine):
    acme = await create_org(admin_engine, "acme")
    await two_documents(admin_engine, acme)

    assert await titles(acme, Filters(content_types=["text/markdown"])) == ["New FAQ"]


async def test_filter_by_date_added(admin_engine):
    acme = await create_org(admin_engine, "acme")
    await two_documents(admin_engine, acme)

    last_month = datetime.now(UTC) - timedelta(days=30)
    assert await titles(acme, Filters(added_after=last_month)) == ["New FAQ"]


async def test_no_filters_means_everything(admin_engine):
    acme = await create_org(admin_engine, "acme")
    await two_documents(admin_engine, acme)

    assert await titles(acme, Filters()) == ["New FAQ", "Old policy"]


# --- The filtering trap -------------------------------------------------------


async def crowded_index(admin_engine, org_id):
    """150 chunks close to the question in one PDF, and 3 far away in a Markdown file."""
    big = await add_typed_doc(admin_engine, org_id, "Big manual", "application/pdf")
    small = await add_typed_doc(admin_engine, org_id, "Small FAQ", "text/markdown")
    for i in range(150):
        await add_chunk(admin_engine, org_id, big, f"Manual part {i}.", direction(1, i / 1000), i)
    for i in range(3):
        await add_chunk(admin_engine, org_id, small, f"FAQ part {i}.", direction(0.3, i / 10, 1), i)


FILTERED = (
    "SELECT c.id FROM chunks c JOIN documents d ON d.id = c.document_id"
    " WHERE d.content_type = 'text/markdown'"
    " ORDER BY c.embedding <=> CAST(:q AS vector) LIMIT 3"
)


async def test_the_trap_and_the_fix(admin_engine):
    acme = await create_org(admin_engine, "acme")
    await crowded_index(admin_engine, acme)

    async with admin_engine.connect() as conn:
        trans = await conn.begin()
        # On a small table Postgres is clever: it finds the Markdown documents first,
        # then sorts their few chunks exactly, and the trap never happens. On a big
        # table it often walks the vector index first instead. To see what happens
        # then, take its other options away (rolled back at the end) ...
        await conn.execute(text("DROP INDEX ix_chunks_document_id"))
        await conn.execute(text("DROP INDEX ix_chunks_org_id"))
        await conn.execute(text("ALTER TABLE chunks DROP CONSTRAINT uq_chunks_document_id"))
        await conn.execute(text("SET LOCAL enable_seqscan = off"))
        # ... and make the index hand back only 10 candidates at a time.
        await conn.execute(text("SET LOCAL hnsw.ef_search = 10"))

        await conn.execute(text("SET LOCAL hnsw.iterative_scan = off"))
        trapped = (await conn.execute(text(FILTERED), {"q": str(REFUNDS)})).all()

        # Same query, with an iterative scan and pgvector's normal 40 candidates.
        await conn.execute(text("SET LOCAL hnsw.ef_search = 40"))
        await conn.execute(text("SET LOCAL hnsw.iterative_scan = relaxed_order"))
        fixed = (await conn.execute(text(FILTERED), {"q": str(REFUNDS)})).all()

        await trans.rollback()

    # The index's 10 closest chunks all came from the big PDF, and the filter threw
    # every one away. We asked for 3 and got none.
    assert len(trapped) == 0
    # With an iterative scan, the index keeps walking until enough chunks survive.
    assert len(fixed) == 3


async def test_vector_search_always_turns_on_iterative_scans(admin_engine):
    acme = await create_org(admin_engine, "acme")
    await crowded_index(admin_engine, acme)

    async with SessionLocal() as session:
        await set_current_org(session, acme)
        hits = await vector_search(
            session, acme, REFUNDS, limit=3, filters=Filters(content_types=["text/markdown"])
        )
        setting = await session.scalar(text("SHOW hnsw.iterative_scan"))

    assert setting == "relaxed_order"
    assert [h.document_title for h in hits] == ["Small FAQ"] * 3
