"""Step 4 pins: write-back with atomicity (no shatter, no relocation).

`_split_cell_columns` stores ordered sub-cell items keyed by explicit
box numbers (grid_row, band, sub_index) on the group. Pooled cells get
no entry (absence = pooled). Grid dims, stamps, bands, spans records:
byte-identical. These tests fail until write-back lands (TDD).
"""

import sys
from types import SimpleNamespace

sys.path.insert(0, "src")
sys.path.insert(0, "tests/unit")
sys.path.insert(0, "tests/unit/fixtures")

import matrixed_cell_battery as B  # noqa: E402
import pytest  # noqa: E402

from learning_platform.pipeline.document.models import (  # noqa: E402
    Line,
    MatrixedGroup,
    Span,
)
from learning_platform.pipeline.document.table_builder import (  # noqa: E402
    _split_cell_columns,
)

WIDTH = 600.0


def _mk(text, x0, y0, x1, y1, role="none", words=None):
    wb = []
    if words:
        for wt, wx0, wx1 in words:
            wb.append([wt, float(wx0), float(y0), float(wx1), float(y1)])
    return Line(spans=[Span(text=text, bbox=(x0, y0, x1, y1),
                            script_role=role, word_boxes=wb)],
                bbox=(x0, y0, x1, y1))


def _block(x_bands, grid_rows, lines, row_bands):
    mg = MatrixedGroup(bbox=(x_bands[0][0], 100.0, x_bands[-1][1], 320.0),
                       x_bands=[tuple(x) for x in x_bands],
                       grid_rows=list(grid_rows),
                       row_bands=list(row_bands),
                       cells=[[""] * len(x_bands) for _ in grid_rows])
    return SimpleNamespace(lines=list(lines), matrixed_group=mg)


def _pair_block():
    a = _mk("alpha beta", 80, 118, 160, 132,
            words=[("alpha", 80, 112), ("beta", 116, 160)])
    b = _mk("gamma delta", 200, 118, 284, 132,
            words=[("gamma", 200, 244), ("delta", 248, 284)])
    solo = _mk("solo entry here", 80, 168, 200, 180,
               words=[("solo", 80, 110), ("entry", 114, 150),
                      ("here", 154, 200)])
    for ln in (a, b):
        ln.grid_row = 0
    solo.grid_row = 1
    return _block([(70.0, 300.0)], [0, 1], [a, b, solo],
                  [(100.0, 150.0), (150.0, 200.0)]), (a, b, solo)


def _snap(b):
    mg = b.matrixed_group
    return ([list(r) for r in mg.cells], list(mg.grid_rows),
            [tuple(x) for x in mg.x_bands], list(mg.row_bands or []),
            list(mg.row_spans or []),
            [(int(ln.grid_row), ln.text, tuple(float(v) for v in ln.bbox))
             for ln in b.lines])


def test_writeback_stores_numbered_items():
    b, _trio = _pair_block()
    assert _split_cell_columns(b, [], width=WIDTH) is True
    items = b.matrixed_group.cell_items
    assert (0, 0, 0) in items and (0, 0, 1) in items
    assert [ln.text for ln in items[(0, 0, 0)]] == ["alpha beta"]
    assert [ln.text for ln in items[(0, 0, 1)]] == ["gamma delta"]
    assert not any(k[0] == 1 for k in items)  # pooled: no entry


def test_writeback_conserves_every_line_once():
    b, _ = _pair_block()
    assert _split_cell_columns(b, [], width=WIDTH) is True
    stored = [ln.text for _k, v in
              sorted(b.matrixed_group.cell_items.items()) for ln in v]
    assert stored == ["alpha beta", "gamma delta"]


def test_writeback_no_cross_cell_relocation():
    b, _trio = _pair_block()
    before = {id(ln): (int(ln.grid_row),
                       0 if float(ln.bbox[0]) < 300.0 else -1)
              for ln in b.lines}
    assert _split_cell_columns(b, [], width=WIDTH) is True
    for (r, c, _s), lns in b.matrixed_group.cell_items.items():
        for ln in lns:
            assert before[id(ln)] == (r, c)


def test_writeback_addresses_stable_across_runs():
    b, _ = _pair_block()
    assert _split_cell_columns(b, [], width=WIDTH) is True
    first = {k: [ln.text for ln in v]
             for k, v in b.matrixed_group.cell_items.items()}
    assert _split_cell_columns(b, [], width=WIDTH) is True
    second = {k: [ln.text for ln in v]
              for k, v in b.matrixed_group.cell_items.items()}
    assert first == second


def test_writeback_grid_untouched_except_store():
    b, _ = _pair_block()
    before = _snap(b)
    assert _split_cell_columns(b, [], width=WIDTH) is True
    assert _snap(b) == before


def test_writeback_exception_pools_whole_cell(monkeypatch):
    import learning_platform.pipeline.document.grid as _gridmod

    def _boom(boxes, width, gap=None):
        raise RuntimeError("vector layer down")

    monkeypatch.setattr(_gridmod, "build_page_grid", _boom)
    b, _ = _pair_block()
    before = _snap(b)
    assert _split_cell_columns(b, [], width=WIDTH) is False
    assert _snap(b) == before
    assert getattr(b.matrixed_group, "cell_items", {}) == {}


def test_writeback_nothing_to_split_writes_nothing():
    lns = [_mk("solo", 80.0, 120.0, 150.0, 132.0)]
    lns[0].grid_row = 0
    b = _block([(70.0, 300.0)], [0], lns, [(100.0, 320.0)])
    before = _snap(b)
    assert _split_cell_columns(b, [], width=WIDTH) is False
    assert _snap(b) == before
    assert getattr(b.matrixed_group, "cell_items", {}) == {}


def test_writeback_span_identity():
    b, _trio = _pair_block()
    by_id = {id(ln): ln for ln in b.lines}
    assert _split_cell_columns(b, [], width=WIDTH) is True
    for _k, v in b.matrixed_group.cell_items.items():
        for ln in v:
            assert by_id.get(id(ln)) is ln  # identical objects, order kept
    assert [ln.text for ln in
            b.matrixed_group.cell_items[(0, 0, 0)]] == ["alpha beta"]
    assert [ln.text for ln in
            b.matrixed_group.cell_items[(0, 0, 1)]] == ["gamma delta"]
