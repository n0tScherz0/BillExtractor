#!/usr/bin/env python3
"""
Robustness tests. Real bills differ from the sample in ways that a fixed-coordinate
extractor can get wrong without any error: more or fewer table rows, longer text,
sections that are missing. Each scenario below edits the word list of the sample bill
in memory (no extra PDFs needed) and checks that the extractor still returns the right
values, or says clearly that it could not.

    python tests/test_robustness.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from msedcl import extractor, layout  # noqa: E402
from msedcl.reader import BillPDF  # noqa: E402

PDF = str(ROOT / "samples" / "Type1_Sample_410018119505.pdf")


class EditedBill(BillPDF):
    """BillPDF whose words are edited right after loading."""
    edit = None

    def __init__(self, path):
        super().__init__(path)
        if EditedBill.edit:
            EditedBill.edit(self)


def run(edit=None):
    EditedBill.edit = edit
    extractor.BillPDF = EditedBill
    try:
        return extractor.extract(PDF)
    finally:
        extractor.BillPDF = BillPDF


# ------------------------------------------------------------------ word helpers
def shift(w, dx=0.0, dy=0.0):
    return (w[0] + dx, w[1] + dy, w[2] + dx, w[3] + dy) + tuple(w[4:])


def word(x0, y0, x1, y1, text):
    return (x0, y0, x1, y1, text, 0, 0, 0)


def retext(w, text):
    return tuple(w[:4]) + (text,) + tuple(w[5:])


def inside(w, x0, y0, x1, y1):
    return x0 <= (w[0] + w[2]) / 2 <= x1 and y0 <= (w[1] + w[3]) / 2 <= y1


def find(words, text, region, exact=True):
    for w in words:
        if inside(w, *region) and (w[4] == text if exact else text in w[4]):
            return w
    raise AssertionError(f"test setup: {text!r} not found in {region}")


def brief(x, n=110):
    s = repr(x)
    return s if len(s) <= n else s[:n] + "..."


# ------------------------------------------------------------------ scenarios
def e_shift_tables(b):
    """History and payment tables sit 7pt lower (e.g. one more line above them)."""
    b.pages[0] = [shift(w, dy=7) if inside(w, 235, 335, 420, 500) else w for w in b.pages[0]]
    b.pages[1] = [shift(w, dy=7) if inside(w, 425, 360, 570, 440) else w for w in b.pages[1]]


def e_extra_payment(b):
    """A 7th row in the payment history."""
    p = b.pages[1]
    date = find(p, "20-04-2026", (430, 360, 480, 440))
    paid = find(p, "50.00", (510, 360, 556, 440))
    p.append(shift(retext(date, "19-03-2026"), dy=10))
    p.append(shift(retext(paid, "75.00"), dy=10))


def e_few_months(b):
    """A newer connection: only 8 months of history, the last 3 rows are blank."""
    b.pages[0] = [w for w in b.pages[0] if not inside(w, 235, 452, 420, 500)]


def e_long_address(b):
    """Address longer than the sample's (which already nearly fills its box)."""
    p = b.pages[0]
    last = find(p, "440010", (12, 93, 345, 104))
    x = last[2] + 4
    for text in ("NEAR", "STATION"):
        width = 5.4 * len(text)
        p.append(word(x, last[1], x + width, last[3], text))
        x += width + 4


def e_no_export_rows(b):
    """A bill without solar: the meter table has no Export / Generation rows."""
    b.pages[0] = [w for w in b.pages[0] if not inside(w, 0, 377.5, 250, 408)]


def e_bad_copy(b):
    """The footer slip prints a different due amount than the header."""
    w = find(b.pages[0], "1130.00", (205, 705, 250, 725), exact=False)
    b.pages[0] = [retext(x, "9999.00") if x == w else x for x in b.pages[0]]


def e_page_size(b):
    b.sizes = [(595.0, 842.0), (595.0, 842.0)]


def e_no_solar_note(b):
    """Page-2 notes without the 'Rooftop Solar Units' line (non-solar consumer)."""
    p = b.pages[1]
    roof = find(p, "Rooftop", (0, 380, 420, 410))
    below = [w for w in p if w[2] < 420 and w[1] > roof[1] + 4 and w[1] < 460]
    pitch = min(w[1] for w in below) - roof[1]
    line = [w for w in p if w[2] < 420 and abs(w[1] - roof[1]) < 3]
    b.pages[1] = [shift(w, dy=-pitch) if w in below else w for w in p if w not in line]


def e_extra_charge_line(b):
    """One extra charge line (e.g. a different tariff) pushes the rest of the breakdown down."""
    b.pages[1] = [shift(w, dy=12) if inside(w, 340, 112, 570, 345) else w for w in b.pages[1]]


# ------------------------------------------------------------------ checks
results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"\n        {detail}"))


BASE = run()

print("A. Things that vary from bill to bill\n")
check("sample bill: no warnings", BASE["warnings"] == [], brief(BASE["warnings"]))

r = run(e_shift_tables)
check("tables sit 7pt lower: monthly history unchanged",
      r["monthly_history"] == BASE["monthly_history"], brief(r["monthly_history"][:2]))
check("tables sit 7pt lower: payment history unchanged",
      r["payment_history"] == BASE["payment_history"], brief(r["payment_history"][:2]))

r = run(e_extra_payment)
check("7 payments instead of 6: all 7 read",
      len(r["payment_history"]) == 7
      and r["payment_history"][6] == {"receipt_date": "2026-03-19", "paid": 75.0},
      f"{len(r['payment_history'])} rows read")

r = run(e_few_months)
check("only 8 months of history: 8 rows, no empty rows",
      r["monthly_history"] == BASE["monthly_history"][:8], f"{len(r['monthly_history'])} rows read")

r = run(e_long_address)
check("longer address: read in full",
      r["fields"]["address"] == BASE["fields"]["address"] + " NEAR STATION",
      "ends with " + brief(r["fields"]["address"][-30:]))

r = run(e_no_export_rows)
check("no solar rows in the meter table: only Import returned, no empty rows",
      set(r["meter_readings"]) == {"import"}
      and r["meter_readings"]["import"] == BASE["meter_readings"]["import"],
      brief(r["meter_readings"]))

print("\nB. The extractor must complain when it cannot be right\n")
r = run(e_bad_copy)
check("two copies of the due amount disagree: warning names the field",
      any("slip_due_amount" in x for x in r["warnings"]), brief(r["warnings"]))

r = run(e_page_size)
check("different page size: warning",
      any("page size" in x.lower() for x in r["warnings"]), brief(r["warnings"]))


# ------------------------------------------------------------------ known limitations
def report_misreads(title, r, keys):
    changed = [k for k in keys if r["fields"][k] != BASE["fields"][k]]
    silent = [k for k in changed
              if r["fields"][k] is not None and not any(k in x for x in r["warnings"])]
    print(f"  {title}")
    print(f"      read wrongly: {len(changed)} of {len(keys)} fields; "
          f"wrong AND not flagged by any warning: {len(silent)}")
    for k in changed[:5]:
        print(f"      {k}: {BASE['fields'][k]!r} -> {r['fields'][k]!r}")


print("\nC. KNOWN LIMITATIONS: fixed-position fields (information only, not counted)\n")
report_misreads("page-2 note line missing (non-solar bill)", run(e_no_solar_note),
                ["digital_payment_discount", "prev_prompt_discount", "prev_digital_discount"])
breakdown = [f.key for f in layout.FIELDS if f.section in ("Bill Breakdown", "Payment Terms")]
r = run(e_extra_charge_line)
report_misreads("one extra line in the charge breakdown", r, breakdown)
print(f"      warnings raised: {len(r['warnings'])}")

print(f"\n{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
