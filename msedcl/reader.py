"""Thin PyMuPDF wrapper: load word boxes once, then query them by rectangle."""
from __future__ import annotations

try:
    import pymupdf as fitz  # current PyMuPDF name
except ImportError:  # older PyMuPDF versions
    import fitz


class BillPDF:
    def __init__(self, path: str):
        self.doc = fitz.open(path)
        # (x0, y0, x1, y1, text, block, line, word_no) per word, per page
        self.pages = [page.get_text("words") for page in self.doc]
        self.sizes = [(p.rect.width, p.rect.height) for p in self.doc]
        self.trace = None  # set to [] to record every box that is read (used by --debug)

    @property
    def page_count(self) -> int:
        return len(self.pages)

    def words_in(self, page: int, rect: tuple, ascii_only: bool = False) -> list:
        """Words whose centre lies inside rect, in reading order."""
        x0, y0, x1, y1 = rect
        hits = [
            w for w in self.pages[page]
            if x0 <= (w[0] + w[2]) / 2 <= x1
            and y0 <= (w[1] + w[3]) / 2 <= y1
            and (not ascii_only or w[4].isascii())
        ]
        hits.sort(key=lambda w: (round(w[1] / 3), w[0]))
        return hits

    def text_in(self, page: int, rect: tuple, ascii_only: bool = False, name: str = None) -> str:
        """Text inside rect joined by spaces.

        ascii_only drops garbled legacy-font Marathi words that stray into a box.
        """
        if self.trace is not None:
            self.trace.append((page, rect, name or ""))
        return " ".join(w[4] for w in self.words_in(page, rect, ascii_only))
