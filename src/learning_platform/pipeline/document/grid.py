"""Document pipeline page grid — pure bbox structure, zero text reads.

Stage-1 helper (segment): projects line bboxes onto x/y bands, assigns
each line a (col_id, row_id) cell, and answers relation queries the
rest of the pipeline can use instead of per-case gates:

- same_row / stacked / contains / left_of / gaps / overlaps

No text, font, size, or symbol flags are read here. Text is only read
*after* the grid answers "where", to label cells.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from learning_platform.pipeline.document.profile import (
    GRID_ROW_BREAK_COUNT,
    grid_band_left,
    grid_band_right,
    grid_col_gap,
    grid_local_gap,
    grid_row_adj_left,
    grid_row_adj_right,
    grid_row_break,
    grid_row_gutter,
    grid_row_overlap,
    grid_row_vgap_max,
    grid_row_vgap_min,
    grid_row_xoverlap,
    grid_stack_gap,
    stack_touch_tol,
)

Box = tuple[float, float, float, float]

COL_GAP_TOL = grid_col_gap  # x-start gap: computed from live page width
ROW_OVERLAP_TOL = grid_row_overlap  # y-overlap floor: computed from live height
STACK_GAP_TOL = grid_stack_gap  # stacked y-gap ceiling: computed from live med_h
STACK_TOUCH_FACTOR = stack_touch_tol  # touching ink may overlap: computed from live med_h
ROW_GUTTER_TOL = grid_row_gutter  # same-row x-join: computed from live page width
ROW_VGAP_MIN_TOL = grid_row_vgap_min  # row-adjacent v-gap floor: computed from live med_h
ROW_VGAP_MAX_TOL = grid_row_vgap_max  # row-adjacent v-gap ceiling: computed from live med_h
ROW_ADJ_LEFT_TOL = grid_row_adj_left  # wrap x-window: computed from live page width
ROW_ADJ_RIGHT_TOL = grid_row_adj_right
ROW_XOVERLAP_TOL = grid_row_xoverlap  # x-overlap floor: computed from live narrow width


def _w(b: Box) -> float:
    return b[2] - b[0]


def _h(b: Box) -> float:
    return b[3] - b[1]


def _x_overlap(a: Box, b: Box) -> float:
    return min(a[2], b[2]) - max(a[0], b[0])


def _y_overlap(a: Box, b: Box) -> float:
    return min(a[3], b[3]) - max(a[1], b[1])


def column_bands(boxes: list[Box], width: float,
                 gap: float | None = None,
                 *, local: bool = False) -> list[list[float]]:
    """Cluster line left-edges into column bands. Pure x geometry.

    `gap` overrides the page-relative split tolerance with an explicit
    point value (e.g. a measured space multiple); None keeps the
    page-width rule, so existing callers are byte-identical.
    """
    xs = sorted({round(b[0]) for b in boxes if b[2] > b[0] and b[3] > b[1]})
    bands: list[list[float]] = []
    cur: list[float] = []
    try:
        if gap is not None:
            _gap = float(gap)
        elif local:
            ordered = sorted(
                (float(b[0]), float(b[2])) for b in boxes if b[2] > b[0]
            )
            gaps = [x0 - previous_x1 for (_, previous_x1), (x0, _) in
                    zip(ordered, ordered[1:], strict=False)
                    if x0 > previous_x1]
            widths = [float(b[2] - b[0]) for b in boxes if b[2] > b[0]]
            _gap = grid_local_gap(widths, gaps, fallback=COL_GAP_TOL(width))
        else:
            _gap = COL_GAP_TOL(width)
    except (TypeError, ValueError):
        _gap = COL_GAP_TOL(width)
    for x in xs:
        if not cur:
            cur = [float(x)]
        elif x - cur[-1] > _gap:
            bands.append(cur)
            cur = [float(x)]
        else:
            cur.append(float(x))
    if cur:
        bands.append(cur)
    return bands


def band_of(x0: float, bands: list[list[float]], med_h: float) -> int:
    tol_l = grid_band_left(med_h)
    tol_r = grid_band_right(med_h)
    for i, b in enumerate(bands):
        if b[0] - tol_l <= x0 <= b[-1] + tol_r:
            return i
    return len(bands) - 1 if bands else 0


def row_bands(boxes: list[Box]) -> list[list[int]]:
    """Group box indices into row bands by y-overlap. Pure y geometry."""
    order = sorted(range(len(boxes)), key=lambda i: (boxes[i][1], boxes[i][0]))
    bands: list[list[int]] = []
    cur: list[int] = []
    cur_max = -1.0
    for i in order:
        y0, y1 = boxes[i][1], boxes[i][3]
        h = y1 - y0
        if not cur:
            cur, cur_max = [i], y1
            continue
        first = boxes[cur[0]]
        href = min(h, first[3] - first[1])
        ov = min(cur_max, y1) - max(first[1], y0)
        if href > 0 and ov > ROW_OVERLAP_TOL(href):
            cur.append(i)
            cur_max = max(cur_max, y1)
        else:
            bands.append(cur)
            cur, cur_max = [i], y1
    if cur:
        bands.append(cur)
    return bands


@dataclass
class PageGrid:
    boxes: list[Box] = field(default_factory=list)
    col_bands: list[list[float]] = field(default_factory=list)
    rows: list[list[int]] = field(default_factory=list)
    col_id: list[int] = field(default_factory=list)
    row_id: list[int] = field(default_factory=list)
    med_h: float = 0.0
    width: float = 0.0

    def same_row(self, a: int, b: int) -> bool:
        return self.row_id[a] == self.row_id[b]

    def x_gap(self, a: int, b: int) -> float:
        lo, hi = (a, b) if self.boxes[a][0] <= self.boxes[b][0] else (b, a)
        return self.boxes[hi][0] - self.boxes[lo][2]

    def y_gap(self, a: int, b: int) -> float:
        lo, hi = (a, b) if self.boxes[a][1] <= self.boxes[b][1] else (b, a)
        return self.boxes[hi][1] - self.boxes[lo][3]

    def stacked(self, a: int, b: int) -> bool:
        """Vertical pair with x-overlap >= half the narrow width."""
        lo, hi = (a, b) if self.boxes[a][1] <= self.boxes[b][1] else (b, a)
        if not (
            -STACK_TOUCH_FACTOR(self.med_h)
            <= self.boxes[hi][1] - self.boxes[lo][3]
            <= STACK_GAP_TOL(self.med_h)
        ):
            return False
        narrow = min(_w(self.boxes[lo]), _w(self.boxes[hi]))
        if narrow <= 0:
            return False
        return _x_overlap(self.boxes[lo], self.boxes[hi]) >= ROW_XOVERLAP_TOL(narrow)

    def row_adjacent(self, a: int, b: int) -> bool:
        """Same row band with gutter-reachable x gap (naive join rule)."""
        if not self.same_row(a, b):
            return False
        return self.x_gap(a, b) <= ROW_GUTTER_TOL(self.width)

    def contains(self, outer: int, inner: int) -> bool:
        o, i = self.boxes[outer], self.boxes[inner]
        return o[0] <= i[0] and o[1] <= i[1] and i[2] <= o[2] and i[3] <= o[3]

    def grid_linked(self, a: int, b: int) -> bool:
        """Naive join proposal: row-adjacent or stacked. No text."""
        return self.row_adjacent(a, b) or self.stacked(a, b)


def refresh_block_grid(block) -> None:
    """Recompute a block's grid extent from its lines. No text read."""
    try:
        lines = list(getattr(block, "lines", []) or [])
        if not lines:
            return
        cols = [int(getattr(ln, "grid_col", -1)) for ln in lines]
        rows = [int(getattr(ln, "grid_row", -1)) for ln in lines]
        if any(c >= 0 for c in cols):
            block.grid_col = max(set(c for c in cols if c >= 0), key=cols.count)
        if any(r >= 0 for r in rows):
            block.grid_row0 = min(r for r in rows if r >= 0)
            block.grid_row1 = max(r for r in rows if r >= 0)
    except Exception:  # noqa: BLE001 — grid never blocks flow
        pass


def refresh_layout_grid(layout) -> None:
    for col in getattr(layout, "columns", []):
        for b in getattr(col, "blocks", []):
            refresh_block_grid(b)


def build_page_grid(boxes: list[Box], width: float,
                    gap: float | None = None, *, local: bool = False) -> PageGrid:
    boxes = [(float(b[0]), float(b[1]), float(b[2]), float(b[3])) for b in boxes]
    bands = column_bands(boxes, width, gap=gap, local=local)
    rows = row_bands(boxes)
    hs = sorted(_h(b) for b in boxes if _h(b) > 0)
    med_h = hs[len(hs) // 2] if hs else 0.0
    col_id = [band_of(b[0], bands, med_h) for b in boxes]
    row_id = [-1] * len(boxes)
    for ri, r in enumerate(rows):
        for i in r:
            row_id[i] = ri
    return PageGrid(boxes=boxes, col_bands=bands, rows=rows,
                    col_id=col_id, row_id=row_id, med_h=med_h, width=width)


def _box(ln) -> Box:
    b = getattr(ln, "bbox", (0, 0, 0, 0))
    return (float(b[0]), float(b[1]), float(b[2]), float(b[3]))


def same_row_join(a, b, gutter: float | None = None, width: float = 0.0) -> bool:
    """Grid-first same-visual-line test. Pure placement + role-free geometry."""
    if int(getattr(a, "grid_row", -1)) < 0 or int(getattr(b, "grid_row", -1)) < 0:
        return False
    if int(getattr(a, "grid_row", -1)) != int(getattr(b, "grid_row", -1)):
        return False
    ba, bb = _box(a), _box(b)
    lo, hi = (ba, bb) if ba[0] <= bb[0] else (bb, ba)
    tol = gutter if gutter is not None else ROW_GUTTER_TOL(width)
    return (hi[0] - lo[2]) <= tol


def wrap_candidate(prev, ln, med_h: float, width: float) -> bool:
    """Grid-first wrap candidacy: same column, next row(s), x within measure."""
    if int(getattr(prev, "grid_col", -1)) < 0 or int(getattr(ln, "grid_col", -1)) < 0:
        return False
    if int(getattr(prev, "grid_col", -1)) != int(getattr(ln, "grid_col", -1)):
        return False
    dr = int(getattr(ln, "grid_row", -1)) - int(getattr(prev, "grid_row", -1))
    if dr < 1 or dr > 3:
        return False
    ba, bb = _box(prev), _box(ln)
    gap = bb[1] - ba[3]
    # Same cap as the legacy wrap gate: a 20pt gulf at 11pt leading is
    # a new paragraph, never a wrap (03h p6 'components.' fusion).
    # The grid contributes column + row-step, not a looser pitch.
    if not ROW_VGAP_MIN_TOL(med_h) <= gap <= ROW_VGAP_MAX_TOL(med_h):
        return False
    return (ba[0] - ROW_ADJ_LEFT_TOL(width) <= bb[0]
            <= ba[2] + ROW_ADJ_RIGHT_TOL(width))


def stacked_pair(a, b, med_h: float) -> bool:
    """Grid-first stacked test: consecutive rows, x-overlap of narrow side."""
    if int(getattr(a, "grid_row", -1)) < 0 or int(getattr(b, "grid_row", -1)) < 0:
        return False
    lo, hi = (a, b) if _box(a)[1] <= _box(b)[1] else (b, a)
    ba, bb = _box(lo), _box(hi)
    if abs(int(getattr(hi, "grid_row", -1)) - int(getattr(lo, "grid_row", -1))) > 2:
        return False
    if not (-STACK_TOUCH_FACTOR(med_h)
            <= bb[1] - ba[3]
            <= STACK_GAP_TOL(med_h)):
        return False
    narrow = min(ba[2] - ba[0], bb[2] - bb[0])
    if narrow <= 0:
        return False
    return min(ba[2], bb[2]) - max(ba[0], bb[0]) >= ROW_XOVERLAP_TOL(narrow)


def grid_block_break(prev, ln, med_h: float) -> bool:
    """Grid-first block-break test for segment bucket grouping.

    True when placement alone splits the paragraph: different grid
    columns (a vote-band/grid-band seam), a row jump with no rows in
    between (>3), or a vertical gulf (>2 line pitches). Same-band
    y-overlapping lines never break here (wrap around art is the old
    y-overlap branch's call). Unplaced lines never break here.
    """
    try:
        pc, lc = int(getattr(prev, "grid_col", -1)), int(getattr(ln, "grid_col", -1))
        pr, lr = int(getattr(prev, "grid_row", -1)), int(getattr(ln, "grid_row", -1))
    except Exception:
        return False
    if pc < 0 or lc < 0 or pr < 0 or lr < 0:
        return False
    ba, bb = _box(prev), _box(ln)
    if min(ba[3], bb[3]) - max(ba[1], bb[1]) > 0:
        return False
    if pc != lc:
        return True
    if lr - pr > GRID_ROW_BREAK_COUNT:
        return True
    return bb[1] - ba[3] > grid_row_break(med_h)
