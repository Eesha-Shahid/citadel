import pytest

from app.config import get_settings
from app.storage import LocalStorage, get_storage

PDF = b"%PDF-1.7\n fake but good enough for upload checks"


async def make_user(client, email: str) -> dict:
    user = {"email": email, "password": "correct-horse-1", "name": email.split("@")[0]}
    await client.post("/auth/signup", json=user)
    await client.post("/auth/login", json={"email": email, "password": user["password"]})
    return (await client.get("/orgs")).json()[0]


async def upload(client, org_id: str, name: str = "Refund policy.pdf", data: bytes = PDF, **form):
    return await client.post(f"/orgs/{org_id}/documents", files={"file": (name, data)}, data=form)


async def test_upload_creates_a_queued_document_and_a_job(client, fake_queue):
    org = await make_user(client, "eesha@example.com")

    response = await upload(client, org["id"])

    assert response.status_code == 201
    doc = response.json()
    assert doc["title"] == "Refund policy"
    assert doc["filename"] == "Refund policy.pdf"
    assert doc["content_type"] == "application/pdf"
    assert doc["size_bytes"] == len(PDF)
    assert doc["status"] == "queued"
    assert doc["warning"] is None
    assert fake_queue.jobs == [("ingest_document", doc["id"], org["id"])]


async def test_upload_saves_the_file(client):
    org = await make_user(client, "eesha@example.com")

    doc = (await upload(client, org["id"])).json()

    saved = await get_storage().read(f"{org['id']}/{doc['id']}.pdf")
    assert saved == PDF


async def test_title_can_be_set(client):
    org = await make_user(client, "eesha@example.com")

    doc = (await upload(client, org["id"], title="Refunds 2026")).json()

    assert doc["title"] == "Refunds 2026"


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("virus.exe", b"MZ..."),
        ("notes.pdf", b"just text pretending to be a PDF"),
        ("report.docx", b"not a zip file"),
        ("empty.txt", b""),
        ("latin1.txt", "café".encode("latin-1")),
    ],
)
async def test_files_we_cannot_read_are_rejected(client, fake_queue, name, data):
    org = await make_user(client, "eesha@example.com")

    response = await upload(client, org["id"], name=name, data=data)

    assert response.status_code == 415
    assert fake_queue.jobs == []


async def test_files_over_the_limit_are_rejected(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_upload_mb", 1)
    org = await make_user(client, "eesha@example.com")

    response = await upload(client, org["id"], data=PDF + b"x" * 1024 * 1024)

    assert response.status_code == 413


async def test_same_file_twice_is_a_conflict(client, fake_queue):
    org = await make_user(client, "eesha@example.com")
    await upload(client, org["id"])

    response = await upload(client, org["id"], name="copy.pdf")

    assert response.status_code == 409
    assert "Refund policy" in response.json()["detail"]
    assert len(fake_queue.jobs) == 1


async def test_each_org_only_sees_its_own_documents(client):
    personal = await make_user(client, "eesha@example.com")
    work = (await client.post("/orgs", json={"name": "Acme"})).json()

    await upload(client, personal["id"], name="Personal notes.txt", data=b"my notes")
    await upload(client, work["id"], name="Acme handbook.md", data=b"# Handbook")

    personal_docs = (await client.get(f"/orgs/{personal['id']}/documents")).json()
    work_docs = (await client.get(f"/orgs/{work['id']}/documents")).json()

    assert [d["title"] for d in personal_docs] == ["Personal notes"]
    assert [d["title"] for d in work_docs] == ["Acme handbook"]


async def test_same_file_in_two_orgs_is_fine(client):
    personal = await make_user(client, "eesha@example.com")
    work = (await client.post("/orgs", json={"name": "Acme"})).json()

    first = await upload(client, personal["id"])
    second = await upload(client, work["id"])

    assert first.status_code == 201
    assert second.status_code == 201


async def test_outsider_cannot_read_or_write_documents(client, fake_queue):
    eesha_org = await make_user(client, "eesha@example.com")
    await upload(client, eesha_org["id"])
    await client.post("/auth/logout")
    await make_user(client, "mallory@example.com")

    read = await client.get(f"/orgs/{eesha_org['id']}/documents")
    write = await upload(client, eesha_org["id"], name="hacked.txt", data=b"hi")

    assert read.status_code == 404
    assert write.status_code == 404
    assert len(fake_queue.jobs) == 1  # only Eesha's own upload


async def test_storage_keys_cannot_escape_the_folder(tmp_path):
    storage = LocalStorage(str(tmp_path / "uploads"))

    with pytest.raises(ValueError):
        await storage.save("../outside.txt", b"nope")


async def test_newest_documents_come_first(client):
    org = await make_user(client, "eesha@example.com")
    await upload(client, org["id"], name="Older.txt", data=b"older")
    await upload(client, org["id"], name="Newer.txt", data=b"newer")

    docs = (await client.get(f"/orgs/{org['id']}/documents")).json()

    assert [d["title"] for d in docs] == ["Newer", "Older"]
