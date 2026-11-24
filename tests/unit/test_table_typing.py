"""Phase 2 typing: Cornell stays columns; figure panels stay figures.

- A Cornell ruled frame with rail+body prose yields zero synthetic
  groups (no matrixed, no row-only, no lined) and zero TABLE blocks:
  two x-bands are layout columns, never a table, and carry no
  writable UI.
- A bordered panel holding raster art is a FIGURE even when it
  contains inner ruled rects: art wins over frame typing.
"""

import fitz
from pathlib import Path

from learning_platform.pipeline.document import segment as segment_mod
from learning_platform.pipeline.document.models import BlockKind

FIX = Path(__file__).parent / "fixtures" / "pdfs"


def _cornell_pdf(tmp_path):
    pdf = str(tmp_path / "cornell.pdf")
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    shape = page.new_shape()
    shape.draw_rect(fitz.Rect(52, 70, 525, 703))
    shape.finish(color=(0, 0, 0), width=1, closePath=True)
    shape.draw_line(fitz.Point(200, 70), fitz.Point(200, 703))
    shape.finish(color=(0, 0, 0), width=1)
    shape.commit()
    rail = ["Cue", "Recall", "Law", "Theory"]
    body = ["Physics is the study of matter and energy.",
            "Recall, chemistry is the study of composition.",
            "Mastery requires practice with many problems."]
    y = 120.0
    for i in range(8):
        page.insert_text((60.0, y), rail[i % len(rail)], fontsize=11)
        page.insert_text((230.0, y), body[i % len(body)], fontsize=11)
        y += 45.0
    doc.save(pdf)
    doc.close()
    return pdf


def test_cornell_layout_yields_no_tables(tmp_path) -> None:
    segment_mod.clear_furniture_cache()
    doc = fitz.open(_cornell_pdf(tmp_path))
    try:
        layout = segment_mod.segment_page(doc[0])
    finally:
        doc.close()
    blocks = layout.blocks_in_order()
    assert [b for b in blocks if b.kind == BlockKind.TABLE] == []
    assert [b for b in blocks if getattr(b, "matrixed_group", None)] == []
    assert [b for b in blocks if getattr(b, "rowonly_group", None)] == []
    assert [b for b in blocks if getattr(b, "lined_group", None)] == []
    assert [b for b in blocks if b.kind == BlockKind.LINED_FIELD_GROUP] == []


def test_02a_real_pages_yield_no_tables() -> None:
    # Internal fixture: 02a "What is Physics?" pp1-2 (prose + lists,
    # no ruled lattices). Was ~/Downloads/02a_What is Physics.pdf.
    segment_mod.clear_furniture_cache()
    for name in ("n_prose_a.pdf", "n_prose_b.pdf"):
        doc = fitz.open(str(FIX / name))
        try:
            blocks = segment_mod.segment_page(doc[0]).blocks_in_order()
            assert [b for b in blocks if b.kind == BlockKind.TABLE] == []
        finally:
            doc.close()


def _panel_pdf(tmp_path):
    pdf = str(tmp_path / "panel.pdf")
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 50, 40))
    pix.set_rect(pix.irect, (200, 150, 100))
    page.insert_image(fitz.Rect(150, 150, 250, 210), pixmap=pix)
    shape = page.new_shape()
    shape.draw_rect(fitz.Rect(100, 100, 300, 250))
    shape.finish(color=(0, 0, 0), width=1, closePath=True)
    shape.draw_rect(fitz.Rect(120, 120, 200, 200))
    shape.finish(color=(0, 0, 0), width=1, closePath=True)
    shape.commit()
    page.insert_text((72.0, 700.0), "Body prose far from the panel here.", fontsize=11)
    doc.save(pdf)
    doc.close()
    return pdf


def test_bordered_panel_with_art_stays_figure(tmp_path) -> None:
    segment_mod.clear_furniture_cache()
    doc = fitz.open(_panel_pdf(tmp_path))
    try:
        layout = segment_mod.segment_page(doc[0])
    finally:
        doc.close()
    blocks = layout.blocks_in_order()
    tables = [b for b in blocks if b.kind == BlockKind.TABLE]
    figures = [b for b in blocks if b.kind == BlockKind.FIGURE]
    assert tables == []
    assert len(figures) >= 1
    assert any(f.bbox[0] <= 100.0 and f.bbox[2] >= 300.0 for f in figures)


def test_circled_digits_are_bullets_not_stubs() -> None:
    # 01d worksheet steps: ⑥-led lines are list items, excluded from
    # stub grouping by _stub_ok's bullet gate.
    from learning_platform.pipeline.document.segment import _classify_bullet

    assert _classify_bullet("⑥  Remember the unit!") == "bullet"
    assert _classify_bullet("② Find Equation") == "bullet"


def test_01d_real_page_yields_no_tables() -> None:
    # Internal fixture: 01d worksheet p2 (equation stubs in a frame,
    # no lattice). Was ~/Downloads/01d_Taking Notes on Math Problems.pdf.
    segment_mod.clear_furniture_cache()
    doc = fitz.open(str(FIX / "n_worksheet.pdf"))
    try:
        blocks = segment_mod.segment_page(doc[0]).blocks_in_order()
    finally:
        doc.close()
    assert [b for b in blocks if b.kind == BlockKind.TABLE] == []
    assert [b for b in blocks if getattr(b, "rowonly_group", None)] == []


def test_a2_p3_inferred_grid_shape() -> None:
    # Table C rebuild: 57 band-rows x 5 data-consensus slots, real
    # header first, no colspans, framed look. Every input line's text
    # survives into the grid (ink conservation).
    segment_mod.clear_furniture_cache()
    doc = fitz.open(str(FIX / "t_quantities.pdf"))
    try:
        blocks = segment_mod.segment_page(doc[0]).blocks_in_order()
    finally:
        doc.close()
    mgs = [b for b in blocks if b.kind == BlockKind.MATRIXED_GROUP]
    assert len(mgs) == 1
    mg = mgs[0].matrixed_group
    assert mg.n_rows == 57 and mg.n_cols == 5
    assert mg.cell_spans == []
    got = [[c for c in row] for row in mg.cells]
    assert all(len(r) == 5 for r in got)
    flat = " ".join(" ".join(r) for r in got)
    for ln in mgs[0].lines:
        for s in ln.spans or []:
            t = (s.text or "").strip()
            if t:
                assert t in flat, t


def test_a2_p3_grid_metadata_emitted() -> None:
    # The UI contract rides the matrixed-group node: fractional column
    # weights summing to one, ruled row bands, faithful rules (frame +
    # observed h-rules, never inferred verticals).
    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.emit import emit_nodes
    from learning_platform.pipeline.document.resolve import resolve_page
    segment_mod.clear_furniture_cache()
    doc = fitz.open(str(FIX / "t_quantities.pdf"))
    try:
        lay = segment_mod.segment_page(doc[0])
        detect_page(lay, doc[0])
        lay = resolve_page(lay, doc[0])
        nodes = emit_nodes(lay)
    finally:
        doc.close()
    tables = [n for n in nodes
              if n.get("content", {}).get("type") == "table"
              and n.get("content", {}).get("metadata", {}).get("source")
              == "matrixed-group"]
    assert len(tables) == 1
    grid = tables[0]["content"]["metadata"].get("grid")
    assert grid is not None
    assert len(grid["columns"]) == 5
    assert abs(sum(c["weight"] for c in grid["columns"]) - 1.0) < 1e-9
    assert grid["rules"] == {"outer_frame": True, "rows": "observed",
                             "columns": "none"}
    assert grid["provenance"] == {"columns": "inferred", "rows": "ruled"}
    assert len(grid["rows"]) == tables[0]["content"]["row_count"]


def test_a2_p3_matrixed_owns_ruled_grid() -> None:
    # Internal fixture: A2 reference-tables quantities page (p3).
    # Was ~/Downloads/A2_Physics Reference Tables.pdf doc[2].
    # The page is ONE ruled table with no column ink: h-rules verify
    # ~60 row bands, zero interior verticals, so the matrixed group is
    # rebuilt on data-consensus slots (columns-first, never spaces):
    # 57 band-rows x 5 inferred columns with a real header row, the two
    # top data rows and the header pulled in from prose/heading blocks
    # (220 owned lines + 16 pulled). Rowonly still sees true leftovers:
    # 0 rowonly groups (rowonly-first would shred the grid into 8
    # column-strip duplicates sharing 65 grid lines — pixel evidence
    # rules: MG bbox spans x82-501 full width with 41 owned grid rows
    # pre-rebuild; the strips sat inside it. Single owner wins).
    segment_mod.clear_furniture_cache()
    doc = fitz.open(str(FIX / "t_quantities.pdf"))
    try:
        blocks = segment_mod.segment_page(doc[0]).blocks_in_order()
    finally:
        doc.close()
    from learning_platform.pipeline.document.models import BlockKind
    groups = [b for b in blocks if getattr(b, "rowonly_group", None)]
    mgs = [b for b in blocks if b.kind == BlockKind.MATRIXED_GROUP]
    assert groups == [], "rowonly shredded the ruled grid again"
    assert len(mgs) == 1
    mg = mgs[0].matrixed_group
    assert bool(getattr(mg, "inferred", False)) is True
    assert len(mgs[0].lines) == 236
    assert mgs[0].bbox[0] <= 83.0 and mgs[0].bbox[2] >= 500.0
    assert mgs[0].bbox[1] <= 80.0, "header row was not pulled in"
    assert mg.n_rows == 57 and mg.n_cols == 5
    assert [c.strip() for c in mg.cells[0]] == [
        "Quantity", "Variable", "MKS Unit Name", "MKS Unit Symbol",
        "S.I. Base Unit",
    ]
    assert mg.cell_spans == []
    assert bool(getattr(mg, "outer_frame", False)) is True
