"""Pull the text out of a file, page by page."""

import io
import re
from dataclasses import dataclass

import pdfplumber
from docx import Document as WordDocument


@dataclass
class Page:
    number: int  # starts at 1, like the page numbers people see
    text: str


class ExtractionError(Exception):
    """We couldn't get usable text out of the file. The message is shown to the user."""


def extract_pages(data: bytes, content_type: str) -> list[Page]:
    if content_type == "application/pdf":
        pages = _pdf_pages(data)
    elif content_type.endswith("wordprocessingml.document"):
        pages = _word_pages(data)
    elif content_type in ("text/plain", "text/markdown"):
        pages = [Page(1, data.decode("utf-8"))]
    else:
        raise ExtractionError(f"Can't read files of type {content_type}.")

    pages = [Page(p.number, clean_text(p.text)) for p in pages]
    pages = [p for p in pages if p.text]
    if not pages:
        raise ExtractionError(
            "No text found. If this is a scanned document, it isn't supported yet."
        )
    return pages


def _pdf_pages(data: bytes) -> list[Page]:
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            return [
                # Some PDFs (CVs, designed documents) have no space characters at all.
                # pdfplumber guesses spaces from the gaps between letters, and its
                # default treats small gaps as "same word": "FullStackEngineer".
                # A tolerance that scales with font size puts the spaces back.
                Page(number, page.extract_text(x_tolerance_ratio=0.15) or "")
                for number, page in enumerate(pdf.pages, start=1)
            ]
    except Exception as exc:  # pdfplumber raises many kinds of errors for bad files
        raise ExtractionError(
            "This PDF couldn't be opened. It may be damaged or password protected."
        ) from exc


def _word_pages(data: bytes) -> list[Page]:
    try:
        doc = WordDocument(io.BytesIO(data))
    except Exception as exc:
        raise ExtractionError("This Word file couldn't be opened. It may be damaged.") from exc

    # A .docx has no real pages. Word works them out when it draws the document,
    # so everything counts as page 1.
    parts = [paragraph.text for paragraph in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text for cell in row.cells))
    return [Page(1, "\n".join(parts))]


def clean_text(text: str) -> str:
    text = text.replace("\x00", "")
    # PDFs often break words across lines: "refund-\nable" becomes "refundable".
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    # Squash runs of spaces and tabs, but keep line breaks.
    text = re.sub(r"[ \t]+", " ", text)
    # Keep paragraph breaks (blank lines), but no more than one in a row.
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return "\n".join(line.strip() for line in text.splitlines()).strip()
