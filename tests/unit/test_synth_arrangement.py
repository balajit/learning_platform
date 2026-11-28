"""Arrangement-truth invariants on the synth shape battery.

Each shape in make_synth_pdfs.py embodies one arrangement property
the ledger must report (order drift, separator runs, image ownership,
residue attribution, undivided lanes, density). Assertions below are
invariant-shaped, never exact-structure pins: universal conservation
(unowned/moved/duplicates/foreign/span-missing all empty — the
builder's own contract) plus the one property per shape that its
drawn geometry provably exhibits.
"""
import sys
from pathlib import Path

sys.path.insert(0, "src")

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

FIX = Path(__file__).resolve().parent / "fixtures"


def _table(name):
    clear_furniture_cache()
    doc = fitz.open(str(FIX / "pdfs" / (name + ".pdf")))
    try:
        page = doc[0]
        lay = segment_page(page)
        detect_page(lay, page)
        lay = resolve_page(lay, page)
        tables = [b for b in lay.blocks_in_order()
                  if b.kind == BlockKind.TABLE]
    finally:
        doc.close()
    assert len(tables) == 1, (name, len(tables))
    return tables[0]


def _audit(t):
    return (t.table_audit or {}).get("fold", {})


def _conserved(audit, name):
    for key in ("unowned", "moved", "duplicates", "foreign",
                "span_missing"):
        assert audit.get(key) == [], (name, key, audit.get(key))
    assert audit.get("clean", None) is not None


def _texts(t):
    return [[c for c in row] for row in (t.table_cells or [])]


def test_two_lane_cell_order_drift_recorded():
    t = _table("synth_two_lane_cell_order")
    audit = _audit(t)
    _conserved(audit, "two_lane")
    assert audit["order_drift"] == [{"at": (0, 0), "n": 6}]
    assert audit["multi_lane"] == [{"at": (0, 0), "lanes": 2,
                                    "xs": [90.0, 140.0]}]
    joined = "\n".join(c for row in _texts(t) for c in row)
    assert "amber" in joined and "anna" in joined


def test_separator_run_recorded():
    t = _table("synth_separator_column")
    audit = _audit(t)
    _conserved(audit, "separator")
    assert audit["vertical_runs"] == [{"x": 170.0, "char": "=",
                                      "n": 5, "span": 120.0}]
    joined = "\n".join(c for row in _texts(t) for c in row)
    assert joined.count("=") == 5


def test_picture_cell_image_owned():
    t = _table("synth_picture_cell")
    audit = _audit(t)
    _conserved(audit, "picture")
    assert len(audit["images"]) == 1
    img = audit["images"][0]
    assert img["at"] == (1, 0)
    assert any("fig leaf" in a for a in img["adjacent"])
    joined = "\n".join(c for row in _texts(t) for c in row)
    assert "fig leaf" in joined


def test_radical_strokes_attributed():
    t = _table("synth_radical_cell")
    audit = _audit(t)
    _conserved(audit, "radical")
    assert len(audit["residue"]) == 3
    for r in audit["residue"]:
        assert r["of"] == [(0, 0)]
    joined = "\n".join(c for row in _texts(t) for c in row)
    assert "2 / 2" in joined


def test_wide_box_lanes_undivided():
    t = _table("synth_wide_box_cell")
    audit = _audit(t)
    _conserved(audit, "wide_box")
    by_at = {tuple(e["at"]): e for e in audit["divided_lanes"]}
    assert set(by_at) == {(0, 1), (1, 1)}
    for e in by_at.values():
        assert e["divided"] is False  # no interior verticals drawn
        assert e["dividers"] == []
        assert e["lanes"] == 2
    joined = "\n".join(c for row in _texts(t) for c in row)
    assert "alpha" in joined and "gamma" in joined


def test_dense_cell_count_censused():
    t = _table("synth_dense_cell")
    audit = _audit(t)
    _conserved(audit, "dense")
    assert audit["cell_counts"].get("(0, 0)") == 12
    assert audit["multi_lane"] == []
    joined = "\n".join(c for row in _texts(t) for c in row)
    assert "n12" in joined
