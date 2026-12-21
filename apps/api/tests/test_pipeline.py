"""The ingestion job, end to end, with a fake embedder instead of the real model."""

import uuid

import pytest
from sqlalchemy import text

from app.config import get_settings
from app.ingestion import pipeline
from app.ingestion.extract import Page
from app.ingestion.pipeline import SOMETHING_WENT_WRONG, ingest_document
from app.ingestion.quality import ALL_GARBLED
from app.storage import get_storage
from tests.test_extract import make_pdf
from tests.test_rls import create_org

DIM = get_settings().embedding_dim


class FakeEmbedder:
    """One word counts as one token, and every chunk gets the same small vector."""

    model = "fake-model"

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail

    def count_tokens(self, text: str) -> int:
        return len(text.split())

    def embed(self, texts: list[str]) -> list[list[float]]:
        if self.fail:
            raise RuntimeError("the model fell over")
        return [[0.1] * DIM for _ in texts]

    def embed_query(self, text: str) -> list[float]:
        return [0.1] * DIM


async def add_uploaded_pdf(admin_engine, org_id: uuid.UUID, data: bytes) -> uuid.UUID:
    """What the upload endpoint leaves behind: a queued row and a saved file."""
    doc_id = uuid.uuid4()
    key = f"{org_id}/{doc_id}.pdf"
    await get_storage().save(key, data)
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO documents (id, org_id, title, content_type, storage_key)"
                " VALUES (:id, :org, 'Policy', 'application/pdf', :key)"
            ),
            {"id": doc_id, "org": org_id, "key": key},
        )
    return doc_id


async def get_document(admin_engine, doc_id: uuid.UUID):
    async with admin_engine.connect() as conn:
        return (
            await conn.execute(text("SELECT * FROM documents WHERE id = :id"), {"id": doc_id})
        ).one()


async def get_chunks(admin_engine, doc_id: uuid.UUID):
    async with admin_engine.connect() as conn:
        return (
            await conn.execute(
                text(
                    "SELECT *, vector_dims(embedding) AS dims"
                    " FROM chunks WHERE document_id = :id ORDER BY position"
                ),
                {"id": doc_id},
            )
        ).all()


async def run(doc_id, org_id, embedder=None, last_try=True):
    await ingest_document(
        doc_id,
        org_id,
        storage=get_storage(),
        embedder=embedder or FakeEmbedder(),
        last_try=last_try,
    )


async def test_a_good_pdf_becomes_ready_with_chunks(admin_engine):
    acme = await create_org(admin_engine, "acme")
    doc = await add_uploaded_pdf(
        admin_engine, acme, make_pdf("Refunds take 14 days.", "", "Shipping is free over $50.")
    )

    await run(doc, acme)

    document = await get_document(admin_engine, doc)
    assert document.status == "ready"
    assert document.error is None
    assert document.page_count == 3
    assert document.processed_at is not None
    assert document.embedding_model == "fake-model"
    assert document.warning is None

    chunks = await get_chunks(admin_engine, doc)
    assert [(c.position, c.page) for c in chunks] == [(0, 1), (1, 3)]
    assert chunks[0].text == "Refunds take 14 days."
    assert all(c.org_id == acme for c in chunks)
    assert chunks[0].dims == DIM


async def test_a_file_we_cannot_read_fails_with_a_clear_message(admin_engine):
    acme = await create_org(admin_engine, "acme")
    doc = await add_uploaded_pdf(admin_engine, acme, make_pdf("", ""))  # looks scanned

    await run(doc, acme, last_try=False)  # no retry for a bad file, even with tries left

    document = await get_document(admin_engine, doc)
    assert document.status == "failed"
    assert "No text found" in document.error
    assert await get_chunks(admin_engine, doc) == []


async def test_an_unexpected_error_is_retried(admin_engine):
    acme = await create_org(admin_engine, "acme")
    doc = await add_uploaded_pdf(admin_engine, acme, make_pdf("Refunds take 14 days."))

    with pytest.raises(RuntimeError):
        await run(doc, acme, embedder=FakeEmbedder(fail=True), last_try=False)

    assert (await get_document(admin_engine, doc)).status == "processing"


async def test_after_the_last_try_it_gives_up_politely(admin_engine):
    acme = await create_org(admin_engine, "acme")
    doc = await add_uploaded_pdf(admin_engine, acme, make_pdf("Refunds take 14 days."))

    await run(doc, acme, embedder=FakeEmbedder(fail=True), last_try=True)

    document = await get_document(admin_engine, doc)
    assert document.status == "failed"
    assert document.error == SOMETHING_WENT_WRONG


async def test_a_retry_does_not_duplicate_chunks(admin_engine):
    acme = await create_org(admin_engine, "acme")
    doc = await add_uploaded_pdf(admin_engine, acme, make_pdf("Refunds take 14 days."))
    async with admin_engine.begin() as conn:
        # Pretend an earlier try got as far as saving chunks, then crashed.
        await conn.execute(
            text(
                "INSERT INTO chunks (org_id, document_id, position, page, text, token_count,"
                " embedding) VALUES (:org, :doc, 0, 1, 'stale', 1, CAST(:emb AS vector))"
            ),
            {"org": acme, "doc": doc, "emb": "[" + ",".join(["0"] * DIM) + "]"},
        )

    await run(doc, acme)

    chunks = await get_chunks(admin_engine, doc)
    assert [c.text for c in chunks] == ["Refunds take 14 days."]


async def test_a_job_cannot_touch_another_orgs_document(admin_engine):
    acme = await create_org(admin_engine, "acme")
    globex = await create_org(admin_engine, "globex")
    doc = await add_uploaded_pdf(admin_engine, acme, make_pdf("Acme secrets."))

    # A job that claims to be for Globex. RLS hides Acme's document, so nothing happens.
    await run(doc, globex)

    assert (await get_document(admin_engine, doc)).status == "queued"
    assert await get_chunks(admin_engine, doc) == []


@pytest.fixture
def extracted(monkeypatch):
    """Replaces PDF reading with pages we choose, so we can feed it bad text."""
    pages: list[Page] = []
    monkeypatch.setattr(pipeline, "extract_pages", lambda data, content_type: pages)
    return pages


async def test_garbled_pages_are_skipped_and_reported(admin_engine, extracted):
    extracted += [Page(1, "Refunds take 14 days."), Page(2, "(cid:1)(cid:2) (cid:3)(cid:4)")]
    acme = await create_org(admin_engine, "acme")
    doc = await add_uploaded_pdf(admin_engine, acme, make_pdf("ignored"))

    await run(doc, acme)

    document = await get_document(admin_engine, doc)
    assert document.status == "ready"
    assert document.page_count == 2
    assert "Skipped page 2" in document.warning
    chunks = await get_chunks(admin_engine, doc)
    assert [c.page for c in chunks] == [1]  # nothing from page 2 was embedded


async def test_a_document_with_only_garbled_text_fails(admin_engine, extracted):
    extracted += [Page(1, "(cid:1)(cid:2) (cid:3)(cid:4)")]
    acme = await create_org(admin_engine, "acme")
    doc = await add_uploaded_pdf(admin_engine, acme, make_pdf("ignored"))

    await run(doc, acme, last_try=False)  # bad text won't improve with a retry

    document = await get_document(admin_engine, doc)
    assert document.status == "failed"
    assert document.error == ALL_GARBLED
    assert await get_chunks(admin_engine, doc) == []


async def test_glued_words_are_kept_but_flagged(admin_engine, extracted):
    extracted += [Page(1, "FullStackEngineerwithexperienceinbuildingscalableapps")]
    acme = await create_org(admin_engine, "acme")
    doc = await add_uploaded_pdf(admin_engine, acme, make_pdf("ignored"))

    await run(doc, acme)

    document = await get_document(admin_engine, doc)
    assert document.status == "ready"
    assert "Words run together on page 1" in document.warning
    assert len(await get_chunks(admin_engine, doc)) == 1
