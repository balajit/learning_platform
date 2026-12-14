"""Independent extraction completeness reconciliation tests."""

from __future__ import annotations

import base64
from dataclasses import replace

from learning_platform.models.document import (
    CanTableCell,
    DocumentNode,
    Paragraph,
    TableBlock,
    TableRow,
)
from learning_platform.pipeline.document.completeness import (
    CertificationStatus,
    CompletenessStatus,
    verify_completeness,
)
from learning_platform.pipeline.document.extraction import (
    CoordinateSystem,
    DocumentExtraction,
    ExtractionCoverage,
    ExtractionFailure,
    OcrRegionOutcome,
    PageExtraction,
    PageGeometry,
    RawDrawing,
    RawImage,
    RawImageOccurrence,
    RawImageResource,
    RawLine,
    RawNativeObject,
    RawSpan,
    RawTable,
    RawTableCell,
    RawTextBlock,
    RawWord,
    SourceReference,
    TextRepresentation,
    TextTransformation,
    build_extraction_archive,
)
from learning_platform.pipeline.document.models import PageLayout


def _page(page_number: int = 1) -> PageExtraction:
    coordinates = CoordinateSystem(name="test", origin="top-left", axis_y="down", unit="point")
    geometry = PageGeometry(
        page_rect={"values": (0.0, 0.0, 100.0, 100.0), "coordinate_system": coordinates},
        width=100.0,
        height=100.0,
        source_width=100.0,
        source_height=100.0,
        original_coordinate_system=coordinates,
        normalized_coordinate_system=coordinates,
        display_coordinate_system=coordinates,
    )
    return PageExtraction(
        document_id="doc-1",
        page_number=page_number,
        geometry=geometry,
        extraction_id=f"page-{page_number}",
    )


def test_reference_index_covers_native_element_families() -> None:
    page = _page()

    def reference(element_type: str, position: int) -> SourceReference:
        return SourceReference(
            document_id="doc-1",
            page_number=1,
            element_type=element_type,
            native_position=(position,),
            extraction_id=page.extraction_id,
        )

    values = {
        "word": RawWord(text="word", source_reference=reference("word", 1)),
        "image": RawImage(metadata_json="{}", source_reference=reference("image", 2)),
        "image_occurrence": RawImageOccurrence(
            metadata_json="{}",
            source_reference=reference("image_occurrence", 3),
        ),
        "image_resource": RawImageResource(
            metadata_json="{}",
            source_reference=reference("image_resource", 4),
        ),
        "drawing": RawDrawing(metadata_json="{}", source_reference=reference("drawing", 5)),
        "table": RawTable(
            row_count=1,
            column_count=1,
            detection_method="test",
            cells=(
                RawTableCell(
                    row_index=0,
                    column_index=0,
                    status="extracted",
                    source_references=(reference("table_cell", 7),),
                ),
            ),
            source_reference=reference("table", 6),
        ),
        "link": RawNativeObject(
            kind="link",
            metadata_json="{}",
            source_reference=reference("link", 8),
        ),
        "annotation": RawNativeObject(
            kind="annotation",
            metadata_json="{}",
            source_reference=reference("annotation", 9),
        ),
        "widget": RawNativeObject(
            kind="widget",
            metadata_json="{}",
            source_reference=reference("widget", 10),
        ),
    }
    page = page.model_copy(
        update={
            "words": (values["word"],),
            "images": (values["image"],),
            "image_occurrences": (values["image_occurrence"],),
            "image_resources": (values["image_resource"],),
            "drawings": (values["drawing"],),
            "tables": (values["table"],),
            "links": (values["link"],),
            "annotations": (values["annotation"],),
            "widgets": (values["widget"],),
        }
    )

    index = DocumentExtraction(document_id="doc-1", page_count=1, pages=(page,)).reference_index()

    assert all(value.source_reference.stable_id in index for value in values.values())
    assert "doc-1/page/1/table/6@page-1/cell/0.0" in index


def test_ocr_provenance_mutations_block_certification() -> None:
    page = _page()
    coordinates = page.geometry.normalized_coordinate_system
    resource_reference = SourceReference(
        document_id="doc-1",
        page_number=1,
        element_type="image_resource",
        native_position=(1,),
        extraction_id=page.extraction_id,
    )
    occurrence_reference = SourceReference(
        document_id="doc-1",
        page_number=1,
        element_type="image_occurrence",
        native_position=(1,),
        extraction_id=page.extraction_id,
    )
    resource = RawImageResource(
        metadata_json="{}",
        image_sha256="image-digest",
        source_reference=resource_reference,
    )
    occurrence = RawImageOccurrence(
        metadata_json="{}",
        bbox=(10.0, 10.0, 90.0, 90.0),
        resource_reference=resource_reference,
        source_reference=occurrence_reference,
    )
    transformation = TextTransformation(
        transformation_id="ocr-transform-1",
        transformation_type="ocr_reconciliation",
        original_value="",
        resulting_value="recognized",
        reason="OCR is a separate representation of image-region content",
        algorithm="ocr_provider",
        algorithm_version="1",
    )
    outcome = OcrRegionOutcome(
        region_id="ocr-region-1",
        bbox=(10.0, 10.0, 90.0, 90.0),
        coordinate_system=coordinates,
        status="ocr_completed",
        reconciliation="ocr_only",
        provider="TestOcr",
        source_image_reference=occurrence_reference.stable_id,
        source_image_resource_reference=resource_reference.stable_id,
        source_image_sha256="image-digest",
        render_scale=2.0,
        transformations=(transformation,),
    )
    page = page.model_copy(
        update={
            "image_resources": (resource,),
            "image_occurrences": (occurrence,),
            "ocr_regions": (outcome,),
        }
    )
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(page,))

    for mutation in (
        {"source_image_reference": "wrong-occurrence"},
        {"source_image_resource_reference": "wrong-resource"},
        {"source_image_sha256": "wrong-digest"},
        {"transformations": ()},
        {"provider": "unknown"},
        {"render_scale": None},
    ):
        mutated_page = page.model_copy(
            update={
                "ocr_regions": (outcome.model_copy(update=mutation),),
            }
        )
        mutated_evidence = evidence.model_copy(update={"pages": (mutated_page,)})
        report = verify_completeness(
            mutated_evidence,
            [PageLayout(page_no=1)],
            [],
            archive=build_extraction_archive(mutated_evidence),
            native_census={1: {}},
            native_census_status="succeeded",
        )

        assert report.certification_status != CertificationStatus.CERTIFIED
        assert any(item["invariant"] == "ocr_provenance" for item in report.findings)


def test_completeness_reports_missing_page_and_untraceable_node() -> None:
    evidence = DocumentExtraction(document_id="doc-1", page_count=2, pages=(_page(),))
    node = DocumentNode(content=Paragraph())
    report = verify_completeness(evidence, [PageLayout(page_no=1)], [node])

    assert report.extraction_status == CompletenessStatus.PARTIAL
    assert report.projection_status == CompletenessStatus.PARTIAL
    assert report.provenance_coverage["unresolved_nodes"] == 1
    assert any(item["invariant"] == "page_coverage" for item in report.findings)
    assert report.report_id
    assert report.report_id == report.report_id


def test_document_facets_affect_certification_without_treating_absence_as_failure() -> None:
    page = _page()
    failed_evidence = DocumentExtraction(
        document_id="doc-1",
        page_count=1,
        pages=(page,),
        coverage=(
            ExtractionCoverage(
                facet="metadata",
                status="failed",
                detail="document metadata provider failed",
            ),
            ExtractionCoverage(facet="pages", status="observed"),
        ),
    )
    failed_report = verify_completeness(
        failed_evidence,
        [PageLayout(page_no=1, width=100.0, height=100.0)],
        [],
        archive=build_extraction_archive(failed_evidence),
        native_census={1: {}},
        native_census_status="succeeded",
    )

    absent_evidence = failed_evidence.model_copy(
        update={
            "coverage": (
                ExtractionCoverage(facet="metadata", status="absent"),
                ExtractionCoverage(facet="pages", status="observed"),
            ),
        }
    )
    absent_report = verify_completeness(
        absent_evidence,
        [PageLayout(page_no=1, width=100.0, height=100.0)],
        [],
        archive=build_extraction_archive(absent_evidence),
        native_census={1: {}},
        native_census_status="succeeded",
    )

    assert failed_report.certification_status == CertificationStatus.NOT_CERTIFIED
    assert any(
        item.get("facet") == "metadata" and item.get("scope") == "document"
        for item in failed_report.failed_elements
    )
    assert any(
        item.get("layer") == "document" and item.get("outcome") == "failed"
        for item in failed_report.accounting
    )
    assert absent_report.certification_status == CertificationStatus.CERTIFIED
    assert not any(item.get("invariant") == "document_coverage" for item in absent_report.findings)


def test_failed_document_capture_survives_binding_archive_reload_and_certification(
    tmp_path,
    monkeypatch,
) -> None:
    from types import SimpleNamespace
    from uuid import uuid4

    import pymupdf as fitz

    from learning_platform.pipeline.document.completeness import verify_completeness
    from learning_platform.pipeline.document.extraction import load_extraction_archive
    from learning_platform.pipeline.document.structure import _archive_binding

    pdf = tmp_path / "document-facet-failure.pdf"
    document = fitz.open()
    document.new_page(width=100, height=100)
    document.save(pdf)
    document.close()

    def fail_document_capture(*_args, **_kwargs):
        raise RuntimeError("document facet provider failed")

    monkeypatch.setattr(
        "learning_platform.pipeline.document.extraction.capture_document",
        fail_document_capture,
    )
    page = _page()
    binding, archive = _archive_binding(
        str(pdf),
        uuid4(),
        [SimpleNamespace(page_no=1, nodes_json={"extraction": page.model_dump(mode="json")})],
        [PageLayout(page_no=1, width=100.0, height=100.0)],
    )
    assert binding is not None and archive is not None
    reloaded = load_extraction_archive(
        __import__("pathlib").Path(f"{pdf}.extraction-archive-{archive.archive_id}"),
    )
    report = verify_completeness(
        reloaded.evidence,
        [PageLayout(page_no=1, width=100.0, height=100.0)],
        [],
        archive=reloaded,
        native_census={1: {}},
        native_census_status="succeeded",
    )

    assert any(item.code == "DOCUMENT_CAPTURE_FAILED" for item in reloaded.evidence.failures)
    assert report.certification_status == CertificationStatus.NOT_CERTIFIED
    assert any(
        item.get("facet") == "metadata" and item.get("scope") == "document"
        for item in report.failed_elements
    )


def test_completeness_without_archive_is_fail_closed() -> None:
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(_page(),))

    report = verify_completeness(evidence, [PageLayout(page_no=1)], [])

    assert report.extraction_status == CompletenessStatus.PARTIAL
    assert report.projection_status == CompletenessStatus.PARTIAL
    assert any(item["invariant"] == "archive_identity" for item in report.findings)
    assert any("without an ExtractionArchive" in item["reason"] for item in report.failed_elements)


def test_unavailable_census_is_not_certified_even_when_pages_are_captured() -> None:
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(_page(),))
    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1)],
        [],
        archive=build_extraction_archive(evidence),
    )

    assert report.census_status == "unavailable"
    assert report.certification_status == CertificationStatus.UNAVAILABLE
    assert report.model_dump()["certification_status"] == "unavailable"


def test_successful_census_can_certify_complete_capture_and_projection() -> None:
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(_page(),))
    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1)],
        [],
        archive=build_extraction_archive(evidence),
        native_census={1: {}},
        native_census_status="succeeded",
    )

    assert report.extraction_status == CompletenessStatus.COMPLETE
    assert report.projection_status == CompletenessStatus.COMPLETE
    assert report.certification_status == CertificationStatus.CERTIFIED


def test_native_census_mismatch_blocks_certification() -> None:
    page = _page()
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(page,))
    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1)],
        [],
        archive=build_extraction_archive(evidence),
        native_census={1: {"text_lines": 1}},
        native_census_status="succeeded",
    )

    assert report.certification_status != CertificationStatus.CERTIFIED
    assert any(item["invariant"] == "native_census_reconciliation" for item in report.findings)
    assert any(
        item["disposition"] == "unexplained_mismatch" for item in report.census_reconciliation
    )


def test_empty_successful_native_census_has_no_comparable_categories() -> None:
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(_page(),))
    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1)],
        [],
        archive=build_extraction_archive(evidence),
        native_census={1: {}},
        native_census_status="succeeded",
    )

    assert report.certification_status == CertificationStatus.CERTIFIED
    assert report.census_reconciliation == []


def test_empty_native_census_without_page_accounting_blocks_certification() -> None:
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(_page(),))
    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1)],
        [],
        archive=build_extraction_archive(evidence),
        native_census={},
        native_census_status="succeeded",
    )

    assert report.certification_status != CertificationStatus.CERTIFIED
    assert any(item["invariant"] == "native_census_reconciliation" for item in report.findings)


def test_multi_page_census_missing_one_page_blocks_certification() -> None:
    evidence = DocumentExtraction(
        document_id="doc-1",
        page_count=2,
        pages=(_page(1), _page(2)),
    )
    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1), PageLayout(page_no=2)],
        [],
        archive=build_extraction_archive(evidence),
        native_census={1: {}},
        native_census_status="succeeded",
    )

    assert report.certification_status != CertificationStatus.CERTIFIED
    assert any(item.get("page") == 2 for item in report.failed_elements)


def test_zero_page_document_can_certify_explicit_empty_census() -> None:
    evidence = DocumentExtraction(document_id="doc-1", page_count=0, pages=())
    report = verify_completeness(
        evidence,
        [],
        [],
        archive=build_extraction_archive(evidence),
        native_census={},
        native_census_status="succeeded",
    )

    assert report.certification_status == CertificationStatus.CERTIFIED


def test_heuristic_text_recovery_is_not_certified_as_native() -> None:
    page = _page()
    span_reference = SourceReference(
        document_id="doc-1",
        page_number=1,
        element_type="span",
        native_position=(0,),
        extraction_id=page.extraction_id,
    )
    span = RawSpan(
        text="recovered",
        source_reference=span_reference,
        text_representation=TextRepresentation(
            raw_text="recovered",
            normalized_text="recovered",
            display_text="recovered",
            mapping_status="heuristic_recovery",
        ),
    )
    line = RawLine(
        spans=(span,),
        source_reference=SourceReference(
            document_id="doc-1",
            page_number=1,
            element_type="line",
            native_position=(0,),
            extraction_id=page.extraction_id,
        ),
    )
    block = RawTextBlock(
        lines=(line,),
        source_reference=SourceReference(
            document_id="doc-1",
            page_number=1,
            element_type="text_block",
            native_position=(0,),
            extraction_id=page.extraction_id,
        ),
    )
    evidence = DocumentExtraction(
        document_id="doc-1",
        page_count=1,
        pages=(page.model_copy(update={"text_blocks": (block,)}),),
    )
    node = DocumentNode(
        page=1,
        metadata={"extraction_source_references": [span_reference.stable_id]},
        content=Paragraph(),
    )
    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1)],
        [node],
        archive=build_extraction_archive(evidence),
        native_census={1: {"text_blocks": 1, "text_lines": 1, "text_spans": 1}},
        native_census_status="succeeded",
    )

    assert report.certification_status != CertificationStatus.CERTIFIED
    assert any("heuristic" in item["reason"] for item in report.unresolved_elements)


def test_required_table_and_image_item_failures_block_certification() -> None:
    page = _page()
    image_resource_reference = SourceReference(
        document_id="doc-1",
        page_number=1,
        element_type="image_resource",
        native_position=(0,),
        extraction_id=page.extraction_id,
    )
    image_occurrence_reference = SourceReference(
        document_id="doc-1",
        page_number=1,
        element_type="image_occurrence",
        native_position=(0,),
        extraction_id=page.extraction_id,
    )
    table_reference = SourceReference(
        document_id="doc-1",
        page_number=1,
        element_type="table",
        native_position=(0,),
        extraction_id=page.extraction_id,
    )
    page = page.model_copy(
        update={
            "image_resources": (
                RawImageResource(
                    metadata_json="{}",
                    source_reference=image_resource_reference,
                    extraction_failure="resource unavailable",
                ),
            ),
            "image_occurrences": (
                RawImageOccurrence(
                    metadata_json="{}",
                    source_reference=image_occurrence_reference,
                    extraction_failure="placement unavailable",
                ),
            ),
            "tables": (
                RawTable(
                    row_count=1,
                    column_count=1,
                    detection_method="test",
                    cells=(
                        RawTableCell(
                            row_index=0,
                            column_index=0,
                            status="extraction_failed",
                        ),
                    ),
                    source_reference=table_reference,
                ),
            ),
        }
    )
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(page,))
    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1)],
        [],
        archive=build_extraction_archive(evidence),
        native_census={1: {}},
        native_census_status="succeeded",
    )

    assert report.certification_status != CertificationStatus.CERTIFIED
    assert any(item.get("category") == "table_cell" for item in report.failed_elements)
    assert any(item.get("category") == "image_occurrence" for item in report.failed_elements)


def test_empty_ocr_result_is_unresolved_and_blocks_certification() -> None:
    page = _page()
    page = page.model_copy(
        update={
            "ocr_regions": (
                OcrRegionOutcome(
                    region_id="ocr-empty",
                    bbox=(1.0, 1.0, 20.0, 20.0),
                    coordinate_system=page.geometry.normalized_coordinate_system,
                    status="ocr_empty",
                    reconciliation="unresolved",
                ),
            ),
        }
    )
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(page,))
    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1)],
        [],
        archive=build_extraction_archive(evidence),
        native_census={1: {}},
        native_census_status="succeeded",
    )

    assert report.certification_status != CertificationStatus.CERTIFIED
    assert any(item.get("region_id") == "ocr-empty" for item in report.unresolved_elements)


def test_completeness_can_be_complete_with_warnings_without_projection_failure() -> None:
    page = _page()
    reference = SourceReference(
        document_id="doc-1",
        page_number=1,
        element_type="span",
        native_position=(0, 0, 0),
        extraction_id=page.extraction_id,
    )
    page = page.model_copy(
        update={
            "text_blocks": (
                RawTextBlock(
                    lines=(
                        RawLine(
                            spans=(RawSpan(text="source", source_reference=reference),),
                            source_reference=SourceReference(
                                document_id="doc-1",
                                page_number=1,
                                element_type="line",
                                native_position=(0, 0),
                                extraction_id=page.extraction_id,
                            ),
                        ),
                    ),
                    source_reference=SourceReference(
                        document_id="doc-1",
                        page_number=1,
                        element_type="text_block",
                        native_position=(0,),
                        extraction_id=page.extraction_id,
                    ),
                ),
            ),
        }
    )
    evidence = DocumentExtraction(
        document_id="doc-1",
        page_count=2,
        pages=(page, _page(2)),
    )
    archive = build_extraction_archive(evidence)
    node = DocumentNode(
        page=1,
        source={"page": 1, "element_ref": reference.stable_id},
        content=Paragraph(),
    )
    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1), PageLayout(page_no=2)],
        [node],
        archive=archive,
        native_census={1: {"text_lines": 1}, 2: {}},
    )

    assert report.extraction_status in {
        CompletenessStatus.COMPLETE,
        CompletenessStatus.COMPLETE_WITH_WARNINGS,
    }
    assert report.projection_status in {
        CompletenessStatus.COMPLETE,
        CompletenessStatus.COMPLETE_WITH_WARNINGS,
    }


def test_completeness_rejects_manifest_evidence_digest_mismatch() -> None:
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(_page(),))
    archive = build_extraction_archive(evidence)
    bad_archive = replace(
        archive,
        manifest=archive.manifest.model_copy(update={"evidence_sha256": "0" * 64}),
    )

    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1)],
        [],
        archive=bad_archive,
    )

    assert report.extraction_status == CompletenessStatus.PARTIAL
    assert any(item["invariant"] == "archive_identity" for item in report.findings)


def test_completeness_does_not_treat_missing_native_census_as_zero() -> None:
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(_page(),))
    archive = build_extraction_archive(evidence)

    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1)],
        [],
        archive=archive,
        native_census=None,
    )

    assert report.extraction_status == CompletenessStatus.PARTIAL
    assert any(item["invariant"] == "native_census_availability" for item in report.findings)


def test_completeness_rejects_missing_archive_asset() -> None:
    page = _page()
    image_reference = SourceReference(
        document_id="doc-1",
        page_number=1,
        element_type="image_resource",
        native_position=(7,),
        extraction_id=page.extraction_id,
    )
    page = page.model_copy(
        update={
            "image_resources": (
                RawImageResource(
                    image_format="png",
                    image_bytes_base64=base64.b64encode(b"image").decode("ascii"),
                    metadata_json="{}",
                    source_reference=image_reference,
                ),
            ),
        }
    )
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(page,))
    archive = build_extraction_archive(evidence)

    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1)],
        [],
        archive=archive,
        archive_assets=[],
    )

    assert report.extraction_status == CompletenessStatus.PARTIAL
    assert report.asset_integrity["missing"] == 1
    assert any(item["invariant"] == "asset_integrity" for item in report.findings)


def test_completeness_rejects_corrupt_archive_asset() -> None:
    page = _page()
    image_reference = SourceReference(
        document_id="doc-1",
        page_number=1,
        element_type="image_resource",
        native_position=(8,),
        extraction_id=page.extraction_id,
    )
    page = page.model_copy(
        update={
            "image_resources": (
                RawImageResource(
                    image_format="png",
                    image_bytes_base64=base64.b64encode(b"image").decode("ascii"),
                    metadata_json="{}",
                    source_reference=image_reference,
                ),
            ),
        }
    )
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(page,))
    archive = build_extraction_archive(evidence)
    corrupt_assets = [replace(archive.assets[0], payload=b"corrupt")]

    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1)],
        [],
        archive=archive,
        archive_assets=corrupt_assets,
    )

    assert report.extraction_status == CompletenessStatus.PARTIAL
    assert report.asset_integrity["failed"] == 1
    assert any(item["invariant"] == "asset_integrity" for item in report.findings)


def test_completeness_rejects_duplicate_archive_asset_records() -> None:
    page = _page()
    image_reference = SourceReference(
        document_id="doc-1",
        page_number=1,
        element_type="image_resource",
        native_position=(9,),
        extraction_id=page.extraction_id,
    )
    page = page.model_copy(
        update={
            "image_resources": (
                RawImageResource(
                    image_format="png",
                    image_bytes_base64=base64.b64encode(b"image").decode("ascii"),
                    metadata_json="{}",
                    source_reference=image_reference,
                ),
            ),
        }
    )
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(page,))
    archive = build_extraction_archive(evidence)
    duplicate_assets = [archive.assets[0], replace(archive.assets[0])]

    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1)],
        [],
        archive=archive,
        archive_assets=duplicate_assets,
    )

    assert report.extraction_status == CompletenessStatus.PARTIAL
    assert report.asset_integrity["failed"] == 1
    assert any("duplicate asset record" in item["reason"] for item in report.failed_elements)


def test_completeness_rejects_conflicting_archive_asset_records() -> None:
    page = _page()
    image_reference = SourceReference(
        document_id="doc-1",
        page_number=1,
        element_type="image_resource",
        native_position=(10,),
        extraction_id=page.extraction_id,
    )
    page = page.model_copy(
        update={
            "image_resources": (
                RawImageResource(
                    image_format="png",
                    image_bytes_base64=base64.b64encode(b"image").decode("ascii"),
                    metadata_json="{}",
                    source_reference=image_reference,
                ),
            ),
        }
    )
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(page,))
    archive = build_extraction_archive(evidence)
    conflicting_assets = [
        archive.assets[0],
        replace(archive.assets[0], payload=b"different-payload"),
    ]

    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1)],
        [],
        archive=archive,
        archive_assets=conflicting_assets,
    )

    assert report.extraction_status == CompletenessStatus.PARTIAL
    assert report.asset_integrity["failed"] >= 2
    assert any("duplicate asset record" in item["reason"] for item in report.failed_elements)


def test_completeness_accounts_capture_and_ocr_failures() -> None:
    page = _page().model_copy(
        update={
            "failures": (
                ExtractionFailure(
                    code="capture_failed",
                    stage="native_capture",
                    message="capture failed",
                    page_number=1,
                ),
                ExtractionFailure(
                    code="normalization_failed",
                    stage="normalization",
                    message="normalization failed",
                    page_number=1,
                ),
            ),
            "ocr_regions": (
                OcrRegionOutcome(
                    region_id="ocr-1",
                    bbox=(0.0, 0.0, 10.0, 10.0),
                    coordinate_system=CoordinateSystem(
                        name="test",
                        origin="top-left",
                        axis_y="down",
                        unit="point",
                    ),
                    status="ocr_failed",
                    reconciliation="unresolved",
                    detail="provider failed",
                ),
            ),
        }
    )
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(page,))

    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1)],
        [],
        archive=build_extraction_archive(evidence),
    )

    assert report.extraction_status == CompletenessStatus.PARTIAL
    assert report.ocr_coverage["failed"] == 1
    assert any(item.get("code") == "capture_failed" for item in report.failed_elements)
    assert any(item.get("code") == "normalization_failed" for item in report.failed_elements)


def test_unresolved_ocr_coverage_survives_archive_reload_and_certification() -> None:
    from tempfile import TemporaryDirectory

    from learning_platform.pipeline.document.extraction import load_extraction_archive

    page = _page().model_copy(
        update={
            "ocr_regions": (
                OcrRegionOutcome(
                    region_id="ocr-partial",
                    bbox=(0.0, 0.0, 10.0, 10.0),
                    coordinate_system=CoordinateSystem(
                        name="test",
                        origin="top-left",
                        axis_y="down",
                        unit="point",
                    ),
                    status="unresolved",
                    reconciliation="unresolved",
                    source_image_reference="image-1",
                    native_coverage_area=100.0,
                    native_coverage_ratio=1.0,
                    detail="partial native coverage; OCR contract unavailable",
                ),
            ),
        }
    )
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(page,))
    archive = build_extraction_archive(evidence)

    with TemporaryDirectory() as directory:
        path = __import__("pathlib").Path(directory) / "archive"
        archive.write(path)
        reloaded = load_extraction_archive(path)

    report = verify_completeness(
        reloaded.evidence,
        [PageLayout(page_no=1)],
        [],
        archive=reloaded,
    )

    assert reloaded.evidence.pages[0].ocr_regions[0].reconciliation == "unresolved"
    assert reloaded.evidence.pages[0].ocr_regions[0].native_coverage_ratio == 1.0
    assert any(item["region_id"] == "ocr-partial" for item in report.unresolved_elements)
    assert report.certification_status != "certified"


def test_ambiguous_table_topology_remains_unresolved_in_completeness() -> None:
    from learning_platform.pipeline.document.models import Block, BlockKind, Column

    page = _page()
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(page,))
    layout = PageLayout(
        page_no=1,
        width=100.0,
        height=100.0,
        columns=[
            Column(
                blocks=[
                    Block(
                        kind=BlockKind.TABLE,
                        bbox=(10.0, 10.0, 90.0, 50.0),
                        table_topology={
                            "status": "unresolved",
                            "outcome": "unresolved",
                            "observation_status": "ambiguous_native_match",
                            "findings": [
                                {
                                    "code": "ambiguous-native-table-match",
                                    "message": "equal native candidates",
                                    "unresolved": True,
                                }
                            ],
                        },
                    )
                ]
            )
        ],
    )

    report = verify_completeness(
        evidence,
        [layout],
        [],
        archive=build_extraction_archive(evidence),
    )

    assert any(item.get("invariant") == "table_topology_validation" for item in report.findings)
    assert any(item.get("table") == "page/1/table/0" for item in report.unresolved_elements)
    assert report.certification_status != CertificationStatus.CERTIFIED


def test_unresolved_ocr_propagates_through_archive_binding_and_canonical_metadata(
    tmp_path,
) -> None:
    from types import SimpleNamespace
    from uuid import UUID

    import pymupdf as fitz

    from learning_platform.pipeline.document.structure import _archive_binding

    pdf = tmp_path / "unresolved-ocr.pdf"
    document = fitz.open()
    document.new_page(width=100, height=100)
    document.save(pdf)
    document.close()

    page = _page().model_copy(
        update={
            "ocr_regions": (
                OcrRegionOutcome(
                    region_id="ocr-binding",
                    bbox=(10.0, 10.0, 90.0, 90.0),
                    coordinate_system=CoordinateSystem(
                        name="test",
                        origin="top-left",
                        axis_y="down",
                        unit="point",
                    ),
                    status="unresolved",
                    reconciliation="unresolved",
                    source_image_reference="image-binding",
                    detail="native coverage is incomplete",
                ),
            ),
        }
    )
    rows = [
        SimpleNamespace(
            page_no=1,
            nodes_json={"extraction": page.model_dump(mode="json")},
        )
    ]

    binding, archive = _archive_binding(
        str(pdf),
        UUID("00000000-0000-0000-0000-000000000001"),
        rows,
        [PageLayout(page_no=1, width=100.0, height=100.0)],
    )

    assert binding is not None
    assert archive is not None
    assert binding.certification_status != "certified"
    assert binding.completeness.certification_status == "unavailable"
    assert archive.evidence.pages[0].ocr_regions[0].region_id == "ocr-binding"


def test_ocr_reconciliation_statuses_remain_disjoint_through_archive_reload() -> None:
    statuses = (
        ("native_text_available", "native_only"),
        ("ocr_completed", "ocr_only"),
        ("ocr_completed", "both_preserved"),
        ("ocr_completed", "duplicate_suppressed"),
        ("unresolved", "unresolved"),
    )
    outcomes = tuple(
        OcrRegionOutcome(
            region_id=f"ocr-status-{index}",
            bbox=(float(index), 0.0, float(index + 1), 1.0),
            coordinate_system=CoordinateSystem(
                name="test",
                origin="top-left",
                axis_y="down",
                unit="point",
            ),
            status=status,
            reconciliation=reconciliation,
            source_image_reference=f"image-{index}",
        )
        for index, (status, reconciliation) in enumerate(statuses)
    )
    page = _page().model_copy(update={"ocr_regions": outcomes})
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(page,))
    archive = build_extraction_archive(evidence)
    reloaded = archive.evidence.pages[0].ocr_regions

    assert {item.reconciliation for item in reloaded} == {
        "native_only",
        "ocr_only",
        "both_preserved",
        "duplicate_suppressed",
        "unresolved",
    }
    assert len({item.region_id for item in reloaded}) == len(statuses)


def test_completeness_accounts_failed_extraction_coverage() -> None:
    page = _page().model_copy(
        update={
            "coverage": (
                ExtractionCoverage(
                    facet="text",
                    status="failed",
                    detail="native text capture failed",
                ),
            ),
        }
    )
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(page,))

    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1)],
        [],
        archive=build_extraction_archive(evidence),
    )

    assert report.extraction_status == CompletenessStatus.PARTIAL
    assert any(item.get("facet") == "text" for item in report.failed_elements)
    assert any(
        row["category"] == "text" and row["outcome"] == "failed" for row in report.accounting
    )


def test_archive_binding_rehydrates_serialized_page_evidence() -> None:
    from types import SimpleNamespace
    from uuid import uuid4

    from learning_platform.pipeline.document.structure import _archive_binding

    page = _page()
    row = SimpleNamespace(
        page_no=1,
        nodes_json={"extraction": page.model_dump(mode="json")},
    )

    binding, archive = _archive_binding(
        "/nonexistent/source.pdf",
        uuid4(),
        [row],
        [PageLayout(page_no=1)],
    )

    assert binding is not None
    assert binding.page_count == 1
    assert binding.page_geometries[0].status == "captured"
    assert archive is not None
    assert archive.evidence.pages[0].page_number == 1


def test_archive_binding_fallback_persists_document_facet_failures() -> None:
    from types import SimpleNamespace
    from uuid import uuid4

    from learning_platform.pipeline.document.extraction.models import DOCUMENT_FACETS
    from learning_platform.pipeline.document.structure import _archive_binding

    page = _page()
    row = SimpleNamespace(
        page_no=1,
        nodes_json={"extraction": page.model_dump(mode="json")},
    )

    binding, archive = _archive_binding(
        "/nonexistent/source.pdf",
        uuid4(),
        [row],
        [PageLayout(page_no=1)],
    )

    assert binding is not None
    assert archive is not None
    coverage = {item.facet: item for item in archive.evidence.coverage}
    assert set(DOCUMENT_FACETS) <= set(coverage)
    assert all(coverage[facet].status.value == "failed" for facet in DOCUMENT_FACETS)
    assert [failure.code for failure in archive.evidence.failures] == ["DOCUMENT_CAPTURE_FAILED"]


def test_archive_binding_persists_source_backed_archive(tmp_path) -> None:
    from types import SimpleNamespace
    from uuid import uuid4

    from learning_platform.pipeline.document.structure import _archive_binding

    source_path = tmp_path / "source.pdf"
    source_path.write_bytes(b"source bytes")
    page = _page()
    row = SimpleNamespace(
        page_no=1,
        nodes_json={"extraction": page.model_dump(mode="json")},
    )

    binding, archive = _archive_binding(
        str(source_path),
        uuid4(),
        [row],
        [PageLayout(page_no=1)],
    )

    assert binding is not None
    assert archive is not None
    assert binding.archive_id == archive.archive_id
    assert source_path.with_name(
        f"{source_path.name}.extraction-archive-{archive.archive_id}"
    ).is_dir()


def test_archive_binding_persists_effective_configuration_identity(tmp_path) -> None:
    from types import SimpleNamespace
    from uuid import uuid4

    from learning_platform.pipeline.document.extraction import ExtractionLimits
    from learning_platform.pipeline.document.structure import _archive_binding

    source_path = tmp_path / "effective-config.pdf"
    source_path.write_bytes(b"source bytes")
    page = _page()
    row = SimpleNamespace(
        page_no=1,
        nodes_json={"extraction": page.model_dump(mode="json")},
    )
    _binding, archive = _archive_binding(
        str(source_path),
        uuid4(),
        [row],
        [PageLayout(page_no=1)],
        ExtractionLimits(max_text_characters=10, max_ocr_pixels=20),
    )

    assert archive is not None
    configuration = archive.manifest.extraction_configuration
    assert configuration["configured_limits"]["max_text_characters"] == 10
    assert configuration["configured_limits"]["max_ocr_pixels"] == 20
    assert configuration["effective_table_limits"]["max_candidates"] == 256
    assert "runtime" in configuration
    assert "/" not in str(configuration)


def test_completeness_accounts_unresolved_transformation_reference() -> None:
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(_page(),))
    node = DocumentNode(
        page=1,
        metadata={"extraction_transformation_ids": ["missing-transformation"]},
        content=Paragraph(),
    )

    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1)],
        [node],
        archive=build_extraction_archive(evidence),
    )

    assert report.provenance_coverage["unresolved_nodes"] == 1
    assert any(
        row["category"] == "transformation" and row["outcome"] == "unresolved"
        for row in report.accounting
    )


def test_completeness_propagates_canonical_validation_failure() -> None:
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(_page(),))

    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1)],
        [],
        archive=build_extraction_archive(evidence),
        node_validation_failures=[
            {
                "code": "NODE_VALIDATION_FAILED",
                "page": 1,
                "node_id": "node-1",
                "error": "invalid canonical node",
            }
        ],
    )

    assert report.extraction_status == CompletenessStatus.PARTIAL
    assert any(item["invariant"] == "canonical_consistency" for item in report.findings)
    assert any(
        row["category"] == "node" and row["outcome"] == "failed" for row in report.accounting
    )


def test_completeness_accounts_unresolved_topology_dispositions() -> None:
    from learning_platform.pipeline.document.models import Block, BlockKind, Column

    layout = PageLayout(
        page_no=1,
        columns=[
            Column(
                x0=0.0,
                x1=100.0,
                blocks=[
                    Block(
                        kind=BlockKind.TABLE,
                        table_topology={
                            "coordinate_dispositions": [(0, 0, "unresolved")],
                            "physical_dispositions": [(0, 0, "unresolved")],
                        },
                    )
                ],
            )
        ],
    )
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(_page(),))

    report = verify_completeness(
        evidence,
        [layout],
        [],
        archive=build_extraction_archive(evidence),
    )

    assert report.extraction_status == CompletenessStatus.PARTIAL
    assert any(item["invariant"] == "table_coordinate_conservation" for item in report.findings)
    assert any(item["invariant"] == "table_physical_conservation" for item in report.findings)


def test_completeness_accounts_invalid_topology_without_dispositions() -> None:
    from learning_platform.pipeline.document.models import Block, BlockKind, Column

    layout = PageLayout(
        page_no=1,
        columns=[
            Column(
                x0=0.0,
                x1=100.0,
                blocks=[
                    Block(
                        kind=BlockKind.TABLE,
                        table_topology={
                            "status": "unresolved",
                            "findings": [{"code": "ambiguous_native_match"}],
                        },
                    )
                ],
            )
        ],
    )
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(_page(),))

    report = verify_completeness(
        evidence,
        [layout],
        [],
        archive=build_extraction_archive(evidence),
    )

    assert report.extraction_status == CompletenessStatus.PARTIAL
    assert any(item["invariant"] == "table_topology_validation" for item in report.findings)
    assert any(
        row["category"] == "table_topology" and row["outcome"] == "unresolved"
        for row in report.accounting
    )


def test_completeness_preserves_one_to_many_and_many_to_one_mappings() -> None:
    page = _page()
    first = SourceReference(
        document_id="doc-1",
        page_number=1,
        element_type="word",
        native_position=(0,),
        extraction_id=page.extraction_id,
    )
    second = SourceReference(
        document_id="doc-1",
        page_number=1,
        element_type="word",
        native_position=(1,),
        extraction_id=page.extraction_id,
    )
    page = page.model_copy(
        update={
            "words": (
                RawWord(text="one", source_reference=first),
                RawWord(text="two", source_reference=second),
            ),
        }
    )
    archive = build_extraction_archive(
        DocumentExtraction(document_id="doc-1", page_count=1, pages=(page,))
    )
    shared = DocumentNode(
        page=1,
        source={"page": 1, "element_ref": first.stable_id},
        metadata={"extraction_source_references": [second.stable_id]},
        content=Paragraph(),
    )
    split = [
        DocumentNode(
            page=1,
            source={"page": 1, "element_ref": first.stable_id},
            content=Paragraph(),
        ),
        DocumentNode(
            page=1,
            source={"page": 1, "element_ref": first.stable_id},
            content=Paragraph(),
        ),
    ]

    report = verify_completeness(
        DocumentExtraction(document_id="doc-1", page_count=1, pages=(page,)),
        [PageLayout(page_no=1)],
        [shared, *split],
        archive=archive,
    )

    node_rows = [row for row in report.accounting if row["category"] == "node"]
    assert len(node_rows) == 3
    assert all(row["outcome"] == "represented" for row in node_rows)


def test_completeness_rejects_source_reference_on_wrong_page() -> None:
    page = _page()
    reference = SourceReference(
        document_id="doc-1",
        page_number=1,
        element_type="span",
        native_position=(0, 0, 0),
        extraction_id=page.extraction_id,
    )
    page = page.model_copy(
        update={
            "text_blocks": (
                RawTextBlock(
                    lines=(
                        RawLine(
                            spans=(RawSpan(text="source", source_reference=reference),),
                            source_reference=SourceReference(
                                document_id="doc-1",
                                page_number=1,
                                element_type="line",
                                native_position=(0, 0),
                                extraction_id=page.extraction_id,
                            ),
                        ),
                    ),
                    source_reference=SourceReference(
                        document_id="doc-1",
                        page_number=1,
                        element_type="text_block",
                        native_position=(0,),
                        extraction_id=page.extraction_id,
                    ),
                ),
            ),
        }
    )
    evidence = DocumentExtraction(
        document_id="doc-1",
        page_count=2,
        pages=(page, _page(2)),
    )
    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1), PageLayout(page_no=2)],
        [
            DocumentNode(
                page=2,
                source={"page": 2, "element_ref": reference.stable_id},
                content=Paragraph(),
            )
        ],
        archive=build_extraction_archive(evidence),
    )

    assert any("another page" in item["reason"] for item in report.unresolved_elements)


def test_invalid_emitted_node_is_preserved_as_validation_failure() -> None:
    from learning_platform.pipeline.document.structure import build_pages_and_units

    invalid = {
        "id": "node-1",
        "page": 3,
        "content": {"type": "not-a-real-content-type"},
        "source": {"element_ref": "doc-1/page/3/span/0@page-3"},
    }
    failures: list[dict] = []
    assert build_pages_and_units([invalid], failures) is None
    assert failures[0]["code"] == "NODE_VALIDATION_FAILED"
    assert failures[0]["page"] == 3
    assert failures[0]["record"] == invalid


def test_nonexistent_reference_is_not_traceability() -> None:
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(_page(),))
    node = DocumentNode(
        page=1,
        source={"page": 1, "element_ref": "doc-1/page/1/span/0@missing"},
        content=Paragraph(),
    )

    report = verify_completeness(evidence, [PageLayout(page_no=1)], [node])

    assert report.provenance_coverage["unresolved_nodes"] == 1
    assert any(row["outcome"] == "unresolved" for row in report.accounting)


def test_wrong_extraction_reference_is_not_traceability() -> None:
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(_page(),))
    node = DocumentNode(
        page=1,
        source={"page": 1, "element_ref": "doc-1/page/1/span/0@other-extraction"},
        content=Paragraph(),
    )

    report = verify_completeness(evidence, [PageLayout(page_no=1)], [node])

    assert any(
        "not present in archived evidence" in item["reason"] for item in report.unresolved_elements
    )


def test_unknown_source_reference_type_is_not_traceability() -> None:
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(_page(),))
    node = DocumentNode(
        page=1,
        source={"page": 1, "element_ref": "doc-1/page/1/unknown_type/0@page-1"},
        content=Paragraph(),
    )

    report = verify_completeness(evidence, [PageLayout(page_no=1)], [node])

    assert any(
        "not present in archived evidence" in item["reason"] for item in report.unresolved_elements
    )


def test_wrong_document_reference_is_rejected() -> None:
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(_page(),))
    node = DocumentNode(
        page=1,
        source={"page": 1, "element_ref": "other/page/1/span/0@page-1"},
        content=Paragraph(),
    )

    report = verify_completeness(evidence, [PageLayout(page_no=1)], [node])

    assert any("another document" in item["reason"] for item in report.unresolved_elements)


def test_unsupported_coverage_is_accounted_without_being_a_failure() -> None:
    page = _page().model_copy(
        update={
            "coverage": (ExtractionCoverage(facet="widgets", status="unsupported"),),
        }
    )
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(page,))

    report = verify_completeness(evidence, [PageLayout(page_no=1)], [])

    assert any(row["outcome"] == "unsupported" for row in report.accounting)
    assert not any(item.get("facet") == "widgets" for item in report.failed_elements)


def test_extraction_failure_codes_are_classified() -> None:
    from learning_platform.pipeline.errors import PipelineErrorCode, classify_error

    assert classify_error("encrypted PDF") == PipelineErrorCode.SOURCE_ENCRYPTED
    assert classify_error("malformed PDF") == PipelineErrorCode.PARSER_MALFORMED_PDF
    assert PipelineErrorCode.NODE_VALIDATION_FAILED.value == "NODE_VALIDATION_FAILED"
    assert PipelineErrorCode.RESOURCE_LIMIT_EXCEEDED.value == "RESOURCE_LIMIT_EXCEEDED"


def test_canonical_table_cell_math_is_included_in_completeness_accounting() -> None:
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(_page(),))
    result = {
        "status": "reconstructed",
        "tokens": [{"token_index": 0, "text": "x"}],
        "token_dispositions": [{
            "token_index": 0,
            "disposition": "represented",
            "reason": "parser_node_ownership",
        }],
        "token_ownership": [{
            "token_index": 0,
            "owner_node_paths": ["root/children/0"],
        }],
        "accounting": {"partition_valid": True},
    }
    node = DocumentNode(
        page=1,
        content=TableBlock(rows=[TableRow(cells=[
            CanTableCell(metadata={"math_reconstruction": [result]})
        ])]),
    )

    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1)],
        [node],
        archive=build_extraction_archive(evidence),
    )

    math_rows = [
        row for row in report.accounting
        if row["category"] == "equation_token"
        and "/table/" in str(row["source_id"])
    ]
    assert len(math_rows) == 1
    assert math_rows[0]["outcome"] == "represented"
    assert "root/children/0" in result["token_ownership"][0]["owner_node_paths"]


def test_canonical_table_math_without_parser_owner_fails_completeness() -> None:
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(_page(),))
    result = {
        "status": "reconstructed",
        "tokens": [{"token_index": 0, "text": "x"}],
        "token_dispositions": [{
            "token_index": 0,
            "disposition": "represented",
            "reason": "parser_node_ownership",
        }],
        "token_ownership": [{
            "token_index": 0,
            "owner_node_paths": [],
        }],
        "accounting": {"partition_valid": True},
    }
    node = DocumentNode(
        page=1,
        content=TableBlock(rows=[TableRow(cells=[
            CanTableCell(metadata={"math_reconstruction": [result]})
        ])]),
    )

    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1)],
        [node],
        archive=build_extraction_archive(evidence),
    )

    assert any(
        item.get("reason") == "represented_token_does_not_have_exactly_one_parser_node_owner"
        for item in report.unresolved_elements
    )
    assert any(
        item.get("invariant") == "equation_token_conservation"
        for item in report.findings
    )
