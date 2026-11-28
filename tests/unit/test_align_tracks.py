"""Step-2 pins, migrated to the common splitter + scaffolding contract.

`_split_cell` (axis="x") is fully pinned (candidate item lists
observable, no mutation anywhere). `_split_cell_columns` asserts the
scaffolding contract: always False with the block bit-identical.
Firing (write-back) arrives in Step 4; representation (in-cell ordered
items) is confirmed at the Step 3 gate.
"""

import sys
from types import SimpleNamespace

sys.path.insert(0, "src")
sys.path.insert(0, "tests/unit")
sys.path.insert(0, "tests/unit/fixtures")

import irregular_spaced_matrixed as F  # noqa: E402

from learning_platform.pipeline.document.grid import (  # noqa: E402
    build_page_grid,
)
from learning_platform.pipeline.document.models import (  # noqa: E402
    Line,
    MatrixedGroup,
    Span,
)
from learning_platform.pipeline.document.table_builder import (  # noqa: E402
    _split_cell,
    _split_cell_columns,
)

WIDTH = 600.0


def _mk(text, x0, y0, x1, y1):
    return Line(spans=[Span(text=text)], bbox=(x0, y0, x1, y1))


def _mkw(t1, x0, x1, t2, x2, x3, y0, y1):
    return Line(spans=[Span(text=t1 + " " + t2, bbox=(x0, y0, x3, y1),
                            word_boxes=[[t1, x0, y0, x1, y1],
                                         [t2, x2, y0, x3, y1]])],
                bbox=(x0, y0, x3, y1))


def _block(x_bands, grid_rows, lines, row_bands=None):
    mg = MatrixedGroup(bbox=(x_bands[0][0], 100.0, x_bands[-1][1], 320.0),
                       x_bands=[tuple(x) for x in x_bands],
                       grid_rows=list(grid_rows),
                       row_bands=(list(row_bands) if row_bands is not None
                                  else []),
                       cells=[[""] * len(x_bands) for _ in grid_rows])
    return SimpleNamespace(lines=list(lines), matrixed_group=mg,
                           grid_row0=0, grid_row1=len(grid_rows) - 1)


def _snap(b):
    mg = b.matrixed_group
    return ([list(r) for r in mg.cells], list(mg.grid_rows),
            [tuple(x) for x in mg.x_bands], list(mg.row_bands or []),
            list(mg.row_spans or []),
            [(int(ln.grid_row), ln.text, tuple(float(v) for v in ln.bbox))
             for ln in b.lines])


# --- pure helper: splits (new common splitter, axis=x) ---

def test_side_by_side_pair_splits():
    lns = [_mkw("alpha", 80, 112, "beta", 116, 160, 118, 132),
           _mkw("gamma", 200, 244, "delta", 248, 284, 118, 132)]
    items = _split_cell(lns, (78.0, 100.0, 292.0, 320.0), width=WIDTH,
                        axis="x")
    assert items is not None and len(items) == 2
    assert [ln.text for ln in items[0]] == ["alpha beta"]
    assert [ln.text for ln in items[1]] == ["gamma delta"]


def test_coinciding_divider_supports_split():
    lns = [_mkw("alpha", 80, 112, "beta", 116, 160, 118, 132),
           _mkw("gamma", 200, 244, "delta", 248, 284, 118, 132)]
    # Vertical author-drawn divider in the gap between the bands.
    items = _split_cell(lns, (78.0, 100.0, 292.0, 320.0),
                        v_runs=[(178.0, 100.0, 178.5, 320.0)],
                        width=WIDTH, axis="x")
    assert items is not None and len(items) == 2


def test_crossing_divider_vetoes_split():
    lns = [_mkw("alpha", 80, 112, "beta", 116, 160, 118, 132),
           _mkw("gamma", 200, 244, "delta", 248, 284, 118, 132)]
    # Divider through the first band's ink contradicts the verdict.
    assert _split_cell(lns, (78.0, 100.0, 292.0, 320.0),
                       v_runs=[(100.0, 100.0, 100.5, 320.0)],
                       width=WIDTH, axis="x") is None


# --- pure helper: pools ---

def test_single_line_pools():
    assert _split_cell([_mk("solo", 80.0, 120.0, 150.0, 132.0)],
                       (78.0, 100.0, 292.0, 320.0),
                       width=WIDTH, axis="x") is None


def test_overlapping_pair_pools():
    lns = [_mkw("one", 80, 110, "1", 114, 180, 118, 132),
           _mkw("two", 85, 115, "2", 119, 190, 118, 132)]
    assert _split_cell(lns, (78.0, 100.0, 292.0, 320.0),
                       width=WIDTH, axis="x") is None


def test_escaping_band_pools():
    lns = [_mkw("in", 80, 100, "here", 104, 150, 118, 132),
           _mkw("out", 400, 430, "there", 434, 470, 118, 132)]
    assert _split_cell(lns, (78.0, 100.0, 292.0, 320.0),
                       width=WIDTH, axis="x") is None


def test_degenerate_inputs_pool():
    assert _split_cell([], (78.0, 100.0, 292.0, 320.0),
                       axis="x") is None
    assert _split_cell([_mk("a", 80.0, 120.0, 150.0, 132.0),
                        _mk("b", 200.0, 120.0, 270.0, 132.0)],
                       (292.0, 100.0, 78.0, 320.0), axis="x") is None


def test_shared_verdict_shape_on_fixture_cell():
    # White-box documentation of what the shared logic sees (shared
    # logic, not the step): band count on a two-stream cell geometry.
    boxes = [(80.0, 120.0, 150.0, 132.0), (200.0, 120.0, 270.0, 132.0)]
    g = build_page_grid(boxes, WIDTH)
    assert len(g.col_bands) >= 2
    assert len(g.col_id) == 2


def test_shared_gap_override_and_fallback():
    from learning_platform.pipeline.document.grid import column_bands
    boxes = [(80.0, 120.0, 150.0, 132.0), (200.0, 120.0, 270.0, 132.0)]
    default = column_bands(boxes, WIDTH)
    assert column_bands(boxes, WIDTH, gap=None) == default
    assert column_bands(boxes, WIDTH, gap=3.0 * 4.0) == default
    # Unusable gap falls back to the page rule, never crashes.
    assert column_bands(boxes, WIDTH, gap="wide") == default


def test_local_column_grouping_uses_observed_gutters():
    from learning_platform.pipeline.document.grid import column_bands

    boxes = [(80.0, 120.0, 150.0, 132.0), (200.0, 120.0, 270.0, 132.0)]
    assert len(column_bands(boxes, WIDTH, local=True)) == 2


# --- block-level scaffolding: always False, bit-identical ---

def _mklines(dicts):
    out = []
    for d in dicts:
        x0, y0, x1, y1 = d["bbox"]
        out.append(Line(spans=[Span(text=d["text"])],
                        bbox=(x0, y0, x1, y1)))
    return out


def test_block_scaffolding_holds_on_fixture():
    lns = _mklines(F.lines())
    for ln, st in zip(lns, [0, 0, 1, 1, 1, 1, 2, 2, 2, 0, 0, 0, 1, 2]):
        ln.grid_row = st
    b = _block(list(F.X_BANDS), [0, 1, 2], lns,
               row_bands=[(100.0, 170.0), (170.0, 250.0), (250.0, 320.0)])
    before = _snap(b)
    assert _split_cell_columns(b, [], width=WIDTH) is False
    assert _snap(b) == before


def _pair_lines():
    from learning_platform.pipeline.document.models import Line, Span

    def _w(text, words, x0, y0, x3, y1):
        return Line(spans=[Span(text=text, bbox=(x0, y0, x3, y1),
                                word_boxes=[[wt, float(wx0), float(y0),
                                             float(wx1), float(y1)]
                                            for wt, wx0, wx1 in words])],
                    bbox=(x0, y0, x3, y1))

    a = _w("alpha beta", [("alpha", 80, 112), ("beta", 116, 160)],
           80, 118, 160, 132)
    b = _w("gamma delta", [("gamma", 200, 244), ("delta", 248, 284)],
           200, 118, 284, 132)
    for ln in (a, b):
        ln.grid_row = 0
    return [a, b]


def test_block_guards_reject_degenerate():
    lns = _pair_lines()
    good = _block([(70.0, 300.0), (300.0, 520.0)], [0], lns,
                  row_bands=[(100.0, 320.0)])
    # Bad group bbox.
    good.matrixed_group.bbox = (0.0, 0.0, 0.0, 0.0)
    assert _split_cell_columns(good, [], width=WIDTH) is False
    # Unreadable group bbox.
    good.matrixed_group.bbox = None
    assert _split_cell_columns(good, [], width=WIDTH) is False
    # Malformed band entry (not a pair).
    good.matrixed_group.bbox = (70.0, 100.0, 520.0, 320.0)
    good.matrixed_group.x_bands = [(70.0, 100.0, 300.0)]
    assert _split_cell_columns(good, [], width=WIDTH) is False
    # Non-iterable band entry.
    good.matrixed_group.x_bands = [(70.0, 300.0), 5]
    assert _split_cell_columns(good, [], width=WIDTH) is False
    # Empty band list.
    good.matrixed_group.x_bands = []
    assert _split_cell_columns(good, [], width=WIDTH) is False
    # Non-list row ids: falls back to the group bbox and still splits.
    good.matrixed_group.x_bands = [(70.0, 300.0), (300.0, 520.0)]
    good.matrixed_group.grid_rows = 7
    assert _split_cell_columns(good, [], width=WIDTH) is True
    assert (0, 0, 0) in good.matrixed_group.cell_items
    # Empty line set with a group present.
    empty = _block([(70.0, 300.0), (300.0, 520.0)], [0], [],
                   row_bands=[(100.0, 320.0)])
    assert _split_cell_columns(empty, [], width=WIDTH) is False


def test_block_skips_junk_lines_but_splits():
    from types import SimpleNamespace as _NS
    lns = _pair_lines()
    junk = [_NS(text="   ", bbox=(80.0, 120.0, 150.0, 132.0),
                grid_row=0),
            _NS(text="badrow", bbox=(80.0, 120.0, 150.0, 132.0),
                grid_row="zz"),
            _NS(grid_row=0),
            _NS(text="unreadable", bbox=None, grid_row=0),
            _NS(text="flat", bbox=(80.0, 120.0, 80.0, 132.0),
                grid_row=0)]
    b = _block([(70.0, 300.0), (300.0, 520.0)], [0],
               lns + junk, row_bands=[(100.0, 320.0)])
    assert _split_cell_columns(b, [], width=WIDTH) is True
    got = sorted(tuple(ln.text for ln in v)
                 for v in b.matrixed_group.cell_items.values())
    assert got == [("alpha beta",), ("gamma delta",)]


def test_block_misaligned_row_falls_back_to_group_bbox():
    solo = _pair_lines()[0]
    solo.grid_row = 99  # stamp absent from grid_rows
    b = _block([(70.0, 300.0), (300.0, 520.0)], [0], [solo],
               row_bands=[(100.0, 320.0)])
    before = _snap(b)
    assert _split_cell_columns(b, [], width=WIDTH) is False
    assert _snap(b) == before


def test_block_rebuilds_non_dict_store():
    b = _block([(70.0, 300.0), (300.0, 520.0)], [0], _pair_lines(),
               row_bands=[(100.0, 320.0)])
    b.matrixed_group.cell_items = ["not", "a", "dict"]
    assert _split_cell_columns(b, [], width=WIDTH) is True
    assert isinstance(b.matrixed_group.cell_items, dict)


def test_block_per_cell_exception_keeps_others(monkeypatch):
    import learning_platform.pipeline.document.table_builder as _tb
    calls = {"n": 0}

    def _boom(*a, **k):
        calls["n"] += 1
        raise RuntimeError("cell blew up")

    monkeypatch.setattr(_tb, "_split_cell", _boom)
    b = _block([(70.0, 300.0), (300.0, 520.0)], [0], _pair_lines(),
               row_bands=[(100.0, 320.0)])
    before = _snap(b)
    assert _split_cell_columns(b, [], width=WIDTH) is False
    assert _snap(b) == before
    assert b.matrixed_group.cell_items == {}
    assert calls["n"] >= 1


def test_block_scaffolding_degenerate():
    b = SimpleNamespace(lines=[], matrixed_group=None)
    assert _split_cell_columns(b, [], width=WIDTH) is False
    lns = [_mk("solo", 80.0, 120.0, 150.0, 132.0)]
    ln = lns[0]
    ln.grid_row = 0
    b2 = _block([F.X_BANDS[0]], [0], lns, row_bands=[(100.0, 320.0)])
    before = _snap(b2)
    assert _split_cell_columns(b2, [], width=WIDTH) is False
    assert _snap(b2) == before


def test_scaffolding_preserves_inferred_group_untouched():
    # F2/F3 preservation: rule-verified and inferred groups keep every
    # record (inferred flag, spans, rule segments, stamps) bit-identical.
    for inferred in (False, True):
        lns = _mklines(F.lines())
        for ln, st in zip(lns, [0, 0, 1, 1, 1, 1, 2, 2, 2, 0, 0, 0, 1, 2]):
            ln.grid_row = st
        b = _block(list(F.X_BANDS), [0, 1, 2], lns,
                   row_bands=[(100.0, 170.0), (170.0, 250.0),
                              (250.0, 320.0)])
        b.matrixed_group.inferred = inferred
        b.matrixed_group.cell_spans = [(0, 0, 2)]
        b.matrixed_group.row_spans = [(1, 1, 2)]
        b.matrixed_group.rule_segments = [(90.0, 150.0, 300.0, 1.0)]
        before = (_snap(b), b.matrixed_group.inferred,
                  list(b.matrixed_group.cell_spans),
                  list(b.matrixed_group.row_spans),
                  list(b.matrixed_group.rule_segments))
        assert _split_cell_columns(
            b, [(90.0, 150.0, 300.0, 1.0)], width=WIDTH) is False
        assert (_snap(b), b.matrixed_group.inferred,
                list(b.matrixed_group.cell_spans),
                list(b.matrixed_group.row_spans),
                list(b.matrixed_group.rule_segments)) == before
