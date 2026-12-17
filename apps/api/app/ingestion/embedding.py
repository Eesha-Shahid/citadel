"""Turns text into vectors with a free local model (no API key, no bill)."""

from typing import Protocol

from fastembed import TextEmbedding
from tokenizers import Tokenizer

from app.config import get_settings


class Embedder(Protocol):
    def count_tokens(self, text: str) -> int: ...
    def embed(self, texts: list[str]) -> list[list[float]]: ...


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
