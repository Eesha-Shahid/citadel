"""Re-embedding: fresh vectors for existing documents after a model change."""

import uuid

import pytest
from arq import Retry
from sqlalchemy import text

from app import worker
from app.config import get_settings
from app.ingestion.reembedding import find_stale_documents, reembed_document
from tests.test_extract import make_pdf
from tests.test_pipeline import FakeEmbedder, add_uploaded_pdf, get_document, run
from tests.test_rls import create_org

DIM = get_settings().embedding_dim


class NewModel:
    """A different model: every vector is 0.2s instead of 0.1s."""

    model = "new-model"

    def __init__(self) -> None:
        self.calls = 0

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls += 1
        return [[0.2] * DIM for _ in texts]


async def ready_document(admin_engine, org_id):
    """A document read and embedded by the old (fake) model."""
    doc = await add_uploaded_pdf(
        admin_engine, org_id, make_pdf("Refunds take 14 days.", "Shipping is free.")
    )
    await run(doc, org_id)
    return doc


async def chunk_rows(admin_engine, doc_id):
    async with admin_engine.connect() as conn:
        return (
            await conn.execute(
                text(
                    "SELECT id, text, left(embedding::text, 5) AS starts"
                    " FROM chunks WHERE document_id = :id ORDER BY position"
                ),
                {"id": doc_id},
            )
        ).all()


async def set_status(admin_engine, doc_id, status):
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("UPDATE documents SET status = :s WHERE id = :id"), {"s": status, "id": doc_id}
        )


async def test_only_the_vectors_change(admin_engine):
    acme = await create_org(admin_engine, "acme")
    doc = await ready_document(admin_engine, acme)
    before = await chunk_rows(admin_engine, doc)

    await reembed_document(doc, acme, embedder=NewModel())

    after = await chunk_rows(admin_engine, doc)
    assert [(c.id, c.text) for c in after] == [(c.id, c.text) for c in before]
    assert {c.starts for c in before} == {"[0.1,"}
    assert {c.starts for c in after} == {"[0.2,"}
    document = await get_document(admin_engine, doc)
    assert document.embedding_model == "new-model"
    assert document.status == "ready"  # searchable the whole time


async def test_a_document_already_on_the_model_is_left_alone(admin_engine):
    acme = await create_org(admin_engine, "acme")
    doc = await ready_document(admin_engine, acme)
    model = NewModel()

    await reembed_document(doc, acme, embedder=model)
    await reembed_document(doc, acme, embedder=model)  # an arq retry, or the command run twice

    assert model.calls == 1


async def test_a_document_being_read_is_left_alone(admin_engine):
    acme = await create_org(admin_engine, "acme")
    doc = await ready_document(admin_engine, acme)
    await set_status(admin_engine, doc, "processing")
    model = NewModel()

    await reembed_document(doc, acme, embedder=model)

    assert model.calls == 0


async def test_stale_documents_are_found_in_every_org(admin_engine):
    acme = await create_org(admin_engine, "acme")
    globex = await create_org(admin_engine, "globex")
    old_acme = await ready_document(admin_engine, acme)
    old_globex = await ready_document(admin_engine, globex)
    current = await ready_document(admin_engine, acme)
    await reembed_document(current, acme, embedder=NewModel())
    failed = await ready_document(admin_engine, acme)
    await set_status(admin_engine, failed, "failed")
    unknown = await ready_document(admin_engine, globex)
    async with admin_engine.begin() as conn:
        # Embedded before we started recording the model.
        await conn.execute(
            text("UPDATE documents SET embedding_model = NULL WHERE id = :id"), {"id": unknown}
        )

    stale = await find_stale_documents(admin_engine, "new-model")

    ids = {doc_id for doc_id, _ in stale}
    assert {old_acme, old_globex, unknown} <= ids
    assert current not in ids
    assert failed not in ids
    assert (old_globex, globex) in stale  # each comes with its own org


async def test_the_job_retries_then_gives_up(monkeypatch):
    async def broken(*args, **kwargs):
        raise RuntimeError("embeddings service is down")

    monkeypatch.setattr(worker.reembedding, "reembed_document", broken)
    ids = (str(uuid.uuid4()), str(uuid.uuid4()))

    with pytest.raises(Retry):
        await worker.reembed_document({"job_try": 1, "embedder": FakeEmbedder()}, *ids)
    with pytest.raises(RuntimeError):
        await worker.reembed_document({"job_try": 3, "embedder": FakeEmbedder()}, *ids)
