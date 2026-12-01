"""Reconciliation-wide table ownership and flow contracts.

These records are deliberately independent from detector models. They provide
the document/scope identity and exactly-once validation needed when multiple
table candidates compete for the same source atoms.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from enum import StrEnum


class ContractOutcome(StrEnum):
    ACCEPTED = "accepted"
    ACCEPTED_UNRESOLVED = "accepted_unresolved"
    DEGRADED = "degraded"
    REJECTED = "rejected"
    UNSUPPORTED = "unsupported"
    RESOURCE_UNSAFE = "resource_unsafe"


class FlowRepresentation(StrEnum):
    CANONICAL_TABLE = "canonical_table"
    ORDINARY_FLOW = "ordinary_flow"
    EMPTY = "empty"
    ABSENT = "absent"
    EXCLUDED = "excluded"
    UNRESOLVED = "unresolved"
    FAILED = "failed"
    EXTRACTION_FAILURE = "extraction_failure"
    UNSUPPORTED = "unsupported"


class OwnershipState(StrEnum):
    PROVISIONAL = "provisional"
    RECONCILED = "reconciled"
    FINAL = "final"


@dataclass(frozen=True, slots=True)
class OwnershipScope:
    document_id: str
    scope_id: str
    table_id: str


@dataclass(frozen=True, slots=True)
class PhysicalLogicalMapping:
    mapping_id: str
    scope_id: str
    table_id: str
    physical_observation_id: str
    logical_cell_id: str
    role: str
    coverage_role: str


@dataclass(frozen=True, slots=True)
class LogicalCoordinateCoverage:
    coverage_id: str
    scope_id: str
    table_id: str
    row: int
    column: int
    state: str
    logical_cell_id: str
    physical_observation_id: str | None = None


@dataclass(frozen=True, slots=True)
class FlowAssignment:
    assignment_id: str
    document_id: str
    source_atom_id: str
    scope_id: str
    representation: FlowRepresentation | str
    target_id: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "representation", FlowRepresentation(self.representation))


@dataclass(frozen=True, slots=True)
class SourceOwnershipAssignment:
    assignment_id: str
    source_atom_id: str
    scope_id: str
    candidate_id: str | None
    state: OwnershipState | str
    owner_kind: str
    prior_assignment_id: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "state", OwnershipState(self.state))


@dataclass(frozen=True, slots=True)
class RequiredEvidence:
    conservation_complete: bool
    required_evidence_complete: bool
    source_verified: bool
    shadow_agrees: bool
    qualification_consistent: bool
    unresolved_positions: int = 0


@dataclass(frozen=True, slots=True)
class ContractFinding:
    code: str
    message: str
    source_atom_id: str = ""
    scope_id: str = ""


@dataclass(frozen=True, slots=True)
class ContractValidation:
    valid: bool
    findings: tuple[ContractFinding, ...] = ()


@dataclass(frozen=True, slots=True)
class DocumentSourceAtom:
    """Authoritative source-atom universe entry for document reconciliation."""

    source_atom_id: str
    page_number: int
    category: str


@dataclass(frozen=True, slots=True)
class DocumentFlowValidation:
    """Exactly-once final disposition validation for a complete document."""

    valid: bool
    findings: tuple[ContractFinding, ...] = ()
    dispositions: tuple[FlowAssignment, ...] = ()


def inventory_from_document_extraction(evidence: object) -> tuple[DocumentSourceAtom, ...]:
    """Build the legacy all-reference inventory from captured page facets.

    This remains available for compatibility and diagnostics. Production
    exactly-once text ownership uses ``text_run_inventory_from_document_extraction``
    below so aggregate and derived evidence cannot become terminal atoms.
    """
    atoms: dict[str, DocumentSourceAtom] = {}

    def visit(value: object, page_number: int, category: str) -> None:
        reference = getattr(value, "source_reference", None)
        stable = getattr(reference, "stable_id", "")
        if stable:
            atoms[stable] = DocumentSourceAtom(stable, page_number, category)
        fields = getattr(type(value), "model_fields", None)
        field_names = (
            tuple(fields) if fields else tuple(vars(value)) if hasattr(value, "__dict__") else ()
        )
        for field_name in field_names:
            if field_name in {"source_reference", "span_reference", "resource_reference"}:
                continue
            child = getattr(value, field_name, None)
            if isinstance(child, (tuple, list)):
                for item in child:
                    visit(item, page_number, field_name)
            elif child is not None and hasattr(type(child), "model_fields"):
                visit(child, page_number, field_name)

    for page in getattr(evidence, "pages", ()) or ():
        page_number = int(getattr(page, "page_number", 0) or 0)
        page_reference = getattr(page, "stable_id", "")
        if page_reference:
            atoms[page_reference] = DocumentSourceAtom(page_reference, page_number, "page")
        visit(page, page_number, "page")
    return tuple(atoms[key] for key in sorted(atoms))


def text_run_inventory_from_document_extraction(
    evidence: object,
) -> tuple[DocumentSourceAtom, ...]:
    """Build the authoritative terminal inventory for captured text runs.

    A text run is the only terminal text-content atom. Its containing page,
    block, and line, plus its character and word projections, are evidence
    relationships rather than additional ownership units.
    """
    atoms: dict[str, DocumentSourceAtom] = {}
    for page in getattr(evidence, "pages", ()) or ():
        page_number = int(getattr(page, "page_number", 0) or 0)
        for block in getattr(page, "text_blocks", ()) or ():
            for line in getattr(block, "lines", ()) or ():
                for span in getattr(line, "spans", ()) or ():
                    reference = getattr(span, "source_reference", None)
                    stable = getattr(reference, "stable_id", "")
                    if stable:
                        atoms[stable] = DocumentSourceAtom(stable, page_number, "text_run")
    return tuple(atoms[key] for key in sorted(atoms))


def stable_id(prefix: str, *parts: object) -> str:
    payload = json.dumps(parts, sort_keys=True, separators=(",", ":"))
    return f"{prefix}:{hashlib.sha256(payload.encode()).hexdigest()[:16]}"


def validate_document_flow(
    document_id: str,
    inventory: tuple[DocumentSourceAtom, ...],
    assignments: tuple[FlowAssignment, ...],
    *,
    target_ids: set[str] | None = None,
) -> DocumentFlowValidation:
    """Validate the complete source universe, not merely caller-supplied rows."""
    findings: list[ContractFinding] = []
    expected = {item.source_atom_id for item in inventory}
    if len(expected) != len(inventory):
        findings.append(
            ContractFinding(
                "duplicate_source_atom_inventory",
                "authoritative source inventory contains duplicate atom identity",
            )
        )
    grouped: dict[str, list[FlowAssignment]] = {}
    assignment_ids: set[str] = set()
    for item in assignments:
        grouped.setdefault(item.source_atom_id, []).append(item)
        if item.assignment_id in assignment_ids:
            findings.append(
                ContractFinding(
                    "duplicate_assignment_id",
                    "flow assignment ID is duplicated",
                    item.source_atom_id,
                    item.scope_id,
                )
            )
        assignment_ids.add(item.assignment_id)
        if item.document_id != document_id:
            findings.append(
                ContractFinding(
                    "flow_document_mismatch",
                    "flow assignment belongs to another document",
                    item.source_atom_id,
                    item.scope_id,
                )
            )
        if item.scope_id != "document":
            findings.append(
                ContractFinding(
                    "flow_scope_mismatch",
                    "flow assignment is outside document scope",
                    item.source_atom_id,
                    item.scope_id,
                )
            )
        if target_ids is not None and item.target_id not in target_ids:
            findings.append(
                ContractFinding(
                    "flow_target_not_found",
                    "flow assignment target does not exist",
                    item.source_atom_id,
                    item.scope_id,
                )
            )
    for atom in sorted(expected):
        rows = grouped.get(atom, [])
        if len(rows) == 0:
            findings.append(
                ContractFinding(
                    "source_atom_unaccounted",
                    "source atom has no final disposition",
                    atom,
                )
            )
        elif len(rows) > 1:
            findings.append(
                ContractFinding(
                    "source_atom_multiple_dispositions",
                    "source atom has multiple final dispositions",
                    atom,
                )
            )
    for atom in sorted(set(grouped) - expected):
        findings.append(
            ContractFinding(
                "source_atom_not_in_inventory",
                "assignment references unknown source atom",
                atom,
            )
        )
    return DocumentFlowValidation(
        valid=not findings,
        findings=tuple(findings),
        dispositions=tuple(
            sorted(assignments, key=lambda item: (item.source_atom_id, item.assignment_id))
        ),
    )


def validate_contracts(
    scope: OwnershipScope,
    mappings: tuple[PhysicalLogicalMapping, ...] = (),
    coverage: tuple[LogicalCoordinateCoverage, ...] = (),
    flow: tuple[FlowAssignment, ...] = (),
    ownership: tuple[SourceOwnershipAssignment, ...] = (),
) -> ContractValidation:
    findings: list[ContractFinding] = []
    scope_ids = {scope.scope_id}
    mapping_ids: set[str] = set()
    physical_ids: set[str] = set()
    logical_ids: set[str] = set()
    for mapping in mappings:
        if mapping.scope_id not in scope_ids or mapping.table_id != scope.table_id:
            findings.append(
                ContractFinding(
                    "mapping_scope_mismatch",
                    "mapping is outside the ownership scope",
                    scope_id=mapping.scope_id,
                )
            )
        if mapping.mapping_id in mapping_ids:
            findings.append(ContractFinding("duplicate_mapping_id", "mapping ID is duplicated"))
        mapping_ids.add(mapping.mapping_id)
        physical_ids.add(mapping.physical_observation_id)
        logical_ids.add(mapping.logical_cell_id)
    coverage_ids: set[str] = set()
    for item in coverage:
        if item.scope_id not in scope_ids or item.table_id != scope.table_id:
            findings.append(
                ContractFinding(
                    "coverage_scope_mismatch",
                    "coverage is outside the ownership scope",
                    scope_id=item.scope_id,
                )
            )
        if item.coverage_id in coverage_ids:
            findings.append(ContractFinding("duplicate_coverage_id", "coverage ID is duplicated"))
        coverage_ids.add(item.coverage_id)
        if item.logical_cell_id not in logical_ids:
            findings.append(
                ContractFinding(
                    "coverage_unknown_logical_cell",
                    "coverage references an unknown logical cell",
                    scope_id=item.scope_id,
                )
            )
        if (
            item.physical_observation_id is not None
            and item.physical_observation_id not in physical_ids
        ):
            findings.append(
                ContractFinding(
                    "coverage_unknown_physical_observation",
                    "coverage references an unknown physical observation",
                    scope_id=item.scope_id,
                )
            )
    by_atom: dict[str, list[FlowAssignment]] = {}
    for item in flow:
        if item.document_id != scope.document_id or item.scope_id not in scope_ids:
            findings.append(
                ContractFinding(
                    "flow_scope_mismatch",
                    "flow assignment is outside the document scope",
                    item.source_atom_id,
                    item.scope_id,
                )
            )
        by_atom.setdefault(item.source_atom_id, []).append(item)
    for atom, assignments in by_atom.items():
        if len(assignments) != 1:
            findings.append(
                ContractFinding(
                    "flow_cardinality_violation",
                    "source atom must have exactly one flow assignment",
                    atom,
                )
            )
    ownership_by_id = {item.assignment_id: item for item in ownership}
    for item in ownership:
        if item.scope_id not in scope_ids:
            findings.append(
                ContractFinding(
                    "ownership_scope_mismatch",
                    "ownership assignment is outside the scope",
                    item.source_atom_id,
                    item.scope_id,
                )
            )
        if item.prior_assignment_id is not None:
            parent = ownership_by_id.get(item.prior_assignment_id)
            if parent is None:
                findings.append(
                    ContractFinding(
                        "missing_prior_assignment",
                        "ownership lineage parent is missing",
                        item.source_atom_id,
                        item.scope_id,
                    )
                )
            elif parent.source_atom_id != item.source_atom_id or parent.scope_id != item.scope_id:
                findings.append(
                    ContractFinding(
                        "invalid_prior_assignment",
                        "ownership lineage crosses source or scope",
                        item.source_atom_id,
                        item.scope_id,
                    )
                )
    for item in ownership:
        seen: set[str] = set()
        current = item
        while current.prior_assignment_id is not None:
            if current.assignment_id in seen:
                findings.append(
                    ContractFinding(
                        "ownership_lineage_cycle",
                        "ownership lineage contains a cycle",
                        item.source_atom_id,
                        item.scope_id,
                    )
                )
                break
            seen.add(current.assignment_id)
            parent = ownership_by_id.get(current.prior_assignment_id)
            if parent is None:
                break
            current = parent
    return ContractValidation(valid=not findings, findings=tuple(findings))


def contract_outcome(
    validation: ContractValidation,
    evidence: RequiredEvidence,
    *,
    unsupported: bool = False,
    resource_unsafe: bool = False,
) -> ContractOutcome:
    """Apply the documented outcome precedence after all contract checks."""
    if resource_unsafe:
        return ContractOutcome.RESOURCE_UNSAFE
    if unsupported:
        return ContractOutcome.UNSUPPORTED
    if not validation.valid:
        return ContractOutcome.REJECTED
    if not evidence.qualification_consistent or not evidence.shadow_agrees:
        return ContractOutcome.REJECTED
    if not evidence.source_verified or not evidence.required_evidence_complete:
        return ContractOutcome.DEGRADED
    if not evidence.conservation_complete:
        return ContractOutcome.ACCEPTED_UNRESOLVED
    return ContractOutcome.ACCEPTED
