import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Membership, Organization, Role, User
from app.services.auth import make_slug


async def list_orgs_for_user(session: AsyncSession, user: User) -> list[tuple[Organization, Role]]:
    rows = await session.execute(
        select(Organization, Membership.role)
        .join(Membership, Membership.org_id == Organization.id)
        .where(Membership.user_id == user.id)
        .order_by(Organization.created_at)
    )
    return [(org, role) for org, role in rows.all()]


async def create_org(session: AsyncSession, user: User, name: str) -> Organization:
    org = Organization(name=name.strip(), slug=make_slug(name))
    session.add(org)
    await session.flush()
    session.add(Membership(org_id=org.id, user_id=user.id, role=Role.OWNER))
    await session.commit()
    return org


async def get_membership(session: AsyncSession, user: User, org_id: uuid.UUID) -> Membership | None:
    return await session.scalar(
        select(Membership).where(Membership.user_id == user.id, Membership.org_id == org_id)
    )
