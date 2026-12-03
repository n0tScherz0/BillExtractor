"""Calibration helpers: draw every box on the PDF, or list all words with coordinates."""
from __future__ import annotations

try:
    import pymupdf as fitz  # current PyMuPDF name
except ImportError:  # older PyMuPDF versions
    import fitz

from .extractor import extract_pdf
from .reader import BillPDF


def draw_boxes(pdf_path: str, out_path: str):
    """Save a copy of the PDF with every box the extractor read drawn on it (red box, blue name)."""
    bill = BillPDF(pdf_path)
    bill.trace = []
    extract_pdf(bill)
    doc = fitz.open(pdf_path)
    for pg, rect, name in bill.trace:
        page = doc[pg]
        page.draw_rect(fitz.Rect(*rect), color=(1, 0, 0), width=0.4)
        if name:
            page.insert_text((rect[0], rect[1] - 0.5), name, fontsize=3.5, color=(0, 0, 1))
    doc.save(out_path)


def dump_words(pdf_path: str, page_no: int):
    for w in fitz.open(pdf_path)[page_no].get_text("words"):
        print(f"{w[0]:7.1f} {w[1]:7.1f} {w[2]:7.1f} {w[3]:7.1f}  {w[4]}")
