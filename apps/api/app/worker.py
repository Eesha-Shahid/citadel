"""Background worker. Runs jobs that are too slow for a web request.

Start it with:  uv run arq app.worker.WorkerSettings

The worker is its own process. It has no web request and no session cookie,
so every job must say which org it is working for before it touches data.
"""

import asyncio
import uuid

from arq.connections import RedisSettings

from app.config import get_settings
from app.ingestion import pipeline
from app.ingestion.embedding import FastEmbedder
from app.storage import get_storage


async def startup(ctx: dict) -> None:
    # Load the model once, not once per job. The first start downloads it.
    ctx["embedder"] = await asyncio.to_thread(FastEmbedder)
    ctx["storage"] = get_storage()


async def ping(ctx: dict) -> str:
    """A tiny job to check the worker is alive."""
    return "pong"


async def ingest_document(ctx: dict, document_id: str, org_id: str) -> None:
    await pipeline.ingest_document(
        uuid.UUID(document_id),
        uuid.UUID(org_id),
        storage=ctx["storage"],
        embedder=ctx["embedder"],
        last_try=ctx["job_try"] >= WorkerSettings.max_tries,
    )


class WorkerSettings:
    functions = [ping, ingest_document]
    on_startup = startup
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    # A big PDF can take a while to read and embed.
    job_timeout = 10 * 60
    max_tries = 3
    # Embedding is heavy on CPU and memory. Two at a time is plenty for a laptop.
    max_jobs = 2
