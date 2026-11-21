"""Per-page calibration profile (preprocessing owns the numbers).

Replaces bank-tuned absolute multipliers with page-measured thresholds.
Downstream gates read the profile; hardcoded values survive only as
safety bounds. Sparse pages (<8 gaps) or inseparable distributions fall
back to the legacy formula exactly, so clean bank pages are unaffected.

Display color never enters: calibration uses geometry (gaps, heights,
sizes) only.
"""

from __future__ import annotations


def calibrate_gaps(gaps: list[float], med_h: float) -> dict:
    """Split a page's inter-line gaps into wrap-mode vs break-mode.

    Returns {"wrap_gap", "break_gap", "sparse", "method"}. 1D two-cluster
    (Otsu-equivalent on sorted gaps: best split minimizing within-cluster
    variance). Falls back to the legacy formula when evidence is thin.
    """
    med_h = med_h or 10.0
    legacy = max(1.5 * (sorted(gaps)[len(gaps) // 2] if gaps else med_h), 0.6 * med_h)
    if len(gaps) < 8:
        return {"wrap_gap": med_h, "break_gap": legacy, "sparse": True, "method": "fallback"}
    vals = sorted(gaps)
    best_i, best_cost = -1, float("inf")
    for i in range(3, len(vals) - 3):
        lo, hi = vals[:i], vals[i:]
        mlo = sum(lo) / len(lo)
        mhi = sum(hi) / len(hi)
        cost = sum((v - mlo) ** 2 for v in lo) + sum((v - mhi) ** 2 for v in hi)
        if cost < best_cost:
            best_cost, best_i = cost, i
    if best_i < 0:
        return {"wrap_gap": med_h, "break_gap": legacy, "sparse": True, "method": "fallback"}
    lo, hi = vals[:best_i], vals[best_i:]
    mlo = sum(lo) / len(lo)
    mhi = sum(hi) / len(hi)
    # Inseparable (unimodal leading): keep legacy break, wrap stays a line-step.
    if mhi < 1.3 * mlo or mhi > 8.0 * med_h:
        return {"wrap_gap": med_h, "break_gap": legacy, "sparse": False, "method": "legacy"}
    wrap = min(mlo, 1.0 * med_h)
    break_gap = min(max((mlo + mhi) / 2.0, 0.6 * med_h), 3.0 * med_h)
    return {"wrap_gap": wrap, "break_gap": break_gap, "sparse": False, "method": "calibrated"}
