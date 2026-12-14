"""P1→P2→P4 table-to-canonical-B vertical-slice integration."""
from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest

from learning_platform.models.v1.document import CanonicalDocument, ElementType, TablePayload
from learning_platform.pipeline.v1.admission import ProcessingLimits, admit_source
from learning_platform.pipeline.v1.capture.archive import load_capture_archive
from learning_platform.pipeline.v1.capture.coordinator import capture_pdf_to_archive
from learning_platform.pipeline.v1.capture.pymupdf.profile import create_pymupdf_capture_profile
from learning_platform.pipeline.v1.contracts.claim_contracts import (
    ClaimSet,
    EvidenceCorrelationGroup,
    MaterialClaim,
)
from learning_platform.pipeline.v1.integrity import (
    ClaimEvidenceIndex,
    build_claim_evidence_index,
)
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    build_source_observation_index,
    reconcile_source_observation_index,
)
from learning_platform.pipeline.v1.mapper.archive_adapter import ArchiveToMapperAdapter
from learning_platform.pipeline.v1.mapper.canonical_document_mould import CanonicalDocumentMould
from learning_platform.pipeline.v1.specialists.tables.contracts import TablePageResult
from learning_platform.pipeline.v1.specialists.tables.reconstruction import (
    TableReconstructionInput,
    TableReconstructionSpecialist,
)
from learning_platform.pipeline.v1.specialists.tables.vertical_slice import (
    TableVerticalSliceInput,
    run_table_vertical_slice,
)
from learning_platform.pipeline.v1.specialists.text_flow import TextFlowInput, TextFlowSpecialist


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
        max_page_seconds=60.0,
        max_worker_rss_bytes=512_000_000,
        max_document_seconds=120.0,
        max_document_worker_rss_bytes=1_000_000_000,
        max_total_rss_bytes=4_000_000_000,
        max_workers=1,
        max_queue_depth=1,
        max_temp_storage_bytes=10_000_000,
        max_retries=0,
        page_chunk_size=1,
    )


def _ruled_table_pdf(path: Path) -> None:
    document = pymupdf.open()
    page = document.new_page(width=300, height=180)
    for x in (30, 150, 270):
        page.draw_line((x, 30), (x, 130), color=(0, 0, 0), width=1)
    for y in (30, 80, 130):
        page.draw_line((30, y), (270, y), color=(0, 0, 0), width=1)
    page.insert_text((45, 60), "Quantity", fontsize=10, fontname="helv")
    page.insert_text((165, 60), "Value", fontsize=10, fontname="helv")
    page.insert_text((45, 110), "Mass", fontsize=10, fontname="helv")
    page.insert_text((165, 110), "12 kg", fontsize=10, fontname="helv")
    document.save(path)
    document.close()


def test_ruled_table_is_captured_indexed_composed_and_reserved_from_text_flow(tmp_path) -> None:
    source = tmp_path / "ruled-table.pdf"
    _ruled_table_pdf(source)
    limits = _limits()
    admitted = admit_source(
        source, staging_directory=tmp_path / "admitted-source", limits=limits
    )
    capture_run = capture_pdf_to_archive(
        admitted,
        profile=create_pymupdf_capture_profile(
            limits,
            table_attempts=("baseline_default", "lines_layout_disabled"),
        ),
        archive_directory=tmp_path / "capture-archive",
    )
    archive = load_capture_archive(capture_run.archive_path)
    archive.verify()
    capture = ArchiveToMapperAdapter().to_mapper_input(archive)
    source_index = build_source_observation_index(archive)
    reconciliation = reconcile_source_observation_index(archive, source_index)
    page = capture.pages[0]

    specialist = TableReconstructionSpecialist()
    discovery = specialist.run(TableReconstructionInput(
        archive=archive,
        source_index=source_index,
        page_number=1,
        text_blocks=tuple(page.text_blocks),
        native_objects=tuple(page.native_objects),
    ))
    assert discovery.alternatives
    assert discovery.selected_candidate_ids == ()
    assert discovery.status == "partial"
    candidate = next(
        (
            item for item in discovery.alternatives
            if item.row_count == 2 and item.column_count == 2
        ),
        discovery.alternatives[0],
    )

    mould = CanonicalDocumentMould()
    sealed_a = mould.create_sealed_baseline(capture)
    mapping_b = mould.create_pipeline_document(capture)
    sealed_a_json = sealed_a.canonical_json

    table_result = run_table_vertical_slice(TableVerticalSliceInput(
        archive=archive,
        source_index=source_index,
        baseline=sealed_a,
        mapping_report=mapping_b.mapping_report,
        capture=capture,
        working_document=mapping_b.document,
        page_number=1,
        accepted_candidate_ids=(candidate.candidate_id,),
    ))

    assert candidate.row_count == 2
    assert candidate.column_count == 2
    assert [len(row) for row in candidate.rows] == [2, 2]
    assert table_result.page_result.status == "partial"
    assert table_result.page_result.inventory_reconciliation == reconciliation
    assert table_result.claim_set.claims
    assert any(item.claim_type == "table_candidate_topology" for item in table_result.claim_set.claims)
    assert any(item.claim_type == "table_cell_content_ownership" for item in table_result.claim_set.claims)
    table_claims = [
        item for item in table_result.claim_set.claims
        if item.owner == "p4.table_reconstruction"
    ]
    assert table_claims
    assert all(item.evidence_correlation_groups == () for item in table_claims)
    assert all(
        reference.independence_group_id is None
        for item in table_claims
        for reference in item.all_evidence_references
    )
    assert all(
        reference.source_observation_id is not None
        for item in table_claims
        for reference in item.all_evidence_references
    )
    table_result.claim_evidence_index.verify_binding(archive, source_index)
    claim_references = {
        reference.reference_id: reference
        for item in table_claims
        for reference in item.all_evidence_references
    }
    indexed_references = {
        item.evidence_reference_id: item
        for item in table_result.claim_evidence_index.entries
    }
    assert indexed_references.keys() == claim_references.keys()
    assert all(
        indexed_references[reference_id].source_observation_id
        == reference.source_observation_id
        for reference_id, reference in claim_references.items()
    )
    candidate_claim = next(
        item for item in table_claims if item.claim_type == "table_candidate_topology"
    )
    unsupported_group_id = "test:unsupported-layout-analysis"
    unsupported_claim = MaterialClaim.model_validate({
        **candidate_claim.model_dump(mode="python"),
        "supporting_evidence": tuple(
            reference.model_copy(update={"independence_group_id": unsupported_group_id})
            for reference in candidate_claim.supporting_evidence
        ),
        "evidence_correlation_groups": (EvidenceCorrelationGroup(
            group_id=unsupported_group_id,
            basis="same_layout_analysis",
            evidence_reference_ids=tuple(
                reference.reference_id for reference in candidate_claim.supporting_evidence
            ),
        ),),
    })
    with pytest.raises(ValueError, match="same_layout_analysis correlation is not supported"):
        build_claim_evidence_index(
            archive,
            source_index,
            ClaimSet(claims=(unsupported_claim,)),
        )
    assert TablePageResult.model_validate_json(
        table_result.page_result.model_dump_json()
    ) == table_result.page_result
    assert ClaimSet.model_validate_json(
        table_result.claim_set.model_dump_json()
    ) == table_result.claim_set
    assert ClaimEvidenceIndex.model_validate_json(
        table_result.claim_evidence_index.model_dump_json()
    ) == table_result.claim_evidence_index
    assert table_result.page_result.reconciliation is not None
    assert table_result.page_result.reconciliation.status in {"reconciled", "partial"}
    assert (
        table_result.page_result.reconciliation.slot_unit_count
        == len(table_result.page_result.slot_dispositions)
    )
    assert table_result.page_result.slot_dispositions
    assert sealed_a.verify()
    assert sealed_a.canonical_json == sealed_a_json
    tables = [
        item for item in table_result.working_document.nodes
        if item.type is ElementType.TABLE
    ]
    cells = [
        item for item in table_result.working_document.nodes
        if item.type is ElementType.TABLE_CELL
    ]
    assert len(tables) == 1
    assert isinstance(tables[0].payload, TablePayload)
    assert tables[0].payload.native_extract_comparison_only is True
    assert len(cells) == 4

    # The table specialist runs before TextFlow. Exact assigned spans are passed
    # as reservations so the paragraph specialist cannot duplicate cell content.
    text_result = TextFlowSpecialist().run(TextFlowInput(
        archive=archive,
        source_index=source_index,
        baseline=sealed_a,
        mapping_report=mapping_b.mapping_report,
        capture=capture,
        working_document=table_result.working_document,
        page_number=1,
        reserved_source_ids=table_result.reserved_text_source_ids,
    ))
    assert set(table_result.reserved_text_source_ids).issubset({
        span.source_address.stable_id
        for block in page.text_blocks for span in block.spans
    })
    table_segments = {
        source_id
        for cell in cells
        for child_id in cell.child_ids
        for child in table_result.working_document.nodes
        if child.id == child_id
        for source_id in (
            address.stable_id for address in child.source_addresses
        )
    }
    assert set(table_result.reserved_text_source_ids).issubset(table_segments)
    assert text_result.page_result.status == "partial"
    assert set(text_result.page_result.deferred_list_item_source_ids).isdisjoint(
        table_result.reserved_text_source_ids
    )
    reloaded = CanonicalDocument.model_validate_json(
        text_result.working_document.model_dump_json()
    )
    assert reloaded == text_result.working_document
    assert sealed_a.verify()
