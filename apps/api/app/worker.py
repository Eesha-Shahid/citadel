"""Background worker. Runs jobs that are too slow for a web request.

Start it with:  uv run arq app.worker.WorkerSettings

The worker is its own process. It has no web request and no session cookie,
so every job must say which org it is working for before it touches data.
"""

from arq.connections import RedisSettings

from app.config import get_settings


async def ping(ctx: dict) -> str:
    """A tiny job to check the worker is alive."""
    return "pong"


async def ingest_document(ctx: dict, document_id: str, org_id: str) -> None:
    """Read, chunk and embed one document. Built in the next step."""
    print(f"ingest_document: not built yet (document {document_id})")


class WorkerSettings:
    functions = [ping, ingest_document]
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    # A big PDF can take a while to read and embed.
    job_timeout = 10 * 60
    max_tries = 3
