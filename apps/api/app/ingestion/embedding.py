"""Turns text into vectors by calling the embeddings service.

The model runs in its own service (Hugging Face's text-embeddings-inference), so
it's loaded once and shared by the API and the worker, instead of each holding
its own 300 MB copy. Everything else talks to the small Embedder interface, so
nothing outside this file knows or cares where the vectors come from.
"""

import asyncio
import logging
import time
from collections.abc import Callable
from typing import Protocol

import httpx
from tokenizers import Tokenizer

from app.config import get_settings

log = logging.getLogger(__name__)

# This model was trained with this instruction in front of questions (not passages).
# It moves questions closer to the passages that answer them.
QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "

# Worth trying again: the service is overloaded (429) or not ready yet (503).
# Anything else (a 413 or 422) will fail the same way every time.
RETRYABLE_STATUS = {429, 502, 503, 504}


class Embedder(Protocol):
    model: str  # the model that makes the vectors, recorded on every document

    def count_tokens(self, text: str) -> int: ...
    def embed(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


class EmbeddingServiceError(Exception):
    """The embeddings service couldn't be reached, or refused the request."""


def load_tokenizer(model: str) -> Tokenizer:
    """Only the model's tokenizer (under 1 MB), for counting tokens locally.

    The chunker counts tokens thousands of times per document. Asking the service
    over the network each time would make ingestion crawl.
    """
    tokenizer = Tokenizer.from_pretrained(model)
    # Count the real length. A tokenizer set to cut at 512 would report 512 for
    # a 900-token text, and the chunker would believe it.
    tokenizer.no_truncation()
    tokenizer.no_padding()
    return tokenizer


class HttpEmbedder:
    def __init__(
        self,
        base_url: str,
        tokenizer: Tokenizer,
        *,
        model: str,
        batch_size: int = 32,
        timeout: float = 30.0,
        query_timeout: float = 5.0,
        attempts: int = 3,
        query_attempts: int = 2,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        # One client, reused for every call: it keeps connections open (a pool),
        # instead of opening a new one for each request.
        self.client = httpx.Client(base_url=base_url, timeout=timeout, transport=transport)
        self.tokenizer = tokenizer
        self.model = model
        self.timeout = timeout
        self.query_timeout = query_timeout
        self.batch_size = batch_size
        self.attempts = attempts
        self.query_attempts = query_attempts
        self.sleep = sleep  # swapped out in tests, so they don't really wait

    def count_tokens(self, text: str) -> int:
        return len(self.tokenizer.encode(text, add_special_tokens=False).ids)

    def embed(self, texts: list[str]) -> list[list[float]]:
        # A 300-page PDF can have a thousand chunks. Send them in batches.
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self.batch_size):
            batch = texts[start : start + self.batch_size]
            vectors.extend(self._embed(batch, attempts=self.attempts, timeout=self.timeout))
        return vectors

    def embed_query(self, text: str) -> list[float]:
        # Someone is waiting for this one. Fail fast, so search can fall back to
        # keywords in seconds instead of hanging for a minute and a half.
        inputs = [QUERY_INSTRUCTION + text]
        return self._embed(inputs, attempts=self.query_attempts, timeout=self.query_timeout)[0]

    def _embed(self, inputs: list[str], *, attempts: int, timeout: float) -> list[list[float]]:
        problem = "no attempts made"
        for attempt in range(1, attempts + 1):
            try:
                response = self.client.post(
                    "/embed",
                    # truncate: a safety net. The chunker keeps chunks well under the
                    # model's 512-token limit, but a long question shouldn't crash search.
                    json={"inputs": inputs, "normalize": True, "truncate": True},
                    timeout=timeout,
                )
            except httpx.TransportError as exc:  # couldn't connect, timed out, dropped
                problem = f"{type(exc).__name__}: {exc}"
            else:
                if response.status_code == 200:
                    return response.json()
                problem = f"HTTP {response.status_code}: {response.text[:200]}"
                if response.status_code not in RETRYABLE_STATUS:
                    break  # retrying won't change the answer

            if attempt < attempts:
                # Wait a little longer each time (0.5s, then 1s), so a struggling
                # service gets room to recover instead of a stampede.
                delay = 0.5 * 2 ** (attempt - 1)
                log.warning("Embeddings service: %s. Retrying in %.1fs.", problem, delay)
                self.sleep(delay)

        raise EmbeddingServiceError(f"Embeddings service failed: {problem}")


def make_embedder() -> HttpEmbedder:
    settings = get_settings()
    return HttpEmbedder(
        settings.embeddings_url,
        load_tokenizer(settings.embedding_model),
        model=settings.embedding_model,
        batch_size=settings.embedding_batch_size,
        timeout=settings.embedding_timeout_seconds,
        query_timeout=settings.embedding_query_timeout_seconds,
    )


# Created on first use, then shared. Downloading the tokenizer happens once.
_embedder: HttpEmbedder | None = None
_creating = asyncio.Lock()


async def get_embedder() -> Embedder:
    global _embedder
    if _embedder is None:
        # Two searches arriving at once would otherwise both create one.
        async with _creating:
            if _embedder is None:
                _embedder = await asyncio.to_thread(make_embedder)
    return _embedder
