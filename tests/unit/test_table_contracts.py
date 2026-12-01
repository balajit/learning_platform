"""Phase 2 contract-closure vectors for document-wide table ownership."""

from learning_platform.pipeline.document.table_contracts import (
    ContractOutcome,
    FlowAssignment,
    LogicalCoordinateCoverage,
    OwnershipScope,
    PhysicalLogicalMapping,
    RequiredEvidence,
    SourceOwnershipAssignment,
    contract_outcome,
    stable_id,
    validate_contracts,
)


def _scope() -> OwnershipScope:
    return OwnershipScope("doc-1", "scope-1", "table-1")


def _mapping() -> PhysicalLogicalMapping:
    return PhysicalLogicalMapping(
        mapping_id=stable_id("mapping", "scope-1", "physical-1", "logical-1"),
        scope_id="scope-1",
        table_id="table-1",
        physical_observation_id="physical-1",
        logical_cell_id="logical-1",
        role="origin",
        coverage_role="represented",
    )


def test_clean_scope_has_exactly_once_flow_and_bidirectional_coverage() -> None:
    mapping = _mapping()
    flow = FlowAssignment(
        assignment_id=stable_id("flow", "doc-1", "atom-1"),
        document_id="doc-1",
        source_atom_id="atom-1",
        scope_id="scope-1",
        representation="canonical_table",
        target_id="table-1/logical-1",
    )
    coverage = LogicalCoordinateCoverage(
        coverage_id=stable_id("coverage", "scope-1", 0, 0),
        scope_id="scope-1",
        table_id="table-1",
        row=0,
        column=0,
        state="observed_content",
        logical_cell_id="logical-1",
        physical_observation_id="physical-1",
    )
    validation = validate_contracts(_scope(), (mapping,), (coverage,), (flow,))

    assert validation.valid
    assert (
        contract_outcome(
            validation,
            RequiredEvidence(True, True, True, True, True),
        )
        is ContractOutcome.ACCEPTED
    )


def test_duplicate_flow_and_cross_scope_mapping_are_rejected() -> None:
    flow = tuple(
        FlowAssignment(
            assignment_id=f"flow-{index}",
            document_id="doc-1",
            source_atom_id="atom-1",
            scope_id="scope-1",
            representation="ordinary_flow",
            target_id=f"flow/{index}",
        )
        for index in range(2)
    )
    mapping = PhysicalLogicalMapping(
        mapping_id="mapping-cross-scope",
        scope_id="other-scope",
        table_id="table-1",
        physical_observation_id="physical-1",
        logical_cell_id="logical-1",
        role="origin",
        coverage_role="represented",
    )

    validation = validate_contracts(_scope(), (mapping,), flow=flow)

    assert not validation.valid
    assert {item.code for item in validation.findings} >= {
        "mapping_scope_mismatch",
        "flow_cardinality_violation",
    }


def test_ownership_lineage_rejects_wrong_parent_and_cycles() -> None:
    ownership = (
        SourceOwnershipAssignment(
            "a1", "atom-1", "scope-1", "candidate-1", "provisional", "table"
        ),
        SourceOwnershipAssignment(
            "a2", "atom-2", "scope-1", "candidate-1", "reconciled", "table", "a1"
        ),
        SourceOwnershipAssignment(
            "a3", "atom-1", "scope-1", "candidate-1", "final", "table", "a3"
        ),
    )

    validation = validate_contracts(_scope(), ownership=ownership)

    assert not validation.valid
    assert {item.code for item in validation.findings} >= {
        "invalid_prior_assignment",
        "ownership_lineage_cycle",
    }


def test_required_evidence_outcomes_are_fail_closed() -> None:
    validation = validate_contracts(_scope())
    incomplete = RequiredEvidence(False, True, True, True, True)
    unverified = RequiredEvidence(True, True, False, True, True)

    assert contract_outcome(validation, incomplete) is ContractOutcome.ACCEPTED_UNRESOLVED
    assert contract_outcome(validation, unverified) is ContractOutcome.DEGRADED
    assert (
        contract_outcome(validation, incomplete, resource_unsafe=True)
        is ContractOutcome.RESOURCE_UNSAFE
    )
