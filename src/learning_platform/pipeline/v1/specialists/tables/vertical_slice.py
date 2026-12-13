"""Integrated P4 table vertical slice: archive/P2 evidence through canonical B."""
from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel

from learning_platform.models.v1.document import CanonicalDocument, SourceAddress
from learning_platform.pipeline.v1.capture.archive import CaptureArchive
from learning_platform.pipeline.v1.contracts.claim_contracts import ClaimSet
from learning_platform.pipeline.v1.integrity import ClaimEvidenceIndex
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    InventoryReconciliationResult,
    SourceObservationEntry,
    SourceObservationIndex,
    SourceObservationResolver,
    reconcile_source_observation_index,
)
from learning_platform.pipeline.v1.mapper.archive_adapter import ArchiveToMapperAdapter
from learning_platform.pipeline.v1.mapper.canonical_document_mould import SealedCanonicalDocument
from learning_platform.pipeline.v1.mapper.pdfmapperpmp_to_cd_mapper import (
    BaselineMappingReport,
    CapturedTextBlock,
    CapturedTextSpan,
    CaptureObservationDocument,
)
from learning_platform.pipeline.v1.specialists.tables.claims import build_table_claims
from learning_platform.pipeline.v1.specialists.tables.composer import (
    TableComposer,
    TableCompositionInput,
)
from learning_platform.pipeline.v1.specialists.tables.contracts import (
    TableLogicalGroup,
    TablePageResult,
)
from learning_platform.pipeline.v1.specialists.tables.reconstruction import (
    TableReconstructionInput,
    TableReconstructionSpecialist,
)


@dataclass(frozen=True, slots=True)
class TableVerticalSliceInput:
    archive: CaptureArchive
    source_index: SourceObservationIndex
    baseline: SealedCanonicalDocument
    mapping_report: BaselineMappingReport
    capture: CaptureObservationDocument
    working_document: CanonicalDocument
    page_number: int
    accepted_candidate_ids: tuple[str, ...] = ()
    logical_groups: tuple[TableLogicalGroup, ...] = ()


@dataclass(frozen=True, slots=True)
class TableVerticalSliceResult:
    page_result: TablePageResult
    working_document: CanonicalDocument
    reserved_text_source_ids: tuple[str, ...]
    inventory_reconciliation: InventoryReconciliationResult
    claim_set: ClaimSet
    claim_evidence_index: ClaimEvidenceIndex


def run_table_vertical_slice(
    inputs: TableVerticalSliceInput,
) -> TableVerticalSliceResult:
    """Validate the A/archive/P2 boundary, analyze, compose, and revalidate B."""
    if not inputs.baseline.verify():
        raise ValueError("sealed CanonicalDocument A failed integrity verification")
    if inputs.source_index.archive_id != inputs.archive.archive_id:
        raise ValueError("P2 source index belongs to another capture archive")
    if inputs.mapping_report.archive_id != inputs.archive.archive_id:
        raise ValueError("baseline mapping report belongs to another capture archive")
    if inputs.mapping_report.source_sha256 != inputs.archive.manifest.source_identity.sha256:
        raise ValueError("baseline mapping report source digest differs from the archive")
    if inputs.baseline.load_mapping_report() != inputs.mapping_report:
        raise ValueError("mapping report differs from the sealed baseline report")
    archive_capture = ArchiveToMapperAdapter().to_mapper_input(inputs.archive)
    if archive_capture != inputs.capture:
        raise ValueError("specialist capture input differs from the verified sealed archive")

    baseline_document = inputs.baseline.load_document()
    if baseline_document.document_id != inputs.working_document.document_id:
        raise ValueError("CanonicalDocument A and B must share logical document identity")
    if inputs.working_document.document_id != inputs.capture.document_id:
        raise ValueError("working CanonicalDocument B belongs to another document")
    extraction = inputs.working_document.metadata.extraction
    if extraction is None or extraction.archive_id != inputs.archive.archive_id:
        raise ValueError("working CanonicalDocument B is not bound to this capture archive")

    pages = [item for item in inputs.capture.pages if item.page_number == inputs.page_number]
    if len(pages) != 1:
        raise ValueError(f"capture must contain exactly one page {inputs.page_number}")
    page = pages[0]

    inventory_reconciliation = reconcile_source_observation_index(
        inputs.archive, inputs.source_index
    )
    resolved = SourceObservationResolver().resolve_entries(
        inputs.archive, inputs.source_index
    )
    mapping_by_source = {
        item.source_reference_id: item for item in inputs.mapping_report.observations
    }

    def verify_source(
        source_address: SourceAddress,
        model_type: type[BaseModel],
        expected: BaseModel,
    ) -> SourceObservationEntry:
        matches = [
            item for item in inputs.source_index.entries
            if item.reference_kind == "source_address"
            and item.source_address is not None
            and item.source_address.stable_id == source_address.stable_id
        ]
        if len(matches) != 1:
            raise ValueError(
                f"P2 must contain exactly one source entry for {source_address.stable_id}"
            )
        values = resolved.get(matches[0].identity_key)
        if values is None:
            raise ValueError(f"P2 resolver did not return {matches[0].identity_key}")
        records = [
            value for value in values
            if isinstance(value, dict) and isinstance(value.get("source_address"), dict)
        ]
        if len(records) != 1:
            raise ValueError(f"source {source_address.stable_id} did not resolve to one record")
        actual = model_type.model_validate(records[0])
        if actual != expected:
            raise ValueError(f"P2-resolved source differs from captured source {source_address.stable_id}")
        return matches[0]

    for block in page.text_blocks:
        verify_source(block.source_address, CapturedTextBlock, block)
        for span in block.spans:
            verify_source(span.source_address, CapturedTextSpan, span)
            mapping = mapping_by_source.get(span.source_address.stable_id)
            expected_disposition = (
                "intentionally_excluded" if not span.text else "unsupported_by_mapping_contract"
            )
            if mapping is None or mapping.disposition != expected_disposition:
                raise ValueError(
                    f"baseline mapping report does not account for table text source "
                    f"{span.source_address.stable_id}"
                )
    for native in page.native_objects:
        verify_source(native.source_address, type(native), native)
    specialist = TableReconstructionSpecialist()
    proposal = specialist.probe(inputs.source_index, inputs.page_number)
    has_table_collection = any(
        item.reference_kind == "facet_collection"
        and item.scope_kind == "page"
        and item.page_number == inputs.page_number
        and item.facet_name == "tables"
        for item in inputs.source_index.entries
    )
    if has_table_collection and proposal.status in {
        "applicable", "not_applicable", "unavailable",
    }:
        page_result = specialist.run(TableReconstructionInput(
            archive=inputs.archive,
            source_index=inputs.source_index,
            page_number=inputs.page_number,
            text_blocks=tuple(page.text_blocks),
            native_objects=tuple(page.native_objects),
            accepted_candidate_ids=inputs.accepted_candidate_ids,
            logical_groups=inputs.logical_groups,
        ))
    else:
        page_result = TablePageResult(
            page_number=inputs.page_number,
            status=proposal.status,
            findings=(),
            topology_findings=proposal.reasons,
        )
    page_result = page_result.model_copy(update={
        "inventory_reconciliation": inventory_reconciliation,
    })
    composition = TableComposer().compose(TableCompositionInput(
        page_result=page_result,
        working_document=inputs.working_document,
        baseline=inputs.baseline,
        text_blocks=tuple(page.text_blocks),
        native_objects=tuple(page.native_objects),
        mapping_report=inputs.mapping_report,
    ))
    if not inputs.baseline.verify():
        raise ValueError("CanonicalDocument A changed during the P4 table vertical slice")
    claim_set, claim_evidence_index = build_table_claims(
        archive=inputs.archive,
        source_index=inputs.source_index,
        page_result=composition.page_result,
        working_document=composition.working_document,
    )
    claim_evidence_index.verify_binding(inputs.archive, inputs.source_index)
    return TableVerticalSliceResult(
        page_result=composition.page_result,
        working_document=composition.working_document,
        reserved_text_source_ids=composition.reserved_text_source_ids,
        inventory_reconciliation=inventory_reconciliation,
        claim_set=claim_set,
        claim_evidence_index=claim_evidence_index,
    )
