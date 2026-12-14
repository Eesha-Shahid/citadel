# Citadel

**Multi-tenant RAG with grounded, cited answers.**

[![CI](https://github.com/Eesha-Shahid/citadel/actions/workflows/ci.yml/badge.svg)](https://github.com/Eesha-Shahid/citadel/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-blue)
![Next.js](https://img.shields.io/badge/Next.js-16-black)
![Postgres](https://img.shields.io/badge/Postgres-pgvector-336791)

> 🚧 Early build. Features land one at a time. See the [roadmap](#roadmap).

## Demo

_Coming soon: a short demo GIF and a live link._

## Why Citadel

Most RAG demos have three problems. They make things up, they leak data between users, and nobody measures how good they are.

Citadel is built to fix all three. Each organization gets its own isolated space. Every answer cites the exact passages it came from. If the documents don't hold the answer, Citadel says so instead of guessing. And every change is measured against an evaluation suite before it ships.

## Key features

- **Tenant isolation** with Postgres row-level security
- **Permission-aware retrieval**: users only get answers from documents they can see
- **Hybrid search** (BM25 + vectors) with reranking
- **Cited, streamed answers** you can click through to the source
- **Hallucination control**: claim-level checks and "I don't know" when unsure
- **Guardrails** against prompt injection and PII leaks
- **Human-in-the-loop** review queue and corrections
- **Evaluation suite** with retrieval and answer metrics, gated in CI

## Architecture

_Coming soon: a diagram of the request flow, ingestion pipeline and data stores._

## How the AI works

### Retrieval

_Coming soon: chunking strategy, hybrid search and reranking._

### Models

_Coming soon: which models are used for embeddings, answers and judging, and why._

### Hallucination control and guardrails

_Coming soon: citation checks, claim verification, refusal logic and injection defense._

## Evaluation results

_Coming soon. Results will be measured on a fixed golden dataset._

| Metric | Value |
|---|---|
| Retrieval recall@5 | TBD |
| nDCG@10 | TBD |
| Faithfulness | TBD |
| Answer relevance | TBD |
| p95 latency | TBD |
| Cost per query | TBD |

## Design decisions

_Coming soon: the main trade-offs and why I made them._

| Decision | Choice | Why |
|---|---|---|
| Tenant isolation | TBD | TBD |
| Vector store | TBD | TBD |

## Limitations

- **Sessions can't be revoked early.** Logout deletes the cookie, but a copied token stays valid until it expires (24 hours). A token blocklist or short-lived tokens with refresh tokens would fix this.

## Tech stack

| Layer | Tech |
|---|---|
| Frontend | Next.js, TypeScript, Tailwind, Vitest, Playwright |
| API | FastAPI, SQLAlchemy (async), Pydantic |
| Data | Postgres + pgvector, Redis |
| Local dev | Docker Compose |
| CI | GitHub Actions |

## Quick start

You need Docker Desktop (WSL2 backend on Windows), Node 22.19 or newer (24 LTS recommended) and [uv](https://docs.astral.sh/uv/).

**1. Start the database, Redis and the API**

```bash
docker compose up -d
```

Check it: http://localhost:8000/health and http://localhost:8000/docs

Postgres is exposed on port **5433** (not 5432) so it doesn't clash with a Postgres installed directly on your machine.

**2. Start the web app**

```bash
cd apps/web
cp .env.example .env.local
npm install
npm run dev
```

Open http://localhost:3000. It should say "API online".

## Environment variables

### API (`apps/api/.env`)

| Variable | Required | Description |
|---|---|---|
| `DATABASE_URL` | Yes | Postgres URL the app uses. Must be the limited `citadel_app` role so row-level security applies |
| `DATABASE_ADMIN_URL` | Yes | Postgres URL for migrations (owner role) |
| `APP_DB_PASSWORD` | Production | Password given to the `citadel_app` role when migrations create it |
| `REDIS_URL` | Yes | Redis connection string |
| `JWT_SECRET` | Production | Secret for signing session tokens. Use a long random value |

### Web (`apps/web/.env.local`)

| Variable | Required | Description |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | Yes | Base URL of the API |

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

_Coming soon: running the evaluation suite locally and in CI._

## Project structure

```
apps/
  api/        FastAPI backend
  web/        Next.js frontend
infra/
  db/         Database init scripts
docs/         Roadmap and build notes
```

## Roadmap

See [docs/roadmap.md](docs/roadmap.md) for the full list.

- [x] Project foundation
- [ ] Tenants and auth
- [ ] Document ingestion
- [ ] Retrieval
- [ ] Cited answers
- [ ] Hallucination control
- [ ] Guardrails
- [ ] Human-in-the-loop
- [ ] Evaluation suite
- [ ] Analytics
- [ ] Deployment and observability

## Blog series

I'm writing about building Citadel on Medium.

_Coming soon: links to each post._

## License

Copyright © 2026 Eesha Shahid. All rights reserved.

The code is public to read, but it isn't licensed for reuse.

## Contact

Built by [Eesha Shahid](https://github.com/Eesha-Shahid).
