from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.deps import CurrentUserDep, OrgContext, OrgContextDep, SessionDep, require_role
from app.models import Role
from app.schemas.orgs import OrgCreate, OrgOut
from app.services import orgs as org_service

router = APIRouter(prefix="/orgs", tags=["orgs"])


@router.get("", response_model=list[OrgOut])
async def list_my_orgs(user: CurrentUserDep, session: SessionDep) -> list[OrgOut]:
    rows = await org_service.list_orgs_for_user(session, user)
    return [OrgOut(id=org.id, name=org.name, slug=org.slug, role=role) for org, role in rows]


@router.post("", response_model=OrgOut, status_code=status.HTTP_201_CREATED)
async def create_org(data: OrgCreate, user: CurrentUserDep, session: SessionDep) -> OrgOut:
    org = await org_service.create_org(session, user, data.name)
    return OrgOut(id=org.id, name=org.name, slug=org.slug, role=Role.OWNER)


@router.get("/{org_id}", response_model=OrgOut)
async def get_org(ctx: OrgContextDep) -> OrgOut:
    return OrgOut(id=ctx.org.id, name=ctx.org.name, slug=ctx.org.slug, role=ctx.role)


@router.get("/{org_id}/admin-check")
async def admin_check(
    ctx: Annotated[OrgContext, Depends(require_role(Role.ADMIN))],
) -> dict:
    """Temporary endpoint to prove role checks work. Real admin endpoints replace it later."""
    return {"ok": True, "role": ctx.role}
