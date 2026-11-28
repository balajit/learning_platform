"""Tall-cell vertical spans for unruled columns over section rows.

Print sometimes draws one tall cell where the lattice holds a column
of section rows (an unruled legend beside ruled sections). The fence
holds all the ink in the top cell with empty ghosts below. These pins
cover the span rule with synthetic geometry only: a top-inked run of
empties spans down iff print draws no divider across the column over
the covered rows. No sizes, no counts, no per-table knowledge.
New-behavior pins only — existing tests/fixtures untouched.
"""
import sys
from types import SimpleNamespace

sys.path.insert(0, "src")

from learning_platform.pipeline.document.tables import (  # noqa: E402
    tall_cell_spans,
)


def _row(y0, y1, x1=100.0, cells=None):
    if cells is None:
        cells = [(0.0, y0, 50.0, y1), (50.0, y0, x1, y1)]
    return SimpleNamespace(bbox=(0.0, y0, x1, y1), cells=list(cells))


def _table(rows, box=(0.0, 0.0, 100.0, 400.0)):
    return SimpleNamespace(rows=list(rows), bbox=tuple(box))


def _rect(x0, y, x1, th=1.0):
    return ("re", SimpleNamespace(x0=x0, y0=y, x1=x1, y1=y + th))


def _page(*drawings):
    return SimpleNamespace(
        get_drawings=lambda: [{"items": list(d)} for d in drawings])


def _grid(nrows, inked):
    lg = []
    for r in range(nrows):
        lg.append([[1] if (r, c) in inked else [] for c in range(2)])
    return lg


def test_tall_column_spans_over_unruled_run():
    rows = [_row(0, 100), _row(100, 200), _row(200, 300), _row(300, 400)]
    out = tall_cell_spans(_table(rows), [], _grid(4, {(0, 1)}),
                          _page([_rect(0, 0, 100)]))
    assert out == [(0, 1, 4)]


def test_ruling_across_column_vetoes():
    rows = [_row(0, 100), _row(100, 200), _row(200, 300), _row(300, 400)]
    out = tall_cell_spans(_table(rows), [], _grid(4, {(0, 1)}),
                          _page([_rect(0, 0, 100),
                                 _rect(50, 250, 100)]))
    assert out == []


def test_short_tick_inside_column_never_divides():
    # Fraction bars and ticks are content, not structure.
    rows = [_row(0, 100), _row(100, 200), _row(200, 300), _row(300, 400)]
    out = tall_cell_spans(_table(rows), [], _grid(4, {(0, 1)}),
                          _page([_rect(0, 0, 100),
                                 _rect(60, 250, 70)]))
    assert out == [(0, 1, 4)]


def test_touching_segments_union_into_a_divider():
    # A per-cell divider still divides: joints merge exactly.
    rows = [_row(0, 100), _row(100, 200), _row(200, 300), _row(300, 400)]
    out = tall_cell_spans(_table(rows), [], _grid(4, {(0, 1)}),
                          _page([_rect(0, 0, 100),
                                 _rect(50, 250, 75),
                                 _rect(75, 250, 100)]))
    assert out == []


def test_gapped_dashes_never_merge():
    rows = [_row(0, 100), _row(100, 200), _row(200, 300), _row(300, 400)]
    out = tall_cell_spans(_table(rows), [], _grid(4, {(0, 1)}),
                          _page([_rect(0, 0, 100),
                                 _rect(50, 250, 70),
                                 _rect(80, 250, 100)]))
    assert out == [(0, 1, 4)]


def test_frame_border_is_not_a_divider():
    rows = [_row(0, 100), _row(100, 200), _row(200, 300), _row(300, 400)]
    out = tall_cell_spans(_table(rows), [], _grid(4, {(0, 1)}),
                          _page([_rect(0, 399.5, 100)]))
    assert out == [(0, 1, 4)]


def test_middle_only_rule_does_not_block_other_column():
    rows = [_row(0, 100), _row(100, 200), _row(200, 300), _row(300, 400)]
    out = tall_cell_spans(_table(rows), [], _grid(4, {(0, 1)}),
                          _page([_rect(0, 150, 50)]))
    assert out == [(0, 1, 4)]


def test_ink_below_stops_the_run():
    rows = [_row(0, 100), _row(100, 200), _row(200, 300), _row(300, 400)]
    out = tall_cell_spans(_table(rows), [],
                          _grid(4, {(0, 1), (2, 1)}),
                          _page([_rect(0, 0, 100)]))
    assert out == [(0, 1, 2), (2, 1, 2)]


def test_fully_empty_column_never_spans():
    rows = [_row(0, 100), _row(100, 200)]
    out = tall_cell_spans(_table(rows), [], _grid(2, set()),
                          _page([_rect(0, 0, 100)]))
    assert out == []


def test_no_page_never_spans():
    rows = [_row(0, 100), _row(100, 200)]
    out = tall_cell_spans(_table(rows), [], _grid(2, {(0, 1)}), None)
    assert out == []


def test_degenerate_boxes_skip_safely():
    rows = [_row(0, 100), SimpleNamespace(bbox=(0, 0, 0, 0), cells=[])]
    out = tall_cell_spans(_table(rows), [], _grid(2, {(0, 1)}),
                          _page([_rect(0, 0, 100)]))
    assert out == []


def test_overlapping_bands_with_unruled_tall_column():
    # The p03 Table D shape: a full-width top row shadowing narrow
    # section rows, middle-only dividers, one tall unruled column.
    rows = [
        _row(0, 100, x1=200.0,
             cells=[(0.0, 0, 100.0, 100), (100.0, 0, 200.0, 100)]),
        _row(100, 500, x1=200.0,
             cells=[(0.0, 100, 100.0, 500), (100.0, 100, 200.0, 500)]),
        SimpleNamespace(bbox=(0.0, 100, 100.0, 300.0),
                        cells=[(0.0, 100, 50.0, 300.0),
                               (50.0, 100, 100.0, 300.0)]),
        SimpleNamespace(bbox=(0.0, 300, 100.0, 500.0),
                        cells=[(0.0, 300, 50.0, 500.0),
                               (50.0, 300, 100.0, 500.0)]),
    ]
    lg = [[[1], [1]], [[1], [1]], [[1], []], [[1], []]]
    out = tall_cell_spans(_table(rows, box=(0.0, 0.0, 200.0, 500.0)),
                          [], lg,
                          _page([_rect(0, 0, 200),
                                 _rect(0, 99, 200),
                                 _rect(0, 300, 100),
                                 _rect(0, 499.5, 200)]))
    assert out == [(1, 1, 3)]
