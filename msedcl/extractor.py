"""Entry point: detect which bill type a PDF is, then run the matching extractor."""
from __future__ import annotations

from .detect import TYPE_NAMES, detect
from .reader import BillPDF


def extract_pdf(pdf: BillPDF) -> dict:
    bill_type = detect(pdf)
    if bill_type == "type1":
        from .extractor_t1 import extract_type1 as run
    else:
        from .extractor_t2 import extract_type2 as run
    result = run(pdf)
    result["bill_type"] = bill_type
    result["type_name"] = TYPE_NAMES[bill_type]
    return result


def extract(pdf_path: str) -> dict:
    return extract_pdf(BillPDF(pdf_path))
