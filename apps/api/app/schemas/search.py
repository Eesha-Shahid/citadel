import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints


class SearchRequest(BaseModel):
    # Leading and trailing spaces are trimmed first, so "   " counts as empty.
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    limit: int = Field(default=8, ge=1, le=20)
    # Optional filters. Leave one out to not filter on it.
    document_ids: list[uuid.UUID] | None = None
    content_types: list[str] | None = None
    added_after: datetime | None = None


class HeadlinePart(BaseModel):
    text: str
    match: bool  # one of the question's words: draw it highlighted


class SearchResult(BaseModel):
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_title: str
    page: int
    text: str
    score: float
    # Which search found it. Both means it matched by meaning and by words.
    matched_by: list[Literal["meaning", "words"]]
    # The part of the passage that shows why it matched, with matching words marked.
    headline: list[HeadlinePart]


class SearchResponse(BaseModel):
    query: str
    # True when results come from keyword search alone, because the embeddings
    # service is down. The app can tell people results may be less complete.
    degraded: bool = False
    results: list[SearchResult]
