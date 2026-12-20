"""add file fields to documents and a chunks table

Revision ID: 5fa054c3e768
Revises: d7260efb72de
Create Date: 2026-12-15 00:26:34.930280

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

from app.rls import disable_rls_sql, enable_rls_sql

# revision identifiers, used by Alembic.
revision: str = "5fa054c3e768"
down_revision: str | Sequence[str] | None = "d7260efb72de"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # The vector type comes from the pgvector extension.
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # 1. documents gets its new columns and rules first...
    op.add_column("documents", sa.Column("filename", sa.String(length=255), nullable=True))
    op.add_column("documents", sa.Column("content_type", sa.String(length=100), nullable=True))
    op.add_column("documents", sa.Column("size_bytes", sa.BigInteger(), nullable=True))
    op.add_column("documents", sa.Column("sha256", sa.String(length=64), nullable=True))
    op.add_column("documents", sa.Column("storage_key", sa.String(length=500), nullable=True))
    op.add_column(
        "documents",
        sa.Column("status", sa.String(length=20), server_default="queued", nullable=False),
    )
    op.add_column("documents", sa.Column("error", sa.Text(), nullable=True))
    op.add_column("documents", sa.Column("page_count", sa.Integer(), nullable=True))
    op.add_column("documents", sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True))
    op.create_check_constraint(
        op.f("ck_documents_status_valid"),
        "documents",
        "status IN ('queued', 'processing', 'ready', 'failed')",
    )
    op.create_unique_constraint(op.f("uq_documents_id"), "documents", ["id", "org_id"])
    op.create_unique_constraint(op.f("uq_documents_org_id"), "documents", ["org_id", "sha256"])

    # 2. ...because chunks points at documents (id, org_id), which must be unique already.
    op.create_table(
        "chunks",
        sa.Column("org_id", sa.UUID(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("page", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("token_count", sa.Integer(), nullable=False),
        sa.Column("embedding", Vector(384), nullable=False),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["document_id", "org_id"],
            ["documents.id", "documents.org_id"],
            name=op.f("fk_chunks_document_id_documents"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["org_id"],
            ["organizations.id"],
            name=op.f("fk_chunks_org_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_chunks")),
        sa.UniqueConstraint("document_id", "position", name=op.f("uq_chunks_document_id")),
    )
    op.create_index(op.f("ix_chunks_document_id"), "chunks", ["document_id"], unique=False)
    op.create_index(op.f("ix_chunks_org_id"), "chunks", ["org_id"], unique=False)
    for statement in enable_rls_sql("chunks"):
        op.execute(statement)


def downgrade() -> None:
    """Downgrade schema. The exact reverse of upgrade."""
    # 2. chunks goes first, because it depends on the documents constraint...
    for statement in disable_rls_sql("chunks"):
        op.execute(statement)
    op.drop_index(op.f("ix_chunks_org_id"), table_name="chunks")
    op.drop_index(op.f("ix_chunks_document_id"), table_name="chunks")
    op.drop_table("chunks")

    # 1. ...then documents loses its new rules and columns.
    op.drop_constraint(op.f("uq_documents_org_id"), "documents", type_="unique")
    op.drop_constraint(op.f("uq_documents_id"), "documents", type_="unique")
    op.drop_constraint(op.f("ck_documents_status_valid"), "documents", type_="check")
    op.drop_column("documents", "processed_at")
    op.drop_column("documents", "page_count")
    op.drop_column("documents", "error")
    op.drop_column("documents", "status")
    op.drop_column("documents", "storage_key")
    op.drop_column("documents", "sha256")
    op.drop_column("documents", "size_bytes")
    op.drop_column("documents", "content_type")
    op.drop_column("documents", "filename")
    # The vector extension stays. It's harmless, and other things may use it later.
