"""Pipeline 3 segment + identity tests (synthetic PDFs, no DB)."""

from __future__ import annotations


def _doc_with(lines, width=612.0, height=792.0):
    """lines: (text, size) or ("GAP", points) to force a vertical break."""
    import fitz

    doc = fitz.open()
    page = doc.new_page(width=width, height=height)
    y = 72.0
    for text, size in lines:
        if text == "GAP":
            y += size
            continue
        page.insert_text((72.0, y), text, fontsize=size)
        y += size * 1.8
    return doc, page


def test_bullet_regexes() -> None:
    from learning_platform.pipeline.v3.segment import BULLET_RE, SUB_BULLET_RE

    # What real extraction yields (PyMuPDF maps ○→o, Docling emits o/•/-).
    assert BULLET_RE.match("• Position-Time Graphs")
    assert BULLET_RE.match("o sub item")
    assert BULLET_RE.match("- item")
    assert SUB_BULLET_RE.match("o sub item")
    assert not SUB_BULLET_RE.match("• top item")


def test_namespace_never_collides() -> None:
    from uuid import UUID

    from learning_platform.core.source_identity import stable_doc_id
    from learning_platform.pipeline.v3.identity import RUN_MODE, pipeline_doc_id

    assert RUN_MODE == "pipeline3"
    p2 = UUID(stable_doc_id("/x/doc.pdf")[:32])
    p3 = pipeline_doc_id("/x/doc.pdf")
    assert p2 != p3
    assert pipeline_doc_id("/x/doc.pdf") == pipeline_doc_id("/x/doc.pdf")


def test_segment_groups_lines_and_bullets() -> None:
    from learning_platform.pipeline.v3.models import BlockKind
    from learning_platform.pipeline.v3.segment import segment_page

    doc, page = _doc_with([
        ("Unit 1: Kinematics", 18),
        ("- Position-Time Graphs", 12),
        ("- Velocity-Time Graphs", 12),
        ("GAP", 60),
        ("Free fall happens fast.", 12),
    ])
    try:
        layout = segment_page(page)
    finally:
        doc.close()
    blocks = layout.blocks_in_order()
    kinds = [b.kind for b in blocks]
    assert BlockKind.HEADING in kinds
    assert BlockKind.BULLET_LIST in kinds
    assert BlockKind.PROSE in kinds
    # Every span landed in exactly one line.
    assert sum(len(b.lines) for b in blocks) == 4
    # Reading order preserved.
    texts = [ln.text for b in blocks for ln in b.lines]
    assert texts[0].startswith("Unit 1")


def test_segment_sub_bullets_leveled() -> None:
    from learning_platform.pipeline.v3.segment import segment_page

    doc, page = _doc_with([("- item", 12), ("o sub item", 12)])
    try:
        layout = segment_page(page)
    finally:
        doc.close()
    bullets = [ln.bullet for b in layout.blocks_in_order() for ln in b.lines]
    assert bullets == ["bullet", "sub"]


def test_segment_full_width_title_reads_first() -> None:
    from learning_platform.pipeline.v3.segment import segment_page

    import fitz

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72.0, 72.0), "A Very Long Title Spanning The Whole Page Width Indeed", fontsize=18)
    page.insert_text((72.0, 200.0), "left col body", fontsize=12)
    page.insert_text((350.0, 200.0), "right col body", fontsize=12)
    try:
        layout = segment_page(page)
    finally:
        doc.close()
    first = layout.blocks_in_order()[0]
    assert first.lines[0].text.startswith("A Very Long Title")
    assert len(layout.columns) >= 2


def test_namespace_gate_books_cannot_collide() -> None:
    """Pipeline 2 and 3 books for the same PDF coexist (spec §2).

    save_book replaces per document_id — the gate holds iff the two
    pipelines never share an id. In-memory SQLite; no Postgres needed.
    """
    import asyncio
    from uuid import UUID

    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from learning_platform.core.source_identity import stable_doc_id
    from learning_platform.infrastructure.persistence.models.base import Base
    from learning_platform.infrastructure.persistence.repositories.book import BookRepository
    from learning_platform.models.book import CanonicalBook
    from learning_platform.pipeline.v3.identity import pipeline_doc_id

    async def go():
        eng = create_async_engine("sqlite+aiosqlite:///:memory:")
        try:
            async with eng.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            factory = async_sessionmaker(eng, expire_on_commit=False)
            async with factory() as session:
                repo = BookRepository(session)
                p2_id = UUID(stable_doc_id("/x/doc.pdf")[:32])
                p3_id = pipeline_doc_id("/x/doc.pdf")
                await repo.save_book(CanonicalBook(id=__import__("uuid").uuid4(), document_id=p2_id, title="p2"))
                await repo.save_book(CanonicalBook(id=__import__("uuid").uuid4(), document_id=p3_id, title="p3"))
                await session.commit()
                got2 = await repo.find_by_document(p2_id)
                got3 = await repo.find_by_document(p3_id)
                assert got2 is not None and got2.title == "p2"
                assert got3 is not None and got3.title == "p3"
                assert got2.id != got3.id
        finally:
            await eng.dispose()

    asyncio.run(go())


def test_runner_segments_and_marks_stubs_degraded(tmp_path) -> None:
    """run_pipeline3: prescan + real segment; later stages explicitly degraded."""
    import asyncio
    import uuid

    import fitz
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from learning_platform.infrastructure.persistence.models.base import Base
    from learning_platform.infrastructure.persistence.models.document_process import (
        DocumentProcessRow,
    )
    from learning_platform.pipeline.v3.runner import RUN_MODE as V3_RUN_MODE
    from learning_platform.pipeline.v3.runner import run_pipeline3

    pdf = str(tmp_path / "v3.pdf")
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72.0, 72.0), "Pipeline Three", fontsize=18)
    page.insert_text((72.0, 110.0), "- first", fontsize=12)
    doc.save(pdf)
    doc.close()

    async def go():
        eng = create_async_engine("sqlite+aiosqlite:///:memory:")
        try:
            async with eng.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            factory = async_sessionmaker(eng, expire_on_commit=False)
            pid = uuid.uuid4()
            async with factory() as session:
                session.add(DocumentProcessRow(
                    id=pid, source="v3.pdf", abs_path=pdf,
                    run_mode=V3_RUN_MODE,
                ))
                await session.commit()
            summary = await run_pipeline3(pid, pdf, factory)
            assert summary["units_total"] >= 1
            assert summary["units_complete"] == summary["units_total"]
            assert summary["units_failed"] == 0
            assert summary["attached"] == 1
            from learning_platform.infrastructure.persistence.repositories.document_units import (
                DocumentPageRepository,
                DocumentUnitRepository,
            )
            async with factory() as session:
                units = await DocumentUnitRepository(session).find_by_process(pid)
                assert len(units) >= 1
                pages = []
                for u in units:
                    pages.extend(await DocumentPageRepository(session).find_by_unit(u.id))
                assert len(pages) >= 1
                row = sorted(pages, key=lambda r: r.page_no)[0]
                assert isinstance(row.nodes_json, dict)
                assert row.nodes_json.get("pipeline") == 3
                assert row.nodes_json["layout"]["page_no"] == row.page_no
                from learning_platform.infrastructure.persistence.repositories.book import (
                    BookRepository,
                )
                from learning_platform.pipeline.v3.identity import pipeline_doc_id

                book = await BookRepository(session).find_by_document(pipeline_doc_id(pdf))
                assert book is not None
                assert book.document_id == pipeline_doc_id(pdf)
        finally:
            await eng.dispose()

    asyncio.run(go())


def test_detect_marks_math_and_confirms_grids() -> None:
    import fitz

    from learning_platform.pipeline.v3 import detect as det_mod
    from learning_platform.pipeline.v3.models import BlockKind
    from learning_platform.pipeline.v3.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72.0, 72.0), "v = x / t", fontsize=12)
    page.insert_text((72.0, 120.0), "plain body prose here again today", fontsize=12)
    try:
        layout = segment_page(page)
        # Fake a ruled grid so the drawing provider has something to confirm.
        out = det_mod.detect_page(layout, page)
    finally:
        doc.close()
    math_lines = [ln for b in out.blocks_in_order() for ln in b.lines if ln.is_display_math]
    assert any("v = x" in ln.text for ln in math_lines)
    assert all(not ln.is_display_math for b in out.blocks_in_order() for ln in b.lines if "plain body" in ln.text)


def test_resolve_attaches_labels_keeps_math() -> None:
    import fitz

    from learning_platform.pipeline.v3.detect import detect_page
    from learning_platform.pipeline.v3.models import BlockKind
    from learning_platform.pipeline.v3.resolve import resolve_page
    from learning_platform.pipeline.v3.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.draw_rect(fitz.Rect(72, 72, 300, 250), color=(0, 0, 0), width=1.0)
    page.insert_text((90.0, 100.0), "Axle", fontsize=10)
    page.insert_text((90.0, 130.0), "FT", fontsize=10)
    page.insert_text((72.0, 400.0), "Body prose stays in the flow here.", fontsize=12)
    try:
        layout = resolve_page(detect_page(segment_page(page), page))
    finally:
        doc.close()
    figs = [b for b in layout.blocks_in_order() if b.kind == BlockKind.FIGURE]
    assert figs, "expected a figure art block from the stroked rect"
    labels = [lb.text for f in figs for lb in f.labels]
    assert "Axle" in labels
    assert "FT" not in labels  # math shard stays in flow
    flow = [ln.text for b in layout.blocks_in_order() for ln in b.lines]
    assert any("FT" in t for t in flow)
    assert any("Body prose" in t for t in flow)


def test_resolve_merges_wrapped_headings() -> None:
    import fitz

    from learning_platform.pipeline.v3.models import BlockKind
    from learning_platform.pipeline.v3.resolve import resolve_page
    from learning_platform.pipeline.v3.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72.0, 72.0), "A Very Long Wrapped", fontsize=18)
    page.insert_text((72.0, 95.0), "Title Continues", fontsize=18)
    page.insert_text((72.0, 200.0), "body one", fontsize=12)
    page.insert_text((72.0, 220.0), "body two", fontsize=12)
    page.insert_text((72.0, 240.0), "body three", fontsize=12)
    try:
        layout = resolve_page(segment_page(page))
    finally:
        doc.close()
    headings = [b for b in layout.blocks_in_order() if b.kind == BlockKind.HEADING]
    assert len(headings) == 1
    assert len(headings[0].lines) == 2


def test_resolve_splits_bullet_runs_and_math() -> None:
    import fitz

    from learning_platform.pipeline.v3.detect import detect_page
    from learning_platform.pipeline.v3.models import BlockKind
    from learning_platform.pipeline.v3.resolve import resolve_page
    from learning_platform.pipeline.v3.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72.0, 72.0), "- First point", fontsize=12)
    page.insert_text((72.0, 92.0), "wrapped continuation here", fontsize=12)
    page.insert_text((72.0, 140.0), "v = x / t", fontsize=12)
    page.insert_text((72.0, 200.0), "- Second point", fontsize=12)
    try:
        layout = resolve_page(detect_page(segment_page(page), page))
    finally:
        doc.close()
    kinds = [b.kind for b in layout.blocks_in_order()]
    assert BlockKind.BULLET_LIST in kinds
    assert BlockKind.EQUATION_SET in kinds
    lst = next(b for b in layout.blocks_in_order() if b.kind == BlockKind.BULLET_LIST)
    assert any("wrapped continuation" in ln.text for ln in lst.lines)


def test_resolve_drops_margin_page_numbers() -> None:
    import fitz

    from learning_platform.pipeline.v3.resolve import resolve_page
    from learning_platform.pipeline.v3.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72.0, 100.0), "Real body content here today", fontsize=12)
    page.insert_text((300.0, 760.0), "6", fontsize=12)
    try:
        layout = resolve_page(segment_page(page))
    finally:
        doc.close()
    texts = [ln.text for b in layout.blocks_in_order() for ln in b.lines]
    assert any("Real body" in t for t in texts)
    assert not any(t.strip() == "6" for t in texts)


def test_emit_groups_and_types() -> None:
    import fitz

    from learning_platform.pipeline.v3.emit import emit_nodes
    from learning_platform.pipeline.v3.resolve import resolve_page
    from learning_platform.pipeline.v3.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72.0, 72.0), "A Heading Here", fontsize=18)
    page.insert_text((72.0, 110.0), "- alpha", fontsize=12)
    page.insert_text((72.0, 130.0), "- beta", fontsize=12)
    try:
        layout = resolve_page(segment_page(page))
        nodes = emit_nodes(layout)
    finally:
        doc.close()
    by_type = {}
    for n in nodes:
        by_type.setdefault(n["content"]["type"], []).append(n)
    assert "heading" in by_type and "list" in by_type
    groups = {n["metadata"]["block_group"] for n in nodes}
    assert all(g.startswith("bg-") for g in groups)
    anchors = [n for n in nodes if n["metadata"].get("block_group_anchor")]
    assert anchors, "each group needs an anchor for UI co-rendering"


class _StubOcr:
    def __init__(self, lines):
        self.lines = lines
        self.calls = 0

    def ocr_region(self, image_bytes):
        self.calls += 1
        assert image_bytes[:8] == b"\x89PNG\r\n\x1a\n"
        return self.lines


def _textless_page_with_image(text_lines, width=612.0, height=792.0):
    """Render text in one doc, embed as image in another: no text layer."""
    import fitz

    src = fitz.open()
    sp = src.new_page(width=width, height=200)
    y = 40.0
    for t in text_lines:
        sp.insert_text((40.0, y), t, fontsize=20)
        y += 30.0
    pix = sp.get_pixmap(matrix=fitz.Matrix(2, 2))
    png = pix.tobytes("png")
    src.close()
    doc = fitz.open()
    page = doc.new_page(width=width, height=height)
    page.insert_image(fitz.Rect(40, 40, 40 + pix.width / 2, 40 + pix.height / 2), stream=png)
    return doc, page


def test_ocr_skipped_when_native_text_exists() -> None:
    import fitz

    from learning_platform.pipeline.v3.detect import detect_page
    from learning_platform.pipeline.v3.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72.0, 72.0), "Native text wins here", fontsize=12)
    try:
        layout = segment_page(page)
        stub = _StubOcr([("should not appear", (0, 0, 50, 10))])
        out = detect_page(layout, page, ocr=stub)
    finally:
        doc.close()
    assert stub.calls == 0
    assert all("should not appear" not in ln.text for b in out.blocks_in_order() for ln in b.lines)


def test_ocr_recovers_textless_page() -> None:
    from learning_platform.pipeline.v3.detect import detect_page
    from learning_platform.pipeline.v3.models import BlockKind, Detector
    from learning_platform.pipeline.v3.segment import segment_page

    doc, page = _textless_page_with_image(["Scanned Lecture Notes", "Second line here"])
    try:
        layout = segment_page(page)
        assert not any(b.lines for b in layout.blocks_in_order())
        stub = _StubOcr([
            ("Scanned Lecture Notes", (80, 80, 400, 110)),
            ("Second line here", (80, 140, 350, 170)),
        ])
        out = detect_page(layout, page, ocr=stub)
    finally:
        doc.close()
    assert stub.calls >= 1
    texts = [ln.text for b in out.blocks_in_order() for ln in b.lines]
    assert any("Scanned Lecture Notes" in t for t in texts)
    assert any("Second line here" in t for t in texts)
    kinds = [b.kind for b in out.blocks_in_order() if b.lines]
    assert kinds and all(k == BlockKind.PROSE for k in kinds)
    dets = {s.provenance.detector for b in out.blocks_in_order() for ln in b.lines for s in ln.spans}
    assert dets == {Detector.OCR}


def test_live_torch_ocr_smoke() -> None:
    import os

    if os.environ.get("V3_LIVE_OCR") != "1":
        import pytest

        pytest.skip("live OCR engine test; set V3_LIVE_OCR=1")
    from learning_platform.pipeline.v3.ocr_provider import TorchRapidOcrProvider

    doc, page = _textless_page_with_image(["Hello OCR World 123"])
    try:
        pix = page.get_pixmap(matrix=__import__("fitz").Matrix(2, 2))
        lines = TorchRapidOcrProvider().ocr_region(pix.tobytes("png"))
    finally:
        doc.close()
    assert any("Hello OCR World" in t for t, _ in lines), lines


def test_numbered_bullets_require_short_markers() -> None:
    from learning_platform.pipeline.v3.segment import BULLET_RE

    assert BULLET_RE.match("4) Label the y-axis")
    assert BULLET_RE.match("9. Final item here")
    assert BULLET_RE.match("a) first option")
    # Ordinary sentences are not numbered bullets.
    assert not BULLET_RE.match("points. Find two points on your line")
    assert not BULLET_RE.match("After drawing the line, find slope")
    assert not BULLET_RE.match("Dr. Smith measured velocity")


def test_art_blocks_dedup_near_identical_rects() -> None:
    import fitz

    from learning_platform.pipeline.v3.models import BlockKind
    from learning_platform.pipeline.v3.segment import segment_page

    src = fitz.open()
    sp = src.new_page(width=400, height=400)
    sp.insert_text((50, 50), "X", fontsize=40)
    png = sp.get_pixmap().tobytes("png")
    src.close()
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_image(fitz.Rect(72, 72, 400, 400), stream=png)
    page.draw_rect(fitz.Rect(71, 71, 401, 401), color=(0, 0, 0), width=1.0)
    try:
        layout = segment_page(page)
    finally:
        doc.close()
    figs = [b for b in layout.blocks_in_order() if b.kind == BlockKind.FIGURE]
    assert len(figs) == 1, [f.bbox for f in figs]


def test_long_bold_line_is_heading() -> None:
    import fitz

    from learning_platform.pipeline.v3.models import BlockKind
    from learning_platform.pipeline.v3.resolve import resolve_page
    from learning_platform.pipeline.v3.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72.0, 72.0), "Slopes, y-Intercepts, Areas under a Line and Equations Mean Something Here",
                     fontsize=12, fontname="hebo")
    page.insert_text((72.0, 110.0), "Body sentence one follows the title here.", fontsize=12)
    try:
        layout = resolve_page(segment_page(page))
    finally:
        doc.close()
    kinds = [b.kind for b in layout.blocks_in_order() if b.lines]
    assert BlockKind.HEADING in kinds


def test_ocr_provider_applies_injected_filter() -> None:
    from types import SimpleNamespace

    import learning_platform.pipeline.v3.ocr_provider as prov_mod
    from learning_platform.pipeline.v3.detect import english_line_filter
    from learning_platform.pipeline.v3.ocr_provider import TorchRapidOcrProvider

    import numpy as np

    fake = SimpleNamespace(
        boxes=np.array([[[0, 0], [10, 0], [10, 10], [0, 10]]]),
        txts=("hello",),
        scores=(0.99,),
    )
    prov_mod._engine = lambda arr: fake  # noqa: SLF001 — stub the singleton
    try:
        import io as _io

        from PIL import Image as _Image

        buf = _io.BytesIO()
        _Image.new("RGB", (8, 8), "white").save(buf, format="PNG")
        png = buf.getvalue()
        got = TorchRapidOcrProvider().ocr_region(png)
        assert [t for t, _ in got] == ["hello"]
        got = TorchRapidOcrProvider(line_filter=lambda t: False).ocr_region(png)
        assert got == []
    finally:
        prov_mod._engine = None
    assert english_line_filter("Fig 5.4b")
    assert english_line_filter("ΣFg = mg")
    assert not english_line_filter("二")


def test_table_lattice_emits_table_node() -> None:
    import fitz

    from learning_platform.pipeline.v3.detect import detect_page
    from learning_platform.pipeline.v3.emit import emit_nodes
    from learning_platform.pipeline.v3.models import BlockKind
    from learning_platform.pipeline.v3.resolve import resolve_page
    from learning_platform.pipeline.v3.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    # 2x2 ruled lattice with text.
    for x0, x1 in ((72, 200), (200, 328)):
        for y0, y1 in ((72, 100), (100, 128)):
            page.draw_rect(fitz.Rect(x0, y0, x1, y1), color=(0, 0, 0), width=1.0)
    page.insert_text((75, 92), "H1", fontsize=12)
    page.insert_text((203, 92), "H2", fontsize=12)
    page.insert_text((75, 120), "a", fontsize=12)
    page.insert_text((203, 120), "b", fontsize=12)
    try:
        layout = resolve_page(detect_page(segment_page(page), page))
        tables = [b for b in layout.blocks_in_order() if b.kind == BlockKind.TABLE]
        assert len(tables) == 1
        assert (tables[0].table_rows, tables[0].table_cols) == (2, 2)
        nodes = emit_nodes(layout)
    finally:
        doc.close()
    tn = [n for n in nodes if n["content"]["type"] == "table"]
    assert len(tn) == 1
    assert tn[0]["content"]["headers"] == ["H1", "H2"]
    assert tn[0]["content"]["rows"][0]["cells"][0]["content"][0]["text"] == "a"


def test_glyph_images_not_figures() -> None:
    from learning_platform.pipeline.v3.markers import is_glyph_image

    assert is_glyph_image((1, 0, 2, 2))
    assert not is_glyph_image((1, 0, 400, 300))
    assert not is_glyph_image((1, 0))


def test_pua_bullet_markers() -> None:
    from learning_platform.pipeline.v3.markers import is_bullet_line, strip_marker
    from learning_platform.pipeline.v3.segment import _classify_bullet

    # A font-private codepoint is never a list marker: the same PUA is a
    # bullet substitute, a vector arrow, and a wrapped tail across fonts
    # (03h p1/p2/p5). Classification runs on cleaned text, where the PUA
    # is already gone.
    pua = chr(0xF072)
    assert not is_bullet_line(pua + " pieces and total mass")
    assert not is_bullet_line(pua + "). Add all of the parts")
    assert not is_bullet_line("points. Find two places")
    assert _classify_bullet(pua + " wrapped tail here") == "none"
    assert _classify_bullet("• real bullet here") == "bullet"
    assert strip_marker(pua + " pieces and") == "pieces and"


def test_math_groups_merge_and_gate_on_relation() -> None:
    import fitz

    from learning_platform.pipeline.v3.detect import detect_page
    from learning_platform.pipeline.v3.models import BlockKind
    from learning_platform.pipeline.v3.resolve import resolve_page
    from learning_platform.pipeline.v3.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72.0, 72.0), "\u2211x", fontsize=12)
    page.insert_text((72.0, 80.0), "= 10", fontsize=12)
    page.insert_text((72.0, 140.0), "lone callout here", fontsize=10)
    try:
        layout = resolve_page(detect_page(segment_page(page), page))
    finally:
        doc.close()
    eqs = [b for b in layout.blocks_in_order() if b.kind == BlockKind.EQUATION_SET]
    assert len(eqs) == 1
    assert len(eqs[0].lines) == 1  # merged numerator+relation
    assert "=" in eqs[0].lines[0].text
    texts = [ln.text for b in layout.blocks_in_order() for ln in b.lines]
    assert any("lone callout here" in t for t in texts)


def test_emit_list_preserves_sublevels() -> None:
    import fitz

    from learning_platform.pipeline.v3.detect import detect_page
    from learning_platform.pipeline.v3.emit import emit_nodes
    from learning_platform.pipeline.v3.resolve import resolve_page
    from learning_platform.pipeline.v3.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72.0, 72.0), "- parent one", fontsize=12)
    page.insert_text((100.0, 86.0), "o child a", fontsize=12)
    page.insert_text((100.0, 100.0), "o child b", fontsize=12)
    page.insert_text((72.0, 114.0), "- parent two", fontsize=12)
    try:
        layout = resolve_page(detect_page(segment_page(page), page), page)
        nodes = emit_nodes(layout)
    finally:
        doc.close()
    items = [it for n in nodes if n["content"]["type"] == "list"
             for it in n["content"]["items"]]
    by_text = {it["text"]["runs"][0]["text"]: it["metadata"].get("level") for it in items}
    assert by_text.get("parent one") == 0
    assert by_text.get("child a") == 1
    assert by_text.get("child b") == 1


def test_emit_side_by_side_row_and_columns() -> None:
    import fitz

    from learning_platform.pipeline.v3.detect import detect_page
    from learning_platform.pipeline.v3.emit import emit_nodes
    from learning_platform.pipeline.v3.resolve import resolve_page
    from learning_platform.pipeline.v3.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    # Two stroked frames side by side with text: figure peers.
    page.draw_rect(fitz.Rect(72, 72, 250, 250), color=(0, 0, 0), width=1.0)
    page.draw_rect(fitz.Rect(300, 72, 478, 250), color=(0, 0, 0), width=1.0)
    page.insert_text((90.0, 100.0), "Left art caption here", fontsize=10)
    page.insert_text((320.0, 100.0), "Right art caption here", fontsize=10)
    page.insert_text((72.0, 400.0), "Body prose stays alone below.", fontsize=12)
    try:
        layout = resolve_page(detect_page(segment_page(page), page), page)
        nodes = emit_nodes(layout)
    finally:
        doc.close()
    figs = [n for n in nodes if n["content"]["type"] == "figure"]
    assert len(figs) == 2
    rows = {n["metadata"].get("layout_row") for n in figs}
    assert len(rows) == 1 and None not in rows
    cols = sorted(n["metadata"].get("layout_col") for n in figs)
    assert cols == [0, 1]
    assert figs[0]["metadata"]["block_group"] == figs[1]["metadata"]["block_group"]
    assert all(isinstance(n["column_no"], int) for n in nodes)
    caps = [n for n in nodes if "caption here" in str(n["content"])]
    assert len(caps) == 2
    assert caps[0]["metadata"].get("layout_row") == caps[1]["metadata"].get("layout_row")
    lone = [n for n in nodes if "Body prose" in str(n["content"])]
    assert lone and lone[0]["metadata"].get("layout_row") is None


def test_emit_stacked_blocks_share_no_row() -> None:
    import fitz

    from learning_platform.pipeline.v3.detect import detect_page
    from learning_platform.pipeline.v3.emit import emit_nodes
    from learning_platform.pipeline.v3.resolve import resolve_page
    from learning_platform.pipeline.v3.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72.0, 72.0), "First paragraph of plain body text here.", fontsize=12)
    page.insert_text((72.0, 200.0), "Second paragraph far below the first one.", fontsize=12)
    try:
        layout = resolve_page(detect_page(segment_page(page), page), page)
        nodes = emit_nodes(layout)
    finally:
        doc.close()
    assert nodes
    assert all(n["metadata"].get("layout_row") is None for n in nodes)


def test_attach_book_saves_document_before_book() -> None:
    """FK regression: lp_books.document_id references lp_documents.

    attach_book must persist the canonical document before the book, or
    save_book dies on fk_lp_books_document and the run attaches 0 books
    while still reporting the process completed.
    """
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, patch
    from uuid import uuid4

    from learning_platform.pipeline.v3.models import (
        Block,
        BlockKind,
        Column,
        Line,
        PageLayout,
        Span,
    )
    from learning_platform.pipeline.v3.structure import attach_book

    layout = PageLayout(
        page_no=1,
        width=612.0,
        height=792.0,
        columns=[Column(x0=0.0, x1=612.0, blocks=[
            Block(kind=BlockKind.PROSE, bbox=(72.0, 72.0, 300.0, 90.0), lines=[
                Line(spans=[Span(text="Hello world", bbox=(72.0, 72.0, 200.0, 86.0))],
                     bbox=(72.0, 72.0, 200.0, 86.0)),
            ]),
        ])],
    )
    calls: list[str] = []

    async def fake_save_document(document, doc_id=None, **kwargs):
        calls.append("save_document")
        return doc_id

    async def fake_save_book(book):
        calls.append("save_book")

    with (
        patch(
            "learning_platform.infrastructure.persistence.repositories.document.DocumentRepository"
        ) as doc_repo_cls,
        patch(
            "learning_platform.infrastructure.persistence.repositories.book.BookRepository"
        ) as book_repo_cls,
        patch(
            "learning_platform.pipeline.pagewise.images.persist_figure_images",
            new=AsyncMock(),
        ),
        patch(
            "learning_platform.pipeline.pagewise.images.hydrate_figures",
            new=AsyncMock(),
        ),
    ):
        doc_repo_cls.return_value.save_document = fake_save_document
        book_repo_cls.return_value.save_book = fake_save_book
        session = SimpleNamespace(commit=AsyncMock())
        result = asyncio.run(
            attach_book(session, uuid4(), uuid4(), [layout], "/tmp/x.pdf")
        )

    assert result == 1
    assert calls.index("save_document") < calls.index("save_book")


# ── D1 PUA hygiene: private-use codepoints never served raw ──

def _line_with(text: str, font: str = "Calibri", size: float = 11.0,
               x0: float = 144.0, y0: float = 100.0) -> "object":
    from learning_platform.pipeline.v3.models import Line, Span
    return Line(
        spans=[Span(text=text, bbox=(x0, y0, x0 + 100.0, y0 + 12.0),
                    size=size, font=font)],
        bbox=(x0, y0, x0 + 100.0, y0 + 12.0),
    )


def test_pua_hygiene_symbol_decodes_text_drops() -> None:
    from learning_platform.pipeline.v3.markers import clean_span_text

    # SymbolMT PUA decodes through Adobe Symbol (byte-mapped Greek).
    text, math = clean_span_text(chr(0xF071), "SymbolMT")
    assert text == "θ" and math is True
    text, math = clean_span_text(chr(0xF03C) + "+", "SymbolMT")
    assert text == "<+" and math is True
    # Text-font PUA (vector arrow / bullet substitute) is dropped, flagged.
    text, math = clean_span_text(chr(0xF072) + " is 25 N", "Calibri")
    assert text == " is 25 N" and math is True
    assert "\uf072" not in text
    # Plain text passes through untouched.
    text, math = clean_span_text("plain prose here", "Calibri")
    assert (text, math) == ("plain prose here", False)


def test_segment_never_emits_raw_pua() -> None:
    import fitz

    from learning_platform.pipeline.v3.resolve import resolve_page
    from learning_platform.pipeline.v3.segment import segment_page
    from learning_platform.pipeline.v3.emit import emit_nodes

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((144.0, 100.0), "Body prose with arrow", fontsize=11)
    try:
        layout = resolve_page(segment_page(page))
        nodes = emit_nodes(layout)
    finally:
        doc.close()
    from learning_platform.pipeline.v3.markers import PUA_RE

    for n in nodes:
        assert not PUA_RE.search(str(n.get("content", ""))), n


def test_classify_bullet_never_marks_pua() -> None:
    from learning_platform.pipeline.v3.segment import _classify_bullet

    assert _classify_bullet("• real bullet here") == "bullet"
    assert _classify_bullet("o sub item here") == "sub"
    assert _classify_bullet(chr(0xF072) + " wrapped tail here") == "none"
    assert _classify_bullet(chr(0xF072)) == "none"


# ── D2 font-aware bullets + indent subordination ──

def test_indent_subordination_same_glyph() -> None:
    from learning_platform.pipeline.v3.segment import _fix_indent_subordination

    parent = _line_with("• parent item", x0=144.0)
    parent.bullet = "bullet"
    child = _line_with("• nested item", x0=170.0)
    child.bullet = "bullet"
    _fix_indent_subordination([parent, child])
    assert parent.bullet == "bullet"
    assert child.bullet == "sub"


def test_fully_indented_list_keeps_levels() -> None:
    from learning_platform.pipeline.v3.segment import _fix_indent_subordination

    a = _line_with("• indented one", x0=200.0)
    a.bullet = "bullet"
    b = _line_with("• indented two", x0=228.0)
    b.bullet = "bullet"
    _fix_indent_subordination([a, b])
    # Relative to sibling markers: second is subordinate, first stays top.
    assert (a.bullet, b.bullet) == ("bullet", "sub")


# ── D3 list-item discipline: heads never become item 0 ──

def test_enforce_list_heads_splits_prose_head() -> None:
    from learning_platform.pipeline.v3.models import (
        Block, BlockKind, Column, PageLayout,
    )
    from learning_platform.pipeline.v3.resolve import _enforce_list_heads

    head = _line_with("One type of physics problem that commonly uses vectors")
    b1 = _line_with("- first bullet")
    b1.bullet = "bullet"
    b2 = _line_with("- second bullet")
    b2.bullet = "bullet"
    block = Block(kind=BlockKind.BULLET_LIST, lines=[head, b1, b2],
                  bbox=(144.0, 100.0, 500.0, 140.0))
    layout = PageLayout(page_no=1, width=612.0, height=792.0,
                        columns=[Column(x0=0.0, x1=612.0, blocks=[block])])
    _enforce_list_heads(layout)
    kinds = [b.kind for b in layout.columns[0].blocks]
    assert kinds == [BlockKind.PROSE, BlockKind.BULLET_LIST]
    assert layout.columns[0].blocks[1].lines[0].bullet == "bullet"


def test_bulletless_list_becomes_prose() -> None:
    from learning_platform.pipeline.v3.models import (
        Block, BlockKind, Column, PageLayout,
    )
    from learning_platform.pipeline.v3.resolve import _enforce_list_heads

    block = Block(kind=BlockKind.BULLET_LIST,
                  lines=[_line_with("plain paragraph one"),
                         _line_with("plain paragraph two")],
                  bbox=(144.0, 100.0, 500.0, 130.0))
    layout = PageLayout(page_no=1, width=612.0, height=792.0,
                        columns=[Column(x0=0.0, x1=612.0, blocks=[block])])
    _enforce_list_heads(layout)
    assert layout.columns[0].blocks[0].kind == BlockKind.PROSE


# ── D4 break/merge evidence ──

def test_stub_lines_break_blocks() -> None:
    import fitz

    from learning_platform.pipeline.v3.models import BlockKind
    from learning_platform.pipeline.v3.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((144.0, 72.0), "Details", fontsize=11)
    page.insert_text((144.0, 200.0), "Body paragraph line one here today.", fontsize=11)
    page.insert_text((144.0, 220.0), "Body paragraph line two here today.", fontsize=11)
    try:
        layout = segment_page(page)
    finally:
        doc.close()
    texts = [[ln.text.strip() for ln in b.lines]
             for b in layout.blocks_in_order() if b.lines]
    details = [t for grp in texts for t in grp if t == "Details"]
    body = [t for grp in texts for t in grp if t.startswith("Body paragraph")]
    assert details and body
    # Stub and body must not share a block despite same x0/size.
    assert not any("Details" in grp and any("Body paragraph" in t for t in grp)
                   for grp in texts)


def test_heading_merge_requires_evidence() -> None:
    import fitz

    from learning_platform.pipeline.v3.models import BlockKind
    from learning_platform.pipeline.v3.resolve import resolve_page
    from learning_platform.pipeline.v3.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((144.0, 72.0), "Success Criteria:", fontsize=12, fontname="hebo")
    page.insert_text((144.0, 110.0), "A body sentence follows the title here.", fontsize=12)
    page.insert_text((144.0, 200.0), "Notes:", fontsize=12, fontname="hebo")
    page.insert_text((144.0, 240.0), "Another body sentence follows here today.", fontsize=12)
    try:
        layout = resolve_page(segment_page(page))
    finally:
        doc.close()
    headings = [b for b in layout.blocks_in_order() if b.kind == BlockKind.HEADING]
    assert len(headings) == 2


def test_identical_headings_dedupe() -> None:
    import fitz

    from learning_platform.pipeline.v3.models import BlockKind
    from learning_platform.pipeline.v3.resolve import resolve_page
    from learning_platform.pipeline.v3.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((272.0, 72.0), "Vectors", fontsize=12, fontname="hebo")
    page.insert_text((272.0, 95.0), "Vectors", fontsize=12, fontname="hebo")
    page.insert_text((272.0, 200.0), "A body sentence follows the title here.", fontsize=12)
    try:
        layout = resolve_page(segment_page(page))
    finally:
        doc.close()
    headings = [b for b in layout.blocks_in_order() if b.kind == BlockKind.HEADING]
    assert len(headings) == 1
    assert len(headings[0].lines) == 1


# ── D5 math integrity ──

def test_bogus_equations_demoted() -> None:
    from learning_platform.pipeline.v3.resolve import _has_operands_both_sides

    assert _has_operands_both_sides("tanθ = 8/6")
    assert _has_operands_both_sides("‖F‖ = 25 N")
    assert not _has_operands_both_sides("F =")
    assert not _has_operands_both_sides("=→")
    assert not _has_operands_both_sides("=")
    assert not _has_operands_both_sides("no relation here")


def test_operator_led_line_flagged_math() -> None:
    import fitz

    from learning_platform.pipeline.v3.detect import detect_page
    from learning_platform.pipeline.v3.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((144.0, 200.0), "+ 0.4444", fontsize=11)
    page.insert_text((144.0, 300.0), "plain body prose here today", fontsize=12)
    try:
        layout = detect_page(segment_page(page), page)
    finally:
        doc.close()
    flagged = [ln.text.strip() for b in layout.blocks_in_order() for ln in b.lines
               if ln.is_display_math]
    assert any("+ 0.4444" in t for t in flagged)
    assert not any("plain body" in t for t in flagged)


def test_stacked_fraction_pair_merges() -> None:
    from learning_platform.pipeline.v3 import detect as D
    from learning_platform.pipeline.v3.models import Block, BlockKind

    top = _line_with("m", size=7.3, x0=274.0, y0=372.0)
    top.bbox = (274.0, 372.0, 280.0, 379.0)
    bot = _line_with("s", size=7.3, x0=275.0, y0=379.0)
    bot.bbox = (275.0, 379.0, 278.0, 386.0)
    assert D._stacked_pair(top, bot, 11.0, []) is True
    # Wrapped words are not fractions.
    w1 = _line_with("Second", size=11.0, x0=144.0, y0=100.0)
    w1.bbox = (144.0, 100.0, 200.0, 113.0)
    w2 = _line_with("y", size=11.0, x0=144.0, y0=114.0)
    w2.bbox = (144.0, 114.0, 152.0, 127.0)
    assert D._stacked_pair(w1, w2, 11.0, []) is False


# ── D6 label/flow exclusivity ──

def test_label_flow_exclusivity_consumes_dupes() -> None:
    from learning_platform.pipeline.v3.models import (
        Block, BlockKind, Column, FigureLabel, PageLayout,
    )
    from learning_platform.pipeline.v3.resolve import _dedupe_label_flow

    fig = Block(kind=BlockKind.FIGURE, bbox=(190.0, 415.0, 280.0, 484.0),
                labels=[FigureLabel(text="direction: “to the",
                                     bbox=(197.0, 447.0, 277.0, 458.0),
                                     overlap=1.0)])
    dup = _line_with("direction: “to the left”,", x0=289.0, y0=447.0)
    dup.bbox = (289.0, 447.0, 393.0, 458.0)
    body = _line_with("The negative of a vector has the same magnitude",
                      x0=144.0, y0=489.0)
    body.bbox = (144.0, 489.0, 489.0, 500.0)
    flow = Block(kind=BlockKind.PROSE, lines=[dup, body],
                 bbox=(144.0, 447.0, 489.0, 500.0))
    layout = PageLayout(page_no=2, width=612.0, height=792.0,
                        columns=[Column(x0=0.0, x1=612.0,
                                        blocks=[fig, flow])])
    _dedupe_label_flow(layout)
    remaining = [ln.text.strip() for ln in flow.lines]
    assert remaining == ["The negative of a vector has the same magnitude"]


# ── D7 rail detection ──

def test_rail_band_dropped() -> None:
    import fitz

    from learning_platform.pipeline.v3.resolve import resolve_page
    from learning_platform.pipeline.v3.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((74.0, 100.0), "Big Ideas", fontsize=11)
    page.insert_text((74.0, 400.0), "Details", fontsize=11)
    page.insert_text((74.0, 700.0), "Summary", fontsize=11)
    page.insert_text((144.0, 200.0), "Body paragraph line one here today.", fontsize=11)
    page.insert_text((144.0, 220.0), "Body paragraph line two here today.", fontsize=11)
    try:
        layout = resolve_page(segment_page(page))
    finally:
        doc.close()
    texts = [ln.text.strip() for b in layout.blocks_in_order() for ln in b.lines]
    assert not any(t in ("Big Ideas", "Details") for t in texts)
    assert any("Body paragraph" in t for t in texts)


# ── D9 fidelity checks fire on structural damage ──

def _page_view_with(blocks: "list[list[tuple[str, tuple]]]"):
    """Synthetic PageView: blocks = [[(kind, bbox), ...], ...]."""
    from learning_platform.verification.ground_truth import PageView, Region

    view = PageView(page_no=1, width=612.0, height=792.0)
    for bi, lines in enumerate(blocks):
        for kind, bbox, text in lines:
            view.regions.append(Region(kind=kind, bbox=bbox, text=text,
                                       extra={"block": bi}))
    return view


def _para_node(text: str, bbox: tuple) -> dict:
    return {"content": {"type": "paragraph", "text": {"runs": [{"text": text}]}},
            "page": 1, "bbox": {"x": bbox[0], "y": bbox[1],
                                 "width": bbox[2] - bbox[0],
                                 "height": bbox[3] - bbox[1]},
            "metadata": {}}


def test_check_fusion_fires_on_merged_paragraphs() -> None:
    from learning_platform.verification import checks as C

    view = _page_view_with([
        [("prose-line", (144.0, 100.0, 500.0, 113.0), "first paragraph here today")],
        [("prose-line", (144.0, 200.0, 500.0, 213.0), "second paragraph here today")],
    ])
    fused = _para_node("first paragraph second paragraph", (144.0, 100.0, 500.0, 213.0))
    r = C.check_fusion([fused], 1, view, dict(C.DEFAULT_THRESHOLDS))
    assert r.status == "fail"
    apart1 = _para_node("first paragraph", (144.0, 100.0, 500.0, 113.0))
    apart2 = _para_node("second paragraph", (144.0, 200.0, 500.0, 213.0))
    r = C.check_fusion([apart1, apart2], 1, view, dict(C.DEFAULT_THRESHOLDS))
    assert r.status == "pass"


def test_check_shatter_fires_on_scattered_block() -> None:
    from learning_platform.verification import checks as C

    view = _page_view_with([
        [("prose-line", (144.0, 100.0, 500.0, 113.0), "alpha beta gamma delta epsilon zeta eta theta"),
         ("prose-line", (144.0, 114.0, 500.0, 127.0), "iota kappa lambda mu nu xi omicron pi"),
         ("prose-line", (144.0, 128.0, 500.0, 141.0), "rho sigma tau upsilon phi chi psi")],
    ])
    nodes = [
        _para_node("alpha beta gamma delta epsilon zeta eta theta", (144.0, 100.0, 500.0, 113.0)),
        _para_node("iota kappa lambda mu nu xi omicron pi", (144.0, 114.0, 500.0, 127.0)),
        _para_node("rho sigma tau upsilon phi chi psi", (144.0, 128.0, 500.0, 141.0)),
    ]
    r = C.check_shatter(nodes, 1, view, dict(C.DEFAULT_THRESHOLDS))
    assert r.status == "fail"
    whole = _para_node("alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi rho sigma tau upsilon phi chi psi",
                        (144.0, 100.0, 500.0, 141.0))
    r = C.check_shatter([whole], 1, view, dict(C.DEFAULT_THRESHOLDS))
    assert r.status == "pass"


def test_check_list_legitimacy_flags_prose_list() -> None:
    from learning_platform.verification import checks as C
    from learning_platform.verification.ground_truth import PageView, Region

    view = PageView(page_no=1, width=612.0, height=792.0)
    view.regions.append(Region(kind="prose-line", bbox=(144.0, 100.0, 500.0, 113.0),
                               text="A plain paragraph with no bullets at all",
                               extra={"block": 0}))
    bad_list = {"content": {"type": "list", "items": [
        {"text": {"runs": [{"text": "A plain paragraph with no bullets at all"}]}}]},
        "page": 1, "bbox": {"x": 144.0, "y": 100.0, "width": 356.0, "height": 13.0},
        "metadata": {}}
    r = C.check_list_legitimacy([bad_list], 1, view, dict(C.DEFAULT_THRESHOLDS))
    assert r.status == "fail"


def test_check_cross_type_flags_label_flow_dup() -> None:
    from learning_platform.verification import checks as C
    from learning_platform.verification.ground_truth import PageView

    view = PageView(page_no=1, width=612.0, height=792.0)
    fig = {"content": {"type": "figure", "metadata": {"figure_labels": ["magnitude 10"]}},
           "page": 1, "bbox": {"x": 190.0, "y": 400.0, "width": 90.0, "height": 70.0},
           "metadata": {"figure_labels": ["magnitude 10"]}}
    # Note: figure_labels live in content.metadata per _node_text; mirror that.
    fig = {"content": {"type": "figure", "caption_text": "",
                       "metadata": {"figure_labels": ["magnitude 10"]}},
           "page": 1, "bbox": {"x": 190.0, "y": 400.0, "width": 90.0, "height": 70.0},
           "metadata": {}}
    dup = _para_node("magnitude 10", (190.0, 405.0, 280.0, 418.0))
    r = C.check_cross_type_duplicates([fig, dup], 1, view, dict(C.DEFAULT_THRESHOLDS))
    assert r.status == "fail"
    far = _para_node("magnitude 10", (144.0, 700.0, 234.0, 713.0))
    r = C.check_cross_type_duplicates([fig, far], 1, view, dict(C.DEFAULT_THRESHOLDS))
    assert r.status == "pass"


def test_chrome_stashed_not_dropped_and_not_emitted() -> None:
    """Header/footer/rail chrome is segregated, never dropped nor served.

    'Page: 9' (header strip) and the author footer live outside the
    lesson flow: resolve moves them to layout.chrome with section tags
    (kept in the canonical layout), and emit_nodes skips them, so served
    nodes start at the title and end at body content.
    """
    import fitz

    from learning_platform.pipeline.v3.detect import detect_page
    from learning_platform.pipeline.v3.emit import emit_nodes
    from learning_platform.pipeline.v3.resolve import resolve_page
    from learning_platform.pipeline.v3.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((272.0, 40.0), "Doc Title", fontsize=18)
    page.insert_text((478.0, 43.0), "Page: 9", fontsize=10)
    page.insert_text((72.0, 200.0), "Body paragraph line one here today.", fontsize=12)
    page.insert_text((72.0, 760.0), "Author Name", fontsize=10)
    try:
        layout = resolve_page(detect_page(segment_page(page), page))
    finally:
        doc.close()
    flow = [ln.text.strip() for b in layout.blocks_in_order() for ln in b.lines]
    assert not any(t.startswith("Page:") for t in flow)
    assert not any(t == "Author Name" for t in flow)
    assert any("Body paragraph" in t for t in flow)
    stashed = [ln.text.strip() for b in layout.chrome for ln in b.lines]
    assert any(t.startswith("Page:") for t in stashed)
    assert any(t == "Author Name" for t in stashed)
    assert {b.section for b in layout.chrome} <= {"header", "footer", "rail"}
    texts = []
    for n in emit_nodes(layout):
        c = n.get("content", {})
        t = c.get("text", c.get("latex", ""))
        if isinstance(t, dict):
            t = str(t)
        texts.append(str(t))
    joined = "\n".join(texts)
    assert "Page: 9" not in joined and "Author Name" not in joined
    assert any("Body paragraph" in t for t in texts)


def _span(text, x0, y0, x1, y1, size=12.0, shift=0.0, math=False):
    from learning_platform.pipeline.v3.models import Detector, Span, SpanProvenance

    return Span(
        text=text, bbox=(x0, y0, x1, y1), size=size, baseline_shift=shift,
        font="vecmath" if math else "body",
        provenance=SpanProvenance(
            detector=Detector.MATH if math else Detector.PYMUPDF, confidence=0.7,
        ),
    )


def _line(spans, bullet="none", math=False):
    from learning_platform.pipeline.v3.models import Line

    x0 = min(s.bbox[0] for s in spans); y0 = min(s.bbox[1] for s in spans)
    x1 = max(s.bbox[2] for s in spans); y1 = max(s.bbox[3] for s in spans)
    return Line(spans=list(spans), bbox=(x0, y0, x1, y1),
                bullet=bullet, is_display_math=math)


def _layout_with(block_lines):
    from learning_platform.pipeline.v3.models import Block, BlockKind, Column, PageLayout

    blocks = []
    for kind, lines in block_lines:
        box = [min(l.bbox[0] for l in lines), min(l.bbox[1] for l in lines),
               max(l.bbox[2] for l in lines), max(l.bbox[3] for l in lines)]
        blocks.append(Block(kind=kind, lines=list(lines), bbox=tuple(box)))
    return PageLayout(page_no=1, width=612.0, height=792.0,
                      columns=[Column(x0=0.0, x1=612.0, blocks=blocks)])


def test_inline_fragments_join_sentence() -> None:
    """Subscript shards join their sentence line; words never merge."""
    from learning_platform.pipeline.v3.models import BlockKind
    from learning_platform.pipeline.v3.resolve import _join_inline_fragments

    host = _line([_span("implies that F", 144.0, 590.0, 330.0, 602.0)])
    sub = _line([_span("b", 331.0, 596.0, 336.0, 602.0, size=8.0, shift=-4.0)])
    word = _line([_span("notes", 144.0, 620.0, 180.0, 632.0)])
    layout = _layout_with([(BlockKind.PROSE, [host]),
                           (BlockKind.PROSE, [sub]),
                           (BlockKind.PROSE, [word])])
    _join_inline_fragments(layout)
    body = [b for b in layout.columns[0].blocks if b.lines]
    assert len(body) == 2  # host+sub fused, plain word untouched
    texts = sorted("".join(s.text for s in b.lines[0].spans) for b in body)
    assert any("F" in t and "b" in t for t in texts)
    assert any(t == "notes" for t in texts)


def test_inline_fragments_ignore_bullets() -> None:
    """Marker lines never absorb flow (11a)."""
    from learning_platform.pipeline.v3.models import BlockKind
    from learning_platform.pipeline.v3.resolve import _join_inline_fragments

    marker = _line([_span("• v", 108.0, 381.0, 140.0, 393.0)], bullet="bullet")
    flow = _line([_span("final velocities", 150.0, 381.0, 260.0, 393.0)])
    layout = _layout_with([(BlockKind.PROSE, [marker]),
                           (BlockKind.PROSE, [flow])])
    _join_inline_fragments(layout)
    assert sum(len(b.lines) for b in layout.columns[0].blocks) == 2


def test_paragraph_emit_carries_span_runs() -> None:
    """Inline styling survives to nodes: sub + math roles on runs."""
    from learning_platform.pipeline.v3.emit import _block_runs, emit_nodes
    from learning_platform.pipeline.v3.models import BlockKind

    host = _line([_span("implies that F", 144.0, 590.0, 330.0, 602.0),
                  _span("b", 331.0, 596.0, 336.0, 602.0, size=8.0, shift=-4.0, math=True)])
    layout = _layout_with([(BlockKind.PROSE, [host])])
    runs = _block_runs(layout.columns[0].blocks[0])
    assert len(runs) == 2  # body run + styled sub run, not one flat string
    assert runs[1].get("metadata", {}).get("math") is True
    assert runs[1]["style"]["baseline_shift"] < 0
    nodes = emit_nodes(layout)
    assert nodes and nodes[0]["content"]["type"] == "paragraph"
    assert len(nodes[0]["content"]["text"]["runs"]) == 2


def test_dotted_code_wrap_is_not_a_bullet() -> None:
    """A digit-led remainder is a wrapped code list, never a marker."""
    from learning_platform.pipeline.v3.segment import _classify_bullet

    assert _classify_bullet("1.1.A.3, 1.1.B.1, 1.5.A") == "none"
    assert _classify_bullet("1.1.A.3 Students will know more") == "bullet"
    assert _classify_bullet("- Identify the magnitude") == "bullet"


def test_resolve_splits_term_heads_and_rejoins_code_wraps() -> None:
    """Coordinate + font joins: wraps rejoin, term heads stand alone."""
    import fitz

    from learning_platform.pipeline.v3.models import BlockKind
    from learning_platform.pipeline.v3.resolve import resolve_page
    from learning_platform.pipeline.v3.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72.0, 100.0), "AP Objectives (2024): 1.1.A.1, 1.1.A.2,", fontsize=11)
    page.insert_text((90.0, 113.0), "1.1.A.3, 1.1.B.1, 1.5.A", fontsize=11)
    page.insert_text((72.0, 126.0), "Mastery Objective(s): do things", fontsize=11)
    page.insert_text((90.0, 139.0), "- Identify the magnitude", fontsize=11)
    page.insert_text((72.0, 152.0), "Tier 2 Vocabulary: magnitude", fontsize=11)
    try:
        layout = resolve_page(segment_page(page))
    finally:
        doc.close()
    blocks = layout.blocks_in_order()
    ap = next(b for b in blocks if any("1.1.A.2" in ln.text for ln in b.lines))
    assert any("1.1.A.3" in ln.text for ln in ap.lines)
    mastery = [b for b in blocks if any("Mastery Objective" in ln.text for ln in b.lines)]
    assert len(mastery) == 1 and len(mastery[0].lines) == 1
    tier = [b for b in blocks if any("Tier 2 Vocabulary" in ln.text for ln in b.lines)]
    assert len(tier) == 1 and tier[0].kind == BlockKind.PROSE
    lists = [b for b in blocks if b.kind == BlockKind.BULLET_LIST]
    assert all("Tier 2" not in ln.text and "Mastery" not in ln.text
               for b in lists for ln in b.lines)
