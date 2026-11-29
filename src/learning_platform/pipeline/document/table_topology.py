"""Immutable table topology records and deterministic validation.

This module is deliberately independent from the current table builders. It
keeps physical observations separate from logical merged cells so callers can
adopt the contract without changing compatibility projections.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable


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

    def __post_init__(self) -> None:
        object.__setattr__(self, "cells", tuple(self.cells))
        object.__setattr__(self, "physical_cells", tuple(self.physical_cells))
        object.__setattr__(self, "findings", tuple(self.findings))
        object.__setattr__(self, "coordinate_dispositions",
                           tuple(tuple(item) for item in self.coordinate_dispositions))
        object.__setattr__(self, "physical_dispositions",
                           tuple(tuple(item) for item in self.physical_dispositions))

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
    if isinstance(value, (PhysicalTableCell, LogicalTableCell, MergeProvenance,
                          TopologyFinding, TableTopology, TopologyValidation)):
        return {
            name: _serialize(getattr(value, name))
            for name in value.__dataclass_fields__
        }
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
    physical = tuple(
        (cell.row, cell.column, cell.state.value)
        for cell in topology.physical_cells
    )
    return replace(
        topology,
        coordinate_dispositions=tuple(coordinates),
        physical_dispositions=physical,
    )


def _validate_dispositions(
    topology: TableTopology,
    findings: list[TopologyFinding],
) -> None:
    """Validate explicitly supplied conservation records.

    Hand-built compatibility test topologies may omit the records; production
    constructors populate them through ``_with_dispositions``.
    """
    if topology.coordinate_dispositions:
        expected = {(row, column)
                    for row in range(topology.rows)
                    for column in range(topology.columns)}
        seen: set[tuple[int, int]] = set()
        allowed = {"logical_cell", "merged_continuation",
                   "explicit_logical_absence", "unresolved"}
        for row, column, disposition in topology.coordinate_dispositions:
            coordinate = (int(row), int(column))
            if coordinate in seen:
                findings.append(TopologyFinding(
                    "duplicate_coordinate_disposition",
                    "more than one disposition claims a logical grid coordinate",
                    coordinate,
                ))
            seen.add(coordinate)
            if coordinate not in expected:
                findings.append(TopologyFinding(
                    "coordinate_disposition_out_of_bounds",
                    "coordinate disposition is outside the topology grid",
                    coordinate,
                ))
            if disposition not in allowed:
                findings.append(TopologyFinding(
                    "invalid_coordinate_disposition",
                    "unsupported logical coordinate disposition",
                    (*coordinate, ),
                ))
        for coordinate in sorted(expected - seen):
            findings.append(TopologyFinding(
                "missing_coordinate_disposition",
                "logical grid coordinate has no explicit disposition",
                coordinate,
                unresolved=True,
            ))
    if topology.physical_dispositions:
        expected = {(cell.row, cell.column) for cell in topology.physical_cells}
        seen: set[tuple[int, int]] = set()
        for row, column, _disposition in topology.physical_dispositions:
            coordinate = (int(row), int(column))
            if coordinate in seen:
                findings.append(TopologyFinding(
                    "duplicate_physical_disposition",
                    "more than one disposition claims a physical observation",
                    coordinate,
                ))
            seen.add(coordinate)
        for coordinate in sorted(expected - seen):
            findings.append(TopologyFinding(
                "missing_physical_disposition",
                "physical observation has no explicit disposition",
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

    if rows < 1:
        findings.append(TopologyFinding("invalid_dimensions", "rows must be positive", (rows,)))
    if columns < 1:
        findings.append(TopologyFinding(
            "invalid_dimensions",
            "columns must be positive",
            (columns,),
        ))

    physical_by_coordinate: dict[tuple[int, int], list[int]] = {}
    for index, cell in enumerate(topology.physical_cells):
        coordinate = (cell.row, cell.column)
        physical_by_coordinate.setdefault(coordinate, []).append(index)
        if not _in_bounds(cell.row, cell.column, rows, columns):
            findings.append(TopologyFinding(
                "physical_out_of_bounds",
                "physical cell is outside the topology grid",
                (cell.row, cell.column),
            ))
        if cell.bbox is not None and len(cell.bbox) != 4:
            findings.append(TopologyFinding(
                "invalid_geometry",
                "physical cell bbox must contain four coordinates",
                (cell.row, cell.column),
            ))
        elif cell.bbox is not None and (
            cell.bbox[0] > cell.bbox[2] or cell.bbox[1] > cell.bbox[3]
        ):
            findings.append(TopologyFinding(
                "invalid_geometry",
                "physical cell bbox has reversed bounds",
                (cell.row, cell.column),
            ))
        if cell.state is CellState.UNRESOLVED:
            findings.append(TopologyFinding(
                "unresolved_physical_cell",
                "physical cell state is unresolved",
                coordinate,
                unresolved=True,
            ))
        _validate_physical_merge_origin(cell, rows, columns, findings)

    for coordinate, indexes in sorted(physical_by_coordinate.items()):
        if len(indexes) > 1:
            findings.append(TopologyFinding(
                "duplicate_physical_coordinate",
                "more than one physical cell claims the same grid position",
                coordinate,
            ))

    logical_by_origin: dict[tuple[int, int], list[int]] = {}
    for index, cell in enumerate(topology.cells):
        logical_by_origin.setdefault((cell.row, cell.column), []).append(index)
    occupied: dict[tuple[int, int], list[int]] = {}
    physical_owners: dict[tuple[int, int], list[int]] = {}
    for index, cell in enumerate(topology.cells):
        origin = (cell.row, cell.column)
        if cell.rowspan < 1 or cell.colspan < 1:
            findings.append(TopologyFinding(
                "invalid_span",
                "logical cell spans must be positive",
                (cell.row, cell.column),
            ))
        for coordinate in _rectangle(cell):
            occupied.setdefault(coordinate, []).append(index)
            if not _in_bounds(*coordinate, rows, columns):
                findings.append(TopologyFinding(
                    "logical_out_of_bounds",
                    "logical cell occupies a position outside the topology grid",
                    coordinate,
                ))
        if cell.state is CellState.UNRESOLVED:
            findings.append(TopologyFinding(
                "unresolved_logical_cell",
                "logical cell state is unresolved",
                origin,
                unresolved=True,
            ))
        _validate_logical_merge_origin(cell, logical_by_origin, rows, columns, findings)
        for coordinate in cell.physical_cells:
            if len(coordinate) != 2:
                findings.append(TopologyFinding(
                    "invalid_physical_reference",
                    "physical cell references must contain row and column",
                    origin,
                ))
                continue
            physical_owners.setdefault(tuple(coordinate), []).append(index)
            if not _in_bounds(*coordinate, rows, columns):
                findings.append(TopologyFinding(
                    "physical_reference_out_of_bounds",
                    "logical cell references a position outside the topology grid",
                    tuple(coordinate),
                ))

    for coordinate, owners in sorted(physical_owners.items()):
        if len(owners) > 1:
            findings.append(TopologyFinding(
                "duplicate_physical_ownership",
                "more than one logical cell owns the same physical position",
                coordinate,
            ))
        if topology.physical_cells and coordinate not in physical_by_coordinate:
            findings.append(TopologyFinding(
                "unknown_physical_reference",
                "logical cell references an unobserved physical position",
                coordinate,
                unresolved=True,
            ))

    for coordinate, owners in sorted(occupied.items()):
        if len(owners) < 2:
            continue
        if all(_is_valid_continuation(topology.cells[index], coordinate, topology.cells)
               for index in owners):
            continue
        findings.append(TopologyFinding(
            "overlapping_logical_cells",
            "logical cell regions overlap",
            coordinate,
        ))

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
            physical.append(PhysicalTableCell(
                row=row,
                column=column,
                state=(CellState.OBSERVED_CONTENT if value.strip()
                       else CellState.PHYSICAL_EMPTY),
                content=value,
                bbox=(cell_bboxes or {}).get((row, column)),
                source_references=(cell_source_references or {}).get(
                    (row, column), ()),
            ))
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
                (r, c)
                for r in range(row, row + rowspan)
                for c in range(column, column + colspan)
            )
            covered.update(occupied[1:])
            value = cells[row][column] if row < len(cells) and column < len(cells[row]) else ""
            cells_out.append(LogicalTableCell(
                row=row,
                column=column,
                rowspan=rowspan,
                colspan=colspan,
                state=(CellState.OBSERVED_CONTENT if str(value or "").strip()
                       else CellState.PHYSICAL_EMPTY),
                content=str(value or ""),
                physical_cells=occupied,
                source_references=tuple(dict.fromkeys(
                    reference
                    for coordinate in occupied
                    for reference in (cell_source_references or {}).get(
                        coordinate, ())
                )),
                provenance=provenance,
                merge_provenance=(MergeProvenance(
                    kind=provenance,
                    method="legacy_grid_span",
                    reason="compatibility span projection",
                ) if rowspan > 1 or colspan > 1 else None),
            ))
    topology = _with_dispositions(TableTopology(
        rows=rows,
        columns=columns,
        cells=tuple(cells_out),
        physical_cells=tuple(physical),
    ))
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
    )


def topology_from_native_table(
    table: object,
    *,
    compatibility_colspans: tuple[tuple[int, int, int], ...] = (),
    compatibility_rowspans: tuple[tuple[int, int, int], ...] = (),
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
            reference.stable_id
            for reference in (getattr(raw, "source_references", ()) or ())
        )
        physical.append(PhysicalTableCell(
            row=int(getattr(raw, "row_index", 0)),
            column=int(getattr(raw, "column_index", 0)),
            state=state,
            content=getattr(raw, "extracted_text", None),
            bbox=getattr(raw, "bbox", None),
            source_references=references,
            merge_origin=getattr(raw, "merge_origin", None),
        ))
    physical_by_coordinate = {(cell.row, cell.column): cell for cell in physical}
    cells_out: list[LogicalTableCell] = []
    for row in range(rows):
        for column in range(columns):
            physical_cell = physical_by_coordinate.get((row, column))
            if physical_cell is None:
                cells_out.append(LogicalTableCell(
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
                ))
                continue
            is_merged = physical_cell.merge_origin is not None or (
                physical_cell.state is CellState.MERGED_CONTINUATION
            )
            cells_out.append(LogicalTableCell(
                row=row,
                column=column,
                state=physical_cell.state,
                content=physical_cell.content,
                merge_origin=physical_cell.merge_origin,
                physical_cells=((row, column),),
                source_references=physical_cell.source_references,
                provenance=(ProvenanceKind.NATIVE if is_merged else ProvenanceKind.NATIVE),
                merge_provenance=(MergeProvenance(
                    kind=ProvenanceKind.NATIVE,
                    method="captured-merge-origin",
                    source_references=physical_cell.source_references,
                ) if is_merged else None),
            ))
    findings: list[TopologyFinding] = []
    if compatibility_colspans or compatibility_rowspans:
        findings.append(TopologyFinding(
            "compatibility-spans-not-native",
            "resolved span proposals were retained separately and not asserted as native merges",
            unresolved=True,
        ))
    topology = _with_dispositions(TableTopology(
        rows=rows,
        columns=columns,
        cells=tuple(cells_out),
        physical_cells=tuple(physical),
        findings=tuple(findings),
    ))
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
        findings.append(TopologyFinding(
            "invalid_merge_origin",
            "merged continuation has no merge origin",
            (cell.row, cell.column),
        ))
    if cell.merge_origin == (cell.row, cell.column):
        findings.append(TopologyFinding(
            "invalid_merge_origin",
            "a physical continuation cannot be its own merge origin",
            (cell.row, cell.column),
        ))
    if cell.merge_origin is not None and not _in_bounds(*cell.merge_origin, rows, columns):
        findings.append(TopologyFinding(
            "invalid_merge_origin",
            "merge origin is outside the topology grid",
            tuple(cell.merge_origin),
        ))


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
        findings.append(TopologyFinding(
            "invalid_merge_origin",
            "merge origin is outside the topology grid",
            tuple(cell.merge_origin),
        ))
        return
    if cell.merge_origin == (cell.row, cell.column):
        if cell.rowspan == 1 and cell.colspan == 1:
            findings.append(TopologyFinding(
                "invalid_merge_origin",
                "a non-merged logical cell cannot be its own merge origin",
                (cell.row, cell.column),
            ))
        return
    if cell.merge_origin not in logical_by_origin:
        findings.append(TopologyFinding(
            "invalid_merge_origin",
            "merge origin does not identify a logical cell origin",
            tuple(cell.merge_origin),
        ))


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
