"""Archive-backed P4 Stage 3 footnote candidate and local-association tests."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import pymupdf

from learning_platform.models.v1.document import CanonicalDocument, ElementType
from learning_platform.pipeline.v1.admission import ProcessingLimits, admit_source
from learning_platform.pipeline.v1.capture.archive import load_capture_archive
from learning_platform.pipeline.v1.capture.coordinator import capture_pdf_to_archive
from learning_platform.pipeline.v1.capture.pymupdf.profile import create_pymupdf_capture_profile
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    build_source_observation_index,
)
from learning_platform.pipeline.v1.mapper.archive_adapter import ArchiveToMapperAdapter
from learning_platform.pipeline.v1.mapper.canonical_document_mould import CanonicalDocumentMould
from learning_platform.pipeline.v1.specialists.footnote_reconstruction import (
    FootnoteReconstructionInput,
    FootnoteReconstructionSpecialist,
)
from learning_platform.pipeline.v1.specialists.list_reconstruction import (
    ListReconstructionInput,
    ListReconstructionSpecialist,
)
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


def _write_pdf(path: Path, page_specs: list[dict[str, list[tuple[str, float, float]]]]) -> None:
    document = pymupdf.open()
    for spec in page_specs:
        page = document.new_page(width=300, height=400)
        for text, y, size in spec.get("body", []):
            page.insert_text((40, y), text, fontsize=size, fontname="helv")
        for text, y, size in spec.get("notes", []):
            page.insert_text((40, y), text, fontsize=size, fontname="helv")
    document.save(path)
    document.close()


def _prepare(source_path: Path, tmp_path: Path):
    limits = _limits()
    admitted = admit_source(
        source_path,
        staging_directory=tmp_path / "admitted",
        limits=limits,
    )
    profile = create_pymupdf_capture_profile(limits)
    capture_run = capture_pdf_to_archive(
        admitted,
        profile=profile,
        archive_directory=tmp_path / "capture-archive",
    )
    archive = load_capture_archive(capture_run.archive_path)
    capture = ArchiveToMapperAdapter().to_mapper_input(archive)
    source_index = build_source_observation_index(archive)
    mould = CanonicalDocumentMould()
    baseline = mould.create_sealed_baseline(capture)
    mapping = mould.create_pipeline_document(capture)
    return archive, capture, source_index, baseline, mapping


def _run_page(context, page_number: int, working_document: CanonicalDocument):
    archive, capture, source_index, baseline, mapping = context
    text_flow = TextFlowSpecialist().run(TextFlowInput(
        archive=archive,
        source_index=source_index,
        baseline=baseline,
        mapping_report=mapping.mapping_report,
        capture=capture,
        working_document=working_document,
        page_number=page_number,
    ))
    list_result = ListReconstructionSpecialist().run(ListReconstructionInput(
        archive=archive,
        source_index=source_index,
        baseline=baseline,
        mapping_report=mapping.mapping_report,
        capture=capture,
        text_flow_result=text_flow,
    ))
    result = FootnoteReconstructionSpecialist().run(FootnoteReconstructionInput(
        archive=archive,
        source_index=source_index,
        baseline=baseline,
        mapping_report=mapping.mapping_report,
        capture=capture,
        text_flow_result=text_flow,
        list_reconstruction_result=list_result,
    ))
    return text_flow, list_result, result


def test_unique_page_local_footnote_association_preserves_exact_source_text(tmp_path) -> None:
    source_path = tmp_path / "local-footnote.pdf"
    _write_pdf(source_path, [{
        "body": [("A measured result is supported.¹", 100, 11)],
        "notes": [("1. This note explains the measured result.", 350, 8)],
    }])
    context = _prepare(source_path, tmp_path)
    archive, _, source_index, baseline, mapping = context
    baseline_json = baseline.canonical_json

    _, _, result = _run_page(context, 1, mapping.document)

    assert result.page_result.status == "completed"
    assert len(result.page_result.marker_candidates) == 1
    assert len(result.page_result.note_body_candidates) == 1
    assert result.page_result.marker_candidates[0].label == "1"
    assert result.page_result.note_body_candidates[0].label == "1"
    assert len(result.page_result.association_decisions) == 1
    decision = result.page_result.association_decisions[0]
    assert decision.status == "established"
    assert decision.association_id is not None
    assert len(result.working_document.footnote_associations) == 1

    relation = result.working_document.footnote_associations[0]
    marker_segment = next(
        item for item in result.working_document.nodes
        if item.id == relation.marker_element_id
    )
    assert marker_segment.type is ElementType.TEXT_SEGMENT
    assert marker_segment.payload.text[relation.marker_start:relation.marker_end] == "¹"
    assert relation.marker_text == "¹"
    note_body = next(
        item for item in result.working_document.nodes
        if item.id == relation.note_body_element_id
    )
    assert note_body.type is ElementType.PARAGRAPH
    assert {
        address.stable_id for address in note_body.source_addresses
    } >= set(relation.note_body_source_ids)

    # Stage 3 adds a typed relationship only: no text node is duplicated or rewritten.
    text_segment_source_ids = [
        address.stable_id
        for item in result.working_document.nodes
        if item.type is ElementType.TEXT_SEGMENT
        for address in item.source_addresses
    ]
    counts = Counter(text_segment_source_ids)
    assert archive.manifest.expected_page_count == 1
    assert archive.manifest.page_outcomes[0].status == "captured"
    assert all(count == 1 for count in counts.values())
    assert baseline.verify()
    assert baseline.canonical_json == baseline_json

    result.claim_evidence_index.verify_binding(archive, source_index)
    assert any(
        claim.claim_type == "footnote_local_association"
        and claim.disposition == "accepted_with_qualification"
        for claim in result.claim_set.claims
    )
    restored = CanonicalDocument.model_validate_json(
        result.working_document.model_dump_json()
    )
    assert restored == result.working_document
    assert restored.footnote_associations == result.working_document.footnote_associations


def test_superscript_exponent_with_matching_label_remains_ambiguous(tmp_path) -> None:
    source_path = tmp_path / "exponent-not-footnote.pdf"
    _write_pdf(source_path, [{
        "body": [("The area is x²", 100, 11)],
        "notes": [("2. A separate note happens to use this label.", 350, 8)],
    }])
    context = _prepare(source_path, tmp_path)

    _, _, result = _run_page(context, 1, context[4].document)

    assert len(result.page_result.marker_candidates) == 1
    assert result.page_result.marker_candidates[0].label == "2"
    assert len(result.page_result.note_body_candidates) == 1
    assert result.page_result.association_decisions
    assert all(item.status == "ambiguous" for item in result.page_result.association_decisions)
    assert result.working_document.footnote_associations == []
    assert any(
        claim.disposition == "alternatives_preserved"
        for claim in result.claim_set.claims
    )
    assert all(
        item.disposition == "ambiguous"
        for item in result.page_result.candidate_dispositions
    )


def test_rotated_text_line_is_not_associated(tmp_path) -> None:
    source_path = tmp_path / "rotated-footnote.pdf"
    document = pymupdf.open()
    page = document.new_page(width=300, height=400)
    page.insert_text((40, 100), "A measured result is supported.¹", fontsize=11, rotate=90)
    page.insert_text((40, 350), "1. This note describes the result.", fontsize=8)
    document.save(source_path)
    document.close()
    context = _prepare(source_path, tmp_path)

    _, _, result = _run_page(context, 1, context[4].document)

    assert result.working_document.footnote_associations == []
    assert any(
        finding.code == "FOOTNOTE_NON_LTR_OR_VERTICAL_TEXT_UNRESOLVED"
        for finding in result.page_result.findings
    )


def test_multiple_same_label_markers_preserve_competing_associations(tmp_path) -> None:
    source_path = tmp_path / "multiple-markers.pdf"
    _write_pdf(source_path, [{
        "body": [
            ("First statement.¹", 100, 11),
            ("Second statement.¹", 160, 11),
        ],
        "notes": [("1. One note could refer to either statement.", 350, 8)],
    }])
    context = _prepare(source_path, tmp_path)

    _, _, result = _run_page(context, 1, context[4].document)

    assert len(result.page_result.marker_candidates) == 2
    assert len(result.page_result.note_body_candidates) == 1
    assert len(result.page_result.association_decisions) == 2
    assert all(item.status == "ambiguous" for item in result.page_result.association_decisions)
    assert result.working_document.footnote_associations == []
    assert len([
        claim for claim in result.claim_set.claims
        if claim.disposition == "alternatives_preserved"
    ]) == 2


def test_marker_and_note_body_on_different_pages_are_not_associated(tmp_path) -> None:
    source_path = tmp_path / "cross-page-footnote.pdf"
    _write_pdf(source_path, [
        {
            "body": [("A statement ends here.¹", 100, 11)],
            "notes": [],
        },
        {
            "body": [
                ("Ordinary body text on the next page.", 100, 11),
                ("Endnotes", 220, 11),
            ],
            "notes": [("1. The note is on the following page.", 260, 11)],
        },
    ])
    context = _prepare(source_path, tmp_path)
    working_document = context[4].document

    _, _, page_one = _run_page(context, 1, working_document)
    _, _, page_two = _run_page(context, 2, page_one.working_document)

    assert len(page_one.page_result.marker_candidates) == 1
    assert page_one.page_result.note_body_candidates == ()
    assert page_one.page_result.candidate_dispositions[0].disposition == "unpaired"
    assert page_two.page_result.marker_candidates == ()
    assert len(page_two.page_result.note_body_candidates) == 1
    assert "explicit_note_section_heading" in page_two.page_result.note_body_candidates[0].signals
    assert page_two.page_result.candidate_dispositions[0].disposition == "unpaired"
    assert page_two.working_document.footnote_associations == []


def test_real_testdata_superscripts_do_not_create_footnote_relations_without_local_evidence(
    tmp_path,
) -> None:
    repository_root = Path(__file__).resolve().parents[5]
    source_path = repository_root / "docs" / "chatgpt" / "testdata" / "t_quantities.pdf"
    context = _prepare(source_path, tmp_path)

    _, _, result = _run_page(context, 1, context[4].document)

    assert result.page_result.marker_candidates
    assert result.working_document.footnote_associations == []
    assert all(
        item.disposition != "associated"
        for item in result.page_result.candidate_dispositions
    )
