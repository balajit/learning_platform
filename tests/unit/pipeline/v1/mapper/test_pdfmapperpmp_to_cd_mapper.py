"""Independent contract tests for the capture-observation canonical mapper."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from learning_platform.models.v1.document import (
    CanonicalDocument,
    ElementType,
    NativeObjectRecord,
    PageGeometry,
    SpatialBounds,
    TextSegmentPayload,
)
from learning_platform.pipeline.v1.mapper import (
    CanonicalDocumentMould,
    CaptureObservationDocument,
    CapturedPage,
    CapturedTextBlock,
    CapturedTextSpan,
    PdfMapperPmpToCdMapper,
    map_capture_observations,
)


def _address(kind: str, page: int | None, *position: int):
    from learning_platform.models.v1.document import SourceAddress

    stable_position = ".".join(str(item) for item in position)
    stable_page = str(page) if page is not None else "document"
    return SourceAddress(
        provider="pymupdf",
        document_id="doc-123",
        page_number=page,
        element_type=kind,
        native_position=position,
        stable_id=f"pymupdf:doc-123:{stable_page}:{kind}:{stable_position}",
    )


def _capture(*, include_native: bool = True) -> CaptureObservationDocument:
    page_number = 1
    spans = [
        CapturedTextSpan(
            source_address=_address("text_span", page_number, 0, 0, 0),
            text="Newton's second law",
            bounds=(40.0, 50.0, 170.0, 66.0),
            style={"font": "Helvetica", "size": 12.0, "bold": False},
        ),
        CapturedTextSpan(
            source_address=_address("text_span", page_number, 0, 1, 0),
            text="F = ma",
            bounds=(40.0, 70.0, 90.0, 86.0),
            style={"font": "Helvetica", "size": 12.0},
        ),
    ]
    block = CapturedTextBlock(
        source_address=_address("text_block", page_number, 0),
        bounds=(38.0, 48.0, 175.0, 88.0),
        spans=spans,
        line_geometry=[
            {"line_index": 0, "bounds": [40.0, 50.0, 170.0, 66.0]},
            {"line_index": 1, "bounds": [40.0, 70.0, 90.0, 86.0]},
        ],
    )
    native_objects = []
    if include_native:
        native_objects.append(NativeObjectRecord(
            kind="paint_operation",
            page_number=page_number,
            source_address=_address("paint_operation", page_number, 0),
            bounds=SpatialBounds(x0=35, y0=45, x1=180, y1=90),
            payload={"paint_index": 0, "object_type": "fill-path"},
        ))
    return CaptureObservationDocument(
        document_id="doc-123",
        source="fixture.pdf",
        source_sha256="a" * 64,
        archive_id="archive-123",
        metadata={"title": "Physics notes", "author": "Test", "keywords": "physics, mechanics"},
        expected_page_count=1,
        pages=[
            CapturedPage(
                page_number=page_number,
                geometry=PageGeometry(width=420, height=595),
                source_address=_address("page", page_number),
                source_elements=[
                    block.source_address,
                    *(span.source_address for span in spans),
                    *(item.source_address for item in native_objects),
                    _address("drawing", page_number, 0),
                ],
                text_blocks=[block],
                native_objects=native_objects,
            )
        ],
    )


def test_page_source_inventory_must_include_typed_mapper_observations() -> None:
    page = _capture().pages[0]
    data = page.model_dump()
    data["source_elements"] = [_address("drawing", 1, 0)]

    with pytest.raises(ValidationError, match="must include every typed mapper observation"):
        CapturedPage.model_validate(data)


def test_mapper_is_independently_callable_without_pdf_or_pipeline_runtime() -> None:
    result = map_capture_observations(_capture())

    assert isinstance(result.document, CanonicalDocument)
    assert result.document.document_id == "doc-123"
    assert result.document.metadata.title == "Physics notes"
    assert result.document.metadata.keywords == ["physics", "mechanics"]
    assert result.document.pages[0].geometry.width == 420
    page_inventory = result.document.page_element_inventory[0]
    assert page_inventory.page_number == 1
    assert len(page_inventory.elements) == 5
    inventory_by_id = {item.source_id: item for item in page_inventory.elements}
    assert inventory_by_id[_address("text_block", 1, 0).stable_id].type == "text_block"
    assert inventory_by_id[_address("drawing", 1, 0).stable_id].status == "pending"
    assert all(
        item.status == "consumed"
        for source_id, item in inventory_by_id.items()
        if source_id != _address("drawing", 1, 0).stable_id
    )
    assert all(
        source.stable_id in inventory_by_id
        for node in result.document.nodes
        for source in node.source_addresses
    )
    paragraphs = [node for node in result.document.nodes if node.type is ElementType.PARAGRAPH]
    assert len(paragraphs) == 1
    assert len(paragraphs[0].child_ids) == 2
    by_id = {node.id: node for node in result.document.nodes}
    text_nodes = [by_id[item] for item in paragraphs[0].child_ids]
    assert [node.payload.text for node in text_nodes if isinstance(node.payload, TextSegmentPayload)] == [
        "Newton's second law", "F = ma"
    ]


def test_mapping_ids_and_report_are_deterministic() -> None:
    mapper = PdfMapperPmpToCdMapper()
    first = mapper.map_document(_capture())
    second = mapper.map_document(_capture())

    assert [node.id for node in first.document.nodes] == [node.id for node in second.document.nodes]
    assert first.mapping_report.model_dump(mode="json") == second.mapping_report.model_dump(mode="json")
    assert first.mapping_report.archive_id == "archive-123"
    assert len(first.mapping_report.observations) == 5
    assert all(item.disposition in {"mapped", "retained_as_native_observation"} for item in first.mapping_report.observations)


def test_mapping_report_supports_reverse_lookup_and_zero_target_observations() -> None:
    result = map_capture_observations(_capture())
    paragraph = next(node for node in result.document.nodes if node.type is ElementType.PARAGRAPH)
    child = next(node for node in result.document.nodes if node.type is ElementType.TEXT_SEGMENT)
    reverse = result.mapping_report.reverse_lookup

    assert str(paragraph.id) in reverse
    assert str(child.id) in reverse
    page_mapping = next(
        item for item in result.mapping_report.observations
        if item.source_reference_id.endswith(":page:")
    )
    assert page_mapping.disposition == "mapped"
    assert page_mapping.canonical_element_ids == ()


def test_repeated_mould_invocations_have_independent_document_objects() -> None:
    first = map_capture_observations(_capture())
    second = map_capture_observations(_capture())

    assert first.document is not second.document
    assert first.document.nodes is not second.document.nodes
    assert first.document.nodes[0] is not second.document.nodes[0]
    assert [node.id for node in first.document.nodes] == [node.id for node in second.document.nodes]


def test_mapper_rejects_missing_archive_or_source_identity() -> None:
    capture = _capture().model_copy(update={"archive_id": ""})
    with pytest.raises(ValueError, match="archive_id"):
        map_capture_observations(capture)


def test_mapper_rejects_unsupported_capture_contract_version() -> None:
    capture = _capture().model_copy(update={"contract_version": "2.0"})
    with pytest.raises(ValueError, match="unsupported capture-observation contract"):
        map_capture_observations(capture)


def test_mould_seals_a_and_creates_independent_working_b() -> None:
    mould = CanonicalDocumentMould()
    capture = _capture()
    sealed_a = mould.create_sealed_baseline(capture)
    working_b = mould.create_pipeline_document(capture)

    assert sealed_a.verify()
    a_document = sealed_a.load_document()
    assert a_document.document_id == working_b.document.document_id
    assert [node.id for node in a_document.nodes] == [node.id for node in working_b.document.nodes]
    assert a_document.page_element_inventory == working_b.document.page_element_inventory
    assert a_document.page_element_inventory[0] is not working_b.document.page_element_inventory[0]
    assert sealed_a.artifact_id
    assert a_document is not working_b.document
    assert a_document.nodes[0] is not working_b.document.nodes[0]

    before = sealed_a.sha256
    working_b.document.nodes[0].metadata["changed_in_b"] = True
    working_b.document.page_element_inventory[0].elements[0].status = "pending"
    reloaded_a = sealed_a.load_document()
    assert "changed_in_b" not in reloaded_a.nodes[0].metadata
    assert reloaded_a.page_element_inventory[0].elements[0].status == "consumed"
    assert sealed_a.sha256 == before
