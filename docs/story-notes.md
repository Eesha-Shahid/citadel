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
