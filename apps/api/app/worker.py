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


class WorkerSettings:
    functions = [ping]
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    # A big PDF can take a while to read and embed.
    job_timeout = 10 * 60
    max_tries = 3
