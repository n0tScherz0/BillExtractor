"""Consistency checks for type 2 bills. If a box drifts, these fire first."""
from __future__ import annotations

from .layout_t2 import OPTIONAL, PAGE_SIZE, TEMPLATE_VERSION


def _table(result, key):
    return next((t for t in result["tables"] if t["key"] == key), None)


def validate(result: dict) -> list:
    f = result["fields"]
    g = f.get
    w = []

    if g("template_version") != TEMPLATE_VERSION:
        w.append(f"Template version is {g('template_version')!r}, layout was built for "
                 f"{TEMPLATE_VERSION!r}. Boxes may be misaligned.")

    missing = [k for k, v in f.items() if v is None and k not in OPTIONAL]
    if missing:
        w.append(f"No value found for: {', '.join(missing)}")

    # 1. The charge lines add up to the current bill.
    parts = ["demand_charges", "wheeling_charge", "energy_charges", "tod_tariff_ec", "fac_charge",
             "electricity_duty", "other_charges", "tax_on_sale", "pf_penal_incentive", "excess_demand_charges"]
    if all(g(k) is not None for k in parts + ["total_current_bill"]):
        s = round(sum(g(k) for k in parts), 2)
        if abs(s - g("total_current_bill")) > 0.05:
            w.append(f"Charges add up to {s}, but total_current_bill is {g('total_current_bill')}")

    # 2. Current bill + interest + arrears = rounded total (rounded to the nearest Rs 10).
    need = ("total_current_bill", "current_interest", "principal_arrears", "interest_arrears", "total_bill_rounded")
    if all(g(k) is not None for k in need):
        s = round(g("total_current_bill") + g("current_interest") + g("principal_arrears") + g("interest_arrears"), 2)
        if abs(s - g("total_bill_rounded")) > 5.01:
            w.append(f"Bill + interest + arrears = {s}, but total_bill_rounded is {g('total_bill_rounded')}")

    # 3. The same amounts/dates are printed more than once.
    for a, b in (("amount_due", "total_bill_rounded"), ("amount_if_late", "payable_after"),
                 ("late_date", "payable_after_date"), ("late_date", "due_date")):
        if g(a) is not None and g(b) is not None and g(a) != g(b):
            w.append(f"{a} ({g(a)}) differs from {b} ({g(b)})")
    if g("bill_date") and g("due_date") and g("due_date") <= g("bill_date"):
        w.append(f"due_date ({g('due_date')}) is not after bill_date ({g('bill_date')})")

    # 4. Meter arithmetic: (current - previous) x MF = difference.
    t = _table(result, "consumption")
    if t:
        rows = {r["row"]: r for r in t["rows"]}
        cur, prev = rows.get("Current"), rows.get("Previous")
        diff, mf = rows.get("Difference"), rows.get("Multiplying Factor")
        if cur and prev and diff:
            for col in ("kwh", "rkvah_lag", "rkvah_lead"):
                c, p, d = cur[col], prev[col], diff[col]
                m = (mf or {}).get(col) or 1.0
                if None not in (c, p, d) and abs((c - p) * m - d) > 0.05:
                    w.append(f"Meter table, {col}: (current - previous) x MF = {round((c - p) * m, 2)}, but difference is {d}")

    for size in result.get("page_sizes", [])[:2]:
        if abs(size[0] - PAGE_SIZE[0]) > 3 or abs(size[1] - PAGE_SIZE[1]) > 3:
            w.append(f"Page size is {size[0]:.0f} x {size[1]:.0f}, but the boxes were built for "
                     f"{PAGE_SIZE[0]} x {PAGE_SIZE[1]}. Values will not line up.")
            break

    for tbl in result["tables"]:
        if not tbl["rows"]:
            w.append(f"Table '{tbl['title']}' returned no rows.")
    return w
