"""Re-embeds every document whose vectors came from a different model.

Run it after changing the embedding model (and once now, for documents made
before we started recording the model):

    docker compose exec api uv run python -m app.reembed

It only queues jobs. The worker does the work, and searches keep working meanwhile.
"""

import asyncio

from sqlalchemy.ext.asyncio import create_async_engine

from app.config import get_settings
from app.ingestion.reembedding import find_stale_documents
from app.queue import ArqQueue


async def main() -> None:
    settings = get_settings()
    engine = create_async_engine(settings.database_admin_url)
    queue = ArqQueue()
    try:
        stale = await find_stale_documents(engine, settings.embedding_model)
        for document_id, org_id in stale:
            await queue.enqueue("reembed_document", str(document_id), str(org_id))
    finally:
        await queue.close()
        await engine.dispose()

    noun = "document" if len(stale) == 1 else "documents"
    print(f"Queued {len(stale)} {noun} to re-embed with {settings.embedding_model}.")


if __name__ == "__main__":
    asyncio.run(main())
