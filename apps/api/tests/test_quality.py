"""Text quality checks: catching extracted text that would embed badly."""

import io

import pdfplumber
import pytest

from app.ingestion.extract import Page
from app.ingestion.quality import check_page, check_pages, describe_pages
from tests.test_extract import make_pdf_without_spaces

CLEAN = "Refunds take fourteen days. Shipping is free over $50 for orders in the EU."


def quality(text: str):
    return check_page(Page(1, text))


def test_clean_text_passes():
    result = quality(CLEAN)
    assert not result.unreadable
    assert not result.glued


def test_the_real_bug_from_post_two_is_caught():
    """Spaces lost between words, exactly how pdfplumber's default read our CV."""
    words = "Full Stack Engineer with experience building scalable web apps".split()
    with pdfplumber.open(io.BytesIO(make_pdf_without_spaces(words))) as pdf:
        glued_text = pdf.pages[0].extract_text()  # the old default tolerance

    assert "FullStackEngineer" in glued_text
    assert quality(glued_text).glued


def test_one_long_real_word_is_fine():
    text = CLEAN * 10 + " Pneumonoultramicroscopicsilicovolcanoconiosis is a real word."
    assert not quality(text).glued


def test_long_links_and_emails_are_not_glued_words():
    text = "Read https://acme.com/refund-policy-for-international-customers-and-partners"
    text += " or write to internationalcustomersupportteam@acme.com"
    assert not quality(text).glued


@pytest.mark.parametrize(
    "garbled",
    [
        "(cid:12)(cid:45)(cid:3) (cid:9)(cid:22) Refund (cid:4)(cid:5) policy (cid:7)",
        "Refunds \ufffd\ufffd take \ufffd days \ufffd\ufffd\ufffd",
        "■■■ ▲▲▲ ●●● ◆◆ ■■ Refunds ▲▲▲▲ ●●",
    ],
    ids=["cid-codes", "replacement-chars", "mostly-symbols"],
)
def test_garbled_text_is_unreadable(garbled):
    assert quality(garbled).unreadable


def test_a_table_of_numbers_is_fine():
    assert not quality("Q1 $1,200.00 15% Q2 $1,450.50 18% Q3 $990.00 -3%").unreadable


def test_the_report_names_the_pages():
    report = check_pages(
        [Page(1, CLEAN), Page(2, "(cid:1)(cid:2) (cid:3)"), Page(3, "Words" + "x" * 40)]
    )

    assert report.unreadable_pages == [2]
    assert report.glued_pages == [3]
    assert not report.all_unreadable
    assert report.warning() == (
        "Skipped page 2: the text came out garbled, often because of an unusual font."
        " Words run together on page 3, so search may miss some of them."
    )


def test_clean_documents_have_no_warning():
    assert check_pages([Page(1, CLEAN)]).warning() is None


@pytest.mark.parametrize(
    ("numbers", "text"),
    [
        ([3], "page 3"),
        ([3, 7], "pages 3 and 7"),
        ([2, 4, 9], "pages 2, 4 and 9"),
        (list(range(1, 13)), "12 pages"),
    ],
)
def test_page_lists_read_naturally(numbers, text):
    assert describe_pages(numbers) == text
