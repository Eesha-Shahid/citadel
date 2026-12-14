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
