"""Plain-text terminal report (ASCII only, safe for any console). Works for every bill type."""
from __future__ import annotations

W = 100


def fmt(v) -> str:
    if isinstance(v, float):
        s = f"{v:.4f}".rstrip("0")
        if len(s.split(".")[1]) < 2:
            s = f"{v:.2f}"
        return s
    if isinstance(v, dict):
        return "  ".join(f"{k}={fmt(x)}" for k, x in v.items())
    return str(v)


def _title(text: str):
    print("\n" + "=" * W)
    print(text)
    print("=" * W)


def _print_table(t: dict):
    cols = t["columns"]
    cells = [[fmt(r.get(k)) if r.get(k) is not None else "-" for k, _ in cols] for r in t["rows"]]
    widths = [max([len(h)] + [len(row[i]) for row in cells]) + 2 for i, (_, h) in enumerate(cols)]
    print("  " + "".join(h.ljust(widths[i]) if i == 0 else h.rjust(widths[i]) for i, (_, h) in enumerate(cols)))
    for row in cells:
        print("  " + "".join(c.ljust(widths[i]) if i == 0 else c.rjust(widths[i]) for i, c in enumerate(row)))
    if not cells:
        print("  (no rows found)")


def print_report(result: dict, filename: str = ""):
    print("\n" + "#" * W)
    print(f"FILE: {filename}" if filename else "BILL")
    print(f"DETECTED: {result['type_name']}")
    print("#" * W)

    for sec in result["sections"]:
        _title(sec["title"].upper())
        print(f"  {'FIELD':<28} {'LABEL':<40} VALUE")
        print("  " + "-" * (W - 2))
        for key, label, value, optional in sec["rows"]:
            shown = fmt(value) if value is not None else ("(blank on bill)" if optional else "-- NOT FOUND --")
            print(f"  {key:<28} {label:<40} {shown}")

    for t in result["tables"]:
        _title(t["title"])
        _print_table(t)

    _title("CHECKS")
    if result["warnings"]:
        for w in result["warnings"]:
            print(f"  [WARN] {w}")
    else:
        print("  All consistency checks passed.")

    optional = set(result.get("optional", []))
    values = [v for sec in result["sections"] for k, _, v, _ in sec["rows"] if k not in optional]
    print(f"\n  Fields filled: {sum(v is not None for v in values)}/{len(values)}\n")
