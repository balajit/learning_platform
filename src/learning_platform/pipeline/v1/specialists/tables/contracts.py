"""Typed intermediate contracts for the P4 table vertical slice."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from learning_platform.pipeline.v1.inventory.source_observation_index import (
    InventoryReconciliationResult,
)
from learning_platform.pipeline.v1.specialists.contracts import PageSpecialistResult


class TableEdgeSupport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    edge: Literal["top", "right", "bottom", "left"]
    status: Literal["supported", "partially_supported", "native_candidate_only", "unsupported", "unresolved"]
    coverage_ratio: float | None = Field(default=None, ge=0, le=1)
    source_ids: tuple[str, ...] = ()
    reason: str = Field(min_length=1)
    coordinate_space: Literal["page", "component_local", "unresolved"] = "page"


class TableRegionComponent(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    component_id: str = Field(min_length=1)
    page_number: int = Field(ge=1)
    bounds: tuple[float, float, float, float] | None = None
    coordinate_space: str = "mupdf-top-left-y-down-unrotated"
    local_rotation_degrees: float | None = None
    alignment_source_ids: tuple[str, ...] = ()
    alignment_axes: tuple[Literal["vertical_columns", "horizontal_rows"], ...] = ()
    edge_support: tuple[TableEdgeSupport, ...]

    @model_validator(mode="after")
    def validate_edges(self) -> TableRegionComponent:
        expected = {"top", "right", "bottom", "left"}
        if {item.edge for item in self.edge_support} != expected:
            raise ValueError("each table component requires independent support for all four edges")
        if self.bounds is not None:
            x0, y0, x1, y1 = self.bounds
            if x1 < x0 or y1 < y0:
                raise ValueError("table component bounds must be ordered")
        return self


class TableCellSlot(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    slot_id: str = Field(min_length=1)
    row_index: int = Field(ge=0)
    column_index: int = Field(ge=0)
    state: Literal["geometry", "empty_geometry", "missing_none", "covered_by_span"]
    bounds: tuple[float, float, float, float] | None = None
    row_span: int = Field(default=1, ge=1)
    column_span: int = Field(default=1, ge=1)
    source_cell_index: int | None = Field(default=None, ge=0)
    covered_by_slot_id: str | None = None

    @model_validator(mode="after")
    def validate_slot_geometry(self) -> TableCellSlot:
        if self.state == "geometry" and self.bounds is None:
            raise ValueError("geometry slot requires bounds")
        if self.state in {"missing_none", "covered_by_span"} and self.bounds is not None:
            raise ValueError("missing or span-covered slot cannot invent geometry")
        if self.state == "covered_by_span" and not self.covered_by_slot_id:
            raise ValueError("span-covered slots require the merged-cell origin slot")
        if self.state != "covered_by_span" and self.covered_by_slot_id is not None:
            raise ValueError("only span-covered slots can reference a merged-cell origin")
        return self


class TableContentAssignment(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    source_id: str = Field(min_length=1)
    source_kind: str = Field(min_length=1)
    candidate_id: str = Field(min_length=1)
    cell_slot_id: str | None = None
    candidate_cell_slot_ids: tuple[str, ...] = ()
    status: Literal["assigned", "unassigned", "ambiguous", "outside_region", "geometry_unavailable"]
    evidence: tuple[str, ...] = ()


class TableSlotDisposition(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    candidate_id: str = Field(min_length=1)
    slot_id: str = Field(min_length=1)
    disposition: Literal[
        "emitted", "missing_none", "covered_by_span", "alternative_not_selected",
        "unresolved", "unsupported", "failed",
    ]
    canonical_target_ids: tuple[str, ...] = ()
    covered_by_slot_id: str | None = None
    reason: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_target(self) -> TableSlotDisposition:
        if self.disposition == "emitted" and not self.canonical_target_ids:
            raise ValueError("emitted table slots require a canonical cell target")
        if self.disposition != "emitted" and self.canonical_target_ids:
            raise ValueError("non-emitted table slots cannot have canonical targets")
        if self.disposition == "covered_by_span" and not self.covered_by_slot_id:
            raise ValueError("span-covered slots require the origin slot identity")
        if self.disposition != "covered_by_span" and self.covered_by_slot_id is not None:
            raise ValueError("only span-covered slots can reference a covering slot")
        return self


class TableCellCompleteness(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    cell_slot_id: str = Field(min_length=1)
    modality_status: dict[str, Literal["complete", "partial", "unavailable", "not_applicable"]]
    unresolved_source_ids: tuple[str, ...] = ()
    discrepancy_codes: tuple[str, ...] = ()


class TableTopologyAlternative(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    candidate_id: str = Field(min_length=1)
    attempt_id: str = Field(min_length=1)
    attempt_family: Literal["baseline", "alternate", "union", "derived", "parameter_probe"]
    table_index: int = Field(ge=0)
    region: TableRegionComponent
    row_count: int | None = Field(default=None, ge=0)
    column_count: int | None = Field(default=None, ge=0)
    rows: tuple[tuple[TableCellSlot, ...], ...]
    flattened_cells: tuple[Any, ...] = ()
    native_extract_projection: Any = None
    header: dict[str, Any] | None = None
    header_rows: dict[str, Any] = Field(default_factory=dict)
    section_rows: dict[str, Any] = Field(default_factory=dict)
    placements: dict[str, Any] = Field(default_factory=dict)
    markdown_projection: dict[str, Any] = Field(default_factory=dict)
    html_projection: dict[str, Any] = Field(default_factory=dict)
    content_assignments: tuple[TableContentAssignment, ...] = ()
    slot_dispositions: tuple[TableSlotDisposition, ...] = ()
    completeness: tuple[TableCellCompleteness, ...] = ()

    @model_validator(mode="after")
    def validate_row_positions(self) -> TableTopologyAlternative:
        for row_index, row in enumerate(self.rows):
            if any(slot.row_index != row_index for slot in row):
                raise ValueError("cell row indexes must preserve native row positions")
            if len({slot.column_index for slot in row}) != len(row):
                raise ValueError("a native row cannot contain duplicate column indexes")
        return self


class TableLogicalGroup(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    logical_table_id: str = Field(min_length=1)
    candidate_ids: tuple[str, ...] = Field(min_length=2)
    relationship: str = Field(min_length=1)
    evidence: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_candidates(self) -> TableLogicalGroup:
        if len(set(self.candidate_ids)) != len(self.candidate_ids):
            raise ValueError("logical table group cannot repeat a component candidate")
        return self


class TableReconciliationReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    baseline_document_id: str = Field(min_length=1)
    page_number: int = Field(ge=1)
    status: Literal["reconciled", "partial", "failed"]
    source_unit_count: int = Field(ge=0)
    represented_source_count: int = Field(ge=0)
    unresolved_source_count: int = Field(ge=0)
    slot_unit_count: int = Field(ge=0)
    emitted_slot_count: int = Field(ge=0)
    missing_slot_count: int = Field(ge=0)
    covered_slot_count: int = Field(ge=0)
    alternative_slot_count: int = Field(ge=0)
    unresolved_slot_count: int = Field(ge=0)
    canonical_output_count: int = Field(ge=0)
    findings: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_counts(self) -> TableReconciliationReport:
        if self.represented_source_count + self.unresolved_source_count != self.source_unit_count:
            raise ValueError("table source reconciliation counts do not balance")
        if (
            self.emitted_slot_count + self.missing_slot_count
            + self.covered_slot_count + self.alternative_slot_count
            + self.unresolved_slot_count != self.slot_unit_count
        ):
            raise ValueError("table slot reconciliation counts exceed declared slot units")
        return self


class TablePageResult(PageSpecialistResult):
    specialist_id: str = "table_reconstruction"
    specialist_version: str = "1.0"
    status: Literal[
        "completed", "partial", "not_applicable", "unavailable", "unsupported",
        "not_implemented", "failed",
    ]
    attempt_collection_id: str | None = None
    attempts: tuple[dict[str, Any], ...] = ()
    alternatives: tuple[TableTopologyAlternative, ...] = ()
    selected_candidate_ids: tuple[str, ...] = ()
    logical_groups: tuple[TableLogicalGroup, ...] = ()
    reserved_text_source_ids: tuple[str, ...] = ()
    slot_dispositions: tuple[TableSlotDisposition, ...] = ()
    topology_findings: tuple[str, ...] = ()
    inventory_reconciliation: InventoryReconciliationResult | None = None
    reconciliation: TableReconciliationReport | None = None
    composition_applied: bool = False

    @model_validator(mode="after")
    def validate_page_accounting(self) -> TablePageResult:
        candidate_ids = {item.candidate_id for item in self.alternatives}
        if len(candidate_ids) != len(self.alternatives):
            raise ValueError("table page result cannot repeat candidate identities")
        if len(set(self.selected_candidate_ids)) != len(self.selected_candidate_ids):
            raise ValueError("selected table candidates cannot be repeated")
        if not set(self.selected_candidate_ids).issubset(candidate_ids):
            raise ValueError("selected table candidates must exist in native alternatives")
        grouped = [
            candidate_id for group in self.logical_groups for candidate_id in group.candidate_ids
        ]
        if len(grouped) != len(set(grouped)):
            raise ValueError("table candidate cannot belong to multiple logical groups")
        if not set(grouped).issubset(set(self.selected_candidate_ids)):
            raise ValueError("logical groups can contain only selected table candidates")
        slot_keys = [
            (item.candidate_id, item.slot_id) for item in self.slot_dispositions
        ]
        if len(slot_keys) != len(set(slot_keys)):
            raise ValueError("table slot dispositions must be unique per candidate and slot")
        expected_slot_keys = {
            (alternative.candidate_id, slot.slot_id)
            for alternative in self.alternatives
            for row in alternative.rows for slot in row
        }
        if set(slot_keys) != expected_slot_keys:
            raise ValueError("every native table slot must have exactly one terminal slot disposition")
        slot_by_key = {
            (item.candidate_id, item.slot_id): item for item in self.slot_dispositions
        }
        for item in self.slot_dispositions:
            if item.disposition == "covered_by_span":
                covered_by_slot_id = item.covered_by_slot_id
                if covered_by_slot_id is None:
                    raise ValueError("span-covered slots require the origin slot identity")
                origin = slot_by_key.get((item.candidate_id, covered_by_slot_id))
                if origin is None or origin.disposition not in {
                    "emitted", "alternative_not_selected",
                }:
                    raise ValueError("merged-cell covered slot has no valid origin disposition")
        if self.composition_applied:
            selected = set(self.selected_candidate_ids)
            expected_source_ids = {
                assignment.source_id
                for alternative in self.alternatives
                if alternative.candidate_id in selected
                for assignment in alternative.content_assignments
                if assignment.status != "outside_region"
            }
            disposition_ids = [item.source_id for item in self.source_dispositions]
            if len(disposition_ids) != len(set(disposition_ids)):
                raise ValueError("table source observations must have exactly one disposition")
            if set(disposition_ids) != expected_source_ids:
                raise ValueError("table source dispositions do not exactly cover accepted candidate content")
        return self
