#!/usr/bin/env python3
"""
Tests for reading the month labels of the 11-month history table.
No PDF needed: labels are built from MONTH_TOKENS the way the bill prints them.

    python tests/test_months.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from msedcl.layout import MONTH_TOKENS  # noqa: E402
from msedcl.parsers import resolve_months  # noqa: E402

TOKEN_OF = {month: token for token, month in MONTH_TOKENS.items()}


def table(top_year, top_month, n=11):
    """Labels for n consecutive months, newest first, starting at top_year/top_month."""
    out, idx = [], top_year * 12 + top_month - 1
    for _ in range(n):
        out.append(f"{TOKEN_OF[idx % 12 + 1]}-{idx // 12}")
        idx -= 1
    return out


def check(name, got, want):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"\n      got  {got!r}\n      want {want!r}"))
    return ok


results = []

# 1. the sample bill: reading date in October, table starts at September
m, notes = resolve_months(table(2026, 9), MONTH_TOKENS, "2026-10-03")
results += [check("sample: top row is 2026-09", m[0], "2026-09"),
            check("sample: last row is 2025-11", m[-1], "2025-11"),
            check("sample: no notes", notes, [])]

# 2. a bill whose top row is October while the reading date is also October.
#    The old 'month before the reading date' rule labelled this September.
m, notes = resolve_months(table(2026, 10), MONTH_TOKENS, "2026-10-03")
results += [check("top row October: labelled 2026-10", m[0], "2026-10"),
            check("top row October: no notes", notes, [])]

# 3. year rollovers
m, _ = resolve_months(table(2026, 12), MONTH_TOKENS, "2026-12-05")
results += [check("December top: first/last", (m[0], m[-1]), ("2026-12", "2026-02"))]
m, _ = resolve_months(table(2027, 1), MONTH_TOKENS, "2027-01-04")
results += [check("January top: first/last", (m[0], m[-1]), ("2027-01", "2026-03"))]

# 4. unreadable names (e.g. a different PDF library decodes the font differently):
#    fall back to the reading-date rule and say so
bad = [f"???-{y}" for y in [2026] * 9 + [2025] * 2]
m, notes = resolve_months(bad, MONTH_TOKENS, "2026-10-03")
results += [check("unreadable: falls back to 2026-09", m[0], "2026-09"),
            check("unreadable: one warning", len(notes), 1)]

# 5. one bad cell among good ones: majority wins and it is flagged
mixed = table(2026, 9)
mixed[4] = "???-2026"
m, notes = resolve_months(mixed, MONTH_TOKENS, "2026-10-03")
results += [check("one unreadable row: months still right", (m[0], m[-1]), ("2026-09", "2025-11")),
            check("one unreadable row: no false alarm", notes, [])]
wrong = table(2026, 9)
wrong[4] = f"{TOKEN_OF[1]}-2026"           # row 4 should be May, says January
m, notes = resolve_months(wrong, MONTH_TOKENS, "2026-10-03")
results += [check("one wrong row: majority wins", m[0], "2026-09"),
            check("one wrong row: flagged", len(notes) >= 1, True)]

print(f"\n{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
