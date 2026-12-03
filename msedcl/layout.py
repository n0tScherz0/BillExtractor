"""
Fixed coordinates + pre-translated English labels for the MSEDCL bill template.

Coordinates are PyMuPDF points: origin top-left, y grows downward, page = 575 x 822.
Calibrated on template version "CB 6.3.10 EB" (2-page bill).

Marathi labels are pre-translated in the trailing comments, so nothing is
translated at run time. The Marathi text itself is never read: it is drawn with
a legacy font and extracts as garbage.
"""
from __future__ import annotations

from dataclasses import dataclass

TEMPLATE_VERSION = "CB 6.3.10 EB"
PAGE_SIZE = (575, 822)  # points; every box below was measured on this page size


@dataclass(frozen=True)
class Field:
    section: str
    key: str      # machine name
    label: str    # English label
    page: int     # 0-based
    rect: tuple   # (x0, y0, x1, y1)
    kind: str     # "text" | "num" | "date" | "kv"


def F(section, key, label, page, rect, kind):
    return Field(section, key, label, page, rect, kind)


# Right-aligned amounts get extra room on the left so longer numbers still fit.
FIELDS = [
    # ------------------------------------------------------------ Header
    F("Header", "template_version", "Template version", 0, (500, 46, 541, 55), "text"),
    F("Header", "bill_no", "Bill no. (GGN)", 0, (70, 50, 145, 62), "text"),
    F("Header", "gstin", "GSTIN", 0, (426, 56, 532, 68), "text"),
    F("Header", "consumer_name", "Consumer name", 0, (12, 79, 330, 93), "text"),
    F("Header", "address", "Address", 0, (12, 93, 420, 118), "text"),
    F("Header", "mobile_masked", "Mobile (masked)", 0, (214, 66, 265, 81), "text"),            # मोबाईल/ईमेल
    F("Header", "bill_date", "Bill date", 0, (515, 72, 570, 84), "date"),                       # देयक दिनांक
    F("Header", "bill_amount", "Bill amount (Rs)", 0, (515, 90, 571, 101), "num"),              # देयक रक्कम रु
    F("Header", "due_date", "Due date", 0, (515, 110, 570, 122), "date"),                       # देय दिनांक
    F("Header", "amount_after_due_date", "Amount after due date (Rs)", 0, (515, 125, 571, 137), "num"),  # या तारखे नंतर भरल्यास

    # ------------------------------------------------- Consumer & Meter
    # Read from the footer slip: the header copy is double-printed and comes out interleaved.
    F("Consumer & Meter", "consumer_number", "Consumer number", 0, (170, 686, 236, 703), "text"),         # ग्राहक क्रमांक
    F("Consumer & Meter", "billing_unit", "Billing unit", 0, (68, 163, 282, 178), "text"),                # बिलिंग युनिट
    F("Consumer & Meter", "tariff_code", "Tariff code", 0, (68, 176, 215, 190), "text"),                  # दर संकेत
    F("Consumer & Meter", "pole_no", "Pole number", 0, (74, 191, 262, 203), "text"),                      # पोल क्रमांक
    F("Consumer & Meter", "pc_route_dc", "PC / route-seq / DTC", 0, (136, 200, 235, 214), "text"),        # पी.सी./चक्र+मार्ग-क्रम/डि.टी.सी.
    F("Consumer & Meter", "meter_no", "Meter number", 0, (69, 212, 140, 226), "text"),                    # मीटर क्रमांक
    F("Consumer & Meter", "reading_group", "Reading group", 0, (75, 227, 262, 238), "text"),               # रिंडिंग ग्रुप
    F("Consumer & Meter", "solar_agreement_date", "Solar agreement date", 0, (356, 152, 405, 164), "date"),
    F("Consumer & Meter", "supply_date", "Supply date", 0, (356, 165, 405, 177), "date"),                 # पुरवठा दिनांक
    F("Consumer & Meter", "sanctioned_load_kw", "Sanctioned load (kW)", 0, (356, 178, 380, 190), "num"),  # मंजुर भार
    F("Consumer & Meter", "security_deposit", "Security deposit (Rs)", 0, (356, 190, 395, 203), "num"),   # सुरक्षा ठेव जमा
    F("Consumer & Meter", "current_reading_date", "Current reading date", 0, (356, 201, 405, 214), "date"),   # चालू रिडिंग दिनांक
    F("Consumer & Meter", "previous_reading_date", "Previous reading date", 0, (356, 216, 405, 229), "date"), # मागील रिडिंग दिनांक

    # --------------------------------------------------- Reading summary
    F("Reading Summary", "current_reading", "Current reading", 0, (22, 277, 52, 289), "num"),             # चालू रिडिंग
    F("Reading Summary", "previous_reading", "Previous reading", 0, (88, 277, 116, 289), "num"),          # मागील रिडिंग
    F("Reading Summary", "multiplying_factor", "Multiplying factor", 0, (158, 277, 182, 289), "num"),     # गुणक अवयव
    F("Reading Summary", "net_units", "Net billed units", 0, (226, 277, 245, 289), "num"),                # युनिट (= import - solar offset)
    F("Reading Summary", "solar_adjusted_units", "Adjusted units", 0, (296, 277, 310, 289), "num"),       # समा. युनिट
    F("Reading Summary", "total_consumption", "Total consumption", 0, (362, 277, 380, 289), "num"),       # एकूण वापर

    # ---------------------------------------------------------- Solar
    F("Solar", "export_offset_solar", "Export offset (solar)", 0, (26, 425, 49, 438), "num"),
    F("Solar", "bank_solar_units", "Bank solar units", 0, (105, 425, 118, 438), "num"),
    F("Solar", "prev_bank_units", "Previous bank units", 0, (189, 425, 202, 438), "num"),
    F("Solar", "rooftop_solar", "Rooftop solar (note on p.2)", 1, (78, 391, 234, 404), "kv"),

    # ------------------------------------------------- Yearly usage box
    F("Usage Box", "usage_same_month_prev_year", "Usage, same month last year", 0, (530, 406, 550, 417), "num"),               # वीज वापर / ऑक्टोबर 2025
    F("Usage Box", "usage_this_month", "Usage, this month", 0, (530, 416, 550, 428), "num"),               # ऑक्टोबर 2026

    # ------------------------------------------------ Footer pay slip
    F("Payment Slip", "slip_prompt_date", "Prompt-payment date", 0, (436, 691, 478, 702), "date"),         # या तारखे पर्यंत भरल्यास
    F("Payment Slip", "slip_prompt_amount", "Prompt-payment amount (Rs)", 0, (526, 690, 562, 702), "num"),
    F("Payment Slip", "slip_due_date", "Due date", 0, (80, 709, 128, 721), "date"),                        # अंतिम तारीख
    F("Payment Slip", "slip_due_amount", "Due amount (Rs)", 0, (211, 709, 247, 721), "num"),

    # ------------------------------------------------- Bill breakdown
    F("Bill Breakdown", "fixed_charge", "Fixed charge", 1, (490, 39, 556, 51), "num"),                     # स्थिर आकार
    F("Bill Breakdown", "energy_charge", "Energy charge", 1, (490, 51, 556, 63), "num"),                   # वीज आकार
    F("Bill Breakdown", "wheeling_charge", "Wheeling charge", 1, (490, 62, 556, 74), "num"),               # वहन आकार
    F("Bill Breakdown", "wheeling_rate_per_unit", "Wheeling rate (Rs/unit)", 1, (396, 62, 422, 74), "num"),
    F("Bill Breakdown", "fuel_adjustment_charge", "Fuel adjustment charge", 1, (490, 75, 556, 87), "num"),   # इंधन समायोजन आकार
    F("Bill Breakdown", "electricity_duty", "Electricity duty", 1, (490, 87, 556, 99), "num"),             # वीज शुल्क
    F("Bill Breakdown", "electricity_duty_percent", "Electricity duty (%)", 1, (388, 86, 425, 98), "num"),
    F("Bill Breakdown", "tax_on_sale", "Tax on sale (paise/unit)", 1, (490, 98, 556, 110), "num"),         # वीज विक्री कर
    F("Bill Breakdown", "other_charges", "Other charges", 1, (490, 122, 556, 135), "num"),                 # इतर आकार
    F("Bill Breakdown", "current_bill_total", "Current bill total", 1, (490, 135, 556, 148), "num"),       # चालू वीज देयक
    F("Bill Breakdown", "interest", "Interest", 1, (490, 148, 556, 160), "num"),                           # व्याज
    F("Bill Breakdown", "net_arrears", "Net arrears / credit", 1, (490, 160, 556, 173), "num"),            # निव्वळ थकबाकी/जमा
    F("Bill Breakdown", "adjustment_amount", "Adjustment amount", 1, (490, 173, 556, 185), "num"),         # समायोजीत रक्कम
    F("Bill Breakdown", "interest_arrears", "Interest arrears", 1, (490, 185, 556, 197), "num"),           # व्याजाची थकबाकी
    F("Bill Breakdown", "total_arrears", "Total arrears / credit", 1, (490, 197, 556, 211), "num"),        # एकूण थकबाकी/जमा
    F("Bill Breakdown", "net_bill_amount", "Net bill amount", 1, (490, 211, 556, 224), "num"),             # देयकाची निव्वळ रक्कम
    F("Bill Breakdown", "rounded_bill_amount", "Rounded bill amount", 1, (490, 224, 556, 237), "num"),     # पूर्णांक देयक

    # ------------------------------------------------- Payment terms
    F("Payment Terms", "prompt_payment_date", "Prompt-payment date", 1, (344, 244, 399, 257), "date"),     # या तारखे पर्यंत
    F("Payment Terms", "prompt_payment_amount", "Prompt-payment amount (Rs)", 1, (505, 244, 556, 257), "num"),
    F("Payment Terms", "prompt_discount", "Prompt-payment discount (Rs)", 1, (446, 256, 470, 269), "num"),
    F("Payment Terms", "payment_considered_upto", "Payments considered up to", 1, (396, 279, 440, 290), "date"),  # देयक भरणा .. पर्यंत विचारात
    F("Payment Terms", "last_receipt_date", "Last receipt date", 1, (444, 298, 488, 309), "date"),         # मागील पावतीचा दिनांक
    F("Payment Terms", "last_receipt_amount", "Last receipt amount (Rs)", 1, (512, 298, 552, 311), "num"),
    F("Payment Terms", "delayed_payment_charge", "Delayed-payment charge (Rs)", 1, (526, 330, 556, 341), "num"),  # विलंब आकार

    # --------------------------------------------- Tariff & discounts
    F("Tariff & Discounts", "tariff_order_effective", "Tariff order effective from", 1, (46, 297, 84, 308), "date"),
    F("Tariff & Discounts", "fixed_charge_slab_rs", "Fixed charge slab (Rs, up to 10 kW)", 1, (27, 340, 46, 351), "num"),
    F("Tariff & Discounts", "digital_payment_discount", "Digital payment discount (Rs)", 1, (228, 401, 246, 414), "num"),
    F("Tariff & Discounts", "prev_prompt_discount", "Previous prompt-payment discount", 1, (79, 421, 99, 434), "num"),   # मागील तत्पर भरणा सूट
    F("Tariff & Discounts", "prev_digital_discount", "Previous digital discount", 1, (90, 431, 108, 444), "num"),       # मागील डिजिटल भरणा सूट
]

SECTION_ORDER = []
for _f in FIELDS:
    if _f.section not in SECTION_ORDER:
        SECTION_ORDER.append(_f.section)

# --------------------------------------------------------------- Tables
# Meter readings table (page 1)
# Rows are found by their English row names, so a bill without the Export / Generation
# rows (no solar) simply returns fewer rows. Only the columns are fixed.
METER_ROWS = ("import", "export", "generation")
METER_LABEL_X = (8, 64)
METER_REGION_Y = (362, 410)
METER_COLS = {
    "current_reading": (66, 96),
    "previous_reading": (116, 144),
    "mf": (152, 177),
    "consumption": (192, 214),
}

# Monthly history (page 1). Rows are found by their "<month>-<year>" labels, newest first,
# so any number of rows (and small vertical shifts) work. Only the columns are fixed.
HIST_REGION_Y = (345, 515)
HIST_COLS = {"import": (308, 332), "export": (349, 372), "generation": (387, 410)}

# Month-label column of the history table. The Marathi month names are legacy-font
# text, so each is matched to a month number by its extracted token (the text before
# the "-YYYY" suffix). Tokens recorded from template CB 6.3.10 EB.
HIST_LABEL_X = (240, 292)
MONTH_TOKENS = {
    '\xb2\xee\xee\xc6\xee\xfa\xd2\xee\xee\xcf\xf3': 1,  # जानेवारी (January)
    '\xf6\xfa\xf8\xc9\xee\xe8\xf5\xd2\xee\xee\xcf\xf3': 2,  # फेब्रुवारी (February)
    '\xcb\xee\xee\xb0\xee\xec': 3,  # मार्च (March)
    '\xa7\xc7\xee\xe8\xf3\xd1\xee': 4,  # एप्रिल (April)
    '\xcb\xee\xfa': 5,  # मे (May)
    '\xb2\xee\xf5\xc6\xee': 6,  # जून (June)
    '\xb2\xee\xf5\xd1\xee\xfb': 7,  # जुलै (July)
    '\xa4\xee\xfd\xac\xee\xd6\xb6': 8,  # ऑगस्ट (August)
    '\xd6\xee\xc7\xb6\xfa\xfc\xfe\xc9\xee\xcf': 9,  # सप्टेंबर (September)
    '\xa4\xee\xfd\xa9\xb6\xfe\xee\xfa\xc9\xee\xcf': 10,  # ऑक्टोबर (October)
    '\xc6\xee\xee\xfa\xd2\xd9\xfa\xfc\xc9\xee\xcf': 11,  # नोव्हेंबर (November)
    '\xef\xb8\xfe\xd6\xee\xfa\xfc\xc9\xee\xcf': 12,  # डिसेंबर (December)
}

# Payment history (page 2). Rows are found by the receipt dates in the date column.
PAY_REGION_Y = (366, 520)
PAY_COLS = {"receipt_date": (436, 476), "paid": (518, 552)}

# Tariff slabs (page 2)
SLAB_LABELS = ["0-100", "101-300", "301-500", "501-1000", ">1000"]
SLAB_X = [(153, 176), (186, 217), (222, 254), (257, 293), (299, 325)]
SLAB_ROWS = {"energy_rate": (331, 343), "fac_rate": (347, 358)}


def tariff_cells():
    for label, (x0, x1) in zip(SLAB_LABELS, SLAB_X):
        for name, (y0, y1) in SLAB_ROWS.items():
            yield label, name, 1, (x0, y0, x1, y1)
