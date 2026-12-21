import asyncio

import pytest

from app.ingestion import embedding
from app.ingestion.embedding import get_embedder
from app.main import app
from tests.test_documents import make_user
from tests.test_hybrid import DownEmbedder, QuestionEmbedder, add_typed_doc
from tests.test_search import REFUNDS, SECURITY, SHIPPING, add_chunk


@pytest.fixture
def embedder():
    """Every question is "about refunds", so we know which chunk should win."""
    fake = QuestionEmbedder(REFUNDS)
    app.dependency_overrides[get_embedder] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_embedder, None)


async def handbook_in(admin_engine, org_id):
    pdf = await add_typed_doc(admin_engine, org_id, "Handbook", "application/pdf")
    faq = await add_typed_doc(admin_engine, org_id, "Badge FAQ", "text/markdown")
    await add_chunk(admin_engine, org_id, pdf, "Refunds take fourteen days.", REFUNDS, 0, 2)
    await add_chunk(admin_engine, org_id, pdf, "Shipping is free over $50.", SHIPPING, 1, 3)
    await add_chunk(admin_engine, org_id, faq, "Badge SKU-4471 opens the server room.", SECURITY)


async def search(client, org_id, **body):
    return await client.post(f"/orgs/{org_id}/search", json=body)


async def test_search_returns_cited_chunks_best_first(client, admin_engine, embedder):
    org = await make_user(client, "eesha@example.com")
    await handbook_in(admin_engine, org["id"])

    response = await search(client, org["id"], query="How long do refunds take?")

    assert response.status_code == 200
    body = response.json()
    assert body["query"] == "How long do refunds take?"
    top = body["results"][0]
    assert top["text"] == "Refunds take fourteen days."
    assert (top["document_title"], top["page"]) == ("Handbook", 2)
    assert top["matched_by"] == ["meaning", "words"]


async def test_filters_reach_the_search(client, admin_engine, embedder):
    org = await make_user(client, "eesha@example.com")
    await handbook_in(admin_engine, org["id"])

    response = await search(client, org["id"], query="refunds", content_types=["text/markdown"])

    assert {r["document_title"] for r in response.json()["results"]} == {"Badge FAQ"}


async def test_limit_is_respected(client, admin_engine, embedder):
    org = await make_user(client, "eesha@example.com")
    await handbook_in(admin_engine, org["id"])

    response = await search(client, org["id"], query="refunds", limit=1)

    assert len(response.json()["results"]) == 1


@pytest.mark.parametrize(
    "body",
    [
        {"query": ""},
        {"query": "    "},
        {"query": "x" * 501},
        {"query": "refunds", "limit": 0},
        {"query": "refunds", "limit": 21},
    ],
)
async def test_bad_requests_are_rejected(client, embedder, body):
    org = await make_user(client, "eesha@example.com")

    response = await search(client, org["id"], **body)

    assert response.status_code == 422


async def test_search_stays_inside_the_workspace(client, admin_engine, embedder):
    personal = await make_user(client, "eesha@example.com")
    work = (await client.post("/orgs", json={"name": "Acme"})).json()
    await handbook_in(admin_engine, work["id"])

    # Same person, same question, but asked in the other workspace.
    response = await search(client, personal["id"], query="refunds")

    assert response.json()["results"] == []


async def test_outsiders_cannot_search(client, admin_engine, embedder):
    eesha_org = await make_user(client, "eesha@example.com")
    await handbook_in(admin_engine, eesha_org["id"])
    await client.post("/auth/logout")
    await make_user(client, "mallory@example.com")

    response = await search(client, eesha_org["id"], query="refunds")

    assert response.status_code == 404


async def test_signed_out_people_cannot_search(client, embedder):
    org = await make_user(client, "eesha@example.com")
    await client.post("/auth/logout")

    response = await search(client, org["id"], query="refunds")

    assert response.status_code == 401


async def test_search_still_answers_when_embeddings_are_down(client, admin_engine):
    org = await make_user(client, "eesha@example.com")
    await handbook_in(admin_engine, org["id"])
    app.dependency_overrides[get_embedder] = DownEmbedder

    try:
        response = await search(client, org["id"], query="How long do refunds take?")
    finally:
        app.dependency_overrides.pop(get_embedder, None)

    assert response.status_code == 200
    body = response.json()
    assert body["degraded"] is True
    assert body["results"][0]["text"] == "Refunds take fourteen days."
    assert body["results"][0]["matched_by"] == ["words"]


async def test_the_embedder_is_created_only_once(monkeypatch):
    loads = []

    class SlowModel:
        def __init__(self):
            loads.append(1)

    monkeypatch.setattr(embedding, "make_embedder", SlowModel)
    monkeypatch.setattr(embedding, "_embedder", None)

    # Five searches arrive at the same moment, before the embedder exists.
    models = await asyncio.gather(*(get_embedder() for _ in range(5)))

    assert len(loads) == 1
    assert all(model is models[0] for model in models)
