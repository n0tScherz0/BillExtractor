"""Turn raw text from a box into a typed value."""
from __future__ import annotations

import re
from datetime import datetime

_NUM = re.compile(r"-?\d+(?:\.\d+)?")
_DATE = re.compile(r"(\d{2})[-/.](\d{2})[-/.](\d{4})")
_DATE_MON = re.compile(r"(\d{2})-([A-Za-z]{3})-(\d{2})")
_MONTH = re.compile(r"^([A-Za-z]{3})-(\d{4})$")
_MON = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
_KV = re.compile(r"([A-Za-z]+):\s*(-?\d+(?:\.\d+)?)")


def _to_number(tok: str):
    return float(tok) if "." in tok else int(tok)


def parse(kind: str, raw: str):
    raw = (raw or "").strip()
    if not raw:
        return None

    if kind == "text":
        raw = raw.lstrip(": ").strip()
        if raw.upper().startswith("GSTIN:"):
            raw = raw[6:].strip()
        return raw or None

    if kind == "num":
        m = _NUM.search(raw.replace(",", ""))
        return _to_number(m.group()) if m else None

    if kind == "date":
        m = _DATE.search(raw)
        if not m:
            return None
        d, mo, y = map(int, m.groups())
        try:
            return datetime(y, mo, d).date().isoformat()
        except ValueError:
            return None

    if kind == "tag":  # 'No:0000123' -> '0000123'
        return raw.split(":", 1)[-1].strip() or None

    if kind == "date_mon":  # '13-Oct-26' -> '2026-10-13'
        m = _DATE_MON.search(raw)
        if not m or m.group(2).lower() not in _MON:
            return None
        try:
            return datetime(2000 + int(m.group(3)), _MON[m.group(2).lower()], int(m.group(1))).date().isoformat()
        except ValueError:
            return None

    if kind == "month":  # 'Sep-2026' -> '2026-09'
        m = _MONTH.match(raw)
        if not m or m.group(1).lower() not in _MON:
            return None
        return f"{int(m.group(2)):04d}-{_MON[m.group(1).lower()]:02d}"

    if kind == "kv":
        pairs = {k.lower(): _to_number(v) for k, v in _KV.findall(raw)}
        return pairs or None

    raise ValueError(f"unknown kind: {kind}")


def previous_months(iso_date: str, n: int):
    """['YYYY-MM', ...] for the n months before the month of iso_date."""
    d = datetime.fromisoformat(iso_date)
    y, m = d.year, d.month
    out = []
    for _ in range(n):
        m -= 1
        if m == 0:
            m, y = 12, y - 1
        out.append(f"{y:04d}-{m:02d}")
    return out


# ---------------------------------------------------------------- history months
_LABEL = re.compile(r"^(.*)-(\d{4})$")


def _month_index(year: int, month: int) -> int:
    return year * 12 + (month - 1)


def _index_label(idx: int) -> str:
    return f"{idx // 12:04d}-{idx % 12 + 1:02d}"


def resolve_months(raw_labels, tokens, reading_date=None):
    """Work out the 'YYYY-MM' of every history row (row 0 = newest).

    Each label looks like '<garbled marathi month>-2026'. The month name is matched
    through `tokens`; the year is plain digits. Rows are consecutive months, so every
    matched row votes for where row 0 is. If no label can be read, row 0 is assumed to
    be the month before the reading date and a note says so.
    Returns (months, notes).
    """
    if not raw_labels:
        return [], []
    notes, votes, years = [], {}, []
    for i, raw in enumerate(raw_labels):
        m = _LABEL.match((raw or "").strip())
        year = int(m.group(2)) if m else None
        years.append(year)
        month = tokens.get(m.group(1)) if m else None
        if month and year:
            votes.setdefault(_month_index(year, month) + i, []).append(i)

    if votes:
        row0 = max(votes, key=lambda k: len(votes[k]))
        if len(votes) > 1:
            notes.append("History month labels disagree with each other; used the majority. "
                         "Check the table by hand.")
    elif reading_date:
        d = datetime.fromisoformat(reading_date)
        row0 = _month_index(d.year, d.month) - 1
        notes.append("Could not read the month names in the history table (unknown text). "
                     "ASSUMED the top row is the month before the reading date. "
                     "Run 'py main.py --dump 0' and add the new tokens to MONTH_TOKENS in layout.py.")
    else:
        return [None] * len(raw_labels), ["Could not work out the months of the history table."]

    months = [_index_label(row0 - i) for i in range(len(raw_labels))]
    bad = [i for i, y in enumerate(years) if y is not None and y != int(months[i][:4])]
    if bad:
        notes.append(f"History year labels do not match the month sequence in rows {bad}.")
    return months, notes
