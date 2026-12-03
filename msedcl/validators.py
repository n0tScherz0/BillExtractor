"""Cheap consistency checks. If the template shifts, these fire first."""
from __future__ import annotations

from .layout import PAGE_SIZE, TEMPLATE_VERSION


def validate(result: dict) -> list:
    f = result["fields"]
    w = []
    g = f.get

    if g("template_version") != TEMPLATE_VERSION:
        w.append(f"Template version is {g('template_version')!r}, layout was built for "
                 f"{TEMPLATE_VERSION!r}. Boxes may be misaligned.")

    missing = [k for k, v in f.items() if v is None]
    if missing:
        w.append(f"No value found for: {', '.join(missing)}")

    parts = ["fixed_charge", "energy_charge", "wheeling_charge", "fuel_adjustment_charge",
             "electricity_duty", "tax_on_sale", "other_charges"]
    if all(g(k) is not None for k in parts + ["current_bill_total"]):
        s = round(sum(g(k) for k in parts), 2)
        if abs(s - g("current_bill_total")) > 0.05:
            w.append(f"Charges add up to {s}, but current_bill_total is {g('current_bill_total')}")

    if None not in (g("current_bill_total"), g("total_arrears"), g("net_bill_amount")):
        s = round(g("current_bill_total") + g("total_arrears"), 2)
        if abs(s - g("net_bill_amount")) > 0.05:
            w.append(f"current_bill_total + total_arrears = {s}, but net_bill_amount is {g('net_bill_amount')}")

    need = ("current_reading", "previous_reading", "multiplying_factor", "export_offset_solar", "net_units")
    if all(g(k) is not None for k in need):
        s = (g("current_reading") - g("previous_reading")) * g("multiplying_factor") - g("export_offset_solar")
        if abs(s - g("net_units")) > 0.01:
            w.append(f"(current - previous) x MF - solar offset = {s}, but net_units is {g('net_units')}")

    if None not in (g("bill_amount"), g("rounded_bill_amount")) and g("bill_amount") != g("rounded_bill_amount"):
        w.append("bill_amount (page 1) differs from rounded_bill_amount (page 2)")

    # The bill prints several values twice (header / footer slip / page 2). Copies must agree.
    for a, b in (("due_date", "slip_due_date"), ("bill_amount", "slip_due_amount"),
                 ("prompt_payment_date", "slip_prompt_date"),
                 ("prompt_payment_amount", "slip_prompt_amount")):
        if g(a) is not None and g(b) is not None and g(a) != g(b):
            w.append(f"{a} ({g(a)}) differs from its second copy {b} ({g(b)})")

    for row, d in result["meter_readings"].items():
        cur, prev, mf, used = (d.get(k) for k in ("current_reading", "previous_reading", "mf", "consumption"))
        if None not in (cur, prev, mf, used) and cur >= prev and abs((cur - prev) * mf - used) > 0.01:
            w.append(f"Meter table, {row}: (current - previous) x MF = {round((cur - prev) * mf, 2)}, "
                     f"but consumption is {used}")

    solar = g("rooftop_solar") or {}
    for name in ("import", "export"):
        a = solar.get(name)
        b = result["meter_readings"].get(name, {}).get("consumption")
        if a is not None and b is not None and a != b:
            w.append(f"Rooftop solar note says {name}={a}, but the meter table says {b}")

    for size in result.get("page_sizes", [])[:2]:
        if abs(size[0] - PAGE_SIZE[0]) > 3 or abs(size[1] - PAGE_SIZE[1]) > 3:
            w.append(f"Page size is {size[0]:.0f} x {size[1]:.0f}, but the boxes were built for "
                     f"{PAGE_SIZE[0]} x {PAGE_SIZE[1]}. Values will not line up.")
            break

    w.extend(result.get("history_notes", []))
    return w
