"""The search scoreboard: vector vs keyword vs hybrid, on questions with known answers.

It reads the Larkspur handbook through the real pipeline (extraction, quality
checks, chunking, the real embedding model), asks every question three ways,
and prints how often each way found the right page. Nothing is mocked, so the
embeddings service must be running.

    docker compose exec api uv run python -m evals.scoreboard

The handbook lives in its own throwaway workspace, which is deleted at the end.
"""

import asyncio
import json
import re
import time
import uuid
from pathlib import Path

from fpdf import FPDF
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import get_settings
from app.db import SessionLocal
from app.ingestion.embedding import make_embedder
from app.ingestion.pipeline import ingest_document
from app.retrieval.hybrid import hybrid_search
from app.retrieval.rerank import make_reranker
from app.retrieval.search import keyword_search, vector_search
from app.rls import set_current_org
from app.storage import get_storage
from evals.metrics import Score, first_hit, score

HERE = Path(__file__).parent
TOP_K = 5
MODES = ["vector", "keyword", "hybrid"]  # plus "rerank" when a reranker is set up


def handbook_pdf() -> bytes:
    """One page per '## ' section of handbook.md, so page numbers match questions.json."""
    sections = re.split(r"^## ", (HERE / "handbook.md").read_text(), flags=re.MULTILINE)[1:]
    pdf = FPDF()
    for section in sections:
        title, _, body = section.partition("\n")
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 16)
        # Move back to the left margin afterwards, ready for the body text.
        pdf.multi_cell(0, 10, title.strip(), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", size=11)
        pdf.multi_cell(0, 6, body.strip())
    return bytes(pdf.output())


async def search_pages(
    mode: str, org_id: uuid.UUID, question: str, embedder, reranker
) -> list[int]:
    async with SessionLocal() as session:
        await set_current_org(session, org_id)
        if mode == "vector":
            vector = await asyncio.to_thread(embedder.embed_query, question)
            hits = await vector_search(session, org_id, vector, TOP_K)
        elif mode == "keyword":
            hits = await keyword_search(session, org_id, question, TOP_K)
        elif mode == "hybrid":
            hits = (await hybrid_search(session, org_id, question, embedder, TOP_K)).hits
        else:
            outcome = await hybrid_search(
                session, org_id, question, embedder, TOP_K, reranker=reranker
            )
            if not outcome.reranked:
                raise SystemExit("The reranker didn't answer. Is it running and healthy?")
            hits = outcome.hits
    return [hit.page for hit in hits]


async def main() -> None:
    settings = get_settings()
    questions = json.loads((HERE / "questions.json").read_text())
    admin = create_async_engine(settings.database_admin_url)
    storage = get_storage()
    embedder = make_embedder()
    reranker = make_reranker()
    modes = [*MODES, "rerank"] if reranker else MODES
    org_id = uuid.uuid4()
    doc_id = uuid.uuid4()
    key = f"{org_id}/{doc_id}.pdf"

    try:
        # A throwaway workspace with one document: the handbook.
        await storage.save(key, handbook_pdf())
        async with admin.begin() as conn:
            await conn.execute(
                text("INSERT INTO organizations (id, name, slug) VALUES (:id, :name, :slug)"),
                {"id": org_id, "name": "Larkspur (eval)", "slug": f"eval-{org_id}"},
            )
            await conn.execute(
                text(
                    "INSERT INTO documents (id, org_id, title, content_type, storage_key)"
                    " VALUES (:id, :org, 'Larkspur handbook', 'application/pdf', :key)"
                ),
                {"id": doc_id, "org": org_id, "key": key},
            )

        print("Reading the handbook through the real pipeline...")
        await ingest_document(doc_id, org_id, storage=storage, embedder=embedder, last_try=True)
        async with admin.connect() as conn:
            status, chunks = (
                await conn.execute(
                    text(
                        "SELECT d.status, count(c.id) FROM documents d"
                        " LEFT JOIN chunks c ON c.document_id = d.id"
                        " WHERE d.id = :id GROUP BY d.status"
                    ),
                    {"id": doc_id},
                )
            ).one()
        if status != "ready":
            raise SystemExit(f"The handbook didn't become ready (status: {status}).")
        print(f"Ready: {chunks} chunks.\n")

        positions: dict[str, list[int | None]] = {mode: [] for mode in modes}
        misses: dict[str, list[str]] = {mode: [] for mode in modes}
        seconds: dict[str, float] = {mode: 0.0 for mode in modes}
        for q in questions:
            for mode in modes:
                started = time.perf_counter()
                pages = await search_pages(mode, org_id, q["question"], embedder, reranker)
                seconds[mode] += time.perf_counter() - started
                position = first_hit(pages, q["page"])
                positions[mode].append(position)
                if position is None:
                    misses[mode].append(q["question"])

        print_report(questions, modes, positions, misses, seconds)
    finally:
        # Deleting the workspace deletes its document and chunks too (ON DELETE CASCADE).
        async with admin.begin() as conn:
            await conn.execute(text("DELETE FROM organizations WHERE id = :id"), {"id": org_id})
        await storage.delete(key)
        await admin.dispose()


def print_report(questions, modes, positions, misses, seconds) -> None:
    kinds = ["all", *sorted({q["kind"] for q in questions})]
    for kind in kinds:
        picked = [i for i, q in enumerate(questions) if kind == "all" or q["kind"] == kind]
        print(f"{kind} ({len(picked)} questions)")
        timing = f" {'avg ms':>7}" if kind == "all" else ""
        print(f"  {'mode':<8} {'hit@1':>6} {'hit@5':>6} {'MRR':>6}{timing}")
        for mode in modes:
            s: Score = score([positions[mode][i] for i in picked])
            row = f"  {mode:<8} {s.hit_at_1:>6.0%} {s.hit_at_5:>6.0%} {s.mrr:>6.2f}"
            if kind == "all":
                row += f" {seconds[mode] / len(questions) * 1000:>7.0f}"
            print(row)
        print()

    for mode in modes:
        if misses[mode]:
            print(f"Missed by {mode} (not in the top {TOP_K}):")
            for question in misses[mode]:
                print(f"  - {question}")
            print()


if __name__ == "__main__":
    asyncio.run(main())
