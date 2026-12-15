import uuid

from pgvector.sqlalchemy import Vector
from sqlalchemy import ForeignKey, ForeignKeyConstraint, Integer, Text, UniqueConstraint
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
