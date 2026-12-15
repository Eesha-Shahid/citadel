"""Hands jobs to the background worker through Redis.

Code only talks to the JobQueue interface. Tests swap in a fake that just
records jobs, so they don't need Redis or a running worker.
"""

from typing import Any, Protocol

from arq import ArqRedis, create_pool
from arq.connections import RedisSettings

from app.config import get_settings


class JobQueue(Protocol):
    async def enqueue(self, job: str, *args: Any) -> None: ...


class ArqQueue:
    def __init__(self) -> None:
        self._pool: ArqRedis | None = None

    async def enqueue(self, job: str, *args: Any) -> None:
        if self._pool is None:
            # Connect on first use, then reuse the same connection.
            self._pool = await create_pool(RedisSettings.from_dsn(get_settings().redis_url))
        await self._pool.enqueue_job(job, *args)

    async def close(self) -> None:
        if self._pool is not None:
            await self._pool.aclose()
            self._pool = None


queue = ArqQueue()


def get_queue() -> JobQueue:
    return queue
