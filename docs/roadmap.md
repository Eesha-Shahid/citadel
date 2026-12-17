# Roadmap

Built one feature at a time. Each step ends with tests and a Medium post.

| # | Feature | Status |
|---|---|---|
| 0 | Foundation: repo, Docker Compose, API and web skeletons, CI | ✅ Done |
| 1 | Tenants and auth: orgs, users, roles, row-level security, sign-in pages | ✅ Done |
| 2 | Document ingestion pipeline | 🚧 In progress |
| 3 | Retrieval: vector + hybrid search, permissions | |
| 4 | Answering with streamed citations | |
| 5 | Hallucination control | |
| 6 | Guardrails | |
| 7 | Human-in-the-loop | |
| 8 | Evaluation suite + CI gates | |
| 9 | Analytics | |
| 10 | Observability and cloud deployment | |

## Later

Designed, but waiting for the feature that needs them. Each one comes back in its own step.

- Password reset by email (one-time links that expire)
- Google and Microsoft sign-in (OAuth)
- Reject common and leaked passwords on the API, not just in the browser
- Sign-in for company SSO
- End-to-end browser tests (Playwright) for sign-up, sign-in and sign-out
- S3 file storage instead of the local uploads volume (with deployment)
- Reading scanned PDFs (OCR)
- Reprocess or delete a document (for stuck or changed files)

## Medium series: "Building Citadel"

| # | Post | Status |
|---|---|---|
| 0 | Why I'm building a multi-tenant RAG platform | Draft after Step 0 |
| 1 | Keeping tenants apart with Postgres row-level security | Drafted, images ready |
| 2 | Turning messy PDFs into searchable knowledge | |
| 3 | Why vector search alone wasn't enough | |
| 4 | Making every answer show its sources | |
| 5 | Teaching my RAG to say "I don't know" | |
| 6 | Attacks hidden inside documents | |
| 7 | Keeping humans in charge | |
| 8 | How I measure if my RAG is any good | |
| 9 | What it cost, and what I'd do differently | |
