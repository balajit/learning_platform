"""Independent extraction completeness reconciliation tests."""

from __future__ import annotations

from learning_platform.models.document import DocumentNode, Paragraph
from learning_platform.pipeline.document.completeness import (
    CompletenessStatus,
    verify_completeness,
)
from learning_platform.pipeline.document.extraction import (
    CoordinateSystem,
    DocumentExtraction,
    PageExtraction,
    PageGeometry,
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


def test_completeness_can_be_complete_with_warnings_without_projection_failure() -> None:
    evidence = DocumentExtraction(document_id="doc-1", page_count=1, pages=(_page(),))
    node = DocumentNode(
        page=1,
        source={"page": 1, "element_ref": "doc-1/page/1/span/0@page-1"},
        content=Paragraph(),
    )
    report = verify_completeness(
        evidence,
        [PageLayout(page_no=1)],
        [node],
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


def test_extraction_failure_codes_are_classified() -> None:
    from learning_platform.pipeline.errors import PipelineErrorCode, classify_error

    assert classify_error("encrypted PDF") == PipelineErrorCode.SOURCE_ENCRYPTED
    assert classify_error("malformed PDF") == PipelineErrorCode.PARSER_MALFORMED_PDF
    assert PipelineErrorCode.NODE_VALIDATION_FAILED.value == "NODE_VALIDATION_FAILED"
    assert PipelineErrorCode.RESOURCE_LIMIT_EXCEEDED.value == "RESOURCE_LIMIT_EXCEEDED"
