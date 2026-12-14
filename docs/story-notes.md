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
