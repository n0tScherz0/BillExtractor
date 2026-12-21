"""
FastAPI backend for MSEDCL Bill Studio.

Production-ready local REST API wrapping msedcl/ extraction, persistent store,
cross-bill continuity checks, selectable export folder settings, and Excel
workbook generation. Serves the built React SPA from web/dist/ when present.
"""
from __future__ import annotations

import json
import logging
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from msedcl.checks import cross_bill_continuity, gap_detection
from msedcl.excel_builder import build_workbook
from msedcl.extractor import extract
from msedcl.store import all_results as store_all
from msedcl.store import load as load_store
from msedcl.store import save as save_store
from msedcl.store import upsert as upsert_store

try:
    import pymupdf as fitz
except ImportError:
    import fitz

APP_VERSION = "1.0.0"
MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 50 MB per PDF

logger = logging.getLogger("bill_studio")


# ── Runtime path resolution (source vs PyInstaller frozen .exe) ───────────────

def _resolve_dirs() -> tuple[Path, Path]:
    if getattr(sys, "frozen", False):
        bundle_dir = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
        exe_dir = Path(sys.executable).resolve().parent
        probe = exe_dir / ".write_probe"
        try:
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            data_root = exe_dir
        except OSError:
            base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "Documents")
            data_root = base / "MSEDCL Bill Studio"
        return bundle_dir, data_root
    repo_root = Path(__file__).resolve().parent.parent
    return repo_root, repo_root


BUNDLE_DIR, DATA_ROOT = _resolve_dirs()
DATA_DIR = DATA_ROOT / "data"
STORE_PATH = DATA_DIR / "bills_store.json"
AUDIT_PATH = DATA_DIR / "audit_log.json"
SETTINGS_PATH = DATA_DIR / "settings.json"
UPLOADS_DIR = DATA_DIR / "uploads"
DEFAULT_OUTPUT_DIR = DATA_ROOT / "output"
DEFAULT_BILLS_DIR = DATA_ROOT / "bills"
LEGACY_SAMPLES_DIR = DATA_ROOT / "samples"
WEB_DIST_DIR = BUNDLE_DIR / "web" / "dist"

_STATE_LOCK = threading.RLock()
_DESKTOP_WINDOW: Any = None


def set_desktop_window(window: Any) -> None:
    """Register the live pywebview window so native folder dialogs attach cleanly."""
    global _DESKTOP_WINDOW
    _DESKTOP_WINDOW = window


def _ensure_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    DEFAULT_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    DEFAULT_BILLS_DIR.mkdir(parents=True, exist_ok=True)


def _atomic_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".json.tmp")
    os.close(fd)
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False, default=str)
        shutil.move(tmp, str(path))
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _check_dir_writable(path: Path) -> tuple[bool, str | None]:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".bill_studio_write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return True, None
    except OSError as exc:
        return False, str(exc)


# ── Settings persistence (custom export folder, etc.) ─────────────────────────

def _load_settings() -> dict[str, Any]:
    with _STATE_LOCK:
        if SETTINGS_PATH.exists():
            try:
                data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
            except (OSError, json.JSONDecodeError) as exc:
                logger.warning("Could not read settings.json: %s", exc)
        return {}


def _save_settings(settings: dict[str, Any]) -> None:
    with _STATE_LOCK:
        _atomic_write_json(SETTINGS_PATH, settings)


def _get_export_dir() -> Path:
    settings = _load_settings()
    raw = (settings.get("export_dir") or "").strip()
    if raw:
        return Path(raw).expanduser()
    return DEFAULT_OUTPUT_DIR


def _get_bills_dir() -> Path:
    settings = _load_settings()
    raw = (settings.get("bills_dir") or "").strip()
    if raw:
        return Path(raw).expanduser()
    return DEFAULT_BILLS_DIR


def _list_folder_pdfs(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() == ".pdf")


def _settings_payload() -> dict[str, Any]:
    export_dir = _get_export_dir()
    default_resolved = DEFAULT_OUTPUT_DIR.resolve()
    try:
        export_resolved = export_dir.resolve()
    except OSError:
        export_resolved = export_dir
    is_custom = export_resolved != default_resolved
    exists = export_dir.is_dir()
    writable = False
    if exists:
        try:
            probe = export_dir / ".bill_studio_write_test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            writable = True
        except OSError:
            writable = False

    bills_dir = _get_bills_dir()
    default_bills_resolved = DEFAULT_BILLS_DIR.resolve()
    try:
        bills_resolved = bills_dir.resolve()
    except OSError:
        bills_resolved = bills_dir
    bills_is_custom = bills_resolved != default_bills_resolved
    bills_exists = bills_dir.is_dir()
    bills_pdf_count = len(_list_folder_pdfs(bills_dir)) if bills_exists else 0

    return {
        "export_dir": str(export_dir),
        "default_export_dir": str(DEFAULT_OUTPUT_DIR),
        "is_custom": is_custom,
        "exists": exists,
        "writable": writable,
        "bills_dir": str(bills_dir),
        "default_bills_dir": str(DEFAULT_BILLS_DIR),
        "bills_is_custom": bills_is_custom,
        "bills_exists": bills_exists,
        "bills_pdf_count": bills_pdf_count,
    }


# ── Safe store loader (protects against corrupt JSON) ─────────────────────────

def _safe_load_store() -> dict[str, Any]:
    with _STATE_LOCK:
        if not STORE_PATH.exists():
            return {}
        try:
            return load_store(STORE_PATH)
        except (OSError, json.JSONDecodeError) as exc:
            logger.error("Corrupted store detected: %s", exc)
            backup = DATA_DIR / f"bills_store.corrupt_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            try:
                shutil.copy2(str(STORE_PATH), str(backup))
            except OSError:
                pass
            raise HTTPException(
                status_code=500,
                detail=f"The local bill database could not be read. A backup was saved to {backup.name}.",
            ) from exc


# ── Audit log persistence ─────────────────────────────────────────────────────

def _load_audit() -> list[dict[str, Any]]:
    with _STATE_LOCK:
        if AUDIT_PATH.exists():
            try:
                data = json.loads(AUDIT_PATH.read_text(encoding="utf-8"))
                return data if isinstance(data, list) else []
            except (OSError, json.JSONDecodeError):
                return []
        return []


def _save_audit(entries: list[dict[str, Any]]) -> None:
    with _STATE_LOCK:
        _atomic_write_json(AUDIT_PATH, entries[-500:])


def _append_audit(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    with _STATE_LOCK:
        existing = _load_audit()
        existing.extend(entries)
        _save_audit(existing)
        return existing


# ── Helpers for safe filenames, PDF lookup, numbers, and summaries ────────────

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._\-() ]+")


def _sanitize_filename(name: str) -> str:
    base = os.path.basename(name or "bill.pdf").strip()
    cleaned = _SAFE_NAME_RE.sub("_", base)
    if not cleaned.lower().endswith(".pdf"):
        cleaned += ".pdf"
    return cleaned or "bill.pdf"


def _num(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    try:
        return float(str(val).replace(",", "").strip())
    except ValueError:
        return None


def _month_key(result: dict[str, Any]) -> str:
    f = result.get("fields", {})
    if result.get("bill_type") == "type2":
        return (f.get("bill_month") or "").strip()
    return (f.get("bill_date") or "")[:7]


def _resolve_pdf_path(entry: dict[str, Any], key: str) -> Path | None:
    stored_rel = entry.get("stored_pdf")
    if stored_rel:
        candidate = (DATA_DIR / stored_rel).resolve()
        try:
            candidate.relative_to(DATA_DIR.resolve())
            if candidate.is_file():
                return candidate
        except ValueError:
            pass
    source_file = entry.get("source_file") or ""
    if source_file:
        safe = _sanitize_filename(source_file)
        for folder in (UPLOADS_DIR, _get_bills_dir(), DEFAULT_BILLS_DIR, LEGACY_SAMPLES_DIR):
            for name in (source_file, safe):
                p = folder / os.path.basename(name)
                if p.is_file():
                    return p
    key_safe = re.sub(r"[^A-Za-z0-9._-]+", "_", key)
    candidate = UPLOADS_DIR / f"{key_safe}.pdf"
    if candidate.is_file():
        return candidate
    return None


def _is_credit_clamped_bill(result: dict[str, Any]) -> bool:
    f = result.get("fields", {})
    arrears = _num(f.get("total_arrears"))
    if arrears is None:
        arrears = _num(f.get("net_arrears"))
    net = _num(f.get("net_bill_amount"))
    if net is None:
        net = _num(f.get("rounded_bill_amount"))
    return (arrears is not None and arrears < 0) and (net is not None and net <= 0)


def _classify_warnings(result: dict[str, Any]) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    credit_clamped = _is_credit_clamped_bill(result)
    for w in result.get("warnings", []):
        wl = w.lower()
        if credit_clamped and (
            wl.startswith("no value found for:")
            or "net_bill_amount is 0.0" in wl
        ):
            out.append({
                "severity": "info",
                "label": "Credit balance",
                "message": w,
            })
        else:
            out.append({
                "severity": "warning",
                "label": "Review",
                "message": w,
            })
    return out


def _extract_channel_value(result: dict[str, Any], channel: str) -> float | None:
    mr = result.get("meter_readings") or {}
    ch = mr.get(channel) or {}
    if ch.get("consumption") is not None:
        return _num(ch.get("consumption"))
    if result.get("bill_type") == "type2":
        for t in result.get("tables", []):
            if t.get("key") == "consumption":
                for row in t.get("rows", []):
                    label = str(row.get("row", "")).lower()
                    if channel in label:
                        for ck in ("consumption", "units", "total", "kwh"):
                            v = _num(row.get(ck))
                            if v is not None:
                                return v
    return None


def _summarize_bill(key: str, entry: dict[str, Any]) -> dict[str, Any]:
    r = entry.get("result", {})
    f = r.get("fields", {})
    classified = _classify_warnings(r)
    review_count = sum(1 for w in classified if w["severity"] == "warning")
    info_count = sum(1 for w in classified if w["severity"] == "info")

    current_total = _num(f.get("current_bill_total"))
    net_arrears = _num(f.get("net_arrears"))
    total_arrears = _num(f.get("total_arrears"))
    net_bill = _num(f.get("rounded_bill_amount"))
    if net_bill is None:
        net_bill = _num(f.get("net_bill_amount"))
    if net_bill is None:
        net_bill = _num(f.get("bill_amount"))

    imp = _extract_channel_value(r, "import")
    exp = _extract_channel_value(r, "export")
    gen = _extract_channel_value(r, "generation")
    if imp is None:
        imp = _num(f.get("total_consumption")) or _num(f.get("net_units"))

    pdf_path = _resolve_pdf_path(entry, key)

    return {
        "key": key,
        "source_file": entry.get("source_file", ""),
        "added_at": entry.get("added_at"),
        "revised_at": entry.get("revised_at"),
        "revision_count": entry.get("revision_count", 0),
        "bill_type": r.get("bill_type", "type1"),
        "type_name": r.get("type_name", ""),
        "consumer_number": f.get("consumer_number") or "",
        "consumer_name": f.get("consumer_name") or "Unknown Consumer",
        "address": f.get("address") or "",
        "bill_no": f.get("bill_no") or "",
        "bill_date": f.get("bill_date") or "",
        "bill_month": _month_key(r),
        "due_date": f.get("due_date") or "",
        "meter_no": f.get("meter_no") or "",
        "tariff_code": f.get("tariff_code") or "",
        "billing_unit": f.get("billing_unit") or "",
        "sanctioned_load_kw": _num(f.get("sanctioned_load_kw")),
        "current_bill_total": current_total,
        "net_arrears": net_arrears,
        "total_arrears": total_arrears,
        "net_bill_amount": net_bill,
        "import_units": imp,
        "export_units": exp,
        "generation_units": gen,
        "bank_solar_units": _num(f.get("bank_solar_units")),
        "prev_bank_units": _num(f.get("prev_bank_units")),
        "has_solar": bool(
            (gen is not None and gen > 0)
            or (exp is not None and exp > 0)
            or f.get("solar_agreement_date")
        ),
        "is_credit_balance": _is_credit_clamped_bill(r),
        "credit_balance_rs": abs(total_arrears + (current_total or 0))
        if _is_credit_clamped_bill(r) and total_arrears is not None
        else 0.0,
        "warning_count": len(classified),
        "review_warning_count": review_count,
        "info_warning_count": info_count,
        "warnings": classified,
        "page_count": len(r.get("page_sizes") or []) or 2,
        "has_pdf": pdf_path is not None,
    }


def _build_consumers(store: dict[str, Any]) -> list[dict[str, Any]]:
    groups: dict[str, list[tuple[str, dict[str, Any]]]] = {}
    for key, entry in store.items():
        if not isinstance(entry, dict) or "result" not in entry:
            continue
        cons = (entry["result"].get("fields", {}).get("consumer_number") or "UNKNOWN").strip()
        groups.setdefault(cons, []).append((key, entry))

    consumers: list[dict[str, Any]] = []
    for cons_no, items in sorted(groups.items()):
        items.sort(
            key=lambda pair: (pair[1]["result"].get("fields", {}).get("bill_date") or ""),
            reverse=True,
        )
        results = [pair[1]["result"] for pair in items]
        continuity = cross_bill_continuity(results)
        gaps = [
            {"from_month": a, "to_month": b, "missing_count": n}
            for a, b, n in gap_detection(results)
        ]
        latest_summary = _summarize_bill(items[0][0], items[0][1])
        summaries = [_summarize_bill(k, e) for k, e in items]

        consumers.append({
            "consumer_number": cons_no,
            "consumer_name": latest_summary["consumer_name"],
            "address": latest_summary["address"],
            "billing_unit": latest_summary["billing_unit"],
            "tariff_code": latest_summary["tariff_code"],
            "meter_no": latest_summary["meter_no"],
            "sanctioned_load_kw": latest_summary["sanctioned_load_kw"],
            "bill_type": latest_summary["bill_type"],
            "has_solar": any(s["has_solar"] for s in summaries),
            "bill_count": len(items),
            "latest_bill_date": latest_summary["bill_date"],
            "latest_bill_month": latest_summary["bill_month"],
            "latest_bill_key": latest_summary["key"],
            "latest_net_payable": latest_summary["net_bill_amount"],
            "latest_total_arrears": latest_summary["total_arrears"],
            "latest_credit_balance": latest_summary["credit_balance_rs"],
            "is_credit_balance": latest_summary["is_credit_balance"],
            "total_current_charges": round(sum((s["current_bill_total"] or 0.0) for s in summaries), 2),
            "total_import_units": round(sum((s["import_units"] or 0.0) for s in summaries), 2),
            "total_export_units": round(sum((s["export_units"] or 0.0) for s in summaries), 2),
            "total_generation_units": round(sum((s["generation_units"] or 0.0) for s in summaries), 2),
            "continuity_warnings": continuity,
            "gaps": gaps,
            "bills": summaries,
        })
    return consumers


def _excel_info(target_dir: Path | None = None) -> dict[str, Any]:
    out_dir = target_dir or _get_export_dir()
    latest = out_dir / "bills_latest.xlsx"
    if not latest.is_file():
        return {
            "exists": False,
            "filename": None,
            "path": str(latest),
            "export_dir": str(out_dir),
            "size_bytes": 0,
            "updated_at": None,
            "sheets": [],
        }
    stat = latest.stat()
    sheets: list[dict[str, Any]] = []
    try:
        from openpyxl import load_workbook
        wb = load_workbook(latest, read_only=True, data_only=True)
        for name in wb.sheetnames:
            ws = wb[name]
            sheets.append({"name": name, "rows": ws.max_row or 0, "cols": ws.max_column or 0})
        wb.close()
    except Exception as exc:
        logger.warning("Could not inspect Excel workbook %s: %s", latest, exc)
    return {
        "exists": True,
        "filename": latest.name,
        "path": str(latest),
        "export_dir": str(out_dir),
        "size_bytes": stat.st_size,
        "updated_at": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
        "sheets": sheets,
    }


def _rebuild_workbook(
    store: dict[str, Any],
    audit_entries: list[dict[str, Any]] | None = None,
    target_dir: Path | None = None,
) -> tuple[Path, Path]:
    out_dir = target_dir or _get_export_dir()
    ok, err = _check_dir_writable(out_dir)
    if not ok:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot write Excel file to '{out_dir}'. Please choose an accessible export folder. ({err})",
        )
    all_r = store_all(store)
    with _STATE_LOCK:
        return build_workbook(all_r, output_dir=out_dir, audit_entries=audit_entries)


# ── FastAPI App ───────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(_app: FastAPI):
    _ensure_dirs()
    yield


app = FastAPI(title="MSEDCL Bill Studio API", version=APP_VERSION, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def _no_cache_api(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


@app.get("/api/health")
def api_health() -> dict[str, Any]:
    store = _safe_load_store()
    bills_dir = _get_bills_dir()
    pdf_count = len(_list_folder_pdfs(bills_dir))
    return {
        "status": "ok",
        "version": APP_VERSION,
        "platform": platform.system(),
        "frozen": bool(getattr(sys, "frozen", False)),
        "bill_count": len(store),
        "bills_folder_pdf_count": pdf_count,
        "store_path": str(STORE_PATH),
        "output_dir": str(_get_export_dir()),
        "bills_dir": str(bills_dir),
        "settings": _settings_payload(),
        "excel": _excel_info(),
    }


@app.get("/api/settings")
def api_get_settings() -> dict[str, Any]:
    return _settings_payload()


class ExportDirRequest(BaseModel):
    export_dir: str
    rebuild_now: bool = True


def _apply_export_dir(raw_path: str, rebuild_now: bool = True) -> dict[str, Any]:
    cleaned = (raw_path or "").strip()
    if not cleaned:
        raise HTTPException(status_code=400, detail="Please enter or select a valid folder path.")
    target = Path(cleaned).expanduser()
    if not target.is_absolute():
        raise HTTPException(status_code=400, detail="Please provide a full folder path (for example, C:\\Users\\Name\\Documents\\Bills).")
    ok, err = _check_dir_writable(target)
    if not ok:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot save files in '{target}'. Check folder permissions and try again. ({err})",
        )
    settings = _load_settings()
    settings["export_dir"] = str(target)
    _save_settings(settings)

    store = _safe_load_store()
    rebuilt = False
    if rebuild_now and store:
        _rebuild_workbook(store, target_dir=target)
        rebuilt = True

    return {
        "settings": _settings_payload(),
        "rebuilt": rebuilt,
        "excel": _excel_info(target),
    }


@app.put("/api/settings/export-dir")
def api_set_export_dir(req: ExportDirRequest) -> dict[str, Any]:
    return _apply_export_dir(req.export_dir, rebuild_now=req.rebuild_now)


@app.post("/api/settings/reset-export-dir")
def api_reset_export_dir() -> dict[str, Any]:
    settings = _load_settings()
    settings.pop("export_dir", None)
    _save_settings(settings)
    store = _safe_load_store()
    rebuilt = False
    if store:
        _rebuild_workbook(store, target_dir=DEFAULT_OUTPUT_DIR)
        rebuilt = True
    return {
        "settings": _settings_payload(),
        "rebuilt": rebuilt,
        "excel": _excel_info(DEFAULT_OUTPUT_DIR),
    }


def _open_native_folder_dialog(initial_dir: str, title: str) -> tuple[bool, str | None]:
    """Open a native OS folder picker dialog. Returns (picker_available, chosen_path)."""
    chosen: str | None = None
    picker_available = False

    # 1. Native pywebview folder dialog (Windows / macOS desktop .exe)
    if _DESKTOP_WINDOW is not None:
        try:
            import webview

            picker_available = True
            result = _DESKTOP_WINDOW.create_file_dialog(
                webview.FOLDER_DIALOG,
                directory=initial_dir if os.path.isdir(initial_dir) else str(Path.home()),
            )
            if result and len(result) > 0:
                chosen = str(result[0])
        except Exception as exc:
            logger.warning("pywebview folder dialog failed: %s", exc)

    # 2. Fallback: tkinter folder dialog (when running from browser on a desktop OS)
    if not picker_available and (platform.system() in ("Windows", "Darwin") or os.environ.get("DISPLAY")):
        try:
            import tkinter as tk
            from tkinter import filedialog

            picker_available = True
            root = tk.Tk()
            root.withdraw()
            try:
                root.attributes("-topmost", True)
            except Exception:
                pass
            selected = filedialog.askdirectory(
                title=title,
                initialdir=initial_dir if os.path.isdir(initial_dir) else str(Path.home()),
                mustexist=False,
            )
            root.destroy()
            if selected:
                chosen = selected
        except Exception as exc:
            logger.warning("tkinter folder dialog unavailable: %s", exc)
            picker_available = False

    return picker_available, chosen


@app.post("/api/settings/pick-export-dir")
def api_pick_export_dir() -> dict[str, Any]:
    picker_available, chosen = _open_native_folder_dialog(
        str(_get_export_dir()),
        "Select Export Folder for Excel Reports",
    )
    if not picker_available:
        return {
            "picker_available": False,
            "selected": False,
            "settings": _settings_payload(),
            "message": "Native folder picker isn't available in this environment. Paste a folder path instead.",
        }
    if not chosen:
        return {
            "picker_available": True,
            "selected": False,
            "cancelled": True,
            "settings": _settings_payload(),
        }
    applied = _apply_export_dir(chosen, rebuild_now=True)
    return {
        "picker_available": True,
        "selected": True,
        "path": chosen,
        **applied,
    }


class BillsDirRequest(BaseModel):
    bills_dir: str


def _apply_bills_dir(raw_path: str) -> dict[str, Any]:
    cleaned = (raw_path or "").strip()
    if not cleaned:
        raise HTTPException(status_code=400, detail="Please enter or select a valid folder path.")
    target = Path(cleaned).expanduser()
    if not target.is_absolute():
        raise HTTPException(
            status_code=400,
            detail="Please provide a full folder path (for example, C:\\Users\\Name\\Documents\\Bills).",
        )
    try:
        target.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot access folder '{target}'. Check permissions and try again. ({exc})",
        ) from exc
    settings = _load_settings()
    settings["bills_dir"] = str(target)
    _save_settings(settings)
    return {
        "settings": _settings_payload(),
        "bills_folder_pdfs": [p.name for p in _list_folder_pdfs(target)],
    }


@app.put("/api/settings/bills-dir")
def api_set_bills_dir(req: BillsDirRequest) -> dict[str, Any]:
    return _apply_bills_dir(req.bills_dir)


@app.post("/api/settings/reset-bills-dir")
def api_reset_bills_dir() -> dict[str, Any]:
    settings = _load_settings()
    settings.pop("bills_dir", None)
    _save_settings(settings)
    return {
        "settings": _settings_payload(),
        "bills_folder_pdfs": [p.name for p in _list_folder_pdfs(DEFAULT_BILLS_DIR)],
    }


@app.post("/api/settings/pick-bills-dir")
def api_pick_bills_dir() -> dict[str, Any]:
    picker_available, chosen = _open_native_folder_dialog(
        str(_get_bills_dir()),
        "Select Bills Folder (PDF Source)",
    )
    if not picker_available:
        return {
            "picker_available": False,
            "selected": False,
            "settings": _settings_payload(),
            "message": "Native folder picker isn't available in this environment. Paste a folder path instead.",
        }
    if not chosen:
        return {
            "picker_available": True,
            "selected": False,
            "cancelled": True,
            "settings": _settings_payload(),
        }
    applied = _apply_bills_dir(chosen)
    return {
        "picker_available": True,
        "selected": True,
        "path": chosen,
        **applied,
    }


@app.get("/api/overview")
def api_overview() -> dict[str, Any]:
    store = _safe_load_store()
    summaries = [
        _summarize_bill(k, e)
        for k, e in store.items()
        if isinstance(e, dict) and "result" in e
    ]
    summaries.sort(key=lambda s: s["bill_date"], reverse=True)
    consumers = _build_consumers(store)

    t1 = sum(1 for s in summaries if s["bill_type"] == "type1")
    t2 = sum(1 for s in summaries if s["bill_type"] == "type2")
    review_warnings = sum(s["review_warning_count"] for s in summaries)
    credit_notes = sum(s["info_warning_count"] for s in summaries)
    continuity_issues = sum(len(c["continuity_warnings"]) for c in consumers)
    missing_gaps = sum(len(c["gaps"]) for c in consumers)
    bills_dir = _get_bills_dir()
    folder_pdfs = [p.name for p in _list_folder_pdfs(bills_dir)]
    export_dir = _get_export_dir()

    return {
        "metrics": {
            "total_bills": len(summaries),
            "total_consumers": len(consumers),
            "type1_count": t1,
            "type2_count": t2,
            "review_warnings": review_warnings,
            "credit_notes": credit_notes,
            "continuity_issues": continuity_issues,
            "missing_gaps": missing_gaps,
        },
        "consumers": consumers,
        "recent_bills": summaries[:8],
        "audit": list(reversed(_load_audit()[-20:])),
        "bills_folder_pdfs": folder_pdfs,
        "excel": _excel_info(export_dir),
        "settings": _settings_payload(),
        "paths": {
            "output_dir": str(export_dir),
            "default_output_dir": str(DEFAULT_OUTPUT_DIR),
            "bills_dir": str(bills_dir),
            "default_bills_dir": str(DEFAULT_BILLS_DIR),
            "store_path": str(STORE_PATH),
        },
    }


@app.get("/api/bills")
def api_bills(
    q: str = Query(default=""),
    consumer: str = Query(default=""),
    bill_type: str = Query(default=""),
    status: str = Query(default=""),
) -> dict[str, Any]:
    store = _safe_load_store()
    items = [
        _summarize_bill(k, e)
        for k, e in store.items()
        if isinstance(e, dict) and "result" in e
    ]

    if q.strip():
        ql = q.strip().lower()
        items = [
            s for s in items
            if ql in s["consumer_name"].lower()
            or ql in s["consumer_number"].lower()
            or ql in s["bill_no"].lower()
            or ql in s["source_file"].lower()
            or ql in s["meter_no"].lower()
            or ql in s["bill_month"].lower()
        ]
    if consumer:
        items = [s for s in items if s["consumer_number"] == consumer]
    if bill_type in ("type1", "type2"):
        items = [s for s in items if s["bill_type"] == bill_type]
    if status == "review":
        items = [s for s in items if s["review_warning_count"] > 0]
    elif status == "credit":
        items = [s for s in items if s["is_credit_balance"]]
    elif status == "clean":
        items = [s for s in items if s["review_warning_count"] == 0]

    items.sort(key=lambda s: s["bill_date"], reverse=True)
    return {"bills": items, "total": len(items)}


@app.get("/api/bills/{bill_key:path}/pdf-page/{page_idx}")
def api_bill_pdf_page(bill_key: str, page_idx: int, dpi: int = Query(default=140, ge=72, le=220)):
    store = _safe_load_store()
    entry = store.get(bill_key)
    if not entry:
        raise HTTPException(status_code=404, detail="Bill not found")
    pdf_path = _resolve_pdf_path(entry, bill_key)
    if not pdf_path:
        raise HTTPException(status_code=404, detail="Source PDF is not available on disk")
    try:
        doc = fitz.open(str(pdf_path))
    except Exception as exc:
        logger.warning("Failed to open PDF %s: %s", pdf_path, exc)
        raise HTTPException(status_code=500, detail="Could not open the source PDF file.") from exc
    try:
        if page_idx < 0 or page_idx >= doc.page_count:
            raise HTTPException(status_code=404, detail="Page index out of range")
        pix = doc[page_idx].get_pixmap(dpi=dpi, alpha=False)
        return Response(
            content=pix.tobytes("png"),
            media_type="image/png",
            headers={"Cache-Control": "private, max-age=300"},
        )
    finally:
        doc.close()


@app.get("/api/bills/{bill_key:path}")
def api_bill_detail(bill_key: str) -> dict[str, Any]:
    store = _safe_load_store()
    entry = store.get(bill_key)
    if not entry or "result" not in entry:
        raise HTTPException(status_code=404, detail="Bill not found")
    summary = _summarize_bill(bill_key, entry)
    r = entry["result"]
    cons_no = summary["consumer_number"]
    siblings = [
        e["result"]
        for e in store.values()
        if isinstance(e, dict)
        and "result" in e
        and (e["result"].get("fields", {}).get("consumer_number") or "") == cons_no
    ]
    continuity = cross_bill_continuity(siblings)
    gaps = [
        {"from_month": a, "to_month": b, "missing_count": n}
        for a, b, n in gap_detection(siblings)
    ]

    sections = []
    for sec in r.get("sections", []):
        rows = [
            {
                "key": item[0],
                "label": item[1],
                "value": item[2],
                "optional": bool(item[3]),
            }
            for item in sec.get("rows", [])
        ]
        sections.append({"title": sec.get("title", ""), "rows": rows})

    tables = [
        {
            "key": t.get("key", ""),
            "title": t.get("title", ""),
            "columns": [{"key": c[0], "label": c[1]} for c in t.get("columns", [])],
            "rows": t.get("rows", []),
        }
        for t in r.get("tables", [])
    ]

    return {
        "summary": summary,
        "sections": sections,
        "tables": tables,
        "fields": r.get("fields", {}),
        "meter_readings": r.get("meter_readings", {}),
        "monthly_history": r.get("monthly_history", []),
        "payment_history": r.get("payment_history", []),
        "tariff_slabs": r.get("tariff_slabs", []),
        "history_notes": r.get("history_notes", []),
        "revision_history": entry.get("history", []),
        "continuity_warnings": continuity,
        "gaps": gaps,
    }


@app.delete("/api/bills/{bill_key:path}")
def api_delete_bill(bill_key: str) -> dict[str, Any]:
    with _STATE_LOCK:
        store = _safe_load_store()
        if bill_key not in store:
            raise HTTPException(status_code=404, detail="Bill not found")
        removed = store.pop(bill_key)
        save_store(store, STORE_PATH)
    _append_audit([{
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "source_file": removed.get("source_file", bill_key),
        "action": "deleted",
        "bill_key": bill_key,
        "consumer_number": removed.get("result", {}).get("fields", {}).get("consumer_number", ""),
    }])
    export_warning = None
    if store:
        try:
            _rebuild_workbook(store)
        except HTTPException as exc:
            export_warning = exc.detail
    return {
        "deleted": bill_key,
        "remaining": len(store),
        "excel": _excel_info(),
        "export_warning": export_warning,
    }


def _ingest_pdf_paths(items: list[tuple[Path, str, bool]]) -> dict[str, Any]:
    _ensure_dirs()
    file_reports: list[dict[str, Any]] = []
    excel_audit_entries: list[dict[str, Any]] = []
    compact_audit_entries: list[dict[str, Any]] = []
    counts = {"added": 0, "revised": 0, "skipped": 0, "failed": 0}

    with _STATE_LOCK:
        store = _safe_load_store()

        for pdf_path, original_name, copy_to_uploads in items:
            safe_name = _sanitize_filename(original_name)
            try:
                result = extract(str(pdf_path))
            except Exception as exc:
                logger.warning("Extraction failed for %s: %s", original_name, exc)
                counts["failed"] += 1
                file_reports.append({
                    "source_file": original_name,
                    "action": "failed",
                    "error": str(exc),
                })
                compact_audit_entries.append({
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                    "source_file": original_name,
                    "action": "failed",
                    "error": str(exc),
                })
                continue

            action, _ = upsert_store(store, result, source_file=original_name)
            counts[action] += 1

            f = result.get("fields", {})
            bill_no = (f.get("bill_no") or "").strip()
            cons = (f.get("consumer_number") or "").strip()
            key = bill_no or f"{cons}|{_month_key(result)}"

            if copy_to_uploads and key in store:
                key_safe = re.sub(r"[^A-Za-z0-9._-]+", "_", key)
                dest = UPLOADS_DIR / f"{key_safe}.pdf"
                shutil.copy2(str(pdf_path), str(dest))
                store[key]["stored_pdf"] = f"uploads/{dest.name}"

            now = datetime.now().isoformat(timespec="seconds")
            rev_count = store.get(key, {}).get("revision_count", 0)
            excel_audit_entries.append({
                "timestamp": now,
                "source_file": original_name,
                "action": action,
                "result": result,
                "revision_count": rev_count,
            })
            compact_audit_entries.append({
                "timestamp": now,
                "source_file": original_name,
                "action": action,
                "bill_key": key,
                "consumer_number": cons,
                "consumer_name": f.get("consumer_name") or "",
                "bill_month": _month_key(result),
                "bill_type": result.get("bill_type", ""),
                "revision_count": rev_count,
            })

            summary = _summarize_bill(key, store[key]) if key in store else None
            file_reports.append({
                "source_file": original_name,
                "safe_file": safe_name,
                "action": action,
                "key": key,
                "summary": summary,
            })

        save_store(store, STORE_PATH)

    _append_audit(compact_audit_entries)

    export_dir = _get_export_dir()
    export_warning = None
    excel_meta = _excel_info(export_dir)
    if store and (counts["added"] or counts["revised"] or not excel_meta["exists"]):
        try:
            _rebuild_workbook(store, audit_entries=excel_audit_entries or None, target_dir=export_dir)
            excel_meta = _excel_info(export_dir)
        except HTTPException as exc:
            export_warning = exc.detail

    return {
        "counts": counts,
        "results": file_reports,
        "total_bills": len(store),
        "excel": excel_meta,
        "export_dir": str(export_dir),
        "export_warning": export_warning,
    }


@app.post("/api/extract")
async def api_extract(files: list[UploadFile] = File(...)) -> dict[str, Any]:
    if not files:
        raise HTTPException(status_code=400, detail="Please select at least one PDF file.")
    _ensure_dirs()
    tmp_dir = Path(tempfile.mkdtemp(prefix="msedcl_upload_"))
    batch: list[tuple[Path, str, bool]] = []
    try:
        for upload in files:
            orig_name = upload.filename or "bill.pdf"
            if not orig_name.lower().endswith(".pdf"):
                raise HTTPException(status_code=400, detail=f"Only PDF files are supported ({orig_name}).")
            data = await upload.read()
            if not data:
                raise HTTPException(status_code=400, detail=f"Empty file uploaded ({orig_name}).")
            if len(data) > MAX_UPLOAD_BYTES:
                raise HTTPException(
                    status_code=400,
                    detail=f"File '{orig_name}' exceeds the 50 MB size limit.",
                )
            if not data.startswith(b"%PDF-"):
                raise HTTPException(
                    status_code=400,
                    detail=f"'{orig_name}' does not appear to be a valid PDF file.",
                )
            safe = _sanitize_filename(orig_name)
            dest = tmp_dir / safe
            dest.write_bytes(data)
            batch.append((dest, orig_name, True))
        return _ingest_pdf_paths(batch)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


@app.post("/api/import-bills-folder")
@app.post("/api/import-samples")
def api_import_bills_folder() -> dict[str, Any]:
    _ensure_dirs()
    bills_dir = _get_bills_dir()
    pdfs = _list_folder_pdfs(bills_dir)
    if not pdfs:
        raise HTTPException(
            status_code=404,
            detail=f"No PDF files found in '{bills_dir}'.",
        )
    batch = [(p, p.name, False) for p in pdfs]
    return _ingest_pdf_paths(batch)


@app.post("/api/excel/rebuild")
def api_excel_rebuild() -> dict[str, Any]:
    store = _safe_load_store()
    if not store:
        raise HTTPException(status_code=400, detail="No bills in the store yet. Upload PDFs first.")
    export_dir = _get_export_dir()
    ts_path, latest_path = _rebuild_workbook(store, target_dir=export_dir)
    return {
        "timestamped_file": ts_path.name,
        "latest_file": latest_path.name,
        "export_dir": str(export_dir),
        "excel": _excel_info(export_dir),
    }


@app.get("/api/excel/download")
def api_excel_download():
    export_dir = _get_export_dir()
    latest = export_dir / "bills_latest.xlsx"
    if not latest.is_file():
        store = _safe_load_store()
        if not store:
            raise HTTPException(status_code=404, detail="No Excel workbook available yet.")
        _rebuild_workbook(store, target_dir=export_dir)
    return FileResponse(
        path=str(latest),
        filename=f"MSEDCL_Bills_{datetime.now().strftime('%Y-%m-%d')}.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Cache-Control": "no-store"},
    )


class OpenRequest(BaseModel):
    target: str = "folder"  # "folder" | "excel" | "bills" | "samples"


@app.post("/api/open")
def api_open(req: OpenRequest) -> dict[str, Any]:
    _ensure_dirs()
    export_dir = _get_export_dir()
    if req.target == "excel":
        target = export_dir / "bills_latest.xlsx"
        if not target.is_file():
            raise HTTPException(status_code=404, detail="Excel workbook has not been generated yet.")
    elif req.target in ("bills", "samples"):
        target = _get_bills_dir()
        target.mkdir(parents=True, exist_ok=True)
    else:
        target = export_dir
        target.mkdir(parents=True, exist_ok=True)

    system = platform.system()
    opened = False
    try:
        if system == "Windows":
            os.startfile(str(target))  # type: ignore[attr-defined]
            opened = True
        elif system == "Darwin":
            subprocess.Popen(["open", str(target)])
            opened = True
        elif system == "Linux" and os.environ.get("DISPLAY"):
            subprocess.Popen(["xdg-open", str(target)])
            opened = True
    except Exception as exc:
        logger.warning("Could not open %s: %s", target, exc)
        opened = False

    return {"opened": opened, "path": str(target), "platform": system}


class ResetRequest(BaseModel):
    confirm: bool = False


@app.post("/api/store/reset")
def api_store_reset(req: ResetRequest) -> dict[str, Any]:
    if not req.confirm:
        raise HTTPException(status_code=400, detail="Confirmation required to reset the store.")
    with _STATE_LOCK:
        if STORE_PATH.exists():
            backup = DATA_DIR / f"bills_store.backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            shutil.copy2(str(STORE_PATH), str(backup))
        save_store({}, STORE_PATH)
        _save_audit([{
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "source_file": "Store Reset",
            "action": "reset",
        }])
    return {"status": "reset", "bill_count": 0}


@app.get("/api/audit")
def api_audit() -> dict[str, Any]:
    return {"entries": list(reversed(_load_audit()))}


# ── Serve built React SPA (production & Windows .exe) ─────────────────────────

if WEB_DIST_DIR.is_dir():
    assets_dir = WEB_DIST_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")
        candidate = (WEB_DIST_DIR / full_path).resolve()
        try:
            candidate.relative_to(WEB_DIST_DIR.resolve())
            if full_path and candidate.is_file():
                return FileResponse(str(candidate))
        except ValueError:
            pass
        index_file = WEB_DIST_DIR / "index.html"
        if index_file.is_file():
            return FileResponse(str(index_file))
        return JSONResponse({"status": "UI build not found"}, status_code=404)
