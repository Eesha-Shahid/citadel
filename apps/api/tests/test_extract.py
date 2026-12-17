import io

import pytest
from docx import Document as WordDocument
from fpdf import FPDF

from app.ingestion.extract import ExtractionError, clean_text, extract_pages

PDF = "application/pdf"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def make_pdf(*pages: str) -> bytes:
    pdf = FPDF()
    pdf.set_font("Helvetica", size=12)
    for text in pages:
        pdf.add_page()
        if text:
            pdf.multi_cell(0, 8, text)
    return bytes(pdf.output())


def make_docx(paragraphs: list[str], table: list[list[str]] | None = None) -> bytes:
    doc = WordDocument()
    for paragraph in paragraphs:
        doc.add_paragraph(paragraph)
    if table:
        t = doc.add_table(rows=len(table), cols=len(table[0]))
        for r, row in enumerate(table):
            for c, value in enumerate(row):
                t.cell(r, c).text = value
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def test_pdf_keeps_page_numbers():
    data = make_pdf("Refunds take 14 days.", "Shipping is free over $50.")

    pages = extract_pages(data, PDF)

    assert [p.number for p in pages] == [1, 2]
    assert "Refunds take 14 days." in pages[0].text
    assert "Shipping is free" in pages[1].text


def test_empty_pages_are_skipped_but_numbers_stay_true():
    data = make_pdf("Cover page.", "", "The real content.")

    pages = extract_pages(data, PDF)

    assert [p.number for p in pages] == [1, 3]


def test_pdf_with_no_text_is_an_error():
    # A blank PDF looks just like a scanned one: pages, but no text.
    with pytest.raises(ExtractionError, match="No text found"):
        extract_pages(make_pdf("", ""), PDF)


def test_damaged_pdf_is_an_error():
    with pytest.raises(ExtractionError, match="couldn't be opened"):
        extract_pages(b"%PDF-1.7 and then garbage", PDF)


def test_word_file_includes_paragraphs_and_tables():
    data = make_docx(
        ["Refund policy", "Refunds take 14 days."],
        table=[["Plan", "Price"], ["Pro", "$20"]],
    )

    pages = extract_pages(data, DOCX)

    assert len(pages) == 1
    assert "Refunds take 14 days." in pages[0].text
    assert "Pro | $20" in pages[0].text


def test_text_file_is_one_page():
    pages = extract_pages(b"# Handbook\n\nBe kind.", "text/markdown")

    assert [(p.number, p.text) for p in pages] == [(1, "# Handbook\n\nBe kind.")]


def test_clean_text_fixes_common_pdf_mess():
    messy = "Items are refund-\nable   within\t\t14 days.\n\n\n\nShipping   is free."

    assert clean_text(messy) == "Items are refundable within 14 days.\n\nShipping is free."
