#!/usr/bin/env python3
"""
Accuracy check against the sample bill. Expected values were transcribed by eye
from the rendered sample PDF, independent of the extractor's output.

    python tests/check_sample.py [path/to/bill.pdf]
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from msedcl.extractor import extract  # noqa: E402

PDF = sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "samples" / "Type1_Sample_410018119505.pdf")

EXPECTED_FIELDS = {
    "template_version": "CB 6.3.10 EB", "bill_no": "000003530929523", "gstin": "27AAECM2933K1ZB",
    "consumer_name": "MILAN CHANDRAKANT KALE",
    "address": "HO.NO. 700; PL.NO. 5-A; FL.NO. 101&102CHANDRAKUNJ APPT. TILAK NAGAR 440010",
    "mobile_masked": "98xxxxxx39", "bill_date": "2026-10-10", "bill_amount": 1130.0,
    "due_date": "2026-10-30", "amount_after_due_date": 1150.0,
    "consumer_number": "410018119505", "billing_unit": "4681/SHANKAR NAGAR S/DN./NAGPUR",
    "tariff_code": "92/LT I Res 3-Phase", "pole_no": "000B/256", "pc_route_dc": "1/03/6473/0610/4681140",
    "meter_no": "039AW1467317", "reading_group": "E1", "solar_agreement_date": "2025-04-09",
    "supply_date": "2015-01-09", "sanctioned_load_kw": 5.64, "security_deposit": 6010.0,
    "current_reading_date": "2026-10-03", "previous_reading_date": "2026-09-01",
    "current_reading": 4949, "previous_reading": 4573, "multiplying_factor": 1.0, "net_units": 92,
    "solar_adjusted_units": 0, "total_consumption": 92,
    "export_offset_solar": 284, "bank_solar_units": 0, "prev_bank_units": 0,
    "rooftop_solar": {"export": 284, "import": 376, "adjusted": 284, "bank": 0},
    "usage_same_month_prev_year": 0, "usage_this_month": 92,
    "slip_prompt_date": "2026-10-19", "slip_prompt_amount": 1120.0,
    "slip_due_date": "2026-10-30", "slip_due_amount": 1130.0,
    "fixed_charge": 445.0, "energy_charge": 364.32, "wheeling_charge": 147.20,
    "wheeling_rate_per_unit": 1.60, "fuel_adjustment_charge": 23.0, "electricity_duty": 156.72,
    "electricity_duty_percent": 16.0, "tax_on_sale": 0.0, "other_charges": 0.0,
    "current_bill_total": 1136.24, "interest": 0.0, "net_arrears": 10.59, "adjustment_amount": -13.39,
    "interest_arrears": 0.0, "total_arrears": -2.80, "net_bill_amount": 1133.44, "rounded_bill_amount": 1130.0,
    "prompt_payment_date": "2026-10-19", "prompt_payment_amount": 1120.0, "prompt_discount": 9.80,
    "payment_considered_upto": "2026-10-07", "last_receipt_date": "2026-09-17",
    "last_receipt_amount": 1230.0, "delayed_payment_charge": 14.20,
    "tariff_order_effective": "2026-04-01", "fixed_charge_slab_rs": 435,
    "digital_payment_discount": 2.45, "prev_prompt_discount": 10.71, "prev_digital_discount": 2.68,
}

EXPECTED_METER = {
    "import": (4949, 4573, 1.0, 376), "export": (4864, 4580, 1.0, 284), "generation": (5193, 4909, 1.0, 284),
}
EXPECTED_HISTORY = [  # month, import, export, generation
    ("2026-09", 310, 204, 228), ("2026-08", 351, 199, 325), ("2026-07", 338, 301, 345),
    ("2026-06", 560, 450, 450), ("2026-05", 444, 465, 465), ("2026-04", 216, 28, 28),
    ("2026-03", 145, 290, 301), ("2026-02", 130, 263, 270), ("2026-01", 112, 264, 267),
    ("2025-12", 116, 281, 285), ("2025-11", 175, 258, 262),
]
EXPECTED_PAYMENTS = [
    ("2026-09-17", 1230.0), ("2026-08-26", 1930.0), ("2026-07-21", 760.0),
    ("2026-06-19", 980.0), ("2026-05-19", 550.0), ("2026-04-20", 50.0),
]
EXPECTED_SLABS = [
    ("0-100", 3.96, 0.25), ("101-300", 10.80, 0.50), ("301-500", 15.03, 0.65),
    ("501-1000", 17.53, 0.70), (">1000", 17.53, 0.70),
]


def same(a, b):
    if isinstance(a, float) or isinstance(b, float):
        return a is not None and b is not None and abs(a - b) < 1e-6
    return a == b


def main():
    r = extract(PDF)
    ok = total = 0
    fails = []

    def check(name, got, want):
        nonlocal ok, total
        total += 1
        if same(got, want):
            ok += 1
        else:
            fails.append((name, got, want))

    for k, want in EXPECTED_FIELDS.items():
        check(k, r["fields"].get(k), want)
    for row, want in EXPECTED_METER.items():
        d = r["meter_readings"][row]
        got = (d["current_reading"], d["previous_reading"], d["mf"], d["consumption"])
        for name, g, w in zip(("current", "previous", "mf", "consumption"), got, want):
            check(f"meter.{row}.{name}", g, w)
    for i, want in enumerate(EXPECTED_HISTORY):
        h = r["monthly_history"][i]
        for name, g, w in zip(("month", "import", "export", "generation"),
                              (h["month"], h["import"], h["export"], h["generation"]), want):
            check(f"history[{i}].{name}", g, w)
    check("payment_history.rows", len(r["payment_history"]), len(EXPECTED_PAYMENTS))
    for i, want in enumerate(EXPECTED_PAYMENTS):
        p = r["payment_history"][i] if i < len(r["payment_history"]) else {}
        check(f"payments[{i}].date", p.get("receipt_date"), want[0])
        check(f"payments[{i}].paid", p.get("paid"), want[1])
    for i, want in enumerate(EXPECTED_SLABS):
        s = r["tariff_slabs"][i]
        check(f"slab[{i}].label", s["slab"], want[0])
        check(f"slab[{i}].energy", s["energy_rate"], want[1])
        check(f"slab[{i}].fac", s["fac_rate"], want[2])

    print(f"Values correct: {ok}/{total}  ({100 * ok / total:.1f}%)")
    for name, got, want in fails:
        print(f"  FAIL {name}: got {got!r}, expected {want!r}")
    print("Consistency warnings:", r["warnings"] or "none")
    sys.exit(0 if not fails else 1)


if __name__ == "__main__":
    main()
