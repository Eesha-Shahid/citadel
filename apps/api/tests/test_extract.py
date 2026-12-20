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


def test_words_get_their_spaces_back_when_the_pdf_has_none():
    data = make_pdf_without_spaces(["Refunds", "take", "fourteen", "days."])

    pages = extract_pages(data, PDF)

    assert pages[0].text == "Refunds take fourteen days."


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


def make_pdf_without_spaces(words: list[str]) -> bytes:
    """A PDF that separates words by nudging them apart, with no space characters.

    Design tools often write PDFs like this. fpdf can't, so we build it by hand.
    """
    content = "BT /F1 10 Tf 72 700 Td [" + " -250 ".join(f"({w})" for w in words) + "] TJ ET"
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792]"
        " /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        f"<< /Length {len(content)} >>\nstream\n{content}\nendstream",
    ]
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for number, obj in enumerate(objects, start=1):
        offsets.append(out.tell())
        out.write(f"{number} 0 obj\n{obj}\nendobj\n".encode())
    xref = out.tell()
    out.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets:
        out.write(f"{offset:010d} 00000 n \n".encode())
    out.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    )
    return out.getvalue()
