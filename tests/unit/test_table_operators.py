"""Operator unit pins: expansion helper, phantom-row collapse,
multi-lane census. All expectations hand-derived from the geometry
given (containment is boolean; row validity is boxes-or-ink).
"""
import sys

sys.path.insert(0, "src")
sys.path.insert(0, "tests/unit")
sys.path.insert(0, "tests/unit/fixtures")

from types import SimpleNamespace  # noqa: E402

from learning_platform.pipeline.document.models import (  # noqa: E402
    Line,
    Span,
)
from learning_platform.pipeline.document.resolve import (  # noqa: E402
    _center_in_box,
    _expand_box_for_withheld,
)
from learning_platform.pipeline.document.table_builder import (  # noqa: E402
    audit_ink,
    snapshot_ink,
)
from learning_platform.pipeline.document.tables import (  # noqa: E402
    assign_cells,
)


def _mk(text, bbox):
    return Line(spans=[Span(text=text,
                            bbox=tuple(float(v) for v in bbox))],
                bbox=tuple(float(v) for v in bbox))


def test_center_in_box_matches_homing_idiom():
    assert _center_in_box((129.9, 199.8, 208.1, 210.9),
                          (87.2, 180.2, 200.2, 374.7)) is True
    assert _center_in_box((500.0, 500.0, 580.0, 512.0),
                          (87.2, 180.2, 200.2, 374.7)) is False
    assert _center_in_box((80.0, 118.0, 160.0), (70, 100, 300, 150)) \
        is False  # malformed box never admits


def test_expand_box_reaches_touching_ink_only():
    overhang = _mk("Prefix Symbol", (129.9, 199.8, 208.1, 210.9))
    inside = _mk("Factor", (93.1, 199.8, 121.2, 210.9))
    far = _mk("elsewhere", (500.0, 500.0, 580.0, 512.0))
    grown = _expand_box_for_withheld((87.2, 180.2, 200.2, 374.7),
                                     [inside, overhang, far], 0.9)
    assert grown[0] == 87.2 and grown[1] == 180.2
    assert grown[2] == 208.1 and grown[3] == 374.7
    # Far ink (no intersection) never moves the box: no invention.
    assert _expand_box_for_withheld((87.2, 180.2, 200.2, 374.7),
                                    [far], 0.9) == \
        (87.2, 180.2, 200.2, 374.7)
    # Fully inside ink is already covered: fixed point, no growth.
    assert _expand_box_for_withheld((87.2, 180.2, 200.2, 374.7),
                                    [inside], 0.9) == \
        (87.2, 180.2, 200.2, 374.7)


def _region(rows):
    return {"table": SimpleNamespace(rows=[
        SimpleNamespace(bbox=r[0], cells=r[1]) for r in rows])}


def test_collapse_drops_shadowed_inkless_trailing_rows():
    # The UNIT SYMBOLS detector shape, hand-traced: row0 spans the
    # full band (first-match homing serves it everything); rows 1-2
    # are strictly inside it with partial boxes and no ink — they can
    # never fill, so they are phantoms, not rows.
    r0 = ((87.2, 180.2, 200.2, 246.5),
          [[87.2, 180.2, 124.2, 246.5], [124.2, 180.2, 200.2, 196.8]])
    r1 = ((87.2, 196.8, 200.2, 213.4), [None, [124.2, 196.8, 200.2, 213.4]])
    r2 = ((87.2, 213.4, 200.2, 229.9), [None, [124.2, 213.4, 200.2, 229.9]])
    lines = [_mk("aa", (90, 182, 110, 190)),
             _mk("bb", (130, 182, 160, 190))]
    grid, line_grid, done = assign_cells(_region([r0, r1, r2]), lines)
    assert len(grid) == 1  # phantom rows gone, ink untouched
    assert sorted(ln.text for row in line_grid for cell in row
                  for ln in cell) == ["aa", "bb"]
    assert len(done) == 2


def test_collapse_keeps_disjoint_inkless_rows():
    # Same boxes missing, but bands escape all earlier bands: fillable
    # in principle, so kept (emptiness needs ruling evidence, which
    # only the compare stage judges).
    r0 = ((87.2, 180.2, 200.2, 196.8),
          [[87.2, 180.2, 124.2, 196.8], [124.2, 180.2, 200.2, 196.8]])
    r1 = ((87.2, 196.8, 200.2, 213.4), [])
    lines = [_mk("aa", (90, 182, 110, 190))]
    grid, _line_grid, _done = assign_cells(_region([r0, r1]), lines)
    assert len(grid) == 2


def test_collapse_keeps_ruled_empty_rows():
    r0 = ((87.2, 180.2, 200.2, 196.8),
          [[87.2, 180.2, 124.2, 196.8], [124.2, 180.2, 200.2, 196.8]])
    r1 = ((87.2, 196.8, 200.2, 213.4),
          [[87.2, 196.8, 124.2, 213.4], [124.2, 196.8, 200.2, 213.4]])
    lines = [_mk("aa", (90, 182, 110, 190))]
    grid, _line_grid, _done = assign_cells(_region([r0, r1]), lines)
    assert len(grid) == 2  # boxes without ink are ruled cells, kept
    assert grid[1] == ["", ""]


def test_order_drift_flagged_sorted_clean_ties_skipped():
    from learning_platform.pipeline.document.table_builder import (
        snapshot_ink as _snap,
    )
    a = _mk("first", (80, 118, 150, 132))
    b = _mk("second", (80, 136, 150, 148))
    a.stream_index, b.stream_index = 5, 3
    rep = audit_ink(_snap([a, b]), {(0, 0): [a, b]},
                    boxes={(0, 0): (70.0, 100.0, 300.0, 160.0)},
                    universe=[(0, 0)])
    assert rep["order_drift"] == [{"at": (0, 0), "n": 2}]
    assert rep["clean"] is True  # arrangement doubt, not ink loss
    a.stream_index, b.stream_index = 3, 5
    rep = audit_ink(_snap([a, b]), {(0, 0): [a, b]})
    assert rep["order_drift"] == []
    a.stream_index = b.stream_index = 7
    rep = audit_ink(_snap([a, b]), {(0, 0): [a, b]})
    assert rep["order_drift"] == []  # ties undecidable, never flagged


def test_vertical_runs_need_three_aligned_points():
    rows = [_mk("=", (170, 110 + i * 30, 178, 122 + i * 30))
            for i in range(5)]
    before = snapshot_ink(rows)
    rep = audit_ink(before, {(0, 0): rows},
                    boxes={(0, 0): (160.0, 100.0, 190.0, 260.0)},
                    universe=[(0, 0)])
    assert rep["vertical_runs"] == [{"x": 170.0, "char": "=",
                                     "n": 5, "span": 120.0}]
    assert rep["clean"] is True  # recorded, never judged
    pair = [_mk("=", (170, 110, 178, 122)),
            _mk("=", (170, 140, 178, 152))]
    rep = audit_ink(snapshot_ink(pair), {(0, 0): pair})
    assert rep["vertical_runs"] == []  # two points always align
    mixed = [_mk("=", (170, 110, 178, 122)),
             _mk("-", (170, 140, 178, 152)),
             _mk("=", (170, 170, 178, 182))]
    rep = audit_ink(snapshot_ink(mixed), {(0, 0): mixed})
    assert rep["vertical_runs"] == []  # mixed chars, no run


def test_vertical_runs_see_embedded_spans():
    from learning_platform.pipeline.document.models import Line as _L
    from learning_platform.pipeline.document.models import Span as _S
    # Separator glyphs riding inside mashed multi-span lines (the A1
    # legend shape): span granularity still finds the column.
    lines = []
    for i in range(4):
        y0 = 100.0 + i * 30.0
        lines.append(_L(
            spans=[_S(text="item", bbox=(90.0, y0, 150.0, y0 + 12.0)),
                   _S(text="=", bbox=(170.0, y0, 178.0, y0 + 12.0)),
                   _S(text="val", bbox=(190.0, y0, 230.0, y0 + 12.0))],
            bbox=(90.0, y0, 230.0, y0 + 12.0)))
    rep = audit_ink(snapshot_ink(lines), {(0, 0): lines})
    assert rep["vertical_runs"] == [{"x": 170.0, "char": "=",
                                     "n": 4, "span": 90.0}]


def test_cell_counts_census():
    a = _mk("one", (80, 118, 150, 132))
    b = _mk("two", (80, 136, 150, 148))
    c = _mk("three", (200, 118, 270, 132))
    rep = audit_ink(snapshot_ink([a, b, c]),
                    {(0, 0): [a, b], (0, 1): [c]})
    assert rep["cell_counts"] == {"(0, 0)": 2, "(0, 1)": 1}
def test_multi_lane_cell_flagged_single_lane_clean():
    pair = [_mk("hertz,", (312.8, 183.3, 337.7, 194.3)),
            _mk("Hz", (373.3, 183.3, 387.4, 194.3))]
    before = snapshot_ink(pair)
    rep = audit_ink(before, {(0, 1): pair},
                    boxes={(0, 1): (300.0, 180.0, 400.0, 196.0)},
                    universe=[(0, 1)])
    assert rep["clean"] is True  # single address, ink conserved
    assert rep["multi_lane"] == [{"at": (0, 1), "lanes": 2,
                                  "xs": [312.8, 373.3]}]
    stack = [_mk("alpha beta", (80, 118, 160, 132)),
             _mk("gamma delta", (80, 136, 160, 148))]
    rep = audit_ink(snapshot_ink(stack), {(0, 0): stack},
                    boxes={(0, 0): (70.0, 100.0, 300.0, 160.0)},
                    universe=[(0, 0)])
    assert rep["multi_lane"] == []
    assert rep["clean"] is True
