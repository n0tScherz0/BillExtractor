"""Type 1 bill (Marathi labels, template CB 6.3.10 EB): run every box in layout.py."""
from __future__ import annotations

from . import layout, tables
from .parsers import parse, resolve_months
from .reader import BillPDF
from .validators import validate


def extract_type1(pdf: BillPDF) -> dict:
    if pdf.page_count < 2:
        raise ValueError(f"Expected a 2-page MSEDCL bill, got {pdf.page_count} page(s).")

    fields = {
        f.key: parse(f.kind, pdf.text_in(f.page, f.rect, ascii_only=(f.kind == "text"), name=f.key))
        for f in layout.FIELDS
    }

    # Meter table: rows are found by their English names, so a bill without the
    # Export / Generation rows simply returns fewer rows.
    meter = {}
    for name, (y0, y1) in tables.meter_rows(pdf).items():
        meter[name] = {col: parse("num", pdf.text_in(0, (x0, y0, x1, y1)))
                       for col, (x0, x1) in layout.METER_COLS.items()}

    # Monthly history: one row per "<month>-<year>" label found, newest first.
    labelled = tables.history_rows(pdf)
    months, history_notes = resolve_months(
        [label for label, _ in labelled], layout.MONTH_TOKENS, fields.get("current_reading_date"))
    history = []
    for (label, (y0, y1)), month in zip(labelled, months):
        row = {"month": month, "label_raw": label}
        for col, (x0, x1) in layout.HIST_COLS.items():
            row[col] = parse("num", pdf.text_in(0, (x0, y0, x1, y1)))
        history.append(row)

    # Payment history: one row per receipt date found.
    dx0, dx1 = layout.PAY_COLS["receipt_date"]
    px0, px1 = layout.PAY_COLS["paid"]
    payments = [
        {"receipt_date": parse("date", pdf.text_in(1, (dx0, y0, dx1, y1))),
         "paid": parse("num", pdf.text_in(1, (px0, y0, px1, y1)))}
        for y0, y1 in tables.payment_rows(pdf)
    ]

    slabs = {label: {"slab": label} for label in layout.SLAB_LABELS}
    for label, name, pg, rect in layout.tariff_cells():
        slabs[label][name] = parse("num", pdf.text_in(pg, rect))

    result = {
        "fields": fields,
        "meter_readings": meter,
        "monthly_history": history,
        "payment_history": payments,
        "tariff_slabs": list(slabs.values()),
        "history_notes": history_notes,
        "page_sizes": pdf.sizes,
    }
    result["sections"] = [
        {"title": sec, "rows": [(f.key, f.label, fields[f.key], False) for f in layout.FIELDS if f.section == sec]}
        for sec in layout.SECTION_ORDER
    ]
    result["tables"] = [
        {"key": "meter", "title": "METER READINGS",
         "columns": [("row", "row"), ("current_reading", "current"), ("previous_reading", "previous"),
                     ("mf", "MF"), ("consumption", "consumption")],
         "rows": [{"row": k, **v} for k, v in meter.items()]},
        {"key": "history", "title": "MONTHLY HISTORY (units)",
         "columns": [("month", "month"), ("import", "import"), ("export", "export"), ("generation", "generation")],
         "rows": history},
        {"key": "payments", "title": "PAYMENT HISTORY",
         "columns": [("receipt_date", "receipt_date"), ("paid", "paid (Rs)")], "rows": payments},
        {"key": "slabs", "title": "TARIFF SLABS (Rs per unit)",
         "columns": [("slab", "slab (units)"), ("energy_rate", "energy rate"), ("fac_rate", "FAC rate")],
         "rows": list(slabs.values())},
    ]
    result["optional"] = []
    result["warnings"] = validate(result)
    return result
