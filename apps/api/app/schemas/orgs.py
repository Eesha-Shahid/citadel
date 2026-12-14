import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.models import Role


class OrgCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class OrgOut(BaseModel):
    """An org, plus the current user's role in it."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    role: Role
