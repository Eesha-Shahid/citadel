async def make_user(client, email: str) -> dict:
    user = {"email": email, "password": "correct-horse-1", "name": email.split("@")[0]}
    await client.post("/auth/signup", json=user)
    await client.post("/auth/login", json={"email": email, "password": user["password"]})
    return (await client.get("/orgs")).json()[0]


async def test_member_can_create_and_list_documents(client):
    org = await make_user(client, "eesha@example.com")

    created = await client.post(f"/orgs/{org['id']}/documents", json={"title": "Handbook"})
    listed = await client.get(f"/orgs/{org['id']}/documents")

    assert created.status_code == 201
    assert [d["title"] for d in listed.json()] == ["Handbook"]


async def test_each_org_only_sees_its_own_documents(client):
    personal = await make_user(client, "eesha@example.com")
    work = (await client.post("/orgs", json={"name": "Acme"})).json()

    await client.post(f"/orgs/{personal['id']}/documents", json={"title": "Personal notes"})
    await client.post(f"/orgs/{work['id']}/documents", json={"title": "Acme handbook"})

    personal_docs = (await client.get(f"/orgs/{personal['id']}/documents")).json()
    work_docs = (await client.get(f"/orgs/{work['id']}/documents")).json()

    assert [d["title"] for d in personal_docs] == ["Personal notes"]
    assert [d["title"] for d in work_docs] == ["Acme handbook"]


async def test_outsider_cannot_read_or_write_documents(client):
    eesha_org = await make_user(client, "eesha@example.com")
    await client.post(f"/orgs/{eesha_org['id']}/documents", json={"title": "Private"})
    await client.post("/auth/logout")
    await make_user(client, "mallory@example.com")

    read = await client.get(f"/orgs/{eesha_org['id']}/documents")
    write = await client.post(f"/orgs/{eesha_org['id']}/documents", json={"title": "Hacked"})

    assert read.status_code == 404
    assert write.status_code == 404
