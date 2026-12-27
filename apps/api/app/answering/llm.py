"""Talking to the language model that writes answers.

Answers stream: the model sends a few words at a time, and we pass each piece
on as it arrives, so people start reading after a second instead of waiting
for the whole answer. Everything else talks to the small LLM interface, so a
hosted provider can stand in for the local one without anything else changing.
"""

import asyncio
import json
import sys
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass
from functools import cache
from typing import Literal, Protocol

import httpx

from app.config import get_settings


@dataclass(frozen=True)
class Message:
    role: Literal["system", "user", "assistant"]
    content: str


class LLMError(Exception):
    """The model couldn't be reached, refused the request, or stopped mid-answer."""


class ModelNotReady(LLMError):
    """The model isn't downloaded yet (or the name is wrong)."""


class LLM(Protocol):
    model: str

    def stream(self, messages: list[Message]) -> AsyncIterator[str]:
        """The answer, a piece at a time."""
        ...


class OllamaLLM:
    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        timeout: float = 120.0,
        max_tokens: int = 600,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.model = model
        self.max_tokens = max_tokens
        # Async, unlike the embedder: an answer streams for many seconds, and a
        # thread held per waiting reader would run out fast.
        # The read timeout is the longest gap between two pieces, not a limit on
        # the whole answer: a slow CPU may take a minute, but never goes silent.
        self.client = httpx.AsyncClient(
            base_url=base_url,
            timeout=httpx.Timeout(timeout, connect=5.0),
            transport=transport,
        )

    async def stream(self, messages: list[Message]) -> AsyncIterator[str]:
        body = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": True,
            # Low temperature: answers should stick to the sources, not get creative.
            "options": {"num_predict": self.max_tokens, "temperature": 0.2},
        }
        # No retries: once the first words are out, the reader has seen them,
        # and a second try would write a different answer.
        try:
            async with self.client.stream("POST", "/api/chat", json=body) as response:
                if response.status_code != 200:
                    detail = (await response.aread()).decode(errors="replace")[:200]
                    if response.status_code == 404 and "not found" in detail:
                        raise ModelNotReady(f"Model {self.model} isn't available: {detail}")
                    raise LLMError(f"Model failed: HTTP {response.status_code}: {detail}")

                # One JSON object per line: a piece of the answer each, then one
                # that says it's done.
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    piece = json.loads(line)
                    if "error" in piece:
                        raise LLMError(f"Model failed mid-answer: {piece['error']}")
                    text = piece.get("message", {}).get("content", "")
                    if text:
                        yield text
                    if piece.get("done"):
                        return
        except httpx.TransportError as exc:  # couldn't connect, timed out, dropped
            raise LLMError(f"Model failed: {type(exc).__name__}: {exc}") from exc

        # The connection closed without a "done": the answer was cut off.
        raise LLMError("Model failed: the answer stopped before it was finished")


@cache
def get_llm() -> LLM:
    """The configured model, made once and shared."""
    settings = get_settings()
    if settings.llm_provider == "ollama":
        return OllamaLLM(
            settings.llm_url,
            settings.llm_model,
            timeout=settings.llm_timeout_seconds,
            max_tokens=settings.llm_max_tokens,
        )
    raise ValueError(f"Unknown LLM provider: {settings.llm_provider!r}")


async def _try(prompt: str) -> None:
    """Stream one reply to the terminal, and say how fast it was."""
    llm = get_llm()
    started = time.perf_counter()
    first = None
    pieces = 0
    async for text in llm.stream([Message("user", prompt)]):
        first = first or time.perf_counter()
        pieces += 1
        print(text, end="", flush=True)
    done = time.perf_counter()
    if first is None:
        print("(no answer)")
        return
    rate = pieces / max(done - first, 0.001)
    print(
        f"\n\n{llm.model}: first words after {first - started:.1f}s,"
        f" {pieces} pieces in {done - started:.1f}s ({rate:.1f} a second)"
    )


if __name__ == "__main__":
    # docker compose exec api uv run python -m app.answering.llm "Say hello in five words"
    asyncio.run(_try(" ".join(sys.argv[1:]) or "Say hello in five words."))
