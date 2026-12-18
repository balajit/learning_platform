"""Behavioral tests for the mechanical capture-to-baseline mapper."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from learning_platform.models.v1.document import (
    CanonicalDocument,
    NativeObjectRecord,
    PageGeometry,
    SourceAddress,
    SpatialBounds,
)
from learning_platform.pipeline.v1.mapper import (
    BaselineMappingResult,
    CanonicalDocumentMould,
    CapturedPage,
    CapturedTextBlock,
    CapturedTextSpan,
    CaptureObservationDocument,
    PdfMapperPmpToCdMapper,
    map_capture_observations,
)


def _address(kind: str, page: int | None, *position: int) -> SourceAddress:
    stable_position = ".".join(str(item) for item in position)
    stable_page = str(page) if page is not None else "document"
    return SourceAddress(
        provider="pymupdf", document_id="doc-123", page_number=page,
        element_type=kind, native_position=position,
        stable_id=f"pymupdf:doc-123:{stable_page}:{kind}:{stable_position}",
    )


def _capture(*, include_native: bool = True) -> CaptureObservationDocument:
    spans = [
        CapturedTextSpan(
            source_address=_address("text_span", 1, 0, 0, 0),
            text="Newton's second law", bounds=(40.0, 50.0, 170.0, 66.0),
            style={"font": "Helvetica", "size": 12.0},
        ),
        CapturedTextSpan(
            source_address=_address("text_span", 1, 0, 1, 0),
            text="F = ma", bounds=(40.0, 70.0, 90.0, 86.0),
            style={"font": "Helvetica", "size": 12.0},
        ),
    ]
    block = CapturedTextBlock(
        source_address=_address("text_block", 1, 0),
        bounds=(38.0, 48.0, 175.0, 88.0), spans=spans,
        line_geometry=[{"line_index": 0, "bounds": [40.0, 50.0, 170.0, 66.0]}],
    )
    native_objects = []
    document_metadata = NativeObjectRecord(
        kind="document_metadata",
        source_address=_address("document_metadata", None),
        payload={"title": "Physics notes", "author": "Test", "keywords": "physics, mechanics"},
    )
    source_elements = [block.source_address, *(span.source_address for span in spans), _address("drawing", 1, 0)]
    if include_native:
        native_objects.append(NativeObjectRecord(
            kind="paint_operation", page_number=1,
            source_address=_address("paint_operation", 1, 0),
            bounds=SpatialBounds(x0=35, y0=45, x1=180, y1=90),
            payload={"paint_index": 0, "object_type": "fill-path"},
        ))
        source_elements.insert(3, native_objects[0].source_address)
    return CaptureObservationDocument(
        document_id="doc-123", source="fixture.pdf", source_sha256="a" * 64,
        archive_id="archive-123", manifest_id="manifest-123", source_size=100,
        metadata={"title": "Physics notes", "author": "Test", "keywords": "physics, mechanics"},
        expected_page_count=1,
        document_native_objects=[document_metadata],
        pages=[CapturedPage(
            page_number=1, geometry=PageGeometry(width=420, height=595),
            source_address=_address("page", 1), source_elements=source_elements,
            text_blocks=[block], native_objects=native_objects,
        )],
        page_outcomes=[{"page_number": 1, "status": "captured", "extraction_id": "page-extract-1"}],
    )


def test_mapper_does_not_classify_provider_text_blocks_as_paragraphs() -> None:
    result = map_capture_observations(_capture())

    assert isinstance(result.document, CanonicalDocument)
    assert result.document.document_id == "doc-123"
    assert result.document.metadata.title == "Physics notes"
    assert result.document.metadata.keywords == ["physics", "mechanics"]
    assert result.document.pages[0].geometry.width == 420
    assert result.document.nodes == []
    assert result.document.roots == []
    assert result.document.reading_order.status == "not_established"

    dispositions = {item.source_reference_id: item.disposition for item in result.mapping_report.observations}
    assert dispositions[_address("text_block", 1, 0).stable_id] == "unsupported_by_mapping_contract"
    assert dispositions[_address("text_span", 1, 0, 0, 0).stable_id] == "unsupported_by_mapping_contract"
    assert dispositions[_address("text_span", 1, 0, 1, 0).stable_id] == "unsupported_by_mapping_contract"
    assert dispositions[_address("paint_operation", 1, 0).stable_id] == "unsupported_by_mapping_contract"
    assert dispositions[_address("drawing", 1, 0).stable_id] == "unsupported_by_mapping_contract"
    assert dispositions[_address("page", 1).stable_id] == "mapped"
    page_mapping = next(
        item for item in result.mapping_report.observations
        if item.source_reference_id == _address("page", 1).stable_id
    )
    assert page_mapping.canonical_target_ids == (result.document.pages[0].origin_id,)
    assert result.document.pages[0].origin_id is not None
    assert result.document.metadata.origin_id is not None
    metadata_mapping = next(
        item for item in result.mapping_report.observations
        if item.source_reference_id == _address("document_metadata", None).stable_id
    )
    assert metadata_mapping.disposition == "mapped"
    assert metadata_mapping.canonical_target_ids == (result.document.metadata.origin_id,)
    assert result.mapping_report.reverse_lookup[str(result.document.pages[0].origin_id)] == (
        _address("page", 1).stable_id,
    )
    assert result.mapping_report.reverse_lookup[str(result.document.metadata.origin_id)] == (
        _address("document_metadata", None).stable_id,
    )
    assert result.document.native_objects == []


def test_page_element_inventory_tracks_construction_not_capture_completeness() -> None:
    result = map_capture_observations(_capture())
    inventory = result.document.page_element_inventory[0]
    by_id = {item.source_id: item for item in inventory.elements}

    assert inventory.page_number == 1
    assert len(inventory.elements) == 5
    assert by_id[_address("text_block", 1, 0).stable_id].status == "pending"
    assert by_id[_address("text_span", 1, 0, 0, 0).stable_id].status == "pending"
    assert by_id[_address("text_span", 1, 0, 1, 0).stable_id].status == "pending"
    assert by_id[_address("drawing", 1, 0).stable_id].status == "pending"
    assert by_id[_address("paint_operation", 1, 0).stable_id].status == "pending"


def test_mapping_report_accounts_for_every_typed_observation_and_reverse_lookup() -> None:
    result = map_capture_observations(_capture())
    page = _capture().pages[0]
    expected = {
        page.source_address.stable_id,
        *(item.stable_id for item in page.source_elements),
        _address("document_metadata", None).stable_id,
    }

    assert {item.source_reference_id for item in result.mapping_report.observations} == expected
    assert result.mapping_report.archive_id == "archive-123"
    assert result.mapping_report.source_sha256 == "a" * 64
    assert result.mapping_report.reverse_lookup[str(result.document.pages[0].origin_id)] == (
        page.source_address.stable_id,
    )
    assert result.mapping_report.reverse_lookup[str(result.document.metadata.origin_id)] == (
        _address("document_metadata", None).stable_id,
    )


def test_document_level_observations_are_included_in_mapping_fidelity() -> None:
    document_observation = NativeObjectRecord(
        kind="document_outline", source_address=_address("outline", None, 0),
        payload={"title": "Chapter 1"},
    )
    capture = _capture()
    capture = capture.model_copy(update={
        "document_native_objects": [
            *capture.document_native_objects,
            document_observation,
        ]
    })
    result = map_capture_observations(capture)

    assert any(
        item.source_reference_id == document_observation.source_address.stable_id
        and item.disposition == "unsupported_by_mapping_contract"
        for item in result.mapping_report.observations
    )
    metadata_mapping = next(
        item for item in result.mapping_report.observations
        if item.source_reference_id == _address("document_metadata", None).stable_id
    )
    assert metadata_mapping.disposition == "mapped"
    assert metadata_mapping.canonical_target_ids == (result.document.metadata.origin_id,)
    assert result.document.native_objects == []


def test_mapping_ids_and_report_are_deterministic() -> None:
    mapper = PdfMapperPmpToCdMapper()
    first = mapper.map_document(_capture())
    second = mapper.map_document(_capture())

    assert first.document.model_dump(mode="json") == second.document.model_dump(mode="json")
    assert first.mapping_report.model_dump(mode="json") == second.mapping_report.model_dump(mode="json")


def test_mapper_rejects_duplicate_capture_observation_identity() -> None:
    capture = _capture()
    page = capture.pages[0]
    duplicate = page.native_objects[0].model_copy(update={"source_address": page.text_blocks[0].source_address})
    bad_page = page.model_copy(update={"native_objects": [duplicate]})
    with pytest.raises(ValueError, match="duplicate capture observation identity"):
        map_capture_observations(capture.model_copy(update={"pages": [bad_page]}))


def test_mapper_rejects_incomplete_physical_page_outcomes() -> None:
    capture = _capture().model_copy(update={
        "expected_page_count": 2,
        "page_outcomes": [{"page_number": 1, "status": "captured"}],
    })
    with pytest.raises(ValueError, match="every physical page"):
        map_capture_observations(capture)


def test_mapper_rejects_missing_archive_or_invalid_source_identity() -> None:
    with pytest.raises(ValueError, match="archive_id"):
        map_capture_observations(_capture().model_copy(update={"archive_id": ""}))
    with pytest.raises(ValueError, match="64-character hexadecimal"):
        map_capture_observations(_capture().model_copy(update={"source_sha256": "not-a-digest"}))


def test_mapper_rejects_unsupported_capture_contract_version() -> None:
    capture = _capture().model_copy(update={"contract_version": "2.0"})
    with pytest.raises(ValueError, match="unsupported capture-observation contract"):
        map_capture_observations(capture)


def test_mould_seals_document_and_report_and_creates_independent_working_b() -> None:
    mould = CanonicalDocumentMould()
    capture = _capture()
    sealed_a = mould.create_sealed_baseline(capture)
    working_b = mould.create_pipeline_document(capture)

    assert sealed_a.verify()
    a_document = sealed_a.load_document()
    a_report = sealed_a.load_mapping_report()
    assert a_document.model_dump(mode="json") == working_b.document.model_dump(mode="json")
    assert a_report.model_dump(mode="json") == working_b.mapping_report.model_dump(mode="json")
    assert a_document is not working_b.document
    assert a_document.page_element_inventory is not working_b.document.page_element_inventory
    assert a_document.page_element_inventory[0] is not working_b.document.page_element_inventory[0]
    assert a_document.page_element_inventory[0].elements[0] is not working_b.document.page_element_inventory[0].elements[0]
    before_document = sealed_a.sha256
    before_report = sealed_a.mapping_report_sha256

    working_b.document.page_element_inventory[0].elements[0].status = "consumed"
    working_b.document.metadata.custom["mould_mutation"] = "B-only"
    working_b.mapping_report.reverse_lookup["mutated"] = ("source-ref",)
    assert "mould_mutation" not in sealed_a.load_document().metadata.custom
    assert "mutated" not in sealed_a.load_mapping_report().reverse_lookup
    assert sealed_a.verify()
    assert sealed_a.sha256 == before_document
    assert sealed_a.mapping_report_sha256 == before_report
    assert sealed_a.load_document().page_element_inventory[0].elements[0].status == "pending"


def test_page_source_inventory_must_include_typed_mapper_observations() -> None:
    page = _capture().pages[0]
    data = page.model_dump()
    data["source_elements"] = [_address("drawing", 1, 0)]
    with pytest.raises(ValidationError, match="must include every typed mapper observation"):
        CapturedPage.model_validate(data)



def test_mapper_rejects_missing_document_metadata_origin_observation() -> None:
    capture = _capture().model_copy(update={"document_native_objects": []})
    with pytest.raises(ValueError, match="exactly one document_metadata observation"):
        map_capture_observations(capture)


def test_mapper_rejects_ambiguous_document_metadata_origin_observations() -> None:
    capture = _capture()
    duplicate = capture.document_native_objects[0].model_copy(
        update={"source_address": _address("document_metadata", None, 1)}
    )
    capture = capture.model_copy(update={
        "document_native_objects": [*capture.document_native_objects, duplicate]
    })
    with pytest.raises(ValueError, match="exactly one document_metadata observation"):
        map_capture_observations(capture)


def test_sealed_mould_loads_are_defensive_and_digest_detects_tampering() -> None:
    sealed = CanonicalDocumentMould().create_sealed_baseline(_capture())
    first = sealed.load_document()
    second = sealed.load_document()

    assert first is not second
    assert first.page_element_inventory is not second.page_element_inventory
    first.metadata.custom["caller_mutation"] = "must not leak"
    assert "caller_mutation" not in second.metadata.custom
    assert sealed.verify()

    tampered = sealed.__class__(
        artifact_id=sealed.artifact_id,
        canonical_json=sealed.canonical_json + " ",
        sha256=sealed.sha256,
        mapping_report_json=sealed.mapping_report_json,
        mapping_report_sha256=sealed.mapping_report_sha256,
    )
    assert not tampered.verify()

def test_mould_invokes_mapper_independently_for_baseline_a_and_pipeline_b() -> None:
    class RecordingMapper(PdfMapperPmpToCdMapper):
        def __init__(self) -> None:
            super().__init__()
            self.inputs: list[CaptureObservationDocument] = []

        def map_document(
            self, capture: CaptureObservationDocument
        ) -> BaselineMappingResult:
            self.inputs.append(capture)
            return super().map_document(capture)

    mapper = RecordingMapper()
    mould = CanonicalDocumentMould(mapper=mapper)
    capture = _capture()

    sealed_a = mould.create_sealed_baseline(capture)
    working_b = mould.create_pipeline_document(capture)

    assert len(mapper.inputs) == 2
    assert mapper.inputs[0] is capture
    assert mapper.inputs[1] is capture
    assert mapper.inputs[0] is mapper.inputs[1]
    assert sealed_a.verify()
    assert sealed_a.load_document().model_dump(mode="json") == (
        working_b.document.model_dump(mode="json")
    )
    assert sealed_a.load_mapping_report().model_dump(mode="json") == (
        working_b.mapping_report.model_dump(mode="json")
    )
    assert sealed_a.load_document() is not working_b.document
    assert sealed_a.load_mapping_report() is not working_b.mapping_report

