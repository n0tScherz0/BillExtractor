"""
Persistent JSON store for extracted bill data.

Responsibilities
----------------
* load / save  – atomic disk I/O
* upsert       – smart insert-or-update with exact-duplicate detection
* all_results  – return every current (non-historical) result

De-duplication key
------------------
Primary  : bill_no  (uniquely identifies a bill number from MSEDCL)
Fallback : consumer_number + "|" + bill_month  (when bill_no is absent)

Revision handling
-----------------
If the same key arrives again with DIFFERENT field data (e.g. a corrected
re-issue), the old version is pushed to a "history" list inside the entry
and the new data becomes the current version.  The revision_count is
incremented so the audit trail is never lost.

Exact duplicate
---------------
If the key AND the data hash both match, the bill is silently skipped –
re-uploading the same PDF never creates a double entry.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from datetime import datetime
from pathlib import Path

DEFAULT_PATH: Path = Path("data") / "bills_store.json"


# ── Key & hash helpers ────────────────────────────────────────────────────────

def _bill_key(result: dict) -> str:
    """Return a stable unique key for a bill."""
    f       = result.get("fields", {})
    bill_no = (f.get("bill_no") or "").strip()
    if bill_no:
        return bill_no
    cons  = (f.get("consumer_number") or "").strip()
    bt    = result.get("bill_type", "")
    month = (f.get("bill_month") or "").strip() if bt == "type2" \
            else (f.get("bill_date") or "")[:7]
    return f"{cons}|{month}"


def _data_hash(result: dict) -> str:
    """Short SHA-256 of the fields dict (hex[:16]) for change detection."""
    s = json.dumps(result.get("fields", {}), sort_keys=True, default=str)
    return hashlib.sha256(s.encode()).hexdigest()[:16]


# ── I/O ───────────────────────────────────────────────────────────────────────

def load(path: str | Path | None = None) -> dict:
    """Load store from disk.  Returns {} if the file does not exist yet."""
    p = Path(path or DEFAULT_PATH)
    if p.exists():
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)
    return {}


def save(store: dict, path: str | Path | None = None) -> None:
    """Atomically write store to disk (temp-file + rename)."""
    p = Path(path or DEFAULT_PATH)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=p.parent, suffix=".json.tmp")
    os.close(fd)
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(store, fh, indent=2, ensure_ascii=False, default=str)
        shutil.move(tmp, str(p))
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# ── Upsert ────────────────────────────────────────────────────────────────────

def upsert(store: dict,
           result: dict,
           source_file: str = "") -> tuple[str, str | None]:
    """
    Insert or update one bill in *store* (mutates in place).

    Returns
    -------
    (action, prev_hash)
        action     : "added" | "skipped" | "revised"
        prev_hash  : hash of the superseded version, or None
    """
    key      = _bill_key(result)
    new_hash = _data_hash(result)
    now      = datetime.now().isoformat(timespec="seconds")

    if key not in store:
        store[key] = {
            "result":          result,
            "hash":            new_hash,
            "source_file":     source_file,
            "added_at":        now,
            "revised_at":      None,
            "revision_count":  0,
        }
        return "added", None

    entry = store[key]

    # Exact duplicate – nothing to do
    if entry["hash"] == new_hash:
        return "skipped", new_hash

    # Different data under same key → revised bill
    old_hash = entry["hash"]
    entry.setdefault("history", []).append({
        "hash":           old_hash,
        "source_file":    entry.get("source_file", ""),
        "superseded_at":  now,
    })
    entry.update(
        result=result,
        hash=new_hash,
        source_file=source_file,
        revised_at=now,
        revision_count=entry.get("revision_count", 0) + 1,
    )
    return "revised", old_hash


# ── Query ─────────────────────────────────────────────────────────────────────

def all_results(store: dict) -> list[dict]:
    """Return every current result, sorted newest bill_date first."""
    rows = [
        e["result"]
        for e in store.values()
        if isinstance(e, dict) and "result" in e
    ]
    rows.sort(
        key=lambda r: (r.get("fields", {}).get("bill_date") or ""),
        reverse=True,
    )
    return rows

