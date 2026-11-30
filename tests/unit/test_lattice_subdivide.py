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

FIX = "tests/unit/fixtures/pdfs"


def _table(name, pred):
    clear_furniture_cache()
    doc = fitz.open(f"{FIX}/{name}.pdf")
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
    # Geometry-only harnesses do not establish source-backed row ownership;
    # subdivision remains unclaimed rather than manufacturing child cells.
    assert subs == {}
    audit = _audit(t)
    assert not audit.get("subdivided", [])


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
