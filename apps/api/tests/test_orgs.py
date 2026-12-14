import uuid

from app.db import SessionLocal
from app.models import Membership, Role


async def make_user(client, email: str) -> dict:
    """Sign up and log in. Returns the user's personal org."""
    user = {"email": email, "password": "correct-horse-1", "name": email.split("@")[0]}
    await client.post("/auth/signup", json=user)
    await client.post("/auth/login", json={"email": email, "password": user["password"]})
    orgs = (await client.get("/orgs")).json()
    return orgs[0]


async def test_new_user_sees_their_personal_org_as_owner(client):
    org = await make_user(client, "eesha@example.com")

    assert org["name"] == "eesha's workspace"
    assert org["role"] == "owner"


async def test_user_can_create_another_org_and_see_both(client):
    await make_user(client, "eesha@example.com")

    created = await client.post("/orgs", json={"name": "Acme Corp"})
    orgs = (await client.get("/orgs")).json()

    assert created.status_code == 201
    assert created.json()["slug"].startswith("acme-corp-")
    assert [o["name"] for o in orgs] == ["eesha's workspace", "Acme Corp"]


async def test_member_can_open_their_org(client):
    org = await make_user(client, "eesha@example.com")

    response = await client.get(f"/orgs/{org['id']}")

    assert response.status_code == 200
    assert response.json()["role"] == "owner"


async def test_outsider_gets_404_not_403(client):
    eesha_org = await make_user(client, "eesha@example.com")
    await client.post("/auth/logout")
    await make_user(client, "mallory@example.com")

    response = await client.get(f"/orgs/{eesha_org['id']}")

    assert response.status_code == 404


async def test_unknown_org_gets_404(client):
    await make_user(client, "eesha@example.com")

    response = await client.get(f"/orgs/{uuid.uuid4()}")

    assert response.status_code == 404


async def test_role_check_blocks_viewers_and_allows_owners(client):
    eesha_org = await make_user(client, "eesha@example.com")
    owner_check = await client.get(f"/orgs/{eesha_org['id']}/admin-check")
    await client.post("/auth/logout")

    # Add a second user to Eesha's org as a viewer.
    await make_user(client, "viewer@example.com")
    viewer_id = uuid.UUID((await client.get("/auth/me")).json()["id"])
    async with SessionLocal() as session:
        session.add(
            Membership(org_id=uuid.UUID(eesha_org["id"]), user_id=viewer_id, role=Role.VIEWER)
        )
        await session.commit()

    viewer_check = await client.get(f"/orgs/{eesha_org['id']}/admin-check")

    assert owner_check.status_code == 200
    assert viewer_check.status_code == 403
