"""Table contract: shape conformance, path precedence, scope locks.

- Every emitted table node across fixtures validates TableBlock
  (conformance gate for the flat→typed migration; bare runs already
  satisfy TextRun, headers stay strings by model contract).
- Matrixed-first precedence: ruled grids own their lines; rowonly
  sees prose-only leftovers, so the two never share lines
  (single-owner discipline; regression test for the rowonly-first
  shredding that double-claimed 65 grid lines on t_quantities; the
  no-column-ink rebuild keeps the same discipline while pulling in
  the header/top rows the old 3-band grid missed).
- Scope lock: figures adjacent to lattice tables stay separate nodes
  (lattice path does not thread art; matrixed keeps figure overlap).
- Provenance: every table node carries content.metadata.source in
  {lattice, rowonly, matrixed-group}.
"""

import pytest

pytestmark = pytest.mark.slow
import glob
import os
from pathlib import Path

import pymupdf as fitz
from pydantic import ValidationError

from learning_platform.models.document import DocumentNode
from learning_platform.pipeline.document.detect import detect_page
from learning_platform.pipeline.document.emit import emit_nodes
from learning_platform.pipeline.document.models import BlockKind
from learning_platform.pipeline.document.resolve import resolve_page
from learning_platform.pipeline.document.segment import (
    clear_furniture_cache,
    segment_page,
)

FIX = Path(__file__).resolve().parent / "fixtures" / "pdfs"

_cache: dict = {}


def _nodes(name):
    if name not in _cache:
        clear_furniture_cache()
        doc = fitz.open(str(FIX / (name + ".pdf")))
        try:
            lay = segment_page(doc[0])
            detect_page(lay, doc[0])
            lay = resolve_page(lay, doc[0])
            _cache[name] = (lay, emit_nodes(lay))
        finally:
            doc.close()
    return _cache[name]


def _names():
    return sorted(os.path.basename(p)[:-4] for p in glob.glob(str(FIX / "*.pdf")))


def test_all_fixture_tables_validate():
    tables, bad = 0, []
    for name in _names():
        _, nodes = _nodes(name)
        for n in nodes:
            if n.get("content", {}).get("type") != "table":
                continue
            tables += 1
            try:
                DocumentNode.model_validate(n)
            except ValidationError as e:
                bad.append((name, str(e)[:160]))
    assert tables > 100, "fixture battery too small to prove anything"
    assert not bad, f"invalid table nodes: {bad[:3]}"


def test_table_source_provenance():
    seen = set()
    for name in _names():
        _, nodes = _nodes(name)
        for n in nodes:
            if n.get("content", {}).get("type") != "table":
                continue
            src = n.get("content", {}).get("metadata", {}).get("source")
            assert src in ("lattice", "rowonly", "matrixed-group"), (
                f"{name}: untagged table source {src!r}"
            )
            seen.add(src)
    # NOTE: matrixed-group IS covered (t_quantities/a2_p03 ruled grid).
    assert "matrixed-group" in seen, "ruled-grid path lost"


def test_rowonly_matrixed_disjoint():
    # a2_p03/t_quantities: ONE ruled table owned by matrixed (rebuilt on
    # inferred 5-col slots — still a MATRIXED_GROUP block, so rowonly
    # sees prose-only leftovers and claims nothing). Disjoint by
    # construction (matrixed-first + prose-only input + TABLE-skip
    # pull); this test fails loudly if rowonly-first ever returns.
    from learning_platform.pipeline.document.segment import segment_page as seg

    clear_furniture_cache()
    doc = fitz.open(str(FIX / "t_quantities.pdf"))
    try:
        blocks = seg(doc[0]).blocks_in_order()
    finally:
        doc.close()
    ro = [b for b in blocks if getattr(b, "rowonly_group", None)]
    mgs = [b for b in blocks if b.kind == BlockKind.MATRIXED_GROUP]
    assert ro == [], "rowonly claimed lines on a ruled page"
    assert len(mgs) == 1, "ruled grid lost its owner"
    rids = {id(ln) for b in ro for ln in b.lines}
    for b in mgs:
        shared = [ln for ln in b.lines if id(ln) in rids]
        assert not shared, "matrixed/rowonly double-claim"


def test_figure_stays_separate_from_lattice():
    clear_furniture_cache()
    doc = fitz.open(str(FIX / "t_planetary.pdf"))
    try:
        blocks = segment_page(doc[0]).blocks_in_order()
    finally:
        doc.close()
    figs = [b for b in blocks if b.kind == BlockKind.FIGURE]
    tabs = [
        b for b in blocks if b.kind == BlockKind.TABLE and not getattr(b, "rowonly_group", None)
    ]
    assert figs and len(tabs) >= 2
    for f in figs:
        for t in tabs:
            assert (
                f.bbox[2] <= t.bbox[0]
                or f.bbox[0] >= t.bbox[2]
                or f.bbox[3] <= t.bbox[1]
                or f.bbox[1] >= t.bbox[3]
            ), "figure overlaps lattice table"
    _, nodes = _nodes("t_planetary")
    assert any(n.get("content", {}).get("type") == "figure" for n in nodes), "figure node lost"
