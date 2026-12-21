import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, TimestampMixin


class DocumentStatus(StrEnum):
    QUEUED = "queued"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class Document(IdMixin, TimestampMixin, Base):
    """A document that belongs to one org. Protected by row-level security."""

    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'processing', 'ready', 'failed')", name="status_valid"
        ),
        # The same file can't be uploaded twice in one org.
        UniqueConstraint("org_id", "sha256"),
        # Lets chunks point at (document, org) together. See Chunk.
        UniqueConstraint("id", "org_id"),
    )

    org_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    title: Mapped[str] = mapped_column(String(300))

    # The uploaded file. Empty for documents made before uploads existed.
    filename: Mapped[str | None] = mapped_column(String(255))
    content_type: Mapped[str | None] = mapped_column(String(100))
    size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    sha256: Mapped[str | None] = mapped_column(String(64))
    storage_key: Mapped[str | None] = mapped_column(String(500))

    # Where it is in the pipeline.
    status: Mapped[str] = mapped_column(
        String(20), default=DocumentStatus.QUEUED, server_default=DocumentStatus.QUEUED
    )
    error: Mapped[str | None] = mapped_column(Text)
    # Ready, but something about the text may make it harder to find.
    warning: Mapped[str | None] = mapped_column(Text)
    page_count: Mapped[int | None] = mapped_column(Integer)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Which model made this document's vectors. Vectors from different models
    # can't be compared, so after a model change this says what to redo.
    # Empty for documents embedded before we started recording it.
    embedding_model: Mapped[str | None] = mapped_column(String(200))
