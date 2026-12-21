"""The embeddings client, against a fake service that can misbehave on purpose."""

import json

import httpx
import pytest
from tokenizers import Tokenizer
from tokenizers.models import WordLevel
from tokenizers.pre_tokenizers import Whitespace

from app.ingestion.embedding import QUERY_INSTRUCTION, EmbeddingServiceError, HttpEmbedder


def word_tokenizer() -> Tokenizer:
    """A tiny tokenizer: every word is one token. Enough to test counting."""
    tokenizer = Tokenizer(WordLevel({"[UNK]": 0}, unk_token="[UNK]"))
    tokenizer.pre_tokenizer = Whitespace()
    return tokenizer


class FakeService:
    """Plays the embeddings service. Answers each request with the next reply in line."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.requests: list[dict] = []
        self.timeouts: list[float] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        self.requests.append(body)
        self.timeouts.append(request.extensions["timeout"]["read"])
        reply = self.replies.pop(0) if self.replies else 200
        if isinstance(reply, Exception):
            raise reply
        if reply == 200:
            # One small vector per input, numbered so we can check the order.
            return httpx.Response(
                200,
                json=[[float(len(self.requests)), float(i)] for i in range(len(body["inputs"]))],
            )
        return httpx.Response(reply, json={"error": "nope", "error_type": "Overloaded"})


def embedder(service: FakeService, **kwargs) -> tuple[HttpEmbedder, list[float]]:
    waits: list[float] = []
    client = HttpEmbedder(
        "http://embeddings",
        word_tokenizer(),
        model="test-model",
        transport=httpx.MockTransport(service),
        sleep=waits.append,  # record the waits instead of really waiting
        **kwargs,
    )
    return client, waits


def test_passages_are_sent_in_batches_and_come_back_in_order():
    service = FakeService()
    client, _ = embedder(service, batch_size=2)

    vectors = client.embed(["a", "b", "c", "d", "e"])

    assert [len(r["inputs"]) for r in service.requests] == [2, 2, 1]
    # 1st request's two vectors, then the 2nd's, then the 3rd's.
    assert vectors == [[1, 0], [1, 1], [2, 0], [2, 1], [3, 0]]


def test_every_request_normalizes_and_truncates():
    service = FakeService()
    client, _ = embedder(service)

    client.embed(["a"])

    assert service.requests[0] == {"inputs": ["a"], "normalize": True, "truncate": True}


def test_questions_get_the_model_instruction_and_passages_do_not():
    service = FakeService()
    client, _ = embedder(service)

    client.embed_query("How long do refunds take?")
    client.embed(["Refunds take 14 days."])

    assert service.requests[0]["inputs"] == [QUERY_INSTRUCTION + "How long do refunds take?"]
    assert service.requests[1]["inputs"] == ["Refunds take 14 days."]


def test_an_overloaded_service_is_retried_with_growing_waits():
    service = FakeService(429, 503, 200)
    client, waits = embedder(service)

    assert client.embed(["a"]) == [[3, 0]]
    assert waits == [0.5, 1.0]


def test_network_failures_are_retried():
    service = FakeService(httpx.ConnectError("refused"), httpx.ReadTimeout("slow"), 200)
    client, _ = embedder(service)

    assert client.embed(["a"]) == [[3, 0]]


def test_it_gives_up_after_the_last_attempt():
    service = FakeService(503, 503, 503)
    client, waits = embedder(service)

    with pytest.raises(EmbeddingServiceError, match="HTTP 503"):
        client.embed(["a"])
    assert len(service.requests) == 3
    assert waits == [0.5, 1.0]  # no pointless wait after the final attempt


def test_errors_that_will_not_change_are_not_retried():
    service = FakeService(422)
    client, waits = embedder(service)

    with pytest.raises(EmbeddingServiceError, match="HTTP 422"):
        client.embed(["a"])
    assert len(service.requests) == 1
    assert waits == []


def test_tokens_are_counted_locally_without_the_network():
    service = FakeService()
    client, _ = embedder(service)

    assert client.count_tokens("refunds take fourteen days") == 4
    assert service.requests == []


def test_questions_get_a_shorter_budget_than_ingestion():
    service = FakeService()
    client, _ = embedder(service, timeout=30.0, query_timeout=5.0)

    client.embed(["a passage"])
    client.embed_query("a question")

    assert service.timeouts == [30.0, 5.0]


def test_questions_give_up_sooner_so_search_can_fall_back():
    service = FakeService(503, 503, 200)
    client, waits = embedder(service)

    with pytest.raises(EmbeddingServiceError):
        client.embed_query("a question")
    assert len(service.requests) == 2  # ingestion would have tried a third time
    assert waits == [0.5]
