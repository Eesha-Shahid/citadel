"""The reranker client, and how hybrid search uses it."""

import json

import httpx
import pytest

from app.config import get_settings
from app.db import SessionLocal
from app.retrieval.hybrid import RERANK_CANDIDATES, hybrid_search
from app.retrieval.rerank import HttpReranker, RerankerError, make_reranker
from app.rls import set_current_org
from tests.test_hybrid import QuestionEmbedder
from tests.test_rls import create_org
from tests.test_search import REFUNDS, handbook


def reranker_replying(reply) -> tuple[HttpReranker, list[dict]]:
    sent: list[dict] = []

    def service(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        if isinstance(reply, Exception):
            raise reply
        if isinstance(reply, int):
            return httpx.Response(reply, json={"error": "nope"})
        return httpx.Response(200, json=reply)

    return HttpReranker("http://reranker", transport=httpx.MockTransport(service)), sent


def test_scores_come_back_in_the_order_the_texts_were_sent():
    # The service answers best first. We want one score per text, in our order.
    client, sent = reranker_replying(
        [{"index": 2, "score": 0.9}, {"index": 0, "score": 0.4}, {"index": 1, "score": 0.1}]
    )

    scores = client.rerank("refunds?", ["a", "b", "c"])

    assert scores == [0.4, 0.1, 0.9]
    assert sent == [{"query": "refunds?", "texts": ["a", "b", "c"], "truncate": True}]


@pytest.mark.parametrize("reply", [503, httpx.ConnectError("refused")], ids=["503", "down"])
def test_failures_raise_one_clear_error(reply):
    client, sent = reranker_replying(reply)

    with pytest.raises(RerankerError):
        client.rerank("refunds?", ["a"])
    assert len(sent) == 1  # one try only: search can do without it


def test_no_url_means_no_reranker(monkeypatch):
    monkeypatch.setattr(get_settings(), "reranker_url", None)
    assert make_reranker() is None


def test_a_url_means_a_reranker(monkeypatch):
    monkeypatch.setattr(get_settings(), "reranker_url", "http://reranker")
    assert isinstance(make_reranker(), HttpReranker)


class WordReranker:
    """Scores a passage 1 if it contains a word, else 0. Records what it was shown."""

    def __init__(self, word: str, fail: bool = False) -> None:
        self.word = word
        self.fail = fail
        self.shown: list[str] = []

    def rerank(self, query: str, texts: list[str]) -> list[float]:
        self.shown = texts
        if self.fail:
            raise RerankerError("Reranker failed: ConnectError")
        return [1.0 if self.word in text else 0.0 for text in texts]


async def search(org_id, reranker):
    async with SessionLocal() as session:
        await set_current_org(session, org_id)
        # Every question "means" refunds, so without reranking refunds comes first.
        return await hybrid_search(
            session, org_id, "refunds", QuestionEmbedder(REFUNDS), reranker=reranker
        )


async def test_the_reranker_decides_the_final_order(admin_engine):
    acme = await create_org(admin_engine, "acme")
    await handbook(admin_engine, acme)

    outcome = await search(acme, WordReranker("Badge"))

    assert outcome.reranked
    assert outcome.hits[0].text == "Badge SKU-4471 opens the server room."


async def test_a_failing_reranker_keeps_the_merged_order(admin_engine):
    acme = await create_org(admin_engine, "acme")
    await handbook(admin_engine, acme)

    outcome = await search(acme, WordReranker("Badge", fail=True))

    assert not outcome.reranked
    assert outcome.hits[0].text == "Refunds take fourteen days."


async def test_only_the_best_candidates_are_reranked(admin_engine):
    acme = await create_org(admin_engine, "acme")
    await handbook(admin_engine, acme)
    reranker = WordReranker("Badge")

    await search(acme, reranker)

    assert 0 < len(reranker.shown) <= RERANK_CANDIDATES
