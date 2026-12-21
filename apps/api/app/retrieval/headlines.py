"""Snippets that show why a passage matched: the words around each match, marked.

A 400-token passage usually starts with something unrelated, like a name and
contact details on a CV. Showing its first lines hides the reason it's a result.
Postgres' ts_headline picks the fragments around the matching words instead.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Chunk
from app.retrieval.search import Hit, any_word_query

# Postgres wraps each match in these. They're control characters, which never
# appear in extracted text, so they can't be confused with the document's own.
# We split on them ourselves, so no HTML ever goes to the browser.
MATCH_START = "\x02"
MATCH_END = "\x03"
# One stretch of text that starts at the first match and runs on after it, so
# "Error LK-404 means..." reaches the answer instead of stopping at the match.
# (Fragment mode, MaxFragments > 0, does the opposite: it ends at the matches.)
OPTIONS = f"StartSel={MATCH_START}, StopSel={MATCH_END}, MaxWords=35, MinWords=25, MaxFragments=0"
# Postgres starts the snippet right at the first match. A few words before it
# make it read like a sentence: "...we need a note" rather than "need a note".
LEAD_WORDS = 8
ELLIPSIS = "…"


@dataclass(frozen=True)
class Part:
    text: str
    match: bool  # one of the question's words


def split_marks(headline: str) -> list[Part]:
    """'a \\x02b\\x03 c' becomes [a ], [b, match], [ c]."""
    parts: list[Part] = []
    for i, piece in enumerate(headline.split(MATCH_START)):
        if i == 0:
            if piece:
                parts.append(Part(piece, False))
            continue
        matched, _, rest = piece.partition(MATCH_END)
        if matched:
            parts.append(Part(matched, True))
        if rest:
            parts.append(Part(rest, False))
    return parts


def _find(words: list[str], run: list[str]) -> int | None:
    """Where a run of words starts inside a longer list of words, or None."""
    for start in range(len(words) - len(run) + 1):
        if words[start : start + len(run)] == run:
            return start
    return None


def with_context(parts: list[Part], full_text: str) -> list[Part]:
    """Add a few words before the snippet, and '…' wherever text was left out."""
    if not parts:
        return parts
    words = full_text.split()
    # Compare word by word: Postgres doesn't keep the passage's line breaks.
    snippet = "".join(p.text for p in parts).split()
    start = _find(words, snippet[:6])

    if start:  # found, and not at the very beginning
        lead = words[max(0, start - LEAD_WORDS) : start]
        parts = [Part(" ".join(lead) + " ", False), *parts]
        start -= len(lead)
    if start != 0:
        parts = [Part(ELLIPSIS + " ", False), *parts]
    if words[-len(snippet[-6:]) :] != snippet[-6:]:
        parts = [*parts, Part(" " + ELLIPSIS, False)]
    return parts


async def headlines(
    session: AsyncSession, query: str, hits: list[Hit]
) -> dict[uuid.UUID, list[Part]]:
    """A marked snippet for each hit, by chunk id."""
    if not hits:
        return {}
    terms = await any_word_query(session, query)
    if terms is None:
        # Only filler words, so nothing to mark: show how each passage starts.
        return {
            hit.chunk_id: with_context([Part(" ".join(hit.text.split()[:30]), False)], hit.text)
            for hit in hits
        }

    rows = await session.execute(
        select(Chunk.id, func.ts_headline("english", Chunk.text, terms, OPTIONS)).where(
            Chunk.id.in_([hit.chunk_id for hit in hits])
        )
    )
    marked = {chunk_id: headline for chunk_id, headline in rows}
    return {hit.chunk_id: with_context(split_marks(marked[hit.chunk_id]), hit.text) for hit in hits}
