"""Trying a failed document again, instead of uploading it again."""

import uuid

from sqlalchemy import text

from tests.test_documents import make_user, upload


async def fail(admin_engine, document_id: str) -> None:
    """Pretend the worker gave up on this document."""
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "UPDATE documents SET status = 'failed', error = 'Embeddings down' WHERE id = :id"
            ),
            {"id": document_id},
        )


async def retry(client, org_id: str, document_id: str):
    return await client.post(f"/orgs/{org_id}/documents/{document_id}/retry")


async def test_a_failed_document_goes_back_in_the_queue(client, admin_engine, fake_queue):
    org = await make_user(client, "eesha@example.com")
    doc = (await upload(client, org["id"])).json()
    await fail(admin_engine, doc["id"])

    response = await retry(client, org["id"], doc["id"])

    assert response.status_code == 200
    assert response.json()["status"] == "queued"
    assert response.json()["error"] is None
    assert fake_queue.jobs[-1] == ("ingest_document", doc["id"], org["id"])
    assert len(fake_queue.jobs) == 2  # the upload, then the retry


async def test_only_failed_documents_can_be_retried(client, fake_queue):
    org = await make_user(client, "eesha@example.com")
    doc = (await upload(client, org["id"])).json()  # still queued

    response = await retry(client, org["id"], doc["id"])

    assert response.status_code == 409
    assert len(fake_queue.jobs) == 1


async def test_retrying_twice_queues_one_job(client, admin_engine, fake_queue):
    org = await make_user(client, "eesha@example.com")
    doc = (await upload(client, org["id"])).json()
    await fail(admin_engine, doc["id"])

    first = await retry(client, org["id"], doc["id"])
    second = await retry(client, org["id"], doc["id"])

    assert (first.status_code, second.status_code) == (200, 409)
    assert len(fake_queue.jobs) == 2


async def test_unknown_documents_are_not_found(client):
    org = await make_user(client, "eesha@example.com")

    response = await retry(client, org["id"], str(uuid.uuid4()))

    assert response.status_code == 404


async def test_outsiders_cannot_retry(client, admin_engine, fake_queue):
    eesha_org = await make_user(client, "eesha@example.com")
    doc = (await upload(client, eesha_org["id"])).json()
    await fail(admin_engine, doc["id"])
    await client.post("/auth/logout")
    await make_user(client, "mallory@example.com")

    response = await retry(client, eesha_org["id"], doc["id"])

    assert response.status_code == 404
    assert len(fake_queue.jobs) == 1


async def test_uploading_a_failed_file_again_points_to_try_again(client, admin_engine):
    org = await make_user(client, "eesha@example.com")
    doc = (await upload(client, org["id"])).json()
    await fail(admin_engine, doc["id"])

    response = await upload(client, org["id"], name="copy.pdf")

    assert response.status_code == 409
    assert "Try again" in response.json()["detail"]
