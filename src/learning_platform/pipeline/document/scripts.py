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
        dom = Counter(sizes).most_common(1)[0][0] or 10.0
        cand = [_origin_y(s) for s in spans
                if round(float(getattr(s, "size", 0) or 0), 1) == dom]
        base = statistics.median(cand) if cand else 0.0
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
                elif (abs(base - oy) > DISPLACE_PITCH * dom and sz < dom and bare
                        and (sz / dom) <= 0.9 and len(nospace) <= 4):
                    # Short and relatively smaller: a real script. A
                    # 5+ char displaced word ('Board' on a secondary
                    # baseline in a mixed row) is side-by-side text,
                    # never a subscript — counts, not points.
                    role = "super" if oy < base else "sub"
                s.script_role = role
                s.script_dy = round(dy, 3)
                s.script_r = round(r, 3)
            except Exception:
                pass
    return evidence
