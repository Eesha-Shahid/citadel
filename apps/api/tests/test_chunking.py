from app.ingestion.chunking import chunk_pages, split_into_pieces
from app.ingestion.extract import Page


def words(text: str) -> int:
    """Stands in for the real tokenizer: one word, one token."""
    return len(text.split())


def sentences(n: int, start: int = 0) -> str:
    return " ".join(f"Sentence number {i} is here." for i in range(start, start + n))


def test_short_page_is_one_chunk():
    chunks = chunk_pages([Page(3, "Refunds take 14 days.")], words, max_tokens=50)

    assert len(chunks) == 1
    assert (chunks[0].position, chunks[0].page, chunks[0].text) == (0, 3, "Refunds take 14 days.")
    assert chunks[0].token_count == 4


def test_no_chunk_is_over_the_limit():
    chunks = chunk_pages([Page(1, sentences(100))], words, max_tokens=50, overlap_tokens=10)

    assert len(chunks) > 1
    assert all(c.token_count <= 50 for c in chunks)


def test_chunks_overlap():
    chunks = chunk_pages([Page(1, sentences(30))], words, max_tokens=50, overlap_tokens=10)

    # The next chunk opens with the last few sentences of the one before.
    first_sentence_of_second = chunks[1].text.split(". ")[0] + "."
    assert first_sentence_of_second in chunks[0].text
    assert chunks[0].text.endswith("Sentence number 9 is here.")
    assert chunks[1].text.startswith("Sentence number 8 is here. Sentence number 9 is here.")


def test_no_sentence_is_lost():
    text = sentences(40)
    chunks = chunk_pages([Page(1, text)], words, max_tokens=50, overlap_tokens=10)

    joined = " ".join(c.text for c in chunks)
    for i in range(40):
        assert f"Sentence number {i} is here." in joined


def test_chunks_never_cross_pages():
    pages = [Page(1, sentences(20)), Page(2, sentences(20, start=20))]

    chunks = chunk_pages(pages, words, max_tokens=50, overlap_tokens=10)

    assert [c.position for c in chunks] == list(range(len(chunks)))
    for chunk in chunks:
        numbers = [int(w) for w in chunk.text.replace(".", "").split() if w.isdigit()]
        expected_page = 1 if max(numbers) < 20 else 2
        assert chunk.page == expected_page
        assert all((n < 20) == (expected_page == 1) for n in numbers)


def test_one_giant_sentence_is_cut_by_words():
    giant = " ".join(["word"] * 130)  # no full stops at all, like a big table

    chunks = chunk_pages([Page(1, giant)], words, max_tokens=50, overlap_tokens=10)

    assert all(c.token_count <= 50 for c in chunks)
    assert sum(c.text.count("word") for c in chunks) >= 130


def test_pieces_follow_sentences_and_paragraphs():
    text = "First line\nwraps here. Second sentence!\n\nNew paragraph? Yes."

    assert split_into_pieces(text) == [
        "First line wraps here.",
        "Second sentence!",
        "New paragraph?",
        "Yes.",
    ]
