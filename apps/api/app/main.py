from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.db import check_database
from app.queue import queue
from app.routers import auth, documents, orgs, search

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    yield
    # Close the Redis connection cleanly when the API shuts down.
    await queue.close()


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(orgs.router)
app.include_router(documents.router)
app.include_router(search.router)


@app.get("/health")
async def health() -> dict:
    """Liveness: the process is up."""
    return {"status": "ok"}


@app.get("/health/ready")
async def ready() -> dict:
    """Readiness: the process can reach its dependencies."""
    db_ok = await check_database()
    return {"status": "ok" if db_ok else "degraded", "database": db_ok}
