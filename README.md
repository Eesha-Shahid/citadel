# Citadel

A multi-tenant RAG platform that gives grounded answers with sources.

Each organization gets its own isolated space. Users ask questions about their documents and get answers that cite the exact passages they came from. If the documents don't hold the answer, Citadel says so instead of guessing.

> Status: early build. Features land one at a time. See [docs/roadmap.md](docs/roadmap.md).

## Planned features

- **Tenant isolation** with Postgres row-level security
- **Permission-aware retrieval**: users only get answers from documents they can see
- **Hybrid search** (BM25 + vectors) with reranking
- **Cited, streamed answers** you can click through to the source
- **Hallucination control**: claim-level checks and "I don't know" when unsure
- **Guardrails** against prompt injection and PII leaks
- **Human-in-the-loop** review queue and corrections
- **Evaluation suite** with retrieval and answer metrics, gated in CI

## Stack

| Layer | Tech |
|---|---|
| Frontend | Next.js, TypeScript, Tailwind, Vitest, Playwright |
| API | FastAPI, SQLAlchemy (async), Pydantic |
| Data | Postgres + pgvector, Redis |
| Local dev | Docker Compose |
| CI | GitHub Actions |

## Project layout

```
apps/
  api/        FastAPI backend
  web/        Next.js frontend
infra/
  db/         Database init scripts
docs/         Roadmap and build notes
```

## Running locally

You need Docker Desktop (WSL2 backend on Windows), Node 22+ and [uv](https://docs.astral.sh/uv/).

**1. Start the database, Redis and the API**

```bash
docker compose up -d
```

Check it: http://localhost:8000/health and http://localhost:8000/docs

**2. Start the web app**

```bash
cd apps/web
cp .env.example .env.local
npm install
npm run dev
```

Open http://localhost:3000. It should say "API online".

## Running tests

```bash
# API
cd apps/api
uv sync
uv run pytest

# Web
cd apps/web
npm test            # unit tests (Vitest)
npm run test:e2e    # end-to-end tests (Playwright)
```
