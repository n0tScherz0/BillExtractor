"""Find table rows by their content instead of fixed y positions.

Rows are located through text that is always printed as plain ASCII (the year in the
month labels, the receipt dates, the English row names of the meter table), so any
number of rows works and small vertical shifts do not matter. Only the columns are fixed.
"""
from __future__ import annotations

import re

from . import layout

_YEAR_LABEL = re.compile(r"-\d{4}$")
_DATE = re.compile(r"^\d{2}-\d{2}-\d{4}$")
_PAD = 1.5


def _column(pdf, page, x_range, y_range):
    """Words whose centre is in the column/region, top to bottom."""
    x0, x1 = x_range
    y0, y1 = y_range
    hits = [w for w in pdf.pages[page]
            if x0 <= (w[0] + w[2]) / 2 <= x1 and y0 <= (w[1] + w[3]) / 2 <= y1]
    return sorted(hits, key=lambda w: w[1])


def _band(w):
    return (w[1] - _PAD, w[3] + _PAD)


def history_rows(pdf):
    """[(label_text, (y0, y1))], newest month first, one per '<month>-<year>' label."""
    words = _column(pdf, 0, layout.HIST_LABEL_X, layout.HIST_REGION_Y)
    return [(w[4], _band(w)) for w in words if _YEAR_LABEL.search(w[4])]


def payment_rows(pdf):
    """[(y0, y1)], one per receipt date in the payment-history table."""
    words = _column(pdf, 1, layout.PAY_COLS["receipt_date"], layout.PAY_REGION_Y)
    return [_band(w) for w in words if _DATE.match(w[4])]


def meter_rows(pdf):
    """{'import': (y0, y1), ...} for the meter-table rows that are present."""
    found = {}
    for w in _column(pdf, 0, layout.METER_LABEL_X, layout.METER_REGION_Y):
        name = w[4].strip().lower()
        if name in layout.METER_ROWS and name not in found:
            found[name] = _band(w)
    return found
