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


def test_a2_p3_rowonly_count_stable() -> None:
    # Internal fixture: A2 reference-tables quantities page (p3).
    # Was ~/Downloads/A2_Physics Reference Tables.pdf doc[2].
    # 10 pre-existing groups minus the s3 debris the rhythm veto now
    # drops (arrhythmic pitch 12.7x vs keepers <=2.7x): 23+19 quantity
    # columns + 7 unit/symbol lane groups.
    # The 23-column reads 24: its first quantity 'position' (y92, 3pt
    # inside the top zone) was eaten as rail header before the rail-col
    # requirement; it belongs to the column (x-aligned quantity lane).
    segment_mod.clear_furniture_cache()
    doc = fitz.open(str(FIX / "t_quantities.pdf"))
    try:
        blocks = segment_mod.segment_page(doc[0]).blocks_in_order()
    finally:
        doc.close()
    groups = [b for b in blocks if getattr(b, "rowonly_group", None)]
    # 8 groups: the 24+19 quantity columns read as ONE 43-row ruled
    # table (pixel-verified: solid rules bound momentum/impulse with a
    # dashed rule between — one table, not two). They split before
    # because the N·s middle dot (SymbolMT PUA F0D7) cleaned to empty
    # and the emptied unit line cut the group; the font-gated PUA
    # remap restores the dot and the group stays whole.
    assert len(groups) == 8
    assert sorted(b.table_rows for b in groups) == [
        3, 3, 3, 3, 4, 4, 4, 43]
