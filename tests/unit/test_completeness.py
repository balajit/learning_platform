"""Independent extraction completeness reconciliation tests."""

from __future__ import annotations

import base64
from dataclasses import replace

from learning_platform.models.document import DocumentNode, Paragraph
from learning_platform.pipeline.document.completeness import (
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
    RawImageResource,
    RawLine,
    RawSpan,
    RawTextBlock,
    SourceReference,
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


def test_completeness_without_archive_is_fail_closed() -> None:
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(_page(),))

    report = verify_completeness(evidence, [PageLayout(page_no=1)], [])

    assert report.extraction_status == CompletenessStatus.PARTIAL
    assert report.projection_status == CompletenessStatus.PARTIAL
    assert any(item["invariant"] == "archive_identity" for item in report.findings)
    assert any("without an ExtractionArchive" in item["reason"] for item in report.failed_elements)


def test_completeness_can_be_complete_with_warnings_without_projection_failure() -> None:
    page = _page()
    reference = SourceReference(
        document_id="doc-1",
        page_number=1,
        element_type="span",
        native_position=(0, 0, 0),
        extraction_id=page.extraction_id,
    )
    page = page.model_copy(update={
        "text_blocks": (RawTextBlock(
            lines=(RawLine(
                spans=(RawSpan(text="source", source_reference=reference),),
                source_reference=SourceReference(
                    document_id="doc-1", page_number=1, element_type="line",
                    native_position=(0, 0), extraction_id=page.extraction_id,
                ),
            ),),
            source_reference=SourceReference(
                document_id="doc-1", page_number=1, element_type="text_block",
                native_position=(0,), extraction_id=page.extraction_id,
            ),
        ),),
    })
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
        native_census={1: {"text_lines": 0}},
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


def test_completeness_rejects_missing_archive_asset() -> None:
    page = _page()
    image_reference = SourceReference(
        document_id="doc-1",
        page_number=1,
        element_type="image_resource",
        native_position=(7,),
        extraction_id=page.extraction_id,
    )
    page = page.model_copy(update={
        "image_resources": (RawImageResource(
            image_format="png",
            image_bytes_base64=base64.b64encode(b"image").decode("ascii"),
            metadata_json="{}",
            source_reference=image_reference,
        ),),
    })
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
    page = page.model_copy(update={
        "image_resources": (RawImageResource(
            image_format="png",
            image_bytes_base64=base64.b64encode(b"image").decode("ascii"),
            metadata_json="{}",
            source_reference=image_reference,
        ),),
    })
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
    page = page.model_copy(update={
        "image_resources": (RawImageResource(
            image_format="png",
            image_bytes_base64=base64.b64encode(b"image").decode("ascii"),
            metadata_json="{}",
            source_reference=image_reference,
        ),),
    })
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
    page = page.model_copy(update={
        "image_resources": (RawImageResource(
            image_format="png",
            image_bytes_base64=base64.b64encode(b"image").decode("ascii"),
            metadata_json="{}",
            source_reference=image_reference,
        ),),
    })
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
    page = _page().model_copy(update={
        "failures": (ExtractionFailure(
            code="capture_failed",
            stage="native_capture",
            message="capture failed",
            page_number=1,
        ),),
        "ocr_regions": (OcrRegionOutcome(
            region_id="ocr-1",
            bbox=(0.0, 0.0, 10.0, 10.0),
            coordinate_system=CoordinateSystem(
                name="test", origin="top-left", axis_y="down", unit="point",
            ),
            status="ocr_failed",
            reconciliation="unresolved",
            detail="provider failed",
        ),),
    })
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


def test_completeness_accounts_failed_extraction_coverage() -> None:
    page = _page().model_copy(update={
        "coverage": (ExtractionCoverage(
            facet="text",
            status="failed",
            detail="native text capture failed",
        ),),
    })
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(page,))

    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1)],
        [],
        archive=build_extraction_archive(evidence),
    )

    assert report.extraction_status == CompletenessStatus.PARTIAL
    assert any(item.get("facet") == "text" for item in report.failed_elements)
    assert any(row["category"] == "text" and row["outcome"] == "failed"
               for row in report.accounting)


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
        row["category"] == "transformation"
        and row["outcome"] == "unresolved"
        for row in report.accounting
    )


def test_completeness_propagates_canonical_validation_failure() -> None:
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(_page(),))

    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1)],
        [],
        archive=build_extraction_archive(evidence),
        node_validation_failures=[{
            "code": "NODE_VALIDATION_FAILED",
            "page": 1,
            "node_id": "node-1",
            "error": "invalid canonical node",
        }],
    )

    assert report.extraction_status == CompletenessStatus.PARTIAL
    assert any(item["invariant"] == "canonical_consistency" for item in report.findings)
    assert any(row["category"] == "node" and row["outcome"] == "failed"
               for row in report.accounting)


def test_completeness_rejects_source_reference_on_wrong_page() -> None:
    page = _page()
    reference = SourceReference(
        document_id="doc-1",
        page_number=1,
        element_type="span",
        native_position=(0, 0, 0),
        extraction_id=page.extraction_id,
    )
    page = page.model_copy(update={
        "text_blocks": (RawTextBlock(
            lines=(RawLine(
                spans=(RawSpan(text="source", source_reference=reference),),
                source_reference=SourceReference(
                    document_id="doc-1", page_number=1, element_type="line",
                    native_position=(0, 0), extraction_id=page.extraction_id,
                ),
            ),),
            source_reference=SourceReference(
                document_id="doc-1", page_number=1, element_type="text_block",
                native_position=(0,), extraction_id=page.extraction_id,
            ),
        ),),
    })
    evidence = DocumentExtraction(
        document_id="doc-1",
        page_count=2,
        pages=(page, _page(2)),
    )
    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1), PageLayout(page_no=2)],
        [DocumentNode(
            page=2,
            source={"page": 2, "element_ref": reference.stable_id},
            content=Paragraph(),
        )],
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

    assert any("not present in archived evidence" in item["reason"]
               for item in report.unresolved_elements)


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
    page = _page().model_copy(update={
        "coverage": (ExtractionCoverage(facet="widgets", status="unsupported"),),
    })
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
