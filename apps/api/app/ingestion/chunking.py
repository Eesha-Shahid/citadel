"""Split pages of text into overlapping chunks that fit the embedding model."""

import re
from collections.abc import Callable
from dataclasses import dataclass

from app.ingestion.extract import Page

# The model reads at most 512 tokens. Staying well under leaves room for the
# special tokens it adds, and smaller chunks make search results more precise.
MAX_TOKENS = 400
# Each chunk repeats the end of the one before, so an idea cut at a boundary
# still appears whole somewhere.
OVERLAP_TOKENS = 60

TokenCounter = Callable[[str], int]


@dataclass
class ChunkDraft:
    position: int  # order in the whole document, from 0
    page: int
    text: str
    token_count: int


def split_into_pieces(text: str) -> list[str]:
    """Break text into sentences, never across a paragraph break."""
    pieces = []
    for paragraph in text.split("\n\n"):
        # Inside a paragraph, line breaks are just where the PDF wrapped the line.
        paragraph = " ".join(paragraph.split())
        pieces.extend(s for s in re.split(r"(?<=[.!?])\s+", paragraph) if s)
    return pieces


def split_long_piece(piece: str, count_tokens: TokenCounter, max_tokens: int) -> list[str]:
    """A single 'sentence' longer than a whole chunk (a table, a list) is cut by words."""
    parts: list[str] = []
    words: list[str] = []
    for word in piece.split():
        if words and count_tokens(" ".join([*words, word])) > max_tokens:
            parts.append(" ".join(words))
            words = []
        words.append(word)
    if words:
        parts.append(" ".join(words))
    return parts


def chunk_pages(
    pages: list[Page],
    count_tokens: TokenCounter,
    max_tokens: int = MAX_TOKENS,
    overlap_tokens: int = OVERLAP_TOKENS,
) -> list[ChunkDraft]:
    chunks: list[ChunkDraft] = []

    def emit(pieces: list[str], page: int) -> None:
        text = " ".join(pieces)
        chunks.append(ChunkDraft(len(chunks), page, text, count_tokens(text)))

    # Chunks never cross a page, so every chunk can cite exactly one page.
    for page in pages:
        pieces: list[str] = []
        for piece in split_into_pieces(page.text):
            if count_tokens(piece) > max_tokens:
                pieces.extend(split_long_piece(piece, count_tokens, max_tokens))
            else:
                pieces.append(piece)

        current: list[str] = []
        for piece in pieces:
            if current and count_tokens(" ".join([*current, piece])) > max_tokens:
                emit(current, page.number)
                # Start the next chunk with the last few sentences of this one.
                tail: list[str] = []
                for previous in reversed(current):
                    if count_tokens(" ".join([previous, *tail])) > overlap_tokens:
                        break
                    tail.insert(0, previous)
                current = tail
                # The overlap must never push a chunk over the limit.
                while current and count_tokens(" ".join([*current, piece])) > max_tokens:
                    current.pop(0)
            current.append(piece)
        if current:
            emit(current, page.number)

    return chunks
