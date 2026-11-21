"""Pass 0 — row-relative script marking (scripts first).

For every grid row: the row baseline is the median origin-y of the
row's dominant-size spans; every span is marked by displacement and
size *ratio* only. No absolute points, no text reads, no wordlists:

- SUPER: origin above baseline by > 0.15 dominant units, relatively smaller
- SUB: origin below baseline by > 0.15 dominant units, relatively smaller
- ARROW: detached vector-arrow glyph, full size
- none: everything else (words and on-baseline ink stay unmarked)

Marks land per-span (Span.script_role/dy/r). Attachment (which base
letter a script belongs to) stays positional at use sites: nearest
on-baseline ink leftward in the same row.
"""
from __future__ import annotations

import statistics
from collections import Counter
from collections import defaultdict

DISPLACE_PITCH = 0.15  # baseline-relative displacement proving a script


def _origin_y(span) -> float:
    try:
        oy = float(getattr(span, "origin_y", 0) or 0)
        if oy:
            return oy
        origin = getattr(span, "origin", None)
        if origin is not None:
            return float(origin[1])
    except Exception:
        pass
    return float(getattr(span, "bbox", (0, 0, 0, 0))[3])


def _row_size_split(sizes: list[float]) -> tuple[float, float]:
    """Row's own body/small split via largest relative gap.

    Returns (body_size, small_top). Spans <= small_top are the small class;
    spans == body_size are body. No fixed ratio. Uniform rows yield
    small_top == body_size (no small class).
    """
    vals = sorted({round(float(s), 1) for s in sizes if s and s > 0})
    if len(vals) < 2:
        body = vals[0] if vals else 10.0
        return body, body
    best_i, best_gap = -1, 0.0
    for i in range(len(vals) - 1):
        lo = vals[i]
        if lo <= 0:
            continue
        gap = (vals[i + 1] - lo) / lo
        if gap > best_gap:
            best_gap, best_i = gap, i
    if best_i < 0 or best_gap < 0.08:
        return vals[-1], vals[-1]
    return vals[-1], vals[best_i]


def mark_row_scripts(lines: list) -> dict[int, dict]:
    """Mark every span row by row. Returns per-row {dom, base} evidence."""
    by_row: dict[int, list] = defaultdict(list)
    for ln in lines:
        by_row[int(getattr(ln, "grid_row", -1))].append(ln)
    evidence: dict[int, dict] = {}
    for row, lns in by_row.items():
        if row < 0:
            continue
        spans = [s for ln in lns for s in getattr(ln, "spans", [])]
        if not spans:
            continue
        sizes = [round(float(getattr(s, "size", 0) or 0), 1) for s in spans]
        body, small_top = _row_size_split(sizes)
        dom = body or Counter(sizes).most_common(1)[0][0] or 10.0
        cand = [_origin_y(s) for s in spans
                if round(float(getattr(s, "size", 0) or 0), 1) == dom]
        base = statistics.median(cand) if cand else 0.0
        # Body-text noise floor: the row's own dominant-size spread.
        # A small-class span marks only as an outlier beyond it.
        body_dys = sorted(abs(base - _origin_y(s)) for s in spans
                          if round(float(getattr(s, "size", 0) or 0), 1) == dom)
        noise = body_dys[int(0.9 * (len(body_dys) - 1))] if body_dys else 0.0
        noise = max(noise, 0.05 * dom)
        evidence[row] = {"dom": dom, "base": base}
        for s in spans:
            role, dy, r = "none", 0.0, 1.0
            try:
                t = str(getattr(s, "text", ""))
                sz = round(float(getattr(s, "size", 0) or 0), 1)
                oy = _origin_y(s)
                r = (sz / dom) if dom else 1.0
                dy = (base - oy) / dom if dom else 0.0
                bare = t.strip().replace(" ", "")
                nospace = bare.replace(" ", "")
                if ("\uf072" in t or bare in ("→", "←", "↑", "↓", "^")) and bare:
                    role = "arrow"
                elif (bare and sz <= small_top and small_top < dom
                        and len(nospace) <= 4 and abs(base - oy) > noise):
                    # Small-class outlier beyond the row's own noise floor.
                    # Ship measured geometry through the existing channel.
                    role = "super" if oy < base else "sub"
                    try:
                        s.baseline_shift = float(base - oy)
                    except Exception:
                        pass
                s.script_role = role
                s.script_dy = round(dy, 3)
                s.script_r = round(r, 3)
            except Exception:
                pass
    return evidence
