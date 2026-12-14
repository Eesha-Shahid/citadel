import re
import secrets

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Membership, Organization, Role, User
from app.schemas.auth import SignupRequest
from app.security import hash_password, verify_password


class EmailAlreadyRegisteredError(Exception):
    pass


# Used when the email doesn't exist, so a failed login takes the same time either way.
_DUMMY_HASH = hash_password("not-a-real-password")


def normalize_email(email: str) -> str:
    return email.strip().lower()


def make_slug(text: str) -> str:
    """'Eesha's Workspace' -> 'eeshas-workspace-3f9a1c'"""
    base = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "org"
    return f"{base}-{secrets.token_hex(3)}"


async def signup(session: AsyncSession, data: SignupRequest) -> User:
    email = normalize_email(data.email)

    existing = await session.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise EmailAlreadyRegisteredError

    user = User(email=email, name=data.name.strip(), password_hash=hash_password(data.password))
    org_name = f"{user.name}'s workspace"
    org = Organization(name=org_name, slug=make_slug(org_name))
    session.add_all([user, org])
    await session.flush()  # sends the INSERTs so user.id and org.id exist

    session.add(Membership(org_id=org.id, user_id=user.id, role=Role.OWNER))

    try:
        await session.commit()
    except IntegrityError as exc:
        # Two signups with the same email at the same moment can both pass the check above.
        # The unique constraint on users.email catches the second one.
        await session.rollback()
        raise EmailAlreadyRegisteredError from exc

    return user


async def authenticate(session: AsyncSession, email: str, password: str) -> User | None:
    """Returns the user if the email and password match, otherwise None."""
    user = await session.scalar(select(User).where(User.email == normalize_email(email)))
    if user is None:
        verify_password(password, _DUMMY_HASH)
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user
