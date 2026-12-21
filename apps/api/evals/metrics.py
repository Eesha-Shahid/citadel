"""Scoring search results against questions whose answers we know.

For each question we only care about one thing: how far down the results is
the first passage from the page that answers it? Everything else follows.
"""

from dataclasses import dataclass


def first_hit(pages: list[int], expected_page: int) -> int | None:
    """The position (1 = top) of the first result from the right page, or None."""
    for position, page in enumerate(pages, start=1):
        if page == expected_page:
            return position
    return None


@dataclass(frozen=True)
class Score:
    questions: int
    hit_at_1: float  # share of questions answered by the very first result
    hit_at_5: float  # share answered somewhere in the top 5
    mrr: float  # mean reciprocal rank: 1st = 1, 2nd = 0.5, 3rd = 0.33, missed = 0


def score(positions: list[int | None]) -> Score:
    """Turn first-hit positions (one per question) into a score."""
    n = len(positions)
    if n == 0:
        return Score(0, 0.0, 0.0, 0.0)
    found = [p for p in positions if p is not None]
    return Score(
        questions=n,
        hit_at_1=sum(1 for p in found if p == 1) / n,
        hit_at_5=sum(1 for p in found if p <= 5) / n,
        mrr=sum(1 / p for p in found) / n,
    )
