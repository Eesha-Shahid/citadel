import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_session
from app.models import Membership, Organization, Role, User
from app.rls import set_current_org
from app.security import decode_access_token
from app.services.orgs import get_membership

SessionDep = Annotated[AsyncSession, Depends(get_session)]

NOT_AUTHENTICATED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated."
)


async def get_current_user(
    session: SessionDep,
    token: Annotated[str | None, Cookie(alias=get_settings().session_cookie_name)] = None,
) -> User:
    if token is None:
        raise NOT_AUTHENTICATED
    user_id = decode_access_token(token)
    if user_id is None:
        raise NOT_AUTHENTICATED
    user = await session.get(User, user_id)
    if user is None:
        raise NOT_AUTHENTICATED
    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]


# Higher number = more power. Used to check "at least admin", etc.
ROLE_RANK = {Role.VIEWER: 0, Role.MEMBER: 1, Role.ADMIN: 2, Role.OWNER: 3}

ORG_NOT_FOUND = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found."
)


@dataclass
class OrgContext:
    """Everything an org-scoped endpoint needs: who is asking, in which org, with what role."""

    user: User
    org: Organization
    role: Role


async def get_org_context(
    org_id: uuid.UUID, user: CurrentUserDep, session: SessionDep
) -> OrgContext:
    membership: Membership | None = await get_membership(session, user, org_id)
    if membership is None:
        # 404, not 403: don't even confirm that an org you can't access exists.
        raise ORG_NOT_FOUND
    org = await session.get(Organization, org_id)
    # From here on, Postgres only shows this org's rows in tenant tables.
    await set_current_org(session, org_id)
    return OrgContext(user=user, org=org, role=membership.role)


OrgContextDep = Annotated[OrgContext, Depends(get_org_context)]


def require_role(minimum: Role) -> Callable:
    """Use as a dependency: Depends(require_role(Role.ADMIN))."""

    async def check(ctx: OrgContextDep) -> OrgContext:
        if ROLE_RANK[ctx.role] < ROLE_RANK[minimum]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"This action needs the {minimum.value} role or higher.",
            )
        return ctx

    return check
