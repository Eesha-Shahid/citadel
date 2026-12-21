# Roadmap

Built one feature at a time. Each step ends with tests and a Medium post.

| # | Feature | Status |
|---|---|---|
| 0 | Foundation: repo, Docker Compose, API and web skeletons, CI | ✅ Done |
| 1 | Tenants and auth: orgs, users, roles, row-level security, sign-in pages | ✅ Done |
| 2 | Document ingestion pipeline | ✅ Done |
| 3 | Retrieval: vector, keyword and hybrid search, filters, reranking | ✅ Done |
| 4 | Answering with streamed citations | 🚧 In progress |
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
- Delete a document (failed ones can already be tried again)
- Only offer Try again when it can help: say whether a failure is temporary (a service was down) or about the file itself (garbled, scanned, damaged)
- Queue jobs reliably when Redis is down during an upload (an "outbox" table). Today the upload is saved but its job is lost, so it says Reading forever
- A size limit in front of the app (Next.js hangs up on uploads over 26 MB with a plain 500, before the API can say "too big")
- A workspace switcher in the sidebar, and creating a workspace from the app
- Push status updates to the browser (server-sent events) if polling ever gets heavy
- Per-document permissions (groups, "only HR sees salary bands")
- Query rewriting, multi-query and HyDE (need the answering model)
- Diversity in results (MMR) and contextual chunk headers, if measurements show they help
- A relevance cut-off for search, picked from scoreboard data (questions with no answer), not by eye
- The reranker inside Ask, where an LLM already takes seconds: measured at 78% → 88% first-place hits, but 4 s and 3.7 GB per search on CPU
- Search filters in the app (the API already filters by document, file type and date)
- A bigger eval set: more documents and questions, so hit@5 stops being easy
- Check at startup that the embeddings service runs the model we record (TEI's /info)
- Move to tokenizers 1.x (pinned below 1.0, which removed methods we use)

## Medium series: "Building Citadel"

| # | Post | Status |
|---|---|---|
| 0 | Why I'm building a multi-tenant RAG platform | Draft after Step 0 |
| 1 | Keeping tenants apart with Postgres row-level security | ✅ Published |
| 2 | Turning messy PDFs into searchable knowledge | ✅ Published |
| 3 | Why vector search alone wasn't enough | ✅ Published |
| 4 | Making every answer show its sources | |
| 5 | Teaching my RAG to say "I don't know" | |
| 6 | Attacks hidden inside documents | |
| 7 | Keeping humans in charge | |
| 8 | How I measure if my RAG is any good | |
| 9 | What it cost, and what I'd do differently | |
