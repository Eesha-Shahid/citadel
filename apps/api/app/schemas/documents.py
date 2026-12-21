import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    filename: str | None
    content_type: str | None
    size_bytes: int | None
    status: str
    error: str | None
    warning: str | None
    page_count: int | None
    created_at: datetime
    processed_at: datetime | None
