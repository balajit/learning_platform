"""Table regions from native vector rules (spec §9: tables are emergent).
``find_table_regions`` is the pipeline's own lattice detector: PyMuPDF
``find_tables`` with line-only strategies (text-sniffing strategies
over-segment wrapped text into phantom rows/cols), keeping only regions
with ≥2 rows AND ≥2 cols. A 1×N frame (Cornell Big-Ideas|Details ruling,
page boxes) is layout furniture, not data — excluded structurally.

Used twice: SEGMENT suppresses ruled rects strictly inside a region (cells
are structure, not figure art); DETECT confirms TABLE blocks against these
regions via the ``FindTablesProvider``.
"""

from __future__ import annotations

import logging

_LOG = logging.getLogger(__name__)


def find_table_regions(page) -> list[dict]:
    """Return [{'bbox', 'rows', 'cols'}] data-table regions on one page."""
    width, height = float(page.rect.width), float(page.rect.height)
    try:
        tables = page.find_tables(
            horizontal_strategy="lines_strict",
            vertical_strategy="lines_strict",
        ).tables or []
    except Exception:  # noqa: BLE001 — table finder unavailable
        return []
    out = []
    for t in tables:
        try:
            rows, cols = int(t.row_count), int(t.col_count)
            if rows < 2 or cols < 2:
                continue
            box = tuple(float(v) for v in t.bbox)
            # A region spanning most of the page in both axes is layout
            # furniture (Cornell Big-Ideas|Details frame), not data —
            # folding it would swallow the page. Data tables are smaller.
            if (box[2] - box[0]) > 0.7 * width and (box[3] - box[1]) > 0.7 * height:
                continue
            out.append({"bbox": box, "rows": rows, "cols": cols, "table": t})
        except Exception:  # noqa: BLE001 — skip malformed detections
            continue
    return out


def cleaned_cells(region: dict) -> list[list[str]]:
    """Row-major cleaned cell text for a region from ``find_table_regions``."""
    import re

    table = region.get("table")
    if table is None:
        return []
    try:
        raw = table.extract() or []
    except Exception:  # noqa: BLE001 — extraction best effort
        return []
    grid = []
    for row in raw:
        grid.append([re.sub(r"\s+", " ", (c or "")).strip() for c in row])
    # Drop fully-empty border rows the lattice sometimes yields.
    return [r for r in grid if any(c for c in r)]


def assign_cells(region: dict, lines: list) -> list[list[str]] | None:
    """Assign native lines to lattice cells; None when nothing assigns.

    ``lines`` are layout Lines overlapping the region. Each line goes to
    the grid cell it overlaps most (row by row-bbox, col by cell x-band);
    a line whose best cell covers <40% of its area stays unassigned (kept
    in flow — dropping is worse than duplicating). Returns (grid, done)
    where grid is the full grid (empty strings for empty cells) and done
    is the list of assigned lines; None if no line assigned.
    """
    table = region.get("table")
    if table is None:
        return None
    try:
        rows = list(table.rows or [])
        if not rows:
            return None
        ncols = max(len(r.cells) for r in rows)
    except Exception:  # noqa: BLE001
        return None
    grid: list[list[list[str]]] = [[[] for _ in range(ncols)] for _ in rows]
    done: list = []
    assigned_any = False
    for ln in lines:
        lb = ln.bbox
        area = max((lb[2] - lb[0]) * (lb[3] - lb[1]), 0.0)
        if area <= 0:
            continue
        best = None
        for ri, r in enumerate(rows):
            rb = r.bbox
            iy0, iy1 = max(lb[1], rb[1]), min(lb[3], rb[3])
            if iy1 - iy0 <= 0:
                continue
            cells = list(r.cells)
            for ci, cb in enumerate(cells):
                if ci >= ncols:
                    break
                if not isinstance(cb, (tuple, list)) or len(cb) < 4:
                    continue  # spanned/empty slot
                ix0, ix1 = max(lb[0], cb[0]), min(lb[2], cb[2])
                ov = max(ix1 - ix0, 0.0) * (iy1 - iy0) / area
                if best is None or ov > best[0]:
                    best = (ov, ri, min(ci, ncols - 1))
        if best is not None and best[0] > 0.4:
            grid[best[1]][best[2]].append(ln.text.strip())
            done.append(ln)
            assigned_any = True
    if not assigned_any:
        return None
    return [[" ".join(cell).strip() for cell in row] for row in grid], done
