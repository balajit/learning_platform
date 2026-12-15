"""Archive-backed P1→P2→P3→P4 text-flow vertical-slice qualification."""

from __future__ import annotations

from pathlib import Path

import pymupdf

from learning_platform.models.v1.document import CanonicalDocument, ElementType
from learning_platform.pipeline.v1.admission import ProcessingLimits, admit_source
from learning_platform.pipeline.v1.admission.source_admission import AdmittedSource
from learning_platform.pipeline.v1.capture.archive import load_capture_archive
from learning_platform.pipeline.v1.capture.contracts import CaptureProfile
from learning_platform.pipeline.v1.capture.coordinator import capture_pdf_to_archive
from learning_platform.pipeline.v1.capture.pymupdf.document_session import (
    IsolatedDocumentCapture,
    PyMuPDFDocumentSession,
)
from learning_platform.pipeline.v1.capture.pymupdf.profile import create_pymupdf_capture_profile
from learning_platform.pipeline.v1.contracts.claim_contracts import (
    ClaimObjectValue,
    ClaimScalarValue,
)
from learning_platform.pipeline.v1.integrity import build_claim_evidence_index
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    SourceObservationResolver,
    build_source_observation_index,
    reconcile_source_observation_index,
)
from learning_platform.pipeline.v1.mapper.archive_adapter import ArchiveToMapperAdapter
from learning_platform.pipeline.v1.mapper.canonical_document_mould import CanonicalDocumentMould
from scripts.generate_notation_test_pdfs import PdfSuite, generate_suite
from learning_platform.pipeline.v1.specialists.text_flow import (
    TextFlowInput,
    TextFlowSpecialist,
)


def _limits() -> ProcessingLimits:
    return ProcessingLimits(
        max_source_bytes=5_000_000,
        max_pages=5,
        max_text_bytes=100_000,
        max_drawings_per_page=500,
        max_image_bytes=2_000_000,
        max_image_width=4000,
        max_image_height=4000,
        max_image_pixels=8_000_000,
        max_page_seconds=30.0,
        max_worker_rss_bytes=512_000_000,
        max_document_seconds=60.0,
        max_document_worker_rss_bytes=1_000_000_000,
        max_total_rss_bytes=4_000_000_000,
        max_workers=1,
        max_queue_depth=1,
        max_temp_storage_bytes=10_000_000,
        max_retries=0,
        page_chunk_size=1,
    )


def _textbook_pdf(path) -> None:
    document = pymupdf.open()
    page = document.new_page(width=300, height=400)
    remaining = page.insert_textbox(
        pymupdf.Rect(40, 40, 260, 170),
        (
            "A net force changes the motion of an object. "
            "The acceleration is proportional to the net force.\n"
            "For a constant mass, doubling the net force doubles acceleration.\n"
            "This relationship is Newton's second law of motion."
        ),
        fontsize=11,
        fontname="helv",
        lineheight=1.25,
    )
    assert remaining >= 0
    later_remaining = page.insert_textbox(
        pymupdf.Rect(40, 230, 260, 270),
        "A later section introduces a distinct textbook topic.",
        fontsize=11,
        fontname="helv",
        lineheight=1.25,
    )
    assert later_remaining >= 0
    document.save(path)
    document.close()


def _claim_decision(claim) -> str:
    payload = claim.payload.object
    assert isinstance(payload, ClaimObjectValue)
    value = next(field.value for field in payload.fields if field.name == "decision")
    assert isinstance(value, ClaimScalarValue)
    assert isinstance(value.value, str)
    return value.value


def test_real_p1_archive_resolves_through_p2_p3_and_p4_into_reloadable_b(tmp_path) -> None:
    source_path = tmp_path / "textbook-page.pdf"
    _textbook_pdf(source_path)
    limits = _limits()
    admitted = admit_source(
        source_path,
        staging_directory=tmp_path / "admitted-source",
        limits=limits,
    )
    profile = create_pymupdf_capture_profile(limits)

    capture_run = capture_pdf_to_archive(
        admitted,
        profile=profile,
        archive_directory=tmp_path / "capture-archive",
    )
    archive = load_capture_archive(capture_run.archive_path)

    # P1: archive publication and reload are the only source of downstream facts.
    archive.verify()
    assert archive.manifest.expected_page_count == 1
    assert archive.manifest.page_outcomes[0].status == "captured"

    # P2: adapt the sealed archive, build the deterministic index, reverse-resolve,
    # and independently reconcile its complete inventory.
    capture = ArchiveToMapperAdapter().to_mapper_input(archive)
    source_index = build_source_observation_index(archive)
    resolved = SourceObservationResolver().resolve_entries(archive, source_index)
    reconciliation = reconcile_source_observation_index(archive, source_index)
    assert reconciliation.archive_id == archive.archive_id
    assert reconciliation.identity_resolution == "verified"
    assert reconciliation.verified_entry_count == len(source_index.entries)
    assert resolved

    page = capture.pages[0]
    assert page.text_blocks
    assert any(len(block.line_geometry) >= 2 for block in page.text_blocks)

    # A and B are independently projected from the same verified archive input.
    mould = CanonicalDocumentMould()
    sealed_a = mould.create_sealed_baseline(capture)
    mapping_b = mould.create_pipeline_document(capture)
    sealed_a_json = sealed_a.canonical_json

    result = TextFlowSpecialist().run(TextFlowInput(
        archive=archive,
        source_index=source_index,
        baseline=sealed_a,
        mapping_report=mapping_b.mapping_report,
        capture=capture,
        working_document=mapping_b.document,
        page_number=1,
    ))

    # P4: all non-empty captured spans survive exactly once in B; inventory units
    # are consumed and paragraph/segment relationships validate as one graph.
    assert result.page_result.status == "completed"
    assert result.page_result.inventory_reconciliation == reconciliation
    assert sealed_a.verify()
    assert sealed_a.canonical_json == sealed_a_json
    paragraphs = [
        item for item in result.working_document.nodes
        if item.type == ElementType.PARAGRAPH
    ]
    segments = [
        item for item in result.working_document.nodes
        if item.type == ElementType.TEXT_SEGMENT
    ]
    captured_text = [
        span.text
        for block in page.text_blocks
        for span in block.spans
        if span.text
    ]
    assert [item.payload.text for item in segments] == captured_text
    assert paragraphs
    assert all(item.parent_id in {node.id for node in paragraphs} for item in segments)
    assert len(result.page_result.source_dispositions) == sum(
        len(block.spans) for block in page.text_blocks
    )
    inventory = next(
        item for item in result.working_document.page_element_inventory
        if item.page_number == 1
    )
    span_source_ids = {
        span.source_address.stable_id
        for block in page.text_blocks for span in block.spans
    }
    assert {
        item.source_id for item in inventory.elements
        if item.source_id in span_source_ids and item.status == "consumed"
    } == span_source_ids

    # P3: each adjacent-line decision is a qualified material claim, bound to
    # archive-scoped P2 observations and the exact CanonicalDocument B outputs.
    assert result.claim_set.claims
    assert all(claim.claim_type == "text_flow_boundary" for claim in result.claim_set.claims)
    claim_decisions = [_claim_decision(claim) for claim in result.claim_set.claims]
    assert "join_candidate" in claim_decisions
    assert "preserve_separate_flow_units" in claim_decisions
    assert any(
        "native RAWDICT text block boundary" in claim.payload.model_dump_json()
        for claim in result.claim_set.claims
    )
    assert all(claim.assessment.level == "TENTATIVE" for claim in result.claim_set.claims)
    assert all(
        claim.disposition == "accepted_with_qualification"
        for claim in result.claim_set.claims
    )
    assert all(claim.canonical_outputs for claim in result.claim_set.claims)
    paragraph_lineage = {
        str(item.id): tuple(address.stable_id for address in item.source_addresses)
        for item in paragraphs
    }
    assert all(
        output.parent_lineage == paragraph_lineage[output.output_id]
        for claim in result.claim_set.claims
        for output in claim.canonical_outputs
    )
    evidence_index = build_claim_evidence_index(
        archive, source_index, result.claim_set
    )
    assert evidence_index == result.claim_evidence_index
    evidence_index.verify_binding(archive, source_index)
    evidence_references = tuple(
        reference
        for claim in result.claim_set.claims
        for reference in claim.supporting_evidence
    )
    resolved_claim_evidence = evidence_index.resolve_archive_references(
        archive, source_index, evidence_references
    )
    assert len(resolved_claim_evidence) == len(evidence_references)

    # Persist/reload all independently versioned outputs; verify graph and evidence
    # bindings again after deserialization, not merely a successful model dump.
    reloaded_b = CanonicalDocument.model_validate_json(
        result.working_document.model_dump_json()
    )
    reloaded_claims = type(result.claim_set).model_validate_json(
        result.claim_set.model_dump_json()
    )
    reloaded_evidence_index = type(evidence_index).model_validate_json(
        evidence_index.model_dump_json()
    )
    assert reloaded_b == result.working_document
    assert reloaded_claims == result.claim_set
    assert reloaded_evidence_index == evidence_index
    reloaded_evidence_index.verify_binding(archive, source_index)
    assert sealed_a.load_document().nodes != reloaded_b.nodes


def test_real_textbook_fixture_survives_the_same_archive_backed_text_flow(tmp_path) -> None:
    # This is a real one-page physics textbook extract, not a generated geometry
    # fixture. It supplements the controlled PDF above with natural typography,
    # native block fragmentation, and source-specific text spans.
    source_path = (
        Path(__file__).resolve().parents[5]
        / "tests" / "unit" / "fixtures" / "pdfs" / "ap_p0072.pdf"
    )
    assert source_path.is_file()
    limits = _limits()
    admitted = admit_source(
        source_path,
        staging_directory=tmp_path / "admitted-source",
        limits=limits,
    )
    capture_run = capture_pdf_to_archive(
        admitted,
        profile=create_pymupdf_capture_profile(limits),
        archive_directory=tmp_path / "capture-archive",
    )
    archive = load_capture_archive(capture_run.archive_path)
    capture = ArchiveToMapperAdapter().to_mapper_input(archive)
    source_index = build_source_observation_index(archive)
    reconciliation = reconcile_source_observation_index(archive, source_index)
    mapping = CanonicalDocumentMould().create_pipeline_document(capture)
    baseline = CanonicalDocumentMould().create_sealed_baseline(capture)

    result = TextFlowSpecialist().run(TextFlowInput(
        archive=archive,
        source_index=source_index,
        baseline=baseline,
        mapping_report=mapping.mapping_report,
        capture=capture,
        working_document=mapping.document,
        page_number=1,
    ))

    source_spans = [
        span for block in capture.pages[0].text_blocks for span in block.spans
    ]
    deferred_ids = set(result.page_result.deferred_list_item_source_ids)
    expected_text = [
        span.text for span in source_spans
        if span.text and span.source_address.stable_id not in deferred_ids
    ]
    actual_text = [
        item.payload.text for item in result.working_document.nodes
        if item.type == ElementType.TEXT_SEGMENT
    ]
    assert expected_text
    assert actual_text == expected_text
    assert len(result.page_result.source_dispositions) == len(source_spans)
    assert result.page_result.inventory_reconciliation == reconciliation
    assert {
        item.source_id for item in result.page_result.source_dispositions
        if item.disposition == "unresolved"
    } == deferred_ids
    assert result.claim_evidence_index.archive_id == archive.archive_id
    result.claim_evidence_index.verify_binding(archive, source_index)
    reloaded = CanonicalDocument.model_validate_json(
        result.working_document.model_dump_json()
    )
    assert reloaded == result.working_document


class _ListMetadataChunkedDocument:
    diagnostics = {"chunk_count": 1, "page_count": 1}

    def __init__(self, bbox: list[float]) -> None:
        self._bbox = bbox

    def to_dicts(self, *, include_tagged: bool = True) -> list[dict]:
        assert include_tagged is False
        return [{
            "id": "c0",
            "metadata": {
                "page_start": 1,
                "page_end": 1,
                "types": ["list"],
                "element_ids": ["p1.b0"],
                "bboxes": [[1, *self._bbox]],
                "lists": [{
                    "items": [{
                        "text": "1. A list item",
                        "page": 1,
                        "bbox": self._bbox,
                    }],
                    "bboxes": [[1, *self._bbox]],
                }],
            },
        }]


def test_provider_list_metadata_prevents_intermediate_paragraph_creation(
    monkeypatch, tmp_path
) -> None:
    source_path = tmp_path / "provider-list.pdf"
    document = pymupdf.open()
    page = document.new_page(width=300, height=200)
    page.insert_text((40, 60), "1. A list item", fontsize=12)
    document.save(source_path)
    document.close()

    with pymupdf.open(source_path) as captured:
        rawdict = captured[0].get_text("rawdict")
    text_block = next(block for block in rawdict["blocks"] if block.get("type") == 0)
    item_bbox = list(text_block["lines"][0]["bbox"])

    monkeypatch.setattr(
        pymupdf.Document,
        "to_chunks",
        lambda _document: _ListMetadataChunkedDocument(item_bbox),
        raising=False,
    )
    limits = _limits()
    admitted = admit_source(
        source_path,
        staging_directory=tmp_path / "admitted-source",
        limits=limits,
    )

    def capture_document_in_process(
        source: AdmittedSource,
        profile: CaptureProfile,
        *,
        max_result_bytes: int | None = None,
    ) -> IsolatedDocumentCapture:
        with PyMuPDFDocumentSession(source, profile) as session:
            observations, native_objects, facets = session.capture_document_facts()
            return IsolatedDocumentCapture(
                page_count=session.page_count,
                document_id=session.document_id,
                source_name=session.source_name,
                observations=observations,
                native_objects=native_objects,
                facets=facets,
            )

    monkeypatch.setattr(
        "learning_platform.pipeline.v1.capture.coordinator.capture_document_isolated",
        capture_document_in_process,
    )
    archive_run = capture_pdf_to_archive(
        admitted,
        profile=create_pymupdf_capture_profile(limits),
        archive_directory=tmp_path / "capture-archive",
    )
    archive = load_capture_archive(archive_run.archive_path)
    capture = ArchiveToMapperAdapter().to_mapper_input(archive)
    source_index = build_source_observation_index(archive)
    mapping = CanonicalDocumentMould().create_pipeline_document(capture)
    baseline = CanonicalDocumentMould().create_sealed_baseline(capture)
    source_spans = [
        span for block in capture.pages[0].text_blocks for span in block.spans
    ]

    result = TextFlowSpecialist().run(TextFlowInput(
        archive=archive,
        source_index=source_index,
        baseline=baseline,
        mapping_report=mapping.mapping_report,
        capture=capture,
        working_document=mapping.document,
        page_number=1,
    ))

    assert result.page_result.status == "partial"
    assert result.page_result.deferred_list_item_source_ids == tuple(
        sorted(span.source_address.stable_id for span in source_spans)
    )
    assert all(item.disposition == "unresolved" for item in result.page_result.source_dispositions)
    assert not any(item.type == ElementType.PARAGRAPH for item in result.working_document.nodes)
    assert not any(item.type == ElementType.TEXT_SEGMENT for item in result.working_document.nodes)
    inventory = next(
        item for item in result.working_document.page_element_inventory
        if item.page_number == 1
    )
    deferred_inventory = [
        item for item in inventory.elements
        if item.source_id in result.page_result.deferred_list_item_source_ids
    ]
    assert deferred_inventory
    assert all(item.status != "consumed" for item in deferred_inventory)

def test_generator_two_column_paragraphs_project_to_canonical_paragraphs(tmp_path) -> None:
    """Compare controlled PDF input with text-flow CanonicalDocument output."""
    suite_path = (
        Path(__file__).resolve().parents[5]
        / "tests" / "fixtures" / "notation_pdf_generator"
        / "m1c_text_flow_suite.json"
    )
    manifest = generate_suite(suite_path, tmp_path / "generated")
    case = next(item for item in manifest.cases if item.case_id == "two-column-paragraphs")
    source_path = tmp_path / "generated" / case.pdf_path

    limits = _limits()
    admitted = admit_source(
        source_path,
        staging_directory=tmp_path / "admitted-source",
        limits=limits,
    )
    capture_run = capture_pdf_to_archive(
        admitted,
        profile=create_pymupdf_capture_profile(limits),
        archive_directory=tmp_path / "capture-archive",
    )
    archive = load_capture_archive(capture_run.archive_path)
    archive.verify()
    capture = ArchiveToMapperAdapter().to_mapper_input(archive)
    source_index = build_source_observation_index(archive)
    baseline = CanonicalDocumentMould().create_sealed_baseline(capture)
    mapping = CanonicalDocumentMould().create_pipeline_document(capture)

    result = TextFlowSpecialist().run(TextFlowInput(
        archive=archive,
        source_index=source_index,
        baseline=baseline,
        mapping_report=mapping.mapping_report,
        capture=capture,
        working_document=mapping.document,
        page_number=1,
    ))
    assert result.page_result.status == "completed"

    expected_paragraphs = [
        item for item in PdfSuite.model_validate_json(
            suite_path.read_text(encoding="utf-8")
        ).cases[0].pages[0].elements
    ]
    paragraphs = [
        item for item in result.working_document.nodes
        if item.type is ElementType.PARAGRAPH
    ]
    segments = [
        item for item in result.working_document.nodes
        if item.type is ElementType.TEXT_SEGMENT
    ]
    assert len(paragraphs) == len(expected_paragraphs) == 4

    # The two source columns must remain spatially distinguishable in B.
    left = [item for item in paragraphs if item.bounds is not None and item.bounds.x0 < 300]
    right = [item for item in paragraphs if item.bounds is not None and item.bounds.x0 >= 300]
    assert len(left) == 2
    assert len(right) == 2

    source_spans = [
        span
        for block in capture.pages[0].text_blocks
        for span in block.spans
        if span.text
    ]
    assert [item.payload.text for item in segments] == [
        span.text for span in source_spans
    ]
    assert all(item.parent_id in {paragraph.id for paragraph in paragraphs} for item in segments)

    def normalize(value: str) -> str:
        return " ".join(value.split())

    expected_text = [normalize(item.text) for item in expected_paragraphs]
    actual_paragraph_text = []
    for paragraph in paragraphs:
        actual_paragraph_text.append(normalize(" ".join(
            item.payload.text
            for item in segments
            if item.parent_id == paragraph.id
        )))
    assert sorted(actual_paragraph_text) == sorted(expected_text)

    inventory = next(
        item for item in result.working_document.page_element_inventory
        if item.page_number == 1
    )
    span_ids = {span.source_address.stable_id for span in source_spans}
    assert {
        item.source_id for item in inventory.elements
        if item.source_id in span_ids and item.status == "consumed"
    } == span_ids
    reloaded = CanonicalDocument.model_validate_json(
        result.working_document.model_dump_json()
    )
    assert reloaded == result.working_document

