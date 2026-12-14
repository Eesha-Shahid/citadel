"""Row-level security (RLS) helpers.

Every tenant table gets a policy: a row is visible only when its org_id matches
the org set for the current transaction. Postgres enforces it, so a query that
forgets `WHERE org_id = ...` still can't see other tenants' data.
"""

import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

SETTING = "app.current_org_id"

# NULLIF turns an unset value ('') into NULL. NULL never equals anything,
# so with no org set, no rows are visible at all.
_CURRENT_ORG = f"NULLIF(current_setting('{SETTING}', true), '')::uuid"


def enable_rls_sql(table: str) -> list[str]:
    """SQL that turns on tenant isolation for a table. Used in migrations."""
    return [
        f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
        # FORCE makes the policy apply to the table's owner too.
        f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
        f"""
        CREATE POLICY tenant_isolation ON {table}
            USING (org_id = {_CURRENT_ORG})
            WITH CHECK (org_id = {_CURRENT_ORG})
        """,
    ]


def disable_rls_sql(table: str) -> list[str]:
    return [
        f"DROP POLICY IF EXISTS tenant_isolation ON {table}",
        f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY",
        f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY",
    ]


async def set_current_org(session: AsyncSession, org_id: uuid.UUID) -> None:
    """Tell Postgres which org this session is acting for.

    Stored on the session so it's applied again at the start of every new
    transaction (see the listener in app/db.py), and applied right now too.
    """
    session.info["org_id"] = org_id
    await session.execute(
        text(f"SELECT set_config('{SETTING}', :org_id, true)"), {"org_id": str(org_id)}
    )
