"""Proves the two search indexes exist, understand words, and get used."""

from sqlalchemy import text

from tests.test_chunks import EMBEDDING, add_chunk, add_document
from tests.test_rls import create_org


async def add_text_chunk(admin_engine, words: str) -> None:
    acme = await create_org(admin_engine, "acme")
    doc = await add_document(admin_engine, acme)
    async with admin_engine.begin() as conn:
        await add_chunk(conn, acme, doc)
        await conn.execute(text("UPDATE chunks SET text = :t"), {"t": words})


async def matches(admin_engine, query: str) -> bool:
    async with admin_engine.connect() as conn:
        return bool(
            await conn.scalar(
                text(
                    "SELECT count(*) FROM chunks"
                    " WHERE search_vector @@ websearch_to_tsquery('english', :q)"
                ),
                {"q": query},
            )
        )


async def test_keyword_search_understands_word_forms(admin_engine):
    await add_text_chunk(admin_engine, "Refunds are processed within fourteen days.")

    # Different forms of the same words still match: refunds/refund, processed/processing.
    assert await matches(admin_engine, "refund processing")
    # Words that aren't there don't.
    assert not await matches(admin_engine, "shipping")


async def test_search_words_follow_the_text(admin_engine):
    await add_text_chunk(admin_engine, "Refunds take fourteen days.")
    async with admin_engine.begin() as conn:
        await conn.execute(text("UPDATE chunks SET text = 'Shipping is free over fifty dollars.'"))

    # Postgres recomputed the search words by itself.
    assert await matches(admin_engine, "shipping")
    assert not await matches(admin_engine, "refund")


async def plan(admin_engine, sql: str, params: dict) -> str:
    async with admin_engine.begin() as conn:
        # With a handful of rows, reading the whole table is genuinely faster, so
        # Postgres would skip the index. Forbid that, to see that it *can* use it.
        await conn.execute(text("SET LOCAL enable_seqscan = off"))
        rows = await conn.execute(text(f"EXPLAIN {sql}"), params)
        return "\n".join(row[0] for row in rows)


async def test_vector_search_can_use_the_hnsw_index(admin_engine):
    await add_text_chunk(admin_engine, "Refunds take fourteen days.")

    query_plan = await plan(
        admin_engine,
        "SELECT id FROM chunks ORDER BY embedding <=> CAST(:q AS vector) LIMIT 5",
        {"q": EMBEDDING},
    )

    assert "ix_chunks_embedding" in query_plan


async def test_keyword_search_can_use_the_gin_index(admin_engine):
    await add_text_chunk(admin_engine, "Refunds take fourteen days.")

    query_plan = await plan(
        admin_engine,
        "SELECT id FROM chunks WHERE search_vector @@ websearch_to_tsquery('english', :q)",
        {"q": "refund"},
    )

    assert "ix_chunks_search_vector" in query_plan
