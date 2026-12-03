"""
Cross-bill analytical checks (pure functions – no I/O, no Excel dependency).

cross_bill_continuity
---------------------
For each pair of chronologically-adjacent bills for the same consumer:
  * Verifies that Bill N's current_reading == Bill N+1's previous_reading
    for each meter channel (import / export / generation).
  * Flags a meter number change between consecutive bills.

gap_detection
-------------
Identifies months where a bill is entirely missing for a consumer
(e.g., July submitted, September submitted → August is missing).
"""
from __future__ import annotations


# ── Internal helpers ──────────────────────────────────────────────────────────

def _bill_month(result: dict) -> str:
    """Return the 'YYYY-MM' month string for a result, regardless of type."""
    f  = result.get("fields", {})
    bt = result.get("bill_type", "")
    if bt == "type2":
        return (f.get("bill_month") or "").strip()
    bd = (f.get("bill_date") or "")
    return bd[:7]


# ── Public API ────────────────────────────────────────────────────────────────

def cross_bill_continuity(client_results: list[dict]) -> list[str]:
    """
    Check reading continuity between consecutive bills for one consumer.

    Parameters
    ----------
    client_results : all results belonging to a single consumer,
                     in any order (sorted internally by bill_date).

    Returns
    -------
    List of human-readable warning strings (empty list = all OK).
    """
    sorted_r = sorted(
        client_results,
        key=lambda r: (r.get("fields", {}).get("bill_date") or ""),
    )
    warnings: list[str] = []

    for i in range(1, len(sorted_r)):
        pr = sorted_r[i - 1]   # earlier bill
        cr = sorted_r[i]       # later bill
        pf = pr.get("fields", {})
        cf = cr.get("fields", {})
        pd_str = pf.get("bill_date", "?")
        cd_str = cf.get("bill_date", "?")

        # ── Meter number change ──────────────────────────────────────────────
        pm = (pf.get("meter_no") or "").strip()
        cm = (cf.get("meter_no") or "").strip()
        if pm and cm and pm != cm:
            warnings.append(
                f"⚡ METER CHANGED between {pd_str} and {cd_str}: "
                f"{pm!r} → {cm!r}"
            )

        # ── Reading continuity per channel ───────────────────────────────────
        pmr = pr.get("meter_readings", {})
        cmr = cr.get("meter_readings", {})
        for channel in ("import", "export", "generation"):
            prev_cur  = (pmr.get(channel) or {}).get("current_reading")
            curr_prev = (cmr.get(channel) or {}).get("previous_reading")
            if prev_cur is None or curr_prev is None:
                continue
            try:
                delta = abs(float(prev_cur) - float(curr_prev))
            except (TypeError, ValueError):
                continue
            if delta > 1:
                warnings.append(
                    f"📊 READING GAP [{channel.upper()}] between {pd_str} and {cd_str}: "
                    f"Bill {pd_str} current={prev_cur}, "
                    f"Bill {cd_str} previous={curr_prev} "
                    f"(delta={delta:.0f} units)"
                )

    return warnings


def gap_detection(client_results: list[dict]) -> list[tuple[str, str, int]]:
    """
    Detect missing months in a consumer's billing history.

    Returns
    -------
    List of (from_month, to_month, n_missing) tuples.
    E.g. [("2026-07", "2026-09", 1)] means August 2026 is missing.
    """
    months = sorted({_bill_month(r) for r in client_results if _bill_month(r)})
    if len(months) < 2:
        return []

    gaps: list[tuple[str, str, int]] = []
    for i in range(1, len(months)):
        try:
            y1, m1 = int(months[i - 1][:4]), int(months[i - 1][5:7])
            y2, m2 = int(months[i][:4]),     int(months[i][5:7])
            diff   = (y2 - y1) * 12 + (m2 - m1)
            if diff > 1:
                gaps.append((months[i - 1], months[i], diff - 1))
        except (ValueError, IndexError):
            pass

    return gaps

