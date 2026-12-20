#!/usr/bin/env python3
"""
MSEDCL Bill Extractor — Desktop UI Server & Launcher.

Runs the local Material Design 3 interface using the existing `msedcl/` package
untouched. Launches inside a native desktop window via pywebview when a GUI
backend is available (Windows Edge WebView2, macOS WKWebView, Linux GTK/Qt),
or automatically opens your default browser as a local web app.

Usage:
    python app.py                 # desktop window (or browser fallback)
    python app.py --browser       # force opening in default browser
    python app.py --port 8765     # bind to a specific port
    python app.py --no-open       # server only (useful for headless testing)
"""
from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import platform
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import urllib.parse
import webbrowser
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

APP_NAME = "SolarGrid Bill Ops"
APP_VERSION = "1.0.0"

# Ensure bundled PyInstaller resources & writable user data paths work cleanly
if getattr(sys, "frozen", False):
    RESOURCE_ROOT = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    APP_ROOT = Path(sys.executable).resolve().parent
else:
    RESOURCE_ROOT = Path(__file__).resolve().parent
    APP_ROOT = Path(__file__).resolve().parent

if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))


def _resolve_data_dir() -> Path:
    """Use portable ./data when writable; fall back to OS per-user app data dir."""
    portable = APP_ROOT / "data"
    try:
        portable.mkdir(parents=True, exist_ok=True)
        probe = portable / ".write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return portable
    except OSError:
        pass
    if platform.system() == "Windows":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    elif platform.system() == "Darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    fallback = base / "SolarGridBillOps" / "data"
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback


from msedcl import checks as msedcl_checks
from msedcl import debug as msedcl_debug
from msedcl import excel_builder as msedcl_excel
from msedcl import extractor as msedcl_extractor
from msedcl import store as msedcl_store

_UI_DIST = RESOURCE_ROOT / "ui" / "dist"
UI_DIR = _UI_DIST if _UI_DIST.is_dir() else (RESOURCE_ROOT / "ui")
DATA_DIR = _resolve_data_dir()
STORE_PATH = DATA_DIR / "bills_store.json"
SETTINGS_PATH = DATA_DIR / "ui_settings.json"
ACTIVITY_PATH = DATA_DIR / "ui_activity.json"
DEFAULT_OUTPUT_DIR = DATA_DIR.parent / "output"
DEBUG_DIR = DATA_DIR / "debug"
MAX_REQUEST_BYTES = 150 * 1024 * 1024  # 150 MB batch PDF safety limit

LOCK = threading.RLock()

DEFAULT_SETTINGS = {
    "theme": "system",
    "output_dir": str(DEFAULT_OUTPUT_DIR),
    "auto_export_excel": False,
    "ask_save_location": True,
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _load_json(path: Path, default: Any) -> Any:
    if path.exists():
        try:
            with open(path, encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:
            return default
    return default


def _save_json_atomic(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".json.tmp")
    os.close(fd)
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False, default=str)
        shutil.move(tmp, str(path))
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def load_settings() -> dict:
    saved = _load_json(SETTINGS_PATH, {})
    merged = dict(DEFAULT_SETTINGS)
    if isinstance(saved, dict):
        merged.update({k: v for k, v in saved.items() if k in DEFAULT_SETTINGS})
    return merged


def save_settings(updates: dict) -> dict:
    current = load_settings()
    for k in DEFAULT_SETTINGS:
        if k in updates:
            val = updates[k]
            if k == "output_dir" and isinstance(val, str):
                val = val.strip() or DEFAULT_SETTINGS[k]
            current[k] = val
    _save_json_atomic(SETTINGS_PATH, current)
    return current


def load_activity() -> list[dict]:
    items = _load_json(ACTIVITY_PATH, [])
    return items if isinstance(items, list) else []


def append_activity(entries: list[dict]) -> None:
    if not entries:
        return
    current = load_activity()
    combined = entries + current
    _save_json_atomic(ACTIVITY_PATH, combined[:500])


def _bill_month(result: dict) -> str:
    f = result.get("fields", {})
    if result.get("bill_type") == "type2":
        return (f.get("bill_month") or "").strip()
    return (f.get("bill_date") or "")[:7]


def _bill_amount_info(result: dict) -> dict:
    """Normalize payable / credit-balance amounts across Type 1 and Type 2 bills."""
    f = result.get("fields", {})
    bt = result.get("bill_type", "type1")
    if bt == "type2":
        current = f.get("total_current_bill")
        payable = f.get("total_bill_rounded")
        if payable is None:
            payable = f.get("amount_due")
        arrears = (f.get("principal_arrears") or 0) + (f.get("interest_arrears") or 0)
        calculated = None
        if current is not None:
            calculated = round(
                (current or 0)
                + (f.get("current_interest") or 0)
                + (f.get("principal_arrears") or 0)
                + (f.get("interest_arrears") or 0),
                2,
            )
        is_credit = bool((calculated is not None and calculated < -0.05) or (payable == 0 and calculated and calculated < 0))
    else:
        current = f.get("current_bill_total")
        payable = f.get("bill_amount")
        if payable is None:
            payable = f.get("rounded_bill_amount")
        if payable is None:
            payable = f.get("net_bill_amount")
        arrears = f.get("total_arrears")
        calculated = None
        if current is not None and arrears is not None:
            calculated = round(current + arrears, 2)
        is_credit = bool(calculated is not None and calculated < -0.05)

    return {
        "current_total": current,
        "arrears_total": arrears,
        "payable": payable if payable is not None else 0.0,
        "raw_payable": payable,
        "calculated_total": calculated,
        "is_credit": is_credit,
        "credit_balance": abs(calculated) if is_credit and calculated is not None else 0.0,
    }


def _bill_units(result: dict) -> dict:
    mr = result.get("meter_readings", {})
    f = result.get("fields", {})
    if result.get("bill_type") == "type2":
        net = None
        for t in result.get("tables", []):
            if t.get("key") == "consumption":
                for row in t.get("rows", []):
                    if row.get("row") == "Difference":
                        net = row.get("kwh")
        return {
            "import": net,
            "export": None,
            "generation": None,
            "net_billed": net,
        }
    return {
        "import": (mr.get("import") or {}).get("consumption"),
        "export": (mr.get("export") or {}).get("consumption"),
        "generation": (mr.get("generation") or {}).get("consumption"),
        "net_billed": f.get("net_units") if f.get("net_units") is not None else f.get("total_consumption"),
    }


def _explain_warning(raw: str, result: dict) -> dict:
    """Turn raw validator messages into friendly, plain-English explanations."""
    amt = _bill_amount_info(result)
    lower = raw.lower()
    if "no value found for:" in lower:
        fields_part = raw.split(":", 1)[1].strip()
        if amt["is_credit"]:
            return {
                "severity": "info",
                "title": "Some payment fields are blank (credit balance bill)",
                "explanation": (
                    f"This account carries a credit balance of ₹{amt['credit_balance']:,.2f}, "
                    "so MSEDCL leaves payable amounts and prompt-payment discounts blank on the PDF."
                ),
                "raw": raw,
                "fields": [x.strip() for x in fields_part.split(",") if x.strip()],
            }
        return {
            "severity": "warning",
            "title": "Missing fields on this bill",
            "explanation": (
                "These fields were blank on the PDF or shifted outside the expected box. "
                "Open the Diagnostics tool to check the PDF layout if needed."
            ),
            "raw": raw,
            "fields": [x.strip() for x in fields_part.split(",") if x.strip()],
        }
    if "current_bill_total + total_arrears" in lower and amt["is_credit"]:
        return {
            "severity": "info",
            "title": "Zero payable due to credit balance",
            "explanation": (
                f"Charges plus arrears equal −₹{amt['credit_balance']:,.2f}, "
                "so the net bill payable is capped at ₹0.00 (the credit rolls forward)."
            ),
            "raw": raw,
        }
    if "template version" in lower or "page size" in lower:
        return {
            "severity": "error",
            "title": "Bill template or page size changed",
            "explanation": (
                "This PDF may use a newer or different MSEDCL template than the extractor was calibrated for. "
                "Double-check the extracted numbers carefully."
            ),
            "raw": raw,
        }
    if "differs from" in lower or "add up to" in lower or "meter table" in lower:
        return {
            "severity": "warning",
            "title": "Cross-check mismatch",
            "explanation": "Two numbers on the bill did not match each other. Please verify against the original PDF.",
            "raw": raw,
        }
    return {
        "severity": "warning",
        "title": "Review notice",
        "explanation": raw,
        "raw": raw,
    }


def _bill_summary(key: str, entry: dict) -> dict:
    r = entry.get("result", {})
    f = r.get("fields", {})
    amt = _bill_amount_info(r)
    units = _bill_units(r)
    raw_warnings = r.get("warnings") or []
    explained = [_explain_warning(w, r) for w in raw_warnings]
    hard_warnings = sum(1 for w in explained if w["severity"] in ("warning", "error"))
    return {
        "key": key,
        "bill_no": f.get("bill_no") or key,
        "bill_type": r.get("bill_type", "type1"),
        "type_name": r.get("type_name", ""),
        "consumer_name": (f.get("consumer_name") or "Unknown").strip(),
        "consumer_number": (f.get("consumer_number") or "").strip(),
        "meter_no": (f.get("meter_no") or "").strip(),
        "bill_date": f.get("bill_date") or "",
        "due_date": f.get("due_date") or "",
        "bill_month": _bill_month(r) or "unknown",
        "source_file": entry.get("source_file") or "",
        "added_at": entry.get("added_at"),
        "revised_at": entry.get("revised_at"),
        "revision_count": entry.get("revision_count", 0),
        "has_solar": bool(f.get("solar_agreement_date") or f.get("rooftop_solar") or units.get("generation")),
        "amount": amt,
        "units": units,
        "warning_count": len(raw_warnings),
        "hard_warning_count": hard_warnings,
        "info_warning_count": len(raw_warnings) - hard_warnings,
        "warnings": explained,
    }


def _build_consumers(store: dict) -> list[dict]:
    groups: dict[str, list[tuple[str, dict]]] = {}
    for key, entry in store.items():
        if not isinstance(entry, dict) or "result" not in entry:
            continue
        cons_no = (entry["result"].get("fields", {}).get("consumer_number") or "").strip() or "Unknown"
        groups.setdefault(cons_no, []).append((key, entry))

    consumers = []
    for cons_no in sorted(groups.keys()):
        items = sorted(
            groups[cons_no],
            key=lambda kv: (kv[1]["result"].get("fields", {}).get("bill_date") or ""),
            reverse=True,
        )
        results = [e["result"] for _, e in items]
        latest_entry = items[0][1]
        lf = latest_entry["result"].get("fields", {})
        continuity = msedcl_checks.cross_bill_continuity(results)
        gaps = msedcl_checks.gap_detection(results)
        summaries = [_bill_summary(k, e) for k, e in items]
        latest_summary = summaries[0]
        total_imp = sum((s["units"]["import"] or 0) for s in summaries)
        total_exp = sum((s["units"]["export"] or 0) for s in summaries)
        total_gen = sum((s["units"]["generation"] or 0) for s in summaries)
        is_solar = bool(lf.get("solar_agreement_date") or total_gen > 0 or total_exp > 0)
        latest_gen = latest_summary["units"]["generation"]
        zero_gen_alert = bool(is_solar and latest_gen == 0 and (latest_summary["units"]["import"] or 0) > 0)
        offset_pct = round((total_exp / total_imp) * 100, 1) if total_imp > 0 and total_exp > 0 else (
            round((total_gen / total_imp) * 100, 1) if total_imp > 0 and total_gen > 0 else None
        )
        consumers.append({
            "consumer_number": cons_no,
            "consumer_name": (lf.get("consumer_name") or "Unknown").strip(),
            "address": (lf.get("address") or "").strip(),
            "meter_no": (lf.get("meter_no") or "").strip(),
            "billing_unit": (lf.get("billing_unit") or "").strip(),
            "tariff_code": (lf.get("tariff_code") or "").strip(),
            "sanctioned_load_kw": lf.get("sanctioned_load_kw"),
            "solar_agreement_date": lf.get("solar_agreement_date"),
            "is_solar": is_solar,
            "bill_count": len(items),
            "bill_types": sorted({e["result"].get("bill_type", "type1") for _, e in items}),
            "latest_bill_date": lf.get("bill_date") or "",
            "latest_month": _bill_month(latest_entry["result"]),
            "latest_amount": _bill_amount_info(latest_entry["result"]),
            "latest_units": latest_summary["units"],
            "total_import": total_imp,
            "total_export": total_exp,
            "total_generation": total_gen,
            "solar_offset_pct": offset_pct,
            "zero_gen_alert": zero_gen_alert,
            "total_payable": round(sum((s["amount"]["payable"] or 0) for s in summaries), 2),
            "continuity_warnings": continuity,
            "missing_gaps": [
                {"from_month": a, "to_month": b, "missing_count": n}
                for a, b, n in gaps
            ],
            "alert_count": len(continuity) + len(gaps) + (1 if zero_gen_alert else 0),
            "bills": summaries,
        })
    return consumers


def _list_exports(output_dir: Path) -> list[dict]:
    if not output_dir.exists():
        return []
    files = []
    for p in sorted(output_dir.glob("*.xlsx"), key=lambda x: x.stat().st_mtime, reverse=True):
        if p.name.startswith("~$"):
            continue
        st = p.stat()
        files.append({
            "name": p.name,
            "path": str(p.resolve()),
            "size_bytes": st.st_size,
            "modified_at": datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds"),
            "is_latest": p.name == "bills_latest.xlsx",
        })
    return files


def _build_bootstrap() -> dict:
    with LOCK:
        settings = load_settings()
        store = msedcl_store.load(STORE_PATH)
        summaries = [
            _bill_summary(k, e)
            for k, e in store.items()
            if isinstance(e, dict) and "result" in e
        ]
        summaries.sort(key=lambda s: s.get("bill_date") or "", reverse=True)
        consumers = _build_consumers(store)

        # Monthly aggregation for dashboard charts
        month_agg: dict[str, dict] = {}
        for s in summaries:
            mk = s["bill_month"] or "unknown"
            bucket = month_agg.setdefault(mk, {
                "month": mk,
                "bill_count": 0,
                "payable": 0.0,
                "current_total": 0.0,
                "import_units": 0.0,
                "export_units": 0.0,
                "generation_units": 0.0,
                "net_units": 0.0,
                "credit_bills": 0,
                "warning_bills": 0,
            })
            bucket["bill_count"] += 1
            bucket["payable"] = round(bucket["payable"] + (s["amount"]["payable"] or 0), 2)
            bucket["current_total"] = round(bucket["current_total"] + (s["amount"]["current_total"] or 0), 2)
            bucket["import_units"] += s["units"]["import"] or 0
            bucket["export_units"] += s["units"]["export"] or 0
            bucket["generation_units"] += s["units"]["generation"] or 0
            bucket["net_units"] += s["units"]["net_billed"] or 0
            if s["amount"]["is_credit"]:
                bucket["credit_bills"] += 1
            if s["hard_warning_count"] > 0:
                bucket["warning_bills"] += 1

        monthly = [month_agg[k] for k in sorted(month_agg.keys())]
        months_sorted = sorted({s["bill_month"] for s in summaries if s["bill_month"]})

        t1_count = sum(1 for s in summaries if s["bill_type"] == "type1")
        t2_count = sum(1 for s in summaries if s["bill_type"] == "type2")
        credit_count = sum(1 for s in summaries if s["amount"]["is_credit"])
        hard_warn_bills = sum(1 for s in summaries if s["hard_warning_count"] > 0)
        info_warn_bills = sum(1 for s in summaries if s["info_warning_count"] > 0 and s["hard_warning_count"] == 0)
        cross_bill_alerts = sum(c["alert_count"] for c in consumers)

        # Latest month summary
        latest_month = months_sorted[-1] if months_sorted else None
        latest_month_data = month_agg.get(latest_month) if latest_month else None

        # Aggregate attention items (prioritized action queue for solar ops)
        attention = []
        for c in consumers:
            c["behind_latest_month"] = bool(latest_month and c["latest_month"] and c["latest_month"] < latest_month)
            if c.get("zero_gen_alert"):
                attention.append({
                    "severity": "warning",
                    "type": "zero_gen",
                    "consumer_number": c["consumer_number"],
                    "consumer_name": c["consumer_name"],
                    "title": f"Zero solar generation — {c['consumer_name']}",
                    "detail": f"Latest bill ({c['latest_month']}) recorded 0 kWh generation. Inverter may be offline.",
                })
            for g in c["missing_gaps"]:
                attention.append({
                    "severity": "warning",
                    "type": "missing_month",
                    "consumer_number": c["consumer_number"],
                    "consumer_name": c["consumer_name"],
                    "title": f"Missing {g['missing_count']} bill(s) — {c['consumer_name']}",
                    "detail": f"Gap between {g['from_month']} and {g['to_month']}.",
                })
            for w in c["continuity_warnings"]:
                attention.append({
                    "severity": "warning",
                    "type": "continuity",
                    "consumer_number": c["consumer_number"],
                    "consumer_name": c["consumer_name"],
                    "title": f"Meter / reading check — {c['consumer_name']}",
                    "detail": w,
                })
        for s in summaries:
            if s["hard_warning_count"] > 0:
                attention.append({
                    "severity": "warning",
                    "type": "bill_warning",
                    "bill_key": s["key"],
                    "title": f"Verify bill — {s['consumer_name']} ({s['bill_month']})",
                    "detail": s["warnings"][0]["explanation"] if s["warnings"] else "",
                })

        total_imp_all = sum((c["total_import"] or 0) for c in consumers)
        total_exp_all = sum((c["total_export"] or 0) for c in consumers)
        total_gen_all = sum((c["total_generation"] or 0) for c in consumers)
        portfolio_offset_pct = round((total_exp_all / total_imp_all) * 100, 1) if total_imp_all > 0 and total_exp_all > 0 else (
            round((total_gen_all / total_imp_all) * 100, 1) if total_imp_all > 0 and total_gen_all > 0 else None
        )
        solar_customers = sum(1 for c in consumers if c["is_solar"])
        latest_month_customers = sum(1 for c in consumers if c["latest_month"] == latest_month) if latest_month else 0
        total_capacity_kw = round(sum((c["sanctioned_load_kw"] or 0) for c in consumers), 2)

        output_dir = Path(settings["output_dir"])
        store_size = STORE_PATH.stat().st_size if STORE_PATH.exists() else 0

        # Ensure activity log reflects existing stored bills if brand new
        activity = load_activity()
        if not activity and summaries:
            seeded = [
                {
                    "id": f"seed-{s['key']}",
                    "timestamp": s["revised_at"] or s["added_at"] or _now_iso(),
                    "action": "revised" if s["revision_count"] > 0 else "added",
                    "source_file": s["source_file"],
                    "bill_key": s["key"],
                    "bill_no": s["bill_no"],
                    "bill_type": s["bill_type"],
                    "consumer_name": s["consumer_name"],
                    "consumer_number": s["consumer_number"],
                    "bill_month": s["bill_month"],
                    "revision_count": s["revision_count"],
                    "detail": "Loaded from existing bills_store.json",
                }
                for s in summaries
            ]
            activity = seeded

        return {
            "stats": {
                "total_bills": len(summaries),
                "total_consumers": len(consumers),
                "type1_count": t1_count,
                "type2_count": t2_count,
                "credit_bills": credit_count,
                "hard_warning_bills": hard_warn_bills,
                "info_warning_bills": info_warn_bills,
                "cross_bill_alerts": cross_bill_alerts,
                "latest_month": latest_month,
                "latest_month_payable": latest_month_data["payable"] if latest_month_data else 0.0,
                "latest_month_current": latest_month_data["current_total"] if latest_month_data else 0.0,
                "latest_month_gen": latest_month_data["generation_units"] if latest_month_data else 0.0,
                "latest_month_export": latest_month_data["export_units"] if latest_month_data else 0.0,
                "latest_month_import": latest_month_data["import_units"] if latest_month_data else 0.0,
                "latest_month_customers": latest_month_customers,
                "solar_customers": solar_customers,
                "total_generation": total_gen_all,
                "total_export": total_exp_all,
                "total_import": total_imp_all,
                "portfolio_offset_pct": portfolio_offset_pct,
                "total_capacity_kw": total_capacity_kw,
                "total_credit_balance": round(
                    sum(c["latest_amount"]["credit_balance"] for c in consumers if c["latest_amount"]["is_credit"]),
                    2,
                ),
            },
            "bills": summaries,
            "consumers": consumers,
            "monthly": monthly,
            "months": months_sorted,
            "attention": attention,
            "activity": activity,
            "exports": _list_exports(output_dir),
            "settings": settings,
            "storage": {
                "app_name": APP_NAME,
                "version": APP_VERSION,
                "store_path": str(STORE_PATH.resolve()),
                "exists": STORE_PATH.exists(),
                "size_bytes": store_size,
                "app_root": str(APP_ROOT.resolve()),
                "data_dir": str(DATA_DIR.resolve()),
                "platform": platform.system(),
            },
            "templates": [
                {"id": "type1", "name": "Type 1 — Marathi Labels", "version": "CB 6.3.10 EB", "pages": 2},
                {"id": "type2", "name": "Type 2 — English Labels", "version": "CB 6.2.5 EB", "pages": 3},
            ],
        }


def _open_in_os(target: Path) -> None:
    system = platform.system()
    if system == "Windows":
        os.startfile(str(target))  # type: ignore[attr-defined]
    elif system == "Darwin":
        subprocess.Popen(["open", str(target)])
    else:
        subprocess.Popen(["xdg-open", str(target)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _extract_and_upsert_paths(file_items: list[tuple[str, str]]) -> dict:
    """file_items: list of (display_filename, actual_path_on_disk)."""
    with LOCK:
        settings = load_settings()
        store = msedcl_store.load(STORE_PATH)
        items_out = []
        audit_entries = []
        activity_entries = []
        counts = {"added": 0, "skipped": 0, "revised": 0, "failed": 0}

        for display_name, disk_path in file_items:
            ts = _now_iso()
            try:
                result = msedcl_extractor.extract(disk_path)
            except Exception as exc:
                counts["failed"] += 1
                msg = str(exc)
                items_out.append({
                    "source_file": display_name,
                    "action": "failed",
                    "error": msg,
                    "consumer_name": "",
                    "consumer_number": "",
                    "bill_type": "",
                    "warning_count": 0,
                })
                activity_entries.append({
                    "id": f"act-{datetime.now().timestamp()}-{len(activity_entries)}",
                    "timestamp": ts,
                    "action": "failed",
                    "source_file": display_name,
                    "bill_key": "",
                    "bill_no": "",
                    "bill_type": "",
                    "consumer_name": "",
                    "consumer_number": "",
                    "bill_month": "",
                    "revision_count": 0,
                    "detail": msg,
                })
                continue

            action, _ = msedcl_store.upsert(store, result, source_file=display_name)
            counts[action] += 1
            f = result.get("fields", {})
            key = msedcl_store._bill_key(result)
            entry = store.get(key, {})
            summary = _bill_summary(key, entry)

            items_out.append({
                "source_file": display_name,
                "action": action,
                "key": key,
                "bill_no": summary["bill_no"],
                "bill_type": summary["bill_type"],
                "type_name": summary["type_name"],
                "consumer_name": summary["consumer_name"],
                "consumer_number": summary["consumer_number"],
                "bill_month": summary["bill_month"],
                "warning_count": summary["warning_count"],
                "hard_warning_count": summary["hard_warning_count"],
                "is_credit": summary["amount"]["is_credit"],
                "revision_count": summary["revision_count"],
            })
            audit_entries.append({
                "timestamp": ts,
                "source_file": display_name,
                "action": action,
                "result": result,
                "revision_count": summary["revision_count"],
            })
            activity_entries.append({
                "id": f"act-{datetime.now().timestamp()}-{len(activity_entries)}",
                "timestamp": ts,
                "action": action,
                "source_file": display_name,
                "bill_key": key,
                "bill_no": summary["bill_no"],
                "bill_type": summary["bill_type"],
                "consumer_name": summary["consumer_name"],
                "consumer_number": summary["consumer_number"],
                "bill_month": summary["bill_month"],
                "revision_count": summary["revision_count"],
                "detail": f"{summary['type_name']} · {summary['warning_count']} notice(s)" if summary["warning_count"] else summary["type_name"],
            })

        msedcl_store.save(store, STORE_PATH)
        append_activity(activity_entries)

        export_result = None
        if settings.get("auto_export_excel") and (counts["added"] or counts["revised"]):
            export_result = _run_excel_export(store, settings["output_dir"], audit_entries)

        return {
            "counts": counts,
            "items": items_out,
            "export": export_result,
        }


def _audit_entries_from_activity(store: dict) -> list[dict]:
    audit_entries = []
    for a in load_activity()[:100]:
        k = a.get("bill_key")
        if a.get("action") in ("added", "skipped", "revised") and k in store:
            audit_entries.append({
                "timestamp": a.get("timestamp", _now_iso()),
                "source_file": a.get("source_file", ""),
                "action": a.get("action", "added"),
                "result": store[k]["result"],
                "revision_count": a.get("revision_count", 0),
            })
    return audit_entries


def _build_excel_bytes(store: dict, audit_entries: list[dict] | None = None) -> tuple[str, bytes, int]:
    """Build workbook in a temporary folder and return (suggested_filename, raw_bytes, bill_count)."""
    all_r = msedcl_store.all_results(store)
    if audit_entries is None:
        audit_entries = _audit_entries_from_activity(store)
    tmp_dir = Path(tempfile.mkdtemp(prefix="msedcl_xlsx_"))
    try:
        xlsx_path, _ = msedcl_excel.build_workbook(
            all_r,
            output_dir=str(tmp_dir),
            audit_entries=audit_entries,
        )
        p = Path(xlsx_path)
        return p.name, p.read_bytes(), len(all_r)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def _run_excel_export(store: dict, output_dir_str: str, audit_entries: list[dict] | None = None) -> dict:
    output_dir = Path(output_dir_str or DEFAULT_OUTPUT_DIR)
    output_dir.mkdir(parents=True, exist_ok=True)
    all_r = msedcl_store.all_results(store)
    if audit_entries is None:
        audit_entries = _audit_entries_from_activity(store)
    xlsx_path, latest_path = msedcl_excel.build_workbook(
        all_r,
        output_dir=str(output_dir),
        audit_entries=audit_entries,
    )
    append_activity([{
        "id": f"exp-{datetime.now().timestamp()}",
        "timestamp": _now_iso(),
        "action": "exported",
        "source_file": Path(xlsx_path).name,
        "bill_key": "",
        "bill_no": "",
        "bill_type": "",
        "consumer_name": "",
        "consumer_number": "",
        "bill_month": "",
        "revision_count": 0,
        "detail": f"Exported {len(all_r)} bill(s) to {output_dir}",
    }])
    return {
        "xlsx_name": Path(xlsx_path).name,
        "xlsx_path": str(Path(xlsx_path).resolve()),
        "latest_name": Path(latest_path).name,
        "latest_path": str(Path(latest_path).resolve()),
        "bill_count": len(all_r),
    }


def _safe_child_path(base_dir: Path, filename: str) -> Path | None:
    if not filename or "/" in filename or "\\" in filename or ".." in filename:
        return None
    candidate = (base_dir / filename).resolve()
    try:
        candidate.relative_to(base_dir.resolve())
    except ValueError:
        return None
    return candidate


# ── HTTP Handler ──────────────────────────────────────────────────────────────

class BillAppHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return  # Keep terminal output quiet

    def _send_json(self, payload: Any, status: int = 200) -> None:
        raw = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(raw)

    def _send_bytes(self, data: bytes, content_type: str, download_name: str | None = None) -> None:
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        if download_name:
            safe_name = download_name.replace('"', "")
            self.send_header("Content-Disposition", f'attachment; filename="{safe_name}"')
        self.end_headers()
        self.wfile.write(data)

    def _read_json(self) -> dict:
        raw_len = self.headers.get("Content-Length") or "0"
        try:
            length = int(raw_len)
        except ValueError as exc:
            raise ValueError("Invalid Content-Length header.") from exc
        if length <= 0:
            return {}
        if length > MAX_REQUEST_BYTES:
            raise ValueError("Upload batch is too large (limit: 150 MB).")
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            raise ValueError("Invalid JSON request body.") from exc
        if not isinstance(data, dict):
            raise ValueError("Expected a JSON object.")
        return data

    # ── GET ───────────────────────────────────────────────────────────────────

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        try:
            if path == "/api/bootstrap":
                return self._send_json(_build_bootstrap())

            if path == "/api/health":
                return self._send_json({"ok": True, "app": APP_NAME, "version": APP_VERSION})

            if path.startswith("/api/bills/"):
                key = urllib.parse.unquote(path[len("/api/bills/"):])
                if key.endswith("/json"):
                    key = key[:-5]
                    with LOCK:
                        store = msedcl_store.load(STORE_PATH)
                        entry = store.get(key)
                    if not entry:
                        return self._send_json({"error": "Bill not found"}, 404)
                    data = json.dumps(entry["result"], indent=2, ensure_ascii=False, default=str).encode("utf-8")
                    fname = f"bill_{key.replace('|', '_')}.json"
                    return self._send_bytes(data, "application/json; charset=utf-8", fname)
                with LOCK:
                    store = msedcl_store.load(STORE_PATH)
                    entry = store.get(key)
                if not entry:
                    return self._send_json({"error": "Bill not found"}, 404)
                return self._send_json({
                    "summary": _bill_summary(key, entry),
                    "entry": {
                        "source_file": entry.get("source_file"),
                        "added_at": entry.get("added_at"),
                        "revised_at": entry.get("revised_at"),
                        "revision_count": entry.get("revision_count", 0),
                        "hash": entry.get("hash"),
                        "history": entry.get("history", []),
                    },
                    "result": entry["result"],
                })

            if path == "/api/store/backup":
                with LOCK:
                    store = msedcl_store.load(STORE_PATH)
                data = json.dumps(store, indent=2, ensure_ascii=False, default=str).encode("utf-8")
                stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
                return self._send_bytes(data, "application/json; charset=utf-8", f"bills_store_backup_{stamp}.json")

            if path == "/api/exports/download":
                name = (qs.get("name") or [""])[0]
                with LOCK:
                    out_dir = Path(load_settings()["output_dir"])
                target = _safe_child_path(out_dir, name)
                if not target or not target.exists():
                    return self._send_json({"error": "File not found"}, 404)
                return self._send_bytes(
                    target.read_bytes(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    target.name,
                )

            if path == "/api/debug/download":
                name = (qs.get("name") or [""])[0]
                target = _safe_child_path(DEBUG_DIR, name)
                if not target or not target.exists():
                    return self._send_json({"error": "File not found"}, 404)
                return self._send_bytes(target.read_bytes(), "application/pdf", target.name)

            # Static UI files
            return self._serve_static(path)
        except Exception as exc:
            return self._send_json({"error": str(exc)}, 500)

    def _serve_static(self, req_path: str) -> None:
        if req_path == "/" or req_path == "":
            rel = "index.html"
        else:
            rel = req_path.lstrip("/")
        if ".." in rel:
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        file_path = (UI_DIR / rel).resolve()
        try:
            file_path.relative_to(UI_DIR.resolve())
        except ValueError:
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        if not file_path.is_file():
            file_path = UI_DIR / "index.html"
        ctype, _ = mimetypes.guess_type(str(file_path))
        if not ctype:
            ctype = "application/octet-stream"
        if ctype.startswith("text/") or ctype == "application/javascript":
            ctype += "; charset=utf-8"
        self._send_bytes(file_path.read_bytes(), ctype)

    # ── POST ──────────────────────────────────────────────────────────────────

    def do_POST(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            body = self._read_json()

            if path == "/api/import/upload":
                files = body.get("files") or []
                if not files:
                    return self._send_json({"error": "No PDF files supplied."}, 400)
                tmp_dir = Path(tempfile.mkdtemp(prefix="msedcl_ui_"))
                file_items = []
                pre_failed = []
                try:
                    for idx, item in enumerate(files):
                        raw_name = os.path.basename(str(item.get("name") or f"bill_{idx}.pdf"))
                        name = "".join(c for c in raw_name if c not in '\r\n\0') or f"bill_{idx}.pdf"
                        b64 = item.get("content_base64") or ""
                        if "," in b64 and b64.startswith("data:"):
                            b64 = b64.split(",", 1)[1]
                        try:
                            raw = base64.b64decode(b64)
                        except Exception:
                            pre_failed.append({"source_file": name, "action": "failed", "error": "Could not decode file data.", "consumer_name": "", "consumer_number": "", "bill_type": "", "warning_count": 0})
                            continue
                        if not raw.startswith(b"%PDF"):
                            pre_failed.append({"source_file": name, "action": "failed", "error": "Not a valid PDF file.", "consumer_name": "", "consumer_number": "", "bill_type": "", "warning_count": 0})
                            continue
                        dest = tmp_dir / f"{idx}_{name}"
                        dest.write_bytes(raw)
                        file_items.append((name, str(dest)))
                    res = _extract_and_upsert_paths(file_items) if file_items else {
                        "counts": {"added": 0, "skipped": 0, "revised": 0, "failed": 0},
                        "items": [],
                        "export": None,
                    }
                    if pre_failed:
                        res["counts"]["failed"] += len(pre_failed)
                        res["items"].extend(pre_failed)
                    return self._send_json(res)
                finally:
                    shutil.rmtree(tmp_dir, ignore_errors=True)

            if path == "/api/export/excel":
                with LOCK:
                    settings = load_settings()
                    out_dir = body.get("output_dir") or settings["output_dir"]
                    store = msedcl_store.load(STORE_PATH)
                    if not store:
                        return self._send_json({"error": "No bills stored yet. Import PDF bills first."}, 400)
                    res = _run_excel_export(store, out_dir)
                    res["exports"] = _list_exports(Path(out_dir))
                return self._send_json(res)

            if path == "/api/export/excel-file":
                with LOCK:
                    store = msedcl_store.load(STORE_PATH)
                    if not store:
                        return self._send_json({"error": "No bills stored yet. Import PDF bills first."}, 400)
                    filename, data, bill_count = _build_excel_bytes(store)
                self.send_response(200)
                self.send_header("Content-Type", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
                self.send_header("X-Suggested-Filename", filename)
                self.send_header("X-Bill-Count", str(bill_count))
                self.end_headers()
                self.wfile.write(data)
                return

            if path == "/api/activity/export-saved":
                filename = str(body.get("filename") or "bills.xlsx")
                bill_count = int(body.get("bill_count") or 0)
                location = str(body.get("location") or "user-selected location")
                with LOCK:
                    append_activity([{
                        "id": f"exp-{datetime.now().timestamp()}",
                        "timestamp": _now_iso(),
                        "action": "exported",
                        "source_file": filename,
                        "bill_key": "",
                        "bill_no": "",
                        "bill_type": "",
                        "consumer_name": "",
                        "consumer_number": "",
                        "bill_month": "",
                        "revision_count": 0,
                        "detail": f"Saved {bill_count} bill(s) to {location}",
                    }])
                return self._send_json({"ok": True})

            if path == "/api/exports/open":
                name = body.get("name") or ""
                with LOCK:
                    out_dir = Path(load_settings()["output_dir"])
                target = out_dir if body.get("folder") else _safe_child_path(out_dir, name)
                if not target or not target.exists():
                    return self._send_json({"error": "File or folder not found"}, 404)
                _open_in_os(target)
                return self._send_json({"ok": True})

            if path == "/api/settings":
                with LOCK:
                    saved = save_settings(body)
                return self._send_json({"settings": saved})

            if path == "/api/store/restore":
                mode = body.get("mode", "merge")  # "merge" or "replace"
                incoming = body.get("store")
                if not isinstance(incoming, dict):
                    return self._send_json({"error": "Invalid backup JSON format."}, 400)
                with LOCK:
                    if mode == "replace":
                        new_store = {k: v for k, v in incoming.items() if isinstance(v, dict) and "result" in v}
                        added = len(new_store)
                        skipped = 0
                        revised = 0
                    else:
                        new_store = msedcl_store.load(STORE_PATH)
                        added = skipped = revised = 0
                        for _, entry in incoming.items():
                            if isinstance(entry, dict) and "result" in entry:
                                action, _ = msedcl_store.upsert(
                                    new_store, entry["result"], source_file=entry.get("source_file", "backup.json")
                                )
                                if action == "added":
                                    added += 1
                                elif action == "revised":
                                    revised += 1
                                else:
                                    skipped += 1
                    msedcl_store.save(new_store, STORE_PATH)
                    append_activity([{
                        "id": f"restore-{datetime.now().timestamp()}",
                        "timestamp": _now_iso(),
                        "action": "restored",
                        "source_file": f"backup ({mode})",
                        "bill_key": "",
                        "bill_no": "",
                        "bill_type": "",
                        "consumer_name": "",
                        "consumer_number": "",
                        "bill_month": "",
                        "revision_count": 0,
                        "detail": f"Added {added}, revised {revised}, skipped {skipped}",
                    }])
                return self._send_json({"added": added, "revised": revised, "skipped": skipped})

            if path == "/api/store/reset":
                with LOCK:
                    backup_path = None
                    if body.get("backup_first") and STORE_PATH.exists():
                        stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
                        backup_path = DATA_DIR / f"bills_store_backup_{stamp}.json"
                        shutil.copy2(STORE_PATH, backup_path)
                    msedcl_store.save({}, STORE_PATH)
                    append_activity([{
                        "id": f"reset-{datetime.now().timestamp()}",
                        "timestamp": _now_iso(),
                        "action": "reset",
                        "source_file": "bills_store.json",
                        "bill_key": "",
                        "bill_no": "",
                        "bill_type": "",
                        "consumer_name": "",
                        "consumer_number": "",
                        "bill_month": "",
                        "revision_count": 0,
                        "detail": f"Store cleared" + (f" (backup saved: {backup_path.name})" if backup_path else ""),
                    }])
                return self._send_json({"ok": True, "backup_path": str(backup_path) if backup_path else None})

            if path == "/api/debug/boxes-file":
                source_pdf, display_name, cleanup_dir = self._resolve_debug_pdf(body)
                tmp_out_dir = Path(tempfile.mkdtemp(prefix="msedcl_dbg_out_"))
                try:
                    safe_stem = "".join(c if c.isalnum() or c in "-_." else "_" for c in Path(display_name).stem)
                    out_name = f"debug_boxes_{safe_stem}.pdf"
                    out_path = tmp_out_dir / out_name
                    msedcl_debug.draw_boxes(str(source_pdf), str(out_path))
                    data = out_path.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/pdf")
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Disposition", f'attachment; filename="{out_name}"')
                    self.send_header("X-Suggested-Filename", out_name)
                    self.end_headers()
                    self.wfile.write(data)
                    return
                finally:
                    shutil.rmtree(tmp_out_dir, ignore_errors=True)
                    if cleanup_dir:
                        shutil.rmtree(cleanup_dir, ignore_errors=True)

            if path == "/api/debug/boxes":
                source_pdf, display_name, cleanup_dir = self._resolve_debug_pdf(body)
                try:
                    DEBUG_DIR.mkdir(parents=True, exist_ok=True)
                    safe_stem = "".join(c if c.isalnum() or c in "-_." else "_" for c in Path(display_name).stem)
                    out_name = f"debug_boxes_{safe_stem}.pdf"
                    out_path = DEBUG_DIR / out_name
                    msedcl_debug.draw_boxes(str(source_pdf), str(out_path))
                    return self._send_json({
                        "ok": True,
                        "name": out_name,
                        "path": str(out_path.resolve()),
                        "download_url": f"/api/debug/download?name={urllib.parse.quote(out_name)}",
                    })
                finally:
                    if cleanup_dir:
                        shutil.rmtree(cleanup_dir, ignore_errors=True)

            if path == "/api/debug/words":
                page_no = int(body.get("page") or 0)
                source_pdf, display_name, cleanup_dir = self._resolve_debug_pdf(body)
                try:
                    import pymupdf as fitz
                    doc = fitz.open(str(source_pdf))
                    if page_no < 0 or page_no >= doc.page_count:
                        return self._send_json(
                            {"error": f"Page {page_no} out of range (PDF has {doc.page_count} page(s))."},
                            400,
                        )
                    words = [
                        {
                            "x0": round(w[0], 1),
                            "y0": round(w[1], 1),
                            "x1": round(w[2], 1),
                            "y1": round(w[3], 1),
                            "text": w[4],
                        }
                        for w in doc[page_no].get_text("words")
                    ]
                    return self._send_json({
                        "name": display_name,
                        "page": page_no,
                        "page_count": doc.page_count,
                        "word_count": len(words),
                        "words": words[:1500],
                    })
                finally:
                    if cleanup_dir:
                        shutil.rmtree(cleanup_dir, ignore_errors=True)

            return self._send_json({"error": "Not found"}, 404)
        except Exception as exc:
            return self._send_json({"error": str(exc)}, 500)

    def _resolve_debug_pdf(self, body: dict) -> tuple[Path, str, Path | None]:
        b64 = body.get("content_base64") or ""
        name = os.path.basename(str(body.get("name") or "bill.pdf"))
        if not b64:
            raise ValueError("Please choose a PDF file first.")
        if "," in b64 and b64.startswith("data:"):
            b64 = b64.split(",", 1)[1]
        raw = base64.b64decode(b64)
        if not raw.startswith(b"%PDF"):
            raise ValueError("Selected file is not a valid PDF.")
        tmp_dir = Path(tempfile.mkdtemp(prefix="msedcl_dbg_"))
        dest = tmp_dir / name
        dest.write_bytes(raw)
        return dest, name, tmp_dir

    # ── DELETE ────────────────────────────────────────────────────────────────

    def do_DELETE(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path.startswith("/api/bills/"):
            key = urllib.parse.unquote(path[len("/api/bills/"):])
            with LOCK:
                store = msedcl_store.load(STORE_PATH)
                entry = store.pop(key, None)
                if entry is None:
                    return self._send_json({"error": "Bill not found"}, 404)
                msedcl_store.save(store, STORE_PATH)
                f = entry.get("result", {}).get("fields", {})
                append_activity([{
                    "id": f"del-{datetime.now().timestamp()}",
                    "timestamp": _now_iso(),
                    "action": "deleted",
                    "source_file": entry.get("source_file", ""),
                    "bill_key": key,
                    "bill_no": f.get("bill_no") or key,
                    "bill_type": entry.get("result", {}).get("bill_type", ""),
                    "consumer_name": (f.get("consumer_name") or "").strip(),
                    "consumer_number": (f.get("consumer_number") or "").strip(),
                    "bill_month": _bill_month(entry.get("result", {})),
                    "revision_count": entry.get("revision_count", 0),
                    "detail": "Removed from local store",
                }])
            return self._send_json({"ok": True})
        return self._send_json({"error": "Not found"}, 404)


# ── Server & Window Launcher ──────────────────────────────────────────────────

def _pick_free_port(preferred: int = 0) -> int:
    if preferred:
        return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _try_native_window(url: str) -> bool:
    """Open inside pywebview if a GUI backend works on this OS; else return False."""
    try:
        import webview
    except Exception:
        return False
    # Quick probe on Linux: pywebview needs GTK (gi) or Qt bindings installed.
    if platform.system() == "Linux":
        has_backend = False
        for mod in ("gi", "PyQt6", "PyQt5", "PySide6"):
            try:
                __import__(mod)
                has_backend = True
                break
            except Exception:
                pass
        if not has_backend:
            return False
    try:
        win_holder: dict[str, Any] = {"window": None}

        class NativeBridge:
            def save_file_as(self, suggested_name: str, content_base64: str, file_types: list[str] | None = None) -> dict:
                win = win_holder["window"]
                if win is None:
                    return {"cancelled": True}
                save_dialog = getattr(getattr(webview, "FileDialog", None), "SAVE", None)
                if save_dialog is None:
                    save_dialog = webview.SAVE_DIALOG
                result = win.create_file_dialog(
                    save_dialog,
                    save_filename=suggested_name,
                    file_types=tuple(file_types or ()),
                )
                if not result:
                    return {"cancelled": True}
                chosen = result[0] if isinstance(result, (list, tuple)) else result
                dest = Path(str(chosen))
                dest.write_bytes(base64.b64decode(content_base64))
                return {"saved": True, "path": str(dest), "filename": dest.name}

        win_holder["window"] = webview.create_window(
            APP_NAME,
            url,
            width=1360,
            height=860,
            min_size=(960, 640),
            text_select=True,
            js_api=NativeBridge(),
        )
        webview.start()
        return True
    except Exception:
        return False


def main() -> None:
    ap = argparse.ArgumentParser(description=f"Launch {APP_NAME} desktop UI.")
    ap.add_argument("--browser", action="store_true", help="Open in default browser instead of native window.")
    ap.add_argument("--port", type=int, default=0, help="Port to listen on (default: auto).")
    ap.add_argument("--no-open", action="store_true", help="Start server without opening a window/browser.")
    args = ap.parse_args()

    port = _pick_free_port(args.port)
    server = ThreadingHTTPServer(("127.0.0.1", port), BillAppHandler)
    url = f"http://127.0.0.1:{port}/"

    if args.no_open:
        print(f"{APP_NAME} v{APP_VERSION} running at {url}")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    if not args.browser and _try_native_window(url):
        server.shutdown()
        server.server_close()
        return

    print(f"Opening {APP_NAME} in your browser: {url}")
    print("Press Ctrl+C in this window to stop the app.")
    webbrowser.open(url)
    try:
        thread.join()
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
