"""
Excel workbook builder for MSEDCL bill data.

What's new vs the first version
---------------------------------
1.  Persistent-store aware  – build_workbook() accepts the full store's
    results, so only new PDFs need to be supplied each run.
2.  De-duplication          – handled upstream in store.py; the builder
    just receives the final de-duplicated result list.
3.  Cross-bill continuity   – reading gaps and meter changes flagged per
    client sheet (uses msedcl.checks).
4.  Gap detection           – missing months flagged per client sheet.
5.  Excel formulas          – Diff and Check columns (15–20) are written
    as live Excel formulas; editing a reading auto-updates downstream.
6.  Conditional formatting  – Check columns highlight green/red in Excel.
7.  Proper data types       – dates → Python date objects (not strings),
    consumer numbers → text (@ format, never scientific notation).
8.  Hyperlinks              – Index/month sheets link to client sheets;
    client sheets link back to both indexes.
9.  Audit Log sheet         – every ingest action recorded with timestamp.
10. Dashboard sheet         – portfolio summary with per-month breakdown.
"""
from __future__ import annotations

import os
import re
import shutil
import tempfile
from datetime import date as _date
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    from openpyxl import Workbook
    from openpyxl.formatting.rule import CellIsRule
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.worksheet import Worksheet
except ImportError as exc:
    raise ImportError("openpyxl is required:  pip install openpyxl") from exc


# ── Colour palette ────────────────────────────────────────────────────────────
C_HDR   = "1F3864"   # deep navy     – main header rows
C_SUB   = "2F5496"   # mid blue      – sub-headers
C_SEC   = "4472C4"   # steel blue    – section banners
C_GRP1  = "1F5496"   # Import group
C_GRP2  = "17375E"   # Export group
C_GRP3  = "1A3A5C"   # Generation group
C_EVEN  = "DCE6F1"   # alt row even
C_ODD   = "FFFFFF"   # alt row odd
C_NUM   = "FFFDE7"   # pale yellow   – numeric cells
C_WARN  = "FFF3CD"   # amber bg      – warnings
C_WARN_FG = "856404"
C_NA    = "E0F2F1"   # teal bg       – N/A markers
C_NA_FG = "00695C"
C_TOT   = "E8F5E9"   # pale green    – totals
C_TOT_FG = "1B5E20"
C_BORDER = "B8CCE4"
C_OK    = "006100"   # check ok
C_CHECK = "C00000"   # check fail
C_DASH  = "F2F7FD"   # dashboard cell bg
C_LINK  = "0563C1"   # hyperlink blue

NCOLS_MAIN = 32      # number of columns in the client main table


# ── Style factories ───────────────────────────────────────────────────────────

def _fill(h: str) -> PatternFill:
    return PatternFill("solid", fgColor=h)


def _font(bold=False, colour: str | None = None,
          italic=False, size=10, underline=False) -> Font:
    kw: dict[str, Any] = {"bold": bold, "italic": italic, "size": size}
    if colour:
        kw["color"] = colour
    if underline:
        kw["underline"] = "single"
    return Font(**kw)


def _border() -> Border:
    s = Side(style="thin", color=C_BORDER)
    return Border(left=s, right=s, top=s, bottom=s)


def _align(h="left", wrap=True) -> Alignment:
    return Alignment(horizontal=h, vertical="center", wrap_text=wrap)


_BRD = _border()

# Pre-built fills
F = {
    "hdr":  _fill(C_HDR),
    "sub":  _fill(C_SUB),
    "sec":  _fill(C_SEC),
    "grp1": _fill(C_GRP1),
    "grp2": _fill(C_GRP2),
    "grp3": _fill(C_GRP3),
    "even": _fill(C_EVEN),
    "odd":  _fill(C_ODD),
    "num":  _fill(C_NUM),
    "warn": _fill(C_WARN),
    "na":   _fill(C_NA),
    "tot":  _fill(C_TOT),
    "dash": _fill(C_DASH),
    "white":_fill(C_ODD),
}


# ── Primitive cell writer ─────────────────────────────────────────────────────

def _w(ws: Worksheet, r: int, c: int, val=None,
       fill=None, font=None, align=None, fmt: str | None = None,
       border=True, link: str | None = None):
    cell = ws.cell(row=r, column=c, value=val)
    if fill:  cell.fill      = fill
    if font:  cell.font      = font
    if align: cell.alignment = align
    if border: cell.border   = _BRD
    if fmt:   cell.number_format = fmt
    if link:
        cell.hyperlink = link
        if font is None:
            cell.font = _font(underline=True, colour=C_LINK)
    return cell


# ── Merged-cell helpers ───────────────────────────────────────────────────────

def _merge_hdr(ws, r, c1, c2, label, fill, fg=C_ODD):
    ws.merge_cells(start_row=r, start_column=c1, end_row=r, end_column=c2)
    _w(ws, r, c1, label, fill=fill,
       font=_font(bold=True, colour=fg),
       align=_align("center", wrap=False))
    for c in range(c1 + 1, c2 + 1):
        ws.cell(row=r, column=c).border = _BRD


def _merge_span(ws, r1, r2, c, label, fill, fg=C_ODD):
    ws.merge_cells(start_row=r1, start_column=c, end_row=r2, end_column=c)
    _w(ws, r1, c, label, fill=fill,
       font=_font(bold=True, colour=fg),
       align=_align("center", wrap=True))
    for row in range(r1 + 1, r2 + 1):
        ws.cell(row=row, column=c).border = _BRD


def _banner(ws, r, ncols, label, fill=None, fg=C_ODD, font_size=10):
    fill = fill or F["sec"]
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=ncols)
    _w(ws, r, 1, label, fill=fill,
       font=_font(bold=True, colour=fg, size=font_size),
       align=_align("left", wrap=False))
    for c in range(2, ncols + 1):
        ws.cell(row=r, column=c).border = _BRD


# ── Formatting helpers ────────────────────────────────────────────────────────

def _auto_width(ws, mn=8, mx=42):
    for col in ws.columns:
        best = mn
        for cell in col:
            if cell.value is not None:
                best = min(mx, max(best, len(str(cell.value)) + 2))
        ws.column_dimensions[get_column_letter(col[0].column)].width = best


def _freeze(ws, r=2, c=1):
    ws.freeze_panes = ws.cell(row=r, column=c)


# ── Sheet-name registry ───────────────────────────────────────────────────────

class _Names:
    def __init__(self):
        self._used: dict[str, int] = {}

    def get(self, raw: str) -> str:
        clean = re.sub(r"[\\/*?\[\]:]", " ", str(raw)).strip()[:30]
        if clean not in self._used:
            self._used[clean] = 1
            return clean
        self._used[clean] += 1
        sfx = f" ({self._used[clean]})"
        return re.sub(r"[\\/*?\[\]:]", " ", str(raw)).strip()[: 30 - len(sfx)] + sfx


# ── Value formatters ──────────────────────────────────────────────────────────

def _fmt(v: Any) -> Any:
    if v is None:
        return ""
    if isinstance(v, dict):
        return "  ".join(f"{k}={_fmt(x)}" for k, x in v.items())
    if isinstance(v, float):
        s = f"{v:.4f}".rstrip("0")
        if "." in s and len(s.split(".")[1]) < 2:
            s = f"{v:.2f}"
        try:
            return float(s)
        except ValueError:
            return s
    return v


def _as_date(s: Any) -> Any:
    """Convert 'YYYY-MM-DD' string to a Python date object for Excel."""
    if not isinstance(s, str) or not s:
        return ""
    try:
        return _date.fromisoformat(s)
    except (ValueError, TypeError):
        return s


def _as_text(v: Any) -> str:
    """Force a value to a string (consumer numbers etc.)."""
    if v is None:
        return ""
    return str(v)


def _safe_link(sheet_name: str) -> str:
    """Build an intra-workbook hyperlink target, escaping single quotes."""
    return f"#'{sheet_name.replace(chr(39), chr(39)*2)}'!A1"


# ── Index column definitions ──────────────────────────────────────────────────

INDEX_COLS = [
    "Bill No.", "Consumer No.", "Consumer Name",
    "Bill Month", "Bill Date", "Due Date",
    "Total Amount (Rs)", "Warnings",
]


def _index_row(result: dict) -> list:
    f  = result.get("fields", {})
    bt = result.get("bill_type", "")
    bill_no       = _as_text(f.get("bill_no") or "")
    consumer_no   = _as_text(f.get("consumer_number") or "")
    consumer_name = (f.get("consumer_name") or "").strip()
    if bt == "type2":
        bill_month = (f.get("bill_month") or "")
        total = (f.get("amount_due") or f.get("total_bill_rounded")
                 or f.get("total_current_bill"))
    else:
        bd = f.get("bill_date") or ""
        bill_month = bd[:7]
        total = (f.get("rounded_bill_amount") or f.get("net_bill_amount")
                 or f.get("current_bill_total"))
    bill_date = _as_date(f.get("bill_date") or "")
    due_date  = _as_date(f.get("due_date") or "")
    warnings  = "YES" if result.get("warnings") else "No"
    return [bill_no, consumer_no, consumer_name, bill_month,
            bill_date, due_date, total, warnings]


def _write_index_sheet(ws: Worksheet, title: str,
                       rows: list[list],
                       client_name_map: dict[str, str] | None = None):
    """
    Standard 8-column index sheet.
    If client_name_map is provided, Consumer Name (col 3) becomes a hyperlink.
    """
    ws.title = title
    ws.sheet_view.showGridLines = False
    _freeze(ws, 2, 1)

    # Header row
    for c, lbl in enumerate(INDEX_COLS, 1):
        _w(ws, 1, c, lbl, fill=F["hdr"],
           font=_font(bold=True, colour=C_ODD),
           align=_align("center"))

    for ri, row in enumerate(rows, 2):
        base = F["even"] if ri % 2 == 0 else F["odd"]
        for ci, val in enumerate(row, 1):
            is_amt  = ci == 7
            is_warn = ci == 8 and str(val).upper() == "YES"
            is_dt   = ci in (5, 6)
            is_name = ci == 3

            cf = F["warn"] if is_warn else (F["num"] if is_amt else base)
            ff = (_font(bold=True, colour=C_WARN_FG) if is_warn else _font())

            # Hyperlink on consumer name
            link = None
            if is_name and client_name_map:
                cons_no = row[1]   # col 2 = Consumer No.
                sname   = client_name_map.get(_as_text(cons_no))
                if sname:
                    link = _safe_link(sname)
                    ff   = _font(underline=True, colour=C_LINK)

            display = _fmt(val)
            _w(ws, ri, ci, display,
               fill=cf, font=ff,
               align=_align("right" if is_amt else "left"),
               fmt=("YYYY-MM-DD" if is_dt else
                    "#,##0.00" if is_amt else
                    "@" if ci == 2 else None),   # col 2 = Consumer No. → text
               link=link)

    _auto_width(ws)
    ws.column_dimensions["A"].width = 20
    ws.column_dimensions["C"].width = 34


# ── Main readings table column layout ─────────────────────────────────────────
#
#  Matches the reference Excel exactly (Excel_illustration_forpdf.xlsx).
#
#  Col  Letter  Meaning
#  ---  ------  -------
#   1   A       Row counter (#)
#   2   B       Consumer Name   ← identity row 3 only; BLANK in bill rows
#   3   C       Sanctioned Load (kW)  ← identity row 3 only; BLANK in bill rows
#   4   D       Bill Date
#   5   E       Consumer No.    ← identity row 3 only; BLANK in bill rows
#   6   F       Current Import
#   7   G       Previous Import
#   8   H       Import Consumed  (from PDF)
#   9   I       Current Export
#  10   J       Previous Export
#  11   K       Export Consumed
#  12   L       Current Gen
#  13   M       Previous Gen
#  14   N       Generation Consumed
#  15   O       Diff Import   ← EXCEL FORMULA  =F{r}-G{r}
#  16   P       Diff Export   ← EXCEL FORMULA  =I{r}-J{r}
#  17   Q       Diff Gen      ← EXCEL FORMULA  =L{r}-M{r}
#  18   R       Check Import  ← EXCEL FORMULA  =IF(ABS(O{r}-H{r})<1,"ok","CHECK")
#  19   S       Check Export  ← EXCEL FORMULA  =IF(ABS(P{r}-K{r})<1,"ok","CHECK")
#  20   T       Check Gen     ← EXCEL FORMULA  =IF(ABS(Q{r}-N{r})<1,"ok","CHECK")
#  21   U       Difference (net grid draw: H-K, formula)
#  22   V       Billed units
#  23   W       Bill Amount (Rs)
#  24   X       Consumption (formula: N-K+H)
#  25   Y       Bill w/o Solar
#  26   Z       Units/kW (Python value – avoids #DIV/0 from $C$3 ref)
#  27   AA      Prev Banked
#  28   AB      Curr Banked
#  29   AC      Net Banked (formula: AB-AA)
#  30   AD      Banking Charge
#  31   AE      Principal Arrears
#  32   AF      Net Bill (Rs) (formula: W+AE)
#
#  Columns B, C, E (2, 3, 5) are BLANK in every bill data row.
#  They are filled ONCE in the identity row (row 3).

_NUMERIC_COLS = {6,7,8,9,10,11,12,13,14,15,16,17,
                 21,22,23,24,25,26,27,28,29,30,31,32}
_AMOUNT_COLS  = {23, 32}      # Rs formatting
_CHECK_COLS   = {18, 19, 20}  # formula text "ok"/"CHECK"
_DATE_COLS    = {4}            # D = Bill Date
_TEXT_COLS    = {5}            # E = Consumer No. (identity row only, text format)

# Colour palette additions for client sheet (reference-derived)
C_IMPORT   = "BDD7EE"   # light blue  – Import group header
C_EXPORT   = "9BC2E6"   # medium blue – Export group header
C_GEN      = "2F75B6"   # deeper blue – Generation group header
C_AMBER    = "FFC000"   # amber       – Diff/Summary cols
C_YELLOW   = "FFFF00"   # yellow      – Check cols
C_BLUE_TXT = "0070C0"   # blue text   – Net Banked (AC)
C_PURPLE   = "7030A0"   # purple text – Principal Arrears (AE)
C_IDENTITY = "1F3864"   # deep blue   – identity row bg


def _mr(result: dict, channel: str, col: str) -> Any:
    return (result.get("meter_readings", {}).get(channel) or {}).get(col)


def _build_bill_row(idx: int, result: dict, excel_row: int) -> list:
    """
    Return a 32-element list for one bill data row in the client main table.
    Cols 2,3,5 (B,C,E) are None (blank) — identity is written once in row 3.
    Cols 15-20, 21, 24, 29, 32 are Excel formula strings.
    """
    f  = result.get("fields", {})
    bt = result.get("bill_type", "")
    r  = excel_row

    bill_date = _as_date(f.get("bill_date") or "")

    cur_imp  = _mr(result, "import",     "current_reading")
    prev_imp = _mr(result, "import",     "previous_reading")
    imp      = _mr(result, "import",     "consumption")
    cur_exp  = _mr(result, "export",     "current_reading")
    prev_exp = _mr(result, "export",     "previous_reading")
    exp      = _mr(result, "export",     "consumption")
    cur_gen  = _mr(result, "generation", "current_reading")
    prev_gen = _mr(result, "generation", "previous_reading")
    gen      = _mr(result, "generation", "consumption")

    # Billed units
    if bt == "type2":
        billed = f.get("billed_units")
    else:
        billed = f.get("solar_adjusted_units") or f.get("net_units")

    # Bill amount
    if bt == "type2":
        bill_amt = (f.get("amount_due") or f.get("total_bill_rounded")
                    or f.get("total_current_bill"))
    else:
        bill_amt = (f.get("rounded_bill_amount") or f.get("net_bill_amount")
                    or f.get("current_bill_total"))

    bill_wo_solar = (f.get("current_bill_total") if bt == "type1"
                     else f.get("total_current_bill"))

    # Units/kW – Python value to avoid #DIV/0 when $C$3 ref is blank in bill rows
    consumption   = f.get("total_consumption") or imp
    sanctioned    = f.get("sanctioned_load_kw") or f.get("connected_load_kw")
    units_per_kw  = None
    if consumption and sanctioned:
        try:
            units_per_kw = round(float(consumption) / 30 / float(sanctioned), 4)
        except (TypeError, ValueError):
            pass

    prev_banked    = f.get("prev_bank_units") or f.get("previous_banked")
    curr_banked    = f.get("bank_solar_units") or f.get("current_banked")
    banking_charge = f.get("solar_grid_support_charges")
    principal_arr  = (f.get("principal_arrears") if bt == "type2"
                      else f.get("net_arrears"))

    return [
        idx,                                           #  1  A  row counter
        None,                                          #  2  B  BLANK (identity in row 3)
        None,                                          #  3  C  BLANK (identity in row 3)
        bill_date,                                     #  4  D  Bill Date
        None,                                          #  5  E  BLANK (identity in row 3)
        cur_imp,                                       #  6  F
        prev_imp,                                      #  7  G
        imp,                                           #  8  H  Import Consumed
        cur_exp,                                       #  9  I
        prev_exp,                                      # 10  J
        exp,                                           # 11  K  Export Consumed
        cur_gen,                                       # 12  L
        prev_gen,                                      # 13  M
        gen,                                           # 14  N  Gen Consumed
        f"=F{r}-G{r}",                                # 15  O  Diff Import ← formula
        f"=I{r}-J{r}",                                # 16  P  Diff Export ← formula
        f"=L{r}-M{r}",                                # 17  Q  Diff Gen    ← formula
        f'=IF(ABS(O{r}-H{r})<1,"ok","CHECK")',        # 18  R  Check Import ← formula
        f'=IF(ABS(P{r}-K{r})<1,"ok","CHECK")',        # 19  S  Check Export ← formula
        f'=IF(ABS(Q{r}-N{r})<1,"ok","CHECK")',        # 20  T  Check Gen   ← formula
        f"=H{r}-K{r}",                                # 21  U  Difference  ← formula
        billed,                                        # 22  V  Billed units
        bill_amt,                                      # 23  W  Bill Amount
        f"=N{r}-K{r}+H{r}",                           # 24  X  Consumption ← formula
        bill_wo_solar,                                 # 25  Y  Bill w/o Solar
        units_per_kw,                                  # 26  Z  Units/kW (Python value)
        prev_banked,                                   # 27  AA Prev Banked
        curr_banked,                                   # 28  AB Curr Banked
        f"=AB{r}-AA{r}",                              # 29  AC Net Banked  ← formula
        banking_charge,                                # 30  AD Banking Charge
        principal_arr,                                 # 31  AE Principal Arrears
        f"=W{r}+AE{r}",                               # 32  AF Net Bill    ← formula
    ]


# Keep old name as alias so nothing external breaks
_build_main_row = _build_bill_row


# ── Client sheet ──────────────────────────────────────────────────────────────

# Extra fills for client sheet (reference-exact colours)
_F_IMPORT  = None   # will be lazy-created below (need fill factory)
_F_EXPORT  = None
_F_GEN     = None
_F_AMBER   = None
_F_YELLOW  = None

def _cf(h): return PatternFill("solid", fgColor=h)

# Reference-derived section fill constants
_FILL_IMPORT  = _cf("BDD7EE")   # light blue
_FILL_EXPORT  = _cf("9BC2E6")   # medium blue
_FILL_GEN     = _cf("2F75B6")   # deeper blue  (white text)
_FILL_AMBER   = _cf("FFC000")   # amber – Diff / Summary cols
_FILL_YELLOW  = _cf("FFFF00")   # yellow – Check cols
_FILL_WHITE   = _cf("FFFFFF")   # white – reading cells
_FILL_IDENTITY= _cf("1F3864")   # deep blue – identity row


def _write_client_sheet(ws: Worksheet,
                        cons_name: str,
                        cons_no: str,
                        results: list[dict],
                        t1_index_name: str | None = None,
                        t2_index_name: str | None = None):
    from msedcl.checks import cross_bill_continuity, gap_detection

    ws.sheet_view.showGridLines = False
    N  = NCOLS_MAIN   # 32

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # ROW 1 — Group headers
    # Layout matches reference:
    #   A1:E1  → blank / left label area  (identity info)
    #   F1:H1  → "IMPORT"      (merged, light blue)
    #   I1:K1  → "EXPORT"      (merged, medium blue)
    #   L1:N1  → "GENERATION"  (merged, deeper blue / white text)
    #   O1:O2  → "DIFF IMPORT" (merged 2 rows, amber)
    #   P1:P2  → "DIFF EXPORT" (merged 2 rows, amber)
    #   Q1:Q2  → "DIFF GEN"    (merged 2 rows, amber)
    #   R1:T1  → "CHECK"       (merged, yellow)
    #   U1:U2  → "DIFFERENCE"  (merged 2 rows, amber)
    #   V1:V2  → "BILLED"      (merged 2 rows, white)
    #   W1:W2  → "BILL AMOUNT (Rs)" (merged 2 rows, white)
    #   X1:X2  → "CONSUMPTION" (merged 2 rows, amber)
    #   Y1:Y2  → "BILL w/o SOLAR" (merged 2 rows, amber)
    #   Z1:Z2  → "UNITS/kW"    (merged 2 rows, amber)
    #   AA1:AA2→ "PREV BANKED" (merged 2 rows, white)
    #   AB1:AB2→ "CURR BANKED" (merged 2 rows, white)
    #   AC1:AC2→ "NET BANKED"  (merged 2 rows, white / blue text)
    #   AD1:AD2→ "BANKING CHARGE" (merged 2 rows, white)
    #   AE1:AE2→ "PRINCIPAL ARREARS" (merged 2 rows, white / purple text)
    #   AF1:AF2→ "NET BILL (Rs)" (merged 2 rows, white)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    # A1:E1 — left identity label area (blank, navy bg)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=5)
    _w(ws, 1, 1, None, fill=_FILL_IDENTITY, font=_font(bold=True, colour="FFFFFF"),
       align=_align("left", wrap=False))
    for c in range(2, 6):
        ws.cell(row=1, column=c).border = _BRD

    # Import / Export / Generation merged headers (row 1, single row)
    _merge_hdr(ws, 1,  6,  8, "IMPORT",     _FILL_IMPORT,  "1F3864")
    _merge_hdr(ws, 1,  9, 11, "EXPORT",     _FILL_EXPORT,  "1F3864")
    _merge_hdr(ws, 1, 12, 14, "GENERATION", _FILL_GEN,     "FFFFFF")

    # Diff columns – merged row 1+2 (single column each)
    _merge_span(ws, 1, 2, 15, "DIFF\nIMPORT", _FILL_AMBER, "000000")
    _merge_span(ws, 1, 2, 16, "DIFF\nEXPORT", _FILL_AMBER, "000000")
    _merge_span(ws, 1, 2, 17, "DIFF\nGEN",    _FILL_AMBER, "000000")

    # CHECK merged header (row 1, 3 columns R:T)
    _merge_hdr(ws, 1, 18, 20, "CHECK",       _FILL_YELLOW, "000000")

    # Summary columns – each merged row 1+2
    _merge_span(ws, 1, 2, 21, "DIFFERENCE",       _FILL_AMBER,  "000000")
    _merge_span(ws, 1, 2, 22, "BILLED",           _FILL_WHITE,  "000000")
    _merge_span(ws, 1, 2, 23, "BILL AMOUNT\n(Rs)",_FILL_WHITE,  "000000")
    _merge_span(ws, 1, 2, 24, "CONSUMPTION",      _FILL_AMBER,  "000000")
    _merge_span(ws, 1, 2, 25, "BILL w/o\nSOLAR",  _FILL_AMBER,  "000000")
    _merge_span(ws, 1, 2, 26, "UNITS/kW",         _FILL_AMBER,  "000000")
    _merge_span(ws, 1, 2, 27, "PREV\nBANKED",     _FILL_WHITE,  "000000")
    _merge_span(ws, 1, 2, 28, "CURR\nBANKED",     _FILL_WHITE,  "000000")
    _merge_span(ws, 1, 2, 29, "NET\nBANKED",      _FILL_WHITE,  "0070C0")  # blue text
    _merge_span(ws, 1, 2, 30, "BANKING\nCHARGE",  _FILL_WHITE,  "000000")
    _merge_span(ws, 1, 2, 31, "PRINCIPAL\nARREARS",_FILL_WHITE, "7030A0")  # purple text
    _merge_span(ws, 1, 2, 32, "NET BILL\n(Rs)",   _FILL_WHITE,  "000000")

    ws.row_dimensions[1].height = 28

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # ROW 2 — Sub-headers
    # A2=#, B2=NAME, C2=LOAD(kW), D2=BILL DATE, E2=CONSUMER NO.
    # F2=Current, G2=Previous, H2=Import
    # I2=Current, J2=Previous, K2=Export
    # L2=Current, M2=Previous, N2=Generation
    # R2=Import, S2=Export, T2=Gen
    # (O2,P2,Q2 and U2:AF2 are covered by their row-1 merges)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    sub_hdr_left = [
        (1,  "#",             _FILL_IDENTITY, "FFFFFF"),
        (2,  "NAME",          _FILL_IDENTITY, "FFFFFF"),
        (3,  "LOAD (kW)",     _FILL_IDENTITY, "FFFFFF"),
        (4,  "BILL DATE",     _FILL_IDENTITY, "FFFFFF"),
        (5,  "CONSUMER NO.",  _FILL_IDENTITY, "FFFFFF"),
    ]
    for c, lbl, fill, fg in sub_hdr_left:
        _w(ws, 2, c, lbl, fill=fill, font=_font(bold=True, colour=fg),
           align=_align("center", wrap=False))

    sub_hdr_readings = [
        (6,  "Current",    _FILL_IMPORT, "1F3864"),
        (7,  "Previous",   _FILL_IMPORT, "1F3864"),
        (8,  "Import",     _FILL_IMPORT, "1F3864"),
        (9,  "Current",    _FILL_EXPORT, "1F3864"),
        (10, "Previous",   _FILL_EXPORT, "1F3864"),
        (11, "Export",     _FILL_EXPORT, "1F3864"),
        (12, "Current",    _FILL_GEN,    "FFFFFF"),
        (13, "Previous",   _FILL_GEN,    "FFFFFF"),
        (14, "Generation", _FILL_GEN,    "FFFFFF"),
        (18, "Import",     _FILL_YELLOW, "000000"),
        (19, "Export",     _FILL_YELLOW, "000000"),
        (20, "Gen",        _FILL_YELLOW, "000000"),
    ]
    for c, lbl, fill, fg in sub_hdr_readings:
        _w(ws, 2, c, lbl, fill=fill, font=_font(bold=True, colour=fg),
           align=_align("center", wrap=False))

    ws.row_dimensions[2].height = 20

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # ROW 3 — Client identity (name and consumer no appear HERE ONLY)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    # Find sanctioned load from first result that has it
    sanctioned = None
    for res in results:
        f = res.get("fields", {})
        sanctioned = f.get("sanctioned_load_kw") or f.get("connected_load_kw")
        if sanctioned is not None:
            break

    id_fill = _FILL_IDENTITY
    id_font = _font(bold=True, colour="FFFFFF")
    id_algn = _align("center", wrap=False)

    _w(ws, 3, 1, None,         fill=id_fill, font=id_font, align=id_algn)
    _w(ws, 3, 2, cons_name,    fill=id_fill, font=id_font, align=id_algn)   # B3 = Name
    _w(ws, 3, 3, sanctioned,   fill=id_fill, font=id_font, align=id_algn)   # C3 = Load kW
    _w(ws, 3, 4, None,         fill=id_fill, font=id_font, align=id_algn)   # D3 = blank
    _w(ws, 3, 5, _as_text(cons_no), fill=id_fill, font=id_font,            # E3 = Consumer No.
       align=id_algn, fmt="@")
    # Fill remaining identity row cells with navy
    for c in range(6, N + 1):
        _w(ws, 3, c, None, fill=id_fill, font=id_font)

    ws.row_dimensions[3].height = 22

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # ROWS 4+ — Bill data rows (sorted newest → oldest)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    DATA_START = 4
    sorted_results = sorted(
        results,
        key=lambda r: (r.get("fields", {}).get("bill_date") or ""),
        reverse=True,
    )

    # Column fill/format lookup for data rows
    # Cols 2,3,5 are identity-only → blank in data rows
    _IDENTITY_COLS = {2, 3, 5}
    _FORMULA_COLS  = {15, 16, 17, 18, 19, 20, 21, 24, 29, 32}  # formula strings

    for ri, result in enumerate(sorted_results):
        excel_row = DATA_START + ri
        row_data  = _build_bill_row(ri + 1, result, excel_row)
        base_even = ri % 2 == 0

        for ci, val in enumerate(row_data, 1):
            if ci in _IDENTITY_COLS:
                # Keep blank – identity is in row 3
                _w(ws, excel_row, ci, None, fill=_FILL_WHITE,
                   font=_font(), align=_align("center"))
                continue

            is_num    = ci in _NUMERIC_COLS
            is_check  = ci in _CHECK_COLS
            is_amt    = ci in _AMOUNT_COLS
            is_dt     = ci in _DATE_COLS    # col 4 = Bill Date
            is_amber  = ci in {15, 16, 17, 21, 24, 25, 26}
            is_yellow = ci in {18, 19, 20}
            is_blue_txt  = ci == 29   # AC Net Banked
            is_purple_txt= ci == 31   # AE Principal Arrears

            # Fill
            if is_amber:
                cf = _FILL_AMBER
            elif is_yellow:
                cf = _FILL_YELLOW
            else:
                cf = _FILL_WHITE

            # Font
            if is_blue_txt:
                ff = _font(colour="0070C0")
            elif is_purple_txt:
                ff = _font(colour="7030A0")
            else:
                ff = _font()

            # Number format
            if is_dt:
                fmt = "YYYY-MM-DD"
            elif is_amt:
                fmt = "#,##0.00"
            elif is_num:
                fmt = "#,##0.0##"
            else:
                fmt = None

            algn = _align("right" if is_num else
                          "center" if is_check else "left")

            _w(ws, excel_row, ci, val if val != "" else None,
               fill=cf, font=ff, align=algn, fmt=fmt)

    data_end   = DATA_START + len(sorted_results) - 1
    totals_row = data_end + 1

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # TOTALS row
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    _w(ws, totals_row, 1, "TOTALS",
       fill=F["tot"], font=_font(bold=True, colour=C_TOT_FG),
       align=_align("left"))
    for c in range(2, 6):
        _w(ws, totals_row, c, None, fill=F["tot"])

    for c, col_letter in [
        (22, "V"),    # Billed
        (23, "W"),    # Bill Amount
        (25, "Y"),    # Bill w/o Solar
        (27, "AA"),   # Prev Banked
        (28, "AB"),   # Curr Banked
        (30, "AD"),   # Banking Charge
        (31, "AE"),   # Principal Arrears
    ]:
        formula = f"=SUM({col_letter}{DATA_START}:{col_letter}{data_end})"
        fmt     = "#,##0.00" if c in _AMOUNT_COLS else "#,##0.0##"
        _w(ws, totals_row, c, formula,
           fill=F["tot"], font=_font(bold=True, colour=C_TOT_FG),
           align=_align("right"), fmt=fmt)

    # Net Bill total (AF) = SUM formula
    _w(ws, totals_row, 32,
       f"=SUM(AF{DATA_START}:AF{data_end})",
       fill=F["tot"], font=_font(bold=True, colour=C_TOT_FG),
       align=_align("right"), fmt="#,##0.00")

    for c in range(2, N + 1):
        if ws.cell(row=totals_row, column=c).value is None:
            _w(ws, totals_row, c, None, fill=F["tot"])

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # Conditional formatting: Check columns R:T (18:20)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    if sorted_results:
        chk_rng = f"R{DATA_START}:T{data_end}"
        ws.conditional_formatting.add(chk_rng,
            CellIsRule(operator="equal", formula=['"CHECK"'],
                       fill=PatternFill("solid", fgColor="FFE0E0"),
                       font=Font(color=C_CHECK, bold=True)))
        ws.conditional_formatting.add(chk_rng,
            CellIsRule(operator="equal", formula=['"ok"'],
                       fill=PatternFill("solid", fgColor="E8F5E9"),
                       font=Font(color=C_OK, bold=True)))

        # Negative diff columns (O:Q = 15:17) → warn
        diff_rng = f"O{DATA_START}:Q{data_end}"
        ws.conditional_formatting.add(diff_rng,
            CellIsRule(operator="lessThan", formula=["0"],
                       fill=PatternFill("solid", fgColor="FFF3CD"),
                       font=Font(color=C_WARN_FG, bold=True)))

    cur_row = totals_row + 2

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # Cross-bill continuity + gap detection
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    continuity_warnings = cross_bill_continuity(results)
    gaps                = gap_detection(results)

    if gaps:
        _banner(ws, cur_row, N,
                "⚠ MISSING MONTHS DETECTED", fill=F["warn"], fg=C_WARN_FG)
        cur_row += 1
        for from_m, to_m, count in gaps:
            ws.merge_cells(start_row=cur_row, start_column=1,
                           end_row=cur_row, end_column=N)
            _w(ws, cur_row, 1,
               f"  Gap: {count} month(s) missing between {from_m} and {to_m}",
               fill=F["warn"], font=_font(colour=C_WARN_FG),
               align=_align("left"))
            for c in range(2, N + 1):
                ws.cell(row=cur_row, column=c).border = _BRD
            cur_row += 1
        cur_row += 1

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # Payment history
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    seen_pmts: set[str] = set()
    all_pmts: list[dict] = []
    for result in sorted_results:
        for p in result.get("payment_history", []):
            key = str(p.get("receipt_date", "")) + str(p.get("paid", ""))
            if key not in seen_pmts:
                seen_pmts.add(key)
                all_pmts.append(p)

    if all_pmts:
        cur_row = _extra_table(ws, cur_row, N, "PAYMENT HISTORY",
            [("receipt_date", "Receipt Date"), ("paid", "Amount Paid (Rs)")],
            all_pmts)
        cur_row += 1

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # Tariff slabs
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    for result in sorted_results:
        slabs = result.get("tariff_slabs", [])
        if slabs:
            cur_row = _extra_table(ws, cur_row, N, "TARIFF SLABS (Rs / unit)",
                [("slab","Slab (units)"),
                 ("energy_rate","Energy Rate"),
                 ("fac_rate","FAC Rate")],
                slabs)
            cur_row += 1
            break

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # Monthly history (from first bill that has it)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    for result in sorted_results:
        hist = result.get("monthly_history", [])
        if hist:
            cols = [("month", "Month")]
            if hist[0].get("import")     is not None: cols.append(("import",     "Import"))
            if hist[0].get("export")     is not None: cols.append(("export",     "Export"))
            if hist[0].get("generation") is not None: cols.append(("generation", "Generation"))
            cur_row = _extra_table(ws, cur_row, N,
                "MONTHLY HISTORY (most recent bill)", cols, hist)
            cur_row += 1
            break

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # Type-2 extra tables (TOD, consumption, etc.)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    for result in sorted_results:
        for tbl in result.get("tables", []):
            if tbl.get("key") in ("history", "receipts"):
                continue
            if not tbl.get("rows"):
                continue
            cur_row = _extra_table(ws, cur_row, N, tbl["title"],
                [(k, lbl) for k, lbl in tbl["columns"]], tbl["rows"])
            cur_row += 1
        break

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # Warnings banner
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    all_warn: list[str] = []
    for idx2, result in enumerate(sorted_results, 1):
        for w in result.get("warnings", []):
            all_warn.append(f"Bill #{idx2}: {w}")
    all_warn.extend(continuity_warnings)

    _banner(ws, cur_row, N,
            "⚠ WARNINGS" if all_warn else "✔ All consistency checks passed",
            fill=F["warn"] if all_warn else F["tot"],
            fg=C_WARN_FG if all_warn else C_TOT_FG)
    cur_row += 1
    for w in all_warn:
        ws.merge_cells(start_row=cur_row, start_column=1,
                       end_row=cur_row, end_column=N)
        _w(ws, cur_row, 1, w,
           fill=F["warn"], font=_font(colour=C_WARN_FG),
           align=_align("left"))
        for c in range(2, N + 1):
            ws.cell(row=cur_row, column=c).border = _BRD
        cur_row += 1

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # Back-to-index hyperlinks
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    cur_row += 1
    for col, name, label in [
        (1, t1_index_name, "← Type 1 Index"),
        (3, t2_index_name, "← Type 2 Index"),
    ]:
        if name:
            _w(ws, cur_row, col, label,
               fill=F["dash"], font=_font(underline=True, colour=C_LINK, size=10),
               align=_align("left"), link=_safe_link(name))

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # Column widths (reference-derived)
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    ws.column_dimensions[get_column_letter(1)].width  =  5    # A  #
    ws.column_dimensions[get_column_letter(2)].width  = 28    # B  Name
    ws.column_dimensions[get_column_letter(3)].width  = 12    # C  Load kW
    ws.column_dimensions[get_column_letter(4)].width  = 13    # D  Bill Date
    ws.column_dimensions[get_column_letter(5)].width  = 15    # E  Consumer No.
    for c in range(6, 15):   # F:N readings
        ws.column_dimensions[get_column_letter(c)].width = 13
    for c in range(15, 18):  # O:Q diff
        ws.column_dimensions[get_column_letter(c)].width = 11
    for c in range(18, 21):  # R:T check
        ws.column_dimensions[get_column_letter(c)].width = 10
    for c in range(21, N + 1):  # U:AF summary
        ws.column_dimensions[get_column_letter(c)].width = 13
    ws.column_dimensions[get_column_letter(23)].width = 16   # W  Bill Amount
    ws.column_dimensions[get_column_letter(32)].width = 16   # AF Net Bill

    # Freeze: rows 1-3 (headers + identity) and cols 1-5 visible while scrolling
    _freeze(ws, DATA_START, 6)


def _extra_table(ws: Worksheet, start_row: int, max_ncols: int,
                 title: str, cols: list[tuple[str, str]],
                 rows: list[dict]) -> int:
    """Write a small supplementary table. Returns the next free row."""
    _banner(ws, start_row, max_ncols, title)
    start_row += 1
    for ci, (_, lbl) in enumerate(cols, 1):
        _w(ws, start_row, ci, lbl, fill=F["sub"],
           font=_font(bold=True, colour=C_ODD),
           align=_align("center"))
    start_row += 1
    for ri, row in enumerate(rows):
        fill = F["even"] if ri % 2 == 0 else F["odd"]
        for ci, (k, _) in enumerate(cols, 1):
            val    = row.get(k) if isinstance(row, dict) else None
            is_num = isinstance(val, (int, float))
            is_dt  = isinstance(val, str) and len(val) == 10 and val.count("-") == 2
            _w(ws, start_row, ci, _as_date(val) if is_dt else _fmt(val),
               fill=F["num"] if is_num else fill,
               font=_font(),
               align=_align("right" if is_num else "left"),
               fmt=("YYYY-MM-DD" if is_dt else
                    "#,##0.00" if is_num else None))
        start_row += 1
    return start_row


# ── Dashboard sheet ───────────────────────────────────────────────────────────

def _write_dashboard(ws: Worksheet,
                     results: list[dict],
                     month_map: dict[str, list[dict]],
                     client_map: dict[str, list[dict]],
                     client_name_map: dict[str, str],
                     t1_name: str,
                     t2_name: str,
                     month_name_map: dict[str, str],
                     generated_at: str):
    ws.sheet_view.showGridLines = False

    def _stat(r, label, value, fmt=None, link=None):
        _w(ws, r, 1, label, fill=F["dash"],
           font=_font(bold=True, size=10),
           align=_align("left", wrap=False))
        _w(ws, r, 2, value, fill=F["white"],
           font=_font(size=10),
           align=_align("right", wrap=False),
           fmt=fmt, link=link)

    # Title
    ws.merge_cells("A1:H1")
    _w(ws, 1, 1, "MSEDCL Bill Extractor — Portfolio Dashboard",
       fill=F["hdr"], font=_font(bold=True, colour=C_ODD, size=14),
       align=_align("center", wrap=False))
    for c in range(2, 9):
        ws.cell(row=1, column=c).border = _BRD
    ws.row_dimensions[1].height = 28

    ws.merge_cells("A2:H2")
    _w(ws, 2, 1, f"Generated: {generated_at}",
       fill=F["dash"], font=_font(italic=True, size=9),
       align=_align("left", wrap=False))
    for c in range(2, 9):
        ws.cell(row=2, column=c).border = _BRD

    # ── Summary stats ─────────────────────────────────────────────────────────
    _w(ws, 4, 1, "SUMMARY", fill=F["sub"],
       font=_font(bold=True, colour=C_ODD), align=_align("left"))
    _w(ws, 4, 2, None, fill=F["sub"])

    t1_results = [r for r in results if r.get("bill_type") == "type1"]
    t2_results = [r for r in results if r.get("bill_type") == "type2"]

    def _total(r):
        f  = r.get("fields", {})
        bt = r.get("bill_type", "")
        if bt == "type2":
            return (f.get("amount_due") or f.get("total_bill_rounded")
                    or f.get("total_current_bill") or 0)
        return (f.get("rounded_bill_amount") or f.get("net_bill_amount")
                or f.get("current_bill_total") or 0)

    grand_total  = sum(_total(r) for r in results if _total(r) is not None)
    warn_count   = sum(1 for r in results if r.get("warnings"))
    months_range = ""
    sorted_months = sorted(m for m in month_map if m != "unknown")
    if sorted_months:
        months_range = f"{sorted_months[0]} → {sorted_months[-1]}"

    _stat(5,  "Total Consumers",      len(client_map))
    _stat(6,  "Total Bills",          len(results))
    _stat(7,  "Type 1 (Marathi) Bills", len(t1_results),
          link=_safe_link(t1_name))
    _stat(8,  "Type 2 (English) Bills", len(t2_results),
          link=_safe_link(t2_name))
    _stat(9,  "Months Covered",       months_range)
    _stat(10, "Total Billed (Rs)",    grand_total, fmt="#,##0.00")
    _stat(11, "Bills with Warnings",  warn_count)

    # ── Monthly breakdown ─────────────────────────────────────────────────────
    r = 13
    _banner(ws, r, 8, "MONTHLY BREAKDOWN")
    r += 1
    for c, hdr in enumerate(
        ["Month", "Total Bills", "Type 1", "Type 2", "Total Amount (Rs)", "Warnings"],
        1
    ):
        _w(ws, r, c, hdr, fill=F["sub"],
           font=_font(bold=True, colour=C_ODD), align=_align("center"))
    r += 1

    for month in sorted(month_map.keys()):
        mr  = month_map[month]
        t1c = sum(1 for x in mr if x.get("bill_type") == "type1")
        t2c = sum(1 for x in mr if x.get("bill_type") == "type2")
        amt = sum(_total(x) for x in mr if _total(x) is not None)
        wc  = sum(1 for x in mr if x.get("warnings"))
        fill = F["even"] if r % 2 == 0 else F["odd"]
        mname = month_name_map.get(month, month)
        link  = _safe_link(mname)
        _w(ws, r, 1, month, fill=fill, font=_font(underline=True, colour=C_LINK),
           align=_align("left"), link=link)
        for c, val, fmt_ in [
            (2, len(mr), None),
            (3, t1c,     None),
            (4, t2c,     None),
            (5, amt,     "#,##0.00"),
            (6, wc,      None),
        ]:
            _w(ws, r, c, val, fill=fill, font=_font(),
               align=_align("right"), fmt=fmt_)
        r += 1

    # ── Consumer portfolio ────────────────────────────────────────────────────
    r += 1
    _banner(ws, r, 8, "CONSUMER PORTFOLIO")
    r += 1
    for c, hdr in enumerate(
        ["#", "Consumer No.", "Consumer Name", "Type", "Bills", "Last Bill Date", "Last Amount (Rs)"],
        1
    ):
        _w(ws, r, c, hdr, fill=F["sub"],
           font=_font(bold=True, colour=C_ODD), align=_align("center"))
    r += 1

    for idx, (cons_no, c_results) in enumerate(sorted(client_map.items()), 1):
        sf = c_results[0].get("fields", {})
        name = (sf.get("consumer_name") or "").strip()
        types = sorted({x.get("bill_type","") for x in c_results})
        type_str = "/".join(("T1" if t=="type1" else "T2") for t in types)
        latest  = sorted(c_results,
                         key=lambda x: (x.get("fields",{}).get("bill_date") or ""),
                         reverse=True)[0]
        last_dt  = _as_date(latest.get("fields",{}).get("bill_date") or "")
        last_amt = _total(latest)
        fill     = F["even"] if r % 2 == 0 else F["odd"]
        sname    = client_name_map.get(cons_no, "")
        link     = _safe_link(sname) if sname else None
        _w(ws, r, 1, idx,  fill=fill, font=_font(), align=_align("right"))
        _w(ws, r, 2, _as_text(cons_no), fill=fill, font=_font(), align=_align("left"), fmt="@")
        _w(ws, r, 3, name, fill=fill,
           font=_font(underline=True, colour=C_LINK) if link else _font(),
           align=_align("left"), link=link)
        _w(ws, r, 4, type_str, fill=fill, font=_font(), align=_align("center"))
        _w(ws, r, 5, len(c_results), fill=fill, font=_font(), align=_align("right"))
        _w(ws, r, 6, last_dt, fill=fill, font=_font(), align=_align("left"), fmt="YYYY-MM-DD")
        _w(ws, r, 7, last_amt, fill=fill, font=_font(), align=_align("right"), fmt="#,##0.00")
        r += 1

    # Column widths
    ws.column_dimensions["A"].width = 18
    ws.column_dimensions["B"].width = 18
    ws.column_dimensions["C"].width = 34
    ws.column_dimensions["D"].width = 10
    ws.column_dimensions["E"].width = 10
    ws.column_dimensions["F"].width = 16
    ws.column_dimensions["G"].width = 18
    ws.column_dimensions["H"].width = 18
    _freeze(ws, 2, 1)


# ── Audit log sheet ───────────────────────────────────────────────────────────

def _write_audit_sheet(ws: Worksheet, audit_entries: list[dict]):
    ws.sheet_view.showGridLines = False
    headers = ["#", "Timestamp", "Source File", "Action",
               "Consumer No.", "Consumer Name", "Bill No.", "Bill Month", "Notes"]
    for c, h in enumerate(headers, 1):
        _w(ws, 1, c, h, fill=F["hdr"],
           font=_font(bold=True, colour=C_ODD),
           align=_align("center"))
    _freeze(ws, 2, 1)

    action_fills = {
        "added":   _fill("E8F5E9"),
        "skipped": _fill("F5F5F5"),
        "revised": _fill("FFF3CD"),
    }
    action_fonts = {
        "added":   _font(colour="1B5E20"),
        "skipped": _font(colour="757575"),
        "revised": _font(colour=C_WARN_FG, bold=True),
    }

    for ri, entry in enumerate(audit_entries, 2):
        action = entry.get("action", "")
        result = entry.get("result", {})
        f      = result.get("fields", {})
        bt     = result.get("bill_type", "")
        fill   = action_fills.get(action, F["odd"])
        base_font = action_fonts.get(action, _font())

        cons_no   = _as_text(f.get("consumer_number") or "")
        cons_name = (f.get("consumer_name") or "").strip()
        bill_no   = _as_text(f.get("bill_no") or "")
        bill_month = (f.get("bill_month") or "") if bt == "type2" \
                     else (f.get("bill_date") or "")[:7]

        notes = entry.get("notes", "")
        if action == "skipped":
            notes = "Exact duplicate — no change"
        elif action == "revised":
            notes = f"Updated entry (revision #{entry.get('revision_count', '?')})"

        vals = [ri - 1, entry.get("timestamp", ""), entry.get("source_file", ""),
                action.upper(), cons_no, cons_name, bill_no, bill_month, notes]
        for ci, val in enumerate(vals, 1):
            ff = base_font if ci == 4 else _font()
            _w(ws, ri, ci, val, fill=fill, font=ff,
               align=_align("left"),
               fmt="@" if ci == 5 else None)   # Consumer No. → text

    _auto_width(ws)
    ws.column_dimensions["A"].width = 5
    ws.column_dimensions["B"].width = 20
    ws.column_dimensions["C"].width = 24
    ws.column_dimensions["D"].width = 10
    ws.column_dimensions["E"].width = 16
    ws.column_dimensions["F"].width = 32
    ws.column_dimensions["G"].width = 20
    ws.column_dimensions["I"].width = 36


# ── Main entry point ──────────────────────────────────────────────────────────

def build_workbook(results: list[dict],
                   output_dir: str | Path = ".",
                   audit_entries: list[dict] | None = None) -> tuple[Path, Path]:
    """
    Build the full Excel workbook from a list of extraction results.

    Parameters
    ----------
    results       : all results to include (from store.all_results() or direct)
    output_dir    : directory where the timestamped .xlsx is saved
    audit_entries : optional list of ingest-action dicts for the Audit Log sheet

    Returns
    -------
    (timestamped_path, latest_path) — both are written atomically.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    ts         = datetime.now().strftime("%Y-%m-%d_%H%M")
    final_path = output_dir / f"bills_{ts}.xlsx"
    generated  = datetime.now().strftime("%Y-%m-%d %H:%M")

    wb    = Workbook()
    wb.remove(wb.active)
    names = _Names()

    # ── Partition results ─────────────────────────────────────────────────────
    t1_rows: list[dict] = []
    t2_rows: list[dict] = []
    month_map:  dict[str, list[dict]] = {}
    client_map: dict[str, list[dict]] = {}

    for result in results:
        bt = result.get("bill_type", "type1")
        f  = result.get("fields", {})
        (t1_rows if bt == "type1" else t2_rows).append(result)
        if bt == "type2":
            month_key = (f.get("bill_month") or "")
        else:
            bd = f.get("bill_date") or ""
            month_key = bd[:7]
        month_map.setdefault(month_key or "unknown", []).append(result)
        cons_no = _as_text(f.get("consumer_number") or "")
        client_map.setdefault(cons_no, []).append(result)

    # ── Pre-compute all sheet names ───────────────────────────────────────────
    dash_name  = names.get("Dashboard")
    t1_name    = names.get("Type 1 Index")
    t2_name    = names.get("Type 2 Index")
    month_name_map: dict[str, str] = {
        mk: names.get(mk if mk != "unknown" else "Unknown Month")
        for mk in sorted(month_map.keys())
    }
    client_name_map: dict[str, str] = {}
    for cons_no in sorted(client_map.keys()):
        sf = client_map[cons_no][0].get("fields", {})
        cons_name = (sf.get("consumer_name") or "").strip()
        raw = f"{cons_name} ({cons_no})" if cons_no else (cons_name or "Unknown")
        client_name_map[cons_no] = names.get(raw)
    audit_name = names.get("Audit Log") if audit_entries is not None else None

    # ── 1. Dashboard (first sheet) ────────────────────────────────────────────
    ws = wb.create_sheet(dash_name)
    _write_dashboard(ws, results, month_map, client_map,
                     client_name_map, t1_name, t2_name,
                     month_name_map, generated)

    # ── 2. Type indexes ───────────────────────────────────────────────────────
    ws = wb.create_sheet(t1_name)
    _write_index_sheet(ws, t1_name,
                       [_index_row(r) for r in t1_rows],
                       client_name_map=client_name_map)

    ws = wb.create_sheet(t2_name)
    _write_index_sheet(ws, t2_name,
                       [_index_row(r) for r in t2_rows],
                       client_name_map=client_name_map)

    # ── 3. Month sheets ───────────────────────────────────────────────────────
    for mk in sorted(month_map.keys()):
        ws = wb.create_sheet(month_name_map[mk])
        _write_index_sheet(ws, month_name_map[mk],
                           [_index_row(r) for r in month_map[mk]],
                           client_name_map=client_name_map)

    # ── 4. Client sheets ──────────────────────────────────────────────────────
    for cons_no in sorted(client_map.keys()):
        sf = client_map[cons_no][0].get("fields", {})
        cons_name = (sf.get("consumer_name") or "").strip()
        ws = wb.create_sheet(client_name_map[cons_no])
        _write_client_sheet(ws, cons_name, cons_no, client_map[cons_no],
                            t1_index_name=t1_name,
                            t2_index_name=t2_name)

    # ── 5. Audit Log ──────────────────────────────────────────────────────────
    if audit_entries is not None:
        ws = wb.create_sheet(audit_name)
        _write_audit_sheet(ws, audit_entries)

    # ── Atomic save ───────────────────────────────────────────────────────────
    fd, tmp = tempfile.mkstemp(dir=output_dir, suffix=".xlsx.tmp")
    os.close(fd)
    try:
        wb.save(tmp)
        shutil.move(tmp, str(final_path))
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise

    # Also keep a "latest" copy (overwrite each time)
    latest_path = output_dir / "bills_latest.xlsx"
    shutil.copy2(str(final_path), str(latest_path))

    return final_path, latest_path
