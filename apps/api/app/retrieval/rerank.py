"""Reordering the top search results with a cross-encoder (a "reranker").

An embedding model reads the question and each passage separately, then
compares two summaries. A reranker reads the question and a passage together,
word against word, and scores how well that passage answers that question.
It's sharper but much slower, so it only reorders the few best candidates.

It's an extra, not a must. If it's down or slow, search keeps the order it
already had, so the reranker gets one try and a short timeout, no retries.
"""

from typing import Protocol

import httpx

from app.config import get_settings


class RerankerError(Exception):
    """The reranker couldn't be reached, or refused the request."""


class Reranker(Protocol):
    def rerank(self, query: str, texts: list[str]) -> list[float]:
        """One score per text, in the same order as the texts. Higher is better."""
        ...


class HttpReranker:
    def __init__(
        self,
        base_url: str,
        *,
        timeout: float = 5.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.client = httpx.Client(base_url=base_url, timeout=timeout, transport=transport)

    def rerank(self, query: str, texts: list[str]) -> list[float]:
        try:
            response = self.client.post(
                "/rerank", json={"query": query, "texts": texts, "truncate": True}
            )
        except httpx.TransportError as exc:
            raise RerankerError(f"Reranker failed: {type(exc).__name__}: {exc}") from exc
        if response.status_code != 200:
            raise RerankerError(
                f"Reranker failed: HTTP {response.status_code}: {response.text[:200]}"
            )

        # The service sends the best first, as {index, score}. Put the scores
        # back in the order of the texts we sent, so callers can zip them.
        scores = [0.0] * len(texts)
        for rank in response.json():
            scores[rank["index"]] = rank["score"]
        return scores


def make_reranker() -> HttpReranker | None:
    settings = get_settings()
    if settings.reranker_url is None:
        return None
    return HttpReranker(settings.reranker_url, timeout=settings.reranker_timeout_seconds)
