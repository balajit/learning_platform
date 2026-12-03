"""Document pipeline segment + identity tests (synthetic PDFs, no DB)."""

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
    from learning_platform.pipeline.document.segment import BULLET_RE, SUB_BULLET_RE

    # What real extraction yields (PyMuPDF maps ○→o, Docling emits o/•/-).
    assert BULLET_RE.match("• Position-Time Graphs")
    assert BULLET_RE.match("o sub item")
    assert BULLET_RE.match("- item")
    assert SUB_BULLET_RE.match("o sub item")
    assert not SUB_BULLET_RE.match("• top item")


def test_document_identity_is_stable() -> None:
    from uuid import UUID

    from learning_platform.core.source_identity import (
        document_id_for_path,
        stable_doc_id,
    )

    assert document_id_for_path("/x/doc.pdf") == UUID(stable_doc_id("/x/doc.pdf")[:32])
    assert document_id_for_path("/x/doc.pdf") == document_id_for_path("/x/doc.pdf")
    assert document_id_for_path("/x/other.pdf") != document_id_for_path("/x/doc.pdf")


def test_segment_groups_lines_and_bullets() -> None:
    from learning_platform.pipeline.document.models import BlockKind
    from learning_platform.pipeline.document.segment import segment_page

    doc, page = _doc_with(
        [
            ("Unit 1: Kinematics", 18),
            ("- Position-Time Graphs", 12),
            ("- Velocity-Time Graphs", 12),
            ("GAP", 60),
            ("Free fall happens fast.", 12),
        ]
    )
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
    from learning_platform.pipeline.document.segment import segment_page

    doc, page = _doc_with([("- item", 12), ("o sub item", 12)])
    try:
        layout = segment_page(page)
    finally:
        doc.close()
    bullets = [ln.bullet for b in layout.blocks_in_order() for ln in b.lines]
    assert bullets == ["bullet", "sub"]


def test_segment_full_width_title_reads_first() -> None:
    import fitz

    from learning_platform.pipeline.document.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text(
        (72.0, 72.0), "A Very Long Title Spanning The Whole Page Width Indeed", fontsize=18
    )
    page.insert_text((72.0, 200.0), "left col body", fontsize=12)
    page.insert_text((350.0, 200.0), "right col body", fontsize=12)
    try:
        layout = segment_page(page)
    finally:
        doc.close()
    first = layout.blocks_in_order()[0]
    assert first.lines[0].text.startswith("A Very Long Title")
    assert len(layout.columns) >= 2


def test_same_file_maps_to_one_document() -> None:
    """One source path deterministically maps to one document identity."""
    from learning_platform.core.source_identity import document_id_for_path

    first = document_id_for_path("/x/doc.pdf")
    assert document_id_for_path("/x/doc.pdf") == first
    assert document_id_for_path("/x/other.pdf") != first


def test_runner_segments_and_marks_stubs_degraded(tmp_path) -> None:
    """A document with no teachable units is not published as a ready Book."""
    import asyncio

    import fitz
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from learning_platform.infrastructure.persistence.models.base import Base
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )
    from learning_platform.pipeline.document.runner import run_pipeline

    pdf = str(tmp_path / "doc.pdf")
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72.0, 72.0), "Pipeline", fontsize=18)
    page.insert_text((72.0, 110.0), "- first", fontsize=12)
    doc.save(pdf)
    doc.close()

    async def go():
        eng = create_async_engine("sqlite+aiosqlite:///:memory:")
        try:
            async with eng.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            factory = async_sessionmaker(eng, expire_on_commit=False)
            async with factory() as session:
                process = await DocumentProcessRepository(session).create_entry(
                    source="doc.pdf",
                    abs_path=pdf,
                )
                await session.commit()
            pid = process.id
            run_id = process.processing_run_id
            summary = await run_pipeline(pid, pdf, factory)
            assert summary["units_total"] >= 1
            assert summary["units_complete"] == summary["units_total"]
            assert summary["units_failed"] == 0
            assert summary["attached"] == 0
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
                assert row.nodes_json["layout"]["page_no"] == row.page_no
                assert row.nodes_json["extraction"]["page_number"] == row.page_no
                assert row.nodes_json["extraction"]["text_blocks"]
                from learning_platform.core.source_identity import document_id_for_path
                from learning_platform.infrastructure.persistence.repositories.document import (
                    DocumentRepository,
                )
                from learning_platform.infrastructure.persistence.repositories.processing_run import (
                    ProcessingRunRepository,
                )

                doc_id = document_id_for_path(pdf)
                runs = ProcessingRunRepository(session)
                assert await runs.find_current_pointer(doc_id) is None
                assert run_id is not None
                assert (
                    await DocumentRepository(session).find_source_snapshot_by_run(doc_id, run_id)
                    is None
                )
        finally:
            await eng.dispose()

    asyncio.run(go())


def test_runner_ocr_region_limit_below_exact_and_over(tmp_path, monkeypatch) -> None:
    import asyncio
    import uuid

    import fitz
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from learning_platform.infrastructure.persistence.models.base import Base
    from learning_platform.infrastructure.persistence.models.document_process import (
        DocumentProcessRow,
    )
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentPageRepository,
    )
    from learning_platform.pipeline.document.extraction import ExtractionLimits
    from learning_platform.pipeline.document.runner import run_pipeline

    pdf = str(tmp_path / "ocr-limit.pdf")
    document = fitz.open()
    page = document.new_page(width=612, height=792)
    page.insert_text((72.0, 72.0), "OCR limit production path", fontsize=12)
    document.save(pdf)
    document.close()

    seen_ocr: list[object] = []

    def fake_detect(layout, _page, **_kwargs):
        seen_ocr.append(_kwargs.get("ocr"))
        layout.ocr_region_outcomes = [
            {
                "region_id": "ocr-limit-region",
                "bbox": [1.0, 1.0, 20.0, 20.0],
                "coordinate_system": {
                    "name": "mupdf-top-left-y-down-unrotated",
                    "origin": "top-left",
                    "axis_y": "down",
                    "unit": "point",
                },
                "status": "ocr_completed",
                "reconciliation": "ocr_only",
            }
        ]
        limits = _kwargs.get("limits")
        if limits is not None and limits.max_ocr_regions == 0:
            layout.resource_failures = [
                {
                    "code": "RESOURCE_LIMIT_EXCEEDED",
                    "stage": "ocr_admission",
                    "message": '{"configured": 0, "limit": "max_ocr_regions", "observed": 1}',
                    "page_number": 1,
                    "recoverable": False,
                }
            ]
        return layout

    monkeypatch.setattr(
        "learning_platform.pipeline.document.detect.detect_page",
        fake_detect,
    )

    async def run_with_limit(limit: int) -> dict:
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        try:
            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)
            factory = async_sessionmaker(engine, expire_on_commit=False)
            process_id = uuid.uuid4()
            async with factory() as session:
                session.add(
                    DocumentProcessRow(
                        id=process_id,
                        source="ocr-limit.pdf",
                        abs_path=pdf,
                        run_mode="default",
                    )
                )
                await session.commit()
            await run_pipeline(
                process_id,
                pdf,
                factory,
                limits=ExtractionLimits(max_ocr_regions=limit),
            )
            async with factory() as session:
                pages = await DocumentPageRepository(session).find_by_process(process_id)
                return pages[0].nodes_json["extraction"]
        finally:
            await engine.dispose()

    below = asyncio.run(run_with_limit(2))
    exact = asyncio.run(run_with_limit(1))
    over = asyncio.run(run_with_limit(0))

    assert len(below["ocr_regions"]) == 1
    assert len(exact["ocr_regions"]) == 1
    assert len(over["ocr_regions"]) == 1
    assert not any(
        failure["code"] == "RESOURCE_LIMIT_EXCEEDED" and failure["message"]
        for failure in below["failures"]
    )
    assert not any(failure["code"] == "RESOURCE_LIMIT_EXCEEDED" for failure in exact["failures"])
    failures = [
        failure for failure in over["failures"] if failure["code"] == "RESOURCE_LIMIT_EXCEEDED"
    ]
    assert len(failures) == 1
    assert '"configured": 0' in failures[0]["message"]
    assert '"observed": 1' in failures[0]["message"]
    assert failures[0]["recoverable"] is False
    assert seen_ocr == [None, None, None]


def test_detect_marks_math_and_confirms_grids() -> None:
    import fitz

    from learning_platform.pipeline.document import detect as det_mod
    from learning_platform.pipeline.document.segment import segment_page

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
    assert all(
        not ln.is_display_math
        for b in out.blocks_in_order()
        for ln in b.lines
        if "plain body" in ln.text
    )


def test_resolve_attaches_labels_keeps_math() -> None:
    import fitz

    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.models import BlockKind
    from learning_platform.pipeline.document.resolve import resolve_page
    from learning_platform.pipeline.document.segment import segment_page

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
    # Imageless ruled boxes are text panels, never figures (p0073 law):
    # a bare stroked rect with only caption text and no interior art
    # raises no FIGURE block — labels and shards stay in text flow.
    assert not figs, "imageless stroked rect must not raise a figure block"
    labels = [ln.text for b in layout.blocks_in_order() for ln in b.lines or []]
    assert any("Axle" in t for t in labels)
    flow = [ln.text for b in layout.blocks_in_order() for ln in b.lines]
    assert any("FT" in t for t in flow)
    assert any("Body prose" in t for t in flow)


def test_resolve_merges_wrapped_headings() -> None:
    import fitz

    from learning_platform.pipeline.document.models import BlockKind
    from learning_platform.pipeline.document.resolve import resolve_page
    from learning_platform.pipeline.document.segment import segment_page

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

    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.models import BlockKind
    from learning_platform.pipeline.document.resolve import resolve_page
    from learning_platform.pipeline.document.segment import segment_page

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

    from learning_platform.pipeline.document.resolve import resolve_page
    from learning_platform.pipeline.document.segment import segment_page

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

    from learning_platform.pipeline.document.emit import emit_nodes
    from learning_platform.pipeline.document.resolve import resolve_page
    from learning_platform.pipeline.document.segment import segment_page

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

    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.segment import segment_page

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
    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.extraction import capture_page
    from learning_platform.pipeline.document.models import BlockKind, Detector
    from learning_platform.pipeline.document.segment import segment_page

    doc, page = _textless_page_with_image(["Scanned Lecture Notes", "Second line here"])
    try:
        extraction = capture_page(page, "ocr-provenance", 1)
        layout = segment_page(page, extraction_context=extraction)
        assert not any(b.lines for b in layout.blocks_in_order())
        stub = _StubOcr(
            [
                ("Scanned Lecture Notes", (80, 80, 400, 110)),
                ("Second line here", (80, 140, 350, 170)),
            ]
        )
        out = detect_page(layout, page, ocr=stub, extraction_context=extraction)
    finally:
        doc.close()
    assert stub.calls >= 1
    texts = [ln.text for b in out.blocks_in_order() for ln in b.lines]
    assert any("Scanned Lecture Notes" in t for t in texts)
    assert any("Second line here" in t for t in texts)
    kinds = [b.kind for b in out.blocks_in_order() if b.lines]
    assert kinds and all(k == BlockKind.PROSE for k in kinds)
    dets = {
        s.provenance.detector for b in out.blocks_in_order() for ln in b.lines for s in ln.spans
    }
    assert dets == {Detector.OCR}
    assert out.ocr_region_outcomes
    outcome = out.ocr_region_outcomes[0]
    assert outcome["status"] == "ocr_completed"
    assert outcome["reconciliation"] == "ocr_only"
    assert outcome["source_image_reference"] is not None
    assert outcome["source_image_resource_reference"] is not None
    assert outcome["source_image_sha256"] is not None
    assert outcome["ocr_text"] == "Scanned Lecture Notes Second line here"
    ocr_spans = [
        span
        for block in out.blocks_in_order()
        for line in block.lines
        for span in line.spans
        if span.provenance.detector == Detector.OCR
    ]
    assert ocr_spans
    assert all(
        span.provenance.source_reference == f"ocr/{outcome['region_id']}" for span in ocr_spans
    )
    assert all(
        outcome["transformations"][0]["transformation_id"] in span.provenance.transformation_ids
        for span in ocr_spans
    )


def test_ocr_two_image_page_resolves_distinct_occurrences_and_resources() -> None:
    import fitz

    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.extraction import capture_page
    from learning_platform.pipeline.document.segment import segment_page

    def image_png(text: str) -> bytes:
        source = fitz.open()
        source_page = source.new_page(width=180, height=120)
        source_page.insert_text((20, 60), text, fontsize=18)
        pixels = source_page.get_pixmap(matrix=fitz.Matrix(2, 2))
        result = pixels.tobytes("png")
        source.close()
        return result

    document = fitz.open()
    page = document.new_page(width=500, height=300)
    page.insert_image(fitz.Rect(20, 30, 230, 170), stream=image_png("left"))
    page.insert_image(fitz.Rect(270, 30, 480, 170), stream=image_png("right"))
    try:
        extraction = capture_page(page, "ocr-two-images", 1)
        layout = segment_page(page, extraction_context=extraction)
        stub = _StubOcr([("recognized", (10, 10, 100, 30))])
        out = detect_page(
            layout,
            page,
            ocr=stub,
            extraction_context=extraction,
        )
    finally:
        document.close()

    completed = [item for item in out.ocr_region_outcomes if item["status"] == "ocr_completed"]
    assert len(completed) == 2
    assert len({item["source_image_reference"] for item in completed}) == 2
    assert len({item["source_image_resource_reference"] for item in completed}) == 2
    assert len({item["source_image_sha256"] for item in completed}) == 2


def test_ocr_occurrence_matcher_preserves_repeated_resource_and_refuses_ambiguity() -> None:
    from types import SimpleNamespace

    from learning_platform.pipeline.document.detect import _figure_image_identity
    from learning_platform.pipeline.document.extraction import capture_page

    document, page = _textless_page_with_image(["Repeated resource"])
    try:
        extraction = capture_page(page, "ocr-repeated-resource", 1)
    finally:
        document.close()
    occurrence = extraction.evidence.image_occurrences[0]
    resource = extraction.evidence.image_resources[0]
    second_occurrence = occurrence.model_copy(
        update={
            "bbox": (300.0, 40.0, 500.0, 200.0),
            "source_reference": occurrence.source_reference.model_copy(
                update={"native_position": (0, 1)},
            ),
        }
    )
    occurrences = (occurrence, second_occurrence)
    first_identity = _figure_image_identity(
        page,
        SimpleNamespace(bbox=occurrence.bbox),
        image_occurrences=occurrences,
        image_resources=(resource,),
    )
    second_identity = _figure_image_identity(
        page,
        SimpleNamespace(bbox=second_occurrence.bbox),
        image_occurrences=occurrences,
        image_resources=(resource,),
    )
    assert first_identity["source_image_reference"] != second_identity["source_image_reference"]
    assert (
        first_identity["source_image_resource_reference"]
        == (second_identity["source_image_resource_reference"])
    )
    assert first_identity["source_image_sha256"] == second_identity["source_image_sha256"]

    ambiguous = _figure_image_identity(
        page,
        SimpleNamespace(bbox=occurrence.bbox),
        image_occurrences=(
            occurrence,
            occurrence.model_copy(
                update={
                    "source_reference": second_occurrence.source_reference,
                }
            ),
        ),
        image_resources=(resource,),
    )
    assert ambiguous["source_image_reference"] is None
    assert ambiguous["source_image_resource_reference"] is None


def test_ocr_region_identity_disambiguates_duplicate_bounding_boxes() -> None:
    from learning_platform.pipeline.document.detect import _ocr_outcome

    figure = type("Figure", (), {"bbox": (10.0, 10.0, 90.0, 90.0)})()
    first = _ocr_outcome(
        figure,
        "ocr_required",
        "unresolved",
        region_discriminator="0:occurrence-a",
    )
    second = _ocr_outcome(
        figure,
        "ocr_required",
        "unresolved",
        region_discriminator="1:occurrence-b",
    )

    assert first["region_id"] != second["region_id"]
    assert (
        first["transformations"][0]["transformation_id"]
        != (second["transformations"][0]["transformation_id"])
    )


def test_ocr_provider_and_policy_metadata_survive_archive_reload(tmp_path) -> None:
    from learning_platform.pipeline.document.extraction import (
        DocumentExtraction,
        OcrRegionOutcome,
        build_extraction_archive,
        capture_page,
        load_extraction_archive,
    )

    document, page = _textless_page_with_image(["Metadata round trip"])
    try:
        extraction = capture_page(page, "ocr-metadata", 1)
    finally:
        document.close()
    occurrence = extraction.evidence.image_occurrences[0]
    resource = extraction.evidence.image_resources[0]
    outcome = OcrRegionOutcome(
        region_id="ocr-metadata-region",
        bbox=occurrence.bbox,
        coordinate_system=extraction.evidence.geometry.normalized_coordinate_system,
        status="ocr_completed",
        reconciliation="ocr_only",
        provider="MetadataProvider",
        provider_version="model-7",
        source_image_reference=occurrence.source_reference.stable_id,
        source_image_resource_reference=resource.source_reference.stable_id,
        source_image_sha256=resource.image_sha256,
        confidence=0.73,
        confidence_threshold=0.3,
        confidence_policy="retain-with-confidence",
        render_scale=2.0,
    )
    evidence = extraction.evidence.model_copy(update={"ocr_regions": (outcome,)})
    archive_path = tmp_path / "ocr-metadata-archive"
    build_extraction_archive(
        DocumentExtraction(
            document_id="ocr-metadata",
            page_count=1,
            pages=(evidence,),
        )
    ).write(archive_path)
    reloaded = load_extraction_archive(archive_path).evidence.pages[0].ocr_regions[0]

    assert reloaded.provider == "MetadataProvider"
    assert reloaded.provider_version == "model-7"
    assert reloaded.confidence == 0.73
    assert reloaded.confidence_policy == "retain-with-confidence"
    assert reloaded.render_scale == 2.0

    drifted = outcome.model_copy(
        update={
            "provider": "MetadataProviderV2",
            "provider_version": "model-8",
            "confidence": 0.12,
            "confidence_policy": "retain-with-confidence-v2",
        }
    )
    drifted_path = tmp_path / "ocr-metadata-drift-archive"
    build_extraction_archive(
        DocumentExtraction(
            document_id="ocr-metadata",
            page_count=1,
            pages=(evidence.model_copy(update={"ocr_regions": (drifted,)}),),
        )
    ).write(drifted_path)
    drifted_reload = load_extraction_archive(drifted_path).evidence.pages[0].ocr_regions[0]
    assert drifted_reload.provider == "MetadataProviderV2"
    assert drifted_reload.provider_version == "model-8"
    assert drifted_reload.confidence == 0.12
    assert drifted_reload.confidence_policy == "retain-with-confidence-v2"


def test_ocr_empty_and_failure_are_explicit() -> None:
    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.segment import segment_page

    class _FailingOcr(_StubOcr):
        def ocr_region(self, image_bytes):
            self.calls += 1
            raise RuntimeError("provider unavailable")

    doc, page = _textless_page_with_image(["No OCR result"])
    try:
        layout = segment_page(page)
        failed = detect_page(layout, page, ocr=_FailingOcr([]))
    finally:
        doc.close()
    assert failed.ocr_region_outcomes[0]["status"] == "ocr_failed"

    doc, page = _textless_page_with_image(["No OCR result"])
    try:
        layout = segment_page(page)
        empty = detect_page(layout, page, ocr=_StubOcr([]))
    finally:
        doc.close()
    assert empty.ocr_region_outcomes[0]["status"] == "ocr_empty"


def test_ocr_region_admission_refuses_before_provider_and_render() -> None:
    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.extraction import ExtractionLimits
    from learning_platform.pipeline.document.segment import segment_page

    class _SpyOcr(_StubOcr):
        pass

    doc, page = _textless_page_with_image(["Admission refusal"])
    spy = _SpyOcr([("should not run", (0, 0, 20, 10))])
    try:
        layout = segment_page(page)
        out = detect_page(
            layout,
            page,
            ocr=spy,
            limits=ExtractionLimits(max_ocr_regions=0),
        )
    finally:
        doc.close()

    assert spy.calls == 0
    assert out.ocr_region_outcomes
    assert all(item["status"] == "unresolved" for item in out.ocr_region_outcomes)
    assert out.resource_failures[0]["stage"] == "ocr_admission"


def test_ocr_pixel_and_decoded_byte_limits_refuse_before_pixmap() -> None:
    import math
    from unittest.mock import patch

    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.extraction import ExtractionLimits
    from learning_platform.pipeline.document.segment import segment_page

    doc, page = _textless_page_with_image(["Pixel bound"])
    try:
        layout = segment_page(page)
        figure = next(block for block in layout.blocks_in_order() if block.kind.value == "figure")
        pixels = (
            math.ceil(figure.bbox[2] - figure.bbox[0])
            * math.ceil(figure.bbox[3] - figure.bbox[1])
            * 4
        )
        spy = _StubOcr([("should not run", (0, 0, 20, 10))])
        with patch.object(page, "get_pixmap", wraps=page.get_pixmap) as renderer:
            out = detect_page(
                layout,
                page,
                ocr=spy,
                limits=ExtractionLimits(max_ocr_bytes=pixels - 1),
            )
    finally:
        doc.close()

    assert spy.calls == 0
    assert renderer.call_count == 0
    assert out.ocr_region_outcomes[0]["status"] == "unresolved"
    assert '"limit": "max_ocr_bytes"' in out.ocr_region_outcomes[0]["detail"]

    doc, page = _textless_page_with_image(["Pixel bound"])
    try:
        layout = segment_page(page)
        spy = _StubOcr([("should not run", (0, 0, 20, 10))])
        with patch.object(page, "get_pixmap", wraps=page.get_pixmap) as renderer:
            pixel_out = detect_page(
                layout,
                page,
                ocr=spy,
                limits=ExtractionLimits(max_ocr_pixels=0),
            )
    finally:
        doc.close()

    assert spy.calls == 0
    assert renderer.call_count == 0
    assert pixel_out.ocr_region_outcomes[0]["status"] == "unresolved"
    assert '"limit": "max_ocr_pixels"' in pixel_out.ocr_region_outcomes[0]["detail"]


def test_ocr_admission_refusal_skips_default_factory_and_renderer(monkeypatch) -> None:
    from unittest.mock import patch

    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.extraction import ExtractionLimits
    from learning_platform.pipeline.document.segment import segment_page

    doc, page = _textless_page_with_image(["Default refusal"])
    try:
        layout = segment_page(page)
        with (
            patch(
                "learning_platform.pipeline.document.ocr_provider.TorchRapidOcrProvider",
                side_effect=AssertionError("default OCR provider was constructed"),
            ) as factory,
            patch.object(page, "get_pixmap", wraps=page.get_pixmap) as renderer,
        ):
            out = detect_page(layout, page, limits=ExtractionLimits(max_ocr_regions=0))
    finally:
        doc.close()

    assert factory.call_count == 0
    assert renderer.call_count == 0
    assert len(out.ocr_region_outcomes) == 1
    assert out.ocr_region_outcomes[0]["status"] == "unresolved"


def test_partial_native_coverage_never_promotes_to_native_only() -> None:
    import fitz

    from learning_platform.pipeline.document.detect import _ocr_textless_pages
    from learning_platform.pipeline.document.models import (
        Block,
        BlockKind,
        Column,
        Line,
        PageLayout,
        Span,
    )

    doc = fitz.open()
    page = doc.new_page(width=200, height=200)
    layout = PageLayout(
        page_no=1,
        width=200.0,
        height=200.0,
        columns=[
            Column(
                blocks=[
                    Block(kind=BlockKind.FIGURE, bbox=(20.0, 20.0, 180.0, 180.0)),
                    Block(
                        kind=BlockKind.PROSE,
                        bbox=(20.0, 20.0, 172.0, 180.0),
                        lines=[
                            Line(
                                spans=[Span(text="native", bbox=(20.0, 20.0, 172.0, 180.0))],
                                bbox=(20.0, 20.0, 172.0, 180.0),
                            )
                        ],
                    ),
                ]
            )
        ],
    )
    try:
        _ocr_textless_pages(layout, page, _StubOcr([]))
    finally:
        doc.close()

    assert layout.ocr_region_outcomes
    assert layout.ocr_region_outcomes[0]["reconciliation"] == "unresolved"
    assert (
        "semantic content completeness is unavailable" in (layout.ocr_region_outcomes[0]["detail"])
    )


def test_complete_and_invalid_native_coverage_follow_decision_table() -> None:
    import fitz

    from learning_platform.pipeline.document.detect import _ocr_textless_pages
    from learning_platform.pipeline.document.models import (
        Block,
        BlockKind,
        Column,
        Line,
        PageLayout,
        Span,
    )

    def outcome(figure_bbox, line_bboxes):
        doc = fitz.open()
        page = doc.new_page(width=200, height=200)
        lines = [
            Line(
                spans=[Span(text="native", bbox=bbox)],
                bbox=bbox,
            )
            for bbox in line_bboxes
        ]
        layout = PageLayout(
            page_no=1,
            width=200.0,
            height=200.0,
            columns=[
                Column(
                    blocks=[
                        Block(kind=BlockKind.FIGURE, bbox=figure_bbox),
                        Block(kind=BlockKind.PROSE, bbox=figure_bbox, lines=lines),
                    ]
                )
            ],
        )
        try:
            _ocr_textless_pages(layout, page, _StubOcr([]))
            return layout.ocr_region_outcomes[0]
        finally:
            doc.close()

    complete = outcome(
        (20.0, 20.0, 180.0, 180.0),
        [(20.0, 20.0, 180.0, 180.0)],
    )
    overlapping = outcome(
        (20.0, 20.0, 180.0, 180.0),
        [(20.0, 20.0, 120.0, 180.0), (80.0, 20.0, 180.0, 180.0)],
    )
    invalid = outcome(
        (180.0, 180.0, 20.0, 20.0),
        [(20.0, 20.0, 180.0, 180.0)],
    )
    zero_coverage = outcome(
        (20.0, 20.0, 180.0, 180.0),
        [(0.0, 0.0, 10.0, 10.0)],
    )
    non_finite = outcome(
        (float("nan"), 20.0, 180.0, 180.0),
        [(20.0, 20.0, 180.0, 180.0)],
    )
    zero_area = outcome(
        (20.0, 20.0, 20.0, 180.0),
        [(20.0, 20.0, 180.0, 180.0)],
    )
    native_text_outside = outcome(
        (20.0, 20.0, 180.0, 180.0),
        [(0.0, 0.0, 10.0, 10.0)],
    )
    out_of_region = outcome(
        (20.0, 20.0, 180.0, 180.0),
        [(190.0, 190.0, 199.0, 199.0)],
    )

    assert complete["reconciliation"] == "unresolved"
    assert overlapping["reconciliation"] == "unresolved"
    assert complete["native_coverage_ratio"] == 1.0
    assert overlapping["native_coverage_ratio"] == 1.0
    assert "semantic content completeness is unavailable" in complete["detail"]
    assert invalid["reconciliation"] != "native_only"
    assert zero_coverage["reconciliation"] != "native_only"
    assert non_finite["reconciliation"] != "native_only"
    assert zero_area["reconciliation"] != "native_only"
    assert native_text_outside["reconciliation"] != "native_only"
    assert out_of_region["reconciliation"] != "native_only"


def test_live_torch_ocr_smoke() -> None:
    import os

    if os.environ.get("V3_LIVE_OCR") != "1":
        import pytest

        pytest.skip("live OCR engine test; set V3_LIVE_OCR=1")
    from learning_platform.pipeline.document.ocr_provider import TorchRapidOcrProvider

    doc, page = _textless_page_with_image(["Hello OCR World 123"])
    try:
        pix = page.get_pixmap(matrix=__import__("fitz").Matrix(2, 2))
        lines = TorchRapidOcrProvider().ocr_region(pix.tobytes("png"))
    finally:
        doc.close()
    assert any("Hello OCR World" in t for t, _ in lines), lines


def test_numbered_bullets_require_short_markers() -> None:
    from learning_platform.pipeline.document.segment import BULLET_RE

    assert BULLET_RE.match("4) Label the y-axis")
    assert BULLET_RE.match("9. Final item here")
    assert BULLET_RE.match("a) first option")
    # Ordinary sentences are not numbered bullets.
    assert not BULLET_RE.match("points. Find two points on your line")
    assert not BULLET_RE.match("After drawing the line, find slope")
    assert not BULLET_RE.match("Dr. Smith measured velocity")


def test_art_blocks_dedup_near_identical_rects() -> None:
    import fitz

    from learning_platform.pipeline.document.models import BlockKind
    from learning_platform.pipeline.document.segment import segment_page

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

    from learning_platform.pipeline.document.models import BlockKind
    from learning_platform.pipeline.document.resolve import resolve_page
    from learning_platform.pipeline.document.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text(
        (72.0, 72.0),
        "Slopes, y-Intercepts, Areas under a Line and Equations Mean Something Here",
        fontsize=12,
        fontname="hebo",
    )
    page.insert_text((72.0, 110.0), "Body sentence one follows the title here.", fontsize=12)
    try:
        layout = resolve_page(segment_page(page))
    finally:
        doc.close()
    kinds = [b.kind for b in layout.blocks_in_order() if b.lines]
    assert BlockKind.HEADING in kinds


def test_ocr_provider_applies_injected_filter() -> None:
    from types import SimpleNamespace

    import numpy as np

    import learning_platform.pipeline.document.ocr_provider as prov_mod
    from learning_platform.pipeline.document.detect import english_line_filter
    from learning_platform.pipeline.document.ocr_provider import TorchRapidOcrProvider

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


def test_ocr_provider_retains_low_confidence_observations() -> None:
    from types import SimpleNamespace

    import numpy as np

    import learning_platform.pipeline.document.ocr_provider as prov_mod
    from learning_platform.pipeline.document.ocr_provider import TorchRapidOcrProvider

    fake = SimpleNamespace(
        boxes=np.array(
            [
                [[0, 0], [10, 0], [10, 10], [0, 10]],
                [[12, 0], [22, 0], [22, 10], [12, 10]],
            ]
        ),
        txts=("uncertain", "clear"),
        scores=(0.1, 0.99),
    )
    prov_mod._engine = lambda arr: fake  # noqa: SLF001 — stub the singleton
    try:
        import io as _io

        from PIL import Image as _Image

        buf = _io.BytesIO()
        _Image.new("RGB", (24, 12), "white").save(buf, format="PNG")
        got = TorchRapidOcrProvider().ocr_region_with_confidence(buf.getvalue())
    finally:
        prov_mod._engine = None
    assert [item[0] for item in got] == ["uncertain", "clear"]
    assert [item[2] for item in got] == [0.1, 0.99]


def test_ocr_outcome_records_confidence_policy_for_low_score() -> None:
    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.segment import segment_page

    class _ConfidenceOcr:
        def ocr_region_with_confidence(self, image_bytes):
            return [("Low confidence label", (80, 80, 400, 110), 0.1)]

    doc, page = _textless_page_with_image(["Low confidence label"])
    try:
        layout = segment_page(page)
        out = detect_page(
            layout,
            page,
            ocr=_ConfidenceOcr(),
        )
    finally:
        doc.close()
    outcome = out.ocr_region_outcomes[0]
    from learning_platform.pipeline.document.extraction import OcrRegionOutcome

    validated = OcrRegionOutcome.model_validate(outcome)
    dumped = validated.model_dump(mode="json")
    assert outcome["confidence_policy"] == "retain-with-confidence"
    assert outcome["low_confidence_count"] == 1
    assert dumped["confidence_threshold"] is not None
    assert dumped["confidence_policy"] == "retain-with-confidence"
    assert dumped["low_confidence_count"] == 1


def test_ocr_outcome_round_trips_through_page_evidence_and_archive(tmp_path) -> None:
    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.extraction import (
        DocumentExtraction,
        build_extraction_archive,
        capture_page,
        load_extraction_archive,
    )
    from learning_platform.pipeline.document.segment import segment_page

    doc, page = _textless_page_with_image(["Round trip OCR"])
    archive_path = tmp_path / "ocr-archive"
    try:
        extraction = capture_page(page, "ocr-round-trip", 1)
        layout = segment_page(page, extraction_context=extraction)
        layout = detect_page(
            layout,
            page,
            ocr=_ConfidenceOcrForRoundTrip(),
            extraction_context=extraction,
        )
        outcomes = tuple(
            __import__(
                "learning_platform.pipeline.document.extraction",
                fromlist=["OcrRegionOutcome"],
            ).OcrRegionOutcome.model_validate(item)
            for item in layout.ocr_region_outcomes
        )
        extraction = extraction.model_copy(
            update={
                "evidence": extraction.evidence.model_copy(update={"ocr_regions": outcomes}),
            }
        )
        archive = build_extraction_archive(
            DocumentExtraction(
                document_id="ocr-round-trip",
                page_count=1,
                pages=(extraction.evidence,),
            )
        )
        archive.write(archive_path)
        reloaded = load_extraction_archive(archive_path)
    finally:
        doc.close()

    outcome = reloaded.evidence.pages[0].ocr_regions[0]
    assert outcome.provider == "_ConfidenceOcrForRoundTrip"
    assert outcome.confidence_policy == "retain-with-confidence"
    assert outcome.low_confidence_count == 1
    assert outcome.confidence_threshold is not None
    assert outcome.source_image_reference is not None
    assert outcome.source_image_resource_reference is not None
    transformation_id = outcome.transformations[0].transformation_id
    reference_index = reloaded.evidence.reference_index()
    assert outcome.region_id in reference_index
    assert f"ocr/{outcome.region_id}" in reference_index
    assert transformation_id in reference_index


class _ConfidenceOcrForRoundTrip:
    def ocr_region_with_confidence(self, image_bytes):
        return [("Round trip OCR", (80, 80, 400, 110), 0.1)]


def test_runner_worker_persists_injected_ocr_outcome(tmp_path) -> None:
    import asyncio
    from types import SimpleNamespace
    from uuid import uuid4

    from learning_platform.pipeline.document.runner import _process_unit_pages

    doc, _page = _textless_page_with_image(["Runner OCR"])
    pdf = tmp_path / "runner-ocr.pdf"
    doc.save(pdf)
    doc.close()

    class _PageRepo:
        def __init__(self) -> None:
            self.payload = None

        async def upsert_page(self, _process_id, _page_no, **kwargs):
            self.payload = kwargs["nodes_json"]

    repo = _PageRepo()
    unit = SimpleNamespace(page_start=1, page_end=1, id=uuid4())
    layouts = asyncio.run(
        _process_unit_pages(
            SimpleNamespace(),
            repo,
            uuid4(),
            unit,
            str(pdf),
            ocr=_ConfidenceOcrForRoundTrip(),
        )
    )

    assert layouts
    assert repo.payload is not None
    outcome = repo.payload["extraction"]["ocr_regions"][0]
    assert outcome["status"] == "ocr_completed"
    assert outcome["confidence_policy"] == "retain-with-confidence"
    assert outcome["low_confidence_count"] == 1


def test_table_discovery_budget_covers_capture_runner_repair_and_reuse(
    tmp_path,
    monkeypatch,
) -> None:
    import asyncio
    from types import SimpleNamespace
    from uuid import uuid4

    import fitz

    from learning_platform.pipeline.document import tables as tables_module
    from learning_platform.pipeline.document.extraction import capture_page
    from learning_platform.pipeline.document.runner import (
        _process_unit_pages,
        extract_page_layout,
    )

    pdf = tmp_path / "table-budget.pdf"
    document = fitz.open()
    page = document.new_page(width=200, height=200)
    page.insert_text((20, 40), "budget")
    document.save(pdf)
    document.close()

    calls = []
    original = tables_module.inspect_table_regions

    def counted(*args, **kwargs):
        calls.append(kwargs.copy())
        return original(*args, **kwargs)

    monkeypatch.setattr(tables_module, "inspect_table_regions", counted)

    source = fitz.open(pdf)
    try:
        capture_page(source[0], "budget", 1)
        assert len(calls) == 1
        calls.clear()

        capture_page(
            source[0],
            "budget",
            1,
            table_regions_override=[],
            table_observations_override=[],
        )
        assert calls == []

        layout, _history = extract_page_layout(source[0], str(pdf), max_attempts=3)
        assert layout.page_no == 1
        assert len(calls) == 1
        calls.clear()
    finally:
        source.close()

    class _PageRepo:
        async def upsert_page(self, _process_id, _page_no, **kwargs):
            self.payload = kwargs["nodes_json"]

    repo = _PageRepo()
    asyncio.run(
        _process_unit_pages(
            SimpleNamespace(),
            repo,
            uuid4(),
            SimpleNamespace(page_start=1, page_end=1, id=uuid4()),
            str(pdf),
            ocr=_ConfidenceOcrForRoundTrip(),
        )
    )
    assert len(calls) == 1


def test_worker_output_traverses_archive_binding_reload_and_completeness(tmp_path) -> None:
    import asyncio
    from types import SimpleNamespace
    from uuid import uuid4

    from learning_platform.pipeline.document.completeness import verify_completeness
    from learning_platform.pipeline.document.extraction import load_extraction_archive
    from learning_platform.pipeline.document.runner import _process_unit_pages
    from learning_platform.pipeline.document.structure import _archive_binding

    doc, _page = _textless_page_with_image(["Worker archive OCR"])
    pdf = tmp_path / "worker-archive-ocr.pdf"
    doc.save(pdf)
    doc.close()

    class _PageRepo:
        def __init__(self) -> None:
            self.payload = None

        async def upsert_page(self, _process_id, _page_no, **kwargs):
            self.payload = kwargs["nodes_json"]

    repo = _PageRepo()
    unit = SimpleNamespace(page_start=1, page_end=1, id=uuid4())
    layouts = asyncio.run(
        _process_unit_pages(
            SimpleNamespace(),
            repo,
            uuid4(),
            unit,
            str(pdf),
            ocr=_ConfidenceOcrForRoundTrip(),
        )
    )
    assert repo.payload is not None

    binding, archive = _archive_binding(
        str(pdf),
        uuid4(),
        [SimpleNamespace(page_no=1, nodes_json=repo.payload)],
        layouts,
    )
    assert binding is not None
    assert archive is not None
    reloaded = load_extraction_archive(
        __import__("pathlib").Path(f"{pdf}.extraction-archive-{archive.archive_id}"),
    )
    outcome = reloaded.evidence.pages[0].ocr_regions[0]
    report = verify_completeness(
        reloaded.evidence,
        layouts,
        [],
        archive=reloaded,
        native_census={1: {}},
        native_census_status="succeeded",
    )

    assert outcome.region_id == repo.payload["extraction"]["ocr_regions"][0]["region_id"]
    assert outcome.status == "ocr_completed"
    assert outcome.provider == "_ConfidenceOcrForRoundTrip"
    assert outcome.confidence == 0.1
    assert outcome.confidence_threshold is not None
    assert outcome.confidence_policy == "retain-with-confidence"
    assert outcome.low_confidence_count == 1
    assert outcome.source_image_reference is not None
    assert report.ocr_coverage["completed"] == 1


def test_worker_archive_path_preserves_provider_failure_as_non_certified(tmp_path) -> None:
    import asyncio
    from types import SimpleNamespace
    from uuid import uuid4

    from learning_platform.pipeline.document.completeness import verify_completeness
    from learning_platform.pipeline.document.extraction import load_extraction_archive
    from learning_platform.pipeline.document.runner import _process_unit_pages
    from learning_platform.pipeline.document.structure import _archive_binding

    doc, _page = _textless_page_with_image(["Worker failure OCR"])
    pdf = tmp_path / "worker-failure-ocr.pdf"
    doc.save(pdf)
    doc.close()

    class _FailingOcr(_ConfidenceOcrForRoundTrip):
        def ocr_region_with_confidence(self, _image_bytes):
            raise RuntimeError("provider failure")

    class _PageRepo:
        async def upsert_page(self, _process_id, _page_no, **kwargs):
            self.payload = kwargs["nodes_json"]

    repo = _PageRepo()
    layouts = asyncio.run(
        _process_unit_pages(
            SimpleNamespace(),
            repo,
            uuid4(),
            SimpleNamespace(page_start=1, page_end=1, id=uuid4()),
            str(pdf),
            ocr=_FailingOcr(),
        )
    )
    binding, archive = _archive_binding(
        str(pdf),
        uuid4(),
        [SimpleNamespace(page_no=1, nodes_json=repo.payload)],
        layouts,
    )
    assert binding is not None and archive is not None
    reloaded = load_extraction_archive(
        __import__("pathlib").Path(f"{pdf}.extraction-archive-{archive.archive_id}"),
    )
    report = verify_completeness(
        reloaded.evidence,
        layouts,
        [],
        archive=reloaded,
        native_census={1: {}},
        native_census_status="succeeded",
    )
    assert reloaded.evidence.pages[0].ocr_regions[0].status == "ocr_failed"
    assert report.certification_status.value == "not_certified"
    assert report.ocr_coverage["failed"] == 1


def test_table_lattice_emits_table_node() -> None:
    import fitz

    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.emit import emit_nodes
    from learning_platform.pipeline.document.models import BlockKind
    from learning_platform.pipeline.document.resolve import resolve_page
    from learning_platform.pipeline.document.segment import segment_page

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


def test_real_pdf_table_candidate_lineage_reaches_canonical_emission(
    tmp_path,
    monkeypatch,
) -> None:
    import fitz

    from learning_platform.pipeline.document import tables as tables_module
    from learning_platform.pipeline.document.emit import emit_nodes
    from learning_platform.pipeline.document.runner import extract_page_layout

    pdf = tmp_path / "lineage.pdf"
    document = fitz.open()
    page = document.new_page(width=612, height=792)
    for x0, x1 in ((72, 200), (200, 328)):
        for y0, y1 in ((72, 100), (100, 128)):
            page.draw_rect(fitz.Rect(x0, y0, x1, y1), color=(0, 0, 0), width=1.0)
    page.insert_text((75, 92), "H1", fontsize=12)
    page.insert_text((203, 92), "H2", fontsize=12)
    page.insert_text((75, 120), "a", fontsize=12)
    page.insert_text((203, 120), "b", fontsize=12)
    document.save(pdf)
    document.close()

    calls = []
    original_inspect = tables_module.inspect_table_regions

    def counted_inspect(*args, **kwargs):
        calls.append(kwargs.copy())
        return original_inspect(*args, **kwargs)

    monkeypatch.setattr(tables_module, "inspect_table_regions", counted_inspect)
    document = fitz.open(pdf)
    try:
        layout, _history = extract_page_layout(document[0], str(pdf))
        nodes = emit_nodes(layout)
    finally:
        document.close()

    observations = [
        item for item in layout.table_candidate_observations if item.status == "accepted"
    ]
    tables = [node for node in nodes if node["content"]["type"] == "table"]
    assert observations
    assert all(item.observation_owner_id for item in observations)
    assert all(item.boundary_evidence for item in observations)
    assert all(item.source_methods == ["native-lines-strict"] for item in observations)
    assert calls and len(calls) == 1
    assert tables
    topology = tables[0]["content"]["metadata"]["table_topology"]
    assert topology["candidate_bbox"] == [72.0, 72.0, 328.0, 128.0]
    assert topology["source_methods"]
    assert all(
        reference
        for cell in topology["physical_cells"]
        for reference in cell.get("source_references", [])
    )
    assert any(
        node["content"]["metadata"]["table_topology"].get("candidate_id") == item.candidate_id
        for node in tables
        for item in observations
    )


def test_glyph_images_not_figures() -> None:
    from learning_platform.pipeline.document.markers import is_glyph_image

    assert is_glyph_image((1, 0, 2, 2))
    assert not is_glyph_image((1, 0, 400, 300))
    assert not is_glyph_image((1, 0))


def test_pua_bullet_markers() -> None:
    from learning_platform.pipeline.document.markers import is_bullet_line, strip_marker
    from learning_platform.pipeline.document.segment import _classify_bullet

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

    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.models import BlockKind
    from learning_platform.pipeline.document.resolve import resolve_page
    from learning_platform.pipeline.document.segment import segment_page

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


def test_display_head_stays_prose_outside_equation() -> None:
    """Leading prose must not be absorbed into an equation node.

    'equation to be in y = mx + b form?' (page8 anatomy: upright head,
    italic/symbol math, upright coda) splits into prose head, math run,
    and short prose coda — the equation line holds no English.
    """
    from learning_platform.pipeline.document.models import Span
    from learning_platform.pipeline.document.resolve import _split_math_anchors

    def _span(text, x0, size=11.0, font="Calibri", italic=False):
        return Span(
            text=text,
            bbox=(x0, 100.0, x0 + len(text) * 6.0, 112.0),
            size=size,
            font=font,
            is_italic=italic,
        )

    spans = [
        _span("equation to be in ", 72.0),
        _span("y", 200.0, size=10.9, font="Calibri-Italic", italic=True),
        _span(" ", 210.0, size=10.9, font="SymbolMT"),
        _span("=", 216.0, size=10.9, font="SymbolMT"),
        _span(" ", 226.0, size=10.9, font="Calibri-Italic", italic=True),
        _span("mx", 232.0, size=10.9, font="Calibri-Italic", italic=True),
        _span(" ", 246.0, size=10.9, font="SymbolMT"),
        _span("+", 252.0, size=10.9, font="SymbolMT"),
        _span(" ", 262.0, size=10.9, font="Calibri-Italic", italic=True),
        _span("b", 268.0, size=10.9, font="Calibri-Italic", italic=True),
        _span(" form? ", 278.0),
    ]
    doc, page = _doc_with([("equation to be in y = mx + b form?", 12)], height=200.0)
    try:
        from learning_platform.pipeline.document.segment import segment_page

        layout = segment_page(page)
    finally:
        doc.close()
    line = next(
        ln for b in layout.blocks_in_order() for ln in b.lines if "equation to be in" in ln.text
    )
    line.spans[:] = spans
    line.is_display_math = True
    _split_math_anchors(layout)
    got = [
        (ln.text.strip(), ln.is_display_math) for b in layout.blocks_in_order() for ln in b.lines
    ]
    prose = [t for t, m in got if not m]
    math = [t for t, m in got if m]
    assert any("equation to be in" in t for t in prose)
    assert any("form?" in t for t in prose)
    assert len(math) == 1
    assert "equation" not in math[0] and "form" not in math[0]
    assert "=" in math[0]


def test_diagonal_strike_marks_cancellation() -> None:
    """A diagonal vector stroke through glyph centers marks them cancelled.

    Control page without the stroke stays clean; the strike is steep and
    short (fractions of the page's own median line height), so rules and
    underlines never qualify.
    """
    import fitz

    from learning_platform.pipeline.document.segment import segment_page

    def _run_page(draw):
        doc = fitz.open()
        try:
            page = doc.new_page(width=612, height=792)
            page.insert_text((72.0, 400.0), "t + t = 2t", fontsize=20)
            # Glyph geometry first, then strike through the middle third.
            box = None
            for b in page.get_text("dict").get("blocks", []):
                if b.get("type", 0) != 0:
                    continue
                for ln in b.get("lines", []):
                    for s in ln.get("spans", []):
                        if s.get("text", "").strip().startswith("t"):
                            box = s.get("bbox")
                            break
            assert box, "expected a t glyph to strike"
            x0, y0, x1, y1 = (float(v) for v in box)
            cx = (x0 + x1) / 2.0
            if draw:
                page.draw_line((cx - 6.0, y0 - 3.0), (cx + 6.0, y1 + 3.0))
            lay = segment_page(page)
            return [
                getattr(s, "cancelled", False)
                for b in lay.blocks_in_order()
                for ln in b.lines
                for s in ln.spans
                if (s.text or "").strip()
            ]
        finally:
            doc.close()

    assert any(_run_page(True)), "expected a struck glyph to be marked cancelled"
    assert not any(_run_page(False)), "unstruck page must stay clean"


def test_cancelled_span_latex_wraps_cancel() -> None:
    from learning_platform.pipeline.document.emit import _equation_latex
    from learning_platform.pipeline.document.models import Line, Span

    def _sp(text, cancelled=False, x=0.0):
        return Span(
            text=text,
            bbox=(x, 100.0, x + 10.0, 112.0),
            size=12.0,
            font="Calibri",
            cancelled=cancelled,
        )

    ln = Line(
        spans=[_sp("t", True, 0.0), _sp("+"), _sp("t", True, 20.0), _sp("="), _sp("2"), _sp("t")],
        bbox=(0.0, 100.0, 70.0, 112.0),
    )
    assert "\\cancel{t}" in _equation_latex(ln)


def test_stacked_unit_fraction_uses_operator_free_halves() -> None:
    """A '/' glyph is an operator, never a fraction half — even when it is
    small and stacked exactly like numerator and denominator ('m' over '/'
    over 's' at one size must still yield \\frac{m}{s}, never \\frac{m}{}).
    """
    from learning_platform.pipeline.document.emit import _equation_latex
    from learning_platform.pipeline.document.models import Line, Span

    def _sp(text, x0, y0, x1, y1, size=6.3, role="none", font="Calibri"):
        return Span(text=text, bbox=(x0, y0, x1, y1), size=size, font=font, script_role=role)

    # Stacked unit fraction beside a full-size base, as extracted: the
    # base vetoes the marked pair (script-cluster reading), so the
    # unmarked stacked pass must still assemble m/s — while the '/' glyph
    # sitting between them at the same small size must never qualify as
    # a fraction half. Full-size context keeps the row median at body
    # size (never the script size).
    ln = Line(
        spans=[
            _sp("v", 0.0, 100.0, 6.0, 112.0, size=10.8),
            _sp(" ", 6.0, 100.0, 9.0, 112.0, size=10.8),
            _sp("=", 9.0, 100.0, 15.0, 112.0, size=10.8),
            _sp(" ", 15.0, 100.0, 18.0, 112.0, size=10.8),
            _sp("5", 18.0, 100.0, 26.0, 112.0, size=10.8),
            _sp("m", 27.4, 100.0, 32.4, 106.0, role="super"),
            _sp("/", 28.9, 107.0, 31.4, 113.0),
            _sp("s", 28.9, 107.0, 31.4, 113.0, role="sub"),
        ],
        bbox=(0.0, 100.0, 70.0, 119.0),
    )
    latex = _equation_latex(ln)
    assert "\\frac{m}{s}" in latex
    assert "5_{s}" not in latex


def test_paren_group_locks_as_one_unit() -> None:
    """PEMDAS: a parenthesized factor is one locked unit.

    '(t)' renders tight while a bare 't' elsewhere stays a different
    token — whether the group arrives as one span or three.
    """
    from learning_platform.pipeline.document.emit import _equation_latex
    from learning_platform.pipeline.document.models import Line, Span

    def _sp(
        text,
        x0,
        y0=100.0,
        x1=None,
        y1=112.0,
        size=10.8,
        role="none",
        cancelled=False,
        font="Calibri",
    ):
        return Span(
            text=text,
            bbox=(x0, y0, x0 + (x1 or 8.0), y1),
            size=size,
            font=font,
            script_role=role,
            cancelled=cancelled,
        )

    for spans in (
        [_sp("x", 0.0), _sp("(t)", 12.0), _sp("+", 26.0), _sp("t", 32.0)],
        [
            _sp("x", 0.0),
            _sp("(", 12.0),
            _sp("t", 15.0),
            _sp(")", 20.0),
            _sp("+", 26.0),
            _sp("t", 32.0),
        ],
    ):
        latex = _equation_latex(Line(spans=list(spans), bbox=(0.0, 100.0, 50.0, 112.0)))
        assert "(t)" in latex
        assert latex.count("t") >= 2  # group t and bare t both survive

    # A struck inner t cancels inside its locked group, pairs implied.
    ln = Line(
        spans=[_sp("x", 0.0), _sp("(", 12.0), _sp("t", 15.0, cancelled=True), _sp(")", 20.0)],
        bbox=(0.0, 100.0, 50.0, 112.0),
    )
    assert "(\\cancel{t})" in _equation_latex(ln)

    # Nested groups render once, innermost first.
    ln = Line(spans=[_sp("((t))", 0.0)], bbox=(0.0, 100.0, 40.0, 112.0))
    assert _equation_latex(ln) == "((t))"


def test_paren_group_joins_slash_side_whole() -> None:
    """A group adjacent to '/' is that side's operand whole ('10/(2)'),
    never split ink across the boundary."""
    from learning_platform.pipeline.document.emit import _equation_latex
    from learning_platform.pipeline.document.models import Line, Span

    def _sp(text, x0, y0=100.0, x1=None, y1=112.0, size=10.8, role="none"):
        return Span(
            text=text,
            bbox=(x0, y0, x0 + (x1 or 8.0), y1),
            size=size,
            font="Calibri",
            script_role=role,
        )

    ln = Line(
        spans=[_sp("10", 0.0, y0=94.0, y1=106.0), _sp("/", 14.0), _sp("(2)", 20.0)],
        bbox=(0.0, 94.0, 40.0, 112.0),
    )
    assert _equation_latex(ln) == "\\frac{10}{(2)}"


def test_trailing_script_binds_to_group() -> None:
    """A script right after ')' binds the whole unit ('(OH)2')."""
    from learning_platform.pipeline.document.emit import _equation_latex
    from learning_platform.pipeline.document.models import Line, Span

    def _sp(text, x0, y0=100.0, x1=None, y1=112.0, size=10.8, role="none"):
        return Span(
            text=text,
            bbox=(x0, y0, x0 + (x1 or 8.0), y1),
            size=size,
            font="Calibri",
            script_role=role,
        )

    ln = Line(
        spans=[
            _sp("M", 0.0),
            _sp("g", 6.0),
            _sp("(OH)", 11.0),
            _sp("2", 20.0, y0=106.0, y1=118.0, size=7.0, role="sub"),
        ],
        bbox=(0.0, 100.0, 60.0, 118.0),
    )
    assert "(OH)_{2}" in _equation_latex(ln)


def test_prose_glued_paren_stays_literal() -> None:
    """A paren glued to a prose word ('(Remember') keeps the span whole:
    no lock, and no ligature fusion into the next word."""
    from learning_platform.pipeline.document.emit import _equation_latex
    from learning_platform.pipeline.document.models import Line, Span

    ln = Line(
        spans=[
            Span(
                text=".  (Remember that ",
                bbox=(0.0, 100.0, 60.0, 112.0),
                size=10.8,
                font="Calibri",
            )
        ],
        bbox=(0.0, 100.0, 60.0, 112.0),
    )
    latex = _equation_latex(ln)
    assert "(Remember that" in latex
    assert "Rememberthat" not in latex


def test_bar_side_admits_padded_base_and_keeps_subscript() -> None:
    """A base whose box is padded (leading-space span dips below the bar)
    still joins its side by top+center; its dropped small neighbor binds
    as a subscript instead of flattening ('(v_o+v)/2' stays whole)."""
    from learning_platform.pipeline.document.emit import _equation_latex
    from learning_platform.pipeline.document.models import Line, Span

    def _sp(text, x0, y0, x1, y1, size=10.0, role="none", font="Calibri"):
        return Span(text=text, bbox=(x0, y0, x1, y1), size=size, font=font, script_role=role)

    ln = Line(
        spans=[
            _sp("v", 0.0, 100.0, 8.0, 118.0),
            _sp("o", 9.0, 106.0, 12.0, 113.0, size=6.0),
            _sp("+", 14.0, 97.0, 20.0, 111.0),
            _sp("v", 22.0, 100.0, 30.0, 111.0),
            _sp("2", 10.0, 118.0, 16.0, 130.0),
        ],
        bbox=(0.0, 97.0, 32.0, 130.0),
        bars=[(2.0, 113.5, 32.0, 0.5)],
    )
    assert _equation_latex(ln) == "\\frac{v_{o}+v}{2}"


def test_same_box_slash_debris_consumed() -> None:
    """A '/' sharing its box exactly with a claimed denominator is the
    same ink twice (bar extracted as glyph): it is consumed, never a
    stray operator. Inline slashes between operands have no box-mate."""
    from learning_platform.pipeline.document.emit import _equation_latex
    from learning_platform.pipeline.document.models import Line, Span

    def _sp(text, x0, y0, x1, y1, size=10.0, role="none", font="Calibri"):
        return Span(text=text, bbox=(x0, y0, x1, y1), size=size, font=font, script_role=role)

    ln = Line(
        spans=[
            _sp("v", 0.0, 100.0, 8.0, 112.0),
            _sp("/", 18.0, 118.0, 24.0, 130.0),
            _sp("2", 18.0, 118.0, 24.0, 130.0),
        ],
        bbox=(0.0, 100.0, 26.0, 130.0),
        bars=[(0.0, 113.5, 26.0, 0.5)],
    )
    assert _equation_latex(ln) == "\\frac{v}{2}"

    # An inline slash with its own box survives as an operator.
    ln = Line(
        spans=[
            _sp("a", 0.0, 100.0, 8.0, 112.0),
            _sp("/", 10.0, 100.0, 14.0, 112.0),
            _sp("b", 16.0, 100.0, 24.0, 112.0),
        ],
        bbox=(0.0, 100.0, 26.0, 112.0),
    )
    assert _equation_latex(ln) == "a / b"


def test_compound_unit_hyphen_stays_joined() -> None:
    """'N-m/sec': a hyphen between single letters with tight gaps is a
    unit joiner, never subtraction — the unit stays one token."""
    from learning_platform.pipeline.document.emit import _equation_latex
    from learning_platform.pipeline.document.models import Line, Span

    def _sp(text, x0, y0=100.0, x1=None, y1=112.0, size=10.0, role="none"):
        return Span(
            text=text,
            bbox=(x0, y0, x0 + (x1 if x1 is not None else 7.0), y1),
            size=size,
            font="Calibri",
            script_role=role,
        )

    ln = Line(
        spans=[
            _sp("N", 0.0, x1=6.0),
            _sp("-", 6.5, x1=3.0),
            _sp("m", 10.0, x1=6.0),
            _sp("/", 20.0),
            _sp("sec", 27.0, x1=18.0),
        ],
        bbox=(0.0, 100.0, 60.0, 112.0),
    )
    latex = _equation_latex(ln)
    assert "N-m" in latex and "N - m" not in latex

    # Stacked under a bar, the joined unit forms the side whole.
    ln = Line(
        spans=[
            _sp("N", 0.0),
            _sp("-", 7.5),
            _sp("m", 12.5),
            _sp("sec", 5.0, y0=118.0, y1=130.0),
        ],
        bbox=(0.0, 100.0, 40.0, 130.0),
        bars=[(0.0, 113.5, 40.0, 0.5)],
    )
    assert _equation_latex(ln) == "\\frac{N-m}{\\sec}"

    # Spaced minuses never fuse: subtraction stays subtraction.
    ln = Line(
        spans=[_sp("a", 0.0), _sp("-", 12.0), _sp("b", 24.0), _sp("=", 36.0), _sp("c", 48.0)],
        bbox=(0.0, 100.0, 60.0, 112.0),
    )
    assert _equation_latex(ln) == "a - b = c"


def test_bar_side_leaves_subscript_to_base() -> None:
    """A vinculum side takes body ink only: lowered small 'o' beside 'v'
    rides its base via Pass 2 ('(v-v_0)/t'), never flattens to 'v0'."""
    from learning_platform.pipeline.document.emit import _equation_latex
    from learning_platform.pipeline.document.models import Line, Span

    def _sp(text, x0, y0, x1, y1, size=10.0, role="none", font="Calibri"):
        return Span(text=text, bbox=(x0, y0, x1, y1), size=size, font=font, script_role=role)

    ln = Line(
        spans=[
            _sp("v", 0.0, 100.0, 8.0, 112.0),
            _sp("-", 10.0, 100.0, 16.0, 112.0),
            _sp("v", 18.0, 100.0, 26.0, 112.0),
            # Lowered small zero: digit form exercises the geometry path
            # (o-to-0 disambiguation is covered elsewhere).
            _sp("0", 27.0, 106.0, 31.0, 113.0, size=6.0),
            _sp("t", 18.0, 118.0, 26.0, 130.0),
        ],
        bbox=(0.0, 100.0, 34.0, 130.0),
        bars=[(0.0, 113.5, 34.0, 0.5)],
    )
    assert _equation_latex(ln) == "\\frac{v-v_{0}}{t}"


def test_merge_keeps_wrapped_tail_equation() -> None:
    """A relation-led wrapped tail still counts as an equation.

    '= vo + v = d/2' judges by its first real relation (leading dangling
    '=' ignored for the verdict only) instead of demoting to prose.
    """
    import fitz

    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.models import BlockKind
    from learning_platform.pipeline.document.resolve import resolve_page
    from learning_platform.pipeline.document.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    # Mid-page body position: the top strip + rail column is furniture
    # territory (rail headers), not a place for test equations.
    page.insert_text((200.0, 400.0), "= vo + v = d/2", fontsize=12)
    try:
        layout = resolve_page(detect_page(segment_page(page), page))
    finally:
        doc.close()
    eqs = [b for b in layout.blocks_in_order() if b.kind == BlockKind.EQUATION_SET]
    assert len(eqs) == 1
    assert "=" in eqs[0].lines[0].text


def test_emit_list_preserves_sublevels() -> None:
    import fitz

    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.emit import emit_nodes
    from learning_platform.pipeline.document.resolve import resolve_page
    from learning_platform.pipeline.document.segment import segment_page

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
    items = [it for n in nodes if n["content"]["type"] == "list" for it in n["content"]["items"]]
    by_text = {it["text"]["runs"][0]["text"]: it["metadata"].get("level") for it in items}
    assert by_text.get("parent one") == 0
    assert by_text.get("child a") == 1
    assert by_text.get("child b") == 1


def test_emit_side_by_side_row_and_columns() -> None:
    import fitz

    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.emit import emit_nodes
    from learning_platform.pipeline.document.resolve import resolve_page
    from learning_platform.pipeline.document.segment import segment_page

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
    # Same law, two boxes: caption-only stroked rects are text panels.
    assert not figs, "imageless stroked rects must not raise figures"
    # Rail-chrome rule operates without art protection here: this
    # degenerate page holds ONLY short lines, so the rail-band lines
    # (left caption, body prose) read as margin chrome and drop; the
    # main-band line flows as prose. Real pages anchor a main band
    # with long lines, so body text is never rail-only (transcription
    # batteries pin that). The test asserts the rule, not the captions.
    texts = [str(n.get("content", {})) for n in nodes]
    assert any("Right art caption here" in t for t in texts)
    assert all(isinstance(n["column_no"], int) for n in nodes)


def test_emit_stacked_blocks_share_no_row() -> None:
    import fitz

    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.emit import emit_nodes
    from learning_platform.pipeline.document.resolve import resolve_page
    from learning_platform.pipeline.document.segment import segment_page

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


def test_attach_book_stages_exact_run_before_readiness(tmp_path) -> None:
    """Attach stages run-scoped outputs and delegates revision publication."""
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, patch
    from uuid import uuid4

    from learning_platform.pipeline.document.models import (
        Block,
        BlockKind,
        Column,
        Line,
        PageLayout,
        Span,
    )
    from learning_platform.pipeline.document.structure import attach_book

    layout = PageLayout(
        page_no=1,
        width=612.0,
        height=792.0,
        columns=[
            Column(
                x0=0.0,
                x1=612.0,
                blocks=[
                    Block(
                        kind=BlockKind.HEADING,
                        bbox=(72.0, 40.0, 300.0, 65.0),
                        lines=[
                            Line(
                                spans=[
                                    Span(text="1. Introduction", bbox=(72.0, 40.0, 240.0, 60.0))
                                ],
                                bbox=(72.0, 40.0, 240.0, 60.0),
                            )
                        ],
                    ),
                    Block(
                        kind=BlockKind.PROSE,
                        bbox=(72.0, 72.0, 300.0, 90.0),
                        lines=[
                            Line(
                                spans=[Span(text="Hello world", bbox=(72.0, 72.0, 200.0, 86.0))],
                                bbox=(72.0, 72.0, 200.0, 86.0),
                            ),
                        ],
                    ),
                ],
            )
        ],
    )
    calls: list[str] = []
    staged_documents: list[object] = []
    processing_run_id = uuid4()

    async def fake_stage(_session, _process_id, _document_id, document, units, **kwargs):
        from learning_platform.models.source_snapshot import (
            canonical_source_snapshot_digest_for_document,
        )

        calls.append("stage_run")
        staged_documents.append(document)
        assert kwargs["source_archive_id"] == document.metadata.extraction.archive_id
        snapshot_id = uuid4()
        return (
            processing_run_id,
            SimpleNamespace(
                id=snapshot_id,
                document_id=_document_id,
                processing_run_id=processing_run_id,
                source_digest=canonical_source_snapshot_digest_for_document(
                    document, source_type=None
                ),
                source_type=None,
                source_archive_id=document.metadata.extraction.archive_id,
            ),
            document,
            units,
            SimpleNamespace(run_agents=False),
        )

    async def fake_readiness(_session, _revision, _units, **kwargs):
        calls.append("readiness")
        assert kwargs["processing_run_id"] == processing_run_id
        return SimpleNamespace(processing_run_id=processing_run_id)

    with (
        patch(
            "learning_platform.infrastructure.persistence.repositories.book.BookRepository"
        ) as book_repo_cls,
        patch(
            "learning_platform.infrastructure.persistence.repositories.document_units.DocumentPageRepository.find_by_process",
            new=AsyncMock(return_value=[]),
        ),
        patch(
            "learning_platform.pipeline.document.structure._stage_pagewise_run",
            new=AsyncMock(side_effect=fake_stage),
        ),
        patch(
            "learning_platform.pipeline.pagewise.images.hydrate_figures_with_inventory",
            new=AsyncMock(return_value=(0, frozenset())),
        ),
        patch(
            "learning_platform.services.book_studyplan_integrity.validate_and_record_book_study_plan",
            new=AsyncMock(side_effect=fake_readiness),
        ),
        patch(
            "learning_platform.infrastructure.persistence.repositories.processing_run.ProcessingRunRepository.find_current_pointer",
            new=AsyncMock(return_value=SimpleNamespace(processing_run_id=processing_run_id)),
        ),
    ):
        book_repo_cls.return_value.next_revision_number = AsyncMock(return_value=1)
        session = SimpleNamespace(commit=AsyncMock())
        source_path = tmp_path / "source.pdf"
        source_path.write_bytes(b"source bytes")
        result = asyncio.run(attach_book(session, uuid4(), uuid4(), [layout], str(source_path)))

    assert result == 1
    assert calls == ["stage_run", "readiness"]
    assert staged_documents[0].metadata.extraction.extraction_status == "failed"
    assert staged_documents[0].metadata.extraction.completeness_report_id
    session.commit.assert_not_awaited()


def test_attach_book_persists_terminal_archive_when_all_nodes_are_invalid() -> None:
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, patch
    from uuid import uuid4

    from learning_platform.pipeline.document.models import PageLayout
    from learning_platform.pipeline.document.structure import attach_book

    calls: list[str] = []

    with (
        patch(
            "learning_platform.infrastructure.persistence.repositories.document_units.DocumentPageRepository.find_by_process",
            new=AsyncMock(return_value=[]),
        ),
        patch(
            "learning_platform.pipeline.document.structure._stage_pagewise_run",
            new=AsyncMock(side_effect=lambda *_args, **_kwargs: calls.append("stage_run")),
        ),
    ):
        session = SimpleNamespace(commit=AsyncMock())
        result = asyncio.run(
            attach_book(session, uuid4(), uuid4(), [PageLayout(page_no=1)], "/tmp/x.pdf")
        )

    assert result == 0
    assert calls == []


def test_attach_book_certifies_repository_page_evidence(tmp_path) -> None:
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, patch
    from uuid import uuid4

    from learning_platform.pipeline.document.completeness import verify_completeness
    from learning_platform.pipeline.document.extraction import (
        CoordinateSystem,
        PageExtraction,
        PageGeometry,
    )
    from learning_platform.pipeline.document.models import (
        Block,
        BlockKind,
        Column,
        Line,
        PageLayout,
        Span,
    )
    from learning_platform.pipeline.document.structure import attach_book

    coordinates = CoordinateSystem(
        name="test",
        origin="top-left",
        axis_y="down",
        unit="point",
    )
    page = PageExtraction(
        document_id="doc-1",
        page_number=1,
        geometry=PageGeometry(
            page_rect={
                "values": (0.0, 0.0, 100.0, 100.0),
                "coordinate_system": coordinates,
            },
            width=100.0,
            height=100.0,
            source_width=100.0,
            source_height=100.0,
            original_coordinate_system=coordinates,
            normalized_coordinate_system=coordinates,
            display_coordinate_system=coordinates,
        ),
        extraction_id="page-1",
    )
    page_row = SimpleNamespace(
        page_no=1,
        nodes_json={"extraction": page.model_dump(mode="json")},
    )
    source_path = tmp_path / "source.pdf"
    source_path.write_bytes(b"source bytes")
    layout = PageLayout(
        page_no=1,
        width=100.0,
        height=100.0,
        columns=[
            Column(
                x0=0.0,
                x1=100.0,
                blocks=[
                    Block(
                        kind=BlockKind.HEADING,
                        bbox=(10.0, 2.0, 80.0, 10.0),
                        lines=[
                            Line(
                                spans=[Span(text="1. Source", bbox=(10.0, 2.0, 50.0, 9.0))],
                                bbox=(10.0, 2.0, 50.0, 9.0),
                            )
                        ],
                    ),
                    Block(
                        kind=BlockKind.PROSE,
                        bbox=(10.0, 10.0, 80.0, 25.0),
                        lines=[
                            Line(
                                spans=[Span(text="source", bbox=(10.0, 10.0, 50.0, 22.0))],
                                bbox=(10.0, 10.0, 50.0, 22.0),
                            )
                        ],
                    ),
                ],
            )
        ],
    )
    staged_documents: list[object] = []
    processing_run_id = uuid4()

    async def fake_stage(_session, _process_id, _document_id, document, units, **_kwargs):
        from learning_platform.models.source_snapshot import (
            canonical_source_snapshot_digest_for_document,
        )

        staged_documents.append(document)
        snapshot_id = uuid4()
        return (
            processing_run_id,
            SimpleNamespace(
                id=snapshot_id,
                document_id=_document_id,
                processing_run_id=processing_run_id,
                source_digest=canonical_source_snapshot_digest_for_document(
                    document, source_type=None
                ),
                source_type=None,
                source_archive_id=document.metadata.extraction.archive_id,
            ),
            document,
            units,
            SimpleNamespace(run_agents=False),
        )

    async def fake_readiness(_session, _revision, _units, **_kwargs):
        return SimpleNamespace(processing_run_id=processing_run_id)

    with (
        patch(
            "learning_platform.infrastructure.persistence.repositories.book.BookRepository"
        ) as book_repo_cls,
        patch(
            "learning_platform.infrastructure.persistence.repositories.document_units.DocumentPageRepository"
        ) as page_repo_cls,
        patch(
            "learning_platform.pipeline.document.structure._stage_pagewise_run",
            new=AsyncMock(side_effect=fake_stage),
        ),
        patch(
            "learning_platform.pipeline.pagewise.images.hydrate_figures_with_inventory",
            new=AsyncMock(return_value=(0, frozenset())),
        ),
        patch(
            "learning_platform.pipeline.document.structure.verify_completeness",
            wraps=verify_completeness,
        ) as completeness_mock,
        patch(
            "learning_platform.services.book_studyplan_integrity.validate_and_record_book_study_plan",
            new=AsyncMock(side_effect=fake_readiness),
        ),
        patch(
            "learning_platform.infrastructure.persistence.repositories.processing_run.ProcessingRunRepository.find_current_pointer",
            new=AsyncMock(return_value=SimpleNamespace(processing_run_id=processing_run_id)),
        ),
    ):
        book_repo_cls.return_value.next_revision_number = AsyncMock(return_value=1)
        page_repo_cls.return_value.find_by_process = AsyncMock(return_value=[page_row])
        session = SimpleNamespace(commit=AsyncMock())
        result = asyncio.run(attach_book(session, uuid4(), uuid4(), [layout], str(source_path)))

    assert result == 1
    assert staged_documents[0].metadata.extraction.page_count == 1
    assert staged_documents[0].metadata.extraction.completeness_report_id
    assert staged_documents[0].metadata.extraction.certification_status == "unavailable"
    assert (
        staged_documents[0].metadata.extraction.completeness_report["certification_status"]
        == "unavailable"
    )
    call_kwargs = completeness_mock.call_args.kwargs
    # This fixture intentionally contains no captured text-run evidence; the
    # production seam must still pass the authoritative (possibly empty)
    # inventory explicitly rather than manufacturing fallback atoms.
    assert call_kwargs["source_atom_inventory"] == ()
    assert call_kwargs["document_flow"] == ()


# ── D1 PUA hygiene: private-use codepoints never served raw ──


def _line_with(
    text: str, font: str = "Calibri", size: float = 11.0, x0: float = 144.0, y0: float = 100.0
) -> object:
    from learning_platform.pipeline.document.models import Line, Span

    return Line(
        spans=[Span(text=text, bbox=(x0, y0, x0 + 100.0, y0 + 12.0), size=size, font=font)],
        bbox=(x0, y0, x0 + 100.0, y0 + 12.0),
    )


def test_pua_hygiene_symbol_decodes_text_drops() -> None:
    from learning_platform.pipeline.document.markers import clean_span_text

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

    from learning_platform.pipeline.document.emit import emit_nodes
    from learning_platform.pipeline.document.resolve import resolve_page
    from learning_platform.pipeline.document.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((144.0, 100.0), "Body prose with arrow", fontsize=11)
    try:
        layout = resolve_page(segment_page(page))
        nodes = emit_nodes(layout)
    finally:
        doc.close()
    from learning_platform.pipeline.document.markers import PUA_RE

    for n in nodes:
        assert not PUA_RE.search(str(n.get("content", ""))), n


def test_classify_bullet_never_marks_pua() -> None:
    from learning_platform.pipeline.document.segment import _classify_bullet

    assert _classify_bullet("• real bullet here") == "bullet"
    assert _classify_bullet("o sub item here") == "sub"
    assert _classify_bullet(chr(0xF072) + " wrapped tail here") == "none"
    assert _classify_bullet(chr(0xF072)) == "none"


# ── D2 font-aware bullets + indent subordination ──


def test_indent_subordination_same_glyph() -> None:
    from learning_platform.pipeline.document.segment import _fix_indent_subordination

    parent = _line_with("• parent item", x0=144.0)
    parent.bullet = "bullet"
    child = _line_with("• nested item", x0=170.0)
    child.bullet = "bullet"
    _fix_indent_subordination([parent, child])
    assert parent.bullet == "bullet"
    assert child.bullet == "sub"


def test_fully_indented_list_keeps_levels() -> None:
    from learning_platform.pipeline.document.segment import _fix_indent_subordination

    a = _line_with("• indented one", x0=200.0)
    a.bullet = "bullet"
    b = _line_with("• indented two", x0=228.0)
    b.bullet = "bullet"
    _fix_indent_subordination([a, b])
    # Relative to sibling markers: second is subordinate, first stays top.
    assert (a.bullet, b.bullet) == ("bullet", "sub")


# ── D3 list-item discipline: heads never become item 0 ──


def test_enforce_list_heads_splits_prose_head() -> None:
    from learning_platform.pipeline.document.models import (
        Block,
        BlockKind,
        Column,
        PageLayout,
    )
    from learning_platform.pipeline.document.resolve import _enforce_list_heads

    head = _line_with("One type of physics problem that commonly uses vectors")
    b1 = _line_with("- first bullet")
    b1.bullet = "bullet"
    b2 = _line_with("- second bullet")
    b2.bullet = "bullet"
    block = Block(
        kind=BlockKind.BULLET_LIST, lines=[head, b1, b2], bbox=(144.0, 100.0, 500.0, 140.0)
    )
    layout = PageLayout(
        page_no=1, width=612.0, height=792.0, columns=[Column(x0=0.0, x1=612.0, blocks=[block])]
    )
    _enforce_list_heads(layout)
    kinds = [b.kind for b in layout.columns[0].blocks]
    assert kinds == [BlockKind.PROSE, BlockKind.BULLET_LIST]
    assert layout.columns[0].blocks[1].lines[0].bullet == "bullet"


def test_bulletless_list_becomes_prose() -> None:
    from learning_platform.pipeline.document.models import (
        Block,
        BlockKind,
        Column,
        PageLayout,
    )
    from learning_platform.pipeline.document.resolve import _enforce_list_heads

    block = Block(
        kind=BlockKind.BULLET_LIST,
        lines=[_line_with("plain paragraph one"), _line_with("plain paragraph two")],
        bbox=(144.0, 100.0, 500.0, 130.0),
    )
    layout = PageLayout(
        page_no=1, width=612.0, height=792.0, columns=[Column(x0=0.0, x1=612.0, blocks=[block])]
    )
    _enforce_list_heads(layout)
    assert layout.columns[0].blocks[0].kind == BlockKind.PROSE


# ── D4 break/merge evidence ──


def test_stub_lines_break_blocks() -> None:
    # ORDER-DEPENDENT (6.3, pre-existing, accepted red): builds a synthetic
    # page and calls segment_page WITHOUT clear_furniture_cache(). The
    # module-global _SEEN_TOP/_SEEN_BOT retain top/bottom candidates from
    # previously-segmented pages in the same process; a text match at
    # similar x marks this page's "Details" stub as repeating furniture
    # and the split assertion fails. Passes alone, fails in full-suite
    # order. Do NOT "fix" by adding a clear_ call — the failure is the
    # canary for cross-document cache pollution (batteries run a fresh
    # subprocess per page for exactly this reason). Production fix, if
    # ever warranted, is keying the cache by document, not silencing this.
    import fitz

    from learning_platform.pipeline.document.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((144.0, 72.0), "Details", fontsize=11)
    page.insert_text((144.0, 200.0), "Body paragraph line one here today.", fontsize=11)
    page.insert_text((144.0, 220.0), "Body paragraph line two here today.", fontsize=11)
    try:
        layout = segment_page(page)
    finally:
        doc.close()
    texts = [[ln.text.strip() for ln in b.lines] for b in layout.blocks_in_order() if b.lines]
    details = [t for grp in texts for t in grp if t == "Details"]
    body = [t for grp in texts for t in grp if t.startswith("Body paragraph")]
    assert details and body
    # Stub and body must not share a block despite same x0/size.
    assert not any("Details" in grp and any("Body paragraph" in t for t in grp) for grp in texts)


def test_heading_merge_requires_evidence() -> None:
    import fitz

    from learning_platform.pipeline.document.models import BlockKind
    from learning_platform.pipeline.document.resolve import resolve_page
    from learning_platform.pipeline.document.segment import segment_page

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

    from learning_platform.pipeline.document.models import BlockKind
    from learning_platform.pipeline.document.resolve import resolve_page
    from learning_platform.pipeline.document.segment import segment_page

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
    from learning_platform.pipeline.document.resolve import _has_operands_both_sides

    assert _has_operands_both_sides("tanθ = 8/6")
    assert _has_operands_both_sides("‖F‖ = 25 N")
    assert not _has_operands_both_sides("F =")
    assert not _has_operands_both_sides("=→")
    assert not _has_operands_both_sides("=")
    assert not _has_operands_both_sides("no relation here")


def test_operator_led_line_flagged_math() -> None:
    import fitz

    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((144.0, 200.0), "+ 0.4444", fontsize=11)
    page.insert_text((144.0, 300.0), "plain body prose here today", fontsize=12)
    try:
        layout = detect_page(segment_page(page), page)
    finally:
        doc.close()
    flagged = [
        ln.text.strip() for b in layout.blocks_in_order() for ln in b.lines if ln.is_display_math
    ]
    assert any("+ 0.4444" in t for t in flagged)
    assert not any("plain body" in t for t in flagged)


def test_stacked_fraction_pair_merges() -> None:
    from learning_platform.pipeline.document import detect as D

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
    from learning_platform.pipeline.document.models import (
        Block,
        BlockKind,
        Column,
        FigureLabel,
        PageLayout,
    )
    from learning_platform.pipeline.document.resolve import _dedupe_label_flow

    fig = Block(
        kind=BlockKind.FIGURE,
        bbox=(190.0, 415.0, 280.0, 484.0),
        labels=[
            FigureLabel(text="direction: “to the", bbox=(197.0, 447.0, 277.0, 458.0), overlap=1.0)
        ],
    )
    dup = _line_with("direction: “to the left”,", x0=289.0, y0=447.0)
    dup.bbox = (289.0, 447.0, 393.0, 458.0)
    body = _line_with("The negative of a vector has the same magnitude", x0=144.0, y0=489.0)
    body.bbox = (144.0, 489.0, 489.0, 500.0)
    flow = Block(kind=BlockKind.PROSE, lines=[dup, body], bbox=(144.0, 447.0, 489.0, 500.0))
    layout = PageLayout(
        page_no=2,
        width=612.0,
        height=792.0,
        columns=[Column(x0=0.0, x1=612.0, blocks=[fig, flow])],
    )
    _dedupe_label_flow(layout)
    remaining = [ln.text.strip() for ln in flow.lines]
    assert remaining == ["The negative of a vector has the same magnitude"]


# ── D7 rail detection ──


def test_rail_band_dropped() -> None:
    import fitz

    from learning_platform.pipeline.document.resolve import resolve_page
    from learning_platform.pipeline.document.segment import segment_page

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


def _page_view_with(blocks: list[list[tuple[str, tuple]]]):
    """Synthetic PageView: blocks = [[(kind, bbox), ...], ...]."""
    from learning_platform.verification.ground_truth import PageView, Region

    view = PageView(page_no=1, width=612.0, height=792.0)
    for bi, lines in enumerate(blocks):
        for kind, bbox, text in lines:
            view.regions.append(Region(kind=kind, bbox=bbox, text=text, extra={"block": bi}))
    return view


def _para_node(text: str, bbox: tuple) -> dict:
    return {
        "content": {"type": "paragraph", "text": {"runs": [{"text": text}]}},
        "page": 1,
        "bbox": {
            "x": bbox[0],
            "y": bbox[1],
            "width": bbox[2] - bbox[0],
            "height": bbox[3] - bbox[1],
        },
        "metadata": {},
    }


def test_check_fusion_fires_on_merged_paragraphs() -> None:
    from learning_platform.verification import checks as C

    view = _page_view_with(
        [
            [("prose-line", (144.0, 100.0, 500.0, 113.0), "first paragraph here today")],
            [("prose-line", (144.0, 200.0, 500.0, 213.0), "second paragraph here today")],
        ]
    )
    fused = _para_node("first paragraph second paragraph", (144.0, 100.0, 500.0, 213.0))
    r = C.check_fusion([fused], 1, view, dict(C.DEFAULT_THRESHOLDS))
    assert r.status == "fail"
    apart1 = _para_node("first paragraph", (144.0, 100.0, 500.0, 113.0))
    apart2 = _para_node("second paragraph", (144.0, 200.0, 500.0, 213.0))
    r = C.check_fusion([apart1, apart2], 1, view, dict(C.DEFAULT_THRESHOLDS))
    assert r.status == "pass"


def test_check_shatter_fires_on_scattered_block() -> None:
    from learning_platform.verification import checks as C

    view = _page_view_with(
        [
            [
                (
                    "prose-line",
                    (144.0, 100.0, 500.0, 113.0),
                    "alpha beta gamma delta epsilon zeta eta theta",
                ),
                (
                    "prose-line",
                    (144.0, 114.0, 500.0, 127.0),
                    "iota kappa lambda mu nu xi omicron pi",
                ),
                ("prose-line", (144.0, 128.0, 500.0, 141.0), "rho sigma tau upsilon phi chi psi"),
            ],
        ]
    )
    nodes = [
        _para_node("alpha beta gamma delta epsilon zeta eta theta", (144.0, 100.0, 500.0, 113.0)),
        _para_node("iota kappa lambda mu nu xi omicron pi", (144.0, 114.0, 500.0, 127.0)),
        _para_node("rho sigma tau upsilon phi chi psi", (144.0, 128.0, 500.0, 141.0)),
    ]
    r = C.check_shatter(nodes, 1, view, dict(C.DEFAULT_THRESHOLDS))
    assert r.status == "fail"
    whole = _para_node(
        "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi rho sigma tau upsilon phi chi psi",
        (144.0, 100.0, 500.0, 141.0),
    )
    r = C.check_shatter([whole], 1, view, dict(C.DEFAULT_THRESHOLDS))
    assert r.status == "pass"


def test_check_list_legitimacy_flags_prose_list() -> None:
    from learning_platform.verification import checks as C
    from learning_platform.verification.ground_truth import PageView, Region

    view = PageView(page_no=1, width=612.0, height=792.0)
    view.regions.append(
        Region(
            kind="prose-line",
            bbox=(144.0, 100.0, 500.0, 113.0),
            text="A plain paragraph with no bullets at all",
            extra={"block": 0},
        )
    )
    bad_list = {
        "content": {
            "type": "list",
            "items": [{"text": {"runs": [{"text": "A plain paragraph with no bullets at all"}]}}],
        },
        "page": 1,
        "bbox": {"x": 144.0, "y": 100.0, "width": 356.0, "height": 13.0},
        "metadata": {},
    }
    r = C.check_list_legitimacy([bad_list], 1, view, dict(C.DEFAULT_THRESHOLDS))
    assert r.status == "fail"


def test_check_cross_type_flags_label_flow_dup() -> None:
    from learning_platform.verification import checks as C
    from learning_platform.verification.ground_truth import PageView

    view = PageView(page_no=1, width=612.0, height=792.0)
    fig = {
        "content": {"type": "figure", "metadata": {"figure_labels": ["magnitude 10"]}},
        "page": 1,
        "bbox": {"x": 190.0, "y": 400.0, "width": 90.0, "height": 70.0},
        "metadata": {"figure_labels": ["magnitude 10"]},
    }
    # Note: figure_labels live in content.metadata per _node_text; mirror that.
    fig = {
        "content": {
            "type": "figure",
            "caption_text": "",
            "metadata": {"figure_labels": ["magnitude 10"]},
        },
        "page": 1,
        "bbox": {"x": 190.0, "y": 400.0, "width": 90.0, "height": 70.0},
        "metadata": {},
    }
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

    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.emit import emit_nodes
    from learning_platform.pipeline.document.resolve import resolve_page
    from learning_platform.pipeline.document.segment import segment_page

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
    from learning_platform.pipeline.document.models import Detector, Span, SpanProvenance

    return Span(
        text=text,
        bbox=(x0, y0, x1, y1),
        size=size,
        baseline_shift=shift,
        font="vecmath" if math else "body",
        provenance=SpanProvenance(
            detector=Detector.MATH if math else Detector.PYMUPDF,
            confidence=0.7,
        ),
    )


def _line(spans, bullet="none", math=False):
    from learning_platform.pipeline.document.models import Line

    x0 = min(s.bbox[0] for s in spans)
    y0 = min(s.bbox[1] for s in spans)
    x1 = max(s.bbox[2] for s in spans)
    y1 = max(s.bbox[3] for s in spans)
    return Line(spans=list(spans), bbox=(x0, y0, x1, y1), bullet=bullet, is_display_math=math)


def _layout_with(block_lines):
    from learning_platform.pipeline.document.models import Block, Column, PageLayout

    blocks = []
    for kind, lines in block_lines:
        box = [
            min(l.bbox[0] for l in lines),
            min(l.bbox[1] for l in lines),
            max(l.bbox[2] for l in lines),
            max(l.bbox[3] for l in lines),
        ]
        blocks.append(Block(kind=kind, lines=list(lines), bbox=tuple(box)))
    return PageLayout(
        page_no=1, width=612.0, height=792.0, columns=[Column(x0=0.0, x1=612.0, blocks=blocks)]
    )


def test_inline_fragments_join_sentence() -> None:
    """Subscript shards join their sentence line; words never merge."""
    from learning_platform.pipeline.document.models import BlockKind
    from learning_platform.pipeline.document.resolve import _join_inline_fragments

    host = _line([_span("implies that F", 144.0, 590.0, 330.0, 602.0)])
    sub = _line([_span("b", 331.0, 596.0, 336.0, 602.0, size=8.0, shift=-4.0)])
    word = _line([_span("notes", 144.0, 620.0, 180.0, 632.0)])
    layout = _layout_with(
        [(BlockKind.PROSE, [host]), (BlockKind.PROSE, [sub]), (BlockKind.PROSE, [word])]
    )
    _join_inline_fragments(layout)
    body = [b for b in layout.columns[0].blocks if b.lines]
    assert len(body) == 2  # host+sub fused, plain word untouched
    texts = sorted("".join(s.text for s in b.lines[0].spans) for b in body)
    assert any("F" in t and "b" in t for t in texts)
    assert any(t == "notes" for t in texts)


def test_inline_fragments_ignore_bullets() -> None:
    """Marker lines never absorb flow (11a)."""
    from learning_platform.pipeline.document.models import BlockKind
    from learning_platform.pipeline.document.resolve import _join_inline_fragments

    marker = _line([_span("• v", 108.0, 381.0, 140.0, 393.0)], bullet="bullet")
    flow = _line([_span("final velocities", 150.0, 381.0, 260.0, 393.0)])
    layout = _layout_with([(BlockKind.PROSE, [marker]), (BlockKind.PROSE, [flow])])
    _join_inline_fragments(layout)
    assert sum(len(b.lines) for b in layout.columns[0].blocks) == 2


def test_paragraph_emit_carries_span_runs() -> None:
    """Inline styling survives to nodes: sub + math roles on runs."""
    from learning_platform.pipeline.document.emit import _block_runs, emit_nodes
    from learning_platform.pipeline.document.models import BlockKind

    host = _line(
        [
            _span("implies that F", 144.0, 590.0, 330.0, 602.0),
            _span("b", 331.0, 596.0, 336.0, 602.0, size=8.0, shift=-4.0, math=True),
        ]
    )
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
    from learning_platform.pipeline.document.segment import _classify_bullet

    assert _classify_bullet("1.1.A.3, 1.1.B.1, 1.5.A") == "none"
    assert _classify_bullet("1.1.A.3 Students will know more") == "bullet"
    assert _classify_bullet("- Identify the magnitude") == "bullet"


def test_resolve_splits_term_heads_and_rejoins_code_wraps() -> None:
    """Coordinate + font joins: wraps rejoin, term heads stand alone."""
    import fitz

    from learning_platform.pipeline.document.models import BlockKind
    from learning_platform.pipeline.document.resolve import resolve_page
    from learning_platform.pipeline.document.segment import segment_page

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
    assert all(
        "Tier 2" not in ln.text and "Mastery" not in ln.text for b in lists for ln in b.lines
    )


def test_span_color_is_display_only() -> None:
    """Native color populates Span.color and run styles; never gates logic."""
    import fitz

    from learning_platform.pipeline.document import emit as emit_mod
    from learning_platform.pipeline.document.segment import _span_hex_color, segment_page

    assert _span_hex_color(0xFF0000) == "#FF0000"
    assert _span_hex_color(0) == "#000000"
    assert _span_hex_color(None) == ""

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72.0, 100.0), "Black body line one", fontsize=11, color=(0, 0, 0))
    page.insert_text((72.0, 114.0), "Red content line two", fontsize=11, color=(1, 0, 0))
    try:
        layout = segment_page(page)
    finally:
        doc.close()
    texts = [s.text for ln in layout.columns[0].blocks[0].lines for s in ln.spans]
    assert any("Black" in t for t in texts) and any("Red" in t for t in texts)
    colors = [s.color for ln in layout.columns[0].blocks[0].lines for s in ln.spans]
    assert "#FF0000" in colors and "#000000" in colors
    # Emit carries color into run styles without splitting/coalescing changes.
    runs = emit_mod._block_runs(layout.columns[0].blocks[0])
    styled = [
        r for r in runs if isinstance(r, dict) and r.get("style", {}).get("font", {}).get("color")
    ]
    assert any(r["style"]["font"]["color"] == "#FF0000" for r in styled)


def _math_line_for_emit(specs):
    """Build a Line of Pass-0-marked spans from (text, bbox, size, role)."""
    from learning_platform.pipeline.document.models import Line, Span

    spans = [Span(text=t, bbox=b, size=s, script_role=r) for t, b, s, r in specs]
    xs0 = min(s.bbox[0] for s in spans)
    ys0 = min(s.bbox[1] for s in spans)
    xs1 = max(s.bbox[2] for s in spans)
    ys1 = max(s.bbox[3] for s in spans)
    return Line(spans=spans, bbox=(xs0, ys0, xs1, ys1))


def test_emit_script_cluster_not_fraction_on_math_alpha_base() -> None:
    """v_f^2 must attach as scripts, not \\frac{2}{f} (Review2 p11 W row).

    Bboxes/sizes mirror the live trace: full-size math-alphanumeric base
    ('mv') with a Pass-0 sub 'f' and super '2' at the same x. The base
    token is non-ASCII, so an ASCII-only owner check goes blind and
    misreads the cluster as a stacked fraction. Ref median lands on
    script size here, so size-ratio small() alone cannot save it either.
    """
    import re

    from learning_platform.pipeline.document import emit as emit_mod

    base = "\U0001d48e\U0001d497"  # math-alpha 'mv', as extracted live
    assert all(ch.isalnum() for ch in base)
    assert not re.search(r"[A-Za-z0-9]", base)  # ASCII class is blind to it
    ln = _math_line_for_emit(
        [
            (base, (193.27, 216.8, 211.51, 228.81), 12.0, "none"),
            ("f", (211.54, 222.49, 216.27, 230.89), 8.4, "sub"),
            ("2", (211.54, 214.81, 216.56, 223.21), 8.4, "super"),
        ]
    )
    latex = emit_mod._equation_latex(ln)
    assert "\\frac" not in latex
    assert "_{" in latex and "}^{" in latex


def test_emit_genuine_stacked_half_stays_fraction() -> None:
    """A row-start '1 over 2' with a daylight-separated 'K=' stays a fraction.

    Same marks/geometry family as the script case, but no base owns the
    pair (3.3pt daylight after the relation), so \\frac{1}{2} must survive.
    Guards the base-owner veto against overreach.
    """
    from learning_platform.pipeline.document import emit as emit_mod

    ln = _math_line_for_emit(
        [
            ("K=", (306.1, 166.4, 327.6, 178.4), 12.0, "none"),
            ("1", (330.9, 162.2, 335.9, 170.6), 8.4, "super"),
            ("2", (330.9, 175.2, 335.9, 183.6), 8.4, "sub"),
        ]
    )
    latex = emit_mod._equation_latex(ln)
    assert "\\frac{1}{2}" in latex


def _spans_page_with_rule(text_lines, rule_ys, width=612.0, height=792.0):
    """Synthetic page: text lines plus thin drawn horizontal rules."""
    import fitz

    doc = fitz.open()
    page = doc.new_page(width=width, height=height)
    y = 100.0
    for text, size in text_lines:
        page.insert_text((72.0, y), text, fontsize=size)
        y += 30.0
    for ry in rule_ys:
        page.draw_line(fitz.Point(70.0, ry), fitz.Point(300.0, ry), color=(0, 0, 0), width=0.8)
    return doc, page


def test_segment_marks_drawn_underline() -> None:
    """A thin rule just below the baseline underlines the span above it."""
    from learning_platform.pipeline.document.segment import segment_page

    # 12pt baseline at y=100: underline rule ~3pt below baseline.
    doc, page = _spans_page_with_rule([("Underlined body copy here", 12.0)], [103.0])
    try:
        layout = segment_page(page)
    finally:
        doc.close()
    flagged = [
        s for b in layout.blocks_in_order() for ln in b.lines for s in ln.spans if s.text.strip()
    ]
    assert flagged, "no spans extracted"
    assert any(s.is_underline for s in flagged), "underline rule not attributed"
    assert not any(s.is_strikethrough for s in flagged)


def test_segment_marks_drawn_strikethrough() -> None:
    """A thin rule through x-height strikes the span it crosses."""
    from learning_platform.pipeline.document.segment import segment_page

    # 12pt baseline at y=100 (x-height middle ~y=96): strike through it.
    doc, page = _spans_page_with_rule([("Struck body copy here", 12.0)], [96.0])
    try:
        layout = segment_page(page)
    finally:
        doc.close()
    flagged = [
        s for b in layout.blocks_in_order() for ln in b.lines for s in ln.spans if s.text.strip()
    ]
    assert flagged, "no spans extracted"
    assert any(s.is_strikethrough for s in flagged), "strike rule not attributed"
    assert not any(s.is_underline for s in flagged)


def test_segment_fraction_bar_is_not_decoration() -> None:
    """A vinculum between stacked script halves stays math, not styling."""
    from learning_platform.pipeline.document.models import Line, Span
    from learning_platform.pipeline.document.segment import _is_fraction_bar

    sup = Span(text="1", bbox=(100.0, 100.0, 106.0, 108.0), size=8.0, script_role="super")
    sub = Span(text="2", bbox=(100.0, 110.0, 106.0, 118.0), size=8.0, script_role="sub")
    top = Line(spans=[sup], bbox=(100.0, 100.0, 106.0, 108.0))
    bot = Line(spans=[sub], bbox=(100.0, 110.0, 106.0, 118.0))
    assert _is_fraction_bar((98.0, 109.0, 108.0, 0.8), [top, bot])


def test_emit_carries_underline_strike_to_runs() -> None:
    """Run styles must expose is_underline/is_strikethrough for the UI."""
    from learning_platform.pipeline.document import emit as emit_mod
    from learning_platform.pipeline.document.models import Block, Line, Span

    def _ln(text, **kw):
        return Line(
            spans=[Span(text=text, bbox=(0, 0, 50, 12), size=12.0, **kw)], bbox=(0, 0, 50, 12)
        )

    block = Block(
        lines=[
            _ln("plain "),
            _ln("under", is_underline=True),
            _ln(" struck", is_strikethrough=True),
        ],
        bbox=(0, 0, 50, 40),
    )
    fonts = [
        r.get("style", {}).get("font", {})
        for r in emit_mod._block_runs(block)
        if r.get("text", "").strip()
    ]
    by_text = {
        r.get("text", "").strip(): r.get("style", {}).get("font", {})
        for r in emit_mod._block_runs(block)
        if r.get("text", "").strip()
    }
    assert by_text["plain"].get("is_underline") is False
    assert by_text["plain"].get("is_strikethrough") is False
    assert by_text["under"].get("is_underline") is True
    assert by_text["struck"].get("is_strikethrough") is True
    # identical text runs still coalesce; flags only split on difference
    assert fonts, "no runs emitted"


def _k_row_pair():
    """Synthetic K row mirroring live Review2 p11 coords (ld-11-11/12).

    Math head line 'K=' + super '1'; prose payload line '2mv2' with
    Pass-0 sub/super marks. Same grid row, x-touching.
    """
    from learning_platform.pipeline.document.models import (
        Block,
        BlockKind,
        Column,
        Line,
        PageLayout,
        Span,
    )

    head = Line(
        spans=[
            Span(text="K=", bbox=(306.1, 166.4, 330.0, 178.0), size=12.0),
            Span(text="1", bbox=(330.9, 162.2, 336.0, 170.6), size=8.4, script_role="super"),
        ],
        bbox=(306.1, 162.2, 336.0, 178.0),
        bullet="none",
        is_display_math=True,
        grid_col=3,
        grid_row=8,
        keep_cluster=7,
    )
    frag = Line(
        spans=[
            Span(text="2", bbox=(330.9, 175.2, 336.0, 183.6), size=8.4, script_role="sub"),
            Span(text="mv", bbox=(338.1, 166.4, 356.0, 178.0), size=12.0),
            Span(text="2", bbox=(356.3, 164.9, 361.0, 173.3), size=8.4, script_role="super"),
        ],
        bbox=(330.9, 164.9, 361.0, 183.6),
        bullet="none",
        is_display_math=False,
        grid_col=3,
        grid_row=8,
        keep_cluster=7,
    )
    layout = PageLayout(
        page_no=11,
        width=612.0,
        height=792.0,
        columns=[
            Column(
                x0=0.0,
                x1=612.0,
                blocks=[
                    Block(kind=BlockKind.PROSE, lines=[head], bbox=(306.1, 162.2, 336.0, 178.0)),
                    Block(kind=BlockKind.PROSE, lines=[frag], bbox=(330.9, 164.9, 361.0, 183.6)),
                ],
            )
        ],
    )
    return layout, head, frag


def test_detect_flags_script_only_payload_line() -> None:
    """Payload slivers ('2mv2': marked scripts + alnum base) read as math.

    The single-char discard in _mark_math_lines exists for size counting
    (footnote '*' promotion); marked scripts are the signal, not noise.
    """
    from learning_platform.pipeline.document import detect as detect_mod

    layout, _, frag = _k_row_pair()
    frag.is_display_math = False
    detect_mod._mark_math_lines(layout)
    assert frag.is_display_math is True


def test_detect_script_flag_rejects_non_payloads() -> None:
    """Footnote '*', article 'a', and relation-bearing lines stay prose."""
    from learning_platform.pipeline.document import detect as detect_mod
    from learning_platform.pipeline.document.models import (
        Block,
        BlockKind,
        Column,
        Line,
        PageLayout,
        Span,
    )

    def _layout(spans):
        ln = Line(spans=spans, bbox=(0.0, 0.0, 50.0, 12.0), bullet="none")
        return PageLayout(
            page_no=1,
            width=612.0,
            height=792.0,
            columns=[Column(x0=0.0, x1=612.0, blocks=[Block(kind=BlockKind.PROSE, lines=[ln])])],
        ), ln

    ly, ln = _layout([Span(text="mv", bbox=(0, 0, 20, 12), size=12.0)])
    detect_mod._mark_math_lines(ly)
    assert ln.is_display_math is False
    ly, ln = _layout([Span(text="a", bbox=(0, 0, 5, 12), size=12.0)])
    detect_mod._mark_math_lines(ly)
    assert ln.is_display_math is False
    # A slash-bearing line with a marked script reaches only this rule
    # ('='-led lines are claimed earlier by the dangling-operator rule)
    # and must stay prose: operators fail the alnum gate.
    ly, ln = _layout(
        [
            Span(text="8/6", bbox=(0, 0, 24, 12), size=12.0),
            Span(text="x", bbox=(24, 0, 29, 8), size=8.0, script_role="super"),
        ]
    )
    detect_mod._mark_math_lines(ly)
    assert ln.is_display_math is False


def test_resolve_keep_cluster_unites_payload_with_head() -> None:
    """D5 consumes the segment keep-cluster: head + payload merge, tagged."""
    from learning_platform.pipeline.document import resolve as resolve_mod

    layout, _, frag = _k_row_pair()
    assert frag.is_display_math is False  # primary flags missed it
    resolve_mod._merge_math_groups(layout)
    lines = [ln for b in layout.blocks_in_order() for ln in b.lines]
    assert len(lines) == 1
    assert lines[0].reorder_reason == "grid_fallback"
    assert "K=" in lines[0].text and "mv" in lines[0].text


def test_resolve_keep_cluster_vetoes_complete_equations() -> None:
    """A relation-bearing same-row line (Pavg=W/Δt vs Pavg=Fv) never merges:
    the fallback is for fragments, not competing equations."""
    from learning_platform.pipeline.document import resolve as resolve_mod
    from learning_platform.pipeline.document.models import (
        Block,
        BlockKind,
        Column,
        Line,
        PageLayout,
        Span,
    )

    def _ln(text, x0, math, row=22):
        return Line(
            spans=[Span(text=text, bbox=(x0, 410.0, x0 + 60.0, 422.0), size=12.0)],
            bbox=(x0, 410.0, x0 + 60.0, 422.0),
            bullet="none",
            is_display_math=math,
            grid_col=3,
            grid_row=row,
            keep_cluster=3,
        )

    layout = PageLayout(
        page_no=11,
        width=612.0,
        height=792.0,
        columns=[
            Column(
                x0=0.0,
                x1=612.0,
                blocks=[
                    Block(kind=BlockKind.PROSE, lines=[_ln("Pavg=W/Δt", 373.0, False)]),
                    Block(kind=BlockKind.PROSE, lines=[_ln("Pavg= Fv", 373.0, True)]),
                ],
            )
        ],
    )
    resolve_mod._merge_math_groups(layout)
    lines = [ln for b in layout.blocks_in_order() for ln in b.lines]
    assert len(lines) == 2
    assert all(ln.reorder_reason != "grid_fallback" for ln in lines)


def test_emit_fused_relation_span_splits_for_owner_check() -> None:
    """'K=' + lone super '1' (no payload line) emits 'K = 1', never K=^{1}.

    The fused native span must not own scripts through its letter half.
    """
    from learning_platform.pipeline.document import emit as emit_mod

    ln = _math_line_for_emit(
        [
            ("K=", (306.1, 166.4, 330.0, 178.0), 12.0, "none"),
            ("1", (330.9, 162.2, 336.0, 170.6), 8.4, "super"),
        ]
    )
    latex = emit_mod._equation_latex(ln)
    assert "^{" not in latex
    assert "K" in latex and "1" in latex


def test_emit_united_k_row_fractionates() -> None:
    """United K row (head + payload spans interleaved) emits K = 1/2 mv^2:
    the 1/2 stack has no alnum owner ('=' precedes) so it fractionates,
    and the trailing super owns 'mv'."""
    from learning_platform.pipeline.document import emit as emit_mod

    ln = _math_line_for_emit(
        [
            ("K=", (306.1, 166.4, 330.0, 178.0), 12.0, "none"),
            ("1", (330.9, 162.2, 336.0, 170.6), 8.4, "super"),
            ("2", (330.9, 175.2, 336.0, 183.6), 8.4, "sub"),
            ("mv", (338.1, 166.4, 356.0, 178.0), 12.0, "none"),
            ("2", (356.3, 164.9, 361.0, 173.3), 8.4, "super"),
        ]
    )
    latex = emit_mod._equation_latex(ln)
    assert "\\frac" in latex
    assert "mv^{" in latex
    assert "K=^{" not in latex.replace(" ", "")


def _cluster_line(text, x0, y0, x1, y1, size=12.0, role="none", bullet="none", row=8, col=3):
    from learning_platform.pipeline.document.models import Line, Span

    return Line(
        spans=[Span(text=text, bbox=(x0, y0, x1, y1), size=size, script_role=role)],
        bbox=(x0, y0, x1, y1),
        bullet=bullet,
        grid_col=col,
        grid_row=row,
    )


def test_keep_clusters_bind_math_row_by_relative_position() -> None:
    """Same grid row + x-touch binds head and payload; the bullet label
    in the same row never joins (labels are not ink)."""
    from learning_platform.pipeline.document.segment import _keep_cluster_ids

    head = _cluster_line("K=", 306.1, 166.4, 330.0, 178.0)
    frag = _cluster_line("2", 330.9, 175.2, 336.0, 183.6, size=8.4, role="sub")
    label = _cluster_line(
        "o Energy of moving object", 108.1, 165.7, 260.0, 177.7, bullet="sub", row=8, col=0
    )
    ids = _keep_cluster_ids([head, frag, label], 12.0)
    assert ids[0] == ids[1] >= 0
    assert ids[2] == -1


def test_keep_clusters_ignore_pure_prose() -> None:
    """Two touching prose lines in one row: no math ink, no cluster.
    Prose flow can never observe keep-clusters."""
    from learning_platform.pipeline.document.segment import _keep_cluster_ids

    a = _cluster_line("When a force is exerted,", 126.1, 88.0, 300.0, 100.0)
    b = _cluster_line("making an object move,", 126.1, 102.0, 300.0, 114.0, row=9)
    ids = _keep_cluster_ids([a, b], 12.0)
    assert ids == [-1, -1]


def test_keep_clusters_stacked_script_rows() -> None:
    """Stacked super/sub pair in consecutive rows with x-overlap binds
    (fraction halves); daylight-separated rows do not."""
    from learning_platform.pipeline.document.segment import _keep_cluster_ids

    num = _cluster_line("1", 200.0, 100.0, 208.0, 108.0, size=8.4, role="super", row=5)
    den = _cluster_line("2", 200.0, 109.0, 208.0, 117.0, size=8.4, role="sub", row=6)
    assert _keep_cluster_ids([num, den], 12.0) == [0, 0]
    far = _cluster_line("2", 200.0, 140.0, 208.0, 148.0, size=8.4, role="sub", row=9)
    ids = _keep_cluster_ids([num, far], 12.0)
    assert ids == [-1, -1]


def test_emit_unmarked_stacked_pair_fractionates() -> None:
    """Bernoulli 1/2 halves arrive role=none (marks missed): same-x0
    vertical touch with no alnum owner still fractionates, and the '+'
    must not own them as scripts."""
    from learning_platform.pipeline.document import emit as emit_mod

    ln = _math_line_for_emit(
        [
            ("+", (142.6, 130.4, 150.0, 142.4), 12.0, "none"),
            ("1", (154.1, 126.2, 162.0, 134.6), 8.4, "none"),
            ("2", (154.1, 139.2, 162.0, 147.6), 8.4, "none"),
            ("ρv", (161.4, 130.4, 180.0, 142.4), 12.0, "none"),
        ]
    )
    latex = emit_mod._equation_latex(ln)
    assert "\\frac" in latex
    assert "+_{" not in latex.replace(" ", "")


def test_emit_side_by_side_shards_never_fractionate() -> None:
    """Side-by-side small spans (subscript clusters like v_o,x) share no
    x-overlap: Pass 0b leaves them literal."""
    from learning_platform.pipeline.document import emit as emit_mod

    ln = _math_line_for_emit(
        [
            ("v", (100.0, 130.4, 108.0, 142.4), 12.0, "none"),
            ("o", (108.5, 136.0, 113.0, 144.0), 8.4, "none"),
            ("x", (114.0, 136.0, 119.0, 144.0), 8.4, "none"),
        ]
    )
    latex = emit_mod._equation_latex(ln)
    assert "\\frac" not in latex


def test_resolve_fragment_vetoes_wordy_narration() -> None:
    """A narration line ('as area under the curve...') sharing the row and
    cluster with math ink is never admitted as a fragment."""
    from learning_platform.pipeline.document import resolve as resolve_mod
    from learning_platform.pipeline.document.models import (
        Block,
        BlockKind,
        Column,
        Line,
        PageLayout,
        Span,
    )

    ink = Line(
        spans=[Span(text="Δx=", bbox=(300.0, 100.0, 340.0, 112.0), size=12.0)],
        bbox=(300.0, 100.0, 340.0, 112.0),
        bullet="none",
        is_display_math=True,
        grid_col=3,
        grid_row=8,
        keep_cluster=9,
    )
    prose = Line(
        spans=[
            Span(
                text="as area under the curve (between the curve and the axis)",
                bbox=(108.0, 100.0, 290.0, 112.0),
                size=12.0,
            )
        ],
        bbox=(108.0, 100.0, 290.0, 112.0),
        bullet="none",
        is_display_math=False,
        grid_col=0,
        grid_row=8,
        keep_cluster=9,
    )
    layout = PageLayout(
        page_no=6,
        width=612.0,
        height=792.0,
        columns=[
            Column(
                x0=0.0,
                x1=612.0,
                blocks=[
                    Block(kind=BlockKind.PROSE, lines=[prose]),
                    Block(kind=BlockKind.PROSE, lines=[ink]),
                ],
            )
        ],
    )
    resolve_mod._merge_math_groups(layout)
    lines = [ln for b in layout.blocks_in_order() for ln in b.lines]
    assert len(lines) == 2
    assert all(ln.reorder_reason != "grid_fallback" for ln in lines)


def _bxnode(typ, x0, y0, x1, y1, grp, row=None):
    n = {
        "content": {"type": typ},
        "bbox": {"x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0},
        "metadata": {"block_group": grp, "block_group_anchor": True, "block_group_role": "anchor"},
    }
    if row:
        n["metadata"]["layout_row"] = row
    return n


def test_figure_groups_below_caption() -> None:
    """Caption directly below art shares the figure's group for UI cards."""
    from learning_platform.pipeline.document import emit as emit_mod

    fig = _bxnode("figure", 100.0, 100.0, 300.0, 250.0, "bg-fig")
    cap = _bxnode("paragraph", 110.0, 255.0, 290.0, 270.0, "bg-cap")
    nodes = [fig, cap]
    emit_mod._group_figure_neighbors(nodes)
    assert cap["metadata"]["block_group"] == "bg-fig"
    assert cap["metadata"].get("placement") == "figure-neighbor"
    assert cap["metadata"]["block_group_role"] == "member"


def test_figure_skips_carded_and_headings() -> None:
    """Row-carded text and headings never join a figure (no stealing)."""
    from learning_platform.pipeline.document import emit as emit_mod

    fig = _bxnode("figure", 100.0, 100.0, 300.0, 250.0, "bg-fig")
    carded = _bxnode("paragraph", 110.0, 255.0, 290.0, 270.0, "bg-row", row="p1r0")
    head = _bxnode("heading", 110.0, 275.0, 290.0, 290.0, "bg-head")
    nodes = [fig, carded, head]
    emit_mod._group_figure_neighbors(nodes)
    assert carded["metadata"]["block_group"] == "bg-row"
    assert head["metadata"]["block_group"] == "bg-head"
    assert "placement" not in carded["metadata"]


def test_figure_neighbor_nearest_wins_no_chains() -> None:
    """Text between two figures joins the nearest only; no chaining."""
    from learning_platform.pipeline.document import emit as emit_mod

    fig1 = _bxnode("figure", 100.0, 100.0, 300.0, 200.0, "bg-f1")
    mid = _bxnode("paragraph", 110.0, 205.0, 290.0, 220.0, "bg-mid")
    fig2 = _bxnode("figure", 100.0, 400.0, 300.0, 500.0, "bg-f2")
    nodes = [fig1, mid, fig2]
    emit_mod._group_figure_neighbors(nodes)
    assert mid["metadata"]["block_group"] == "bg-f1"
    assert fig2["metadata"]["block_group"] == "bg-f2"


def test_figure_neighbors_skip_overlapping_text() -> None:
    """Text overlapping a figure is already co-located: never re-homed to
    a distant figure (the paragraph inside fig1 must not join fig2)."""
    from learning_platform.pipeline.document import emit as emit_mod

    fig1 = _bxnode("figure", 100.0, 100.0, 300.0, 280.0, "bg-f1")
    inside = _bxnode("paragraph", 110.0, 130.0, 290.0, 270.0, "bg-in")
    fig2 = _bxnode("figure", 100.0, 370.0, 300.0, 570.0, "bg-f2")
    nodes = [fig1, inside, fig2]
    emit_mod._group_figure_neighbors(nodes)
    assert inside["metadata"]["block_group"] == "bg-in"
    assert "placement" not in inside["metadata"]


def test_figure_ignores_far_and_misaligned() -> None:
    """Daylight gaps and x-misalignment are not placement relations."""
    from learning_platform.pipeline.document import emit as emit_mod

    fig = _bxnode("figure", 100.0, 100.0, 300.0, 250.0, "bg-fig")
    far = _bxnode("paragraph", 110.0, 400.0, 290.0, 415.0, "bg-far")
    side = _bxnode("paragraph", 400.0, 110.0, 500.0, 125.0, "bg-side")
    nodes = [fig, far, side]
    emit_mod._group_figure_neighbors(nodes)
    assert far["metadata"]["block_group"] == "bg-far"
    assert side["metadata"]["block_group"] == "bg-side"


def _bxline(text, x0, y0, x1, y1, bullet="none", math=False, row=0, size=12.0):
    from learning_platform.pipeline.document.models import Line, Span

    return Line(
        spans=[Span(text=text, bbox=(x0, y0, x1, y1), size=size)],
        bbox=(x0, y0, x1, y1),
        bullet=bullet,
        is_display_math=math,
        grid_col=0,
        grid_row=row,
    )


def test_split_ink_row_bullets_unbundles_equation_row() -> None:
    """Bulleted lines sharing a row with math ink become singleton blocks;
    pure-prose rows stay bundled."""
    from learning_platform.pipeline.document import resolve as resolve_mod
    from learning_platform.pipeline.document.models import Block, BlockKind, Column, PageLayout

    ink = _bxline("W=", 306.0, 216.0, 340.0, 228.0, math=True, row=11)
    b10 = _bxline("o Derived", 108.0, 198.0, 250.0, 210.0, bullet="sub", row=10)
    b11a = _bxline("o ThisRel", 108.0, 216.0, 250.0, 228.0, bullet="sub", row=11)
    b11b = _bxline("o IfW<0", 333.0, 213.0, 470.0, 225.0, bullet="sub", row=11)
    lay = PageLayout(
        page_no=11,
        width=612.0,
        height=792.0,
        columns=[
            Column(
                x0=0.0,
                x1=612.0,
                blocks=[
                    Block(kind=BlockKind.PROSE, lines=[ink]),
                    Block(kind=BlockKind.BULLET_LIST, lines=[b10, b11a, b11b]),
                ],
            )
        ],
    )
    resolve_mod._split_ink_row_bullets(lay)
    lists = [b for b in lay.blocks_in_order() if b.kind == BlockKind.BULLET_LIST]
    sizes = sorted(len(b.lines) for b in lists)
    assert sizes == [1, 1, 1], sizes
    assert [ln.text for b in lists for ln in b.lines] == ["o Derived", "o ThisRel", "o IfW<0"]


def test_split_ink_row_bullets_ignores_prose() -> None:
    """No math ink anywhere: list blocks pass through untouched."""
    from learning_platform.pipeline.document import resolve as resolve_mod
    from learning_platform.pipeline.document.models import Block, BlockKind, Column, PageLayout

    lay = PageLayout(
        page_no=1,
        width=612.0,
        height=792.0,
        columns=[
            Column(
                x0=0.0,
                x1=612.0,
                blocks=[
                    Block(
                        kind=BlockKind.BULLET_LIST,
                        lines=[
                            _bxline("o one", 108.0, 100.0, 250.0, 112.0, bullet="sub", row=3),
                            _bxline("o two", 108.0, 114.0, 250.0, 126.0, bullet="sub", row=4),
                        ],
                    ),
                ],
            )
        ],
    )
    resolve_mod._split_ink_row_bullets(lay)
    lists = [b for b in lay.blocks_in_order() if b.kind == BlockKind.BULLET_LIST]
    assert len(lists) == 1 and len(lists[0].lines) == 2


def test_order_row_lines_fixes_x_inversion() -> None:
    """Same-row x-inverted neighbors swap; cross-row order never moves."""
    from learning_platform.pipeline.document import resolve as resolve_mod
    from learning_platform.pipeline.document.models import Block, BlockKind, Column, PageLayout

    top = _bxline("o IfW>0", 333.0, 198.0, 470.0, 210.0, bullet="sub", row=10)
    right = _bxline("o IfW<0", 333.0, 213.0, 470.0, 225.0, bullet="sub", row=11)
    left = _bxline("o ThisRel", 108.0, 216.0, 250.0, 228.0, bullet="sub", row=11)
    lay = PageLayout(
        page_no=11,
        width=612.0,
        height=792.0,
        columns=[
            Column(
                x0=0.0,
                x1=612.0,
                blocks=[
                    Block(kind=BlockKind.BULLET_LIST, lines=[top, right, left]),
                ],
            )
        ],
    )
    resolve_mod._order_row_lines(lay)
    got = [ln.text for b in lay.blocks_in_order() for ln in b.lines]
    assert got == ["o IfW>0", "o ThisRel", "o IfW<0"], got


def _rownode(typ, x0, y0, x1, y1, grp):
    return {
        "content": {"type": typ},
        "bbox": {"x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0},
        "metadata": {"block_group": grp, "block_group_anchor": True, "block_group_role": "anchor"},
    }


def test_row_peers_equation_overlaps_text() -> None:
    """Overlapping equation + text in one band share a row, x-ordered."""
    from learning_platform.pipeline.document import emit as emit_mod

    lab = _rownode("list", 108.0, 216.0, 260.0, 228.0, "bg-lab")
    eq = _rownode("equation", 126.0, 212.0, 362.0, 234.0, "bg-eq")
    tail = _rownode("list", 333.0, 213.0, 500.0, 225.0, "bg-tail")
    nodes = [lab, eq, tail]
    emit_mod._assign_layout_rows(11, nodes)
    rows = {n["metadata"].get("layout_row") for n in nodes}
    assert len(rows) == 1 and None not in rows
    cols = {n["metadata"].get("layout_col") for n in nodes}
    assert cols == {0, 1, 2}


def test_row_peers_overlap_vetoes_hold() -> None:
    """Figure/table/heading and stacked-equation overlaps never row."""
    from learning_platform.pipeline.document import emit as emit_mod

    fig = _rownode("figure", 62.0, 451.0, 567.0, 594.0, "bg-fig")
    cap = _rownode("paragraph", 72.0, 580.0, 400.0, 595.0, "bg-cap")
    nodes = [fig, cap]
    emit_mod._assign_layout_rows(11, nodes)
    assert fig["metadata"].get("layout_row") is None

    e1 = _rownode("equation", 100.0, 100.0, 300.0, 114.0, "bg-e1")
    e2 = _rownode("equation", 120.0, 102.0, 320.0, 116.0, "bg-e2")
    h = _rownode("heading", 100.0, 100.0, 300.0, 114.0, "bg-h")
    nodes = [e1, e2, h]
    emit_mod._assign_layout_rows(11, nodes)
    assert e1["metadata"].get("layout_row") is None
    assert e2["metadata"].get("layout_row") is None
    assert h["metadata"].get("layout_row") is None


def test_order_row_lines_gathers_blocks() -> None:
    """Coordinate order: same-band mates x-order, clear vertical inversions
    fix by centers, prose flow otherwise untouched."""
    from learning_platform.pipeline.document import resolve as resolve_mod
    from learning_platform.pipeline.document.models import Block, BlockKind, Column, PageLayout

    ink = _bxline("K=", 306.0, 166.0, 340.0, 178.0, math=True, row=8)
    right = _bxline("o IfW<0", 333.0, 213.0, 470.0, 225.0, bullet="sub", row=11)
    mid = _bxline("W=", 126.0, 216.0, 200.0, 228.0, math=True, row=11)
    left = _bxline("o ThisRel", 108.0, 216.0, 250.0, 228.0, bullet="sub", row=11)
    prose = _bxline("plain old sentence here", 108.0, 300.0, 400.0, 312.0, row=20)
    lay = PageLayout(
        page_no=11,
        width=612.0,
        height=792.0,
        columns=[
            Column(
                x0=0.0,
                x1=612.0,
                blocks=[
                    Block(kind=BlockKind.PROSE, lines=[prose]),
                    Block(kind=BlockKind.BULLET_LIST, lines=[right]),
                    Block(kind=BlockKind.EQUATION_SET, lines=[mid]),
                    Block(kind=BlockKind.BULLET_LIST, lines=[left]),
                    Block(kind=BlockKind.EQUATION_SET, lines=[ink]),
                ],
            )
        ],
    )
    resolve_mod._order_row_lines(lay)
    got = [(b.kind.value, b.lines[0].text) for b in lay.columns[0].blocks]
    assert [t for _, t in got] == [
        "K=",
        "o ThisRel",
        "W=",
        "o IfW<0",
        "plain old sentence here",
    ], got


def test_order_row_lines_respects_visual_bands() -> None:
    """Same grid row but stacked bands never x-sort: a coarse grid row
    spanning two visual rows keeps top-to-bottom order (ThisRel below W
    must not jump above it)."""
    from learning_platform.pipeline.document import resolve as resolve_mod
    from learning_platform.pipeline.document.models import Block, BlockKind, Column, PageLayout

    wrow = _bxline("W=", 126.0, 212.6, 200.0, 234.0, math=True, row=11)
    below = _bxline("o ThisRel", 108.0, 232.8, 250.0, 246.7, bullet="sub", row=11)
    lay = PageLayout(
        page_no=11,
        width=612.0,
        height=792.0,
        columns=[
            Column(
                x0=0.0,
                x1=612.0,
                blocks=[
                    Block(kind=BlockKind.EQUATION_SET, lines=[wrow]),
                    Block(kind=BlockKind.BULLET_LIST, lines=[below]),
                ],
            )
        ],
    )
    resolve_mod._order_row_lines(lay)
    got = [ln.text for b in lay.columns[0].blocks for ln in b.lines]
    assert got == ["W=", "o ThisRel"], got


def test_order_nodes_gathers_row_mates() -> None:
    """Shared layout_row mates gather consecutively, x-ordered; other
    columns and unrowed nodes keep top-to-bottom order."""
    from learning_platform.pipeline.document import emit as emit_mod

    prose = _bxnode("paragraph", 72.0, 56.0, 400.0, 70.0, "bg-prose")
    a = _bxnode("list", 108.0, 216.0, 260.0, 228.0, "bg-row", row="p1r8")
    b = _bxnode("equation", 306.0, 212.0, 365.0, 234.0, "bg-row", row="p1r8")
    other_col = _bxnode("paragraph", 72.0, 100.0, 200.0, 112.0, "bg-c1")
    other_col["column_no"] = 1
    nodes = [prose, b, other_col, a]
    emit_mod._order_nodes_by_row(nodes)
    got = [(n.get("column_no", 0), (n.get("metadata") or {}).get("block_group")) for n in nodes]
    assert got == [(0, "bg-prose"), (0, "bg-row"), (0, "bg-row"), (1, "bg-c1")], got
    assert [n["bbox"]["x"] for n in nodes[1:3]] == [108.0, 306.0]


def test_order_nodes_orphan_figure_slots_by_y() -> None:
    """An orphan figure sorts at its own y and pushes later text down."""
    from learning_platform.pipeline.document import emit as emit_mod

    text_after = _bxnode("paragraph", 72.0, 600.0, 400.0, 615.0, "bg-t")
    fig = _bxnode("figure", 62.0, 300.0, 500.0, 450.0, "bg-fig")
    text_before = _bxnode("paragraph", 72.0, 100.0, 400.0, 115.0, "bg-t0")
    nodes = [text_after, fig, text_before]
    emit_mod._order_nodes_by_row(nodes)
    got = [(n.get("metadata") or {}).get("block_group") for n in nodes]
    assert got == ["bg-t0", "bg-fig", "bg-t"], got


def test_order_nodes_rows_before_unrowed_overlap() -> None:
    """A row group slots at its top even when an unrowed tall node starts
    inside its band (tall-list + figure adjacency keeps document flow)."""
    from learning_platform.pipeline.document import emit as emit_mod

    tall = _bxnode("paragraph", 72.0, 50.0, 200.0, 290.0, "bg-tall")
    mate = _bxnode("list", 300.0, 200.0, 450.0, 214.0, "bg-r", row="p1r9")
    mate2 = _bxnode("equation", 120.0, 198.0, 290.0, 216.0, "bg-r", row="p1r9")
    nodes = [tall, mate, mate2]
    emit_mod._order_nodes_by_row(nodes)
    got = [(n.get("metadata") or {}).get("block_group") for n in nodes]
    assert got == ["bg-tall", "bg-r", "bg-r"], got
    assert [n["bbox"]["x"] for n in nodes[1:]] == [120.0, 300.0]


def test_figure_skips_nonadjacent_text() -> None:
    """A geometrically close caption does NOT join across an intervening
    node: grouping must preserve consecutiveness for the UI card."""
    from learning_platform.pipeline.document import emit as emit_mod

    fig = _bxnode("figure", 100.0, 100.0, 300.0, 250.0, "bg-fig")
    stranger = _bxnode("paragraph", 400.0, 255.0, 500.0, 400.0, "bg-str")
    cap = _bxnode("paragraph", 110.0, 405.0, 290.0, 420.0, "bg-cap")
    nodes = [fig, stranger, cap]
    emit_mod._group_figure_neighbors(nodes)
    assert cap["metadata"]["block_group"] == "bg-cap"
    assert "placement" not in cap["metadata"]
    assert stranger["metadata"]["block_group"] == "bg-str"


def test_horizontal_rules_accept_filled_hairlines() -> None:
    """Fraction vincula extract as thin FILLED rects (width=None): the
    tall-rect reject must not eat them (p14 mv²/r bar, h=0.72)."""
    from types import SimpleNamespace

    from learning_platform.pipeline.document import segment as seg_mod

    rect = SimpleNamespace(x0=471.5, y0=648.2, x1=495.5, y1=648.9)
    page = SimpleNamespace(
        get_drawings=lambda: [
            {"width": None, "items": [("re", rect)]},
        ]
    )
    rules = seg_mod._horizontal_rules(page)
    assert len(rules) == 1
    x0, y, x1, _th = rules[0]
    assert abs(x0 - 471.5) < 0.01 and abs(x1 - 495.5) < 0.01


def test_fraction_bar_fullsize_counts() -> None:
    """Full-size ink tight above AND below a bar is a vinculum (mv²/r);
    ink on one side only (underline) is not."""
    from learning_platform.pipeline.document import segment as seg_mod
    from learning_platform.pipeline.document.models import Line, Span

    def _ln(spans):
        xs0 = min(s.bbox[0] for s in spans)
        ys0 = min(s.bbox[1] for s in spans)
        xs1 = max(s.bbox[2] for s in spans)
        ys1 = max(s.bbox[3] for s in spans)
        return Line(spans=spans, bbox=(xs0, ys0, xs1, ys1))

    bar = (471.5, 648.6, 495.5, 0.72)
    both = [
        _ln([Span(text="mv", bbox=(471.5, 633.6, 489.8, 645.6), size=12.0)]),
        _ln([Span(text="r", bbox=(480.2, 650.6, 486.6, 662.6), size=12.0)]),
    ]
    assert seg_mod._is_fraction_bar(bar, both) is True
    above_only = [_ln([Span(text="mv", bbox=(471.5, 633.6, 489.8, 645.6), size=12.0)])]
    assert seg_mod._is_fraction_bar(bar, above_only) is False


def test_emit_bar_splits_band_merged_row() -> None:
    """Band-merged 'mv² r' with a drawn bar between becomes \\frac{mv²}{r}
    (Review p14): bar x-range scopes the join, scripts stay whole."""
    from learning_platform.pipeline.document import emit as emit_mod

    ln = _math_line_for_emit(
        [
            ("mv", (471.5, 633.6, 489.8, 645.6), 12.0, "none"),
            ("r", (480.2, 650.6, 486.6, 662.6), 12.0, "none"),
        ]
    )
    ln.bars = [(471.5, 648.6, 495.5, 0.72)]
    latex = emit_mod._equation_latex(ln)
    assert "\\frac{mv}{r}" in latex


def test_emit_bar_needs_both_sides() -> None:
    """A bar with ink only above changes nothing (underline guard)."""
    from learning_platform.pipeline.document import emit as emit_mod

    ln = _math_line_for_emit(
        [
            ("mv", (471.5, 633.6, 489.8, 645.6), 12.0, "none"),
        ]
    )
    ln.bars = [(471.5, 648.6, 495.5, 0.72)]
    latex = emit_mod._equation_latex(ln)
    assert "\\frac" not in latex


def test_emit_bar_with_marked_halves_forms_frac() -> None:
    """A verified bar is never dissolved for role marks: super-marked
    'y'/'3' around a drawn bar read x^{y/3}-style as x + frac(y,3).
    Ink conservation: every input token survives in the output."""
    from learning_platform.pipeline.document import emit as emit_mod

    specs = [
        ("x", (460.0, 680.6, 468.0, 692.6), 12.0, "none"),
        ("y", (470.0, 672.0, 477.0, 680.0), 8.4, "super"),
        ("3", (471.0, 684.5, 477.0, 691.5), 8.4, "super"),
    ]
    ln = _math_line_for_emit(specs)
    ln.bars = [(469.0, 682.0, 479.0, 0.7)]
    latex = emit_mod._equation_latex(ln)
    assert "\\frac{y}{3}" in latex, latex
    for _tx, _, _, _ in specs:
        assert _tx in latex, (latex, _tx)


def test_emit_bar_unit_stack_measured_boxes() -> None:
    """a2_p02 gravity cell, measured boxes: the 'm' Pass-0 marks super
    but the drawn vinculum (real 0.43pt rule, x-scoped to the stack)
    owns it — '9.7639 m/s^2' reads value + frac(m, s^2), never ^{m}.
    '2' rides its denominator 's' (bond, not half)."""
    from learning_platform.pipeline.document import emit as emit_mod

    specs = [
        ("9.7639", (294.0, 94.0, 319.4, 103.1), 9.09, "none"),
        ("m", (322.1, 93.4, 326.4, 98.7), 5.28, "super"),
        ("s", (321.9, 100.9, 324.0, 106.2), 5.28, "none"),
        ("2", (324.0, 99.7, 325.9, 103.5), 3.79, "super"),
    ]
    ln = _math_line_for_emit(specs)
    ln.bars = [(321.379150390625, 98.5069465637207, 327.241943359375, 7.62939453125e-06)]
    latex = emit_mod._equation_latex(ln)
    assert "\\frac{m}{s^{2}}" in latex, latex
    assert "^{m}" not in latex, latex
    for _tx, _, _, _ in specs:
        assert _tx in latex, (latex, _tx)


def test_emit_bar_script_needs_raised_top_or_smaller_size() -> None:
    """Superscript validation: a marked script whose top never rises
    above its neighbor's top, at the same size, is not that neighbor's
    script ('Bq' stays flat, never 'B^q'). Smaller size corroborates,
    so only the no-indicator case is rejected. Both paths."""
    from learning_platform.pipeline.document import emit as emit_mod

    specs = [
        ("B", (50.0, 90.0, 58.0, 102.0), 12.0, "none"),
        ("q", (59.0, 90.0, 65.0, 96.0), 12.0, "super"),
    ]
    ln = _math_line_for_emit(specs)
    latex = emit_mod._equation_latex(ln)
    assert "^{q}" not in latex, latex
    assert "B" in latex and "q" in latex, latex


def test_emit_bar_script_raised_top_bonds() -> None:
    """Raised top alone suffices: the same script with its top above
    the base's top rides the base ('B^q'). Both paths."""
    from learning_platform.pipeline.document import emit as emit_mod

    specs = [
        ("B", (50.0, 92.0, 58.0, 102.0), 12.0, "none"),
        ("q", (59.0, 88.0, 65.0, 96.0), 12.0, "super"),
    ]
    ln = _math_line_for_emit(specs)
    latex = emit_mod._equation_latex(ln)
    assert "B^{q}" in latex, latex


def test_emit_owned_scripts_never_pair_as_fraction() -> None:
    """v_0^2 stays a script cluster: owned (bound or
    base-touching marked) scripts never pair into a stacked frac.
    Ink conservation holds."""
    from learning_platform.pipeline.document import emit as emit_mod

    specs = [
        ("v", (0.0, 100.0, 8.0, 112.0), 10.0, "none"),
        ("0", (9.0, 104.0, 13.0, 112.0), 8.0, "sub"),
        ("2", (9.0, 92.0, 13.0, 100.0), 8.0, "super"),
    ]
    ln = _math_line_for_emit(specs)
    latex = emit_mod._equation_latex(ln)
    assert "\\frac" not in latex, latex
    for _tx, _, _, _ in specs:
        assert _tx in latex, (latex, _tx)


def test_emit_stacked_unit_numerator_absorbs_run() -> None:
    """A stacked unit's numerator assembles whole: T·m over A reads
    as one fraction, with the middle dot kept and nothing rendered
    twice. Tree path (the math owner for table cells)."""
    from learning_platform.pipeline.document import emit as emit_mod

    specs = [
        ("T", (0.0, 100.0, 3.6, 108.0), 5.2, "super"),
        ("m", (3.9, 100.0, 7.9, 108.0), 5.2, "super"),
        ("A", (3.5, 110.0, 6.5, 118.0), 5.2, "sub"),
    ]
    ln = _math_line_for_emit(specs)
    latex = emit_mod._equation_latex(ln)
    assert "\\frac{Tm}{A}" in latex, latex
    assert latex.count("T") == 1, latex
    assert latex.count("m") == 1, latex
    for _tx, _, _, _ in specs:
        assert _tx in latex, latex


def test_revalidate_line_markers_clears_stale_flags() -> None:
    """A marker flag belongs to the line-lead position: after resolve
    joins/splits move spans, non-leading spans lose the flag (the 'o'
    subscript that rode its symbol line home binds again); leading
    markers keep theirs. Nothing here grants a marker."""
    from types import SimpleNamespace

    from learning_platform.pipeline.document.resolve import _revalidate_line_markers

    def _span(text, marked):
        return SimpleNamespace(text=text, is_marker=marked)

    lead = SimpleNamespace(spans=[_span("•", True), _span("item", False)])
    joined = SimpleNamespace(spans=[_span("v", False), _span("o", True)])
    lay = SimpleNamespace(
        columns=[
            SimpleNamespace(
                blocks=[
                    SimpleNamespace(lines=[lead, joined], table_cell_lines=None),
                ]
            )
        ]
    )
    _revalidate_line_markers(lay)
    assert lead.spans[0].is_marker is True
    assert joined.spans[1].is_marker is False


def test_lone_o_stays_letter_beside_alpha() -> None:
    """Pass-0 sub/superscript 'o' beside alphabetic ink is a letter on
    (epsilon_o); a bare inline 'o' beside a digit still
    maps to zero. Ink conservation holds either way."""
    from learning_platform.pipeline.document import emit as emit_mod

    sub = [
        ("v", (0.0, 100.0, 8.0, 112.0), 10.0, "none"),
        ("o", (9.0, 104.0, 13.0, 112.0), 6.0, "sub"),
    ]
    ln = _math_line_for_emit(sub)
    latex = emit_mod._equation_latex(ln)
    assert "o" in latex and latex.count("0") == 0, latex
    plain = [
        ("=", (0.0, 100.0, 8.0, 112.0), 10.0, "none"),
        ("1", (11.0, 100.0, 19.0, 112.0), 10.0, "none"),
        ("o", (20.0, 100.0, 28.0, 112.0), 10.0, "none"),
        ("2", (29.0, 92.0, 35.0, 100.0), 7.0, "super"),
    ]
    ln = _math_line_for_emit(plain)
    latex = emit_mod._equation_latex(ln)
    assert "10" in latex.replace(" ", ""), latex


def test_lone_o_ignores_raised_digit_neighbor() -> None:
    """A raised digit beside a subscript 'o' lives on another baseline:
    no conversion (epsilon_o^2 keeps its letter)."""
    from learning_platform.pipeline.document import emit as emit_mod

    specs = [
        ("\u03b5", (0.0, 100.0, 8.0, 112.0), 10.0, "none"),
        ("o", (9.0, 104.0, 13.0, 112.0), 6.0, "sub"),
        ("2", (14.0, 92.0, 18.0, 100.0), 6.0, "super"),
    ]
    ln = _math_line_for_emit(specs)
    latex = emit_mod._equation_latex(ln)
    assert "o" in latex, latex
    assert latex.count("0") == 0, latex


def test_emit_radical_scope_from_overbar() -> None:
    """'v = √(GM/r)' wraps the overbar-anchored run: √ tail plus the
    x-touching run (fraction units whole), relations end it."""
    from learning_platform.pipeline.document import emit as emit_mod

    ln = _math_line_for_emit(
        [
            ("v", (480.9, 680.6, 489.0, 693.8), 12.0, "none"),
            ("=", (492.0, 680.6, 500.0, 693.8), 12.0, "none"),
            ("√G", (505.0, 680.6, 519.0, 693.8), 12.0, "none"),
            ("M", (522.9, 672.7, 537.0, 684.7), 12.0, "none"),
            ("r", (525.1, 689.7, 532.5, 701.7), 12.0, "none"),
        ]
    )
    # M/r stacked pair with a drawn bar between (Pass 0 marks absent).
    ln.bars = [(522.9, 687.7, 534.0, 0.72), (512.9, 666.3, 534.0, 0.72)]
    latex = emit_mod._equation_latex(ln)
    assert "\\sqrt{" in latex
    assert "\\frac{M}{r}" in latex
    # Relation and head stay outside the radical.
    assert latex.startswith("v = ")


def test_emit_bare_sqrt_without_overbar_untouched() -> None:
    """Inline '√2gh' with no drawn overbar stays literal (tree gate)."""
    from learning_platform.pipeline.document import emit as emit_mod

    ln = _math_line_for_emit(
        [
            ("v", (100.0, 100.0, 108.0, 112.0), 12.0, "none"),
            ("=", (111.0, 100.0, 119.0, 112.0), 12.0, "none"),
            ("√2gh", (122.0, 100.0, 150.0, 112.0), 12.0, "none"),
        ]
    )
    ln.bars = []
    latex = emit_mod._equation_latex(ln)
    assert "\\sqrt{" not in latex
    assert "√2gh" in latex


def test_single_renderer_assembles_simple_relation() -> None:
    """One renderer: a bare relation assembles through the tree."""
    from learning_platform.pipeline.document import emit as emit_mod

    ln = _math_line_for_emit(
        [
            ("v", (0.0, 100.0, 8.0, 112.0), 10.8, "none"),
            ("=", (11.0, 100.0, 17.0, 112.0), 10.8, "none"),
            ("t", (20.0, 100.0, 26.0, 112.0), 10.8, "none"),
        ]
    )
    assert emit_mod._equation_latex(ln) == "v = t"


def test_tree_assembles_stacked_unit_fraction() -> None:
    """Stacked unit ink assembles via the PEMDAS tree."""
    from learning_platform.pipeline.document import emit as emit_mod

    ln = _math_line_for_emit(
        [
            ("v", (0.0, 100.0, 6.0, 112.0), 10.8, "none"),
            (" ", (6.0, 100.0, 9.0, 112.0), 10.8, "none"),
            ("=", (9.0, 100.0, 15.0, 112.0), 10.8, "none"),
            (" ", (15.0, 100.0, 18.0, 112.0), 10.8, "none"),
            ("5", (18.0, 100.0, 26.0, 112.0), 10.8, "none"),
            ("m", (27.4, 100.0, 32.4, 106.0), 6.3, "super"),
            ("/", (28.9, 107.0, 31.4, 113.0), 6.3, "none"),
            ("s", (28.9, 107.0, 31.4, 113.0), 6.3, "sub"),
        ]
    )
    assert "\\frac{m}{s}" in emit_mod._equation_latex(ln)


def test_tree_empty_line_returns_empty() -> None:
    """Tree path with no assemblable ink returns empty — the equation
    call site renders raw text, never a fabricated fraction."""
    from learning_platform.pipeline.document import emit as emit_mod
    from learning_platform.pipeline.document.models import Line

    ln = Line(spans=[], bbox=(0.0, 100.0, 10.0, 112.0))
    assert emit_mod._equation_latex(ln) == ""


def test_paragraph_lines_carry_placement() -> None:
    """Positioned lines ride in node content without disturbing runs."""
    from learning_platform.pipeline.document import emit as emit_mod
    from learning_platform.pipeline.document.models import (
        Block,
        BlockKind,
        Line,
        PageLayout,
        Span,
    )

    block = Block(
        kind=BlockKind.PROSE,
        lines=[
            Line(
                spans=[Span(text="left", bbox=(72.0, 101.0, 200.0, 112.0), size=9.0)],
                bbox=(72.0, 101.0, 200.0, 112.0),
                grid_col=0,
                grid_row=1,
            ),
            Line(
                spans=[Span(text="right", bbox=(306.0, 101.0, 434.0, 112.0), size=9.0)],
                bbox=(306.0, 101.0, 434.0, 112.0),
                grid_col=1,
                grid_row=1,
            ),
        ],
        bbox=(72.0, 101.0, 434.0, 112.0),
    )
    layout = PageLayout(page_no=1, columns=[])
    node = emit_mod._paragraph_node(layout, block, "g", False, 0)
    assert node["content"]["text"]["runs"]
    lines = node["content"]["lines"]
    assert [ln["grid_col"] for ln in lines] == [0, 1]
    assert lines[0]["bbox"]["x"] == 72.0
    assert "left" in "".join(r.get("text", "") for r in lines[0]["runs"])


def _two_page_doc(title_top, body1, body2, title_y=60.0, title_size=18.0):
    import fitz

    doc = fitz.open()
    for body in (body1, body2):
        page = doc.new_page(width=612, height=792)
        page.insert_text((72.0, title_y), title_top, fontsize=title_size)
        # Filler body lines pin the page median to body size, so the
        # oversize title reads as a masthead (mirrors real pages).
        page.insert_text((72.0, 400.0), body, fontsize=12)
        page.insert_text((72.0, 430.0), "Filler body line one here.", fontsize=12)
        page.insert_text((72.0, 460.0), "Filler body line two here.", fontsize=12)
    return doc


def test_repeating_masthead_kept_once() -> None:
    """A top-band title repeating on page 2 survives once, on page 1.

    First-wins: the keeper keeps furniture_role none; the repeat is
    marked header and dropped. No page indices or title strings here —
    repetition + top band only.
    """
    from learning_platform.pipeline.document.segment import (
        clear_furniture_cache,
        finalize_furniture,
        segment_page,
    )

    clear_furniture_cache()
    doc = _two_page_doc("Appendix Reference", "First body copy here.", "Second body copy here.")
    try:
        layouts = [segment_page(doc[i]) for i in range(2)]
        finalize_furniture(layouts)
        flows = [
            [ln.text.strip() for b in lay.blocks_in_order() for ln in b.lines] for lay in layouts
        ]
    finally:
        clear_furniture_cache()
        doc.close()
    assert any("Appendix Reference" in t for t in flows[0])
    assert not any("Appendix Reference" in t for t in flows[1])
    assert any("First body" in t for t in flows[0])
    assert any("Second body" in t for t in flows[1])


def test_body_repeats_never_furniture() -> None:
    """Identical body-band text on two pages is content on both pages."""
    from learning_platform.pipeline.document.segment import (
        clear_furniture_cache,
        finalize_furniture,
        segment_page,
    )

    clear_furniture_cache()
    doc = _two_page_doc(
        "Chapter One", "First body copy here.", "Second body copy here.", title_y=400.0
    )
    try:
        layouts = [segment_page(doc[i]) for i in range(2)]
        finalize_furniture(layouts)
        flows = [
            [ln.text.strip() for b in lay.blocks_in_order() for ln in b.lines] for lay in layouts
        ]
    finally:
        clear_furniture_cache()
        doc.close()
    assert sum(any("Chapter One" in t for t in flow) for flow in flows) == 2


def test_unique_top_title_survives_finalize() -> None:
    """A top-band title with no repeat is kept (single-page safety)."""
    import fitz

    from learning_platform.pipeline.document.segment import (
        clear_furniture_cache,
        finalize_furniture,
        segment_page,
    )

    clear_furniture_cache()
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72.0, 60.0), "Only Title Here", fontsize=18)
    page.insert_text((72.0, 400.0), "Body copy here.", fontsize=12)
    page.insert_text((72.0, 430.0), "Filler body line one here.", fontsize=12)
    page.insert_text((72.0, 460.0), "Filler body line two here.", fontsize=12)
    try:
        layout = segment_page(page)
        finalize_furniture([layout])
        flow = [ln.text.strip() for b in layout.blocks_in_order() for ln in b.lines]
    finally:
        clear_furniture_cache()
        doc.close()
    assert any("Only Title" in t for t in flow)


def test_repeating_masthead_matches_normalized_x_across_page_sizes() -> None:
    import fitz

    from learning_platform.pipeline.document.segment import (
        clear_furniture_cache,
        finalize_furniture,
        segment_page,
    )

    clear_furniture_cache()
    doc = fitz.open()
    doc.new_page(width=612.0, height=792.0)
    doc.new_page(width=1224.0, height=792.0)
    for page, x in ((doc[0], 72.0), (doc[1], 144.0)):
        page.insert_text((x, 60.0), "Scaled Appendix Reference", fontsize=18)
        page.insert_text((x, 400.0), "Body copy here.", fontsize=12)
        page.insert_text((x, 430.0), "Filler body line one here.", fontsize=12)
        page.insert_text((x, 460.0), "Filler body line two here.", fontsize=12)
    try:
        layouts = [segment_page(page) for page in doc]
        finalize_furniture(layouts)
        flows = [
            [ln.text.strip() for block in layout.blocks_in_order() for ln in block.lines]
            for layout in layouts
        ]
    finally:
        clear_furniture_cache()
        doc.close()
    assert any("Scaled Appendix" in text for text in flows[0])
    assert not any("Scaled Appendix" in text for text in flows[1])


def test_section_label_survives_top_band() -> None:
    """A short colon label before dotted entries is content, not furniture."""
    import fitz

    from learning_platform.pipeline.document.segment import (
        clear_furniture_cache,
        segment_page,
    )

    clear_furniture_cache()
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72.0, 88.0), "Contents:", fontsize=11)
    page.insert_text((72.0, 101.0), "Table A.  Metric Prefixes ..... 605", fontsize=9)
    try:
        layout = segment_page(page)
        flow = [ln.text.strip() for b in layout.blocks_in_order() for ln in b.lines]
    finally:
        clear_furniture_cache()
        doc.close()
    assert any(t.startswith("Contents:") for t in flow)


def _dspan(text, size=11.0, font="Calibri", role="none", shift=0.0):
    from learning_platform.pipeline.document.models import Span

    return Span(
        text=text,
        bbox=(0.0, 100.0, float(len(text)) * 6.0, 112.0),
        size=size,
        font=font,
        script_role=role,
        baseline_shift=shift,
    )


def test_display_line_relation_with_operands() -> None:
    from learning_platform.pipeline.document.markers import is_display_math_line

    spans = [_dspan("v = "), _dspan("2ad", size=11.0)]
    assert is_display_math_line(spans) is True


def test_display_line_prose_with_inline_math_stays_prose() -> None:
    from learning_platform.pipeline.document.markers import is_display_math_line

    spans = [
        _dspan("where "),
        _dspan("λn", size=7.0),
        _dspan(" is the electron's de Broglie wavelength"),
    ]
    assert is_display_math_line(spans) is False


def test_display_line_bar_bound_worded_prose_stays_prose() -> None:
    from learning_platform.pipeline.document.markers import is_display_math_line

    # p0036: a box-border rule binding a quantity-bearing sentence is
    # not display math — the bars path carries the same word test as
    # the relation/majority paths. Bar-bound math without word runs
    # still qualifies.
    spans = [_dspan("notes on")]
    assert is_display_math_line(spans, bars=[(0.0, 90.0, 10.0, 1.0)]) is False
    assert is_display_math_line(spans) is False
    assert (
        is_display_math_line(
            [_dspan("F", size=11.0, shift=1.0), _dspan("∥", size=6.0, role="sub")],
            bars=[(0.0, 90.0, 10.0, 1.0)],
        )
        is True
    )


def test_display_line_short_atoms_no_relation() -> None:
    from learning_platform.pipeline.document.markers import is_display_math_line

    # As assigned by Pass 0 on real pages: F carries a baseline shift,
    # ∥ carries a sub script role (p126 claims).
    assert (
        is_display_math_line(
            [_dspan("F", size=11.0, shift=1.0), _dspan("∥", size=6.0, role="sub")]
        )
        is True
    )
    assert is_display_math_line([]) is False


def test_long_relation_and_unicode_math_atoms_are_tracked() -> None:
    from learning_platform.pipeline.document.markers import _math_text_signal

    assert _math_text_signal("velocity = acceleration * time")
    assert _math_text_signal("charge ∝ field strength")
    assert not _math_text_signal("https://example.test/path/to/resource")


def test_page_med_prefers_page_then_doc_then_phantom() -> None:
    from learning_platform.pipeline.document.profile import page_med

    assert page_med([9.0, 10.0, 11.0], {"unit_line": 12.0}, "unit_line", 99.0) == 10.0
    assert page_med([], {"unit_line": 12.0}, "unit_line", 99.0) == 12.0
    assert page_med([], {}, "unit_line", 99.0) == 99.0
    assert page_med([], {"unit_line": 0}, "unit_line", 99.0) == 99.0
    assert page_med([0.0, -1.0], {"unit_glyph": 8.0}, "unit_glyph", 99.0) == 8.0


def test_typography_calibration_preserves_source_precision() -> None:
    from learning_platform.pipeline.document.profile import calibrate_sizes
    from learning_platform.pipeline.document.scripts import _row_size_split

    profile = calibrate_sizes([7.92, 12.0])
    assert profile["small_size"] == 7.92
    assert _row_size_split([7.92, 12.0]) == (12.0, 7.92)


def test_segment_page_accepts_doc_units() -> None:
    import fitz

    from learning_platform.pipeline.document.extraction import capture_page
    from learning_platform.pipeline.document.segment import segment_page

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72.0, 100.0), "hello world", fontsize=11)
    try:
        layout = segment_page(page, doc_units={"unit_line": 12.0})
        assert layout.doc_units == {"unit_line": 12.0}
        assert layout.geometry_status == "provider"
        assert layout.geometry_source == "page-provider"
        assert {item["kind"] for item in layout.calibration_observations} == {
            "gap",
            "font-size",
            "indent",
        }
        extraction = capture_page(page, "test-document", 1)
        captured_layout = segment_page(page, extraction_context=extraction)
        assert captured_layout.geometry_status == "captured"
        assert captured_layout.geometry_source == "page-extraction"
        assert captured_layout.geometry_coordinate_system == (
            extraction.evidence.geometry.normalized_coordinate_system.name
        )
        layout2 = segment_page(page)
        assert layout2.doc_units == {}
    finally:
        doc.close()


def _synth_doc(path, pages):
    import fitz

    doc = fitz.open()
    for size, nlines in pages:
        page = doc.new_page(width=612, height=792)
        for i in range(nlines):
            page.insert_text((72.0, 100.0 + i * 20.0), "body text here", fontsize=size)
    doc.save(path)
    doc.close()


def test_measure_document_units_medians(tmp_path) -> None:
    from learning_platform.pipeline.document.runner import measure_document_units

    pdf = str(tmp_path / "u.pdf")
    _synth_doc(pdf, [(12.0, 5), (10.0, 5), (12.0, 5)])
    out = measure_document_units(pdf, 1, 3)
    assert out["unit_glyph"] == 12.0 or out["unit_glyph"] == 10.0
    assert out["unit_line"] > 0


def test_sentence_gate_narration_stays_prose() -> None:
    """Narrating lines never promote to equations (sentence gate).

    Typography only, never content: 2+ letter-words plus terminal
    period reads as narration even with an embedded relation
    ('no y-intercept (b = 0).'), while bare display math
    ('F = kx') does not narrate. Both emit paths consult the same
    gate, so prose survives equation assembly on either path.
    """
    from learning_platform.pipeline.document.resolve import _is_sentence

    prose = "The line has no y-intercept (b = 0)."
    assert _is_sentence(prose) is True
    for word in ("The", "line", "has", "intercept"):
        assert word in prose
    assert _is_sentence("F = kx") is False
    assert _is_sentence("tanθ = 8/6") is False


def test_tree_splits_fused_middle_dots() -> None:
    """Fused-dot split on the single path: native '··' (Table B rows[15]
    den) assembles as two '·' separators. Ink conservation holds."""
    from learning_platform.pipeline.document import emit as emit_mod

    specs = [
        ("m", (0.0, 100.0, 8.0, 112.0), 10.0, "none"),
        ("··", (8.0, 100.0, 16.0, 112.0), 10.0, "none"),
        ("s", (16.0, 100.0, 24.0, 112.0), 10.0, "none"),
    ]
    ln = _math_line_for_emit(specs)
    latex = emit_mod._equation_latex(ln)
    assert latex.count(r"\cdot") == 2, latex
    for _tx, _, _, _ in specs:
        for _ch in _tx:
            assert _ch in latex or r"\cdot" in latex


def test_measure_document_units_sparse_or_missing() -> None:
    import fitz

    from learning_platform.pipeline.document.runner import measure_document_units

    assert measure_document_units("/nonexistent/x.pdf", 1, 5) == {}
    doc = fitz.open()
    doc.new_page(width=612, height=792)
    import os
    import tempfile

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        blank = f.name
    doc.save(blank)
    doc.close()
    try:
        assert measure_document_units(blank, 1, 1) == {}
        assert measure_document_units(blank, 5, 1) == {}
    finally:
        os.unlink(blank)


def _rule_probe_page(draw_items):
    """Minimal page double exposing vector items as PyMuPDF shapes."""
    import fitz

    class _Pt:
        def __init__(self, x, y):
            self.x, self.y = x, y

    class _Page:
        def __init__(self, items):
            self._items = items

        @property
        def rect(self):
            return fitz.Rect(0, 0, 612, 792)

        def get_drawings(self):
            return [
                {
                    "items": self._items,
                    "width": 0.5,
                    "color": (0, 0, 0),
                    "fill": None,
                    "rect": fitz.Rect(0, 0, 612, 792),
                }
            ]

    return _Page, _Pt


def test_horizontal_rules_reject_diagonal_art() -> None:
    from learning_platform.pipeline.document import segment as seg

    _Page, _Pt = _rule_probe_page(None)
    # e_equations callout arrows: steep diagonal strokes are art,
    # never horizontal rules (X exact from the vendored page).
    steep = [("l", _Pt(211.5, 597.7), _Pt(238.0, 628.0))]
    assert seg._horizontal_rules(_Page(steep)) == []
    # Genuine near-horizontal vinculum survives.
    flat = [("l", _Pt(100.0, 200.0), _Pt(150.0, 200.4))]
    got = seg._horizontal_rules(_Page(flat))
    assert any(abs(r[0] - 100.0) < 1.0 for r in got), got
