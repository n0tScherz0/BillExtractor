#!/usr/bin/env python3
"""
Extract fields from MSEDCL electricity bill PDFs. The bill type (1 or 2) is detected automatically.

Usage:
    python main.py                               # every PDF in the samples/ folder
    python main.py bill.pdf                      # one bill
    python main.py a.pdf b.pdf                   # several bills
    python main.py bill.pdf --json               # same data as JSON
    python main.py bill.pdf --debug boxes.pdf    # PDF copy with every box drawn on it
    python main.py bill.pdf --dump 0             # every word + coordinates on page 0
    python main.py bill.pdf --excel              # build Excel workbook (saved to output/)
    python main.py bill.pdf --excel --out mydir  # save workbook to a custom directory
    python main.py bill.pdf --excel --reset      # wipe the data store and start fresh
    python main.py --excel                       # rebuild workbook from stored data only
"""
import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from msedcl.extractor import extract

HERE = Path(__file__).resolve().parent
DEFAULT_STORE = HERE / "data" / "bills_store.json"


def main():
    ap = argparse.ArgumentParser(
        description="Extract fields from MSEDCL bill PDFs (type 1 / type 2, auto-detected)."
    )
    ap.add_argument("pdf", nargs="*",
                    help="bill PDF(s); default: every PDF in the samples/ folder")
    ap.add_argument("--json",  action="store_true",
                    help="print JSON instead of the table report")
    ap.add_argument("--debug", metavar="OUT.pdf",
                    help="save a copy of the PDF with all boxes drawn")
    ap.add_argument("--dump",  type=int, metavar="PAGE",
                    help="list all words on a page (0-based)")
    ap.add_argument("--excel", action="store_true",
                    help="build an Excel workbook (uses persistent store)")
    ap.add_argument("--out",   metavar="DIR", default="output",
                    help="directory for the Excel workbook (default: output/)")
    ap.add_argument("--reset", action="store_true",
                    help="wipe the data store before this run (fresh start)")
    a = ap.parse_args()

    # ── Debug / dump shortcuts (unchanged) ────────────────────────────────────
    if a.dump is not None or a.debug:
        pdfs = a.pdf
        if not pdfs:
            ap.error("--dump / --debug require at least one PDF argument")
        if a.dump is not None:
            from msedcl.debug import dump_words
            dump_words(pdfs[0], a.dump)
        else:
            from msedcl.debug import draw_boxes
            draw_boxes(pdfs[0], a.debug)
            print(f"Saved {a.debug}")
        return

    # ── Determine which PDFs to process this run ──────────────────────────────
    default_pdfs = sorted(str(p) for p in (HERE / "bills").glob("*.pdf"))
    if not default_pdfs:
        default_pdfs = sorted(str(p) for p in (HERE / "samples").glob("*.pdf"))
    pdfs = a.pdf or default_pdfs
    if not pdfs and not a.excel:
        ap.error("no PDF given and the bills/ folder has none")
    for p in pdfs:
        if not os.path.isfile(p):
            ap.error(f"file not found: {p}")

    # ── Extract this run's PDFs ───────────────────────────────────────────────
    any_warning  = False
    all_json     = {}
    path_results: list[tuple[str, dict]] = []   # (source_file, result)

    for path in pdfs:
        try:
            result = extract(path)
        except ValueError as e:
            print(f"\n{os.path.basename(path)}: {e}\n")
            any_warning = True
            continue
        any_warning |= bool(result["warnings"])
        path_results.append((path, result))
        if a.json:
            all_json[os.path.basename(path)] = result
        elif not a.excel:
            from msedcl.display import print_report
            print_report(result, os.path.basename(path))

    if a.json:
        print(json.dumps(
            all_json if len(pdfs) > 1 else next(iter(all_json.values()), {}),
            indent=2, ensure_ascii=False,
        ))

    # ── Excel mode: persistent store + workbook rebuild ───────────────────────
    if a.excel:
        from msedcl.store import load, save, upsert, all_results as store_all
        from msedcl.excel_builder import build_workbook

        # Load (or reset) the store
        store = {} if a.reset else load(DEFAULT_STORE)
        if a.reset:
            print("\n[STORE] Reset — starting fresh.\n")

        # Upsert each newly extracted result
        audit_entries: list[dict] = []
        for path, result in path_results:
            fname  = os.path.basename(path)
            action, _ = upsert(store, result, source_file=fname)
            f = result.get("fields", {})
            entry = {
                "timestamp":        datetime.now().isoformat(timespec="seconds"),
                "source_file":      fname,
                "action":           action,
                "result":           result,
                "revision_count":   store.get(
                    f.get("bill_no") or "", {}
                ).get("revision_count", 0),
            }
            audit_entries.append(entry)
            tag = {"added": "[ADDED]  ", "skipped": "[SKIP]   ", "revised": "[REVISED]"}[action]
            cons = f.get("consumer_number", "?")
            print(f"  {tag}  {fname}  (consumer: {cons})")

        # Persist updated store
        save(store, DEFAULT_STORE)

        # Build workbook from ALL stored results (not just this run)
        all_r         = store_all(store)
        xlsx_path, latest_path = build_workbook(all_r, output_dir=a.out,
                                                audit_entries=audit_entries)
        print(f"\nExcel workbook saved → {xlsx_path}")
        print(f"Latest copy         → {latest_path}")
        print(f"Data store          → {DEFAULT_STORE}\n")

    sys.exit(1 if any_warning else 0)


if __name__ == "__main__":
    main()
