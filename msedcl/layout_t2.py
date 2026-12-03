"""
Type 2 bill: every label is plain English (template "CB 6.2.5 EB", 3 pages, page 3 blank).

Coordinates are PyMuPDF points: origin top-left, y grows downward, page = 555 x 802.

Three kinds of data live here:
  * FIELDS   - single values in a fixed box (the box covers only the value, not the label)
  * CHARGES  - the right-hand column of "BILLING DETAILS". Each row is found by its label
               word, because that column differs between consumer categories
  * tables   - rows are found by content in the extractor; only the columns are fixed here
"""
from __future__ import annotations

from .layout import Field, F

TEMPLATE_VERSION = "CB 6.2.5 EB"
PAGE_SIZE = (555, 802)

SECTION_ORDER = [
    "Header", "Consumer", "Payment Summary", "Connection & Load", "Deposits",
    "Demand & Power Factor", "Charges", "Bill Totals", "Solar Summary", "Notes", "Bank Details",
]

# Fields that are legitimately blank on many bills (so blank is not a warning).
OPTIONAL = {"village", "pan", "gstin_consumer"}

FIELDS = [
    # ---------------------------------------------------------------- Header
    F("Header", "template_version", "Template version", 0, (515, 2, 560, 12), "text"),
    F("Header", "bill_month", "Bill month", 0, (420, 42, 490, 56), "month"),
    F("Header", "gstin_mseb", "MSEDCL GSTIN", 0, (174, 57, 245, 68), "text"),
    F("Header", "hsn_code", "HSN code", 0, (408, 57, 445, 68), "text"),
    F("Header", "circle", "Circle", 0, (15, 68, 125, 81), "text"),
    F("Header", "division", "Division", 0, (128, 68, 256, 81), "text"),
    F("Header", "sub_division", "Sub-division", 0, (262, 68, 386, 81), "text"),
    F("Header", "bu", "BU", 0, (390, 68, 432, 81), "text"),
    F("Header", "bill_no", "Bill no.", 0, (462, 68, 540, 81), "tag"),

    # -------------------------------------------------------------- Consumer
    F("Consumer", "consumer_number", "Consumer number", 0, (88, 82, 150, 96), "text"),
    F("Consumer", "consumer_name", "Consumer name", 0, (88, 96, 300, 110), "text"),
    F("Consumer", "address", "Address", 0, (88, 111, 300, 148), "text"),
    F("Consumer", "village", "Village", 0, (48, 174, 205, 187), "text"),
    F("Consumer", "pin_code", "Pin code", 0, (245, 174, 295, 187), "text"),
    F("Consumer", "email", "Email", 0, (48, 191, 150, 204), "text"),
    F("Consumer", "mobile", "Mobile (masked)", 0, (66, 205, 115, 218), "text"),
    F("Consumer", "tariff", "Tariff", 0, (236, 191, 290, 204), "text"),
    F("Consumer", "category", "Category", 0, (68, 275, 118, 288), "text"),
    F("Consumer", "activity", "Activity", 0, (53, 244, 245, 257), "text"),
    F("Consumer", "scale_sector", "Scale / sector", 0, (400, 174, 520, 187), "text"),
    F("Consumer", "supply_at", "Supply at", 0, (68, 289, 82, 302), "text"),

    # ------------------------------------------------------ Payment summary
    F("Payment Summary", "bill_date", "Bill date", 0, (392, 81, 440, 93), "date"),
    F("Payment Summary", "due_date", "Due date", 0, (392, 93, 440, 105), "date"),
    F("Payment Summary", "amount_due", "Amount due (Rs)", 0, (470, 84, 535, 106), "num"),
    F("Payment Summary", "prompt_date", "Prompt-payment date (if paid up to)", 0, (392, 111, 440, 123), "date"),
    F("Payment Summary", "amount_if_prompt", "Amount if paid by prompt date (Rs)", 0, (470, 108, 535, 128), "num"),
    F("Payment Summary", "late_date", "Late-payment date (if paid after)", 0, (392, 131, 440, 143), "date"),
    F("Payment Summary", "amount_if_late", "Amount if paid after due date (Rs)", 0, (470, 131, 535, 152), "num"),
    F("Payment Summary", "last_receipt_date", "Last receipt date", 0, (400, 148, 455, 160), "date"),
    F("Payment Summary", "last_month_payment", "Last month payment (Rs)", 0, (400, 161, 440, 175), "num"),
    F("Payment Summary", "prompt_discount_amount", "Prompt discount if paid on time (Rs)", 1, (113, 525, 142, 538), "num"),
    F("Payment Summary", "qr_valid_upto", "UPI QR code valid up to", 0, (285, 415.5, 470, 428), "date"),

    # ------------------------------------------------------ Connection & load
    F("Connection & Load", "solar_agreement_date", "Solar agreement date", 0, (245, 161, 295, 175), "date"),
    F("Connection & Load", "pc_mr_route_seq", "PC-MR-Route-Seq", 0, (453, 191, 520, 204), "text"),
    F("Connection & Load", "meter_no", "Meter number", 0, (253, 205, 312, 218), "text"),
    F("Connection & Load", "dtc_code", "DTC code", 0, (415, 205, 452, 218), "text"),
    F("Connection & Load", "sanctioned_load_kw", "Sanctioned load (kW)", 0, (104, 218, 128, 231), "num"),
    F("Connection & Load", "connected_load_kw", "Connected load (kW)", 0, (292, 218, 316, 231), "num"),
    F("Connection & Load", "contract_demand_kva", "Contract demand (kVA)", 0, (468, 218, 495, 231), "num"),
    F("Connection & Load", "solar_capacity_kw", "Solar generation capacity (kW)", 0, (158, 231, 182, 244), "num"),
    F("Connection & Load", "tod_flag", "TOD / Non-TOD", 0, (273, 231, 295, 244), "text"),
    F("Connection & Load", "urban_rural", "Urban / Rural flag", 0, (441, 231, 452, 244), "text"),
    F("Connection & Load", "date_of_connection", "Date of connection", 0, (100, 261, 145, 274), "date"),
    F("Connection & Load", "pan", "PAN", 0, (233, 261, 380, 274), "text"),
    F("Connection & Load", "gstin_consumer", "Consumer GSTIN", 0, (240, 275, 380, 288), "text"),
    F("Connection & Load", "elec_duty_code", "Electricity duty code", 0, (255, 289, 268, 302), "text"),
    F("Connection & Load", "part", "Part", 0, (278, 289, 311, 302), "text"),
    F("Connection & Load", "reader_name", "Meter reader", 0, (360, 289, 386, 302), "text"),

    # -------------------------------------------------------------- Deposits
    F("Deposits", "security_deposit_held", "Security deposit held (Rs)", 0, (132, 302, 175, 315), "num"),
    F("Deposits", "addl_sd_demanded", "Additional S.D. demanded (Rs)", 0, (312, 302, 334, 315), "num"),
    F("Deposits", "sd_arrears", "S.D. arrears (Rs)", 0, (88, 314, 110, 327), "num"),

    # ------------------------------------------------ Demand & power factor
    F("Demand & Power Factor", "billed_demand_kva", "Billed demand (kVA)", 1, (124, 196, 138, 209), "num"),
    F("Demand & Power Factor", "demand_rate", "Demand rate (Rs/kVA)", 1, (246, 196, 275, 209), "num"),
    F("Demand & Power Factor", "assessed_pf", "Assessed P.F.", 1, (246, 210, 275, 223), "num"),
    F("Demand & Power Factor", "billed_pf", "Billed P.F.", 1, (109, 224, 138, 237), "num"),

    # ------------------------------------------------------------ Bill totals
    F("Bill Totals", "amount_in_words", "Amount in words", 1, (108, 461, 300, 475), "text"),

    # ---------------------------------------------------------- Solar summary
    F("Solar Summary", "rooftop_solar", "Rooftop solar units (note)", 1, (100, 516, 545, 531), "kv"),
    F("Solar Summary", "offset_units", "Offset (units)", 1, (95, 747, 122, 761), "num"),
    F("Solar Summary", "previous_banked", "Previous banked", 1, (226, 747, 246, 761), "num"),
    F("Solar Summary", "current_banked", "Current banked", 1, (370, 747, 390, 761), "num"),
    F("Solar Summary", "billed_units", "Billed units", 1, (487, 747, 517, 762), "num"),
    F("Solar Summary", "generation_previous_reading", "Generation previous reading", 1, (455, 669, 490, 682), "num"),
    F("Solar Summary", "generation_current_reading", "Generation current reading", 1, (497, 669, 532, 682), "num"),
    F("Solar Summary", "generation_units", "Generation units (total)", 1, (490, 729, 525, 743), "num"),

    # ----------------------------------------------------------------- Notes
    F("Notes", "solar_grid_support_charges", "Solar grid support charges (Rs)", 1, (158, 497, 200, 510), "num"),
    F("Notes", "tose_rise_paise", "Tax on sale rise (paise/unit)", 1, (237, 507, 256, 520), "num"),

    # ------------------------------------------------------------ Bank details
    F("Bank Details", "beneficiary_account_no", "Beneficiary account no.", 0, (85, 531, 175, 544), "text"),
    F("Bank Details", "ifsc_code", "IFSC code", 0, (43, 544, 90, 553), "text"),
]

# ------------------------------------------------------------------ Charges
# Right-hand column of BILLING DETAILS (page 2). Each row starts with a label word at
# x = 305, which is how the row is found. (section, key, English label, first word of the label)
CHARGE_X = (302, 309)        # label words start here
CHARGE_Y = (188, 482)
AMOUNT_X = (480, 545)        # the amount sits here, right-aligned

CHARGES = [
    ("Charges", "demand_charges", "Demand charges", "Demand"),
    ("Charges", "wheeling_charge", "Wheeling charge", "Wheeling"),
    ("Charges", "energy_charges", "Energy charges", "Energy"),
    ("Charges", "tod_tariff_ec", "TOD tariff EC", "TOD"),
    ("Charges", "fac_charge", "Fuel adjustment charge (FAC)", "FAC"),
    ("Charges", "electricity_duty", "Electricity duty", "Electricity"),
    ("Charges", "other_charges", "Other charges", "Other"),
    ("Charges", "tax_on_sale", "Tax on sale", "Tax"),
    ("Charges", "pf_penal_incentive", "P.F. penal charges / incentive", "P.F.Penal"),
    ("Charges", "excess_demand_charges", "Charges for excess demand", "Charges"),
    ("Bill Totals", "debit_bill_adjustment", "Debit bill adjustment", "Debit"),
    ("Bill Totals", "total_current_bill", "Total current bill", "TOTAL"),
    ("Bill Totals", "current_interest", "Current interest", "Current"),
    ("Bill Totals", "principal_arrears", "Principal arrears", "Principal"),
    ("Bill Totals", "interest_arrears", "Interest arrears", "Interest"),
    ("Bill Totals", "total_bill_rounded", "Total bill amount (rounded)", "Total"),
    ("Bill Totals", "delayed_payment_charges", "Delayed payment charges", "Delayed"),
    ("Bill Totals", "payable_after", "Amount payable after due date (rounded)", "Amount"),
]

# Extra values printed on the same row as a charge: charge key -> [(key, label, x-range, kind)]
ROW_EXTRAS = {
    "wheeling_charge": [("wheeling_rate", "Wheeling rate (Rs/unit)", (380, 410), "num")],
    "fac_charge": [("fac_rate_paise", "FAC rate (paise/unit)", (333, 360), "num")],
    "tax_on_sale": [("tax_on_sale_rate_paise", "Tax on sale rate (paise/unit)", (362, 390), "num")],
    "current_interest": [("interest_as_of", "Interest as of", (392, 440), "date")],
    "payable_after": [("payable_after_date", "Payable-after date", (412, 460), "date")],
}
EXTRA_SECTION = {"wheeling_rate": "Charges", "fac_rate_paise": "Charges", "tax_on_sale_rate_paise": "Charges",
                 "interest_as_of": "Bill Totals", "payable_after_date": "Bill Totals"}

# ------------------------------------------------------------------- Tables
# (key, header, (x0, x1), kind): the columns. Rows are found by content.
CONSUMPTION_ROWS = {
    "Current": "Current", "Previous": "Previous", "Difference": "Difference",
    "Multiplying": "Multiplying Factor", "Consumption": "Consumption",
    "Add": "Add if L.T. Metering", "Adjustment": "Adjustment Solar",
    "Assessed": "Assessed Consumption", "Total": "Total Consumption",
}
CONSUMPTION_COLS = [
    ("date", "reading date", (55, 105), "date"),
    ("kwh", "KWH", (130, 190), "num"),
    ("kvah", "KVAH", (195, 255), "num"),
    ("rkvah_lag", "RKVAH (LAG)", (270, 325), "num"),
    ("rkvah_lead", "RKVAH (LEAD)", (350, 400), "num"),
    ("kw_md", "KW (MD)", (430, 470), "num"),
    ("kva_md", "KVA (MD)", (500, 540), "num"),
]

CATEGORY_COLS = [
    ("units", "units", (110, 165), "num"),
    ("rate", "rate", (180, 215), "num"),
    ("charges", "charges (Rs)", (235, 285), "num"),
]

ED_COLS = [
    ("on_amount", "E.D. on (Rs)", (40, 90), "num"),
    ("rate_percent", "rate %", (115, 150), "num"),
    ("amount", "amount (Rs)", (215, 260), "num"),
]

TOD_COLS = [
    ("rate", "rate", (100, 142), "num"),
    ("units", "units", (150, 195), "num"),
    ("demand", "demand", (205, 240), "num"),
    ("charges", "charges (Rs)", (250, 300), "num"),
]

HISTORY_COLS = [
    ("units", "units", (85, 118), "num"),
    ("demand", "demand", (170, 190), "num"),
    ("amount", "amount (Rs)", (200, 246), "num"),
]

RECEIPT_COLS = [("amount", "amount (Rs)", (505, 540), "num")]

SOLAR_COLS = [
    ("import_current", "imp cur", (85, 122), "num"),
    ("import_previous", "imp prev", (128, 170), "num"),
    ("import_adjust", "imp adj", (185, 215), "num"),
    ("import_units", "imp units", (232, 265), "num"),
    ("export_current", "exp cur", (280, 316), "num"),
    ("export_previous", "exp prev", (322, 358), "num"),
    ("export_adjust", "exp adj", (380, 408), "num"),
    ("export_units", "exp units", (424, 454), "num"),
]
