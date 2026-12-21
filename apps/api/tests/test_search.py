"""Vector search and keyword search, with hand-made vectors instead of a model."""

import uuid

from sqlalchemy import text

from app.config import get_settings
from app.db import SessionLocal
from app.retrieval.search import keyword_search, vector_search
from app.rls import set_current_org
from tests.test_rls import create_org

DIM = get_settings().embedding_dim


def direction(*weights: float) -> list[float]:
    """A vector pointing where we say: direction(1, 0) and direction(0, 1) are unrelated.

    Real embeddings have meaning spread over all 384 numbers. For tests, using the
    first few numbers as "topics" lets us decide exactly what is close to what.
    """
    return [*weights, *([0.0] * (DIM - len(weights)))]


REFUNDS = direction(1, 0, 0)
SHIPPING = direction(0, 1, 0)
SECURITY = direction(0, 0, 1)


async def add_doc(admin_engine, org_id, title, status="ready") -> uuid.UUID:
    async with admin_engine.begin() as conn:
        return await conn.scalar(
            text(
                "INSERT INTO documents (org_id, title, status) VALUES (:org, :title, :status)"
                " RETURNING id"
            ),
            {"org": org_id, "title": title, "status": status},
        )


async def add_chunk(admin_engine, org_id, doc_id, words, embedding, position=0, page=1):
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO chunks (org_id, document_id, position, page, text, token_count,"
                " embedding) VALUES (:org, :doc, :pos, :page, :text, 10, CAST(:emb AS vector))"
            ),
            {
                "org": org_id,
                "doc": doc_id,
                "pos": position,
                "page": page,
                "text": words,
                "emb": str(embedding),
            },
        )


async def handbook(admin_engine, org_id):
    """A small document with three topics, one chunk each."""
    doc = await add_doc(admin_engine, org_id, "Handbook")
    await add_chunk(admin_engine, org_id, doc, "Refunds take fourteen days.", REFUNDS, 0, 2)
    await add_chunk(admin_engine, org_id, doc, "Shipping is free over $50.", SHIPPING, 1, 3)
    await add_chunk(
        admin_engine, org_id, doc, "Badge SKU-4471 opens the server room.", SECURITY, 2, 9
    )
    return doc


async def search_as(org_id, fn, query, **kwargs):
    async with SessionLocal() as session:
        await set_current_org(session, org_id)
        return await fn(session, org_id, query, **kwargs)


async def test_vector_search_puts_the_closest_meaning_first(admin_engine):
    acme = await create_org(admin_engine, "acme")
    await handbook(admin_engine, acme)

    # A question that is mostly about refunds, a little about shipping.
    hits = await search_as(acme, vector_search, direction(0.9, 0.3, 0))

    assert [h.text for h in hits] == [
        "Refunds take fourteen days.",
        "Shipping is free over $50.",
        "Badge SKU-4471 opens the server room.",
    ]
    assert hits[0].score > hits[1].score > hits[2].score
    assert (hits[0].document_title, hits[0].page) == ("Handbook", 2)


async def test_the_same_direction_scores_one(admin_engine):
    acme = await create_org(admin_engine, "acme")
    await handbook(admin_engine, acme)

    hits = await search_as(acme, vector_search, REFUNDS, limit=1)

    assert round(hits[0].score, 6) == 1.0


async def test_keyword_search_finds_word_forms(admin_engine):
    acme = await create_org(admin_engine, "acme")
    await handbook(admin_engine, acme)

    hits = await search_as(acme, keyword_search, "refund")

    assert [h.text for h in hits] == ["Refunds take fourteen days."]


async def test_keyword_search_finds_exact_codes(admin_engine):
    acme = await create_org(admin_engine, "acme")
    await handbook(admin_engine, acme)

    # This is where keywords shine. To an embedding model, a code like this is
    # just a string that looks like a lot of other strings.
    hits = await search_as(acme, keyword_search, "SKU-4471")

    assert [h.page for h in hits] == [9]


async def test_keyword_search_ranks_more_matches_higher(admin_engine):
    acme = await create_org(admin_engine, "acme")
    doc = await add_doc(admin_engine, acme, "Policies")
    await add_chunk(admin_engine, acme, doc, "Refunds are possible.", REFUNDS, 0)
    await add_chunk(
        admin_engine,
        acme,
        doc,
        "Refunds take fourteen days. Refund requests need a receipt.",
        REFUNDS,
        1,
    )

    hits = await search_as(acme, keyword_search, "refund")

    assert hits[0].text.startswith("Refunds take fourteen days.")


async def test_keyword_search_matches_any_word_of_a_question(admin_engine):
    acme = await create_org(admin_engine, "acme")
    await handbook(admin_engine, acme)

    # No chunk contains "how", "long" and "do". It only needs some of the words.
    hits = await search_as(acme, keyword_search, "How long do refunds take?")

    assert hits[0].text == "Refunds take fourteen days."


async def test_keyword_search_with_no_real_words_finds_nothing(admin_engine):
    acme = await create_org(admin_engine, "acme")
    await handbook(admin_engine, acme)

    # "the" and "is" are filler words. They're dropped, so nothing is left to search for.
    assert await search_as(acme, keyword_search, "the is") == []


async def test_only_ready_documents_are_searched(admin_engine):
    acme = await create_org(admin_engine, "acme")
    for status in ("queued", "processing", "failed"):
        doc = await add_doc(admin_engine, acme, f"Not ready ({status})", status)
        await add_chunk(admin_engine, acme, doc, "Refunds take fourteen days.", REFUNDS)

    assert await search_as(acme, vector_search, REFUNDS) == []
    assert await search_as(acme, keyword_search, "refund") == []


async def test_search_never_crosses_orgs(admin_engine):
    acme = await create_org(admin_engine, "acme")
    globex = await create_org(admin_engine, "globex")
    await handbook(admin_engine, acme)
    secret = await add_doc(admin_engine, globex, "Globex secrets")
    await add_chunk(admin_engine, globex, secret, "Refunds at Globex take 90 days.", REFUNDS)

    vector_hits = await search_as(acme, vector_search, REFUNDS)
    keyword_hits = await search_as(acme, keyword_search, "refund")

    assert "Globex secrets" not in {h.document_title for h in vector_hits + keyword_hits}


async def test_limit_is_respected(admin_engine):
    acme = await create_org(admin_engine, "acme")
    await handbook(admin_engine, acme)

    assert len(await search_as(acme, vector_search, REFUNDS, limit=2)) == 2


async def test_keyword_ties_come_back_in_document_order(admin_engine):
    """Equal scores must come back in the same order every run, or evals wobble.

    Chunk ids are random, so ordering ties by id changes whenever a document is
    read again. Its position in the document doesn't.
    """
    acme = await create_org(admin_engine, "acme")
    doc = await add_doc(admin_engine, acme, "Handbook")
    for position in [3, 0, 4, 1, 2]:  # stored out of order on purpose
        await add_chunk(
            admin_engine, acme, doc, "Refunds take fourteen days.", REFUNDS, position, position + 1
        )

    hits = await search_as(acme, keyword_search, "refunds", limit=5)

    assert len({hit.score for hit in hits}) == 1  # a genuine five-way tie
    assert [hit.page for hit in hits] == [1, 2, 3, 4, 5]
