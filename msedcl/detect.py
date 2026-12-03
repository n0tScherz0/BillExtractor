"""Work out which bill template a PDF is, so the user never has to say."""
from __future__ import annotations

TYPE_NAMES = {
    "type1": "Type 1 - Marathi-label bill (template CB 6.3.10 EB)",
    "type2": "Type 2 - English-label bill (template CB 6.2.5 EB)",
}


def _page_text(pdf, page: int):
    """(lower-case ASCII text of the page in reading order, number of non-ASCII words)."""
    if page >= pdf.page_count:
        return "", 0
    words = sorted(pdf.pages[page], key=lambda w: (round(w[1] / 3), w[0]))
    text = " ".join(w[4] for w in words if w[4].isascii()).lower()
    return text, sum(1 for w in words if not w[4].isascii())


def detect(pdf) -> str:
    """Return 'type1' or 'type2'. Raises ValueError if the PDF matches neither."""
    text0, non_ascii0 = _page_text(pdf, 0)
    text1, _ = _page_text(pdf, 1)

    # Type 1: labels are drawn in a legacy Marathi font (comes out as non-ASCII junk),
    # and the English bill-number label is "BILL NO.(GGN)".
    is_type1 = non_ascii0 >= 15 and "(ggn)" in text0
    # Type 2: every label is plain English.
    is_type2 = ("billing history" in text0 and "consumer name" in text0
                and "current consumption details" in text1)

    if is_type1 and not is_type2:
        return "type1"
    if is_type2 and not is_type1:
        return "type2"
    raise ValueError(
        "Could not tell which bill type this is "
        f"(pages={pdf.page_count}, non-ASCII words on page 1={non_ascii0}, "
        f"type1 markers={is_type1}, type2 markers={is_type2}). "
        "It is probably a third template; send it over to add support.")
