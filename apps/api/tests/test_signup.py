from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.models import Membership, Organization, Role, User
from app.security import verify_password

VALID = {"email": "Eesha@Example.com", "password": "correct-horse-1", "name": "Eesha"}
COOKIE = get_settings().session_cookie_name


async def test_signup_creates_user_org_and_owner_membership(client):
    response = await client.post("/auth/signup", json=VALID)

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "eesha@example.com"
    assert "password_hash" not in body

    async with SessionLocal() as session:
        user = await session.scalar(select(User).where(User.id == body["id"]))
        membership = await session.scalar(select(Membership).where(Membership.user_id == user.id))
        org = await session.get(Organization, membership.org_id)

    assert membership.role == Role.OWNER
    assert org.name == "Eesha's workspace"


async def test_password_is_hashed_not_stored_as_plain_text(client):
    response = await client.post("/auth/signup", json=VALID)

    async with SessionLocal() as session:
        user = await session.get(User, response.json()["id"])

    assert user.password_hash != VALID["password"]
    assert verify_password(VALID["password"], user.password_hash)


async def test_duplicate_email_is_rejected_ignoring_case(client):
    await client.post("/auth/signup", json=VALID)

    response = await client.post("/auth/signup", json={**VALID, "email": "EESHA@example.com"})

    assert response.status_code == 409


async def test_short_password_is_rejected(client):
    response = await client.post("/auth/signup", json={**VALID, "password": "short"})

    assert response.status_code == 422


async def test_signup_signs_you_in(client):
    response = await client.post("/auth/signup", json=VALID)

    # The API asked the browser to keep the session cookie.
    assert f"{COOKIE}=" in response.headers["set-cookie"]

    # The test client keeps cookies like a browser, so this request carries it.
    me = await client.get("/auth/me")

    assert me.status_code == 200
    assert me.json()["email"] == "eesha@example.com"
