"""Snippets that show why a passage matched."""

from app.db import SessionLocal
from app.retrieval.headlines import (
    ELLIPSIS,
    MATCH_END,
    MATCH_START,
    Part,
    headlines,
    split_marks,
    with_context,
)
from app.retrieval.search import vector_search
from app.rls import set_current_org
from tests.test_documents import make_user
from tests.test_rls import create_org
from tests.test_search import REFUNDS, add_chunk, add_doc
from tests.test_search_api import embedder, handbook_in, search  # noqa: F401

CV = (
    "Eesha Shahid Full Stack Engineer Rawalpindi Pakistan eesha@example.com EDUCATION Bachelor"
    " of Computer Science COMSATS University 2024 EXPERIENCE Full Stack Engineer ShopXR Remote"
    " March 2025 Designed and delivered full-stack web apps with React and Go. Developed Shopify"
    " apps for merchants across many stores. Full Stack Developer Cytomate Remote January 2024,"
    " Qatar Built applications for cybersecurity monitoring and incident response for clients."
)


def test_marks_split_into_parts():
    headline = f"worked at {MATCH_START}Cytomate{MATCH_END} in Qatar"

    assert split_marks(headline) == [
        Part("worked at ", False),
        Part("Cytomate", True),
        Part(" in Qatar", False),
    ]


def test_text_without_marks_is_one_plain_part():
    assert split_marks("no matches here") == [Part("no matches here", False)]


LOCKED = (
    "Laptops are replaced every 3 years. Use the password manager and turn on multi-factor"
    " sign-in wherever it is offered. Error LK-404 on the sign-in page means your account"
    " was locked after too many failed attempts. It unlocks by itself after 30 minutes."
)


def plain(parts: list[Part]) -> str:
    return "".join(p.text for p in parts)


def test_a_few_words_lead_into_the_snippet():
    # Postgres starts the snippet right at the first match.
    snippet = [Part("Error", True), Part(" LK-404 on the sign-in page means your account", False)]

    parts = with_context(snippet, LOCKED)

    assert plain(parts) == (
        f"{ELLIPSIS} turn on multi-factor sign-in wherever it is offered."  # 8 words of lead-in
        f" Error LK-404 on the sign-in page means your account {ELLIPSIS}"
    )


def test_no_ellipsis_where_nothing_was_left_out():
    assert plain(with_context([Part("Laptops are replaced every 3 years.", False)], LOCKED)) == (
        f"Laptops are replaced every 3 years. {ELLIPSIS}"
    )
    assert plain(with_context([Part("It unlocks by itself after 30 minutes.", False)], LOCKED)) == (
        f"{ELLIPSIS} account was locked after too many failed attempts. It unlocks by itself"
        " after 30 minutes."
    )


async def snippet_for(admin_engine, text: str, query: str) -> list[Part]:
    """The headline for a one-chunk document. How the chunk was found doesn't matter."""
    acme = await create_org(admin_engine, "acme")
    doc = await add_doc(admin_engine, acme, "CV")
    await add_chunk(admin_engine, acme, doc, text, REFUNDS)
    async with SessionLocal() as session:
        await set_current_org(session, acme)
        hits = await vector_search(session, acme, REFUNDS)
        return (await headlines(session, query, hits))[hits[0].chunk_id]


async def test_the_snippet_is_cut_around_the_matching_words(admin_engine):
    parts = await snippet_for(admin_engine, CV, "Any employee from Cytomate?")

    assert Part("Cytomate", True) in parts
    assert parts[0] == Part(ELLIPSIS + " ", False)  # it starts mid-passage, and says so
    assert "Eesha Shahid" not in plain(parts)  # not the CV's first line


async def test_a_meaning_only_match_shows_how_the_passage_starts(admin_engine):
    parts = await snippet_for(admin_engine, CV, "zebra xylophone")

    assert not any(p.match for p in parts)
    assert plain(parts).startswith("Eesha Shahid")


async def test_search_results_carry_a_headline(client, admin_engine, embedder):  # noqa: F811
    org = await make_user(client, "eesha@example.com")
    await handbook_in(admin_engine, org["id"])

    response = await search(client, org["id"], query="How long do refunds take?")

    first = response.json()["results"][0]
    assert {"text": "Refunds", "match": True} in first["headline"]
