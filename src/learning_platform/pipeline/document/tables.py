"""Table regions from native vector rules (spec §9: tables are emergent).

``find_table_regions`` is the pipeline's own lattice detector: PyMuPDF
``find_tables`` with line-only strategies (text-sniffing strategies
over-segment wrapped text into phantom rows/cols).

Single-row and single-cell lattices are kept — a 1×N quantity row is data,
not furniture. Layout frames (Cornell Big-Ideas|Details ruling, worksheet
frames, page boxes) are excluded structurally, not by size: a frame-scale
region whose inside text is mostly prose is furniture; a frame-scale region
full of stubs is a real full-page data table (A2 p8/p18, GTO ledgers).
Both tests are page-relative fractions — no point sizes, no fixed counts.

Used twice: SEGMENT suppresses ruled rects strictly inside a region (cells
are structure, not figure art); DETECT confirms TABLE blocks against these
regions via the ``FindTablesProvider``.
"""

from __future__ import annotations

import logging
import re

_LOG = logging.getLogger(__name__)

# A region spanning more than half the page in BOTH axes is frame-scale:
# either a full-page data table or a layout frame. Smaller regions are
# always kept — no frame can be that small, no data table needs defending.
_FRAME_SPAN = 0.5
# Frame-scale lattices are shallow frames (Cornell ruling: 1–3 rows;
# worksheet/A1 two-column frames: 2 rows) unless proven otherwise.
# Deep lattices (A2 p8 6×3, p18 12×11, GTO ledgers 49×3) are data.
_FRAME_MAX_ROWS = 3
# Inside a deep frame-scale region, stubs (short non-sentence lines) below
# half means prose-filled: paragraphs live in frames, values live in tables.
# Observed: Cornell ≤0.37, WHS ≤0.29, GTO ledger 0.51, A2 data ≥0.98.
_PROSE_MAX_STUB = 0.5
# Page-border margin: a box hugging all four page edges this tightly is a
# page box, never data. Fraction of page size, not points.
_BORDER_MARGIN = 0.02

_SENTENCE_RE = re.compile(r"[A-Za-z]{2,}.*\.\s*$")


def _is_stub_text(text: str) -> bool:
    """Short, non-sentence text: a label or value, never a paragraph."""
    t = (text or "").strip()
    if not t or len(t) > 30:
        return False
    return not bool(_SENTENCE_RE.search(t))


def hugs_all_edges(box: tuple, width: float, height: float) -> bool:
    """True when the box is a page-border frame (all four edges at the rim)."""
    try:
        mx, my = _BORDER_MARGIN * width, _BORDER_MARGIN * height
    except (TypeError, ValueError):
        return False
    return (
        box[0] <= mx
        and box[1] <= my
        and box[2] >= width - mx
        and box[3] >= height - my
    )


def _native_lines(page) -> list[tuple[str, float, float]]:
    """(text, center-x, center-y) for native text lines, best effort."""
    try:
        blocks = page.get_text("dict").get("blocks", [])
    except Exception:  # noqa: BLE001 — lattice is best-effort
        return []
    out = []
    for b in blocks:
        if b.get("type", 0) != 0:
            continue
        for ln in b.get("lines", []):
            t = "".join(s.get("text", "") for s in ln.get("spans", [])).strip()
            if not t:
                continue
            lb = ln.get("bbox") or [0, 0, 0, 0]
            out.append((t, (lb[0] + lb[2]) / 2.0, (lb[1] + lb[3]) / 2.0))
    return out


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
    # Native text once per page, only when a frame-scale candidate needs
    # the prose test below. Small regions never consult text at all.
    cached_lines: list | None = None
    for t in tables:
        try:
            rows, cols = int(t.row_count), int(t.col_count)
            if rows < 1 or cols < 1:
                continue
            box = tuple(float(v) for v in t.bbox)
            if hugs_all_edges(box, width, height):
                continue  # page box, never data
            span_w = (box[2] - box[0]) / width if width else 0.0
            span_h = (box[3] - box[1]) / height if height else 0.0
            if span_w > _FRAME_SPAN and span_h > _FRAME_SPAN:
                # Frame-scale: shallow lattices are layout frames (Cornell
                # ruling, worksheet two-column frames — even when full of
                # equation stubs, as on 04d pages). Deep lattices prove
                # themselves by depth, then by content: prose-filled means
                # frame, stub-filled means a real full-page data table
                # (A2 p8/p18, GTO ledgers). Fractions only, no point sizes.
                # Veto failure falls back to flow layout — ink is never lost.
                if rows <= _FRAME_MAX_ROWS:
                    continue
                if cached_lines is None:
                    cached_lines = _native_lines(page)
                inside = [tx for tx, cx, cy in cached_lines
                          if box[0] <= cx <= box[2] and box[1] <= cy <= box[3]]
                if inside and (
                    sum(1 for tx in inside if _is_stub_text(tx)) / len(inside)
                    < _PROSE_MAX_STUB
                ):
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

    Wall integrity is structural, not tuned: for a rect line, the side
    of any interior wall holding the line's center always holds >= half
    its area, so best-overlap can never elect the far side — a line
    cannot merge across a wall. Stacked baselines inside one tall ruled
    cell keep newline separation (one visual line per row of text, never
    mashed): ink and order preserved 1:1, no structure invented.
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
    return [["\n".join(cell).strip() for cell in row] for row in grid], done
