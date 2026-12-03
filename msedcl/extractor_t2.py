"""Type 2 bill (English labels, template CB 6.2.5 EB)."""
from __future__ import annotations

import re

from . import layout_t2 as L
from .parsers import parse
from .reader import BillPDF
from .validators_t2 import validate

_DEFAULT_WINDOW = (-4, 13)   # row window relative to the row's label word (top edge)


def _table(pdf, key, title, page, anchor_rect, is_anchor, columns, label_col, label_of, window=_DEFAULT_WINDOW):
    """One table whose rows are found by content (the anchor words), columns fixed."""
    rows = []
    anchors = [w for w in pdf.words_in(page, anchor_rect) if is_anchor(w[4])]
    for i, a in enumerate(sorted(anchors, key=lambda w: w[1])):
        y0, y1 = a[1] + window[0], a[1] + window[1]
        row = {label_col[0]: label_of(pdf, page, a, y0, y1, i)}
        for ckey, _, (x0, x1), kind in columns:
            row[ckey] = parse(kind, pdf.text_in(page, (x0, y0, x1, y1), name=f"{key}.{i}.{ckey}"))
        rows.append(row)
    return {"key": key, "title": title, "columns": [label_col] + [(c[0], c[1]) for c in columns], "rows": rows}


def extract_type2(pdf: BillPDF) -> dict:
    if pdf.page_count < 2:
        raise ValueError(f"Expected a multi-page bill, got {pdf.page_count} page(s).")

    defs = []        # (section, key, label) in the order they should print
    fields = {}

    for f in L.FIELDS:
        fields[f.key] = parse(f.kind, pdf.text_in(f.page, f.rect, ascii_only=(f.kind == "text"), name=f.key))
        defs.append((f.section, f.key, f.label))

    # Charges: each row is found by its label word, so a different set or order of rows still works.
    anchors = [w for w in pdf.pages[1]
               if L.CHARGE_X[0] <= w[0] <= L.CHARGE_X[1] and L.CHARGE_Y[0] <= w[1] <= L.CHARGE_Y[1]]
    for section, key, label, word in L.CHARGES:
        defs.append((section, key, label))
        a = next((w for w in anchors if w[4] == word), None)
        extras = L.ROW_EXTRAS.get(key, [])
        if a is None:
            fields[key] = None
            for ekey, elabel, _, _ in extras:
                fields[ekey] = None
        else:
            y0, y1 = a[1] - 4, a[1] + 13
            fields[key] = parse("num", pdf.text_in(1, (L.AMOUNT_X[0], y0, L.AMOUNT_X[1], y1), name=key))
            for ekey, elabel, (x0, x1), kind in extras:
                fields[ekey] = parse(kind, pdf.text_in(1, (x0, y0, x1, y1), name=ekey))
        for ekey, elabel, _, _ in extras:
            defs.append((L.EXTRA_SECTION[ekey], ekey, elabel))

    sections = []
    for sec in L.SECTION_ORDER:
        rows = [(k, lab, fields.get(k), k in L.OPTIONAL) for s, k, lab in defs if s == sec]
        if rows:
            sections.append({"title": sec, "rows": rows})

    # ---------------------------------------------------------------- tables
    def label_plain(pdf_, page, a, y0, y1, i):
        return L.CONSUMPTION_ROWS.get(a[4], a[4])

    tables = [
        _table(pdf, "consumption", "CURRENT CONSUMPTION DETAILS", 1, (15, 52, 50, 175),
               lambda t: t in L.CONSUMPTION_ROWS, L.CONSUMPTION_COLS, ("row", "row"), label_plain),
        _table(pdf, "categories", "CONSUMPTION BY CATEGORY", 1, (15, 250, 50, 295),
               lambda t: t in ("Industrial", "Residential", "Commercial"),
               L.CATEGORY_COLS, ("row", "category"), label_plain),
        _table(pdf, "ed", "ELECTRICITY DUTY", 1, (40, 305, 90, 345),
               lambda t: re.match(r"^-?\d+\.\d+$", t) is not None,
               L.ED_COLS, ("row", "row"), lambda p, pg, a, y0, y1, i: f"E.D. line {i + 1}"),
        _table(pdf, "tod", "TOD TARIFFS", 1, (15, 360, 40, 445),
               lambda t: re.match(r"^\d\d:\d\d$", t) is not None,
               L.TOD_COLS, ("slot", "time slot"),
               lambda p, pg, a, y0, y1, i: a[4] + "-" + (p.text_in(pg, (52, y0, 76, y1)).strip() or "?")),
        _table(pdf, "history", "BILLING HISTORY", 0, (15, 355, 64, 515),
               lambda t: re.match(r"^[A-Z][a-z]{2}-\d{4}$", t) is not None,
               L.HISTORY_COLS, ("month", "month"),
               lambda p, pg, a, y0, y1, i: parse("month", a[4])),
        _table(pdf, "receipts", "RECEIPTS", 0, (470, 535, 505, 600),
               lambda t: re.match(r"^\d{2}-[A-Za-z]{3}-\d{2}$", t) is not None,
               L.RECEIPT_COLS, ("receipt_date", "receipt date"),
               lambda p, pg, a, y0, y1, i: parse("date_mon", a[4]), window=(-2, 6)),
        _table(pdf, "solar", "SOLAR NET METER (by tariff slot)", 1, (22, 668, 50, 745),
               lambda t: re.match(r"^\d{4}$", t) is not None or t == "TOTAL",
               L.SOLAR_COLS, ("slot", "slot"),
               lambda p, pg, a, y0, y1, i: a[4] if a[4] == "TOTAL"
               else a[4] + "-" + (p.text_in(pg, (50, y0, 66, y1)).strip() or "?")),
    ]

    result = {
        "fields": fields,
        "sections": sections,
        "tables": tables,
        "optional": sorted(L.OPTIONAL),
        "page_sizes": pdf.sizes,
    }
    result["warnings"] = validate(result)
    return result
