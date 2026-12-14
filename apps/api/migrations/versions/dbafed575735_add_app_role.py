"""add app role

Revision ID: dbafed575735
Revises: 3e970beaff05
Create Date: 2026-12-14 06:54:25.994470

"""

import os
from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "dbafed575735"
down_revision: str | Sequence[str] | None = "3e970beaff05"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create a limited role for the app to connect as.

    Postgres skips row-level security for superusers and for a table's owner.
    The app must therefore connect as a separate role that is neither.
    """
    password = os.environ.get("APP_DB_PASSWORD", "citadel_app")
    op.execute(
        f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'citadel_app') THEN
                CREATE ROLE citadel_app LOGIN PASSWORD '{password}'
                    NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
            END IF;
        END
        $$;
        """
    )
    op.execute("GRANT USAGE ON SCHEMA public TO citadel_app")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO citadel_app")
    # Tables created by future migrations get the same permissions automatically.
    op.execute(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
        "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO citadel_app"
    )


def downgrade() -> None:
    op.execute(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
        "REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLES FROM citadel_app"
    )
    op.execute(
        "REVOKE SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public FROM citadel_app"
    )
    op.execute("REVOKE USAGE ON SCHEMA public FROM citadel_app")
    # The role itself is left in place: other databases on this server may still use it.
