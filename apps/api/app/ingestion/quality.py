"""Checks extracted text before it's chunked and embedded.

Text that comes out of a PDF badly still "works": it gets chunked, embedded and
stored, and nothing crashes. It just can't be found. These checks catch it early,
skip what's unreadable, and say what happened instead of failing silently.
"""

import re
from dataclasses import dataclass

from app.ingestion.extract import Page

# English words are rarely longer than 25 letters. A longer run of letters
# usually means the spaces were lost and words got glued together.
GLUED_LETTERS = 25
# Warn when at least this share of a page's letters sit in glued runs. Counted
# by letters, not words: a whole glued line is one giant "word", and counting
# words would call that 1 problem out of 1 instead of a page full of them.
GLUED_SHARE = 0.2
# A page is unreadable when this share of its words hold broken characters...
BROKEN_SHARE = 0.10
# ...or when less than this share of its characters are letters or digits.
MIN_ALNUM_SHARE = 0.5

GLUED = re.compile(rf"[^\W\d_]{{{GLUED_LETTERS},}}")
# U+FFFD is what's left when a character couldn't be decoded. "(cid:12)" is what
# pdfplumber writes for a glyph whose font gives no way to turn it into text.
# The private use area holds symbols that only mean something inside one font.
BROKEN = re.compile(r"\ufffd|\(cid:\d+\)|[\ue000-\uf8ff]")
# Links and emails are long without being glued. Don't count them.
LINK_OR_EMAIL = re.compile(r"https?://|www\.|@|\.com|/")

ALL_GARBLED = (
    "The text in this file came out garbled, often because of an unusual font."
    " Try saving it as a PDF again, or upload a Word version."
)


@dataclass(frozen=True)
class PageQuality:
    number: int
    unreadable: bool  # skip it: embedding garbage only adds noise to search
    glued: bool  # keep it, but search may miss words on it


@dataclass(frozen=True)
class QualityReport:
    pages: list[PageQuality]

    @property
    def unreadable_pages(self) -> list[int]:
        return [p.number for p in self.pages if p.unreadable]

    @property
    def glued_pages(self) -> list[int]:
        return [p.number for p in self.pages if p.glued and not p.unreadable]

    @property
    def all_unreadable(self) -> bool:
        return bool(self.pages) and all(p.unreadable for p in self.pages)

    def warning(self) -> str | None:
        """One message for people, or None when the text looks fine."""
        parts = []
        if self.unreadable_pages:
            parts.append(
                f"Skipped {describe_pages(self.unreadable_pages)}: the text came out garbled,"
                " often because of an unusual font."
            )
        if self.glued_pages:
            parts.append(
                f"Words run together on {describe_pages(self.glued_pages)},"
                " so search may miss some of them."
            )
        return " ".join(parts) or None


def check_page(page: Page) -> PageQuality:
    words = page.text.split()
    if not words:
        return PageQuality(page.number, unreadable=False, glued=False)

    broken = sum(1 for word in words if BROKEN.search(word))
    visible = "".join(words)
    alnum = sum(1 for char in visible if char.isalnum())
    unreadable = broken / len(words) >= BROKEN_SHARE or alnum / len(visible) < MIN_ALNUM_SHARE

    letters = sum(1 for char in visible if char.isalpha())
    glued_letters = sum(
        len(run) for word in words if not LINK_OR_EMAIL.search(word) for run in GLUED.findall(word)
    )
    glued = letters > 0 and glued_letters / letters >= GLUED_SHARE

    return PageQuality(page.number, unreadable=unreadable, glued=glued)


def check_pages(pages: list[Page]) -> QualityReport:
    return QualityReport([check_page(page) for page in pages])


def describe_pages(numbers: list[int]) -> str:
    """'page 3', 'pages 3 and 7', 'pages 2, 4 and 9', or '12 pages' when there are many."""
    if len(numbers) == 1:
        return f"page {numbers[0]}"
    if len(numbers) > 5:
        return f"{len(numbers)} pages"
    listed = ", ".join(str(n) for n in numbers[:-1])
    return f"pages {listed} and {numbers[-1]}"
