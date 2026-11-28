"""Lattice column-inference pins: the big cell gets its columns.

A multi-lane lattice cell with evidenced boundaries subdivides into
addressed sub-cells (r, c, s); the parent grid, emit, and flow stand
unchanged (ragged unions are a later stage). Expectations derive from
the drawn/printed geometry: boundary positions are gutter midpoints
or exact image edges, every one verified span-free — never
transcribed from implementation output.
"""
import sys

sys.path.insert(0, "src")
sys.path.insert(0, "tests/unit")
sys.path.insert(0, "tests/unit/fixtures")

import fitz  # noqa: E402

from learning_platform.pipeline.document.detect import (  # noqa: E402
    detect_page,
)
from learning_platform.pipeline.document.models import BlockKind  # noqa: E402
from learning_platform.pipeline.document.resolve import (  # noqa: E402
    resolve_page,
)
from learning_platform.pipeline.document.segment import (  # noqa: E402
    clear_furniture_cache,
    segment_page,
)

import real_a1p1 as A  # noqa: E402

FIX = "tests/unit/fixtures/pdfs"


def _table(name, pred):
    clear_furniture_cache()
    doc = fitz.open("%s/%s.pdf" % (FIX, name))
    try:
        page = doc[0]
        lay = segment_page(page)
        detect_page(lay, page)
        lay = resolve_page(lay, page)
        tables = [b for b in lay.blocks_in_order()
                  if b.kind == BlockKind.TABLE and pred(b)]
    finally:
        doc.close()
    assert len(tables) == 1, name
    return tables[0]


def _geom():
    return _table("a1_p01",
                  lambda b: abs(float(b.bbox[1]) - 485.2) < 3.0)


def _subs(t):
    return dict(getattr(t, "table_subcells", None) or {})


def _audit(t):
    return (t.table_audit or {}).get("fold", {})


def test_geometry_cell_splits_into_four_evidenced_columns():
    t = _geom()
    subs = _subs(t)
    assert sorted(subs) == [(1, 0, 0), (1, 0, 1), (1, 0, 2), (1, 0, 3)]
    audit = _audit(t)
    (entry,) = [e for e in audit.get("subdivided", [])
                if list(e["at"]) == [1, 0]]
    # Gutter midpoint (span-free) + exact image-box edges.
    assert [b["x"] for b in entry["boundaries"]] == \
        [139.7, 231.4, 327.4]
    assert [b["kind"] for b in entry["boundaries"]] == \
        ["gutter", "image", "image"]
    # Every one of the 27 fenced lines lands in exactly one sub-cell.
    before = {id(ln) for ln in t.table_cell_lines[1][0]}
    after = [id(ln) for k in sorted(subs) if k[0] == 1 and k[1] == 0
             for ln in subs[k]["lines"]]
    assert sorted(after) == sorted(before)
    assert len(after) == 27
    # Content homes by geometry: A-formulas | B-formulas | picture |
    # legend. The picture zone carries image ink, not text.
    texts = {k: [ln.text for ln in subs[k]["lines"]]
             for k in sorted(subs) if k[0] == 1 and k[1] == 0}
    assert any("Rectangle" in x for x in texts[(1, 0, 0)])
    assert any("Rectangular" in x for x in texts[(1, 0, 1)])
    assert texts[(1, 0, 2)] == []
    assert any("area" in x for x in texts[(1, 0, 3)])
    # The legend '=' run stays whole: its 2.7pt left gutter is not a
    # column break (narrower than the cell's own line height).
    assert all(b["x"] < 335.0 or b["x"] > 365.0
               for b in entry["boundaries"])


def test_separator_column_stays_whole_without_gutter():
    # Same rule, narrower geometry: the A1 legend '=' has ink 2.7pt
    # to its left, so no boundary forms there (restraint, not a miss).
    spans = [s for s in A.spans_of("a1_p1_geom_picture")
             if (s.text or "").strip() == "="]
    lefts = sorted(s.bbox[0] for s in spans
                   if abs(s.bbox[0] - 349.7) < 1.0)
    assert len(lefts) == 11
    assert min(s.bbox[0] for s in A.spans_of("a1_p1_geom_picture")
               if 340.0 <= s.bbox[0] < 349.0) > 339.0


def test_synth_wide_cells_split_at_gutter():
    t = _table("synth_wide_box_cell", lambda b: True)
    subs = _subs(t)
    assert sorted(subs) == [(0, 1, 0), (0, 1, 1), (1, 1, 0), (1, 1, 1)]
    audit = _audit(t)
    assert len(audit.get("subdivided", [])) == 2
    joined = "\n".join(ln.text for k in sorted(subs)
                       for ln in subs[k]["lines"])
    assert "alpha" in joined and "delta" in joined


def test_synth_two_lane_cell_splits_single_gutter():
    t = _table("synth_two_lane_cell_order", lambda b: True)
    subs = _subs(t)
    assert sorted(subs) == [(0, 0, 0), (0, 0, 1)]
    audit = _audit(t)
    (entry,) = audit.get("subdivided", [])
    assert [b["kind"] for b in entry["boundaries"]] == ["gutter"]
    left = [ln.text for ln in subs[(0, 0, 0)]["lines"]]
    right = [ln.text for ln in subs[(0, 0, 1)]["lines"]]
    assert left == ["amber", "brass", "copper"]
    assert right == ["anna", "bera", "cora"]


def test_synth_separator_splits_around_run():
    t = _table("synth_separator_column", lambda b: True)
    subs = _subs(t)
    # formula | '=' run | legend (right-label cell is separate, not a sub)
    assert sorted(subs) == [(0, 0, 0), (0, 0, 1), (0, 0, 2)]
    audit = _audit(t)
    (entry,) = [e for e in audit.get("subdivided", [])
                if list(e["at"]) == [0, 0]]
    kinds = [b["kind"] for b in entry["boundaries"]]
    assert kinds == ["gutter", "gutter"]


def test_single_lane_cells_never_split():
    t = _table("synth_dense_cell", lambda b: True)
    subs = _subs(t)
    assert subs == {}
    audit = _audit(t)
    assert audit.get("subdivided", []) == []
    assert audit["cell_counts"].get("(0, 0)") == 12
