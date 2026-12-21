# Story notes

Raw notes for the Medium posts. Write things down while they're fresh: bugs, wrong turns, decisions, surprises, numbers.

Writing rules for the posts:
- Sound human. Simple sentences.
- No em dashes.
- Start with a real moment, show mistakes, give honest trade-offs.

## Step 0: Foundation

- Why this project: my GitHub showed lots of AI apps, but nothing about isolation, evaluation or testing. I wanted one project that forces me to learn those.
- Picked FastAPI for the API because the AI and eval tools live in Python. Saved Go for the next project.
- Google Fonts wouldn't load in a locked-down build environment, so I switched to self-hosted fonts. Small thing, but builds no longer depend on an outside service.
- Windows gotcha: Docker bind mounts don't send file change events, so the API needs polling for hot reload.

## Tenants and auth: database setup

- My first migration failed with "password authentication failed", even though the password was right. Windows had its own Postgres running on port 5432. It was quietly answering instead of the Docker one. Moved Docker's Postgres to 5433 and it worked.
- Then a new error: "connection refused". The code was looking at the new port, but the container was still on the old one. Restarting it fixed that. Two errors, one root cause.
- Chose UUIDs over 1, 2, 3 for IDs. Numbered IDs let people guess other records exist.
- Users don't have an org_id. One person can be in many orgs, like Slack workspaces. A memberships table links them.
- Role column: text with a CHECK constraint instead of a Postgres ENUM. ENUM types are painful to change later. Text plus CHECK is easy to extend.
- Added a naming convention for constraints so Alembic can rename or drop them safely later.

## Tenants and auth: sign-up

- Passwords are hashed with Argon2. It's slow on purpose so attackers can't try billions of guesses.
- Sign-up does three things in one transaction: create the user, create their personal org, make them the owner. All or nothing.
- Emails are lowercased first. Otherwise "Eesha@Example.com" and "eesha@example.com" could be two accounts.
- A race condition I hadn't thought about: two sign-ups with the same email at the same moment can both pass the "does it exist?" check. The unique constraint in the database is the real safety net.
- My tests kept saying "fixture 'client' not found". The fixture clearly existed. Turns out my `git pull` had quietly failed because I had local changes. `git stash`, pull, `git stash pop` fixed it.
- Tests run against a separate `citadel_test` database. Early on they would have wiped my dev data every run.

## Tenants and auth: login and sessions

- The session is a JWT in an httpOnly cookie. JavaScript can't read it, so an injected script can't steal it. SameSite=Lax blocks most cross-site request tricks.
- Login gives the same error for "wrong password" and "no such email". Otherwise the login form tells attackers who has an account.
- Even the timing had to match. If the email doesn't exist, I still check the password against a dummy hash, so both failures take about the same time.
- Tests forge a token signature and send an expired token. Both must get 401.
- Known limitation: logout deletes the cookie, but a copied token still works until it expires (24 hours). A blocklist or refresh tokens would fix it.

## Tenants and auth: org context and roles

- The org ID lives in the URL: `/orgs/{org_id}/documents`. Two tabs can work in two orgs without clashing.
- Outsiders get 404, not 403. A 403 would confirm the org exists. GitHub does the same for private repos.
- Roles are ranked: viewer < member < admin < owner. `require_role(Role.ADMIN)` means admin or higher. It's a function that builds a dependency.

## Tenants and auth: row-level security

- The big one. Postgres itself now refuses to show another org's rows, even to a query with no WHERE at all.
- The gotcha: RLS is skipped for superusers and for the table's owner. My `citadel` user was both. So the app now connects as a limited role, `citadel_app`. Migrations still run as `citadel`.
- The proof. I ran the RLS tests as the superuser. 4 out of 5 failed. With no org set it could read Acme's secret document. Acting as Acme, it also saw Globex's. It even let me write a row into another company's org. Same code, same policies. Only the database user changed.
- `set_config(..., true)` only lasts one transaction. That's on purpose: connections are pooled, and a setting that outlived the transaction could leak into the next user's request. A session listener re-applies it after every commit.
- Fail closed: with no org set, the value is NULL, which matches nothing. A bug gives you no data, not all data.
- I kept the `WHERE org_id = ...` in my code anyway. RLS is the safety net, not an excuse to skip it. Two layers.
- The app role can read and write data but can't create or drop tables. Least privilege.
- Bug in review: my downgrade dropped the table first and then tried to remove its RLS policy. Undoing the migration crashed. Downgrade has to undo things in reverse order. CI now runs downgrade and upgrade on every push so it can't happen again.
- Trade-off: users, orgs and memberships don't have RLS. Login has to find a user across all orgs. RLS protects tenant content, which is where the real data lives.

## Tenants and auth: sign-in pages

- The website and the API live on different ports, 3000 and 8000. Browsers are careful with cookies between two addresses. So the website never calls port 8000. It calls `/api/...` on itself and Next.js passes it on. To the browser it's one site, and the cookie just works.
- Sign-up used to create the account but not sign you in. A new user would have filled in their email and password twice. One line fixed it: sign-up sets the session cookie too.
- First version of the form used `useState` and `onSubmit` the old way. Then I asked "aren't we on React 19?" and switched to `useActionState`. React tracks the loading state and stops the page reload for me.
- React 19 gotcha: after a form action finishes, React clears the form. On a wrong password that would have wiped the email too. Controlled inputs keep what was typed. I wrote a test to prove it.
- Why the form action runs in the browser and not as a Server Action: on the server, the cookie from FastAPI would land on the Next.js server, not in the person's browser.
- When to show errors: not while typing, only when you leave a field, and gone as soon as you start fixing it. The submit button is never disabled. Clicking it explains what's missing.
- The first error box just repeated the API: "Incorrect email or password." It was correct but not helpful. Now every error has a title (what happened) and a hint (what to do). And errors never blame the person: "Something went wrong on our side".
- After a wrong password the email stays, the password clears and the cursor goes back into it. Small, but it feels kind.
- I noticed my built page didn't match my own design. The purple panel had lost its details, and the form was missing half its parts. Lesson: compare side by side, don't trust memory.
- Google, Microsoft, SSO and "Forgot password" are in the design but not built. I hid them instead of shipping buttons that do nothing. Each one comes back in the step that builds it.
- "Keep me signed in": unticked gives a session cookie (gone when the browser closes). Ticked gives a 30-day cookie. The JWT inside has its own expiry, so both clocks had to change together.
- Password strength, take one: I wrote a points system (length, digits, capitals). Then I learned it rated `Password1!` and `Qwerty123456` as Strong. Switched to zxcvbn, which estimates how many guesses an attacker needs.
- zxcvbn's word lists are big. Loaded with `import()` only when someone clicks into the password field. Measured on a production build: 489 KB on page load, 1,640 KB more only after clicking the field.
- Bug: zxcvbn didn't notice `eesha2026` for someone named Eesha. I was passing "Eesha Shahid" as one word. Splitting names and emails into separate words fixed it.
- Race condition: type fast and two strength checks can finish in the wrong order. A cleanup function in `useEffect` throws away the old answer.
- Windows gotcha: every test crashed before running, even old ones. My Node was too old for a package the tests use. Updating Node fixed it.
- Another one: I ran `npm install` from the repo root by accident. It made a stray `package-lock.json`, and Next.js then thought the whole repo was the app. The error said "Proxy is missing expected function export name", which had nothing to do with the real cause. Pinned the app's root in the config.
- Test gotcha: my tests found two "Sign in" buttons. Each test's form stayed on the page for the next test. Needed a cleanup step after every test.

## Tenants and auth: the guard

- Next.js 16 renamed `middleware.ts` to `proxy.ts`. It runs before every page.
- The docs call it an "optimistic check". It's a quick guess about where to send someone. The API still checks every request properly.
- Surprise: a JWT's payload isn't secret. It's only encoded, not encrypted. Paste one into jwt.io and you can read the user ID and expiry. The signature is what stops tampering, and only the API can check it.
- So the guard reads `exp` but doesn't check the signature. A fake token gets you past the guard to an empty page, and the API refuses it. Keeping the secret key in one place matters more.
- Seconds vs milliseconds: JWT `exp` is in seconds, JavaScript's `Date.now()` is in milliseconds. Forget to multiply by 1000 and every session looks expired.
- Open redirects: `/login?next=https://evil.example` would send people to a fake site right after a real sign-in. `next` must be a path on our own site. Watch out for `//evil.example` and `/\evil.example` too, since browsers treat both as another website.
- Made the clock a parameter (`now = Date.now()`) so tests pass on any day.

## Tenants and auth: the home page and sign out

- The home page fetches who you are on the server, so it arrives already filled in. No "loading" flash while the browser asks "who am I?".
- Gotcha: the server isn't your browser, so it has no cookies. It has to read the cookie from your request and pass it to the API itself.
- Next.js 16 calls `/` a "Partial Prerender". The frame is built once and sent instantly. Your details stream in a moment later. Anything that reads cookies has to sit inside a Suspense boundary, or the build complains.
- Asking for "me" and "my workspaces" one after the other made you wait twice. `Promise.all` starts both at once.
- A loop I almost shipped: a cookie that looks fresh but the API rejects. The guard lets you into `/`, the API says 401, we send you to `/login`, the guard sees a "fresh" cookie and sends you back to `/`. Forever. Fix: a tiny `/session-ended` route that deletes the cookie first. Tested it by forging a cookie by hand.
- The API's logout answers 204 with no body. Calling `res.json()` on nothing throws. One more line in the fetch helper.
- After signing out, `router.refresh()` throws away pages Next.js kept in memory, so the Back button can't show your workspaces anymore.
- If signing out fails, the button says so and stays put. Pretending you're signed out while the cookie is still there would be worse.
- `import "server-only"` makes the build fail if server code ever ends up in the browser. A cheap safety lock.

## Tenants and auth: what's left for later

- Password reset, Google and Microsoft sign-in, and SSO are designed but not built. They're on the roadmap under "Later".
- The strength meter only guides. The API still accepts any 8-character password, including common ones. Checking that on the server is on the list too.

## Document ingestion: the plan

- Ingestion turns an uploaded file into searchable pieces: save the file, pull out the text with page numbers, split it into overlapping chunks, turn each chunk into a vector, store it all. Only then can RAG search it.
- The slow part runs in a background worker (arq on the Redis we already had), so an upload returns straight away. The document moves through `queued`, `processing`, then `ready` or `failed`.
- The worker has no web request and no cookie. It has to tell Postgres which org it's working for, or row-level security shows it nothing. The fail-closed rule from Feature 1 protects the worker too.
- I chose a free local embedding model, BAAI/bge-small-en-v1.5 through fastembed. No API key, no bill, 384 numbers per chunk, about 67 MB to download once. OpenAI would have cost well under a dollar for this whole feature, but free and offline felt right while learning. It sits behind a small interface, so it can be swapped later.
- The model reads at most 512 tokens at a time, so chunks have to stay under that.
- Plan change: I meant to use MinIO for file storage, then found MinIO stopped publishing Docker images in October 2025. `docker pull minio/minio` just fails now. So files go in a shared disk volume behind a small storage interface, and S3 comes when we deploy. Lesson: check a tool is still alive before you plan around it.

## Document ingestion: documents and chunks

- `documents` now knows about its file (name, type, size, a sha256 fingerprint, where it's stored) and where it is in the pipeline (`queued`, `processing`, `ready`, `failed`, plus an error message).
- New `chunks` table: one passage per row, its page, its order in the document, and a `vector(384)` column for its meaning.
- `chunks` carries its own `org_id`, even though the document already knows the org. Row-level security checks each row on its own, so every tenant table needs `org_id` right there.
- A composite foreign key, `(document_id, org_id)` pointing at `documents (id, org_id)`, means a chunk's org must be its document's org. There's a test where even the owner role, which skips RLS, fails to attach an Acme chunk to a Globex document. A rule nobody has to remember.
- `UNIQUE (org_id, sha256)` blocks the same file twice in one org, while two orgs can still upload the same file.
- Status is text plus a CHECK constraint, not a Postgres enum. Enums are painful to change in later migrations.
- Alembic autogenerate made four mistakes on this migration: it used pgvector without importing it, never created the `vector` extension, missed the CHECK constraint, and got the order wrong both ways. It built `chunks` before the unique constraint its foreign key needs, and its downgrade dropped that constraint before `chunks`. Same family as the downgrade bug in Feature 1. Autogenerate is a first draft, not the answer. It also knows nothing about RLS, so `chunks` would have shipped unprotected.
- 7 new tests: default status, bad status rejected, duplicate file rejected in one org but fine across orgs, chunks hidden from other orgs, cross-org chunk blocked, deleting a document deletes its chunks. 36 tests in total.

## A reader's comment: views skip RLS too

- Raza Hussain commented on post #1: a Postgres view runs with its owner's rights by default. Our tables are owned by `citadel`, which skips RLS, so any plain view we ever create would show every org's rows. The fix is `CREATE VIEW ... WITH (security_invoker = true)`, added in Postgres 15. We're on 17.
- Same trap for `SECURITY DEFINER` functions. Materialized views are worse: they can't use `security_invoker` at all.
- We have none of these today. Instead of trusting ourselves to remember, a new test reads Postgres's own catalog and fails if anything in the schema could skip RLS. I checked it by adding a leaky view, a safe view and a sneaky function: it flagged exactly the leaky view and the function.
- Lesson: publishing the post found a gap the tests didn't. Write in public.

## Document ingestion: the upload endpoint

- Uploads are `multipart/form-data`, not JSON. `POST /orgs/{org_id}/documents` takes the file (and an optional title), checks it, fingerprints it, saves it, creates the row and drops a job on the queue. It answers 201 with status `queued`.
- Never trust the filename or the browser's content type. We check the first bytes: PDFs start with `%PDF-`, .docx files are zips and start with `PK`. Text has to be valid UTF-8. A text file renamed to .pdf gets 415.
- Size: read one byte past the limit, and if it arrives the file is too big (413). Honest caveat: the server has already received the whole upload by then. The real gate is a body-size limit on the proxy, in Feature 10.
- Storage paths come from ids, never from the filename. A filename like `../../app/main.py` is path traversal. `LocalStorage` also refuses any key that escapes its folder.
- Order matters: commit the row, then enqueue the job. The other way round, the worker could start before the row exists and find nothing.
- Two uploads of the same file at once both pass the "already here?" check. One of them hits the unique constraint, and we turn that IntegrityError into the same 409. The database is the final judge.
- Dependency injection: the endpoint asks for a `Storage` and a `JobQueue` through `Depends` instead of making them. Tests swap in a fake queue that just records jobs, so they need no Redis.
- Docker held back `print()` output, so the worker's log line never showed. `PYTHONUNBUFFERED=1` fixed it.
- 48 tests now.

## Document ingestion: reading, chunking, embedding

- Extraction keeps real page numbers so answers can cite "page 4". A blank cover page is skipped, but page 3 stays page 3. Word files have no pages (Word works them out when it draws), so a .docx is page 1. Tables are read too.
- Scanned PDFs have no text inside, only pictures of text. We fail with a clear message instead of storing nothing. OCR is on the later list.
- Chunks are cut at sentences, about 400 tokens each with a 60-token overlap, and never cross a page, so every chunk cites exactly one page. The model reads at most 512 tokens and silently ignores the rest.
- The chunker takes a token-counting function instead of knowing the tokenizer. Tests pass "one word, one token". The worker passes the real one.
- The truncation trap: fastembed's tokenizer cuts text at 512 tokens, so it would report 512 for a 900-token chunk. We count with an uncut copy.
- The worker sets the org itself (no request, no cookie). A test sends a job claiming the wrong org and proves it can't touch the document. Fail-closed again.
- Two kinds of failure. The file is the problem (scanned, damaged): fail now with a clear message, retrying won't help. Something else broke: let arq retry, and on the last try fail politely while the full error goes to the logs.
- Retries must be safe. The job deletes the document's old chunks before saving new ones and skips documents already `ready`. Idempotent.
- First real run: my test CV came out as "AI-NativeFullStackEngineer". Some PDFs have no space characters at all, and pdfplumber guesses spaces from the gaps between letters. Its default (3 points) glues tight text together. I compared settings on the real file, picked `x_tolerance_ratio=0.15` (tolerance scales with font size), and wrote a test with a hand-built PDF that has no spaces. Checked it fails without the fix.
- The reload that didn't reload: arq's `--watch` restarts the worker loop but keeps the old code in memory, so my new worker kept running the stub. `watchfiles` restarts the whole process instead.
- Results on real files: a 1-page CV became 4 chunks, 116 to 400 tokens, all under the limit. Embedding took about a second. The model downloads once (67 MB, about 20 seconds).
- 69 tests now.
- The tests that ate my data: once I ran pytest inside Docker, my account kept vanishing and a document's chunks disappeared. `conftest.py` used `os.environ.setdefault`, which means "use the test database unless DATABASE_URL is already set". Inside the container it was set, to the dev database. So every test run wiped my dev data. Now the tests always add `_test` to the database name, and a new test fails if they ever run anywhere else. Lesson: `setdefault` is a polite suggestion, not a rule.
- 70 tests now.

## Documents in the app: the page

- New workspace pages live at `/w/<orgId>/...` with a sidebar. Only what exists today is in it (Documents). Search, Ask and Members arrive with their features; nav items that do nothing would be fake.
- The documents page is a Server Component that fetches on the server and streams in (◐ in the build). The filter tabs need clicks, so that one piece is a Client Component that gets the documents as a prop.
- `cache()` from React means the sidebar and the page can both ask for my workspaces and only one request goes to the API.
- Four API statuses, three that people care about: Ready, Reading (queued and processing look the same from outside) and Needs attention. One function, `statusGroup`, does the mapping so tabs, counts and badges can't disagree.
- A workspace you're not in shows "not found", never "forbidden". Same rule as the API.
- The bug that typechecked: my workspace rows showed up empty. `import { ChevronRight, Link } from "lucide-react"`. Lucide has a chain-link icon called `Link`, and auto-import grabbed it instead of Next's `Link`. An icon ignores its children, so the names vanished. TypeScript and lint were happy because an SVG accepts `href` too. The clue was React's hydration error: an `<svg>` where the server sent a `<span>`.

## Documents in the app: uploading and live status

- "Add documents" opens a slide-over panel. It's open when the URL has `?upload=1`, so any link can open it and Back closes it.
- The browser checks type and size before uploading, so a 40 MB file fails at once instead of after a minute. The API checks again, because anyone can skip the browser. Browser checks are for speed; server checks are the real protection.
- Progress bars need `XMLHttpRequest`. `fetch()` can't report how much of an upload has been sent.
- Some errors get a retry button and some don't. "Already in this workspace" will fail the same way forever. "Couldn't reach Citadel" might work next time.
- The 10 MB surprise: a 20 MB upload failed with "Something went wrong". The Next.js log said it only passes the first 10 MB of a request on to the API, then hangs up. One line in `next.config.ts` (`proxyClientMaxBodySize`) fixed it. Uploads go browser, then Next.js, then the API, and every hop has its own limits.
- Live status is plain polling: while anything says Reading, the page asks the server for fresh data every 3 seconds. It stops when nothing is Reading and pauses in hidden tabs. I watched it in a real browser: Reading turned into Ready within 5 seconds, no skeleton flashes, and zero requests once everything was done. Server-sent events or WebSockets would be fancier, but they're not worth it for a few documents.
- Feature 2 done. 71 API tests, 76 web tests.

## Retrieval: the plan

- Feature 3 is search: vector search for meaning, keyword search for exact words, then both combined. A reranker comes only if a scoreboard on real questions shows it helps.
- Two reader comments shaped this feature. Raza (post #1) pointed out that views skip RLS, which led to a test that no table or view can skip it. Divine (post #2) asked about automated checks on extracted text. I didn't have any yet, so text quality checks are on the list.

## Retrieval: the indexes

- An HNSW index for vectors (`vector_cosine_ops`) and a GIN index on a generated `search_vector` column for words. Postgres keeps the column up to date by itself.
- `EXPLAIN` showed a Seq Scan where I expected the index. The planner had no statistics on the new table yet. After `ANALYZE` it picked the index. The planner guesses from statistics, so a wrong guess usually means old or missing ones.

## Retrieval: vector and keyword search

- Vector search always returns the nearest chunks, even when nothing is relevant. "Nearest" is not the same as "good".
- My first keyword search used `websearch_to_tsquery`, which needs every word to match. A real question like "how long do refunds take" matched nothing, because no chunk had all of those words. I switched to matching any word and ranking by `ts_rank_cd`, so chunks with more of the words come first.

## Retrieval: hybrid search and the filtering trap

- Reciprocal Rank Fusion merges the two lists by rank, not by score. Vector scores and keyword scores are on different scales, so adding them would be meaningless. Each result remembers which search found it ("meaning" or "words").
- The filtering trap: HNSW finds the 40 nearest chunks first and filters after. If you filter to one small document, all 40 can belong to other documents, and you get zero results. pgvector 0.8's iterative scans keep searching until enough rows pass the filter. Turning that on is one `SET LOCAL`.
- Proving the trap in a test was harder than fixing it. The planner was too clever: it used the `document_id` index and skipped HNSW entirely. The test drops those indexes inside a transaction that gets rolled back.
- The test was flaky at first. HNSW is approximate, and my made-up vectors were too extreme for it. Gentler vectors and running it 15 times in a row made it stable. A test that passes 9 times out of 10 is a broken test.

## Retrieval: the search endpoint

- `POST /orgs/{id}/search`, not GET. A question can be private, and GET puts it in URLs, which end up in logs and browser history.
- The model loads on the first search, not at startup. Two searches arriving at once would both load it, so the loading uses a lock and checks twice (double-checked locking).

## Retrieval: the model as its own service

- Problem: the API and the worker each loaded their own copy of the embedding model. Same model, twice the memory, and twice the download.
- Fix: the model runs in its own container, Hugging Face's text-embeddings-inference (TEI). The API and the worker call it over HTTP. Nothing else changed, because everything already talked to a small `Embedder` interface.
- The client is where the production work is: one connection pool, a 30 second timeout, batches of 32, and retries only for errors that might pass (network errors, 429, 503) with waits of 0.5s then 1s. A 422 means bad input, so retrying it is pointless.
- Token counting stays local. The chunker counts tokens thousands of times per document, so only the tokenizer (under 1 MB) lives in the API and worker.
- Measured after: embeddings 326 MB, API 207 MB, worker 145 MB. The model now lives in one place.
- `tokenizers` released 1.0 while I was building this and removed methods I use. Pinned to `<1`.
- The health check bug: TEI's image has no curl, so the check used bash's `/dev/tcp`. Docker's `CMD-SHELL` runs `/bin/sh`, which in that image is dash, and dash has no `/dev/tcp`. The check failed every time, even with the model running. I had tested it in bash. Lesson: test a health check in the shell the container uses.
- A one-word slip broke the worker: replacing "the embedder lines" also removed the line that set up storage. No test starts the real worker, so only a real upload would have caught it.

## Retrieval: when the embeddings service is down

- Search falls back to keyword search alone and says `"degraded": true`. Worse results beat an error page. Only `EmbeddingServiceError` triggers it, so a real bug still fails loudly.
- Questions get a smaller budget than ingestion: 5 seconds and 2 attempts, against 30 seconds and 3. Falling back is pointless if it takes a minute and a half to decide.
- I stopped the container and searched. Answer in a couple of seconds, every result matched by words. The log showed the reason: `Name or service not known`, because a stopped container drops out of Docker's DNS.
- Keyword-only results showed the cost of matching any word. "Which projects used .NET?" found the two .NET chunks first, then six chunks that only matched "projects" or "used".
- The bug this found: the pipeline said `raise  # arq will try again`. I read arq's source and ran a tiny demo against Redis. An ordinary error runs once. Only `Retry` runs again. So since Feature 2, any brief failure left a document saying "Reading" forever. The worker now turns errors into `Retry` with a growing delay (15s, then 30s). On the last try the pipeline marks it failed.
- Tested for real: stopped the model, uploaded a file, watched the worker try three times and then show Needs attention.

## Retrieval: Try again

- The failed document said "Try uploading it again". That was a dead end: the same file is already there, and duplicates are refused.
- Now there's a Try again button and `POST /documents/{id}/retry`. Failures are often temporary now, so the fix is to read the same document again, not to make a copy.
- The check and the change happen in one `UPDATE ... WHERE status = 'failed'`. Two clicks at the same moment can't both queue a job, because only one update can match the row.
- Uploading a failed file again now says to use Try again instead.
- Found while testing: if Redis is down during an upload, the document is saved but its job is lost, so it says Reading forever. The fix is an outbox table. It's on the later list.

## Retrieval: checking text before it's embedded

- Divine asked on post #2 whether I check extracted text automatically. I didn't. Now every page is checked after extraction and before chunking.
- Bad text never crashes anything. It gets chunked, embedded and stored like good text, and it just can't be found. That silence is the reason to check.
- Garbled pages (`(cid:12)` codes, broken characters, mostly symbols) are skipped, so they can't add noise to search. If every page is garbled, the document fails with a reason and advice.
- Glued words are kept but flagged: "Words run together on page 1, so search may miss some of them." A document can now be Ready with a warning, in amber, not red.
- My first glued-words check missed the exact bug from post #2. A fully glued line is one giant "word", and I was counting words: 1 bad word out of 1. Counting letters in glued runs fixed it. There's now a test that rebuilds that bug with pdfplumber's old setting.
- Calibrated on real data: 0 false alarms on the 8 CV chunks from a real search. Links, emails, long real words and tables of numbers all pass.
- Tested in the app with two files: a glued one became Ready with a warning, a garbled one went to Needs attention.
- Small wrinkle: Try again shows on garbled files too, where retrying can't help. On the later list.
- Typecheck caught a test fixture missing the new field. Vitest doesn't check types, so the tests passed anyway. CI runs both for a reason.

## Retrieval: knowing which model made each vector

- Vectors from two models can't be compared, and nothing crashes if you mix them. So every document now records `embedding_model`.
- `python -m app.reembed` finds documents made by another model (or before we recorded it) and queues a job for each. The worker only redoes the vectors, not the reading or chunking, and swaps them in one transaction, so search never sees a half-done document.
- Ran it for real: 3 documents queued, done in about 3 seconds each, then a second run said "Queued 0". Safe to run any time.
- `IS DISTINCT FROM` instead of `!=`: in SQL, `NULL != 'x'` isn't true, it's unknown, so `!=` would have skipped exactly the old documents we wanted.

## Retrieval: the scoreboard

- A made-up company handbook (Larkspur Outdoor Co., 16 pages) and 32 questions, each labelled with the page that answers it. 10 exact terms, 13 paraphrases, 9 mixed. It runs through the real pipeline and the real model.
- Results: hybrid found the right page first 81% of the time, vector 72%, keyword 69%. Keyword was perfect on exact terms, vector won on paraphrases, hybrid kept the best of both.
- My first version of the scoring code missed nothing, but my first test document did: with only 16 chunks, "top 5" is a third of the handbook. hit@1 and MRR are the numbers to trust.
- "Does Larkspur help pay for my professional development?" beat every search. The page says "learning budget". A vocabulary gap, the kind query rewriting is for.

## Retrieval: the reranker I didn't ship

- Added bge-reranker-base as a second TEI container. It reads the question and each passage together, so it's sharper than embeddings.
- First run: it timed out. Search fell back to the merged order as designed, and the scoreboard refused to print a fake "rerank" row.
- Measured with a long timeout: first-place hits 81% → 88%, paraphrases 54% → 77%. But 4.1 seconds and 3.7 GB per search on CPU, about 70 times slower than hybrid.
- Decision: keep the code, switch it off (a Compose profile), try it again inside Ask. Measuring something and then saying no is a result too.

## Retrieval: the scoreboard wobbled

- Same handbook, same code: hybrid scored 81% one run and 78% the next.
- 21 of 32 questions had tied keyword scores in their top 6. We broke ties by chunk id, which is random, and the scoreboard reads the handbook again each run, so the ties reshuffled.
- Now ties break by position in the document. Two runs in a row gave identical numbers. Before comparing two settings, make sure one setting gives the same numbers twice.

## Retrieval: the search page

- A Search page with one box and a list of passages. The question stays in the page's state, never in the URL, because the API uses POST to keep questions out of logs and history.
- Every state has a screen: before searching, loading, results, no matches, failure, degraded ("these results only match your words"), and no ready documents.
- The sidebar now highlights the open page. That needed a tiny client component, because only the browser knows the current path.

## Retrieval: showing why a result matched

- Searching "Any employee from Cytomate?" returned the right CVs first, but the previews showed names and phone numbers, because chunks start at the top of the CV. The reason each result was there was hidden.
- Postgres `ts_headline` picks the words around each match. Its fragment mode ends at the match ("Error LK-404 means…"), cutting off the answer. Its other mode starts at the match and loses the lead-in. I use the second and add 8 words before it myself.
- Matches come back as `{text, match}` parts, not HTML, and React draws them in `<mark>`. Nothing in a document can turn into markup on the page.
- Padding on `<mark>` split "LK-404" into "LK -404". A same-colour ring looks the same and takes no space.
- The question I got next: "Muhammad's CV shouldn't be here, right?" It's there because search always fills its slots with the nearest passages. Now it shows no highlights and says "matched by meaning", so it reads as a weak match. A real cut-off has to be measured, and deciding "only Eesha and Abdul" is the answering step's job.
- Feature 3 done. 173 API tests, 98 web tests.

