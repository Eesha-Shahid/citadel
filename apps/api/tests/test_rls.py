"""Proves tenant isolation is enforced by Postgres itself, not just by our code."""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.db import SessionLocal
from app.rls import set_current_org


async def create_org(admin_engine, name: str) -> uuid.UUID:
    async with admin_engine.begin() as conn:
        return await conn.scalar(
            text("INSERT INTO organizations (name, slug) VALUES (:n, :n) RETURNING id"),
            {"n": name},
        )


async def add_document(admin_engine, org_id: uuid.UUID, title: str) -> None:
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO documents (org_id, title) VALUES (:org, :title)"),
            {"org": org_id, "title": title},
        )


async def test_tests_never_run_on_the_dev_database():
    async with SessionLocal() as session:
        database = await session.scalar(text("SELECT current_database()"))

    assert database.endswith("_test")


async def test_app_role_cannot_bypass_rls():
    async with SessionLocal() as session:
        row = (
            await session.execute(
                text(
                    "SELECT current_user, rolsuper, rolbypassrls "
                    "FROM pg_roles WHERE rolname = current_user"
                )
            )
        ).one()

    assert row.current_user == "citadel_app"
    assert row.rolsuper is False
    assert row.rolbypassrls is False


async def test_no_org_set_means_no_rows_visible(admin_engine):
    org = await create_org(admin_engine, "acme")
    await add_document(admin_engine, org, "Acme secret plan")

    async with SessionLocal() as session:
        titles = (await session.scalars(text("SELECT title FROM documents"))).all()

    assert titles == []


async def test_query_without_where_only_sees_current_org(admin_engine):
    acme = await create_org(admin_engine, "acme")
    globex = await create_org(admin_engine, "globex")
    await add_document(admin_engine, acme, "Acme secret plan")
    await add_document(admin_engine, globex, "Globex secret plan")

    async with SessionLocal() as session:
        await set_current_org(session, acme)
        # Deliberately no WHERE clause. RLS must do the filtering.
        titles = (await session.scalars(text("SELECT title FROM documents"))).all()

    assert titles == ["Acme secret plan"]


async def test_cannot_write_a_row_into_another_org(admin_engine):
    acme = await create_org(admin_engine, "acme")
    globex = await create_org(admin_engine, "globex")

    async with SessionLocal() as session:
        await set_current_org(session, acme)
        with pytest.raises(DBAPIError, match="row-level security"):
            await session.execute(
                text("INSERT INTO documents (org_id, title) VALUES (:org, 'sneaky')"),
                {"org": globex},
            )


async def test_org_setting_survives_a_commit(admin_engine):
    acme = await create_org(admin_engine, "acme")
    await add_document(admin_engine, acme, "Acme secret plan")

    async with SessionLocal() as session:
        await set_current_org(session, acme)
        await session.commit()  # ends the transaction, which clears set_config
        titles = (await session.scalars(text("SELECT title FROM documents"))).all()

    assert titles == ["Acme secret plan"]


async def test_nothing_in_the_schema_can_skip_rls(admin_engine):
    """Views and SECURITY DEFINER functions run with their owner's rights by default.

    Our tables are owned by citadel, which skips RLS. So a plain view or a
    SECURITY DEFINER function would show every org's rows. Views must be created
    WITH (security_invoker = true). Materialized views can't do that at all.
    Thanks to Raza Hussain for pointing this out.
    """
    async with admin_engine.connect() as conn:
        unsafe = (
            await conn.scalars(
                text(
                    """
                    SELECT c.relname
                    FROM pg_class c
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    WHERE n.nspname = 'public'
                      AND (
                        c.relkind = 'm'
                        OR (
                          c.relkind = 'v'
                          AND coalesce(array_to_string(c.reloptions, ','), '')
                              !~ 'security_invoker=(true|on|1)'
                        )
                      )
                    UNION ALL
                    SELECT p.proname
                    FROM pg_proc p
                    JOIN pg_namespace n ON n.oid = p.pronamespace
                    WHERE n.nspname = 'public'
                      AND p.prosecdef
                      AND NOT EXISTS (  -- functions that come with extensions are fine
                        SELECT 1 FROM pg_depend d
                        WHERE d.objid = p.oid AND d.deptype = 'e'
                      )
                    """
                )
            )
        ).all()

    assert unsafe == []
