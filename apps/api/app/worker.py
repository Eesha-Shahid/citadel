"""Background worker. Runs jobs that are too slow for a web request.

Start it with:  uv run arq app.worker.WorkerSettings

The worker is its own process. It has no web request and no session cookie,
so every job must say which org it is working for before it touches data.
"""

import asyncio
import uuid

from arq import Retry
from arq.connections import RedisSettings

from app.config import get_settings
from app.ingestion import pipeline, reembedding
from app.ingestion.embedding import make_embedder
from app.storage import get_storage


async def startup(ctx: dict) -> None:
    # One client for every job. The first start downloads the tokenizer (under 1 MB).
    ctx["embedder"] = await asyncio.to_thread(make_embedder)
    ctx["storage"] = get_storage()


async def ping(ctx: dict) -> str:
    """A tiny job to check the worker is alive."""
    return "pong"


# Wait before trying a failed job again: 15s, then 30s.
RETRY_DELAY_SECONDS = 15


async def ingest_document(ctx: dict, document_id: str, org_id: str) -> None:
    try:
        await pipeline.ingest_document(
            uuid.UUID(document_id),
            uuid.UUID(org_id),
            storage=ctx["storage"],
            embedder=ctx["embedder"],
            last_try=ctx["job_try"] >= WorkerSettings.max_tries,
        )
    except Exception as exc:
        # arq only retries a job that raises Retry. Any other error ends the job
        # for good, and the document would say "Reading" forever. On the last
        # try the pipeline marks the document failed instead of raising.
        raise Retry(defer=RETRY_DELAY_SECONDS * ctx["job_try"]) from exc


async def reembed_document(ctx: dict, document_id: str, org_id: str) -> None:
    try:
        await reembedding.reembed_document(
            uuid.UUID(document_id), uuid.UUID(org_id), embedder=ctx["embedder"]
        )
    except Exception as exc:
        if ctx["job_try"] >= WorkerSettings.max_tries:
            # Give up. Nothing is broken: the document keeps its old vectors,
            # and running the command again picks it up.
            raise
        raise Retry(defer=RETRY_DELAY_SECONDS * ctx["job_try"]) from exc


class WorkerSettings:
    functions = [ping, ingest_document, reembed_document]
    on_startup = startup
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    # A big PDF can take a while to read and embed.
    job_timeout = 10 * 60
    max_tries = 3
    # Embedding is heavy on CPU and memory. Two at a time is plenty for a laptop.
    max_jobs = 2
