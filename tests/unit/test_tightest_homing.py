"""Tightest-band homing pins (assign_cells row selection).

Overlapping row bands — a full-span shadow row plus real ruled
sub-rows (Table A UNIT SYMBOLS detector shape) — home a line to the
smallest band containing its center, never the first match.
First-match starved real sub-rows of their ink (interior H rules +
detector boxes proved them real); the collapse then deleted them as
phantoms. Ties keep detection order, so disjoint bands behave
exactly as before. Expectations hand-derived from the geometry
given, never transcribed from implementation output.
"""
import sys
from pathlib import Path

sys.path.insert(0, "src")

import fitz  # noqa: E402

from learning_platform.pipeline.document.models import (  # noqa: E402
    Line,
    Span,
)
from learning_platform.pipeline.document.tables import (  # noqa: E402
    assign_cells,
)
from types import SimpleNamespace  # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures"


def _mk(text, bbox):
    return Line(spans=[Span(text=text,
                            bbox=tuple(float(v) for v in bbox))],
                bbox=tuple(float(v) for v in bbox))


def _region(rows):
    return {"table": SimpleNamespace(rows=[
        SimpleNamespace(bbox=r[0], cells=r[1]) for r in rows])}


def test_sub_band_lines_home_to_sub_rows_not_shadow():
    # Shadow row0 spans the full band; rows 1-2 are real ruled
    # sub-rows with detector boxes. Lines centered in a sub-band
    # belong to the sub-row (smallest container), not the shadow.
    r0 = ((0, 0, 300, 90),
          [[0, 0, 100, 90], [100, 0, 200, 90], [200, 0, 300, 90]])
    r1 = ((100, 30, 300, 60),
          [[100, 30, 200, 60], [200, 30, 300, 60]])
    r2 = ((100, 60, 300, 90),
          [[100, 60, 200, 90], [200, 60, 300, 90]])
    top = _mk("top", (10, 5, 90, 15))      # shadow-only band
    mid = _mk("mid", (110, 35, 190, 45))   # sub-row 1 band
    low = _mk("low", (210, 65, 290, 75))   # sub-row 2 band
    grid, line_grid, done = assign_cells(
        _region([r0, r1, r2]), [top, mid, low])
    assert len(grid) == 3  # sub-rows hold ink: no collapse
    assert [ln.text for ln in line_grid[0][0]] == ["top"]
    assert [ln.text for ln in line_grid[1][0]] == ["mid"]
    assert [ln.text for ln in line_grid[2][1]] == ["low"]
    assert len(done) == 3  # every line exactly once


def test_shadow_only_band_stays_with_shadow_row():
    r0 = ((0, 0, 300, 90),
          [[0, 0, 100, 90], [100, 0, 200, 90], [200, 0, 300, 90]])
    r1 = ((100, 30, 300, 60),
          [[100, 30, 200, 60], [200, 30, 300, 60]])
    only = _mk("only", (10, 5, 90, 15))
    grid, line_grid, done = assign_cells(_region([r0, r1]), [only])
    assert [ln.text for ln in line_grid[0][0]] == ["only"]
    assert len(done) == 1


def test_exact_edge_tie_keeps_detection_order():
    # cy exactly on the shared edge: both bands contain it and both
    # heights tie, so the first row wins — identical to before.
    r0 = ((0, 0, 100, 20), [[0, 0, 100, 20]])
    r1 = ((0, 20, 100, 40), [[0, 20, 100, 40]])
    edge = _mk("edge", (10, 15, 90, 25))  # cy == 20.0
    grid, line_grid, done = assign_cells(_region([r0, r1]), [edge])
    assert [ln.text for ln in line_grid[0][0]] == ["edge"]
    assert line_grid[1][0] == []


def test_a1_unit_block_recovers_four_ruled_rows():
    # Real print: UNIT SYMBOLS block is 4 ruled rows (interior H
    # rules x287-508 at y196.8/213.4/229.9). The fence must emit
    # all four, every row carrying ink, all 18 lines fenced once.
    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.resolve import resolve_page
    from learning_platform.pipeline.document.segment import (
        clear_furniture_cache,
        segment_page,
    )
    from learning_platform.pipeline.document.models import BlockKind
    clear_furniture_cache()
    doc = fitz.open(str(FIX / "pdfs/a1_p01.pdf"))
    try:
        page = doc[0]
        lay = segment_page(page)
        detect_page(lay, page)
        lay = resolve_page(lay, page)
        tabs = [b for b in lay.blocks_in_order()
                if b.kind == BlockKind.TABLE]
        uni = [t for t in tabs
               if abs(float(t.bbox[0]) - 213.5) < 3.0
               and abs(float(t.bbox[3]) - 246.5) < 3.0]
        assert len(uni) == 1
        t = uni[0]
        assert t.table_rows == 4
        assert all(any(c.strip() for c in row)
                   for row in t.table_cells)
        got = sorted(ln.text for row in t.table_cell_lines
                     for cell in row for ln in cell)
        assert len(got) == 18
        for probe in ("hertz,", "joule,", "kilogram,", "meter,",
                      "newton,", "pascal,", "second,", "watt,"):
            assert any(probe in g for g in got), probe
    finally:
        doc.close()
