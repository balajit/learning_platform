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
    All bounds are fractions of the page's own median line height — no
    absolute points. An empty page (no line height to calibrate from)
    reports method "empty" with unset zeros; callers treat it as
    uncalibrated.
    """
    if not med_h or med_h <= 0:
        return {"wrap_gap": 0.0, "break_gap": 0.0, "sparse": True, "method": "empty"}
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


def calibrate_sizes(sizes: list[float]) -> dict:
    """Split a page's type sizes into body vs small classes.

    Uses the largest relative gap in sorted unique sizes. Bimodal pages
    (12pt + 7.92pt like Review2 p5) split themselves; uniform pages yield
    no small class. No fixed ratio.
    Returns {"body_size", "small_size" (0.0 when none), "method"}.
    """
    vals = sorted({round(float(s), 1) for s in sizes if s and s > 0})
    if len(vals) < 2:
        body = vals[0] if vals else 0.0
        return {"body_size": body, "small_size": 0.0, "method": "fallback"}
    best_i, best_gap = -1, 0.0
    for i in range(len(vals) - 1):
        lo = vals[i]
        if lo <= 0:
            continue
        gap = (vals[i + 1] - lo) / lo
        if gap > best_gap:
            best_gap, best_i = gap, i
    # Inseparable (continuous sizes): no small class.
    if best_i < 0 or best_gap < 0.08:
        return {"body_size": vals[-1], "small_size": 0.0, "method": "legacy"}
    small = vals[best_i]
    body = vals[-1]
    return {"body_size": body, "small_size": small, "method": "calibrated"}


FURNITURE_TOP_FRACTION = 0.12  # Top margin for repeating header furniture (page-height relative)


def calibrate_indent(marker_x0s: list[float], width: float, med_h: float = 0.0) -> dict:
    """Derive indent/col-snap steps from the page's own marker columns.

    Clusters marker x0s; the smallest positive inter-cluster step owns the
    indent threshold. Clustering tolerance, noise floor, and snap cap are
    all fractions of the page's own median line height (and page width) —
    no absolute points. Sparse pages, or pages with no line height to
    calibrate from, fall back (0.0 = unset → downstream derives from its
    own lines).
    """
    if not med_h or med_h <= 0:
        return {"indent_step": 0.0, "col_snap": 0.0, "method": "fallback"}
    xs = sorted(float(x) for x in marker_x0s)
    if len(xs) < 3:
        return {"indent_step": 0.0, "col_snap": 0.0, "method": "fallback"}
    clusters: list[list[float]] = [[xs[0]]]
    for x in xs[1:]:
        if x - clusters[-1][-1] <= max(0.5 * med_h, 0.01 * width):
            clusters[-1].append(x)
        else:
            clusters.append([x])
    centers = sorted(sum(c) / len(c) for c in clusters if c)
    if len(centers) < 2:
        return {"indent_step": 0.0, "col_snap": 0.0, "method": "fallback"}
    steps = sorted(b - a for a, b in zip(centers, centers[1:]) if b > a)
    steps = [s for s in steps if s > 0.1 * med_h]
    if not steps:
        return {"indent_step": 0.0, "col_snap": 0.0, "method": "fallback"}
    indent = steps[0]
    return {"indent_step": float(indent), "col_snap": float(min(indent / 2.0, med_h)),
            "method": "calibrated"}
