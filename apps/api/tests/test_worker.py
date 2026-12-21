"""The worker's job wrapper: failed jobs must be retried, the last try must not raise."""

import uuid

import pytest
from arq import Retry

from app import worker


def context(job_try: int) -> dict:
    return {"job_try": job_try, "storage": object(), "embedder": object()}


@pytest.fixture
def calls(monkeypatch):
    """Replaces the pipeline. Fails unless last_try is set, like the real one."""
    recorded: list[dict] = []

    async def fake_ingest(document_id, org_id, **kwargs):
        recorded.append(kwargs)
        if not kwargs["last_try"]:
            raise RuntimeError("embeddings service is down")

    monkeypatch.setattr(worker.pipeline, "ingest_document", fake_ingest)
    return recorded


@pytest.mark.parametrize(("job_try", "delay_ms"), [(1, 15_000), (2, 30_000)])
async def test_a_failed_job_asks_arq_to_try_again_later(calls, job_try, delay_ms):
    with pytest.raises(Retry) as caught:
        await worker.ingest_document(context(job_try), str(uuid.uuid4()), str(uuid.uuid4()))

    assert caught.value.defer_score == delay_ms


async def test_the_last_try_lets_the_pipeline_mark_the_document_failed(calls):
    await worker.ingest_document(context(3), str(uuid.uuid4()), str(uuid.uuid4()))

    assert calls[-1]["last_try"] is True
