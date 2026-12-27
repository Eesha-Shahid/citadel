"""The language model client, against a fake Ollama that can misbehave on purpose."""

import json

import httpx
import pytest

from app.answering.llm import LLMError, Message, ModelNotReady, OllamaLLM, get_llm
from app.config import get_settings

QUESTION = [Message("system", "Answer briefly."), Message("user", "How long do refunds take?")]


def ollama(*lines, status: int = 200, sent: list | None = None, fail: Exception | None = None):
    """A fake Ollama. Answers with these lines, one JSON object each, like the real one."""

    async def handle(request: httpx.Request) -> httpx.Response:
        if sent is not None:
            sent.append(json.loads(request.content))
        if fail:
            raise fail
        if status != 200:
            return httpx.Response(status, json={"error": lines[0]})
        body = "".join(json.dumps(line) + "\n" for line in lines)
        return httpx.Response(200, content=body.encode())

    return OllamaLLM(
        "http://llm", "qwen2.5:3b", max_tokens=300, transport=httpx.MockTransport(handle)
    )


def piece(text: str) -> dict:
    return {"message": {"role": "assistant", "content": text}, "done": False}


DONE = {"message": {"role": "assistant", "content": ""}, "done": True, "done_reason": "stop"}


async def answer(llm: OllamaLLM) -> list[str]:
    return [text async for text in llm.stream(QUESTION)]


async def test_the_answer_arrives_in_pieces_in_order():
    llm = ollama(piece("Refunds"), piece(" take"), piece(" 14 days."), DONE)

    assert await answer(llm) == ["Refunds", " take", " 14 days."]


async def test_it_asks_for_a_stream_of_this_model_with_a_length_limit():
    sent: list = []
    llm = ollama(piece("Hi"), DONE, sent=sent)

    await answer(llm)

    assert sent[0]["model"] == "qwen2.5:3b"
    assert sent[0]["stream"] is True
    assert sent[0]["options"]["num_predict"] == 300
    assert sent[0]["messages"] == [
        {"role": "system", "content": "Answer briefly."},
        {"role": "user", "content": "How long do refunds take?"},
    ]


async def test_a_model_that_isnt_downloaded_yet_says_so():
    llm = ollama('model "qwen2.5:3b" not found, try pulling it first', status=404)

    with pytest.raises(ModelNotReady):
        await answer(llm)


async def test_a_server_error_fails_clearly():
    llm = ollama("out of memory", status=500)

    with pytest.raises(LLMError, match="HTTP 500"):
        await answer(llm)


async def test_an_error_halfway_keeps_what_was_already_sent():
    llm = ollama(piece("Refunds"), {"error": "runner crashed"})
    received: list[str] = []

    with pytest.raises(LLMError, match="runner crashed"):
        async for text in llm.stream(QUESTION):
            received.append(text)
    assert received == ["Refunds"]  # the reader already saw this: no pretending otherwise


async def test_an_answer_cut_off_without_done_is_an_error():
    llm = ollama(piece("Refunds take"))

    with pytest.raises(LLMError, match="stopped before"):
        await answer(llm)


async def test_an_unreachable_model_fails_clearly():
    llm = ollama(fail=httpx.ConnectError("refused"))

    with pytest.raises(LLMError, match="ConnectError"):
        await answer(llm)


def test_the_timeout_is_per_piece_not_per_answer():
    llm = OllamaLLM("http://llm", "m", timeout=120.0)

    # Reading: up to 120s between two pieces. Connecting: give up after 5s.
    assert llm.client.timeout.read == 120.0
    assert llm.client.timeout.connect == 5.0


def test_an_unknown_provider_is_refused(monkeypatch):
    monkeypatch.setattr(get_settings(), "llm_provider", "carrier-pigeon")
    get_llm.cache_clear()
    try:
        with pytest.raises(ValueError, match="carrier-pigeon"):
            get_llm()
    finally:
        get_llm.cache_clear()
