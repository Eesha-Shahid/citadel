import asyncio
import os
import tempfile
from collections.abc import AsyncIterator

# Tests use their own database so they never touch your dev data.
# This must run before anything imports the app's settings.
os.environ.setdefault(
    "DATABASE_URL", "postgresql+asyncpg://citadel_app:citadel_app@localhost:5433/citadel_test"
)
os.environ.setdefault(
    "DATABASE_ADMIN_URL", "postgresql+asyncpg://citadel:citadel@localhost:5433/citadel_test"
)
# Uploaded files go to a throwaway folder, never your real uploads.
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp(prefix="citadel-uploads-")

import asyncpg  # noqa: E402
import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import make_url, text  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine  # noqa: E402

from app.main import app  # noqa: E402
from app.queue import get_queue  # noqa: E402


class FakeQueue:
    """Records jobs instead of sending them to Redis."""

    def __init__(self) -> None:
        self.jobs: list[tuple] = []

    async def enqueue(self, job: str, *args) -> None:
        self.jobs.append((job, *args))


async def _create_database_if_missing(url: str) -> None:
    db_url = make_url(url)
    conn = await asyncpg.connect(
        user=db_url.username,
        password=db_url.password,
        host=db_url.host,
        port=db_url.port,
        database="postgres",
    )
    try:
        exists = await conn.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1", db_url.database
        )
        if not exists:
            await conn.execute(f'CREATE DATABASE "{db_url.database}"')
    finally:
        await conn.close()


@pytest.fixture(scope="session", autouse=True)
def test_database() -> None:
    """Create the test database (if needed) and bring it up to the latest migration."""
    asyncio.run(_create_database_if_missing(os.environ["DATABASE_ADMIN_URL"]))
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture
def fake_queue() -> FakeQueue:
    return FakeQueue()


@pytest.fixture
async def client(fake_queue: FakeQueue) -> AsyncIterator[AsyncClient]:
    app.dependency_overrides[get_queue] = lambda: fake_queue
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture(scope="session")
async def admin_engine() -> AsyncIterator[AsyncEngine]:
    """Connects as the owner role, which bypasses RLS. Only for setup and cleanup."""
    engine = create_async_engine(os.environ["DATABASE_ADMIN_URL"])
    yield engine
    await engine.dispose()


@pytest.fixture(autouse=True)
async def clean_database(admin_engine: AsyncEngine) -> AsyncIterator[None]:
    """Empty every table after each test so tests don't affect each other."""
    yield
    async with admin_engine.begin() as conn:
        tables = ", ".join(f'"{t}"' for t in _app_tables())
        await conn.execute(text(f"TRUNCATE {tables} CASCADE"))


def _app_tables() -> list[str]:
    from app.models import Base

    return [table.name for table in Base.metadata.sorted_tables]
