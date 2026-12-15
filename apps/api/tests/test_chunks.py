"""Proves the rules on documents and chunks are enforced by Postgres itself."""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.config import get_settings
from app.db import SessionLocal
from app.rls import set_current_org
from tests.test_rls import create_org

# Any vector of the right size will do. These tests check rules, not meaning.
EMBEDDING = "[" + ",".join(["0.1"] * get_settings().embedding_dim) + "]"


async def add_document(admin_engine, org_id: uuid.UUID, sha256: str | None = None) -> uuid.UUID:
    async with admin_engine.begin() as conn:
        return await conn.scalar(
            text(
                "INSERT INTO documents (org_id, title, sha256) "
                "VALUES (:org, 'Refund policy', :sha) RETURNING id"
            ),
            {"org": org_id, "sha": sha256},
        )


async def add_chunk(conn, org_id: uuid.UUID, document_id: uuid.UUID, position: int = 0) -> None:
    await conn.execute(
        text(
            "INSERT INTO chunks (org_id, document_id, position, page, text, token_count, embedding)"
            " VALUES (:org, :doc, :pos, 1, 'Refunds take 14 days.', 5, CAST(:emb AS vector))"
        ),
        {"org": org_id, "doc": document_id, "pos": position, "emb": EMBEDDING},
    )


async def test_new_documents_start_queued(admin_engine):
    acme = await create_org(admin_engine, "acme")
    doc = await add_document(admin_engine, acme)

    async with admin_engine.connect() as conn:
        status = await conn.scalar(text("SELECT status FROM documents WHERE id = :id"), {"id": doc})

    assert status == "queued"


async def test_unknown_status_is_rejected(admin_engine):
    acme = await create_org(admin_engine, "acme")
    doc = await add_document(admin_engine, acme)

    with pytest.raises(IntegrityError, match="ck_documents_status_valid"):
        async with admin_engine.begin() as conn:
            await conn.execute(
                text("UPDATE documents SET status = 'done' WHERE id = :id"), {"id": doc}
            )


async def test_same_file_twice_in_one_org_is_rejected(admin_engine):
    acme = await create_org(admin_engine, "acme")
    await add_document(admin_engine, acme, sha256="abc123")

    with pytest.raises(IntegrityError, match="uq_documents_org_id"):
        await add_document(admin_engine, acme, sha256="abc123")


async def test_same_file_in_two_orgs_is_fine(admin_engine):
    acme = await create_org(admin_engine, "acme")
    globex = await create_org(admin_engine, "globex")

    await add_document(admin_engine, acme, sha256="abc123")
    await add_document(admin_engine, globex, sha256="abc123")  # no error


async def test_chunks_only_visible_to_their_org(admin_engine):
    acme = await create_org(admin_engine, "acme")
    globex = await create_org(admin_engine, "globex")
    acme_doc = await add_document(admin_engine, acme)
    globex_doc = await add_document(admin_engine, globex)
    async with admin_engine.begin() as conn:
        await add_chunk(conn, acme, acme_doc)
        await add_chunk(conn, globex, globex_doc)

    async with SessionLocal() as session:
        await set_current_org(session, acme)
        # No WHERE clause. RLS must do the filtering.
        orgs = (await session.scalars(text("SELECT org_id FROM chunks"))).all()

    assert orgs == [acme]


async def test_chunk_cannot_point_at_another_orgs_document(admin_engine):
    acme = await create_org(admin_engine, "acme")
    globex = await create_org(admin_engine, "globex")
    globex_doc = await add_document(admin_engine, globex)

    # Even the owner role, which skips RLS, can't attach an Acme chunk to a Globex document.
    with pytest.raises(IntegrityError, match="fk_chunks_document_id_documents"):
        async with admin_engine.begin() as conn:
            await add_chunk(conn, acme, globex_doc)


async def test_deleting_a_document_deletes_its_chunks(admin_engine):
    acme = await create_org(admin_engine, "acme")
    doc = await add_document(admin_engine, acme)
    async with admin_engine.begin() as conn:
        await add_chunk(conn, acme, doc, position=0)
        await add_chunk(conn, acme, doc, position=1)

    async with admin_engine.begin() as conn:
        await conn.execute(text("DELETE FROM documents WHERE id = :id"), {"id": doc})
        left = await conn.scalar(text("SELECT count(*) FROM chunks"))

    assert left == 0
