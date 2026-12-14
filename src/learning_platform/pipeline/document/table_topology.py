"""Immutable table topology records and deterministic validation.

This module is deliberately independent from the current table builders. It
keeps physical observations separate from logical merged cells so callers can
adopt the contract without changing compatibility projections.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from enum import StrEnum

from learning_platform.pipeline.document.table_contracts import (
    ContractValidation,
    FlowAssignment,
    LogicalCoordinateCoverage,
    OwnershipScope,
    PhysicalLogicalMapping,
    SourceOwnershipAssignment,
    validate_contracts,
)


class CellState(StrEnum):
    """Observed state of a physical or logical table position."""

    OBSERVED_CONTENT = "observed_content"
    PHYSICAL_EMPTY = "physical_empty"
    MERGED_CONTINUATION = "merged_continuation"
    MISSING_GEOMETRY = "missing_geometry"
    EXTRACTION_FAILED = "extraction_failed"
    LOGICAL_ABSENCE = "logical_absence"
    GEOMETRY_UNCERTAIN = "geometry_uncertain"
    UNRESOLVED = "unresolved"


class ProvenanceKind(StrEnum):
    """Authority of a merge observation."""

    NATIVE = "native"
    INFERRED = "inferred"
    COMPATIBILITY = "compatibility"
    UNRESOLVED = "unresolved"


class TableOutcome(StrEnum):
    """Total outcome vocabulary for reconciled table structures."""

    ACCEPTED = "accepted"
    UNRESOLVED = "unresolved"
    UNSUPPORTED = "unsupported"
    DEGRADED = "degraded"
    UNVERIFIED = "unverified"
    RESOURCE_UNSAFE = "resource_unsafe"


class EvidenceKind(StrEnum):
    """Structural evidence types shared by table detector paths."""

    LATTICE = "lattice"
    RULE_INTERSECTION = "rule_intersection"
    RULE_TILE = "rule_tile"
    TEXT_ALIGNMENT = "text_alignment"
    TEXT_GUTTER = "text_gutter"
    ROW_BAND = "row_band"


@dataclass(frozen=True, slots=True)
class ConfidenceDimension:
    """One independently inspectable structural confidence dimension."""

    value: float | None = None
    evidence: tuple[str, ...] = ()
    strategies: tuple[str, ...] = ()
    unavailable_reason: str = ""

    def __post_init__(self) -> None:
        if self.value is not None and not 0.0 <= float(self.value) <= 1.0:
            raise ValueError("confidence dimension must be between 0 and 1")
        object.__setattr__(self, "value", None if self.value is None else float(self.value))
        object.__setattr__(self, "evidence", tuple(dict.fromkeys(str(x) for x in self.evidence)))
        object.__setattr__(
            self, "strategies", tuple(dict.fromkeys(str(x) for x in self.strategies))
        )


@dataclass(frozen=True, slots=True)
class ConfidenceVector:
    """Structural confidence without collapsing dimensions into one score."""

    region_confidence: ConfidenceDimension = ConfidenceDimension()
    row_confidence: ConfidenceDimension = ConfidenceDimension()
    column_confidence: ConfidenceDimension = ConfidenceDimension()
    occupancy_confidence: ConfidenceDimension = ConfidenceDimension()
    span_confidence: ConfidenceDimension = ConfidenceDimension()

    @classmethod
    def from_candidate(cls, candidate: TableCandidateEvidence) -> ConfidenceVector:
        methods = tuple(candidate.source_methods)
        base = candidate.confidence
        row_boundaries = tuple(item for item in candidate.evidence if item.axis == "y")
        column_boundaries = tuple(item for item in candidate.evidence if item.axis == "x")

        def boundary_dimension(
            items: tuple[BoundaryEvidence, ...], axis: str
        ) -> ConfidenceDimension:
            if not items:
                return ConfidenceDimension(
                    None, (), methods, f"{axis} boundary evidence unavailable"
                )
            value = sum(item.confidence for item in items) / len(items)
            return ConfidenceDimension(
                value,
                tuple(f"{item.kind.value}:{item.coordinate:g}" for item in items),
                methods,
                "",
            )

        return cls(
            region_confidence=ConfidenceDimension(
                base,
                ("candidate-region",),
                methods,
                "" if base is not None else "candidate did not provide region confidence",
            ),
            row_confidence=boundary_dimension(row_boundaries, "row"),
            column_confidence=boundary_dimension(column_boundaries, "column"),
            occupancy_confidence=ConfidenceDimension(
                None, (), methods, "occupancy evidence not supplied by detector"
            ),
            span_confidence=ConfidenceDimension(
                None, (), methods, "span evidence not supplied by detector"
            ),
        )


@dataclass(frozen=True, slots=True)
class BoundaryEvidence:
    """One immutable, source-linked boundary observation."""

    axis: str
    coordinate: float
    start: float
    end: float
    kind: EvidenceKind | str
    source_id: str | None = None
    confidence: float = 0.0

    def __post_init__(self) -> None:
        if self.axis not in {"x", "y"}:
            raise ValueError("boundary evidence axis must be 'x' or 'y'")
        if self.start > self.end:
            raise ValueError("boundary evidence interval is reversed")
        if not 0.0 <= float(self.confidence) <= 1.0:
            raise ValueError("boundary evidence confidence must be between 0 and 1")
        object.__setattr__(self, "coordinate", float(self.coordinate))
        object.__setattr__(self, "start", float(self.start))
        object.__setattr__(self, "end", float(self.end))
        object.__setattr__(self, "kind", EvidenceKind(self.kind))
        object.__setattr__(self, "confidence", float(self.confidence))

    def to_dict(self) -> dict[str, object]:
        return _serialize(self)  # type: ignore[return-value]

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))


@dataclass(frozen=True, slots=True)
class TableCandidateEvidence:
    """Detector candidate evidence before reconciliation makes it authoritative."""

    candidate_id: str
    bbox: tuple[float, float, float, float]
    evidence: tuple[BoundaryEvidence, ...] = ()
    source_methods: tuple[str, ...] = ()
    ambiguous: bool = False
    status: str = "accepted"
    rows: int = 0
    columns: int = 0
    observation_owner_id: str = ""
    configuration_fingerprint: str = ""
    source_references: tuple[str, ...] = ()
    source_assignments: tuple[tuple[str, int, int], ...] = ()
    confidence: float | None = None
    confidence_vector: ConfidenceVector = ConfidenceVector()

    def __post_init__(self) -> None:
        if len(self.bbox) != 4:
            raise ValueError("table candidate bbox must contain four coordinates")
        object.__setattr__(self, "bbox", tuple(float(value) for value in self.bbox))
        object.__setattr__(self, "evidence", tuple(self.evidence))
        object.__setattr__(self, "source_methods", tuple(dict.fromkeys(self.source_methods)))
        object.__setattr__(self, "status", str(self.status))
        object.__setattr__(self, "rows", int(self.rows))
        object.__setattr__(self, "columns", int(self.columns))
        object.__setattr__(self, "observation_owner_id", str(self.observation_owner_id))
        object.__setattr__(self, "configuration_fingerprint", str(self.configuration_fingerprint))
        object.__setattr__(self, "source_references", tuple(dict.fromkeys(self.source_references)))
        object.__setattr__(
            self,
            "source_assignments",
            tuple(
                (str(source), int(row), int(column))
                for source, row, column in self.source_assignments
            ),
        )
        if self.confidence is not None:
            object.__setattr__(self, "confidence", float(self.confidence))
        if self.confidence_vector == ConfidenceVector():
            object.__setattr__(self, "confidence_vector", ConfidenceVector.from_candidate(self))

    def to_dict(self) -> dict[str, object]:
        return _serialize(self)  # type: ignore[return-value]

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))


def candidate_from_observation(observation: Mapping[str, object]) -> TableCandidateEvidence:
    """Normalize a detector observation into immutable candidate evidence."""
    raw_bbox = observation.get("bbox")
    if not isinstance(raw_bbox, (tuple, list)) or len(raw_bbox) != 4:
        raise ValueError("table candidate observation requires a four-value bbox")
    raw_evidence = observation.get("boundary_evidence") or observation.get("evidence") or ()
    evidence = tuple(
        BoundaryEvidence(**item) for item in raw_evidence if isinstance(item, Mapping)
    )
    strategy = str(observation.get("strategy") or "unknown")
    methods = observation.get("source_methods") or (strategy,)
    candidate_id = str(observation.get("candidate_id") or "")
    if not candidate_id:
        candidate_id = f"{strategy}:{tuple(float(value) for value in raw_bbox)}"
    diagnostics = observation.get("diagnostics") or ()
    return TableCandidateEvidence(
        candidate_id=candidate_id,
        bbox=tuple(float(value) for value in raw_bbox),
        evidence=evidence,
        source_methods=tuple(str(method) for method in methods),
        ambiguous=(
            str(observation.get("status")) in {"proposed", "error"}
            or any("ambiguous" in str(item) for item in diagnostics)
        ),
        status=str(observation.get("status") or "accepted"),
        rows=int(observation.get("rows", 0) or 0),
        columns=int(observation.get("columns", 0) or 0),
        observation_owner_id=str(observation.get("observation_owner_id") or ""),
        configuration_fingerprint=str(observation.get("configuration_fingerprint") or ""),
        source_references=tuple(
            str(value) for value in (observation.get("source_references") or ())
        ),
        source_assignments=tuple(
            (str(item[0]), int(item[1]), int(item[2]))
            for item in (observation.get("source_assignments") or ())
            if isinstance(item, (tuple, list)) and len(item) == 3
        ),
        confidence=(
            None if observation.get("confidence") is None else float(observation.get("confidence"))
        ),
    )


@dataclass(frozen=True, slots=True)
class MergeProvenance:
    """Evidence describing how a merge was established."""

    kind: ProvenanceKind | str = ProvenanceKind.UNRESOLVED
    method: str = ""
    source_references: tuple[str, ...] = ()
    confidence: float | None = None
    reason: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "kind", ProvenanceKind(self.kind))
        object.__setattr__(self, "source_references", tuple(self.source_references))


@dataclass(frozen=True, slots=True)
class PhysicalTableCell:
    """One observed physical grid position."""

    row: int
    column: int
    state: CellState | str = CellState.PHYSICAL_EMPTY
    content: str | None = None
    bbox: tuple[float, float, float, float] | None = None
    source_references: tuple[str, ...] = ()
    merge_origin: tuple[int, int] | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "state", CellState(self.state))
        if self.bbox is not None:
            object.__setattr__(self, "bbox", tuple(float(value) for value in self.bbox))
        object.__setattr__(self, "source_references", tuple(self.source_references))


@dataclass(frozen=True, slots=True)
class LogicalTableCell:
    """One logical cell and its occupied rectangular grid region."""

    row: int
    column: int
    rowspan: int = 1
    colspan: int = 1
    state: CellState | str = CellState.OBSERVED_CONTENT
    content: str | None = None
    merge_origin: tuple[int, int] | None = None
    physical_cells: tuple[tuple[int, int], ...] = ()
    source_references: tuple[str, ...] = ()
    provenance: ProvenanceKind | str = ProvenanceKind.NATIVE
    confidence: float | None = None
    merge_provenance: MergeProvenance | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "state", CellState(self.state))
        object.__setattr__(self, "provenance", ProvenanceKind(self.provenance))
        object.__setattr__(
            self,
            "physical_cells",
            tuple(tuple(cell) for cell in self.physical_cells),
        )
        object.__setattr__(self, "source_references", tuple(self.source_references))


@dataclass(frozen=True, slots=True)
class TopologyFinding:
    """A stable validation or unresolved finding."""

    code: str
    message: str
    coordinates: tuple[int, ...] = ()
    unresolved: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "coordinates", tuple(int(value) for value in self.coordinates))

    def to_dict(self) -> dict[str, object]:
        return _serialize(self)  # type: ignore[return-value]


@dataclass(frozen=True, slots=True)
class TableTopology:
    """Physical observations and logical cells for one table grid."""

    rows: int
    columns: int
    cells: tuple[LogicalTableCell, ...] = ()
    physical_cells: tuple[PhysicalTableCell, ...] = ()
    status: str = "valid"
    observation_status: str = "compatibility_projection"
    findings: tuple[TopologyFinding, ...] = ()
    coordinate_dispositions: tuple[tuple[int, int, str], ...] = ()
    physical_dispositions: tuple[tuple[int, int, str], ...] = ()
    outcome: TableOutcome | str = TableOutcome.ACCEPTED
    candidate_id: str = ""
    candidate_bbox: tuple[float, float, float, float] | None = None
    evidence: tuple[BoundaryEvidence, ...] = ()
    source_methods: tuple[str, ...] = ()
    source_assignments: tuple[tuple[str, int, int], ...] = ()
    ownership_dispositions: tuple[tuple[str, str], ...] = ()
    obligations: tuple[tuple[str, str], ...] = ()
    contributing_candidate_ids: tuple[str, ...] = ()
    source_references: tuple[str, ...] = ()
    confidence_vector: ConfidenceVector = ConfidenceVector()
    continuation_origins: tuple[tuple[int, int], ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "cells", tuple(self.cells))
        object.__setattr__(self, "physical_cells", tuple(self.physical_cells))
        object.__setattr__(self, "findings", tuple(self.findings))
        object.__setattr__(self, "outcome", TableOutcome(self.outcome))
        object.__setattr__(self, "evidence", tuple(self.evidence))
        if self.candidate_bbox is not None:
            object.__setattr__(
                self, "candidate_bbox", tuple(float(value) for value in self.candidate_bbox)
            )
        object.__setattr__(self, "source_methods", tuple(dict.fromkeys(self.source_methods)))
        object.__setattr__(
            self,
            "contributing_candidate_ids",
            tuple(dict.fromkeys(str(x) for x in self.contributing_candidate_ids)),
        )
        object.__setattr__(self, "source_references", tuple(dict.fromkeys(self.source_references)))
        object.__setattr__(
            self,
            "continuation_origins",
            tuple(tuple(int(value) for value in item) for item in self.continuation_origins),
        )
        object.__setattr__(
            self,
            "source_assignments",
            tuple(
                (str(source), int(row), int(column))
                for source, row, column in self.source_assignments
            ),
        )
        object.__setattr__(
            self,
            "ownership_dispositions",
            tuple(
                (str(source), str(disposition))
                for source, disposition in self.ownership_dispositions
            ),
        )
        object.__setattr__(
            self,
            "obligations",
            tuple((str(name), str(status)) for name, status in self.obligations),
        )
        object.__setattr__(
            self,
            "coordinate_dispositions",
            tuple(tuple(item) for item in self.coordinate_dispositions),
        )
        object.__setattr__(
            self,
            "physical_dispositions",
            tuple(tuple(item) for item in self.physical_dispositions),
        )

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-compatible representation with stable ordering."""
        return _serialize(self)

    def to_json(self) -> str:
        """Return canonical JSON suitable for deterministic comparisons."""
        return json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))


@dataclass(frozen=True, slots=True)
class TopologyValidation:
    """Deterministic result of validating a table topology."""

    valid: bool
    findings: tuple[TopologyFinding, ...] = ()

    @property
    def unresolved(self) -> tuple[TopologyFinding, ...]:
        return tuple(finding for finding in self.findings if finding.unresolved)

    def to_dict(self) -> dict[str, object]:
        return _serialize(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))


def _serialize(value: object) -> object:
    if isinstance(value, StrEnum):
        return value.value
    if isinstance(value, tuple):
        return [_serialize(item) for item in value]
    if isinstance(value, list):
        return [_serialize(item) for item in value]
    if isinstance(
        value,
        (
            BoundaryEvidence,
            ConfidenceDimension,
            ConfidenceVector,
            TableCandidateEvidence,
            PhysicalTableCell,
            LogicalTableCell,
            MergeProvenance,
            TopologyFinding,
            TableTopology,
            TopologyValidation,
        ),
    ):
        return {name: _serialize(getattr(value, name)) for name in value.__dataclass_fields__}
    return value


def _finding_sort_key(finding: TopologyFinding) -> tuple[object, ...]:
    return (finding.code, finding.coordinates, finding.message, finding.unresolved)


def _rectangle(cell: LogicalTableCell) -> Iterable[tuple[int, int]]:
    for row in range(cell.row, cell.row + cell.rowspan):
        for column in range(cell.column, cell.column + cell.colspan):
            yield row, column


def _with_dispositions(topology: TableTopology) -> TableTopology:
    """Attach exhaustive source-grid and physical-observation dispositions."""
    occupied: dict[tuple[int, int], list[LogicalTableCell]] = {}
    for cell in topology.cells:
        for coordinate in _rectangle(cell):
            occupied.setdefault(coordinate, []).append(cell)
    coordinates = []
    for row in range(topology.rows):
        for column in range(topology.columns):
            owners = occupied.get((row, column), [])
            if not owners:
                disposition = "unresolved"
            elif any(owner.row == row and owner.column == column for owner in owners):
                disposition = (
                    "explicit_logical_absence"
                    if any(owner.state is CellState.LOGICAL_ABSENCE for owner in owners)
                    else "logical_cell"
                )
            else:
                disposition = "merged_continuation"
            coordinates.append((row, column, disposition))
    physical = tuple((cell.row, cell.column, cell.state.value) for cell in topology.physical_cells)
    return replace(
        topology,
        coordinate_dispositions=tuple(coordinates),
        physical_dispositions=physical,
    )


def _source_contract(
    physical_cells: tuple[PhysicalTableCell, ...],
    logical_cells: tuple[LogicalTableCell, ...],
) -> tuple[
    tuple[tuple[str, int, int], ...],
    tuple[tuple[str, str], ...],
    tuple[tuple[str, str], ...],
]:
    """Build deterministic source ownership and obligation records."""
    assignments = tuple(
        (reference, cell.row, cell.column)
        for cell in physical_cells
        for reference in cell.source_references
    )
    dispositions = tuple(
        (source, "owned") for source in dict.fromkeys(item[0] for item in assignments)
    )
    obligations = (
        ("physical_observations", "satisfied" if physical_cells else "unresolved"),
        (
            "logical_coverage",
            "unresolved"
            if any(cell.state is CellState.UNRESOLVED for cell in logical_cells)
            else "satisfied",
        ),
    )
    return assignments, dispositions, obligations


def _validate_dispositions(
    topology: TableTopology,
    findings: list[TopologyFinding],
) -> None:
    """Validate explicitly supplied conservation records.

    Hand-built compatibility test topologies may omit the records; production
    constructors populate them through ``_with_dispositions``.
    """
    if topology.coordinate_dispositions:
        expected = {
            (row, column) for row in range(topology.rows) for column in range(topology.columns)
        }
        seen: set[tuple[int, int]] = set()
        allowed = {"logical_cell", "merged_continuation", "explicit_logical_absence", "unresolved"}
        for row, column, disposition in topology.coordinate_dispositions:
            coordinate = (int(row), int(column))
            if coordinate in seen:
                findings.append(
                    TopologyFinding(
                        "duplicate_coordinate_disposition",
                        "more than one disposition claims a logical grid coordinate",
                        coordinate,
                    )
                )
            seen.add(coordinate)
            if coordinate not in expected:
                findings.append(
                    TopologyFinding(
                        "coordinate_disposition_out_of_bounds",
                        "coordinate disposition is outside the topology grid",
                        coordinate,
                    )
                )
            if disposition not in allowed:
                findings.append(
                    TopologyFinding(
                        "invalid_coordinate_disposition",
                        "unsupported logical coordinate disposition",
                        (*coordinate,),
                    )
                )
        for coordinate in sorted(expected - seen):
            findings.append(
                TopologyFinding(
                    "missing_coordinate_disposition",
                    "logical grid coordinate has no explicit disposition",
                    coordinate,
                    unresolved=True,
                )
            )
    if topology.physical_dispositions:
        expected = {(cell.row, cell.column) for cell in topology.physical_cells}
        seen: set[tuple[int, int]] = set()
        for row, column, _disposition in topology.physical_dispositions:
            coordinate = (int(row), int(column))
            if coordinate in seen:
                findings.append(
                    TopologyFinding(
                        "duplicate_physical_disposition",
                        "more than one disposition claims a physical observation",
                        coordinate,
                    )
                )
            seen.add(coordinate)
        for coordinate in sorted(expected - seen):
            findings.append(
                TopologyFinding(
                    "missing_physical_disposition",
                    "physical observation has no explicit disposition",
                    coordinate,
                    unresolved=True,
                )
            )


def _validate_reconciliation_contract(
    topology: TableTopology,
    findings: list[TopologyFinding],
) -> None:
    """Validate explicit source ownership and reconciliation obligations."""
    known_sources = {
        reference
        for cell in (*topology.physical_cells, *topology.cells)
        for reference in cell.source_references
    }
    assignments: dict[str, list[tuple[int, int]]] = {}
    for source, row, column in topology.source_assignments:
        coordinate = (row, column)
        assignments.setdefault(source, []).append(coordinate)
        if source not in known_sources:
            findings.append(
                TopologyFinding(
                    "unknown_source_assignment",
                    "source assignment references an unknown source record",
                    coordinate,
                    unresolved=True,
                )
            )
        if not _in_bounds(row, column, topology.rows, topology.columns):
            findings.append(
                TopologyFinding(
                    "source_assignment_out_of_bounds",
                    "source assignment is outside the topology grid",
                    coordinate,
                )
            )
    for _source, coordinates in sorted(assignments.items()):
        if len(set(coordinates)) > 1:
            findings.append(
                TopologyFinding(
                    "duplicate_source_assignment",
                    "one source record is assigned to multiple logical owners",
                    coordinates[0],
                )
            )

    dispositions = dict(topology.ownership_dispositions)
    for source in sorted(assignments):
        if source not in dispositions:
            findings.append(
                TopologyFinding(
                    "missing_source_ownership_disposition",
                    "source assignment has no ownership disposition",
                    (),
                    unresolved=True,
                )
            )
    allowed_dispositions = {"owned", "unassigned", "ambiguous", "unsupported"}
    for source, disposition in topology.ownership_dispositions:
        if disposition not in allowed_dispositions:
            findings.append(
                TopologyFinding(
                    "invalid_source_ownership_disposition",
                    "unsupported source ownership disposition",
                    (),
                )
            )
        if source not in known_sources:
            findings.append(
                TopologyFinding(
                    "unknown_source_ownership_disposition",
                    "ownership disposition references an unknown source record",
                    (),
                    unresolved=True,
                )
            )

    allowed_obligations = {"required", "satisfied", "unresolved", "not_applicable"}
    for _name, status in topology.obligations:
        if status not in allowed_obligations:
            findings.append(
                TopologyFinding(
                    "invalid_reconciliation_obligation",
                    "unsupported reconciliation obligation status",
                    (),
                )
            )


def table_outcome(
    topology: TableTopology,
    validation: TopologyValidation | None = None,
) -> TableOutcome:
    """Return the total canonical outcome for a reconciled topology."""
    if topology.outcome is not TableOutcome.ACCEPTED:
        return topology.outcome
    if topology.status == "unsupported":
        return TableOutcome.UNSUPPORTED
    if topology.status in {"unresolved", "degraded", "unverified", "resource_unsafe"}:
        return TableOutcome(topology.status)
    if validation is not None and not validation.valid:
        return TableOutcome.UNRESOLVED
    return TableOutcome.ACCEPTED


def validate_topology_contracts(
    topology: TableTopology,
    *,
    document_id: str = "document",
) -> ContractValidation:
    """Validate document/scope ownership and exactly-once source flow."""
    table_id = topology.candidate_id or "table:unidentified"
    scope = OwnershipScope(document_id, f"scope:{table_id}", table_id)
    mappings: list[PhysicalLogicalMapping] = []
    coverage: list[LogicalCoordinateCoverage] = []
    source_atoms: set[str] = set()
    for cell in topology.cells:
        logical_id = f"{table_id}/logical/{cell.row}.{cell.column}"
        for physical_row, physical_column in cell.physical_cells:
            physical_id = f"{table_id}/physical/{physical_row}.{physical_column}"
            mappings.append(
                PhysicalLogicalMapping(
                    mapping_id=f"{logical_id}/{physical_id}",
                    scope_id=scope.scope_id,
                    table_id=table_id,
                    physical_observation_id=physical_id,
                    logical_cell_id=logical_id,
                    role=(
                        "continuation"
                        if (physical_row, physical_column) != (cell.row, cell.column)
                        else "origin"
                    ),
                    coverage_role=cell.state.value,
                )
            )
            coverage.append(
                LogicalCoordinateCoverage(
                    coverage_id=f"{table_id}/coverage/{cell.row}.{cell.column}/{physical_row}.{physical_column}",
                    scope_id=scope.scope_id,
                    table_id=table_id,
                    row=cell.row,
                    column=cell.column,
                    state=cell.state.value,
                    logical_cell_id=logical_id,
                    physical_observation_id=physical_id,
                )
            )
        source_atoms.update(cell.source_references)
    flow = tuple(
        FlowAssignment(
            assignment_id=f"{scope.scope_id}/flow/{source}",
            document_id=document_id,
            source_atom_id=source,
            scope_id=scope.scope_id,
            representation="canonical_table",
            target_id=table_id,
        )
        for source in sorted(source_atoms)
    )
    ownership = tuple(
        SourceOwnershipAssignment(
            assignment_id=f"{scope.scope_id}/ownership/{source}",
            source_atom_id=source,
            scope_id=scope.scope_id,
            candidate_id=table_id,
            state="final",
            owner_kind="canonical_table",
        )
        for source in sorted(source_atoms)
    )
    return validate_contracts(
        scope,
        tuple(mappings),
        tuple(coverage),
        flow,
        ownership,
    )


def _candidate_group_key(candidate: TableCandidateEvidence) -> tuple[object, ...]:
    """Return the deterministic physical-region identity for one observation."""
    return (
        candidate.observation_owner_id or "unscoped",
        candidate.configuration_fingerprint,
        candidate.status,
        # Independent accepted detectors can place the same physical edge a few points
        # apart (glyph bounds versus provider cell bounds). Group by a bounded
        # ten-point region bucket, while preserving each detector's exact bbox
        # in the fused evidence and rejecting different owners/configurations.
        tuple(round(value / 10.0) for value in candidate.bbox),
    )


def _merge_dimension(dimensions: list[ConfidenceDimension]) -> ConfidenceDimension:
    values = {item.value for item in dimensions if item.value is not None}
    return ConfidenceDimension(
        value=next(iter(values)) if len(values) == 1 else None,
        evidence=tuple(sorted({item for dim in dimensions for item in dim.evidence})),
        strategies=tuple(sorted({item for dim in dimensions for item in dim.strategies})),
        unavailable_reason=(
            "conflicting detector confidence"
            if len(values) > 1
            else next(
                (item.unavailable_reason for item in dimensions if item.unavailable_reason), ""
            )
        ),
    )


def _merge_candidate_evidence(
    candidates: tuple[TableCandidateEvidence, ...],
) -> TableCandidateEvidence:
    """Fuse compatible observations without averaging or discarding lineage."""
    ordered = tuple(sorted(candidates, key=lambda item: item.candidate_id))
    row_values = {item.rows for item in ordered if item.rows > 0}
    column_values = {item.columns for item in ordered if item.columns > 0}
    source_assignments: dict[str, tuple[int, int]] = {}
    conflict = False
    for item in ordered:
        for source, row, column in item.source_assignments:
            prior = source_assignments.setdefault(source, (row, column))
            conflict = conflict or prior != (row, column)
    if len(row_values) > 1 or len(column_values) > 1 or conflict:
        status = "error"
        ambiguous = True
    else:
        status = ordered[0].status
        ambiguous = any(item.ambiguous for item in ordered)
    evidence = tuple(
        sorted(
            {item for candidate in ordered for item in candidate.evidence},
            key=lambda item: item.to_json(),
        )
    )
    methods = tuple(sorted({method for item in ordered for method in item.source_methods}))
    refs = tuple(sorted({ref for item in ordered for ref in item.source_references}))
    fused_id = (
        ordered[0].candidate_id
        if len(ordered) == 1
        else "fused:"
        + hashlib.sha256(
            json.dumps([item.candidate_id for item in ordered], sort_keys=True).encode()
        ).hexdigest()[:16]
    )
    return replace(
        ordered[0],
        candidate_id=fused_id,
        evidence=evidence,
        source_methods=methods,
        rows=max(row_values, default=0),
        columns=max(column_values, default=0),
        source_references=refs,
        source_assignments=tuple(
            (source, row, column) for source, (row, column) in sorted(source_assignments.items())
        ),
        status=status,
        ambiguous=ambiguous,
        confidence_vector=ConfidenceVector(
            region_confidence=_merge_dimension(
                [item.confidence_vector.region_confidence for item in ordered]
            ),
            row_confidence=_merge_dimension(
                [item.confidence_vector.row_confidence for item in ordered]
            ),
            column_confidence=_merge_dimension(
                [item.confidence_vector.column_confidence for item in ordered]
            ),
            occupancy_confidence=_merge_dimension(
                [item.confidence_vector.occupancy_confidence for item in ordered]
            ),
            span_confidence=_merge_dimension(
                [item.confidence_vector.span_confidence for item in ordered]
            ),
        ),
    )


def _unresolved_candidates(
    candidates: tuple[TableCandidateEvidence, ...],
    rows: int,
    columns: int,
    cells: tuple[LogicalTableCell, ...],
    physical_cells: tuple[PhysicalTableCell, ...],
    code: str,
    message: str,
) -> TableTopology:
    merged = _merge_candidate_evidence(candidates)
    return TableTopology(
        rows=rows,
        columns=columns,
        cells=cells,
        physical_cells=physical_cells,
        status="unresolved",
        outcome=TableOutcome.UNRESOLVED,
        candidate_id=merged.candidate_id,
        evidence=merged.evidence,
        source_methods=merged.source_methods,
        contributing_candidate_ids=tuple(item.candidate_id for item in candidates),
        source_references=merged.source_references,
        confidence_vector=merged.confidence_vector,
        findings=(TopologyFinding(code, message, unresolved=True),),
    )


def reconcile_table_candidates(
    candidates: tuple[TableCandidateEvidence, ...],
    *,
    rows: int,
    columns: int,
    cells: tuple[LogicalTableCell, ...] = (),
    physical_cells: tuple[PhysicalTableCell, ...] = (),
) -> TableTopology:
    """Reconcile normalized detector candidates into one topology outcome.

    Detector candidates are evidence, not canonical authority. A missing
    candidate, an ambiguous candidate set, or an alignment candidate without
    independent row and column evidence remains explicit and non-successful.
    """
    ordered = tuple(sorted(candidates, key=lambda item: item.candidate_id))
    if not ordered:
        return TableTopology(
            rows=rows,
            columns=columns,
            cells=cells,
            physical_cells=physical_cells,
            status="unverified",
            outcome=TableOutcome.UNVERIFIED,
            findings=(
                TopologyFinding(
                    "no_table_candidate",
                    "no detector candidate was available for reconciliation",
                    unresolved=True,
                ),
            ),
        )
    groups: dict[tuple[object, ...], list[TableCandidateEvidence]] = {}
    for candidate in ordered:
        groups.setdefault(_candidate_group_key(candidate), []).append(candidate)
    if len(groups) > 1:
        return _unresolved_candidates(
            ordered,
            rows,
            columns,
            cells,
            physical_cells,
            "candidate_reconciliation_conflict",
            "detector candidates belong to different source regions or configurations",
        )
    candidates_in_region = tuple(next(iter(groups.values())))
    candidate = _merge_candidate_evidence(candidates_in_region)
    if candidate.ambiguous or candidate.status in {"proposed", "error"}:
        return TableTopology(
            rows=rows,
            columns=columns,
            cells=cells,
            physical_cells=physical_cells,
            status="unresolved",
            outcome=TableOutcome.UNRESOLVED,
            candidate_id=candidate.candidate_id,
            evidence=candidate.evidence,
            source_methods=candidate.source_methods,
            contributing_candidate_ids=tuple(item.candidate_id for item in candidates_in_region),
            source_references=candidate.source_references,
            confidence_vector=candidate.confidence_vector,
            findings=(
                TopologyFinding(
                    (
                        "candidate_reconciliation_conflict"
                        if candidate.status == "error"
                        else "candidate_reconciliation_ambiguous"
                    ),
                    (
                        "detector candidates contain incompatible dimensions or ownership"
                        if candidate.status == "error"
                        else "detector candidates do not establish one authoritative structure"
                    ),
                    unresolved=True,
                ),
            ),
        )

    has_row_evidence = any(
        item.axis == "y" or item.kind is EvidenceKind.ROW_BAND for item in candidate.evidence
    )
    has_column_evidence = any(
        item.axis == "x"
        or item.kind
        in {
            EvidenceKind.TEXT_ALIGNMENT,
            EvidenceKind.TEXT_GUTTER,
            EvidenceKind.RULE_TILE,
        }
        for item in candidate.evidence
    )
    if "alignment" in candidate.source_methods and not (has_row_evidence and has_column_evidence):
        return TableTopology(
            rows=rows,
            columns=columns,
            cells=cells,
            physical_cells=physical_cells,
            status="unresolved",
            outcome=TableOutcome.UNRESOLVED,
            candidate_id=candidate.candidate_id,
            evidence=candidate.evidence,
            source_methods=candidate.source_methods,
            contributing_candidate_ids=tuple(item.candidate_id for item in candidates_in_region),
            source_references=candidate.source_references,
            confidence_vector=candidate.confidence_vector,
            findings=(
                TopologyFinding(
                    "insufficient_alignment_evidence",
                    "alignment candidates require independent row and column evidence",
                    unresolved=True,
                ),
            ),
        )

    source_assignments, ownership_dispositions, obligations = _source_contract(
        physical_cells,
        cells,
    )
    topology = TableTopology(
        rows=candidate.rows or rows,
        columns=candidate.columns or columns,
        cells=cells,
        physical_cells=physical_cells,
        candidate_id=candidate.candidate_id,
        evidence=candidate.evidence,
        source_methods=candidate.source_methods,
        source_assignments=source_assignments,
        ownership_dispositions=ownership_dispositions,
        obligations=obligations,
        contributing_candidate_ids=tuple(item.candidate_id for item in candidates_in_region),
        source_references=candidate.source_references,
        confidence_vector=candidate.confidence_vector,
    )
    validation = validate_table_topology(topology)
    return replace(
        topology,
        status="valid" if validation.valid else "unresolved",
        outcome=TableOutcome.ACCEPTED if validation.valid else TableOutcome.UNRESOLVED,
        findings=validation.findings,
    )


def _validate_cell_evidence(
    *,
    state: CellState,
    content: str | None,
    confidence: float | None,
    coordinate: tuple[int, int],
    findings: list[TopologyFinding],
    cell_kind: str,
    source_references: tuple[str, ...] = (),
    require_source_reference: bool = False,
    require_content: bool = False,
) -> None:
    """Validate extraction, content, confidence and source evidence independently."""
    has_content = bool(str(content or "").strip())
    if require_content and state is CellState.OBSERVED_CONTENT and not has_content:
        findings.append(TopologyFinding(
            f"{cell_kind}_content_missing",
            "cell is marked as observed content but contains no extracted text",
            coordinate,
            unresolved=True,
        ))
    if state is CellState.PHYSICAL_EMPTY and has_content:
        findings.append(TopologyFinding(
            f"{cell_kind}_empty_has_content",
            "cell is marked physically empty but contains extracted text",
            coordinate,
        ))
    if state is CellState.EXTRACTION_FAILED:
        findings.append(TopologyFinding(
            f"{cell_kind}_extraction_failed",
            "cell text extraction failed",
            coordinate,
            unresolved=True,
        ))
    if require_content and state is CellState.MISSING_GEOMETRY:
        findings.append(TopologyFinding(
            f"{cell_kind}_geometry_missing",
            "cell content or ownership has no usable geometry",
            coordinate,
            unresolved=True,
        ))
    if require_content and state is CellState.GEOMETRY_UNCERTAIN:
        findings.append(TopologyFinding(
            f"{cell_kind}_geometry_uncertain",
            "cell geometry is explicitly uncertain",
            coordinate,
            unresolved=True,
        ))
    if confidence is not None:
        try:
            value = float(confidence)
            valid_confidence = math.isfinite(value) and 0.0 <= value <= 1.0
        except (TypeError, ValueError):
            valid_confidence = False
        if not valid_confidence:
            findings.append(TopologyFinding(
                f"{cell_kind}_confidence_invalid",
                "cell confidence must be a finite value between zero and one",
                coordinate,
            ))
    if require_source_reference and state is CellState.OBSERVED_CONTENT and not source_references:
        findings.append(TopologyFinding(
            f"{cell_kind}_source_reference_missing",
            "native observed cell content has no source reference",
            coordinate,
            unresolved=True,
        ))


def validate_table_topology(topology: TableTopology) -> TopologyValidation:
    """Validate bounds, ownership, merges, overlaps, and unresolved evidence.

    The validator is pure. Findings are sorted by a stable key, so equivalent
    input records produce byte-identical validation output regardless of their
    input ordering.
    """
    findings: list[TopologyFinding] = list(topology.findings)
    rows, columns = topology.rows, topology.columns

    _validate_dispositions(topology, findings)
    _validate_reconciliation_contract(topology, findings)

    if rows < 1:
        findings.append(TopologyFinding("invalid_dimensions", "rows must be positive", (rows,)))
    if columns < 1:
        findings.append(
            TopologyFinding(
                "invalid_dimensions",
                "columns must be positive",
                (columns,),
            )
        )

    physical_by_coordinate: dict[tuple[int, int], list[int]] = {}
    for index, physical_cell in enumerate(topology.physical_cells):
        coordinate = (physical_cell.row, physical_cell.column)
        physical_by_coordinate.setdefault(coordinate, []).append(index)
        if not _in_bounds(physical_cell.row, physical_cell.column, rows, columns):
            findings.append(
                TopologyFinding(
                    "physical_out_of_bounds",
                    "physical cell is outside the topology grid",
                    (physical_cell.row, physical_cell.column),
                )
            )
        if physical_cell.bbox is not None and len(physical_cell.bbox) != 4:
            findings.append(
                TopologyFinding(
                    "invalid_geometry",
                    "physical cell bbox must contain four coordinates",
                    (physical_cell.row, physical_cell.column),
                )
            )
        elif physical_cell.bbox is not None and (
            physical_cell.bbox[0] > physical_cell.bbox[2]
            or physical_cell.bbox[1] > physical_cell.bbox[3]
        ):
            findings.append(
                TopologyFinding(
                    "invalid_geometry",
                    "physical cell bbox has reversed bounds",
                    (physical_cell.row, physical_cell.column),
                )
        )
        _validate_cell_evidence(
            state=CellState(physical_cell.state),
            content=physical_cell.content,
            confidence=None,
            coordinate=coordinate,
            findings=findings,
            cell_kind="physical_cell",
            source_references=physical_cell.source_references,
            require_source_reference=topology.observation_status == "native_observed",
            require_content=topology.observation_status == "native_observed",
        )
        if physical_cell.state is CellState.UNRESOLVED:
            findings.append(
                TopologyFinding(
                    "unresolved_physical_cell",
                    "physical cell state is unresolved",
                    coordinate,
                    unresolved=True,
                )
            )
        _validate_physical_merge_origin(physical_cell, rows, columns, findings)

    for coordinate, indexes in sorted(physical_by_coordinate.items()):
        if len(indexes) > 1:
            findings.append(
                TopologyFinding(
                    "duplicate_physical_coordinate",
                    "more than one physical cell claims the same grid position",
                    coordinate,
                )
            )

    logical_by_origin: dict[tuple[int, int], list[int]] = {}
    for index, logical_cell in enumerate(topology.cells):
        logical_by_origin.setdefault((logical_cell.row, logical_cell.column), []).append(index)
    occupied: dict[tuple[int, int], list[int]] = {}
    physical_owners: dict[tuple[int, int], list[int]] = {}
    for index, logical_cell in enumerate(topology.cells):
        origin = (logical_cell.row, logical_cell.column)
        _validate_cell_evidence(
            state=CellState(logical_cell.state),
            content=logical_cell.content,
            confidence=logical_cell.confidence,
            coordinate=origin,
            findings=findings,
            cell_kind="logical_cell",
            source_references=logical_cell.source_references,
            require_source_reference=(
                topology.observation_status == "native_observed"
                and logical_cell.provenance is ProvenanceKind.NATIVE
            ),
            require_content=topology.observation_status == "native_observed",
        )
        if logical_cell.rowspan < 1 or logical_cell.colspan < 1:
            findings.append(
                TopologyFinding(
                    "invalid_span",
                    "logical cell spans must be positive",
                    (logical_cell.row, logical_cell.column),
                )
            )
        for coordinate in _rectangle(logical_cell):
            occupied.setdefault(coordinate, []).append(index)
            if not _in_bounds(*coordinate, rows, columns):
                findings.append(
                    TopologyFinding(
                        "logical_out_of_bounds",
                        "logical cell occupies a position outside the topology grid",
                        coordinate,
                    )
                )
        if logical_cell.state is CellState.UNRESOLVED:
            findings.append(
                TopologyFinding(
                    "unresolved_logical_cell",
                    "logical cell state is unresolved",
                    origin,
                    unresolved=True,
                )
            )
        _validate_logical_merge_origin(logical_cell, logical_by_origin, rows, columns, findings)
        for coordinate in logical_cell.physical_cells:
            if len(coordinate) != 2:
                findings.append(
                    TopologyFinding(
                        "invalid_physical_reference",
                        "physical cell references must contain row and column",
                        origin,
                    )
                )
                continue
            physical_coordinate = (coordinate[0], coordinate[1])
            physical_owners.setdefault(physical_coordinate, []).append(index)
            if not _in_bounds(*physical_coordinate, rows, columns):
                findings.append(
                    TopologyFinding(
                        "physical_reference_out_of_bounds",
                        "logical cell references a position outside the topology grid",
                        physical_coordinate,
                    )
                )

    for coordinate, owners in sorted(physical_owners.items()):
        if len(owners) > 1:
            findings.append(
                TopologyFinding(
                    "duplicate_physical_ownership",
                    "more than one logical cell owns the same physical position",
                    coordinate,
                )
            )
        if topology.physical_cells and coordinate not in physical_by_coordinate:
            findings.append(
                TopologyFinding(
                    "unknown_physical_reference",
                    "logical cell references an unobserved physical position",
                    coordinate,
                    unresolved=True,
                )
            )

    for coordinate, owners in sorted(occupied.items()):
        if len(owners) < 2:
            continue
        if all(
            _is_valid_continuation(topology.cells[index], coordinate, topology.cells)
            for index in owners
        ):
            continue
        findings.append(
            TopologyFinding(
                "overlapping_logical_cells",
                "logical cell regions overlap",
                coordinate,
            )
        )

    ordered_findings = tuple(sorted(findings, key=_finding_sort_key))
    return TopologyValidation(valid=not ordered_findings, findings=ordered_findings)


def topology_from_legacy_grid(
    cells: list[list[str]],
    *,
    row_count: int | None = None,
    column_count: int | None = None,
    colspans: tuple[tuple[int, int, int], ...] = (),
    rowspans: tuple[tuple[int, int, int], ...] = (),
    provenance: ProvenanceKind | str = ProvenanceKind.COMPATIBILITY,
    cell_source_references: dict[tuple[int, int], tuple[str, ...]] | None = None,
    cell_bboxes: dict[tuple[int, int], tuple[float, float, float, float]] | None = None,
    candidate_id: str = "",
    evidence: tuple[BoundaryEvidence, ...] = (),
    source_methods: tuple[str, ...] = ("legacy_grid",),
    candidate_bbox: tuple[float, float, float, float] | None = None,
    continuation_origins: tuple[tuple[int, int], ...] = (),
) -> TableTopology:
    """Adapt grid fields while retaining optional source-linked observations.

    Compatibility callers may omit the optional maps; in that case the
    adapter preserves the existing no-evidence semantics instead of inventing
    references or geometry.
    """
    rows = int(row_count or len(cells))
    columns = int(column_count or max((len(row) for row in cells), default=0))
    physical: list[PhysicalTableCell] = []
    for row in range(rows):
        values = cells[row] if row < len(cells) else []
        for column in range(columns):
            value = str(values[column] or "") if column < len(values) else ""
            physical.append(
                PhysicalTableCell(
                    row=row,
                    column=column,
                    state=(
                        CellState.OBSERVED_CONTENT if value.strip() else CellState.PHYSICAL_EMPTY
                    ),
                    content=value,
                    bbox=(cell_bboxes or {}).get((row, column)),
                    source_references=(cell_source_references or {}).get((row, column), ()),
                )
            )
    colspan_map = {(row, column): width for row, column, width in colspans if width > 1}
    rowspan_map = {(row, column): height for row, column, height in rowspans if height > 1}
    cells_out: list[LogicalTableCell] = []
    covered: set[tuple[int, int]] = set()
    for row in range(rows):
        for column in range(columns):
            if (row, column) in covered:
                continue
            colspan = colspan_map.get((row, column), 1)
            rowspan = rowspan_map.get((row, column), 1)
            occupied = tuple(
                (r, c) for r in range(row, row + rowspan) for c in range(column, column + colspan)
            )
            covered.update(occupied[1:])
            value = cells[row][column] if row < len(cells) and column < len(cells[row]) else ""
            cells_out.append(
                LogicalTableCell(
                    row=row,
                    column=column,
                    rowspan=rowspan,
                    colspan=colspan,
                    state=(
                        CellState.OBSERVED_CONTENT
                        if str(value or "").strip()
                        else CellState.PHYSICAL_EMPTY
                    ),
                    content=str(value or ""),
                    physical_cells=occupied,
                    source_references=tuple(
                        dict.fromkeys(
                            reference
                            for coordinate in occupied
                            for reference in (cell_source_references or {}).get(coordinate, ())
                        )
                    ),
                    provenance=provenance,
                    merge_provenance=(
                        MergeProvenance(
                            kind=provenance,
                            method="legacy_grid_span",
                            reason="compatibility span projection",
                        )
                        if rowspan > 1 or colspan > 1
                        else None
                    ),
                )
            )
    physical_cells = tuple(physical)
    logical_cells = tuple(cells_out)
    source_assignments, ownership_dispositions, obligations = _source_contract(
        physical_cells,
        logical_cells,
    )
    topology = _with_dispositions(
        TableTopology(
            rows=rows,
            columns=columns,
            cells=logical_cells,
            physical_cells=physical_cells,
            candidate_id=candidate_id,
            candidate_bbox=candidate_bbox,
            evidence=evidence,
            source_methods=source_methods,
            source_assignments=source_assignments,
            ownership_dispositions=ownership_dispositions,
            obligations=obligations,
            continuation_origins=continuation_origins,
        )
    )
    validation = validate_table_topology(topology)
    return TableTopology(
        rows=rows,
        columns=columns,
        cells=topology.cells,
        physical_cells=topology.physical_cells,
        status="valid" if validation.valid else "unresolved",
        observation_status="compatibility_projection",
        findings=validation.findings,
        coordinate_dispositions=topology.coordinate_dispositions,
        physical_dispositions=topology.physical_dispositions,
        outcome=(TableOutcome.ACCEPTED if validation.valid else TableOutcome.UNRESOLVED),
        candidate_id=topology.candidate_id,
        candidate_bbox=topology.candidate_bbox,
        evidence=topology.evidence,
        source_methods=topology.source_methods,
        source_assignments=topology.source_assignments,
        ownership_dispositions=topology.ownership_dispositions,
        obligations=topology.obligations,
        continuation_origins=continuation_origins,
    )


def topology_from_native_table(
    table: object,
    *,
    compatibility_colspans: tuple[tuple[int, int, int], ...] = (),
    compatibility_rowspans: tuple[tuple[int, int, int], ...] = (),
    candidate_id: str = "",
    evidence: tuple[BoundaryEvidence, ...] = (),
    source_methods: tuple[str, ...] = ("native_table",),
    candidate_bbox: tuple[float, float, float, float] | None = None,
) -> TableTopology:
    """Build topology from captured physical cells without inventing merges."""
    rows = int(getattr(table, "row_count", 0) or 0)
    columns = int(getattr(table, "column_count", 0) or 0)
    raw_cells = tuple(getattr(table, "cells", ()) or ())
    physical: list[PhysicalTableCell] = []
    for raw in raw_cells:
        status = str(getattr(raw, "status", "unresolved"))
        state = {
            "extracted": CellState.OBSERVED_CONTENT,
            "empty_source_cell": CellState.PHYSICAL_EMPTY,
            "no_extractable_text": CellState.PHYSICAL_EMPTY,
            "extraction_failed": CellState.EXTRACTION_FAILED,
            "geometry_inferred": CellState.MISSING_GEOMETRY,
        }.get(status, CellState.UNRESOLVED)
        references = tuple(
            reference.stable_id for reference in (getattr(raw, "source_references", ()) or ())
        )
        physical.append(
            PhysicalTableCell(
                row=int(getattr(raw, "row_index", 0)),
                column=int(getattr(raw, "column_index", 0)),
                state=state,
                content=getattr(raw, "extracted_text", None),
                bbox=getattr(raw, "bbox", None),
                source_references=references,
                merge_origin=getattr(raw, "merge_origin", None),
            )
        )
    physical_by_coordinate = {(cell.row, cell.column): cell for cell in physical}
    cells_out: list[LogicalTableCell] = []
    for row in range(rows):
        for column in range(columns):
            physical_cell = physical_by_coordinate.get((row, column))
            if physical_cell is None:
                cells_out.append(
                    LogicalTableCell(
                        row=row,
                        column=column,
                        state=CellState.UNRESOLVED,
                        content=None,
                        physical_cells=((row, column),),
                        provenance=ProvenanceKind.UNRESOLVED,
                        merge_provenance=MergeProvenance(
                            kind=ProvenanceKind.UNRESOLVED,
                            method="native_table_gap",
                            reason="no captured physical cell at coordinate",
                        ),
                    )
                )
                continue
            is_merged = physical_cell.merge_origin is not None or (
                physical_cell.state is CellState.MERGED_CONTINUATION
            )
            cells_out.append(
                LogicalTableCell(
                    row=row,
                    column=column,
                    state=physical_cell.state,
                    content=physical_cell.content,
                    merge_origin=physical_cell.merge_origin,
                    physical_cells=((row, column),),
                    source_references=physical_cell.source_references,
                    provenance=(ProvenanceKind.NATIVE if is_merged else ProvenanceKind.NATIVE),
                    merge_provenance=(
                        MergeProvenance(
                            kind=ProvenanceKind.NATIVE,
                            method="captured-merge-origin",
                            source_references=physical_cell.source_references,
                        )
                        if is_merged
                        else None
                    ),
                )
            )
    findings: list[TopologyFinding] = []
    if compatibility_colspans or compatibility_rowspans:
        findings.append(
            TopologyFinding(
                "compatibility-spans-not-native",
                "resolved span proposals were retained separately and not asserted as native merges",
                unresolved=True,
            )
        )
    physical_cells = tuple(physical)
    logical_cells = tuple(cells_out)
    source_assignments, ownership_dispositions, obligations = _source_contract(
        physical_cells,
        logical_cells,
    )
    topology = _with_dispositions(
        TableTopology(
            rows=rows,
            columns=columns,
            cells=logical_cells,
            physical_cells=physical_cells,
            observation_status="native_observed",
            findings=tuple(findings),
            candidate_id=candidate_id,
            candidate_bbox=(candidate_bbox or getattr(table, "bbox", None)),
            evidence=evidence,
            source_methods=source_methods,
            source_assignments=source_assignments,
            ownership_dispositions=ownership_dispositions,
            obligations=obligations,
        )
    )
    validation = validate_table_topology(topology)
    return TableTopology(
        rows=rows,
        columns=columns,
        cells=topology.cells,
        physical_cells=topology.physical_cells,
        status="valid" if validation.valid else "unresolved",
        observation_status="native_observed",
        findings=validation.findings,
        coordinate_dispositions=topology.coordinate_dispositions,
        physical_dispositions=topology.physical_dispositions,
        outcome=(TableOutcome.ACCEPTED if validation.valid else TableOutcome.UNRESOLVED),
        candidate_id=topology.candidate_id,
        candidate_bbox=topology.candidate_bbox,
        evidence=topology.evidence,
        source_methods=topology.source_methods,
        source_assignments=topology.source_assignments,
        ownership_dispositions=topology.ownership_dispositions,
        obligations=topology.obligations,
    )


def _in_bounds(row: int, column: int, rows: int, columns: int) -> bool:
    return 0 <= row < rows and 0 <= column < columns


def _validate_physical_merge_origin(
    cell: PhysicalTableCell,
    rows: int,
    columns: int,
    findings: list[TopologyFinding],
) -> None:
    if cell.state is CellState.MERGED_CONTINUATION and cell.merge_origin is None:
        findings.append(
            TopologyFinding(
                "invalid_merge_origin",
                "merged continuation has no merge origin",
                (cell.row, cell.column),
            )
        )
    if cell.merge_origin == (cell.row, cell.column):
        findings.append(
            TopologyFinding(
                "invalid_merge_origin",
                "a physical continuation cannot be its own merge origin",
                (cell.row, cell.column),
            )
        )
    if cell.merge_origin is not None and not _in_bounds(*cell.merge_origin, rows, columns):
        findings.append(
            TopologyFinding(
                "invalid_merge_origin",
                "merge origin is outside the topology grid",
                tuple(cell.merge_origin),
            )
        )


def _validate_logical_merge_origin(
    cell: LogicalTableCell,
    logical_by_origin: dict[tuple[int, int], list[int]],
    rows: int,
    columns: int,
    findings: list[TopologyFinding],
) -> None:
    if cell.merge_origin is None:
        return
    if not _in_bounds(*cell.merge_origin, rows, columns):
        findings.append(
            TopologyFinding(
                "invalid_merge_origin",
                "merge origin is outside the topology grid",
                tuple(cell.merge_origin),
            )
        )
        return
    if cell.merge_origin == (cell.row, cell.column):
        if cell.rowspan == 1 and cell.colspan == 1:
            findings.append(
                TopologyFinding(
                    "invalid_merge_origin",
                    "a non-merged logical cell cannot be its own merge origin",
                    (cell.row, cell.column),
                )
            )
        return
    if cell.merge_origin not in logical_by_origin:
        findings.append(
            TopologyFinding(
                "invalid_merge_origin",
                "merge origin does not identify a logical cell origin",
                tuple(cell.merge_origin),
            )
        )


def _is_valid_continuation(
    cell: LogicalTableCell,
    coordinate: tuple[int, int],
    cells: tuple[LogicalTableCell, ...],
) -> bool:
    if cell.state is not CellState.MERGED_CONTINUATION or cell.merge_origin is None:
        return False
    if cell.merge_origin == (cell.row, cell.column):
        return False
    for candidate in cells:
        if (candidate.row, candidate.column) != cell.merge_origin:
            continue
        return coordinate in set(_rectangle(candidate))
    return False


# Short aliases keep the contract easy to discover without duplicating models.
PhysicalCell = PhysicalTableCell
LogicalCell = LogicalTableCell
