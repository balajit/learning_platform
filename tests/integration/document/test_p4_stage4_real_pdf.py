"""P1→P2→P4 real-PDF table evidence qualification.

These source PDFs are intentionally not golden detector outputs. The test proves
that real source evidence is archived, reverse-resolved, analyzed and kept
unpromoted until an independent adjudicator accepts a specific candidate.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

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
from learning_platform.pipeline.v1.specialists.tables.vertical_slice import (
    TableVerticalSliceInput,
    run_table_vertical_slice,
)

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
TESTDATA = REPOSITORY_ROOT / "docs" / "chatgpt" / "testdata"
ADJUDICATION_PATH = TESTDATA / "p4_stage4_table_adjudication.json"


def _limits() -> ProcessingLimits:
    return ProcessingLimits(
        max_source_bytes=2_000_000,
        max_pages=2,
        max_text_bytes=1_000_000,
        max_drawings_per_page=10_000,
        max_image_bytes=10_000_000,
        max_image_width=10_000,
        max_image_height=10_000,
        max_image_pixels=100_000_000,
        max_page_seconds=120.0,
        max_worker_rss_bytes=1_000_000_000,
        max_document_seconds=240.0,
        max_document_worker_rss_bytes=2_000_000_000,
        max_total_rss_bytes=4_000_000_000,
        max_workers=1,
        max_queue_depth=1,
        max_temp_storage_bytes=20_000_000,
        max_retries=0,
        page_chunk_size=1,
    )


@pytest.mark.parametrize(
    ("filename", "attempts", "source_classification"),
    (
        (
            "a2_p09.pdf",
            ("baseline_default", "lines_layout_disabled", "lines_layout_disabled_refined"),
            "four_distinct_reference_tables",
        ),
        (
            "a2_p19.pdf",
            ("baseline_default", "lines_layout_disabled", "layout_line_union"),
            "three_distinct_tables_with_overmerged_native_candidate",
        ),
        ("t_quantities.pdf", ("baseline_default",), "five_column_reference_table"),
        (
            "t_periodic.pdf",
            ("baseline_default", "lines_layout_disabled", "lines_layout_disabled_refined"),
            "rotated_discontiguous_periodic_chart",
        ),
        (
            "e_equations.pdf",
            ("baseline_default", "lines_layout_disabled"),
            "ambiguous_two_column_worksheet_panel",
        ),
        (
            "bigler_p314.pdf",
            ("baseline_default", "lines_layout_disabled"),
            "framed_non_table_panel",
        ),
        ("chem_p12.pdf", ("baseline_default", "lines_layout_disabled"), "assessment_page_no_table"),
    ),
)
def test_real_pdf_table_evidence_is_archived_reconciled_and_never_auto_promoted(
    filename: str,
    attempts: tuple[str, ...],
    source_classification: str,
    tmp_path: Path,
) -> None:
    ledger = json.loads(ADJUDICATION_PATH.read_text(encoding="utf-8"))
    fixture = next(item for item in ledger["real_pdf_fixtures"] if item["fixture"] == filename)
    assert fixture["source_classification"] == source_classification
    source_path = TESTDATA / filename
    source_bytes = source_path.read_bytes()
    source_sha256 = hashlib.sha256(source_bytes).hexdigest()

    limits = _limits()
    admitted = admit_source(
        source_path,
        staging_directory=tmp_path / "staging",
        limits=limits,
        expected_sha256=source_sha256,
    )
    capture_run = capture_pdf_to_archive(
        admitted,
        profile=create_pymupdf_capture_profile(limits, table_attempts=attempts),
        archive_directory=tmp_path / "archive",
    )
    archive = load_capture_archive(capture_run.archive_path)
    archive.verify()
    assert archive.manifest.source_identity.sha256 == source_sha256
    assert archive.manifest.profile.profile_version == "4"
    assert archive.manifest.profile.table_attempts == attempts
    assert len(archive.evidence.page_observations) == 1
    table_evidence = archive.evidence.page_observations[0]["tables"]
    assert [item["name"] for item in table_evidence["attempts"]] == list(attempts)

    capture = ArchiveToMapperAdapter().to_mapper_input(archive)
    source_index = build_source_observation_index(archive)
    mould = CanonicalDocumentMould()
    baseline = mould.create_sealed_baseline(capture)
    mapping = mould.create_pipeline_document(capture)
    baseline_json = baseline.canonical_json

    result = run_table_vertical_slice(TableVerticalSliceInput(
        archive=archive,
        source_index=source_index,
        baseline=baseline,
        mapping_report=mapping.mapping_report,
        capture=capture,
        working_document=mapping.document,
        page_number=1,
        accepted_candidate_ids=(),
    ))

    assert result.page_result.selected_candidate_ids == ()
    assert result.page_result.composition_applied is False
    assert result.page_result.inventory_reconciliation == result.inventory_reconciliation
    assert result.inventory_reconciliation.archive_id == archive.archive_id
    result.claim_evidence_index.verify_binding(archive, source_index)
    assert all(item.candidate_id for item in result.page_result.alternatives)
    assert all(item.attempt_id.split(":")[1] in attempts for item in result.page_result.alternatives)
    assert not any(
        item.type is ElementType.TABLE
        and item.metadata.get("p4_specialist") == "table_reconstruction"
        for item in result.working_document.nodes
    )
    assert baseline.verify()
    assert baseline.canonical_json == baseline_json
    assert CanonicalDocument.model_validate_json(
        result.working_document.model_dump_json()
    ) == result.working_document

    # The label is deliberately not used as detector truth. It documents the
    # independently reviewed source class and makes the fixture intent explicit.
    assert source_classification in {
        "four_distinct_reference_tables",
        "three_distinct_tables_with_overmerged_native_candidate",
        "five_column_reference_table",
        "rotated_discontiguous_periodic_chart",
        "ambiguous_two_column_worksheet_panel",
        "framed_non_table_panel",
        "assessment_page_no_table",
    }
