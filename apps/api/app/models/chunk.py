import uuid

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Computed,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from app.config import get_settings
from app.models.base import Base, IdMixin, TimestampMixin


class Chunk(IdMixin, TimestampMixin, Base):
    """One passage of a document, with its embedding. Protected by row-level security."""

    __tablename__ = "chunks"
    __table_args__ = (
        # A chunk's org must be its document's org. Postgres enforces it.
        ForeignKeyConstraint(
            ["document_id", "org_id"],
            ["documents.id", "documents.org_id"],
            ondelete="CASCADE",
        ),
        # Each position in a document is used once.
        UniqueConstraint("document_id", "position"),
        # Vector search: an HNSW index finds the closest embeddings without
        # comparing against every single chunk. vector_cosine_ops means
        # "closest" is measured by cosine distance, the <=> operator.
        Index(
            "ix_chunks_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
        # Keyword search: a GIN index over the words in each chunk.
        Index("ix_chunks_search_vector", "search_vector", postgresql_using="gin"),
    )

    org_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    document_id: Mapped[uuid.UUID] = mapped_column(index=True)
    position: Mapped[int] = mapped_column(Integer)
    page: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    token_count: Mapped[int] = mapped_column(Integer)
    embedding: Mapped[list[float]] = mapped_column(Vector(get_settings().embedding_dim))
    # The chunk's words, cleaned up for keyword search ("Refunds" is stored as "refund").
    # Postgres fills it in from `text` by itself, so it can never be out of date.
    search_vector: Mapped[str] = mapped_column(
        TSVECTOR, Computed("to_tsvector('english', text)", persisted=True)
    )
