"""Word-gap split pins (_split_at_word_gaps + ledger reconciliation).

A drawn interior wall is ink-tight: a wall strictly inside an
inter-word gap is a column boundary the words already honor. A lone
span straddling such a wall splits there (Table A header ``Prefix
Symbol`` at the c1|c2 wall); anything else stands whole and the
ledger records the straddle as overflow. Slices partition the source
exactly (same characters, native boxes); the audit reconciles them
by exact text partition, so no foreign/unowned entries leak.
New-behavior pins only — existing tests/fixtures untouched.
"""
import sys

sys.path.insert(0, "src")
sys.path.insert(0, "tests/unit")

from learning_platform.pipeline.document.models import (  # noqa: E402
    Line,
    Span,
)
from learning_platform.pipeline.document.table_builder import (  # noqa: E402
    audit_ink,
    snapshot_ink,
)
from learning_platform.pipeline.document.tables import (  # noqa: E402
    _split_at_walls,
    _word_slice_pieces,
)


def _span(text, x0, x1, words):
    return Span(text=text, bbox=(x0, 0.0, x1, 10.0),
                word_boxes=[[w, a, 0.0, b, 10.0]
                            for w, a, b in words])


def _line(spans, x0, x1):
    return Line(spans=list(spans), bbox=(x0, 0.0, x1, 10.0))


BOUNDS = [(0, 0.0, 100.0), (1, 100.0, 200.0)]


def test_wall_in_gap_splits_exact_partition():
    sp = _span("Prefix Symbol  ", 120.0, 210.0,
               [("Prefix", 129.9, 154.3), ("Symbol", 164.7, 195.8)])
    bounds = [(0, 87.2, 160.0), (1, 160.0, 208.1)]
    pieces = _word_slice_pieces(sp, bounds)
    assert pieces is not None and len(pieces) == 2
    assert "".join(t for t, _ in pieces) == "Prefix Symbol  "
    assert pieces[0][1][2] < 160.0 < pieces[1][1][0]


def test_wall_through_ink_vetoes():
    # Wall at 150 cuts through "Prefix" ink (129.9-154.3): stand whole.
    sp = _span("Prefix Symbol  ", 120.0, 210.0,
               [("Prefix", 129.9, 154.3), ("Symbol", 164.7, 195.8)])
    assert _word_slice_pieces(sp, [(0, 87.2, 150.0),
                                   (1, 150.0, 208.1)]) is None


def test_runs_boxes_mismatch_vetoes():
    sp = _span("Prefix Symbol  ", 120.0, 210.0,
               [("Prefix", 129.9, 154.3)])
    assert _word_slice_pieces(sp, [(0, 87.2, 160.0),
                                   (1, 160.0, 208.1)]) is None


def test_no_straddle_stands_whole():
    sp = _span("Prefix Symbol  ", 120.0, 150.0,
               [("Prefix", 129.9, 140.0), ("Symbol", 141.0, 150.0)])
    ln = _line([sp], 120.0, 150.0)
    assert _split_at_walls(ln, [[0.0, 100.0], [100.0, 200.0]],
                           2) == [ln]


def test_group_refinement_splits_straddler_only():
    # Two spans grouping to two columns; the c1 span straddles the
    # wall through its gap: only it splits, the settled span stands.
    steady = _span("Factor ", 93.1, 121.2, [("Factor", 93.1, 121.2)])
    stray = _span("Prefix Symbol  ", 129.9, 208.1,
                  [("Prefix", 129.9, 154.3), ("Symbol", 164.7, 195.8)])
    ln = _line([steady, stray], 93.1, 208.1)
    bounds_cells = [[87.2, 0.0, 124.2, 10.0], [124.2, 0.0, 160.0, 10.0],
                    [160.0, 0.0, 208.1, 10.0]]
    out = _split_at_walls(ln, bounds_cells, 3)
    texts = [f.text for f in out]
    assert texts == ["Factor ", "Prefix", " Symbol  "]
    assert "".join(texts) == "Factor Prefix Symbol  "


def test_ledger_reconciles_exact_partition():
    sp = _span("Prefix Symbol  ", 129.9, 208.1,
               [("Prefix", 129.9, 154.3), ("Symbol", 164.7, 195.8)])
    ln = _line([sp], 129.9, 208.1)
    before = snapshot_ink([ln])
    bounds = [(0, 87.2, 160.0), (1, 160.0, 208.1)]
    frags = _split_at_walls(ln, [[87.2, 0.0, 160.0, 10.0],
                                 [160.0, 0.0, 208.1, 10.0]], 2)
    assert len(frags) == 2
    groups = {(0, 1): [frags[0]], (0, 2): [frags[1]]}
    boxes = {(0, 1): (87.2, 0.0, 160.0, 10.0),
             (0, 2): (160.0, 0.0, 208.1, 10.0)}
    rep = audit_ink(before, groups, boxes=boxes,
                    universe=[(0, 1), (0, 2)])
    assert rep["unowned"] == []
    assert rep["foreign"] == []
    assert rep["span_missing"] == []
    assert rep["duplicates"] == []
    assert rep["clean"] is True


def test_ledger_leaves_genuine_foreign_dirty():
    # A fragment from nowhere is still foreign: doubt pools, never
    # laundered — reconciliation only fires on exact partitions.
    sp = _span("elsewhere", 300.0, 350.0, [])
    ln = _line([sp], 300.0, 350.0)
    before = snapshot_ink([_line([_span("here", 0.0, 10.0, [])],
                                 0.0, 10.0)])
    rep = audit_ink(before, {(0, 0): [ln]},
                    boxes={(0, 0): (290.0, 0.0, 360.0, 10.0)},
                    universe=[(0, 0)])
    assert rep["foreign"] != []
    assert rep["clean"] is False
