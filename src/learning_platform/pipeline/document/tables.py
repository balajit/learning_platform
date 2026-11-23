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

from learning_platform.pipeline.document.profile import (
    TABLE_FRAME_MAX_ROWS,
    TABLE_FRAME_SPAN_FRAC,
    TABLE_PROSE_STUB_FRAC,
    TABLE_STUB_MAX_LEN,
    table_border_margin,
)

_LOG = logging.getLogger(__name__)

# A region spanning more than half the page in BOTH axes is frame-scale:
# either a full-page data table or a layout frame. Smaller regions are
# always kept — no frame can be that small, no data table needs defending.
_FRAME_SPAN = TABLE_FRAME_SPAN_FRAC
# Frame-scale lattices are shallow frames (Cornell ruling: 1–3 rows;
# worksheet/A1 two-column frames: 2 rows) unless proven otherwise.
# Deep lattices (A2 p8 6×3, p18 12×11, GTO ledgers 49×3) are data.
_FRAME_MAX_ROWS = TABLE_FRAME_MAX_ROWS
# Inside a deep frame-scale region, stubs (short non-sentence lines) below
# half means prose-filled: paragraphs live in frames, values live in tables.
# Observed: Cornell ≤0.37, WHS ≤0.29, GTO ledger 0.51, A2 data ≥0.98.
_PROSE_MAX_STUB = TABLE_PROSE_STUB_FRAC

_SENTENCE_RE = re.compile(r"[A-Za-z]{2,}.*\.\s*$")


def _is_stub_text(text: str) -> bool:
    """Short, non-sentence text: a label or value, never a paragraph."""
    t = (text or "").strip()
    if not t or len(t) > TABLE_STUB_MAX_LEN:
        return False
    return not bool(_SENTENCE_RE.search(t))


def hugs_all_edges(box: tuple, width: float, height: float) -> bool:
    """True when the box is a page-border frame (all four edges at the rim)."""
    try:
        mx, my = table_border_margin(width), table_border_margin(height)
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


def _split_at_walls(ln, cells: list, ncols: int) -> list:
    """Split a wall-straddling line into per-column fragments.

    A drawn interior wall is ink-tight: spans strictly on each side
    belong to different cells (Table A quecto row: the ``10^{-30}``
    shares its baseline with the decimals entry but lives in the
    power column). Span centers decide against the live cell boxes;
    ties go left, mirroring the center-in-box order below. Single
    column returns the line untouched — zero behavior change for the
    common case. Fragments are model copies (flags, grid ids, bars
    ride along); only spans/bbox differ.
    """
    spans = list(getattr(ln, "spans", []) or [])
    if len(spans) < 2:
        return [ln]
    bounds = []
    for ci, cb in enumerate(list(cells)):
        if ci >= ncols:
            break
        if not isinstance(cb, (tuple, list)) or len(cb) < 4:
            continue
        try:
            bounds.append((ci, float(cb[0]), float(cb[2])))
        except (TypeError, ValueError):
            continue
    if len(bounds) < 2:
        return [ln]

    def _col(cx: float) -> int:
        for ci, x0, x1 in bounds:
            if x0 <= cx <= x1:
                return ci
        best, best_d = bounds[0][0], None
        for ci, x0, x1 in bounds:
            d = x0 - cx if cx < x0 else cx - x1
            if best_d is None or d < best_d:
                best, best_d = ci, d
        return best

    groups: dict[int, list] = {}
    for s in spans:
        try:
            bb = s.bbox
            cx = (float(bb[0]) + float(bb[2])) / 2.0
        except (TypeError, IndexError, AttributeError):
            continue
        groups.setdefault(_col(cx), []).append(s)
    if len(groups) < 2:
        return [ln]
    frags = []
    for ci in sorted(groups):
        g = groups[ci]
        xs = [float(s.bbox[0]) for s in g] + [float(s.bbox[2]) for s in g]
        ys = [float(s.bbox[1]) for s in g] + [float(s.bbox[3]) for s in g]
        try:
            frags.append(ln.model_copy(update={
                "spans": g,
                "bbox": (min(xs), min(ys), max(xs), max(ys)),
            }))
        except Exception:  # noqa: BLE001 — keep the whole line, never drop
            return [ln]
    return frags or [ln]


def assign_cells(region: dict, lines: list) -> tuple | None:
    """Assign native lines to lattice cells; None when nothing assigns.

    Ownership is cell geography, nothing else: a line belongs to the
    cell containing its center (center-in-box). A center exactly on a
    wall or outside every cell should not happen; when it does, the
    majority-area cell wins, and a line with no overlap at all stays
    unassigned (kept in flow — dropping is worse than duplicating).
    No style, font, size, or neighbor votes anywhere in this decision.
    Returns (grid, line_grid, done) where grid is the full text grid
    (empty strings for empty cells), line_grid the parallel per-cell
    Line lists (the fence: a cell owns exactly the lines inside its
    box), and done is the list of assigned lines; None if no line
    assigns.

    Stacked baselines inside one tall ruled cell keep newline
    separation (one visual line per row of text, never mashed): ink
    and order preserved 1:1, no structure invented. Ruled ink on a
    perimeter assigns like any ink — same center test, no exception.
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
    line_grid: list[list[list]] = [[[] for _ in range(ncols)] for _ in rows]
    done: list = []
    assigned_any = False
    for ln in lines:
        lb = ln.bbox
        area = max((lb[2] - lb[0]) * (lb[3] - lb[1]), 0.0)
        if area <= 0:
            continue
        # Wall-tight split first: a line straddling a drawn interior
        # wall carries ink for both sides; each side homes by its own
        # center below. The original counts as done when any fragment
        # assigns, so flow removal is unchanged (no copies ever).
        try:
            _cy0 = (lb[1] + lb[3]) / 2.0
            _srow = next(
                r for r in rows if r.bbox[1] <= _cy0 <= r.bbox[3])
            _frags = _split_at_walls(ln, list(_srow.cells), ncols)
        except Exception:  # noqa: BLE001 — no split, existing path
            _frags = [ln]
        for _item in _frags:
            _src = ln
            lb = _item.bbox
            area = max((lb[2] - lb[0]) * (lb[3] - lb[1]), 0.0)
            if area <= 0:
                continue
            cx, cy = (lb[0] + lb[2]) / 2.0, (lb[1] + lb[3]) / 2.0
            home = None
            for ri, r in enumerate(rows):
                rb = r.bbox
                if not (rb[1] <= cy <= rb[3]):
                    continue
                for ci, cb in enumerate(list(r.cells)):
                    if ci >= ncols:
                        break
                    if not isinstance(cb, (tuple, list)) or len(cb) < 4:
                        continue  # spanned/empty slot
                    if cb[0] <= cx <= cb[2]:
                        home = (ri, min(ci, ncols - 1))
                        break
                if home is not None:
                    break
            if home is None:
                # Should not happen (center outside every cell):
                # majority area wins; no overlap at all stays
                # unassigned.
                best = None
                for ri, r in enumerate(rows):
                    rb = r.bbox
                    iy0, iy1 = max(lb[1], rb[1]), min(lb[3], rb[3])
                    if iy1 - iy0 <= 0:
                        continue
                    for ci, cb in enumerate(list(r.cells)):
                        if ci >= ncols:
                            break
                        if not isinstance(cb, (tuple, list)) or len(cb) < 4:
                            continue
                        ix0, ix1 = max(lb[0], cb[0]), min(lb[2], cb[2])
                        ov = max(ix1 - ix0, 0.0) * (iy1 - iy0)
                        if best is None or ov > best[0]:
                            best = (ov, ri, min(ci, ncols - 1))
                if best is not None and best[0] > 0:
                    home = (best[1], best[2])
            if home is not None:
                grid[home[0]][home[1]].append(_item.text.strip())
                line_grid[home[0]][home[1]].append(_item)
                if _src not in done:
                    done.append(_src)
                assigned_any = True
    # Reading order inside a cell follows print baselines: lines
    # whose y-ranges overlap share a band and keep segment order
    # (raised script lines belong to their base — y0-sorting would
    # promote exponents above what they annotate). Disjoint bands
    # order top-first. Both grids reorder together so strings and
    # lines never diverge. Exact overlap tests only, no tolerance.
    for _ri, _row in enumerate(line_grid):
        for _ci, _lns in enumerate(_row):
            if len(_lns) < 2:
                continue
            _rep = list(range(len(_lns)))
            for _a in range(len(_lns)):
                for _bb in range(_a + 1, len(_lns)):
                    _ab, _cb = _lns[_a].bbox, _lns[_bb].bbox
                    if _ab[1] <= _cb[3] and _cb[1] <= _ab[3]:
                        _ra, _rb = _rep[_a], _rep[_bb]
                        while _rep[_ra] != _ra:
                            _ra = _rep[_ra]
                        while _rep[_rb] != _rb:
                            _rb = _rep[_rb]
                        if _ra != _rb:
                            _rep[_rb] = _ra
            _canon = []
            for _k in range(len(_lns)):
                _r = _rep[_k]
                while _rep[_r] != _r:
                    _r = _rep[_r]
                _canon.append(_r)
            _roots = {}
            for _k, _r in enumerate(_canon):
                _roots.setdefault(_r, []).append(_k)
            _band_top = {}
            for _r, _ks in _roots.items():
                _top = _lns[_ks[0]].bbox[1]
                for _k in _ks[1:]:
                    _y = _lns[_k].bbox[1]
                    if _y < _top:
                        _top = _y
                _band_top[_r] = _top
            _band_rank = {}
            for _rnk, _r in enumerate(sorted(
                    _roots, key=_band_top.__getitem__)):
                _band_rank[_r] = _rnk
            _keys = [(_band_rank[_r], _k)
                     for _k, _r in enumerate(_canon)]
            _ord = sorted(range(len(_lns)), key=_keys.__getitem__)
            line_grid[_ri][_ci] = [_lns[k] for k in _ord]
            _txt = grid[_ri][_ci]
            if len(_txt) == len(_ord):
                grid[_ri][_ci] = [_txt[k] for k in _ord]
    if not assigned_any:
        return None
    return ([["\n".join(cell).strip() for cell in row] for row in grid],
            line_grid, done)
