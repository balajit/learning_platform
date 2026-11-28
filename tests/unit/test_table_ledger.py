"""Ink + position ledger pins (table_builder accounting).

The ledger is report-only: every table-construction phase (lattice
fold, matrixed formation/split/rebuild, rowonly grouping) must
account for every input character (conservation) and preserve every
bbox/text (position — NORTH stays NORTH). Expectations below are
hand-derived from the fixture geometry and the contract (containment
is boolean edge comparison; edge-touching is inside, crossing is
outside), never transcribed from implementation output.
"""
import sys

sys.path.insert(0, "src")
sys.path.insert(0, "tests/unit")
sys.path.insert(0, "tests/unit/fixtures")

import pytest  # noqa: E402

from pathlib import Path  # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures"

from learning_platform.pipeline.document.models import (  # noqa: E402
    Line,
    Span,
)
from learning_platform.pipeline.document.table_builder import (  # noqa: E402
    _matrixed_groups,
    _split_cell_columns,
    audit_ink,
    snapshot_ink,
)


def _mk(text, bbox, words=None):
    wb = []
    if words:
        for wt, wx0, wx1 in words:
            wb.append([wt, float(wx0), float(bbox[1]), float(wx1),
                       float(bbox[3])])
    return Line(spans=[Span(text=text, bbox=tuple(float(v) for v in bbox),
                           word_boxes=wb)],
                bbox=tuple(float(v) for v in bbox))


def _cells(lines, cols=2, rows=1, box=(70.0, 100.0, 300.0, 150.0)):
    groups, boxes, universe = {}, {}, []
    per = (len(lines) + cols * rows - 1) // (cols * rows) or 1
    k = 0
    for ri in range(rows):
        for ci in range(cols):
            chunk = lines[k:k + per]
            k += len(chunk)
            x0 = box[0] + ci * (box[2] - box[0]) / cols
            x1 = box[0] + (ci + 1) * (box[2] - box[0]) / cols
            y0 = box[1] + ri * (box[3] - box[1]) / rows
            y1 = box[1] + (ri + 1) * (box[3] - box[1]) / rows
            groups[(ri, ci)] = chunk
            boxes[(ri, ci)] = (x0, y0, x1, y1)
            universe.append((ri, ci))
    return groups, boxes, universe


def test_clean_assignment_reports_clean():
    a = _mk("alpha beta", (80, 118, 160, 132))
    b = _mk("gamma delta", (200, 118, 284, 132))
    before = snapshot_ink([a, b])
    groups, boxes, universe = _cells([a, b])
    rep = audit_ink(before, groups, boxes=boxes, universe=universe)
    assert rep["clean"] is True
    assert rep["n_in"] == 2 and rep["n_leaves"] == 2
    assert rep["empty"] == []


def test_unowned_line_flagged_with_evidence():
    a = _mk("alpha beta", (80, 118, 160, 132))
    ghost = _mk("far away", (500, 500, 580, 512))
    before = snapshot_ink([a, ghost])
    groups, boxes, universe = _cells([a])
    rep = audit_ink(before, groups, boxes=boxes, universe=universe)
    assert rep["clean"] is False
    assert [u["text"] for u in rep["unowned"]] == ["far away"]
    assert rep["unowned"][0]["bbox"] == [500.0, 500.0, 580.0, 512.0]


def test_duplicate_leaf_in_two_cells_flagged():
    a = _mk("alpha beta", (80, 118, 160, 132))
    before = snapshot_ink([a])
    rep = audit_ink(before, {(0, 0): [a], (0, 1): [a]})
    assert rep["clean"] is False
    # One line owned twice double-counts its spans: both the leaf
    # and its span are reported (same root cause, two pointers).
    assert len(rep["duplicates"]) == 2
    assert {d.get("what", "leaf") for d in rep["duplicates"]} == \
        {"leaf", "span"}


def test_moved_bbox_and_text_flagged():
    a = _mk("alpha beta", (80, 118, 160, 132))
    before = snapshot_ink([a])
    a.bbox = (90, 118, 170, 132)
    rep = audit_ink(before, {(0, 0): [a]})
    assert rep["clean"] is False
    assert len(rep["moved"]) == 1
    a.bbox = (80, 118, 160, 132)
    a.spans[0].text = "alpha BETA"
    rep = audit_ink(before, {(0, 0): [a]})
    assert rep["clean"] is False
    assert len(rep["moved"]) == 1


def test_foreign_leaf_flagged():
    a = _mk("alpha beta", (80, 118, 160, 132))
    stranger = _mk("stranger", (90, 118, 150, 132))
    before = snapshot_ink([a])
    rep = audit_ink(before, {(0, 0): [a, stranger]})
    assert rep["clean"] is False
    # The unknown leaf and its span are both reported (same root
    # cause, two pointers — mirrors the duplicate convention).
    assert [f["text"] for f in rep["foreign"]] == \
        ["stranger", "stranger"]


def test_scattered_fragment_flagged():
    a = _mk("left", (80, 118, 120, 132))
    b = _mk("right", (200, 118, 250, 132))
    before = snapshot_ink([a, b])
    frag = Line(spans=[a.spans[0], b.spans[0]],
                bbox=(80, 118, 250, 132))
    rep = audit_ink(before, {(0, 0): [a, b], (0, 1): [frag]})
    assert rep["clean"] is False
    assert len(rep["scattered"]) == 1


def test_fragment_inside_source_is_not_moved():
    a = _mk("alpha beta", (80, 118, 160, 132))
    before = snapshot_ink([a])
    frag = Line(spans=[a.spans[0]], bbox=(80, 118, 120, 132))
    rep = audit_ink(before, {(0, 0): [frag]})
    assert rep["moved"] == []
    assert rep["unowned"] == []


def test_fragment_escaping_source_flagged():
    a = _mk("alpha beta", (80, 118, 160, 132))
    before = snapshot_ink([a])
    frag = Line(spans=[a.spans[0]], bbox=(70, 100, 300, 150))
    rep = audit_ink(before, {(0, 0): [frag]})
    assert rep["clean"] is False
    assert rep["moved"] and \
        rep["moved"][0].get("what") == "fragment-escape"


def test_span_missing_flagged():
    a = Line(spans=[Span(text="al", bbox=(80, 118, 115, 132)),
                    Span(text="pha", bbox=(119, 118, 160, 132))],
             bbox=(80, 118, 160, 132))
    before = snapshot_ink([a])
    frag = Line(spans=[a.spans[0]], bbox=(80, 118, 115, 132))
    rep = audit_ink(before, {(0, 0): [frag]})
    assert rep["clean"] is False
    assert len(rep["span_missing"]) == 1


def test_overflow_flagged_edge_touching_clean():
    a = _mk("alpha beta", (80, 118, 160, 132))
    before = snapshot_ink([a])
    # Touching the box edge on all sides is containment, not overflow.
    rep = audit_ink(before, {(0, 0): [a]},
                    boxes={(0, 0): (80.0, 118.0, 160.0, 132.0)},
                    universe=[(0, 0)])
    assert rep["overflows"] == [] and rep["clean"] is True
    # One point past any edge is overflow (boolean geometry, no margin).
    a.bbox = (79.9, 118, 160, 132)
    rep = audit_ink(before, {(0, 0): [a]},
                    boxes={(0, 0): (80.0, 118.0, 160.0, 132.0)},
                    universe=[(0, 0)])
    assert len(rep["overflows"]) == 1 and rep["clean"] is False


def test_unboxed_address_flagged_empty_listed_not_violating():
    a = _mk("alpha beta", (80, 118, 160, 132))
    before = snapshot_ink([a])
    rep = audit_ink(before, {(9, 9): [a]}, universe=[(9, 9), (0, 0)])
    assert len(rep["unboxed"]) == 1 and rep["clean"] is False
    assert rep["empty"] == [{"at": (0, 0)}]


def test_empty_cells_do_not_break_clean():
    a = _mk("alpha beta", (80, 118, 160, 132))
    before = snapshot_ink([a])
    groups, boxes, universe = _cells([a], cols=2)
    rep = audit_ink(before, groups, boxes=boxes, universe=universe)
    assert rep["clean"] is True
    assert rep["empty"] == [{"at": (0, 1)}]


# --- phase wiring: fold ---

def test_fold_audit_present_and_clean_on_synth_lattice():
    import fitz
    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.emit import emit_nodes
    from learning_platform.pipeline.document.resolve import resolve_page
    from learning_platform.pipeline.document.segment import (
        clear_furniture_cache,
        segment_page,
    )
    from learning_platform.pipeline.document.models import BlockKind
    clear_furniture_cache()
    doc = fitz.open(str(FIX / "pdfs/synth_lattice_three_col.pdf"))
    try:
        page = doc[0]
        lay = segment_page(page)
        detect_page(lay, page)
        lay = resolve_page(lay, page)
        tables = [b for b in lay.blocks_in_order()
                  if b.kind == BlockKind.TABLE]
    finally:
        doc.close()
    assert len(tables) == 1
    audit = tables[0].table_audit.get("fold")
    assert audit is not None
    # Grounded in the committed render pin (not in code output):
    # 19 native lines, all homed, orphans 0 — so every input line is
    # owned exactly once, unmoved, with no foreign ink. Overflow
    # entries are geometry reports (title/stack text wider than its
    # first-column box); their exact content is asserted only in the
    # hand-built unit tests above, never transcribed here.
    import json as _json
    pin = _json.loads((FIX / "render_pins" /
                       "synth_lattice_three_col.json").read_text())
    assert audit["n_in"] == len(pin["native"]) == 19
    assert pin["orphans"] == 0
    for _key in ("unowned", "moved", "duplicates", "foreign",
                 "span_missing"):
        assert audit[_key] == [], (_key, audit[_key])
    assert isinstance(audit["overflows"], list)
    assert isinstance(audit.get("withheld", []), list)


# --- phase wiring: matrixed split ---

def _pair_block():
    from learning_platform.pipeline.document.models import MatrixedGroup
    from types import SimpleNamespace

    def _mk2(text, x0, y0, x1, y1, words):
        wb = [[wt, float(wx0), float(y0), float(wx1), float(y1)]
              for wt, wx0, wx1 in words]
        return Line(spans=[Span(text=text, bbox=(x0, y0, x1, y1),
                                word_boxes=wb)],
                    bbox=(x0, y0, x1, y1))

    a = _mk2("alpha beta", 80, 118, 160, 132,
             [("alpha", 80, 112), ("beta", 116, 160)])
    b = _mk2("gamma delta", 200, 118, 284, 132,
             [("gamma", 200, 244), ("delta", 248, 284)])
    solo = _mk2("solo entry here", 80, 168, 200, 180,
                [("solo", 80, 110), ("entry", 114, 150),
                 ("here", 154, 200)])
    for ln in (a, b):
        ln.grid_row = 0
    solo.grid_row = 1
    mg = MatrixedGroup(bbox=(70.0, 100.0, 300.0, 320.0),
                       x_bands=[(70.0, 300.0)],
                       grid_rows=[0, 1],
                       row_bands=[(100.0, 150.0), (150.0, 200.0)],
                       cells=[[""] * 1 for _ in [0, 1]])
    return SimpleNamespace(lines=[a, b, solo], matrixed_group=mg)


def test_split_audit_present_and_clean_on_pair_block():
    from learning_platform.pipeline.document.table_builder import (
        _split_cell_columns,
    )
    b = _pair_block()
    assert _split_cell_columns(b, [], width=600.0) is True
    audit = b.matrixed_group.audit.get("split")
    assert audit is not None
    assert audit["clean"] is True, {
        k: audit[k] for k in ("unowned", "moved", "overflows",
                              "duplicates", "relocated")
        if audit.get(k)}


# --- phase wiring: formation ---

def test_formation_audit_clean_on_hand_built_grid():
    h_rules = [(70.0, 206.0, 230.0, 0.5)]
    v_rules = [(150.0, 194.0, 218.0, 0.5)]
    la = _mk("aa", (80, 200, 100, 212))
    lb = _mk("bb", (200, 200, 220, 212))
    for ln, c in ((la, 0), (lb, 1)):
        ln.grid_row = 5
        ln.grid_col = c
    groups = _matrixed_groups([la, lb], [], 12.0,
                              h_rules=h_rules, v_rules=v_rules)
    assert len(groups) == 1
    mg, involved = groups[0]
    assert sorted(id(ln) for ln in involved) == sorted(
        [id(la), id(lb)])
    audit = mg.audit.get("formation")
    assert audit is not None
    assert audit["clean"] is True, {
        k: audit[k] for k in ("unowned", "duplicates", "moved")
        if audit[k]}


# --- phase wiring: rowonly ---

def test_rowonly_formation_audits_clean():
    import rowonly_varied as R
    from learning_platform.pipeline.document.segment import (
        _rowonly_groups,
    )
    groups = _rowonly_groups(R.lines(), [], [], 12.0)
    assert len(groups) == 2
    seen: set = set()
    for g, involved in groups:
        audit = g.audit.get("formation")
        assert audit is not None
        assert audit["clean"] is True, {
            k: audit[k] for k in ("unowned", "duplicates", "moved")
            if audit[k]}
        for ln in involved:
            assert id(ln) not in seen
            seen.add(id(ln))
