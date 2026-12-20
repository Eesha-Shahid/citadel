"""Turns text into vectors with a free local model (no API key, no bill)."""

import asyncio
from typing import Protocol

from fastembed import TextEmbedding
from tokenizers import Tokenizer

from app.config import get_settings


class Embedder(Protocol):
    def count_tokens(self, text: str) -> int: ...
    def embed(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


class FastEmbedder:
    """BAAI/bge-small-en-v1.5 through fastembed. Downloads about 67 MB the first time."""

    def __init__(self) -> None:
        settings = get_settings()
        self.model = TextEmbedding(settings.embedding_model)
        # fastembed's tokenizer quietly cuts text at 512 tokens, which would make
        # every long text look short. Count with an uncut copy instead.
        self.counter = Tokenizer.from_str(self.model.model.tokenizer.to_str())
        self.counter.no_truncation()
        self.counter.no_padding()

    def count_tokens(self, text: str) -> int:
        return len(self.counter.encode(text, add_special_tokens=False).ids)

    def embed(self, texts: list[str]) -> list[list[float]]:
        # passage_embed, not query_embed: these are documents, not questions.
        return [vector.tolist() for vector in self.model.passage_embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        # Questions get embedded slightly differently from passages. This model
        # was trained with a short instruction in front of questions, and
        # query_embed adds it, so questions land near the passages that answer them.
        return next(iter(self.model.query_embed(text))).tolist()


# The API loads the model the first time someone searches, then keeps it.
# Loading takes a couple of seconds and about 300 MB of memory, so once is plenty.
_embedder: FastEmbedder | None = None
_loading = asyncio.Lock()


async def get_embedder() -> Embedder:
    global _embedder
    if _embedder is None:
        # Two searches arriving at once would otherwise both load the model.
        async with _loading:
            if _embedder is None:
                _embedder = await asyncio.to_thread(FastEmbedder)
    return _embedder
