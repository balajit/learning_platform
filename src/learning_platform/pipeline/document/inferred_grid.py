"""Inferred grid columns for ruled-row tables with no column ink.

Pure geometry over plain data: no pipeline models, no text reads beyond
what callers pass. Columns-first: a global vertical-boundary consensus
over content boxes AND h-rule tile edges defines slots, and boxes land
in slots by containment — spaces never split cells. A box crossing a
slot boundary is a colspan, and a slot that recurrently subdivides
splits into sub-columns (structural stop: no recurring interior edge,
no split).

Quorum throughout is a strict majority of the relevant rows —
consensus, not a tuned percentage. Rule-tile edges anchor the consensus
where rows are underlined per column; content-gutter midpoints carry
pages whose rules run full-width.
"""

from __future__ import annotations

import math
from bisect import bisect_left, bisect_right
from collections.abc import Mapping


def _limit(limits: Mapping[str, int] | object | None, name: str, default: int) -> int:
    if limits is None:
        return default
    if isinstance(limits, Mapping):
        return int(limits.get(name, default))
    return int(getattr(limits, name, default))


def _unsafe(limit: str, configured: int, observed: int, stage: str) -> dict:
    return {
        "code": "RESOURCE_LIMIT_EXCEEDED",
        "limit": limit,
        "configured": configured,
        "observed": observed,
        "stage": stage,
        "recoverable": False,
    }


def cluster_positions(xs: list[float], tol: float) -> list[float]:
    """1D clusters -> median representative each.

    Sorted scan; a new cluster starts when the gap exceeds tol. Median
    resists single-row print wobble.
    """
    vals = sorted(float(x) for x in xs)
    out: list[float] = []
    cur: list[float] = []
    for x in vals:
        if cur and x - cur[-1] > tol:
            cur.sort()
            out.append(cur[len(cur) // 2])
            cur = []
        cur.append(x)
    if cur:
        cur.sort()
        out.append(cur[len(cur) // 2])
    return out


def merge_runs(items: list[tuple[float, float, object]]) -> list[tuple[float, float, list]]:
    """Sort by x0; merge overlapping/touching boxes into runs.

    Touch (next.x0 <= cur.x1) merges — one glyph run. Daylight stays
    split: gaps are the column-gutter candidates, never merged away.
    """
    ordered = sorted(items, key=lambda t: (t[0], t[1]))
    runs: list[tuple[float, float, list]] = []
    for x0, x1, payload in ordered:
        x0, x1 = float(x0), float(x1)
        if x1 < x0:
            x0, x1 = x1, x0
        if runs and x0 <= runs[-1][1]:
            rx0, rx1, members = runs[-1]
            runs[-1] = (rx0, max(rx1, x1), members + [payload])
        else:
            runs.append((x0, x1, [payload]))
    return runs


def row_gaps(runs: list[tuple[float, float, list]]) -> list[tuple[float, float]]:
    """Daylight intervals between consecutive runs: (gap_x0, gap_x1)."""
    return [(runs[i][1], runs[i + 1][0])
            for i in range(len(runs) - 1) if runs[i + 1][0] > runs[i][1]]


def gap_mids_filtered(
    runs_per_row: list[list[tuple[float, float, list]]],
    boxes_per_row: list[list[tuple[float, float, object]]],
) -> list[list[float]]:
    """Content-gutter midpoints minus empty-cell-spanning gaps.

    A gap is dropped when another row holds a box centered inside it
    that does not cover it whole: that row proves columns live there,
    so this row's gap spans (not bounds) columns. Covering boxes
    (future colspans) never exclude — they straddle, not evidence.
    Pure containment, no sizes or percentages.
    """
    gaps = [row_gaps(runs) for runs in runs_per_row]
    center_indexes = []
    for items in boxes_per_row:
        indexed = sorted(
            ((float(x0 + x1) / 2.0, float(x0), float(x1)) for x0, x1, _ in items),
            key=lambda item: item[0],
        )
        center_indexes.append((
            [center for center, _x0, _x1 in indexed],
            indexed,
        ))
    out: list[list[float]] = []
    for ri, glist in enumerate(gaps):
        kept: list[float] = []
        for gx0, gx1 in glist:
            excluded = False
            for qi, (_centers, indexed) in enumerate(center_indexes):
                if qi == ri:
                    continue
                lo = bisect_right(_centers, gx0)
                hi = bisect_left(_centers, gx1)
                for _cx, x0, x1 in indexed[lo:hi]:
                    if not (x0 <= gx0 and x1 >= gx1):
                        excluded = True
                        break
                if excluded:
                    break
            if not excluded:
                kept.append((gx0 + gx1) / 2.0)
        out.append(kept)
    return out


def consensus_boundaries(
    row_signals: list[list[float]],
    tol: float,
    quorum_base: int | None = None,
) -> list[float]:
    """x positions recurring in a strict majority of rows -> median each.

    row_signals[i] holds that row's candidate boundary xs (rule-tile
    edges and/or content-gutter midpoints). A cluster survives when its
    member rows are more than half of quorum_base (default: the
    non-empty rows here — callers pass the pre-exclusion row count so
    filtering cannot shrink the quorum). Coincidental daylight never
    recurs; tiled rule edges recur every row.
    """
    rows = [sorted(set(float(x) for x in sig)) for sig in row_signals]
    rows = [r for r in rows if r]
    n = quorum_base if quorum_base else len(rows)
    if not n:
        return []
    tagged: list[tuple[float, int]] = []
    for ri, sig in enumerate(rows):
        tagged.extend((x, ri) for x in sig)
    tagged.sort()
    clusters: list[list[tuple[float, int]]] = []
    for x, ri in tagged:
        if clusters and x - clusters[-1][-1][0] <= tol:
            clusters[-1].append((x, ri))
        else:
            clusters.append([(x, ri)])
    out: list[float] = []
    for cl in clusters:
        members = sorted({ri for _, ri in cl})
        if len(members) <= n / 2.0:
            continue  # no consensus: coincidental, not a boundary
        vals = sorted(x for x, _ in cl)
        out.append(vals[len(vals) // 2])
    return sorted(out)


def infer_slots(
    row_boxes: list[list[tuple[float, float, object]]],
    x_lo: float,
    x_hi: float,
    tol: float,
    row_rule_xs: list[list[float]] | None = None,
    limits: Mapping[str, int] | object | None = None,
) -> dict:
    """Columns-first slot inference with iterative sub-column splits.

    row_boxes: per row, [(x0, x1, payload)]. row_rule_xs: per row, h-rule
    tile edge xs in that row's band (may be []/None). Returns {"slots",
    "assign", "spans"} where assign[ri][si] lists payloads and spans are
    (row_idx, slot_idx, width_in_slots) colspan records. Every input
    payload lands in exactly one slot's list (spans additionally
    recorded) — ink conservation by construction.
    """
    max_rows = _limit(limits, "max_rows", 2_000)
    max_columns = _limit(limits, "max_columns", 256)
    max_cells = _limit(limits, "max_occupancy_cells", 100_000)
    max_iterations = _limit(limits, "max_iterations", 32)
    max_comparisons = _limit(limits, "max_pairwise_comparisons", 1_000_000)
    if len(row_boxes) > max_rows:
        return {"slots": [], "assign": [], "spans": [], "resource_failure": _unsafe(
            "max_rows", max_rows, len(row_boxes), "preflight",
        )}
    total_boxes = sum(len(items) for items in row_boxes)
    if total_boxes > max_cells:
        return {"slots": [], "assign": [], "spans": [], "resource_failure": _unsafe(
            "max_occupancy_cells", max_cells, total_boxes, "preflight",
        )}
    coordinates = [value for row in row_boxes for x0, x1, _ in row for value in (x0, x1)]
    if any(not math.isfinite(float(value)) for value in coordinates):
        return {
            "slots": [],
            "assign": [],
            "spans": [],
            "resource_failure": {
                "code": "TABLE_GEOMETRY_INVALID",
                "stage": "preflight",
                "reason": "non-finite box coordinate",
                "recoverable": False,
            },
        }
    runs_per_row = [merge_runs(items) for items in row_boxes]
    estimated_gaps = sum(len(row_gaps(runs)) for runs in runs_per_row)
    estimated_comparisons = estimated_gaps * max(total_boxes - 1, 0)
    if estimated_comparisons > max_comparisons:
        return {"slots": [], "assign": [], "spans": [], "resource_failure": _unsafe(
            "max_pairwise_comparisons", max_comparisons,
            estimated_comparisons, "gap_filter",
        )}
    rule_sigs: list[list[float]] = []
    for ri in range(len(row_boxes)):
        if row_rule_xs and ri < len(row_rule_xs):
            rule_sigs.append(sorted(set(float(x) for x in row_rule_xs[ri])))
        else:
            rule_sigs.append([])
    rule_rows = [s for s in rule_sigs if s]
    mids: list[float] = []
    if rule_rows:
        # Ruled columns first: tile edges recur every row and anchor the
        # true boundaries. Content daylight only breaks ties elsewhere.
        tagged: list[tuple[float, int]] = []
        for ri, sig in enumerate(rule_sigs):
            tagged.extend((x, ri) for x in sig)
        tagged.sort()
        clusters: list[list[tuple[float, int]]] = []
        for x, ri in tagged:
            if clusters and x - clusters[-1][-1][0] <= tol:
                clusters[-1].append((x, ri))
            else:
                clusters.append([(x, ri)])
        for cl in clusters:
            members = sorted({ri for _, ri in cl})
            if len(members) <= len(rule_rows) / 2.0:
                continue
            vals = sorted(x for x, _ in cl)
            m = vals[len(vals) // 2]
            if float(x_lo) < m < float(x_hi):
                mids.append(m)
        mids = sorted(mids)
    if not mids:
        # No ruled columns: fall back to content-gutter consensus.
        # Quorum stays the content rows (pre-exclusion): filtering
        # must not shrink the bar a boundary has to clear.
        signals: list[list[float]] = []
        for ri, gm in enumerate(gap_mids_filtered(runs_per_row, row_boxes)):
            sig = list(gm)
            if row_rule_xs and ri < len(row_rule_xs):
                sig.extend(float(x) for x in row_rule_xs[ri])
            signals.append(sig)
        nonempty = sum(1 for items in row_boxes if items)
        mids = sorted(consensus_boundaries(signals, tol,
                                           quorum_base=nonempty))
    edges = [float(x_lo)] + mids + [float(x_hi)]
    slots = [(edges[i], edges[i + 1]) for i in range(len(edges) - 1)
             if edges[i + 1] > edges[i]]
    if len(slots) > max_columns:
        return {"slots": [], "assign": [], "spans": [], "resource_failure": _unsafe(
            "max_columns", max_columns, len(slots), "boundary_inference",
        )}
    if len(row_boxes) * len(slots) > max_cells:
        return {"slots": [], "assign": [], "spans": [], "resource_failure": _unsafe(
            "max_occupancy_cells", max_cells, len(row_boxes) * len(slots), "occupancy",
        )}

    assign: list[list[list]] = [[[] for _ in slots] for _ in row_boxes]
    spans: list[tuple[int, int, int]] = []
    for ri, items in enumerate(row_boxes):
        for x0, x1, payload in items:
            x0, x1 = float(x0), float(x1)
            if x1 < x0:
                x0, x1 = x1, x0
            lo = next((si for si, (a, b) in enumerate(slots)
                       if x0 < b and x1 > a), None)
            if lo is None:
                continue  # outside the table span: caller decides
            hi = lo
            for si in range(lo + 1, len(slots)):
                # Slot edges are contiguous: the shared boundary is
                # slots[si][0].
                m = slots[si][0]
                if x0 <= m - tol and x1 >= m + tol:
                    hi = si
                else:
                    break
            assign[ri][lo].append(payload)
            if hi > lo:
                spans.append((ri, lo, hi - lo + 1))

    # Iterative sub-columns: a slot that recurrently subdivides splits.
    iterations = 0
    while True:
        if iterations >= max_iterations:
            return {"slots": [], "assign": [], "spans": [], "resource_failure": _unsafe(
                "max_iterations", max_iterations, iterations, "subdivision",
            )}
        iterations += 1
        split_done = False
        for si in range(len(slots)):
            if _try_sub_split(row_boxes, slots, assign, spans, si, tol,
                              row_rule_xs):
                split_done = True
                break  # indices shifted: restart the scan
        if not split_done:
            break
    return {"slots": slots, "assign": assign, "spans": spans}


def _try_sub_split(row_boxes, slots, assign, spans, si, tol,
                   row_rule_xs) -> bool:
    """Split slot si when resident rows recurrently subdivide it."""
    xa, xb = slots[si]
    resident: list[int] = []
    splittable: list[int] = []
    for ri, items in enumerate(row_boxes):
        inside = [(x0, x1, p) for x0, x1, p in items
                  if _overlap(x0, x1, xa, xb) > 0.5 * max(x1 - x0, 0.0)
                  and x1 > x0]
        if inside:
            resident.append(ri)
            if len(inside) >= 2:
                splittable.append(ri)
    if len(splittable) <= len(resident) / 2.0 or not resident:
        return False
    res_runs: list = []
    res_boxes: list = []
    for ri in splittable:
        inside = sorted(
            [(x0, x1) for x0, x1, _ in row_boxes[ri]
             if _overlap(x0, x1, xa, xb) > 0.5 * max(x1 - x0, 0.0)],
            key=lambda t: t[0])
        res_runs.append(merge_runs([(x0, x1, None) for x0, x1 in inside]))
        res_boxes.append([(x0, x1, p) for x0, x1, p in row_boxes[ri]
                          if _overlap(x0, x1, xa, xb)
                          > 0.5 * max(x1 - x0, 0.0)])
    signals = gap_mids_filtered(res_runs, res_boxes)
    for k, ri in enumerate(splittable):
        if row_rule_xs and ri < len(row_rule_xs):
            signals[k].extend(float(x) for x in row_rule_xs[ri]
                              if xa < float(x) < xb)
    bounds = consensus_boundaries(signals, tol, quorum_base=len(resident))
    inner = [m for m in bounds if xa + tol < m < xb - tol]
    if not inner:
        return False
    # Split at every interior consensus boundary, left to right.
    cuts = sorted(inner)
    pieces = [xa] + cuts + [xb]
    new_slots = [(pieces[i], pieces[i + 1]) for i in range(len(pieces) - 1)
                 if pieces[i + 1] > pieces[i]]
    if len(new_slots) < 2:
        return False
    slots[si:si + 1] = new_slots
    grown = len(new_slots) - 1
    for ri in range(len(assign)):
        payloads = assign[ri][si]
        assign[ri][si:si + 1] = [[] for _ in new_slots]
        for p in payloads:
            x0, x1 = _payload_box(row_boxes[ri], p)
            cx = (x0 + x1) / 2.0
            di = next((k for k in range(len(new_slots) - 1, -1, -1)
                       if cx >= new_slots[k][0]), 0)
            assign[ri][si + di].append(p)
    # Old records touching the split slot are stale (payloads were
    # re-seated by center): drop them, shift the rest, re-detect.
    spans[:] = [(r, s + grown if s > si else s, w)
                for r, s, w in spans if s + w <= si or s > si]
    for ri in range(len(assign)):
        seen: set[tuple[int, int]] = set()
        for di in range(len(new_slots)):
            for p in assign[ri][si + di]:
                x0, x1 = _payload_box(row_boxes[ri], p)
                lo = next((k for k in range(len(new_slots))
                           if x0 < new_slots[k][1] and x1 > new_slots[k][0]),
                          None)
                if lo is None:
                    continue
                hi = lo
                for k in range(lo + 1, len(new_slots)):
                    m = new_slots[k][0]
                    if x0 <= m - tol and x1 >= m + tol:
                        hi = k
                    else:
                        break
                if hi > lo and (si + lo) not in [s for r, s, _ in spans
                                                 if r == ri]:
                    spans.append((ri, si + lo, hi - lo + 1))
                    seen.add((ri, si + lo))
    return True


def _overlap(x0: float, x1: float, a: float, b: float) -> float:
    return max(0.0, min(float(x1), b) - max(float(x0), a))


def slot_index(x0: float, slots: list) -> int | None:
    """Slot holding x0 by containment; nearest left edge as fallback.

    Slots tile the content width, so in-range line starts land exactly
    (first match wins, i.e. boundary-exact starts keep the left slot,
    as before). Nearest-edge alone tips right-half lines into the next
    slot (a line at 422 keyed 4 of (375, 451.4)). Out-of-range starts
    (pulled titles) fall back to nearest edge; empty slots give None.
    """
    try:
        _x = float(x0)
    except (TypeError, ValueError):
        return None
    for i, _b in enumerate(slots or []):
        try:
            _a, _z = float(_b[0]), float(_b[1])
        except (TypeError, ValueError, IndexError):
            continue
        if _a <= _x <= _z:
            return i
    if not slots:
        return None
    try:
        return min(range(len(slots)),
                   key=lambda i: abs(float(slots[i][0]) - _x))
    except (TypeError, ValueError, IndexError):
        return None


def _payload_box(items, payload) -> tuple[float, float]:
    for x0, x1, p in items:
        if p is payload:
            return (float(x0), float(x1))
    return (0.0, 0.0)
