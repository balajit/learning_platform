"""Neutral, owner-bounded spatial relationships for Pipeline V1 notation.

This module records measured relationships and candidate links only. It does not
recognize mathematical roles, select attachments, or mutate CanonicalDocument.
"""
from __future__ import annotations

import hashlib
import heapq
import json
import math
from bisect import bisect_left
from collections import defaultdict
from collections.abc import Mapping, Sequence
from itertools import combinations
from statistics import median
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from learning_platform.models.v1.document import (
    CanonicalDocument,
    DocumentElement,
    ElementType,
)
from learning_platform.models.v1.notation import NotationEnumerationReport
from learning_platform.pipeline.v1.specialists.notation_evidence import (
    NotationEnumerationLimitError,
    ObservationCorrespondence,
    PageSpatialMap,
    SpatialObservation,
    correlate_glyph_observations,
)
from learning_platform.pipeline.v1.specialists.page_layout import (
    PageLayoutMap,
    PageLayoutSpatialElement,
)

RELATIONSHIP_PRODUCER = "notation_relationships"
RELATIONSHIP_RULE_VERSION = "4.0"
PAGE_Y_DOWN_COORDINATE_SPACE = "mupdf-top-left-y-down-unrotated"

OwnerElementType = Literal["paragraph", "list_item", "table_cell", "equation", "page_root"]
RelationshipKind = Literal[
    "provider_sequence",
    "writing_direction_adjacency",
    "cross_line_projection_overlap",
    "bounds_overlap_candidate",
]
CandidateBasis = Literal[
    "provider_sequence",
    "line_of_sight",
    "non_line_of_sight_geometry",
]
VisibilityStatus = Literal["clear", "blocked", "not_evaluated"]
DrawingParentProvenanceStatus = Literal[
    "not_applicable", "available", "unavailable",
]

_OWNER_TYPES: dict[ElementType, OwnerElementType] = {
    ElementType.PARAGRAPH: "paragraph",
    ElementType.LIST_ITEM: "list_item",
    ElementType.TABLE_CELL: "table_cell",
    ElementType.EQUATION: "equation",
}
_AGGREGATE_OBSERVATION_KINDS = {"text_block", "text_span"}

SCOPE_QUALIFICATION_VERSION = "2.3"


class NotationOwnerReference(BaseModel):
    """A canonical owner or explicit page-root block scope; never a guessed container."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    element_id: str = Field(min_length=1)
    element_type: OwnerElementType


OwnerAttributionStatus = Literal["attributed", "unattributed"]
OwnerAttributionBasis = Literal[
    "canonical_source_address",
    "page_root_scope",
    "source_address_not_bound",
    "no_source_address",
]
DrawingOwnerBindingStatus = Literal[
    "bound", "unbound", "multiple", "conflicting",
]


class NotationDrawingOwnerBinding(BaseModel):
    """One exact source-address-to-owner outcome for a drawing and its components."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    binding_id: str = Field(min_length=64, max_length=64)
    source_address_id: str = Field(min_length=1)
    observation_ids: tuple[str, ...] = Field(min_length=1)
    status: DrawingOwnerBindingStatus
    reason_code: Literal[
        "exact_canonical_source_address",
        "canonical_source_address_missing",
        "canonical_source_has_no_notation_owner",
        "geometric_table_assignment_rejected",
        "multiple_canonical_owner_paths",
        "conflicting_source_address_identity",
    ]
    owner_path: tuple[NotationOwnerReference, ...] = ()

    @model_validator(mode="after")
    def validate_binding(self) -> NotationDrawingOwnerBinding:
        if tuple(sorted(set(self.observation_ids))) != self.observation_ids:
            raise ValueError("drawing binding observation IDs must be unique and sorted")
        if (self.status == "bound") != bool(self.owner_path):
            raise ValueError("drawing binding owner path must match its status")
        if (self.status == "bound") != (
            self.reason_code == "exact_canonical_source_address"
        ):
            raise ValueError("drawing binding reason must match its disposition")
        return self


class NotationObservationOwnerAttribution(BaseModel):
    """Auditable owner binding for one observation, derived only from canonical source links."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    observation_id: str = Field(min_length=64, max_length=64)
    source_address_id: str | None = None
    status: OwnerAttributionStatus
    basis: OwnerAttributionBasis
    owner_path: tuple[NotationOwnerReference, ...] = ()

    @model_validator(mode="after")
    def validate_attribution(self) -> NotationObservationOwnerAttribution:
        if self.status == "attributed":
            if self.source_address_id is None or not self.owner_path:
                raise ValueError("attributed observations require a source address and owner scope")
            if self.basis == "canonical_source_address":
                if any(item.element_type == "page_root" for item in self.owner_path):
                    raise ValueError("canonical owner attribution cannot contain a page-root scope")
            elif self.basis == "page_root_scope":
                if len(self.owner_path) != 1 or self.owner_path[0].element_type != "page_root":
                    raise ValueError("page-root attribution requires one explicit page-root scope")
            else:
                raise ValueError("attributed observations require canonical or page-root scope evidence")
        elif self.owner_path:
            raise ValueError("unattributed observations cannot carry an owner path")
        elif self.basis in {"canonical_source_address", "page_root_scope"}:
            raise ValueError("attributed owner basis requires an attributed observation")
        if self.basis == "no_source_address" and self.source_address_id is not None:
            raise ValueError("no-source-address basis cannot carry a source address")
        if self.basis == "source_address_not_bound" and self.source_address_id is None:
            raise ValueError("unbound-source-address basis requires a source address")
        return self


class NotationScopeQualification(BaseModel):
    """Page and canonical-owner scope validated by the graph builder.

    Spatial regions and columns are contextual layout features, not hard
    ownership gates. The graph builder fails closed if page identity or the
    existing canonical owner hierarchy is invalid.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    qualification_version: str = SCOPE_QUALIFICATION_VERSION
    layout_map_id: str = Field(min_length=64, max_length=64)
    page_boundary_status: Literal["established", "unresolved"] = "established"
    canonical_owner_boundary_status: Literal["established", "unresolved"] = "established"
    reading_order_status: str = Field(min_length=1)
    page_layout_traversal_disposition: Literal[
        "ordered", "partial", "unresolved", "observation_unavailable"
    ]
    region_coverage_disposition: Literal["complete", "partial", "unavailable"] = "complete"
    region_coverage_reasons: tuple[str, ...] = ()
    global_resolution_eligible: bool = True
    blocking_reasons: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_scope_qualification(self) -> NotationScopeQualification:
        if tuple(sorted(set(self.region_coverage_reasons))) != self.region_coverage_reasons:
            raise ValueError("region coverage reasons must be unique and sorted")
        if self.region_coverage_disposition == "complete" and self.region_coverage_reasons:
            raise ValueError("complete region coverage cannot retain incompleteness reasons")
        if self.region_coverage_disposition == "partial" and not self.region_coverage_reasons:
            raise ValueError("partial region coverage requires an explicit reason")
        if self.region_coverage_disposition == "unavailable" and (
            "layout_observation_unavailable" not in self.region_coverage_reasons
        ):
            raise ValueError("unavailable region coverage requires unavailable layout evidence")
        if self.global_resolution_eligible:
            if self.blocking_reasons:
                raise ValueError("eligible page and owner scope cannot retain blockers")
            if (
                self.page_boundary_status != "established"
                or self.canonical_owner_boundary_status != "established"
            ):
                raise ValueError("eligible notation scope requires established page and owner boundaries")
        elif not self.blocking_reasons:
            raise ValueError("blocked notation scope requires explicit blocking reasons")
        return self


class ScriptPositionEvidence(BaseModel):
    """Neutral local-axis measurements; no superscript/subscript role is assigned."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    observation_id: str = Field(min_length=64, max_length=64)
    source_address_id: str = Field(min_length=1)
    owner_path: tuple[NotationOwnerReference, ...] = Field(min_length=1)
    coordinate_space: str = Field(min_length=1)
    writing_direction: tuple[float, float]
    writing_mode: int | None = None
    along_origin: float
    normal_origin: float
    along_bounds: tuple[float, float]
    normal_bounds: tuple[float, float]
    line_origin_reference_normal: float
    normal_offset_from_line_reference: float
    native_span_flags: int | None = None
    common_writing_frame_id: str | None = Field(default=None, min_length=64, max_length=64)

    baseline_reference_method: Literal[
        "largest_span_font_size_cohort_median",
        "all_character_median_unqualified",
    ] = "all_character_median_unqualified"
    baseline_reference_observation_ids: tuple[str, ...] = ()
    measurement_uncertainty_status: Literal["unavailable", "bounded"] = "unavailable"
    measurement_uncertainty_bound: float | None = Field(default=None, ge=0)
    measurement_uncertainty_basis: str | None = None
    position_classification_status: Literal["unqualified", "qualified"] = "unqualified"

    @model_validator(mode="after")
    def validate_measurements(self) -> ScriptPositionEvidence:
        numeric_values = (
            *self.writing_direction,
            self.along_origin,
            self.normal_origin,
            *self.along_bounds,
            *self.normal_bounds,
            self.line_origin_reference_normal,
            self.normal_offset_from_line_reference,
        )
        if not all(math.isfinite(value) for value in numeric_values):
            raise ValueError("script-position measurements must be finite")
        if self.along_bounds[1] < self.along_bounds[0]:
            raise ValueError("along-axis bounds must be ordered")
        if self.normal_bounds[1] < self.normal_bounds[0]:
            raise ValueError("normal-axis bounds must be ordered")
        if not math.isclose(
            math.hypot(*self.writing_direction), 1.0, rel_tol=1e-9, abs_tol=1e-9
        ):
            raise ValueError("writing direction must be a normalized vector")
        if self.measurement_uncertainty_status == "unavailable":
            if self.measurement_uncertainty_bound is not None or self.measurement_uncertainty_basis is not None:
                raise ValueError("unavailable measurement uncertainty cannot carry a bound or basis")
        elif (
            self.measurement_uncertainty_bound is None
            or self.measurement_uncertainty_basis is None
            or not self.measurement_uncertainty_basis.strip()
        ):
            raise ValueError("bounded measurement uncertainty requires a bound and source basis")
        if self.position_classification_status == "qualified" and (
            self.measurement_uncertainty_status != "bounded"
            or self.baseline_reference_method == "all_character_median_unqualified"
            or not self.baseline_reference_observation_ids
        ):
            raise ValueError("qualified script position requires a source-backed baseline and bounded uncertainty")
        if self.measurement_uncertainty_bound is not None and not math.isfinite(
            self.measurement_uncertainty_bound
        ):
            raise ValueError("script-position measurement uncertainty must be finite")
        return self


class WritingFrameResidual(BaseModel):
    """Per-glyph deviation from a common robust writing-frame basis."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    observation_id: str = Field(min_length=64, max_length=64)
    along_basis_residual: float = Field(ge=0)
    normal_basis_residual: float = Field(ge=0)

    @model_validator(mode="after")
    def validate_residual(self) -> WritingFrameResidual:
        if not math.isfinite(self.along_basis_residual) or not math.isfinite(self.normal_basis_residual):
            raise ValueError("writing-frame residuals must be finite")
        return self


class NotationWritingFrame(BaseModel):
    """Common owner/region writing basis derived from all eligible glyph quads."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    frame_id: str = Field(min_length=64, max_length=64)
    archive_id: str = Field(min_length=64, max_length=64)
    source_index_sha256: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    owner_path: tuple[NotationOwnerReference, ...] = Field(min_length=1)
    coordinate_space: str = Field(min_length=1)
    region_candidate_ids: tuple[str, ...] = ()
    basis_kind: Literal["provider_quad_common", "direction_only"]
    writing_direction: tuple[float, float]
    origin: tuple[float, float]
    along_basis: tuple[float, float]
    normal_basis: tuple[float, float]
    condition_number: float | None = Field(default=None, gt=0)
    relative_numeric_error_bound: float | None = Field(default=None, ge=0)
    absolute_numeric_error_bound: float | None = Field(default=None, ge=0)
    contributing_observation_ids: tuple[str, ...] = Field(min_length=2)
    scope_observation_ids: tuple[str, ...] = Field(min_length=2)
    residuals: tuple[WritingFrameResidual, ...]
    median_residual: float = Field(ge=0)
    mad_residual: float = Field(ge=0)
    status: Literal["available", "unavailable"]
    reason: str | None = None
    rule_version: str = "1.0"

    def identity_payload(self) -> dict[str, object]:
        return {
            "archive_id": self.archive_id,
            "source_index_sha256": self.source_index_sha256,
            "page_number": self.page_number,
            "owner_path": [item.model_dump(mode="json") for item in self.owner_path],
            "coordinate_space": self.coordinate_space,
            "region_candidate_ids": list(self.region_candidate_ids),
            "basis_kind": self.basis_kind,
            "writing_direction": list(self.writing_direction),
            "origin": list(self.origin),
            "along_basis": list(self.along_basis),
            "normal_basis": list(self.normal_basis),
            "condition_number": self.condition_number,
            "relative_numeric_error_bound": self.relative_numeric_error_bound,
            "absolute_numeric_error_bound": self.absolute_numeric_error_bound,
            "contributing_observation_ids": list(self.contributing_observation_ids),
            "scope_observation_ids": list(self.scope_observation_ids),
            "residuals": [item.model_dump(mode="json") for item in self.residuals],
            "median_residual": self.median_residual,
            "mad_residual": self.mad_residual,
            "status": self.status,
            "reason": self.reason,
            "rule_version": self.rule_version,
        }

    @model_validator(mode="after")
    def validate_frame(self) -> NotationWritingFrame:
        if tuple(sorted(set(self.contributing_observation_ids))) != self.contributing_observation_ids:
            raise ValueError("writing-frame contributors must be unique and sorted")
        if (
            tuple(sorted(set(self.scope_observation_ids))) != self.scope_observation_ids
            or not set(self.contributing_observation_ids).issubset(self.scope_observation_ids)
        ):
            raise ValueError("writing-frame scope must contain every unique contributor")
        if tuple(sorted(self.residuals, key=lambda item: item.observation_id)) != self.residuals:
            raise ValueError("writing-frame residuals must be sorted")
        if tuple(item.observation_id for item in self.residuals) != self.contributing_observation_ids:
            raise ValueError("writing-frame residuals must cover every contributor exactly")
        values = (*self.writing_direction, *self.origin, *self.along_basis, *self.normal_basis,
                  self.median_residual, self.mad_residual)
        optional_values = (
            self.condition_number, self.relative_numeric_error_bound,
            self.absolute_numeric_error_bound,
        )
        if not all(math.isfinite(value) for value in values) or any(
            value is not None and not math.isfinite(value) for value in optional_values
        ):
            raise ValueError("writing-frame measurements must be finite")
        determinant = (
            self.along_basis[0] * self.normal_basis[1]
            - self.along_basis[1] * self.normal_basis[0]
        )
        if self.status == "available" and (
            determinant == 0.0 or self.reason is not None
            or self.condition_number is None
            or self.relative_numeric_error_bound is None
            or self.absolute_numeric_error_bound is None
            or self.relative_numeric_error_bound >= 1.0
        ):
            raise ValueError("available writing frames require a nondegenerate basis")
        if self.status == "unavailable" and not self.reason:
            raise ValueError("unavailable writing frames require a reason")
        if _relationship_graph_identity_digest(self.identity_payload()) != self.frame_id:
            raise ValueError("writing-frame identity mismatch")
        return self


class ScriptPositionMeasurementDisposition(BaseModel):
    """Reason-specific, source-addressed abstention for one RAWDICT character."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    observation_id: str = Field(min_length=64, max_length=64)
    reason: Literal[
        "missing_source_order",
        "missing_coordinate_space",
        "missing_origin",
        "missing_bounds",
        "invalid_character_geometry",
        "missing_or_conflicting_line_basis",
        "baseline_reference_unavailable",
    ]
    detail: str = Field(min_length=1)


class NotationPageRegionReference(BaseModel):
    """A page-layout region containing an observation, with its traversal position."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    region_candidate_id: str = Field(min_length=64, max_length=64)
    traversal_index: int | None = Field(default=None, ge=0)
    column_candidate_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_column_references(self) -> NotationPageRegionReference:
        if len(set(self.column_candidate_ids)) != len(self.column_candidate_ids):
            raise ValueError("page-region column references must be unique")
        if any(len(item) != 64 for item in self.column_candidate_ids):
            raise ValueError("page-region column references must be SHA-256 identities")
        return self


class NotationRelationshipCandidate(BaseModel):
    """A source-addressed neutral relationship candidate, not an accepted parse edge."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    candidate_id: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    source_observation_id: str = Field(min_length=64, max_length=64)
    target_observation_id: str = Field(min_length=64, max_length=64)
    source_page_regions: tuple[NotationPageRegionReference, ...] = ()
    target_page_regions: tuple[NotationPageRegionReference, ...] = ()
    owner_path: tuple[NotationOwnerReference, ...] = Field(min_length=1)
    source_parent_drawing_observation_id: str | None = Field(default=None, min_length=64, max_length=64)
    source_parent_provenance_status: DrawingParentProvenanceStatus = "not_applicable"
    target_parent_drawing_observation_id: str | None = Field(default=None, min_length=64, max_length=64)
    target_parent_provenance_status: DrawingParentProvenanceStatus = "not_applicable"
    relationship_kind: RelationshipKind
    candidate_basis: CandidateBasis
    visibility: VisibilityStatus
    coordinate_space: str | None = None
    intervening_observation_ids: tuple[str, ...] = ()
    measurements: dict[str, float] = Field(default_factory=dict)
    measurement_labels: dict[str, str] = Field(default_factory=dict)
    producer: str = RELATIONSHIP_PRODUCER
    rule_version: str = RELATIONSHIP_RULE_VERSION

    @model_validator(mode="after")
    def validate_candidate(self) -> NotationRelationshipCandidate:
        if self.source_observation_id == self.target_observation_id:
            raise ValueError("relationship candidate endpoints must be distinct")
        if len(set(self.intervening_observation_ids)) != len(self.intervening_observation_ids):
            raise ValueError("intervening observation references must be unique")
        for parent_id, parent_status, side in (
            (self.source_parent_drawing_observation_id, self.source_parent_provenance_status, "source"),
            (self.target_parent_drawing_observation_id, self.target_parent_provenance_status, "target"),
        ):
            if (parent_status == "available") != (parent_id is not None):
                raise ValueError(f"{side} drawing parent reference differs from provenance status")
            if parent_status == "unavailable" and not self.measurement_labels.get(
                f"{side}_parent_unavailable_reason"
            ):
                raise ValueError(f"{side} unavailable drawing parent requires a reason")
        for references in (self.source_page_regions, self.target_page_regions):
            region_ids = [item.region_candidate_id for item in references]
            if len(region_ids) != len(set(region_ids)):
                raise ValueError("candidate page-region references must be unique")
        if self.visibility == "blocked" and not self.intervening_observation_ids:
            raise ValueError("blocked line-of-sight candidates require intervening evidence")
        if self.candidate_basis != "line_of_sight" and self.visibility != "not_evaluated":
            raise ValueError("visibility is evaluated only for line-of-sight candidates")
        if not all(math.isfinite(value) for value in self.measurements.values()):
            raise ValueError("relationship measurements must be finite")
        return self


class RowIntervalGroup(BaseModel):
    """Observations sharing an identical common-writing-frame normal interval."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    group_id: str = Field(min_length=64, max_length=64)
    normal_min: float
    normal_max: float
    normal_min_error_bound: float = Field(ge=0)
    normal_max_error_bound: float = Field(ge=0)
    member_observation_ids: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_interval_group(self) -> RowIntervalGroup:
        if (
            not math.isfinite(self.normal_min)
            or not math.isfinite(self.normal_max)
            or self.normal_max < self.normal_min
            or not math.isfinite(self.normal_min_error_bound)
            or not math.isfinite(self.normal_max_error_bound)
        ):
            raise ValueError("row normal interval bounds must be finite and ordered")
        if tuple(sorted(set(self.member_observation_ids))) != self.member_observation_ids:
            raise ValueError("row interval group members must be unique and sorted")
        return self


class RowPairMeasurement(BaseModel):
    """Propagated writing-frame normal overlap interval between two row groups."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    first_interval_group_id: str = Field(min_length=64, max_length=64)
    second_interval_group_id: str = Field(min_length=64, max_length=64)
    normal_interval_overlap_lower: float
    normal_interval_overlap_upper: float = Field(gt=0)
    disposition: Literal["confirmed", "ambiguous"]

    @model_validator(mode="after")
    def validate_pair(self) -> RowPairMeasurement:
        if self.first_interval_group_id >= self.second_interval_group_id:
            raise ValueError("row interval group IDs must be distinct and sorted")
        if (
            not math.isfinite(self.normal_interval_overlap_lower)
            or not math.isfinite(self.normal_interval_overlap_upper)
            or self.normal_interval_overlap_lower > self.normal_interval_overlap_upper
            or self.disposition != (
                "confirmed" if self.normal_interval_overlap_lower > 0 else "ambiguous"
            )
        ):
            raise ValueError("row pair overlap interval or disposition is invalid")
        return self


class RowHypothesis(BaseModel):
    """Ambiguity-preserving maximal clique of writing-frame normal intervals."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    hypothesis_id: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    coordinate_space: str = Field(min_length=1)
    writing_frame_id: str = Field(min_length=64, max_length=64)
    writing_frame_mode: Literal["provider_quad_common", "direction_only"]
    member_observation_ids: tuple[str, ...] = Field(min_length=2)
    page_region_candidate_ids: tuple[str, ...] = ()
    interval_groups: tuple[RowIntervalGroup, ...] = Field(min_length=1)
    owner_scope: Literal["single_owner", "cross_owner", "contains_unattributed"] = "single_owner"
    pairwise_measurements: tuple[RowPairMeasurement, ...] = ()
    ambiguity_status: Literal["unambiguous", "competing_memberships"] = "unambiguous"
    producer: str = RELATIONSHIP_PRODUCER
    rule_version: str = RELATIONSHIP_RULE_VERSION

    @model_validator(mode="after")
    def validate_hypothesis(self) -> RowHypothesis:
        if tuple(sorted(set(self.member_observation_ids))) != self.member_observation_ids:
            raise ValueError("row hypothesis members must be unique and sorted")
        if tuple(sorted(set(self.page_region_candidate_ids))) != self.page_region_candidate_ids:
            raise ValueError("row page-region candidate IDs must be unique and sorted")
        if any(len(item) != 64 for item in self.page_region_candidate_ids):
            raise ValueError("row page-region candidate IDs must be SHA-256 identities")
        grouped_members = [
            observation_id
            for group in self.interval_groups
            for observation_id in group.member_observation_ids
        ]
        if tuple(sorted(grouped_members)) != self.member_observation_ids:
            raise ValueError("row interval groups must partition the hypothesis members exactly")
        group_by_id = {item.group_id: item for item in self.interval_groups}
        if len(group_by_id) != len(self.interval_groups):
            raise ValueError("row hypothesis interval group IDs must be unique")
        expected = {
            (left, right)
            for left, right in combinations(sorted(group_by_id), 2)
        }
        actual = {
            (item.first_interval_group_id, item.second_interval_group_id)
            for item in self.pairwise_measurements
        }
        if len(actual) != len(self.pairwise_measurements) or actual != expected:
            raise ValueError(
                "row hypothesis must retain one exact measurement for every interval-group pair"
            )
        for pair in self.pairwise_measurements:
            first = group_by_id[pair.first_interval_group_id]
            second = group_by_id[pair.second_interval_group_id]
            overlap_lower = min(
                first.normal_max - first.normal_max_error_bound,
                second.normal_max - second.normal_max_error_bound,
            ) - max(
                first.normal_min + first.normal_min_error_bound,
                second.normal_min + second.normal_min_error_bound,
            )
            overlap_upper = min(
                first.normal_max + first.normal_max_error_bound,
                second.normal_max + second.normal_max_error_bound,
            ) - max(
                first.normal_min - first.normal_min_error_bound,
                second.normal_min - second.normal_min_error_bound,
            )
            if (
                overlap_upper <= 0
                or not math.isclose(pair.normal_interval_overlap_lower, overlap_lower)
                or not math.isclose(pair.normal_interval_overlap_upper, overlap_upper)
            ):
                raise ValueError("row pair measurement differs from propagated normal intervals")
        return self



class PageGeometryCandidate(BaseModel):
    """Page-wide neutral geometry relation, independent of canonical ownership."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    candidate_id: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    source_observation_id: str = Field(min_length=64, max_length=64)
    target_observation_id: str = Field(min_length=64, max_length=64)
    source_page_regions: tuple[NotationPageRegionReference, ...] = ()
    target_page_regions: tuple[NotationPageRegionReference, ...] = ()
    source_owner_attribution_status: OwnerAttributionStatus
    source_owner_path: tuple[NotationOwnerReference, ...] = ()
    target_owner_attribution_status: OwnerAttributionStatus
    target_owner_path: tuple[NotationOwnerReference, ...] = ()
    source_parent_drawing_observation_id: str | None = Field(default=None, min_length=64, max_length=64)
    source_parent_provenance_status: DrawingParentProvenanceStatus = "not_applicable"
    target_parent_drawing_observation_id: str | None = Field(default=None, min_length=64, max_length=64)
    target_parent_provenance_status: DrawingParentProvenanceStatus = "not_applicable"
    relationship_kind: Literal["page_above_below", "alignment_edge_proximity"]
    coordinate_space: str = Field(min_length=1)
    measurements: dict[str, float] = Field(default_factory=dict)
    measurement_labels: dict[str, str] = Field(default_factory=dict)
    producer: str = RELATIONSHIP_PRODUCER
    rule_version: str = RELATIONSHIP_RULE_VERSION

    @model_validator(mode="after")
    def validate_geometry_candidate(self) -> PageGeometryCandidate:
        if self.source_observation_id == self.target_observation_id:
            raise ValueError("page geometry candidate endpoints must be distinct")
        for status, owner_path in (
            (self.source_owner_attribution_status, self.source_owner_path),
            (self.target_owner_attribution_status, self.target_owner_path),
        ):
            if (status == "attributed") != bool(owner_path):
                raise ValueError("page geometry owner path must match attribution status")
        for parent_id, parent_status, side in (
            (self.source_parent_drawing_observation_id, self.source_parent_provenance_status, "source"),
            (self.target_parent_drawing_observation_id, self.target_parent_provenance_status, "target"),
        ):
            if (parent_status == "available") != (parent_id is not None):
                raise ValueError(f"{side} drawing parent reference differs from provenance status")
            if parent_status == "unavailable" and not self.measurement_labels.get(
                f"{side}_parent_unavailable_reason"
            ):
                raise ValueError(f"{side} unavailable drawing parent requires a reason")
        for references in (self.source_page_regions, self.target_page_regions):
            region_ids = [item.region_candidate_id for item in references]
            if len(region_ids) != len(set(region_ids)):
                raise ValueError("page geometry region references must be unique")
        if any(not value for value in self.measurement_labels.values()):
            raise ValueError("page geometry measurement labels must be non-empty")
        if not all(math.isfinite(value) for value in self.measurements.values()):
            raise ValueError("page geometry measurements must be finite")
        if self.relationship_kind == "page_above_below":
            required = {
                "vertical_interval_gap",
                "horizontal_interval_overlap",
                "page_y_center_delta",
            }
            if not required.issubset(self.measurements):
                raise ValueError(
                    "page above/below candidate is missing required page-axis measurements"
                )
            if self.measurements["page_y_center_delta"] <= 0:
                raise ValueError(
                    "page above/below candidate must be directed from smaller to larger page-y"
                )
            if self.measurements["horizontal_interval_overlap"] < 0:
                raise ValueError(
                    "page above/below candidate requires horizontal projection overlap/contact"
                )
            if self.measurement_labels.get("page_vertical_order") != "source_above_target":
                raise ValueError(
                    "page above/below candidate must preserve its directed page-y label"
                )
        else:
            required = {
                "x_min_edge_delta", "x_max_edge_delta", "y_min_edge_delta",
                "y_max_edge_delta", "center_delta_x", "center_delta_y",
                "horizontal_interval_overlap", "vertical_interval_overlap",
                "horizontal_interval_gap", "vertical_interval_gap",
                "rectangle_separation",
            }
            if not required.issubset(self.measurements):
                raise ValueError(
                    "alignment/proximity candidate is missing required rectangle measurements"
                )
            search_axes = self.measurement_labels.get("neighbor_search_axes", "")
            if not search_axes:
                raise ValueError(
                    "alignment/proximity candidate must retain its neighbor-search axis"
                )
            if max(
                self.measurements["horizontal_interval_overlap"],
                self.measurements["vertical_interval_overlap"],
            ) < 0 and "diagonal" not in search_axes.split("+"):
                raise ValueError(
                    "non-diagonal alignment candidates require projection overlap/contact on one axis"
                )
            if "diagonal" in search_axes.split("+") and not (
                self.measurements["horizontal_interval_overlap"] < 0
                and self.measurements["vertical_interval_overlap"] < 0
            ):
                raise ValueError("diagonal proximity candidates require positive gaps on both axes")
            if not self.measurement_labels.get("nearest_edge_pair"):
                raise ValueError(
                    "alignment/proximity candidate must retain its nearest-edge descriptor"
                )
        return self


def _relationship_enumeration_report(
    spatial_map: PageSpatialMap,
    *,
    producer_id: str,
    attempted_count: int,
    emitted_candidate_ids: Sequence[str],
    last_examined_candidate_key: tuple[str, ...] | None,
    next_unprocessed_candidate_key: tuple[str, ...] | None,
    limit_value: int,
    complete: bool,
    reason_code: str | None,
) -> NotationEnumerationReport:
    payload: dict[str, object] = {
        "producer_id": producer_id,
        "scope_identity": (
            spatial_map.archive_id, spatial_map.source_index_sha256,
            str(spatial_map.page_number),
        ),
        "rule_version": "1.0",
        "limit_name": "max_geometry_comparisons",
        "limit_value": limit_value,
        "attempted_count": attempted_count,
        "emitted_count": len(emitted_candidate_ids),
        "emitted_candidate_ids": tuple(emitted_candidate_ids),
        "last_examined_candidate_key": last_examined_candidate_key,
        "next_unprocessed_candidate_key": next_unprocessed_candidate_key,
        "complete": complete,
        "reason_code": reason_code,
    }
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return NotationEnumerationReport(
        report_id=hashlib.sha256(encoded).hexdigest(),
        **payload,
    )


def _relationship_graph_identity_digest(payload: Mapping[str, object]) -> str:
    """Hash the complete immutable graph payload, excluding its graph_id field."""
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class NotationRelationshipGraph(BaseModel):
    """Deterministic graph of owner-bounded notation edges and page-wide neutral geometry."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    graph_id: str = Field(min_length=64, max_length=64)
    archive_id: str = Field(min_length=64, max_length=64)
    source_index_sha256: str = Field(min_length=64, max_length=64)
    document_id: str = Field(min_length=1)
    page_number: int = Field(ge=1)
    layout_map_id: str = Field(min_length=64, max_length=64)
    scope_qualification: NotationScopeQualification
    producer: str = RELATIONSHIP_PRODUCER
    rule_version: str = RELATIONSHIP_RULE_VERSION
    owner_attributions: tuple[NotationObservationOwnerAttribution, ...] = ()
    drawing_owner_bindings: tuple[NotationDrawingOwnerBinding, ...] = ()
    script_positions: tuple[ScriptPositionEvidence, ...] = ()
    candidates: tuple[NotationRelationshipCandidate, ...] = ()
    page_geometry_candidates: tuple[PageGeometryCandidate, ...] = ()
    row_hypotheses: tuple[RowHypothesis, ...] = ()
    observation_page_regions: tuple[
        tuple[str, NotationPageRegionReference], ...
    ] = ()
    unowned_observation_ids: tuple[str, ...] = ()
    unmeasured_character_ids: tuple[str, ...] = ()
    measurement_dispositions: tuple[ScriptPositionMeasurementDisposition, ...] = ()
    correspondences: tuple[ObservationCorrespondence, ...] = ()
    unmatched_rawdict_observation_ids: tuple[str, ...] = ()
    unmatched_trace_observation_ids: tuple[str, ...] = ()
    enumeration_reports: tuple[NotationEnumerationReport, ...] = ()
    writing_frames: tuple[NotationWritingFrame, ...] = ()

    def verify_identity(self) -> bool:
        payload = {
            "archive_id": self.archive_id,
            "source_index_sha256": self.source_index_sha256,
            "document_id": self.document_id,
            "page_number": self.page_number,
            "layout_map_id": self.layout_map_id,
            "scope_qualification": self.scope_qualification.model_dump(mode="json"),
            "owner_attributions": [
                item.model_dump(mode="json")
                for item in sorted(self.owner_attributions, key=lambda value: value.observation_id)
            ],
            "drawing_owner_bindings": [
                item.model_dump(mode="json")
                for item in sorted(self.drawing_owner_bindings, key=lambda value: value.binding_id)
            ],
            "script_positions": [
                item.model_dump(mode="json")
                for item in sorted(self.script_positions, key=lambda value: value.observation_id)
            ],
            "candidates": [
                item.model_dump(mode="json")
                for item in sorted(self.candidates, key=lambda value: value.candidate_id)
            ],
            "page_geometry_candidates": [
                item.model_dump(mode="json")
                for item in sorted(self.page_geometry_candidates, key=lambda value: value.candidate_id)
            ],
            "row_hypotheses": [
                item.model_dump(mode="json")
                for item in sorted(self.row_hypotheses, key=lambda value: value.hypothesis_id)
            ],
            "observation_page_regions": [
                (observation_id, reference.model_dump(mode="json"))
                for observation_id, reference in sorted(
                    self.observation_page_regions,
                    key=lambda item: (
                        item[0], item[1].region_candidate_id,
                        -1 if item[1].traversal_index is None else item[1].traversal_index,
                        item[1].column_candidate_ids,
                    ),
                )
            ],
            "unowned_observation_ids": sorted(self.unowned_observation_ids),
            "unmeasured_character_ids": sorted(self.unmeasured_character_ids),
            "measurement_dispositions": [
                item.model_dump(mode="json")
                for item in sorted(self.measurement_dispositions, key=lambda value: value.observation_id)
            ],
            "correspondences": [
                item.model_dump(mode="json")
                for item in sorted(self.correspondences, key=lambda value: value.correspondence_id)
            ],
            "unmatched_rawdict_observation_ids": sorted(self.unmatched_rawdict_observation_ids),
            "unmatched_trace_observation_ids": sorted(self.unmatched_trace_observation_ids),
            "enumeration_reports": [
                item.model_dump(mode="json")
                for item in sorted(self.enumeration_reports, key=lambda value: value.report_id)
            ],
            "writing_frames": [
                item.model_dump(mode="json")
                for item in sorted(self.writing_frames, key=lambda value: value.frame_id)
            ],
            "producer": self.producer,
            "rule_version": self.rule_version,
        }
        return _relationship_graph_identity_digest(payload) == self.graph_id

    @model_validator(mode="after")
    def validate_graph(self) -> NotationRelationshipGraph:
        attribution_ids = [item.observation_id for item in self.owner_attributions]
        if len(attribution_ids) != len(set(attribution_ids)):
            raise ValueError("relationship graph contains duplicate owner attributions")
        unattributed_ids = tuple(sorted(
            item.observation_id for item in self.owner_attributions
            if item.status == "unattributed"
        ))
        if unattributed_ids != self.unowned_observation_ids:
            raise ValueError("unowned observations differ from explicit owner-attribution outcomes")
        attribution_by_id = {
            item.observation_id: item for item in self.owner_attributions
        }
        binding_ids = [item.binding_id for item in self.drawing_owner_bindings]
        binding_source_ids = [item.source_address_id for item in self.drawing_owner_bindings]
        binding_observation_ids = [
            observation_id
            for item in self.drawing_owner_bindings
            for observation_id in item.observation_ids
        ]
        if (
            len(binding_ids) != len(set(binding_ids))
            or len(binding_source_ids) != len(set(binding_source_ids))
            or len(binding_observation_ids) != len(set(binding_observation_ids))
        ):
            raise ValueError("drawing owner binding identities must be unique")
        if tuple(sorted(
            self.drawing_owner_bindings, key=lambda value: value.binding_id
        )) != self.drawing_owner_bindings:
            raise ValueError("drawing owner bindings must be sorted by identity")
        for binding in self.drawing_owner_bindings:
            for observation_id in binding.observation_ids:
                attribution = attribution_by_id.get(observation_id)
                if (
                    attribution is None
                    or attribution.source_address_id != binding.source_address_id
                    or (binding.status == "bound") != (attribution.status == "attributed")
                    or attribution.owner_path != binding.owner_path
                ):
                    raise ValueError(
                        "drawing owner binding differs from its observation attribution"
                    )

        def validate_parent_provenance(
            component_observation_id: str,
            parent_observation_id: str | None,
            status: DrawingParentProvenanceStatus,
        ) -> None:
            if status != "available":
                return
            component_owner = attribution_by_id.get(component_observation_id)
            parent_owner = attribution_by_id.get(parent_observation_id or "")
            if (
                component_owner is None
                or parent_owner is None
                or component_owner.source_address_id is None
                or component_owner.source_address_id != parent_owner.source_address_id
                or component_owner.status != parent_owner.status
                or component_owner.owner_path != parent_owner.owner_path
            ):
                raise ValueError(
                    "drawing parent provenance differs from its component source identity"
                )

        membership_keys = [
            (observation_id, reference.region_candidate_id)
            for observation_id, reference in self.observation_page_regions
        ]
        expected_membership_order = tuple(sorted(
            self.observation_page_regions,
            key=lambda item: (
                item[0], item[1].region_candidate_id,
                -1 if item[1].traversal_index is None else item[1].traversal_index,
                item[1].column_candidate_ids,
            ),
        ))
        if self.observation_page_regions != expected_membership_order:
            raise ValueError("observation-to-region memberships must be sorted")
        if len(membership_keys) != len(set(membership_keys)):
            raise ValueError("observation-to-region memberships must be unique")
        if any(observation_id not in attribution_by_id for observation_id, _ in self.observation_page_regions):
            raise ValueError("observation-to-region membership references an unknown observation")
        page_regions_by_observation: dict[str, tuple[NotationPageRegionReference, ...]] = {}
        for observation_id, reference in self.observation_page_regions:
            page_regions_by_observation[observation_id] = (
                *page_regions_by_observation.get(observation_id, ()), reference
            )
        candidate_ids = [item.candidate_id for item in self.candidates]
        if len(candidate_ids) != len(set(candidate_ids)):
            raise ValueError("relationship graph contains duplicate candidate identities")
        page_geometry_ids = [item.candidate_id for item in self.page_geometry_candidates]
        if len(page_geometry_ids) != len(set(page_geometry_ids)):
            raise ValueError("relationship graph contains duplicate page geometry candidates")
        for geometry_candidate in self.page_geometry_candidates:
            if geometry_candidate.page_number != self.page_number:
                raise ValueError("page geometry candidate belongs to another page")
            source = attribution_by_id.get(geometry_candidate.source_observation_id)
            target = attribution_by_id.get(geometry_candidate.target_observation_id)
            if (
                source is None or target is None
                or source.status != geometry_candidate.source_owner_attribution_status
                or source.owner_path != geometry_candidate.source_owner_path
                or target.status != geometry_candidate.target_owner_attribution_status
                or target.owner_path != geometry_candidate.target_owner_path
            ):
                raise ValueError(
                    "page geometry candidate owner provenance differs from graph attribution"
                )
            if (
                geometry_candidate.source_page_regions
                != page_regions_by_observation.get(geometry_candidate.source_observation_id, ())
                or geometry_candidate.target_page_regions
                != page_regions_by_observation.get(geometry_candidate.target_observation_id, ())
            ):
                raise ValueError("page geometry region provenance differs from graph membership")
            validate_parent_provenance(
                geometry_candidate.source_observation_id,
                geometry_candidate.source_parent_drawing_observation_id,
                geometry_candidate.source_parent_provenance_status,
            )
            validate_parent_provenance(
                geometry_candidate.target_observation_id,
                geometry_candidate.target_parent_drawing_observation_id,
                geometry_candidate.target_parent_provenance_status,
            )
        row_ids = [item.hypothesis_id for item in self.row_hypotheses]
        if len(row_ids) != len(set(row_ids)):
            raise ValueError("relationship graph contains duplicate row hypotheses")
        row_membership_counts: dict[str, int] = defaultdict(int)
        frame_by_id = {item.frame_id: item for item in self.writing_frames}
        for row in self.row_hypotheses:
            frame = frame_by_id.get(row.writing_frame_id)
            if (
                frame is None or frame.status != "available"
                or frame.basis_kind != row.writing_frame_mode
                or frame.coordinate_space != row.coordinate_space
                or not set(row.member_observation_ids).issubset(
                    frame.scope_observation_ids
                )
            ):
                raise ValueError("row hypothesis differs from its common writing-frame evidence")
        for row in self.row_hypotheses:
            for observation_id in row.member_observation_ids:
                row_membership_counts[observation_id] += 1
        for row in self.row_hypotheses:
            expected_ambiguity = (
                "competing_memberships"
                if any(row_membership_counts[item] > 1 for item in row.member_observation_ids)
                else "unambiguous"
            )
            if row.ambiguity_status != expected_ambiguity:
                raise ValueError(
                    "row hypothesis ambiguity status differs from competing memberships"
                )
            if row.page_number != self.page_number:
                raise ValueError("row hypothesis belongs to another page")
            member_attributions = [
                attribution_by_id.get(item) for item in row.member_observation_ids
            ]
            if any(item is None for item in member_attributions):
                raise ValueError("row hypothesis references an unknown page observation")
            concrete_attributions = [item for item in member_attributions if item is not None]
            if any(item.status == "unattributed" for item in concrete_attributions):
                expected_owner_scope = "contains_unattributed"
            elif len({item.owner_path for item in concrete_attributions}) > 1:
                expected_owner_scope = "cross_owner"
            else:
                expected_owner_scope = "single_owner"
            if row.owner_scope != expected_owner_scope:
                raise ValueError("row hypothesis owner scope differs from member attributions")
            expected_region_ids = tuple(sorted({
                reference.region_candidate_id
                for observation_id in row.member_observation_ids
                for reference in page_regions_by_observation.get(observation_id, ())
            }))
            if row.page_region_candidate_ids != expected_region_ids:
                raise ValueError("row page-region IDs differ from member observation memberships")
        if tuple(sorted(self.correspondences, key=lambda item: item.correspondence_id)) != self.correspondences:
            raise ValueError("relationship graph correspondences must be sorted by identity")
        if tuple(sorted(self.unmatched_rawdict_observation_ids)) != self.unmatched_rawdict_observation_ids:
            raise ValueError("unmatched RAWDICT observations must be sorted")
        if tuple(sorted(self.unmatched_trace_observation_ids)) != self.unmatched_trace_observation_ids:
            raise ValueError("unmatched trace observations must be sorted")
        if any(
            item.archive_id != self.archive_id
            or item.source_index_sha256 != self.source_index_sha256
            or item.page_number != self.page_number
            for item in self.correspondences
        ):
            raise ValueError("correspondence provenance differs from relationship graph")
        correspondence_ids = [item.correspondence_id for item in self.correspondences]
        if len(correspondence_ids) != len(set(correspondence_ids)):
            raise ValueError("relationship graph contains duplicate correspondence components")
        correspondence_raw = [
            value for item in self.correspondences for value in item.rawdict_observation_ids
        ]
        correspondence_trace = [
            value for item in self.correspondences for value in item.trace_observation_ids
        ]
        if len(correspondence_raw) != len(set(correspondence_raw)):
            raise ValueError("RAWDICT observations may belong to only one correspondence component")
        if len(correspondence_trace) != len(set(correspondence_trace)):
            raise ValueError("trace observations may belong to only one correspondence component")
        if set(correspondence_raw) & set(self.unmatched_rawdict_observation_ids):
            raise ValueError("matched RAWDICT observations cannot also be unmatched")
        if set(correspondence_trace) & set(self.unmatched_trace_observation_ids):
            raise ValueError("matched trace observations cannot also be unmatched")
        if len(set(self.unmatched_rawdict_observation_ids)) != len(self.unmatched_rawdict_observation_ids):
            raise ValueError("unmatched RAWDICT observation IDs must be unique")
        if len(set(self.unmatched_trace_observation_ids)) != len(self.unmatched_trace_observation_ids):
            raise ValueError("unmatched trace observation IDs must be unique")
        frame_ids = [item.frame_id for item in self.writing_frames]
        if len(frame_ids) != len(set(frame_ids)):
            raise ValueError("relationship graph contains duplicate common writing frames")
        frame_by_id = {item.frame_id: item for item in self.writing_frames}
        if any(
            item.archive_id != self.archive_id
            or item.source_index_sha256 != self.source_index_sha256
            or item.page_number != self.page_number
            for item in self.writing_frames
        ):
            raise ValueError("common writing frame provenance differs from relationship graph")
        if any(
            position.common_writing_frame_id is not None
            and position.common_writing_frame_id not in frame_by_id
            for position in self.script_positions
        ):
            raise ValueError("script position references an unknown common writing frame")
        if any(
            position.observation_id not in frame_by_id[position.common_writing_frame_id].contributing_observation_ids
            for position in self.script_positions
            if position.common_writing_frame_id is not None
        ):
            raise ValueError("script position is not a contributor to its common writing frame")
        report_ids = [item.report_id for item in self.enumeration_reports]
        if len(report_ids) != len(set(report_ids)):
            raise ValueError("relationship graph enumeration reports must be unique")
        if tuple(sorted(self.enumeration_reports, key=lambda item: item.report_id)) != self.enumeration_reports:
            raise ValueError("relationship graph enumeration reports must be sorted by identity")
        if any(
            item.scope_identity[:3] != (
                self.archive_id, self.source_index_sha256, str(self.page_number)
            )
            for item in self.enumeration_reports
        ):
            raise ValueError("relationship graph enumeration report scope differs from graph")
        disposition_ids = [item.observation_id for item in self.measurement_dispositions]
        if len(disposition_ids) != len(set(disposition_ids)):
            raise ValueError("relationship graph contains duplicate measurement dispositions")
        if tuple(sorted(disposition_ids)) != tuple(sorted(self.unmeasured_character_ids)):
            raise ValueError("unmeasured character inventory differs from reason-specific dispositions")
        if any(item.page_number != self.page_number for item in self.candidates):
            raise ValueError("relationship graph contains a candidate from another page")
        for relationship_candidate in self.candidates:
            source = attribution_by_id.get(relationship_candidate.source_observation_id)
            target = attribution_by_id.get(relationship_candidate.target_observation_id)
            if (
                source is None or target is None
                or source.status != "attributed"
                or target.status != "attributed"
                or source.owner_path != relationship_candidate.owner_path
                or target.owner_path != relationship_candidate.owner_path
            ):
                raise ValueError(
                    "relationship candidate endpoints must share their attributed canonical owner"
                )
            if (
                relationship_candidate.source_page_regions
                != page_regions_by_observation.get(relationship_candidate.source_observation_id, ())
                or relationship_candidate.target_page_regions
                != page_regions_by_observation.get(relationship_candidate.target_observation_id, ())
            ):
                raise ValueError("relationship region provenance differs from graph membership")
            validate_parent_provenance(
                relationship_candidate.source_observation_id,
                relationship_candidate.source_parent_drawing_observation_id,
                relationship_candidate.source_parent_provenance_status,
            )
            validate_parent_provenance(
                relationship_candidate.target_observation_id,
                relationship_candidate.target_parent_drawing_observation_id,
                relationship_candidate.target_parent_provenance_status,
            )
        for position in self.script_positions:
            attribution = attribution_by_id.get(position.observation_id)
            if (
                attribution is None
                or attribution.status != "attributed"
                or attribution.source_address_id != position.source_address_id
                or attribution.owner_path != position.owner_path
            ):
                raise ValueError(
                    "script-position evidence differs from its canonical owner attribution"
                )
        if self.scope_qualification.global_resolution_eligible and (
            self.scope_qualification.blocking_reasons
        ):
            raise ValueError("eligible notation scope cannot retain blocking reasons")
        if self.layout_map_id != self.scope_qualification.layout_map_id:
            raise ValueError(
                "relationship graph and scope qualification layout IDs differ"
            )
        if not self.verify_identity():
            raise ValueError("notation relationship graph identity does not match its contents")
        return self


def require_global_resolution_scope(graph: NotationRelationshipGraph) -> None:
    """Fail closed before any global resolver consumes this candidate graph."""
    qualification = graph.scope_qualification
    if not qualification.global_resolution_eligible:
        reasons = ", ".join(qualification.blocking_reasons)
        raise ValueError(f"global notation resolution is blocked: {reasons}")


OwnerKey = tuple[tuple[str, str], ...]
LineKey = tuple[OwnerKey, int, int, str]


def notation_owner_key(path: tuple[NotationOwnerReference, ...]) -> OwnerKey:
    return tuple((item.element_id, item.element_type) for item in path)


def _owner_path_for_element(
    element: DocumentElement,
    nodes: Mapping[str, DocumentElement],
    page_number: int,
) -> tuple[NotationOwnerReference, ...]:
    chain: list[NotationOwnerReference] = []
    current = element
    visited: set[str] = set()
    while True:
        if current.page_number not in (None, page_number):
            raise ValueError("canonical owner hierarchy crosses a physical page boundary")
        current_id = str(current.id)
        if current_id in visited:
            raise ValueError("canonical owner hierarchy contains a cycle")
        visited.add(current_id)
        owner_type = _OWNER_TYPES.get(current.type)
        if owner_type is not None:
            chain.append(NotationOwnerReference(
                element_id=current_id, element_type=owner_type
            ))
        if current.parent_id is None:
            break
        parent = nodes.get(str(current.parent_id))
        if parent is None:
            raise ValueError("canonical owner hierarchy contains a dangling parent")
        current = parent
    return tuple(reversed(chain))


def _owner_paths(
    document: CanonicalDocument,
    page_number: int,
    *,
    excluded_source_ids: set[str] | None = None,
) -> dict[str, tuple[NotationOwnerReference, ...]]:
    nodes = {str(item.id): item for item in document.nodes}
    paths: dict[str, tuple[NotationOwnerReference, ...]] = {}
    excluded = excluded_source_ids or set()

    for element in document.nodes:
        if element.page_number not in (None, page_number):
            continue
        owner_path = _owner_path_for_element(element, nodes, page_number)
        if not owner_path:
            continue
        for address in element.source_addresses:
            if address.stable_id in excluded:
                continue
            if address.document_id != document.document_id:
                raise ValueError("canonical owner contains a source from another document")
            if address.page_number != page_number:
                continue
            previous = paths.get(address.stable_id)
            if previous is None or len(owner_path) > len(previous):
                paths[address.stable_id] = owner_path
            elif len(owner_path) == len(previous) and owner_path != previous:
                raise ValueError(
                    f"source observation {address.stable_id} has conflicting canonical owners"
                )
    return paths


def _drawing_owner_binding_records(
    spatial_map: PageSpatialMap,
    document: CanonicalDocument,
) -> tuple[NotationDrawingOwnerBinding, ...]:
    observations_by_source: dict[str, list[SpatialObservation]] = defaultdict(list)
    for observation in spatial_map.observations:
        if (
            observation.kind in {"drawing", "drawing_context", "drawing_component"}
            and observation.source_address_id is not None
        ):
            observations_by_source[observation.source_address_id].append(observation)

    nodes = {str(item.id): item for item in document.nodes}

    def has_geometric_table_assignment(element: DocumentElement) -> bool:
        current: DocumentElement | None = element
        visited: set[str] = set()
        while current is not None:
            current_id = str(current.id)
            if current_id in visited:
                break
            visited.add(current_id)
            if current.metadata.get("p4_specialist") == "table_reconstruction":
                return True
            current = (
                nodes.get(str(current.parent_id))
                if current.parent_id is not None else None
            )
        return False

    records: list[NotationDrawingOwnerBinding] = []
    for source_address_id, source_observations in sorted(observations_by_source.items()):
        observation_ids = {
            item.observation_id for item in source_observations
        }
        matches = [
            (element, address)
            for element in document.nodes
            for address in element.source_addresses
            if address.stable_id == source_address_id
        ]
        address_identities = {address.model_dump_json() for _, address in matches}
        root_positions = {
            item.source_order for item in source_observations
            if item.kind in {"drawing", "drawing_context"}
        }
        if len(address_identities) > 1 or any(
            address.document_id != document.document_id
            or address.page_number != spatial_map.page_number
            or address.element_type != "drawing"
            or len(root_positions) != 1
            or address.native_position != next(iter(root_positions), ())
            for _, address in matches
        ):
            status: DrawingOwnerBindingStatus = "conflicting"
            reason_code = "conflicting_source_address_identity"
            owner_path: tuple[NotationOwnerReference, ...] = ()
        else:
            explicit_matches = [
                (element, address)
                for element, address in matches
                if not has_geometric_table_assignment(element)
            ]
            if not matches:
                status = "unbound"
                reason_code = "canonical_source_address_missing"
                owner_path = ()
            elif not explicit_matches:
                status = "unbound"
                reason_code = "geometric_table_assignment_rejected"
                owner_path = ()
            else:
                candidate_paths = {
                    _owner_path_for_element(element, nodes, spatial_map.page_number)
                    for element, _address in explicit_matches
                }
                candidate_paths.discard(())
                if not candidate_paths:
                    status = "unbound"
                    reason_code = "canonical_source_has_no_notation_owner"
                    owner_path = ()
                else:
                    deepest_paths = {
                        path for path in candidate_paths
                        if not any(
                            len(other) > len(path) and other[:len(path)] == path
                            for other in candidate_paths
                        )
                    }
                    if len(deepest_paths) > 1:
                        status = "multiple"
                        reason_code = "multiple_canonical_owner_paths"
                        owner_path = ()
                    else:
                        status = "bound"
                        reason_code = "exact_canonical_source_address"
                        owner_path = next(iter(deepest_paths))

        binding_identity = {
            "archive_id": spatial_map.archive_id,
            "source_index_sha256": spatial_map.source_index_sha256,
            "page_number": spatial_map.page_number,
            "source_address_id": source_address_id,
            "observation_ids": sorted(observation_ids),
            "status": status,
            "reason_code": reason_code,
            "owner_path": notation_owner_key(owner_path),
        }
        binding_id = _relationship_graph_identity_digest(binding_identity)
        records.append(NotationDrawingOwnerBinding(
            binding_id=binding_id,
            source_address_id=source_address_id,
            observation_ids=tuple(sorted(observation_ids)),
            status=status,
            reason_code=reason_code,
            owner_path=owner_path,
        ))
    return tuple(sorted(records, key=lambda item: item.binding_id))


def _finite_pair(value: object) -> tuple[float, float] | None:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)) or len(value) != 2:
        return None
    first, second = value
    if (
        isinstance(first, bool) or not isinstance(first, (int, float))
        or isinstance(second, bool) or not isinstance(second, (int, float))
    ):
        return None
    result = float(first), float(second)
    return result if all(math.isfinite(item) for item in result) else None


def _line_metadata(
    spatial_map: PageSpatialMap,
) -> dict[
    tuple[int, int],
    tuple[tuple[float, float], int | None] | None,
]:
    """Return one unambiguous local writing basis per provider line.

    A repeated identical record is harmless. Conflicting direction or writing-mode
    records make that line unavailable rather than allowing last-record-wins.
    """
    result: dict[
        tuple[int, int],
        tuple[tuple[float, float], int | None] | None,
    ] = {}
    for observation in spatial_map.observations:
        if observation.kind != "text_block" or not observation.source_order:
            continue
        raw_lines = observation.attributes.get("line_geometry")
        if not isinstance(raw_lines, list):
            continue
        block_index = observation.source_order[0]
        for raw_line in raw_lines:
            if not isinstance(raw_line, Mapping):
                continue
            line_index = raw_line.get("line_index")
            if type(line_index) is not int:
                continue
            key = (block_index, line_index)
            direction = _finite_pair(raw_line.get("direction"))
            writing_mode = raw_line.get("writing_mode")
            if direction is None or type(writing_mode) is not int or writing_mode not in {0, 1}:
                result[key] = None
                continue
            magnitude = math.hypot(*direction)
            if magnitude == 0:
                result[key] = None
                continue
            normalized = direction[0] / magnitude, direction[1] / magnitude
            mode = writing_mode
            candidate = (normalized, mode)
            if key not in result:
                result[key] = candidate
            elif result[key] != candidate:
                result[key] = None
    return result


def _span_font_sizes_by_source(
    spatial_map: PageSpatialMap,
) -> dict[str, float]:
    """Return valid TextPage span font sizes keyed by their exact source address."""
    result: dict[str, float] = {}
    for observation in spatial_map.observations:
        if observation.kind != "text_span" or observation.source_address_id is None:
            continue
        style = observation.attributes.get("style")
        if not isinstance(style, Mapping):
            continue
        size = style.get("size")
        if (
            isinstance(size, bool)
            or not isinstance(size, (int, float))
            or not math.isfinite(float(size))
            or float(size) <= 0
        ):
            continue
        result[observation.source_address_id] = float(size)
    return result


def _valid_observation_bounds(observation: SpatialObservation) -> bool:
    """Check finite, ordered bounds without requiring an origin."""
    if observation.bounds is None:
        return False
    x0, y0, x1, y1 = observation.bounds
    return (
        all(math.isfinite(value) for value in observation.bounds)
        and x1 >= x0
        and y1 >= y0
    )


def _valid_character_geometry(
    observation: SpatialObservation,
) -> bool:
    """Require a finite origin that lies within its finite, ordered glyph bounds."""
    origin = observation.origin
    bounds = observation.bounds
    if (
        origin is None
        or bounds is None
        or not _valid_observation_bounds(observation)
    ):
        return False
    x, y = origin
    x0, y0, x1, y1 = bounds
    return (
        all(math.isfinite(value) for value in origin)
        and x0 <= x <= x1
        and y0 <= y <= y1
    )


def _span_flags_by_source(
    spatial_map: PageSpatialMap,
) -> dict[str, int]:
    flags: dict[str, int] = {}
    for observation in spatial_map.observations:
        if observation.kind != "text_span" or observation.source_address_id is None:
            continue
        style = observation.attributes.get("style")
        if not isinstance(style, Mapping):
            continue
        value = style.get("flags")
        if type(value) is int:
            flags[observation.source_address_id] = value
    return flags


def _project_point(
    point: tuple[float, float],
    direction: tuple[float, float],
) -> tuple[float, float]:
    along = point[0] * direction[0] + point[1] * direction[1]
    normal = point[0] * -direction[1] + point[1] * direction[0]
    return along, normal


def _project_bounds(
    bounds: tuple[float, float, float, float],
    direction: tuple[float, float],
) -> tuple[tuple[float, float], tuple[float, float]]:
    x0, y0, x1, y1 = bounds
    corners = (
        (x0, y0), (x0, y1), (x1, y0), (x1, y1),
    )
    projected = [_project_point(point, direction) for point in corners]
    along = min(item[0] for item in projected), max(item[0] for item in projected)
    normal = min(item[1] for item in projected), max(item[1] for item in projected)
    return along, normal


def _project_drawing_component(
    component: SpatialObservation,
    direction: tuple[float, float],
) -> tuple[tuple[float, float], tuple[float, float]] | None:
    """Use exact line endpoints when available; other primitives use conservative bounds."""
    if component.attributes.get("provider_component_kind") == "l":
        points = _provider_points(component)
        if points is not None and len(points) == 2:
            projected = tuple(_project_point(point, direction) for point in points)
            return (
                (min(item[0] for item in projected), max(item[0] for item in projected)),
                (min(item[1] for item in projected), max(item[1] for item in projected)),
            )
    if component.bounds is None:
        return None
    return _project_bounds(component.bounds, direction)


def _center(bounds: tuple[float, float, float, float]) -> tuple[float, float]:
    return (bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2


def _segment_intersects_bounds(
    start: tuple[float, float],
    end: tuple[float, float],
    bounds: tuple[float, float, float, float],
) -> bool:
    """Exact slab test in the source coordinate frame; no distance tolerance is used."""
    x0, y0, x1, y1 = bounds
    t_min, t_max = 0.0, 1.0
    for origin, delta, lower, upper in (
        (start[0], end[0] - start[0], x0, x1),
        (start[1], end[1] - start[1], y0, y1),
    ):
        if delta == 0:
            if origin < lower or origin > upper:
                return False
            continue
        first = (lower - origin) / delta
        second = (upper - origin) / delta
        entering, leaving = min(first, second), max(first, second)
        t_min = max(t_min, entering)
        t_max = min(t_max, leaving)
        if t_min > t_max:
            return False
    return t_max > 0.0 and t_min < 1.0 and t_min <= t_max


def _candidate_id(
    page_map: PageSpatialMap,
    source_id: str,
    target_id: str,
    relationship_kind: RelationshipKind,
    basis: CandidateBasis,
    owner_path: tuple[NotationOwnerReference, ...],
) -> str:
    payload = {
        "archive_id": page_map.archive_id,
        "source_index_sha256": page_map.source_index_sha256,
        "page_number": page_map.page_number,
        "source": source_id,
        "target": target_id,
        "relationship_kind": relationship_kind,
        "basis": basis,
        "owner_path": [item.model_dump(mode="json") for item in owner_path],
        "rule_version": RELATIONSHIP_RULE_VERSION,
    }
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _drawing_parent_index(
    spatial_map: PageSpatialMap,
) -> tuple[dict[str, SpatialObservation], dict[str, str]]:
    """Resolve each child to one exact P2 parent without consulting seqno or bounds."""
    ParentKey = tuple[str, tuple[str, ...], str, str, str]

    def key(item: SpatialObservation) -> ParentKey | None:
        source_address_id = item.source_address_id
        if source_address_id is None:
            return None
        location = item.locator.evidence_location
        return (
            source_address_id,
            item.locator.p2_identity_key,
            location.section,
            location.path,
            location.role,
        )

    parents_by_key: dict[ParentKey, list[SpatialObservation]] = defaultdict(list)
    for observation in spatial_map.observations:
        if observation.kind == "drawing" and not observation.locator.nested_path:
            identity_key = key(observation)
            if identity_key is not None:
                parents_by_key[identity_key].append(observation)

    parent_by_component: dict[str, SpatialObservation] = {}
    unavailable_reasons: dict[str, str] = {}
    for component in spatial_map.observations:
        if component.kind != "drawing_component":
            continue
        path = component.locator.nested_path
        if (
            component.source_address_id is None
            or component.locator.p2_identity_key != (
                "source", component.source_address_id
            )
            or len(path) != 3
            or path[:2] != ("payload", "items")
            or type(path[2]) is not int
            or path[2] < 0
            or not component.source_order
            or component.source_order[-1] != path[2]
        ):
            unavailable_reasons[component.observation_id] = (
                "drawing_component_locator_mismatch"
            )
            continue
        identity_key = key(component)
        parents = parents_by_key.get(identity_key, ()) if identity_key is not None else ()
        if not parents:
            unavailable_reasons[component.observation_id] = "drawing_parent_not_found"
            continue
        if len(parents) != 1:
            unavailable_reasons[component.observation_id] = "drawing_parent_ambiguous"
            continue
        parent = parents[0]
        component_count = parent.attributes.get("component_count")
        if type(component_count) is not int or component_count < 0:
            unavailable_reasons[component.observation_id] = (
                "drawing_parent_component_count_unavailable"
            )
            continue
        if path[2] >= component_count:
            unavailable_reasons[component.observation_id] = (
                "drawing_component_index_out_of_range"
            )
            continue
        if component.source_order[:-1] != parent.source_order:
            unavailable_reasons[component.observation_id] = (
                "drawing_component_source_order_mismatch"
            )
            continue
        parent_by_component[component.observation_id] = parent
    return parent_by_component, unavailable_reasons


def _provider_points(
    component: SpatialObservation,
) -> tuple[tuple[float, float], ...] | None:
    raw_points = component.attributes.get("provider_component_points")
    if not isinstance(raw_points, (list, tuple)):
        return None
    points: list[tuple[float, float]] = []
    for raw_point in raw_points:
        if not isinstance(raw_point, (list, tuple)) or len(raw_point) != 2:
            return None
        coordinates: list[float] = []
        for value in raw_point:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return None
            coordinate = float(value)
            if not math.isfinite(coordinate):
                return None
            coordinates.append(coordinate)
        points.append((coordinates[0], coordinates[1]))
    return tuple(points)


def _drawing_candidate_evidence(
    source: SpatialObservation,
    target: SpatialObservation,
    *,
    measurements: Mapping[str, float],
    measurement_labels: Mapping[str, str],
    drawing_parent_by_component: Mapping[str, SpatialObservation],
    drawing_parent_unavailable_reasons: Mapping[str, str],
    text_direction: tuple[float, float] | None = None,
) -> tuple[
    dict[str, float],
    dict[str, str],
    tuple[
        str | None, DrawingParentProvenanceStatus,
        str | None, DrawingParentProvenanceStatus,
    ],
]:
    """Add neutral primitive metrics and resolvable parent references to an edge."""
    values = dict(measurements)
    labels = dict(measurement_labels)
    parents: dict[str, SpatialObservation | None] = {}
    statuses: dict[str, DrawingParentProvenanceStatus] = {}
    line_extents: dict[str, tuple[tuple[float, float], tuple[float, float]]] = {}

    for side, component in (("source", source), ("target", target)):
        if component.kind != "drawing_component":
            parents[side] = None
            statuses[side] = "not_applicable"
            continue

        primitive_value = component.attributes.get("provider_component_kind")
        primitive_kind = primitive_value if isinstance(primitive_value, str) else "unavailable"
        labels[f"{side}_primitive_kind"] = primitive_kind
        bounds_basis = component.attributes.get("bounds_basis")
        labels[f"{side}_bounds_basis"] = (
            bounds_basis if isinstance(bounds_basis, str) else "unavailable"
        )
        labels[f"{side}_coordinate_space"] = component.coordinate_space or "unavailable"
        labels[f"{side}_component_source_address_id"] = (
            component.source_address_id or "unavailable"
        )
        labels[f"{side}_component_p2_identity_key"] = json.dumps(
            component.locator.p2_identity_key,
            separators=(",", ":"), ensure_ascii=False,
        )
        labels[f"{side}_component_evidence_location"] = json.dumps(
            component.locator.evidence_location.model_dump(mode="json"),
            sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        )
        component_index = (
            component.locator.nested_path[2]
            if len(component.locator.nested_path) == 3
            and type(component.locator.nested_path[2]) is int
            else None
        )
        labels[f"{side}_component_index"] = (
            str(component_index) if component_index is not None else "unavailable"
        )

        parent = drawing_parent_by_component.get(component.observation_id)
        parents[side] = parent
        if parent is None:
            statuses[side] = "unavailable"
            labels[f"{side}_parent_unavailable_reason"] = (
                drawing_parent_unavailable_reasons.get(
                    component.observation_id, "drawing_parent_not_found"
                )
            )
            labels[f"{side}_parent_paint_context"] = "unavailable"
        else:
            statuses[side] = "available"
            labels[f"{side}_parent_paint_context"] = "exact_drawing_observation_reference"
            labels[f"{side}_parent_source_address_id"] = (
                parent.source_address_id or "unavailable"
            )
            labels[f"{side}_parent_p2_identity_key"] = json.dumps(
                parent.locator.p2_identity_key,
                separators=(",", ":"), ensure_ascii=False,
            )
            labels[f"{side}_parent_evidence_location"] = json.dumps(
                parent.locator.evidence_location.model_dump(mode="json"),
                sort_keys=True, separators=(",", ":"), ensure_ascii=False,
            )
            paint_fields = tuple(sorted(
                name for name in (
                    "fill", "fill_opacity", "color", "width", "stroke_opacity",
                    "lineCap", "lineJoin", "dashes", "scissor", "opacity",
                    "blendmode", "isolated", "knockout",
                )
                if name in parent.attributes
            ))
            labels[f"{side}_parent_paint_fields"] = ",".join(paint_fields) or "none_captured"
            width = parent.attributes.get("width")
            if (
                isinstance(width, (int, float))
                and not isinstance(width, bool)
                and math.isfinite(float(width))
                and float(width) >= 0.0
            ):
                values[f"{side}_provider_stroke_width"] = float(width)
                labels[f"{side}_provider_stroke_width_basis"] = "exact_parent_drawing_width"
                labels[f"{side}_provider_stroke_width_status"] = "captured_raw_value"
            else:
                labels[f"{side}_provider_stroke_width_status"] = "unavailable"

        points = _provider_points(component)
        if primitive_kind == "l":
            labels[f"{side}_component_points_basis"] = "provider_line_endpoints"
            if points is None or len(points) != 2:
                labels[f"{side}_line_geometry_status"] = "unavailable"
                if component.bounds is not None:
                    if text_direction is not None:
                        along_extent, normal_extent = _project_bounds(
                            component.bounds, text_direction
                        )
                        line_extents[side] = (along_extent, normal_extent)
                        values[f"{side}_drawing_along_extent"] = (
                            along_extent[1] - along_extent[0]
                        )
                        values[f"{side}_drawing_normal_extent"] = (
                            normal_extent[1] - normal_extent[0]
                        )
                        labels[f"{side}_projection_basis"] = (
                            "provider_bounds_aabb_fallback_in_text_line_frame"
                        )
                    else:
                        values[f"{side}_drawing_along_extent"] = (
                            component.bounds[2] - component.bounds[0]
                        )
                        values[f"{side}_drawing_normal_extent"] = (
                            component.bounds[3] - component.bounds[1]
                        )
                        labels[f"{side}_projection_basis"] = (
                            "provider_bounds_aabb_fallback_in_page_frame"
                        )
                continue
            (x0, y0), (x1, y1) = points
            dx, dy = x1 - x0, y1 - y0
            length = math.hypot(dx, dy)
            values[f"{side}_line_dx"] = dx
            values[f"{side}_line_dy"] = dy
            values[f"{side}_line_length"] = length
            if length > 0.0:
                values[f"{side}_line_unit_x"] = dx / length
                values[f"{side}_line_unit_y"] = dy / length
                labels[f"{side}_line_direction_status"] = "available"
            else:
                labels[f"{side}_line_direction_status"] = "degenerate"
            if text_direction is not None:
                along, normal = text_direction
                if (
                    all(math.isfinite(value) for value in text_direction)
                    and math.isclose(math.hypot(along, normal), 1.0, rel_tol=1e-9, abs_tol=1e-9)
                ):
                    along_values = (x0 * along + y0 * normal, x1 * along + y1 * normal)
                    normal_basis = (-normal, along)
                    normal_values = (
                        x0 * normal_basis[0] + y0 * normal_basis[1],
                        x1 * normal_basis[0] + y1 * normal_basis[1],
                    )
                    along_extent = (min(along_values), max(along_values))
                    normal_extent = (min(normal_values), max(normal_values))
                    line_extents[side] = (along_extent, normal_extent)
                    values[f"{side}_drawing_along_extent"] = along_extent[1] - along_extent[0]
                    values[f"{side}_drawing_normal_extent"] = normal_extent[1] - normal_extent[0]
                    labels[f"{side}_projection_basis"] = "existing_text_line_direction_and_normal"
            else:
                values[f"{side}_drawing_along_extent"] = max(x0, x1) - min(x0, x1)
                values[f"{side}_drawing_normal_extent"] = max(y0, y1) - min(y0, y1)
                labels[f"{side}_projection_basis"] = "page_x_y_endpoints"
        elif primitive_kind == "c":
            labels[f"{side}_component_points_basis"] = (
                "provider_cubic_control_points"
                if points is not None and len(points) == 4 else "unavailable"
            )
            labels[f"{side}_bounds_basis"] = (
                "control_point_envelope"
                if points is not None and len(points) == 4
                and component.bounds is not None
                and component.attributes.get("bounds_basis") == "control_point_envelope"
                else "unavailable"
            )
        elif primitive_kind == "re":
            labels[f"{side}_component_points_basis"] = "provider_rectangle_bounds"
            if component.bounds is not None:
                values[f"{side}_rectangle_width"] = component.bounds[2] - component.bounds[0]
                values[f"{side}_rectangle_height"] = component.bounds[3] - component.bounds[1]
        elif primitive_kind == "qu":
            quad_available = points is not None and len(points) == 4
            labels[f"{side}_component_points_basis"] = (
                "provider_ordered_quadrilateral_corners"
                if quad_available else "unavailable"
            )
            if quad_available:
                labels[f"{side}_quad_corner_order"] = "ul,ur,ll,lr"
            if component.bounds is not None and quad_available:
                values[f"{side}_quad_aabb_width"] = component.bounds[2] - component.bounds[0]
                values[f"{side}_quad_aabb_height"] = component.bounds[3] - component.bounds[1]
        else:
            labels[f"{side}_component_points_basis"] = "unavailable"

    drawing_sides = [
        side for side, item in (("source", source), ("target", target))
        if item.kind == "drawing_component"
    ]
    if len(drawing_sides) == 1:
        side = drawing_sides[0]
        component = source if side == "source" else target
        component_kind = component.attributes.get("provider_component_kind")
        if component_kind == "l":
            for name in ("dx", "dy", "length", "unit_x", "unit_y"):
                value = values.get(f"{side}_line_{name}")
                if value is not None:
                    values[f"line_{name}"] = value
            for name in ("drawing_along_extent", "drawing_normal_extent"):
                value = values.get(f"{side}_{name}")
                if value is not None:
                    values[name] = value
            labels["line_points_basis"] = labels.get(
                f"{side}_component_points_basis", "unavailable"
            )
            labels["line_projection_basis"] = labels.get(
                f"{side}_projection_basis", "unavailable"
            )
        width = values.get(f"{side}_provider_stroke_width")
        if width is not None:
            values["provider_stroke_width"] = width
            labels["provider_stroke_width_basis"] = "exact_parent_drawing_width"
        labels["provider_stroke_width_status"] = labels.get(
            f"{side}_provider_stroke_width_status", "unavailable"
        )
        labels["coordinate_space"] = component.coordinate_space or "unavailable"
        labels["parent_paint_context_status"] = statuses[side]
        if statuses[side] == "unavailable":
            labels["parent_unavailable_reason"] = labels.get(
                f"{side}_parent_unavailable_reason", "drawing_parent_not_found"
            )
        other = target if side == "source" else source
        if text_direction is not None and other.kind == "text_character":
            extents = line_extents.get(side)
            if extents is not None and other.bounds is not None:
                text_along, _text_normal = _project_bounds(other.bounds, text_direction)
                values["along_axis_overlap"] = _interval_overlap(extents[0], text_along)
                if other.origin is not None:
                    text_normal_origin = _project_point(other.origin, text_direction)[1]
                    values["normal_origin_delta"] = (
                        text_normal_origin - sum(extents[1]) / 2.0
                    )

    return (
        values,
        labels,
        (
            parents["source"].observation_id if parents["source"] is not None else None,
            statuses["source"],
            parents["target"].observation_id if parents["target"] is not None else None,
            statuses["target"],
        ),
    )


def _append_candidate(
    candidates: list[NotationRelationshipCandidate],
    *,
    page_map: PageSpatialMap,
    layout_region_references: Mapping[
        str, tuple[NotationPageRegionReference, ...]
    ],
    source: SpatialObservation,
    target: SpatialObservation,
    owner_path: tuple[NotationOwnerReference, ...],
    relationship_kind: RelationshipKind,
    candidate_basis: CandidateBasis,
    visibility: VisibilityStatus,
    coordinate_space: str | None = None,
    intervening_ids: tuple[str, ...] = (),
    measurements: dict[str, float] | None = None,
    measurement_labels: dict[str, str] | None = None,
    drawing_parent_by_component: Mapping[str, SpatialObservation],
    drawing_parent_unavailable_reasons: Mapping[str, str],
    text_direction: tuple[float, float] | None = None,
    max_candidate_edges: int,
) -> None:
    if len(candidates) >= max_candidate_edges:
        raise ValueError(
            "notation relationship candidate limit exceeded; no partial graph was returned"
        )
    measured_values, labels, parent_references = _drawing_candidate_evidence(
        source,
        target,
        measurements=measurements or {},
        measurement_labels=measurement_labels or {},
        drawing_parent_by_component=drawing_parent_by_component,
        drawing_parent_unavailable_reasons=drawing_parent_unavailable_reasons,
        text_direction=text_direction,
    )
    candidates.append(NotationRelationshipCandidate(
        candidate_id=_candidate_id(
            page_map, source.observation_id, target.observation_id,
            relationship_kind, candidate_basis, owner_path,
        ),
        page_number=page_map.page_number,
        source_observation_id=source.observation_id,
        target_observation_id=target.observation_id,
        source_page_regions=layout_region_references.get(source.observation_id, ()),
        target_page_regions=layout_region_references.get(target.observation_id, ()),
        owner_path=owner_path,
        relationship_kind=relationship_kind,
        candidate_basis=candidate_basis,
        visibility=visibility,
        coordinate_space=coordinate_space,
        intervening_observation_ids=intervening_ids,
        source_parent_drawing_observation_id=parent_references[0],
        source_parent_provenance_status=parent_references[1],
        target_parent_drawing_observation_id=parent_references[2],
        target_parent_provenance_status=parent_references[3],
        measurements=measured_values,
        measurement_labels=labels,
    ))




def _page_geometry_candidate_id(
    page_map: PageSpatialMap,
    source_id: str,
    target_id: str,
    relationship_kind: Literal["page_above_below", "alignment_edge_proximity"],
) -> str:
    payload = {
        "archive_id": page_map.archive_id,
        "source_index_sha256": page_map.source_index_sha256,
        "page_number": page_map.page_number,
        "source": source_id,
        "target": target_id,
        "relationship_kind": relationship_kind,
        "rule_version": RELATIONSHIP_RULE_VERSION,
    }
    return hashlib.sha256(json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")).hexdigest()


def _append_page_geometry_candidate(
    candidates: list[PageGeometryCandidate],
    *,
    page_map: PageSpatialMap,
    layout_region_references: Mapping[str, tuple[NotationPageRegionReference, ...]],
    attribution_by_id: Mapping[str, NotationObservationOwnerAttribution],
    source: SpatialObservation,
    target: SpatialObservation,
    relationship_kind: Literal["page_above_below", "alignment_edge_proximity"],
    coordinate_space: str,
    measurements: dict[str, float],
    measurement_labels: dict[str, str],
    drawing_parent_by_component: Mapping[str, SpatialObservation],
    drawing_parent_unavailable_reasons: Mapping[str, str],
    max_candidate_edges: int,
    existing_candidate_count: int = 0,
) -> None:
    if len(candidates) + existing_candidate_count >= max_candidate_edges:
        raise ValueError(
            "page geometry candidate limit exceeded; no partial graph was returned"
        )
    source_owner = attribution_by_id[source.observation_id]
    target_owner = attribution_by_id[target.observation_id]
    measured_values, labels, parent_references = _drawing_candidate_evidence(
        source,
        target,
        measurements=measurements,
        measurement_labels=measurement_labels,
        drawing_parent_by_component=drawing_parent_by_component,
        drawing_parent_unavailable_reasons=drawing_parent_unavailable_reasons,
    )
    candidates.append(PageGeometryCandidate(
        candidate_id=_page_geometry_candidate_id(
            page_map, source.observation_id, target.observation_id, relationship_kind
        ),
        page_number=page_map.page_number,
        source_observation_id=source.observation_id,
        target_observation_id=target.observation_id,
        source_page_regions=layout_region_references.get(source.observation_id, ()),
        target_page_regions=layout_region_references.get(target.observation_id, ()),
        source_owner_attribution_status=source_owner.status,
        source_owner_path=source_owner.owner_path,
        target_owner_attribution_status=target_owner.status,
        target_owner_path=target_owner.owner_path,
        source_parent_drawing_observation_id=parent_references[0],
        source_parent_provenance_status=parent_references[1],
        target_parent_drawing_observation_id=parent_references[2],
        target_parent_provenance_status=parent_references[3],
        relationship_kind=relationship_kind,
        coordinate_space=coordinate_space,
        measurements=measured_values,
        measurement_labels=labels,
    ))

def _interval_overlap(
    first: tuple[float, float], second: tuple[float, float]
) -> float:
    return min(first[1], second[1]) - max(first[0], second[0])


def _nearest_projection_pairs(
    observations: Sequence[SpatialObservation],
    *,
    primary_axis: int,
    comparison_budget: int,
) -> tuple[set[tuple[str, str]], int]:
    """Find nearest neighbors with orthogonal projection overlap/contact.

    Observations are grouped by their primary-axis centers. For each observation,
    neighboring center groups are visited outward; within each group a binary
    search locates the nearest orthogonal interval candidates. The first
    orthogonal-overlapping neighbor is retained in each direction. This avoids
    quadratic scans across long rows sharing one primary-axis center while
    preserving an explicit comparison budget for pathological unmatched groups.
    """
    if primary_axis not in {0, 1}:
        raise ValueError("primary axis must be x or y")
    orthogonal_axis = 1 - primary_axis

    def interval(item: SpatialObservation, axis: int) -> tuple[float, float]:
        assert item.bounds is not None
        return (item.bounds[axis], item.bounds[axis + 2])

    def center(item: SpatialObservation, axis: int) -> float:
        lower, upper = interval(item, axis)
        return (lower + upper) / 2

    groups: dict[float, list[SpatialObservation]] = defaultdict(list)
    ordered_observations = sorted(observations, key=lambda item: item.observation_id)
    for item in ordered_observations:
        groups[center(item, primary_axis)].append(item)
    ordered_centers = sorted(groups)
    center_index = {value: index for index, value in enumerate(ordered_centers)}
    orthogonal_groups: dict[float, tuple[list[SpatialObservation], list[float]]] = {}
    for primary_center in ordered_centers:
        members = groups[primary_center]
        ordered_members = sorted(
            members,
            key=lambda item: (center(item, orthogonal_axis), item.observation_id),
        )
        orthogonal_groups[primary_center] = (
            ordered_members,
            [center(item, orthogonal_axis) for item in ordered_members],
        )

    pairs: set[tuple[str, str]] = set()
    comparisons = 0
    # Preserve exact coincident-center evidence without expanding a duplicate
    # geometry group into a quadratic all-pairs clique.
    for primary_center in ordered_centers:
        members = groups[primary_center]
        coincident: dict[float, list[SpatialObservation]] = defaultdict(list)
        for item in members:
            coincident[center(item, orthogonal_axis)].append(item)
        for same_center in coincident.values():
            ordered_same_center = sorted(same_center, key=lambda item: item.observation_id)
            for left_item, right_item in zip(ordered_same_center, ordered_same_center[1:]):
                comparisons += 1
                if comparisons > comparison_budget:
                    raise ValueError(
                        "notation geometry comparison limit exceeded; no partial graph was returned"
                    )
                pairs.add(tuple(sorted((left_item.observation_id, right_item.observation_id))))
    for current in ordered_observations:
        current_primary = center(current, primary_axis)
        current_index = center_index[current_primary]
        current_orthogonal = center(current, orthogonal_axis)
        current_interval = interval(current, orthogonal_axis)
        for step in (-1, 1):
            group_cursor = current_index + step
            while 0 <= group_cursor < len(ordered_centers):
                group_center = ordered_centers[group_cursor]
                group_members, group_centers = orthogonal_groups[group_center]
                insertion = bisect_left(group_centers, current_orthogonal)
                left, right = insertion - 1, insertion
                found = False
                while left >= 0 or right < len(group_members):
                    if left < 0:
                        selected = right
                        right += 1
                    elif right >= len(group_members):
                        selected = left
                        left -= 1
                    else:
                        left_distance = abs(group_centers[left] - current_orthogonal)
                        right_distance = abs(group_centers[right] - current_orthogonal)
                        if (left_distance, group_members[left].observation_id) <= (
                            right_distance, group_members[right].observation_id
                        ):
                            selected = left
                            left -= 1
                        else:
                            selected = right
                            right += 1
                    other = group_members[selected]
                    comparisons += 1
                    if comparisons > comparison_budget:
                        raise ValueError(
                            "notation geometry comparison limit exceeded; no partial graph was returned"
                        )
                    if _interval_overlap(
                        current_interval, interval(other, orthogonal_axis)
                    ) >= 0:
                        pairs.add(tuple(sorted((current.observation_id, other.observation_id))))
                        found = True
                        break
                if found:
                    break
                group_cursor += step
    return pairs, comparisons


def _nearest_diagonal_pairs(
    observations: Sequence[SpatialObservation],
    *,
    comparison_budget: int,
) -> tuple[set[tuple[str, str]], int]:
    """Find local corner-separated neighbors with positive gaps on both axes."""
    def interval(item: SpatialObservation, axis: int) -> tuple[float, float]:
        assert item.bounds is not None
        return (item.bounds[axis], item.bounds[axis + 2])

    def center(item: SpatialObservation, axis: int) -> float:
        lower, upper = interval(item, axis)
        return (lower + upper) / 2

    groups: dict[float, list[SpatialObservation]] = defaultdict(list)
    ordered_observations = sorted(observations, key=lambda item: item.observation_id)
    for item in ordered_observations:
        groups[center(item, 1)].append(item)
    ordered_centers = sorted(groups)
    center_index = {value: index for index, value in enumerate(ordered_centers)}
    x_groups: dict[float, tuple[list[SpatialObservation], list[float]]] = {}
    for primary_center in ordered_centers:
        members = sorted(
            groups[primary_center],
            key=lambda item: (center(item, 0), item.observation_id),
        )
        x_groups[primary_center] = (members, [center(item, 0) for item in members])

    pairs: set[tuple[str, str]] = set()
    comparisons = 0
    for current in ordered_observations:
        current_index = center_index[center(current, 1)]
        current_x_center = center(current, 0)
        current_x_interval = interval(current, 0)
        current_y_interval = interval(current, 1)
        for step in (-1, 1):
            group_cursor = current_index + step
            while 0 <= group_cursor < len(ordered_centers):
                group_center = ordered_centers[group_cursor]
                group_members, group_x_centers = x_groups[group_center]
                insertion = bisect_left(group_x_centers, current_x_center)
                left, right = insertion - 1, insertion
                found = False
                while left >= 0 or right < len(group_members):
                    if left < 0:
                        selected = right
                        right += 1
                    elif right >= len(group_members):
                        selected = left
                        left -= 1
                    else:
                        left_key = (
                            abs(group_x_centers[left] - current_x_center),
                            group_members[left].observation_id,
                        )
                        right_key = (
                            abs(group_x_centers[right] - current_x_center),
                            group_members[right].observation_id,
                        )
                        if left_key <= right_key:
                            selected = left
                            left -= 1
                        else:
                            selected = right
                            right += 1
                    other = group_members[selected]
                    comparisons += 1
                    if comparisons > comparison_budget:
                        raise ValueError(
                            "notation geometry comparison limit exceeded; no partial graph was returned"
                        )
                    if (
                        _interval_overlap(current_x_interval, interval(other, 0)) < 0
                        and _interval_overlap(current_y_interval, interval(other, 1)) < 0
                    ):
                        pairs.add(tuple(sorted((current.observation_id, other.observation_id))))
                        found = True
                        break
                if found:
                    break
                group_cursor += step
    return pairs, comparisons


def _glyph_local_pair_measurements(
    base: SpatialObservation,
    child: SpatialObservation,
) -> tuple[dict[str, float], dict[str, str]]:
    """Measure a child in the exact base glyph quad frame when both quads exist."""
    base_geometry = base.glyph_geometry
    child_geometry = child.glyph_geometry
    if (
        base_geometry is None or child_geometry is None
        or base_geometry.status != "available"
        or child_geometry.status != "available"
        or base_geometry.corners_ul_ur_ll_lr is None
        or child_geometry.corners_ul_ur_ll_lr is None
        or base.coordinate_space is None
        or base.coordinate_space != child.coordinate_space
        or base_geometry.coordinate_space != child_geometry.coordinate_space
    ):
        return {}, {"glyph_local_frame_status": "unavailable"}

    ul, ur, ll, _lr = base_geometry.corners_ul_ur_ll_lr
    child_corners = child_geometry.corners_ul_ur_ll_lr
    ux, uy = ur[0] - ul[0], ur[1] - ul[1]
    vx, vy = ll[0] - ul[0], ll[1] - ul[1]
    determinant = ux * vy - uy * vx
    if not math.isfinite(determinant) or determinant == 0.0:
        return {}, {"glyph_local_frame_status": "degenerate_basis"}

    aa = ux * ux + uy * uy
    ab = ux * vx + uy * vy
    bb = vx * vx + vy * vy
    trace = aa + bb
    discriminant = math.sqrt(max(0.0, (aa - bb) ** 2 + 4.0 * ab * ab))
    lambda_max = (trace + discriminant) / 2.0
    lambda_min = (trace - discriminant) / 2.0
    if lambda_min <= 0.0 or not math.isfinite(lambda_max):
        return {}, {"glyph_local_frame_status": "singular_basis"}
    condition_number = math.sqrt(lambda_max / lambda_min)
    epsilon = math.ulp(1.0)
    gamma_64 = (64.0 * epsilon) / (1.0 - 64.0 * epsilon)
    relative_error_bound = condition_number * gamma_64
    coordinate_scale = max(
        1.0,
        *(abs(value) for point in (*base_geometry.corners_ul_ur_ll_lr, *child_geometry.corners_ul_ur_ll_lr)
          for value in point),
    )
    minimum_singular_value = math.sqrt(lambda_min)
    absolute_error_bound = (
        relative_error_bound * coordinate_scale / minimum_singular_value
    )
    if (
        not math.isfinite(relative_error_bound)
        or not math.isfinite(absolute_error_bound)
        or relative_error_bound >= 1.0
    ):
        return {}, {"glyph_local_frame_status": "unbounded_numeric_error"}

    child_center = (
        sum(point[0] for point in child_corners) / 4.0,
        sum(point[1] for point in child_corners) / 4.0,
    )
    dx, dy = child_center[0] - ul[0], child_center[1] - ul[1]
    local_u = (dx * vy - dy * vx) / determinant
    local_v = (ux * dy - uy * dx) / determinant
    base_u = math.hypot(ux, uy)
    base_v = math.hypot(vx, vy)
    child_ul, child_ur, child_ll, _child_lr = child_corners
    child_u = math.hypot(child_ur[0] - child_ul[0], child_ur[1] - child_ul[1])
    child_v = math.hypot(child_ll[0] - child_ul[0], child_ll[1] - child_ul[1])
    if min(base_u, base_v) <= 0.0:
        return {}, {"glyph_local_frame_status": "degenerate_scale"}
    error_u = absolute_error_bound
    error_v = absolute_error_bound
    measurements = {
        "glyph_local_u": local_u,
        "glyph_local_v": local_v,
        "glyph_local_u_error_bound": error_u,
        "glyph_local_v_error_bound": error_v,
        "glyph_local_u_lower": local_u - error_u,
        "glyph_local_u_upper": local_u + error_u,
        "glyph_local_v_lower": local_v - error_v,
        "glyph_local_v_upper": local_v + error_v,
        "glyph_local_condition_number": condition_number,
        "glyph_local_relative_numeric_error_bound": relative_error_bound,
        "glyph_local_absolute_numeric_error_bound": absolute_error_bound,
        "child_to_base_width_ratio": child_u / base_u,
        "child_to_base_height_ratio": child_v / base_v,
    }
    if not all(math.isfinite(value) for value in measurements.values()):
        return {}, {"glyph_local_frame_status": "non_finite_result"}
    return measurements, {
        "glyph_local_frame_status": "available",
        "glyph_local_frame_basis": "provider_quad_basis",
        "glyph_local_uncertainty": "numeric_error_only",
    }


def _build_common_writing_frames(
    spatial_map: PageSpatialMap,
    observations: Sequence[SpatialObservation],
    attribution_by_id: Mapping[str, NotationObservationOwnerAttribution],
    position_by_id: Mapping[str, ScriptPositionEvidence],
    layout_region_references: Mapping[str, tuple[NotationPageRegionReference, ...]],
) -> tuple[list[NotationWritingFrame], dict[str, str]]:
    """Build robust common bases per exact owner, region, direction and coordinate scope."""
    grouped: dict[
        tuple[tuple[NotationOwnerReference, ...], str, tuple[str, ...], tuple[float, float]],
        list[tuple[SpatialObservation, tuple[tuple[float, float], ...] | None]],
    ] = defaultdict(list)
    for observation in observations:
        attribution = attribution_by_id.get(observation.observation_id)
        position = position_by_id.get(observation.observation_id)
        if (
            observation.kind != "text_character"
            or attribution is None or attribution.status != "attributed"
            or not attribution.owner_path
            or any(item.element_type == "page_root" for item in attribution.owner_path)
            or position is None or observation.coordinate_space is None
        ):
            continue
        geometry = observation.glyph_geometry
        corners = (
            geometry.corners_ul_ur_ll_lr
            if geometry is not None and geometry.status == "available"
            else None
        )
        regions = tuple(sorted(
            item.region_candidate_id
            for item in layout_region_references.get(observation.observation_id, ())
        ))
        key = (
            attribution.owner_path, observation.coordinate_space, regions,
            position.writing_direction,
        )
        grouped[key].append((observation, corners))

    frames: list[NotationWritingFrame] = []
    observation_to_frame: dict[str, str] = {}

    def publish_frame(
        owner_path: tuple[NotationOwnerReference, ...],
        coordinate_space: str,
        region_ids: tuple[str, ...],
        direction: tuple[float, float],
        members: list[tuple[SpatialObservation, tuple[tuple[float, float], ...] | None]],
        basis_kind: Literal["provider_quad_common", "direction_only"],
    ) -> None:
        if len(members) < 2:
            return
        if basis_kind == "provider_quad_common":
            usable = [
                (observation, corners) for observation, corners in members
                if corners is not None
            ]
            if len(usable) < 2:
                return
            vectors: list[tuple[tuple[float, float], tuple[float, float], tuple[float, float]]] = []
            expected_normal = (-direction[1], direction[0])
            for observation, corners in usable:
                assert corners is not None
                ul, ur, ll, _lr = corners
                along = (ur[0] - ul[0], ur[1] - ul[1])
                normal = (ll[0] - ul[0], ll[1] - ul[1])
                if along[0] * direction[0] + along[1] * direction[1] < 0:
                    along = (-along[0], -along[1])
                if normal[0] * expected_normal[0] + normal[1] * expected_normal[1] < 0:
                    normal = (-normal[0], -normal[1])
                vectors.append((ul, along, normal))
            origin = (
                median(item[0][0] for item in vectors),
                median(item[0][1] for item in vectors),
            )
            along_basis = (
                median(item[1][0] for item in vectors),
                median(item[1][1] for item in vectors),
            )
            normal_basis = (
                median(item[2][0] for item in vectors),
                median(item[2][1] for item in vectors),
            )
            residual_pairs = [
                (
                    math.hypot(item[1][0] - along_basis[0], item[1][1] - along_basis[1]),
                    math.hypot(item[2][0] - normal_basis[0], item[2][1] - normal_basis[1]),
                )
                for item in vectors
            ]
            contributors = [item[0] for item in usable]
        else:
            along_basis = direction
            normal_basis = (-direction[1], direction[0])
            origin = (0.0, 0.0)
            contributors = [item[0] for item in members]
            residual_pairs = [(0.0, 0.0) for _ in contributors]

        residual_values = [left + right for left, right in residual_pairs]
        median_residual = median(residual_values)
        mad_residual = median(abs(value - median_residual) for value in residual_values)
        contributor_ids = tuple(sorted(item.observation_id for item in contributors))
        scope_ids = tuple(sorted({
            candidate.observation_id
            for candidate in spatial_map.observations
            if (
                candidate.kind in {"text_character", "drawing_component"}
                and candidate.coordinate_space == coordinate_space
                and (candidate_attribution := attribution_by_id.get(candidate.observation_id)) is not None
                and candidate_attribution.status == "attributed"
                and candidate_attribution.owner_path == owner_path
                and (
                    candidate.observation_id in contributor_ids
                    or (
                        candidate.kind == "drawing_component"
                        and candidate.bounds is not None
                        and (
                            tuple(sorted(
                                item.region_candidate_id
                                for item in layout_region_references.get(
                                    candidate.observation_id, ()
                                )
                            )) == region_ids
                            or any(
                                member.bounds is not None
                                and min(candidate.bounds[2], member.bounds[2])
                                > max(candidate.bounds[0], member.bounds[0])
                                and min(candidate.bounds[3], member.bounds[3])
                                > max(candidate.bounds[1], member.bounds[1])
                                for member, _corners in members
                            )
                        )
                    )
                )
            )
        }))
        residual_by_id = {
            item.observation_id: residual
            for item, residual in zip(contributors, residual_pairs)
        }
        residuals = tuple(
            WritingFrameResidual(
                observation_id=observation_id,
                along_basis_residual=residual_by_id[observation_id][0],
                normal_basis_residual=residual_by_id[observation_id][1],
            )
            for observation_id in contributor_ids
        )
        determinant = (
            along_basis[0] * normal_basis[1]
            - along_basis[1] * normal_basis[0]
        )
        aa = along_basis[0] ** 2 + along_basis[1] ** 2
        ab = along_basis[0] * normal_basis[0] + along_basis[1] * normal_basis[1]
        bb = normal_basis[0] ** 2 + normal_basis[1] ** 2
        trace = aa + bb
        discriminant = math.sqrt(max(0.0, (aa - bb) ** 2 + 4.0 * ab * ab))
        lambda_max = (trace + discriminant) / 2.0
        lambda_min = (trace - discriminant) / 2.0
        condition_number = (
            math.sqrt(lambda_max / lambda_min)
            if lambda_min > 0.0 and math.isfinite(lambda_max) else math.inf
        )
        epsilon = math.ulp(1.0)
        gamma_64 = (64.0 * epsilon) / (1.0 - 64.0 * epsilon)
        relative_error_bound = condition_number * gamma_64
        if basis_kind == "provider_quad_common":
            coordinate_scale = max(
                1.0,
                *(abs(value) for observation, corners in usable
                  for point in corners or () for value in point),
            )
        else:
            coordinate_scale = max(
                1.0,
                *(abs(value) for observation, _corners in members
                  for value in (observation.bounds or (0.0, 0.0, 0.0, 0.0))),
            )
        minimum_singular_value = (
            math.sqrt(lambda_min) if lambda_min > 0.0 else 0.0
        )
        absolute_error_bound = (
            relative_error_bound * coordinate_scale / minimum_singular_value
            if minimum_singular_value > 0.0 else math.inf
        )
        status = (
            "available"
            if math.isfinite(determinant) and determinant != 0.0
            and math.isfinite(condition_number)
            and math.isfinite(relative_error_bound) and relative_error_bound < 1.0
            and math.isfinite(absolute_error_bound)
            else "unavailable"
        )
        condition_number_value = condition_number if math.isfinite(condition_number) else None
        relative_error_value = relative_error_bound if math.isfinite(relative_error_bound) else None
        absolute_error_value = absolute_error_bound if math.isfinite(absolute_error_bound) else None
        reason = None if status == "available" else "degenerate_or_numerically_unbounded_common_basis"
        payload = {
            "archive_id": spatial_map.archive_id,
            "source_index_sha256": spatial_map.source_index_sha256,
            "page_number": spatial_map.page_number,
            "owner_path": [item.model_dump(mode="json") for item in owner_path],
            "coordinate_space": coordinate_space,
            "region_candidate_ids": list(region_ids),
            "basis_kind": basis_kind,
            "writing_direction": list(direction),
            "origin": list(origin),
            "along_basis": list(along_basis),
            "normal_basis": list(normal_basis),
            "condition_number": condition_number_value,
            "relative_numeric_error_bound": relative_error_value,
            "absolute_numeric_error_bound": absolute_error_value,
            "contributing_observation_ids": list(contributor_ids),
            "scope_observation_ids": list(scope_ids),
            "residuals": [item.model_dump(mode="json") for item in residuals],
            "median_residual": median_residual,
            "mad_residual": mad_residual,
            "status": status,
            "reason": reason,
            "rule_version": "1.0",
        }
        frame = NotationWritingFrame(
            frame_id=_relationship_graph_identity_digest(payload),
            archive_id=spatial_map.archive_id,
            source_index_sha256=spatial_map.source_index_sha256,
            page_number=spatial_map.page_number,
            owner_path=owner_path,
            coordinate_space=coordinate_space,
            region_candidate_ids=region_ids,
            basis_kind=basis_kind,
            writing_direction=direction,
            origin=origin,
            along_basis=along_basis,
            normal_basis=normal_basis,
            condition_number=condition_number_value,
            relative_numeric_error_bound=relative_error_value,
            absolute_numeric_error_bound=absolute_error_value,
            contributing_observation_ids=contributor_ids,
            scope_observation_ids=scope_ids,
            residuals=residuals,
            median_residual=median_residual,
            mad_residual=mad_residual,
            status=status,  # type: ignore[arg-type]
            reason=reason,
        )
        frames.append(frame)
        if status == "available":
            for observation_id in contributor_ids:
                observation_to_frame[observation_id] = frame.frame_id

    for (owner_path, coordinate_space, region_ids, direction), members in sorted(
        grouped.items(),
        key=lambda item: (
            tuple((owner.element_id, owner.element_type) for owner in item[0][0]),
            item[0][1], item[0][2], item[0][3],
        ),
    ):
        quad_members = [item for item in members if item[1] is not None]
        fallback_members = [item for item in members if item[1] is None]
        if len(quad_members) >= 2:
            publish_frame(
                owner_path, coordinate_space, region_ids, direction,
                quad_members, "provider_quad_common",
            )
        if len(fallback_members) >= 2:
            publish_frame(
                owner_path, coordinate_space, region_ids, direction,
                fallback_members, "direction_only",
            )
        elif len(quad_members) < 2 and len(members) >= 2:
            publish_frame(
                owner_path, coordinate_space, region_ids, direction,
                members, "direction_only",
            )
    return sorted(frames, key=lambda item: item.frame_id), observation_to_frame


def _geometry_pair_measurements(
    source: SpatialObservation, target: SpatialObservation
) -> tuple[dict[str, float], dict[str, str]]:
    assert source.bounds is not None and target.bounds is not None
    sx0, sy0, sx1, sy1 = source.bounds
    tx0, ty0, tx1, ty1 = target.bounds
    overlap_x = _interval_overlap((sx0, sx1), (tx0, tx1))
    overlap_y = _interval_overlap((sy0, sy1), (ty0, ty1))
    gap_x = max(0.0, -overlap_x)
    gap_y = max(0.0, -overlap_y)
    measurements = {
        "x_min_edge_delta": tx0 - sx0,
        "x_max_edge_delta": tx1 - sx1,
        "y_min_edge_delta": ty0 - sy0,
        "y_max_edge_delta": ty1 - sy1,
        "center_delta_x": ((tx0 + tx1) - (sx0 + sx1)) / 2,
        "center_delta_y": ((ty0 + ty1) - (sy0 + sy1)) / 2,
        "horizontal_interval_overlap": overlap_x,
        "vertical_interval_overlap": overlap_y,
        "horizontal_interval_gap": gap_x,
        "vertical_interval_gap": gap_y,
        "rectangle_separation": math.hypot(gap_x, gap_y),
    }
    if gap_x > 0 and gap_y > 0:
        horizontal_pair = (
            "source_x_max_to_target_x_min" if sx1 < tx0
            else "target_x_max_to_source_x_min"
        )
        vertical_pair = (
            "source_y_max_to_target_y_min" if sy1 < ty0
            else "target_y_max_to_source_y_min"
        )
        nearest_edge_pair = f"{horizontal_pair}+{vertical_pair}"
    elif gap_x > 0 or (overlap_x == 0 and overlap_y > 0):
        nearest_edge_pair = (
            "source_x_max_to_target_x_min" if sx1 <= tx0
            else "target_x_max_to_source_x_min"
        )
    elif gap_y > 0 or (overlap_y == 0 and overlap_x > 0):
        nearest_edge_pair = (
            "source_y_max_to_target_y_min" if sy1 <= ty0
            else "target_y_max_to_source_y_min"
        )
    elif overlap_x == 0 and overlap_y == 0:
        nearest_edge_pair = "corner_contact"
    else:
        nearest_edge_pair = "intersecting_or_overlapping"
    labels = {
        "horizontal_projection": (
            "overlap" if overlap_x > 0 else "contact" if overlap_x == 0 else "disjoint"
        ),
        "vertical_projection": (
            "overlap" if overlap_y > 0 else "contact" if overlap_y == 0 else "disjoint"
        ),
        "nearest_edge_pair": nearest_edge_pair,
        "exact_x_min_edge_alignment": str(sx0 == tx0).lower(),
        "exact_x_max_edge_alignment": str(sx1 == tx1).lower(),
        "exact_y_min_edge_alignment": str(sy0 == ty0).lower(),
        "exact_y_max_edge_alignment": str(sy1 == ty1).lower(),
    }
    local_measurements, local_labels = _glyph_local_pair_measurements(source, target)
    measurements.update(local_measurements)
    labels.update(local_labels)
    return measurements, labels


def _row_hypothesis_id(
    spatial_map: PageSpatialMap,
    coordinate_space: str,
    writing_frame_id: str,
    member_ids: tuple[str, ...],
    page_region_candidate_ids: tuple[str, ...],
) -> str:
    payload = {
        "archive_id": spatial_map.archive_id,
        "source_index_sha256": spatial_map.source_index_sha256,
        "page_number": spatial_map.page_number,
        "coordinate_space": coordinate_space,
        "writing_frame_id": writing_frame_id,
        "member_observation_ids": member_ids,
        "page_region_candidate_ids": page_region_candidate_ids,
        "rule_version": RELATIONSHIP_RULE_VERSION,
    }
    return hashlib.sha256(json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")).hexdigest()


def _row_hypotheses_for_group(
    spatial_map: PageSpatialMap,
    frame: NotationWritingFrame,
    observations: Sequence[SpatialObservation],
    *,
    comparison_budget: int,
    prior_comparisons: int = 0,
    previous_hypothesis_ids: Sequence[str] = (),
    previous_last_examined_candidate_key: tuple[str, ...] | None = None,
    region_ids_by_observation: Mapping[str, tuple[str, ...]],
) -> tuple[list[RowHypothesis], int]:
    """Build row cliques from one exact owner/region writing frame."""
    def normal_interval(
        observation: SpatialObservation,
    ) -> tuple[float, float, float] | None:
        points: tuple[tuple[float, float], ...]
        if frame.basis_kind == "provider_quad_common":
            if (
                observation.glyph_geometry is not None
                and observation.glyph_geometry.status == "available"
                and observation.glyph_geometry.corners_ul_ur_ll_lr is not None
            ):
                points = observation.glyph_geometry.corners_ul_ur_ll_lr
            elif observation.bounds is not None:
                x0, y0, x1, y1 = observation.bounds
                points = ((x0, y0), (x1, y0), (x0, y1), (x1, y1))
            else:
                return None
            ux, uy = frame.along_basis
            vx, vy = frame.normal_basis
            determinant = ux * vy - uy * vx
            if determinant == 0.0 or not math.isfinite(determinant):
                return None
            ulx, uly = frame.origin
            projected = []
            for x, y in points:
                dx, dy = x - ulx, y - uly
                local_v = (ux * dy - uy * dx) / determinant
                if not math.isfinite(local_v):
                    return None
                projected.append(local_v)
            error = frame.absolute_numeric_error_bound
            if error is None or not math.isfinite(error):
                return None
            return min(projected), max(projected), error
        if frame.basis_kind == "direction_only" and observation.bounds is not None:
            x0, y0, x1, y1 = observation.bounds
            nx, ny = frame.normal_basis
            values = (
                x0 * nx + y0 * ny, x1 * nx + y0 * ny,
                x0 * nx + y1 * ny, x1 * nx + y1 * ny,
            )
            error = frame.absolute_numeric_error_bound
            if error is None or not math.isfinite(error):
                return None
            return min(values), max(values), error
        return None

    interval_measurements = {
        item.observation_id: interval
        for item in observations
        if item.coordinate_space == frame.coordinate_space
        and (interval := normal_interval(item)) is not None
        and interval[1] > interval[0]
    }
    intervals = {
        observation_id: (values[0] - values[2], values[1] + values[2])
        for observation_id, values in interval_measurements.items()
    }
    ordered = sorted(
        (item for item in observations if item.observation_id in intervals),
        key=lambda item: (
            intervals[item.observation_id][0],
            intervals[item.observation_id][1],
            item.observation_id,
        ),
    )
    active: dict[str, SpatialObservation] = {}
    end_heap: list[tuple[float, str]] = []
    cliques: list[tuple[str, ...]] = []
    comparisons = 0
    last_examined_key: tuple[str, ...] | None = None

    def fail_frontier(next_key: tuple[str, ...]) -> None:
        report = _relationship_enumeration_report(
            spatial_map,
            producer_id="notation_row_hypotheses",
            attempted_count=prior_comparisons + comparisons,
            emitted_candidate_ids=tuple(previous_hypothesis_ids) + tuple(
                item.hypothesis_id for item in hypotheses
            ),
            last_examined_candidate_key=(
                last_examined_key or previous_last_examined_candidate_key
            ),
            next_unprocessed_candidate_key=next_key,
            limit_value=prior_comparisons + comparison_budget,
            complete=False,
            reason_code="row_hypothesis_budget_exhausted",
        )
        raise NotationEnumerationLimitError(
            report, partial_results=tuple(hypotheses)
        )

    index = 0
    while index < len(ordered):
        start = intervals[ordered[index].observation_id][0]
        while end_heap and end_heap[0][0] <= start:
            _end, expired_id = heapq.heappop(end_heap)
            active.pop(expired_id, None)
        same_start: list[SpatialObservation] = []
        while index < len(ordered) and intervals[ordered[index].observation_id][0] == start:
            same_start.append(ordered[index])
            index += 1
        for item in same_start:
            bottom = intervals[item.observation_id][1]
            active[item.observation_id] = item
            heapq.heappush(end_heap, (bottom, item.observation_id))
        next_start = (
            intervals[ordered[index].observation_id][0] if index < len(ordered) else None
        )
        if next_start is None or next_start >= end_heap[0][0]:
            clique = tuple(sorted(active))
            if len(clique) >= 2:
                cliques.append(clique)

    by_id = {item.observation_id: item for item in ordered}
    hypotheses: list[RowHypothesis] = []
    for members in cliques:
        comparisons += len(members)
        if comparisons > comparison_budget:
            fail_frontier(tuple(sorted(members)))
        interval_members: dict[tuple[float, float, float], list[str]] = defaultdict(list)
        for observation_id in members:
            interval_members[interval_measurements[observation_id]].append(observation_id)
        interval_groups: list[RowIntervalGroup] = []
        for (top, bottom, error_bound), observation_ids in sorted(interval_members.items()):
            sorted_ids = tuple(sorted(observation_ids))
            group_payload = {
                "archive_id": spatial_map.archive_id,
                "source_index_sha256": spatial_map.source_index_sha256,
                "page_number": spatial_map.page_number,
                "coordinate_space": frame.coordinate_space,
                "writing_frame_id": frame.frame_id,
                "normal_min": top,
                "normal_max": bottom,
                "normal_min_error_bound": error_bound,
                "normal_max_error_bound": error_bound,
                "member_observation_ids": sorted_ids,
                "rule_version": RELATIONSHIP_RULE_VERSION,
            }
            group_id = hashlib.sha256(json.dumps(
                group_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
            ).encode("utf-8")).hexdigest()
            interval_groups.append(RowIntervalGroup(
                group_id=group_id, normal_min=top, normal_max=bottom,
                normal_min_error_bound=error_bound,
                normal_max_error_bound=error_bound,
                member_observation_ids=sorted_ids,
            ))
        pair_measurements: list[RowPairMeasurement] = []
        for first, second in combinations(
            sorted(interval_groups, key=lambda item: item.group_id), 2
        ):
            comparisons += 1
            if comparisons > comparison_budget:
                fail_frontier(tuple(sorted(
                    (*members, first.group_id, second.group_id)
                )))
            overlap_lower = min(
                first.normal_max - first.normal_max_error_bound,
                second.normal_max - second.normal_max_error_bound,
            ) - max(
                first.normal_min + first.normal_min_error_bound,
                second.normal_min + second.normal_min_error_bound,
            )
            overlap_upper = min(
                first.normal_max + first.normal_max_error_bound,
                second.normal_max + second.normal_max_error_bound,
            ) - max(
                first.normal_min - first.normal_min_error_bound,
                second.normal_min - second.normal_min_error_bound,
            )
            if overlap_upper <= 0:
                raise ValueError("writing-frame row clique requires possible normal-interval overlap")
            pair_measurements.append(RowPairMeasurement(
                first_interval_group_id=first.group_id,
                second_interval_group_id=second.group_id,
                normal_interval_overlap_lower=overlap_lower,
                normal_interval_overlap_upper=overlap_upper,
                disposition="confirmed" if overlap_lower > 0 else "ambiguous",
            ))
        page_region_candidate_ids = tuple(sorted({
            region_id
            for observation_id in members
            for region_id in region_ids_by_observation.get(observation_id, ())
        }))
        hypotheses.append(RowHypothesis(
            hypothesis_id=_row_hypothesis_id(
                spatial_map, frame.coordinate_space, frame.frame_id, members,
                page_region_candidate_ids,
            ),
            page_number=spatial_map.page_number,
            coordinate_space=frame.coordinate_space,
            writing_frame_id=frame.frame_id,
            writing_frame_mode=frame.basis_kind,
            member_observation_ids=members,
            page_region_candidate_ids=page_region_candidate_ids,
            interval_groups=tuple(sorted(interval_groups, key=lambda item: item.group_id)),
            pairwise_measurements=tuple(pair_measurements),
        ))
        last_examined_key = members
    return hypotheses, comparisons


def build_notation_relationship_graph(
    spatial_map: PageSpatialMap,
    working_document: CanonicalDocument,
    *,
    layout_map: PageLayoutMap,
    max_candidate_edges: int = 100_000,
    max_geometry_comparisons: int = 1_000_000,
) -> NotationRelationshipGraph:
    """Build neutral relationships within the exact upstream canonical owner path.

    RAWDICT characters are the primary text atoms. Text-trace characters remain
    independently addressable evidence and are not joined to RAWDICT by array index.
    Missing owner attribution or geometry is reported, never guessed.
    """
    if max_candidate_edges < 1:
        raise ValueError("max_candidate_edges must be positive")
    if max_geometry_comparisons < 1:
        raise ValueError("max_geometry_comparisons must be positive")
    if spatial_map.page_number < 1:
        raise ValueError("spatial map page number must be positive")
    extraction = working_document.metadata.extraction
    if extraction is None or extraction.archive_id != spatial_map.archive_id:
        raise ValueError("CanonicalDocument B is not bound to the spatial-map capture archive")
    page_records = [
        page for page in working_document.pages
        if page.page_number == spatial_map.page_number
    ]
    if len(page_records) != 1:
        raise ValueError("CanonicalDocument must contain exactly one spatial-map page")
    page_record = page_records[0]
    if page_record.source_address.document_id != working_document.document_id:
        raise ValueError("CanonicalDocument page source belongs to another document")
    if (
        spatial_map.page_geometry is not None
        and page_record.geometry != spatial_map.page_geometry
    ):
        raise ValueError("CanonicalDocument page geometry differs from archived spatial evidence")

    if (
        layout_map.archive_id != spatial_map.archive_id
        or layout_map.source_index_sha256 != spatial_map.source_index_sha256
        or layout_map.page_number != spatial_map.page_number
    ):
        raise ValueError("page-layout map belongs to another archived page")
    layout_observation_ids = {
        item.observation_id for item in layout_map.observation_accounting
    }
    spatial_observation_ids = {
        item.observation_id for item in spatial_map.observations
    }
    if (
        len(layout_observation_ids) != len(layout_map.observation_accounting)
        or len(spatial_observation_ids) != len(spatial_map.observations)
        or layout_observation_ids != spatial_observation_ids
    ):
        raise ValueError(
            "page-layout map observation inventory differs from spatial evidence"
        )
    if (
        layout_map.page_geometry != spatial_map.page_geometry
        or layout_map.page_frame != spatial_map.page_frame
    ):
        raise ValueError(
            "page-layout map page frame differs from spatial evidence"
        )

    traversal_indices = {
        item.region_candidate_id: item.sequence_index
        for item in layout_map.traversal.entries
    }
    columns_by_region: dict[str, list[str]] = defaultdict(list)
    for entry in layout_map.traversal.entries:
        if entry.column_candidate_id is not None:
            columns_by_region[entry.region_candidate_id].append(
                entry.column_candidate_id
            )
    layout_region_references = {
        item.observation_id: tuple(sorted(
            (
                NotationPageRegionReference(
                    region_candidate_id=region_id,
                    traversal_index=traversal_indices.get(region_id),
                    column_candidate_ids=tuple(sorted(
                        columns_by_region.get(region_id, ())
                    )),
                )
                for region_id in item.region_candidate_ids
            ),
            key=lambda reference: (
                reference.region_candidate_id,
                -1 if reference.traversal_index is None else reference.traversal_index,
                reference.column_candidate_ids,
            ),
        ))
        for item in layout_map.spatial_elements
    }
    observation_page_regions = tuple(sorted(
        [
            (observation_id, reference)
            for observation_id, references in layout_region_references.items()
            for reference in references
        ],
        key=lambda item: (
            item[0], item[1].region_candidate_id,
            -1 if item[1].traversal_index is None else item[1].traversal_index,
            item[1].column_candidate_ids,
        ),
    ))
    region_ids_by_observation = {
        observation_id: tuple(sorted({
            reference.region_candidate_id for reference in references
        }))
        for observation_id, references in layout_region_references.items()
    }
    drawing_parent_by_component, drawing_parent_unavailable_reasons = (
        _drawing_parent_index(spatial_map)
    )

    correspondences, unmatched_rawdict_ids, unmatched_trace_ids, correspondence_report = (
        correlate_glyph_observations(
            spatial_map,
            max_candidate_edges=max_candidate_edges,
            max_geometry_comparisons=max_geometry_comparisons,
        )
    )

    correspondence_edge_count = (
        len(correspondence_report.emitted_candidate_ids)
    )
    remaining_candidate_edge_budget = max(
        0, max_candidate_edges - correspondence_edge_count
    )

    drawing_owner_bindings = _drawing_owner_binding_records(
        spatial_map, working_document
    )
    drawing_source_ids = {
        item.source_address_id for item in drawing_owner_bindings
    }
    canonical_owner_paths = _owner_paths(
        working_document,
        spatial_map.page_number,
        excluded_source_ids=drawing_source_ids,
    )
    page_root_paths: dict[str, tuple[NotationOwnerReference, ...]] = {}
    for observation in spatial_map.observations:
        if observation.kind != "text_character" or observation.source_address_id is None:
            continue
        block_index = observation.source_order[0] if observation.source_order else 0
        page_root_paths.setdefault(
            observation.source_address_id,
            (NotationOwnerReference(
                element_id=f"page:{spatial_map.page_number}:block:{block_index}",
                element_type="page_root",
            ),),
        )
    owner_paths = {**page_root_paths, **canonical_owner_paths}
    bound_drawing_source_ids = {
        item.source_address_id
        for item in drawing_owner_bindings
        if item.status == "bound"
    }
    owner_paths.update({
        item.source_address_id: item.owner_path
        for item in drawing_owner_bindings
        if item.status == "bound"
    })
    line_metadata = _line_metadata(spatial_map)
    span_flags = _span_flags_by_source(spatial_map)
    span_font_sizes = _span_font_sizes_by_source(spatial_map)

    owner_attributions: list[NotationObservationOwnerAttribution] = []
    owned_observations: list[tuple[SpatialObservation, tuple[NotationOwnerReference, ...]]] = []
    unowned_ids: list[str] = []
    for observation in spatial_map.observations:
        source_id = observation.source_address_id
        owner_path = owner_paths.get(source_id) if source_id is not None else None
        if owner_path is None:
            unowned_ids.append(observation.observation_id)
            owner_attributions.append(NotationObservationOwnerAttribution(
                observation_id=observation.observation_id,
                source_address_id=source_id,
                status="unattributed",
                basis=(
                    "source_address_not_bound" if source_id is not None
                    else "no_source_address"
                ),
            ))
        else:
            owner_attributions.append(NotationObservationOwnerAttribution(
                observation_id=observation.observation_id,
                source_address_id=source_id,
                status="attributed",
                basis=(
                    "canonical_source_address"
                    if source_id in canonical_owner_paths
                    or source_id in bound_drawing_source_ids
                    else "page_root_scope"
                ),
                owner_path=owner_path,
            ))
            owned_observations.append((observation, owner_path))

    characters_by_line: dict[LineKey, list[tuple[SpatialObservation, tuple[NotationOwnerReference, ...]]]] = defaultdict(list)
    source_characters_by_line: dict[
        tuple[OwnerKey, int, int],
        list[tuple[SpatialObservation, tuple[NotationOwnerReference, ...]]],
    ] = defaultdict(list)
    source_sequence_unresolved_lines: set[tuple[OwnerKey, int, int]] = set()
    source_sequence_unresolved_owners: set[OwnerKey] = set()
    bounded_by_owner_space: dict[tuple[OwnerKey, str], list[SpatialObservation]] = defaultdict(list)
    page_blockers_by_space: dict[str, list[SpatialObservation]] = defaultdict(list)
    unmeasured_reasons: dict[str, ScriptPositionMeasurementDisposition] = {}

    def mark_unmeasured(observation: SpatialObservation, reason: str, detail: str) -> None:
        unmeasured_reasons[observation.observation_id] = ScriptPositionMeasurementDisposition(
            observation_id=observation.observation_id,
            reason=reason,  # type: ignore[arg-type]
            detail=detail,
        )
    for observation in spatial_map.observations:
        if (
            observation.bounds is not None
            and observation.coordinate_space is not None
            and observation.kind not in _AGGREGATE_OBSERVATION_KINDS
            and observation.kind not in {"text_trace_character", "bboxlog_event"}
            and (
                observation.kind != "text_character"
                or _valid_observation_bounds(observation)
            )
        ):
            page_blockers_by_space[observation.coordinate_space].append(observation)

    for observation, owner_path in owned_observations:
        owner_key = notation_owner_key(owner_path)
        if (
            observation.bounds is not None
            and observation.coordinate_space is not None
            and observation.kind not in _AGGREGATE_OBSERVATION_KINDS
            and (
                observation.kind != "text_character"
                or _valid_observation_bounds(observation)
            )
        ):
            bounded_by_owner_space[(owner_key, observation.coordinate_space)].append(observation)
        if observation.kind != "text_character":
            continue
        if len(observation.source_order) >= 4:
            source_line_key = (
                owner_key, observation.source_order[0], observation.source_order[1]
            )
            source_characters_by_line[source_line_key].append(
                (observation, owner_path)
            )
        elif len(observation.source_order) >= 2:
            source_sequence_unresolved_lines.add((
                owner_key, observation.source_order[0], observation.source_order[1]
            ))
        else:
            source_sequence_unresolved_owners.add(owner_key)
        if len(observation.source_order) < 4:
            mark_unmeasured(
                observation, "missing_source_order",
                "RAWDICT character source order does not identify block, line and character position",
            )
            continue
        if observation.coordinate_space is None:
            mark_unmeasured(
                observation, "missing_coordinate_space",
                "character has no declared coordinate space",
            )
            continue
        if observation.origin is None:
            mark_unmeasured(
                observation, "missing_origin",
                "character origin is unavailable",
            )
            continue
        if observation.bounds is None:
            mark_unmeasured(
                observation, "missing_bounds",
                "character bounds are unavailable",
            )
            continue
        if not _valid_character_geometry(observation):
            mark_unmeasured(
                observation, "invalid_character_geometry",
                "character origin is non-finite, outside its bounds, or bounds are invalid",
            )
            continue
        block_index, line_index = observation.source_order[0], observation.source_order[1]
        line_key: LineKey = (
            owner_key, block_index, line_index, observation.coordinate_space
        )
        characters_by_line[line_key].append((observation, owner_path))

    script_positions: list[ScriptPositionEvidence] = []
    position_by_id: dict[str, ScriptPositionEvidence] = {}
    characters_by_owner_direction: dict[
        tuple[OwnerKey, str, tuple[float, float]], list[SpatialObservation]
    ] = defaultdict(list)
    for line_key, members in sorted(characters_by_line.items(), key=lambda item: item[0]):
        _, block_index, line_index, coordinate_space = line_key
        line_info = line_metadata.get((block_index, line_index))
        if line_info is None:
            for item, _owner_path in members:
                mark_unmeasured(
                    item, "missing_or_conflicting_line_basis",
                    "provider line direction or writing-mode metadata is missing, invalid, or contradictory",
                )
            continue
        direction, writing_mode = line_info
        raw_positions: list[tuple[SpatialObservation, tuple[NotationOwnerReference, ...], float, float, tuple[float, float], tuple[float, float]]] = []
        for observation, owner_path in members:
            if observation.origin is None:
                mark_unmeasured(
                    observation, "missing_origin",
                    "character origin is unavailable during local-axis projection",
                )
                continue
            along_origin, normal_origin = _project_point(observation.origin, direction)
            if observation.bounds is None:
                mark_unmeasured(
                    observation, "missing_bounds",
                    "character bounds are unavailable during local-axis projection",
                )
                continue
            along_bounds, normal_bounds = _project_bounds(observation.bounds, direction)
            raw_positions.append((
                observation, owner_path, along_origin, normal_origin,
                along_bounds, normal_bounds,
            ))
        if not raw_positions:
            continue
        # The controlled M1-B cases show that a median over every character is
        # pulled toward a sufficiently large raised/lowered population. Use the
        # largest captured TextPage span size as the ordinary-text reference
        # population; this is source typography evidence, not a semantic role.
        # If no usable span sizes were captured, retain the legacy all-character
        # median rather than inventing a font-size value.
        measured_sizes = [
            span_font_sizes.get(item[0].source_address_id or "")
            for item in raw_positions
        ]
        available_sizes = [value for value in measured_sizes if value is not None]
        if available_sizes:
            reference_size = max(available_sizes)
            reference_positions = [
                item for item, size in zip(raw_positions, measured_sizes)
                if size == reference_size
            ]
            reference_method = "largest_span_font_size_cohort_median"
        else:
            reference_positions = raw_positions
            reference_method = "all_character_median_unqualified"
        line_reference_normal = median(item[3] for item in reference_positions)
        reference_observation_ids = tuple(sorted(
            item[0].observation_id for item in reference_positions
        ))
        for observation, owner_path, along_origin, normal_origin, along_bounds, normal_bounds in raw_positions:
            source_id = observation.source_address_id
            if source_id is None:
                continue
            position = ScriptPositionEvidence(
                observation_id=observation.observation_id,
                source_address_id=source_id,
                owner_path=owner_path,
                coordinate_space=coordinate_space,
                writing_direction=direction,
                writing_mode=writing_mode,
                along_origin=along_origin,
                normal_origin=normal_origin,
                along_bounds=along_bounds,
                normal_bounds=normal_bounds,
                line_origin_reference_normal=line_reference_normal,
                normal_offset_from_line_reference=normal_origin - line_reference_normal,
                native_span_flags=span_flags.get(source_id),
                baseline_reference_method=reference_method,
                baseline_reference_observation_ids=reference_observation_ids,
                measurement_uncertainty_status="unavailable",
                position_classification_status="unqualified",
            )
            script_positions.append(position)
            position_by_id[observation.observation_id] = position
            characters_by_owner_direction[(
                notation_owner_key(owner_path), coordinate_space, direction
            )].append(observation)

    attribution_by_id = {item.observation_id: item for item in owner_attributions}
    writing_frames, observation_to_frame = _build_common_writing_frames(
        spatial_map,
        spatial_map.observations,
        attribution_by_id,
        position_by_id,
        layout_region_references,
    )
    if observation_to_frame:
        script_positions = [
            item.model_copy(update={
                "common_writing_frame_id": observation_to_frame.get(item.observation_id)
            })
            for item in script_positions
        ]
        position_by_id = {item.observation_id: item for item in script_positions}

    candidates: list[NotationRelationshipCandidate] = []
    page_geometry_candidates: list[PageGeometryCandidate] = []
    row_hypotheses: list[RowHypothesis] = []
    geometry_comparisons = correspondence_report.attempted_count
    # Provider sequence is a source-order relation, not a geometric one. Keep
    # it independent of coordinate-frame and glyph-geometry qualification so
    # an unmeasured character cannot silently disappear between two neighbors.
    for source_line_key, members in sorted(
        source_characters_by_line.items(), key=lambda item: item[0]
    ):
        owner_key, _block_index, _line_index = source_line_key
        if (
            owner_key in source_sequence_unresolved_owners
            or source_line_key in source_sequence_unresolved_lines
        ):
            continue
        members.sort(key=lambda item: (item[0].source_order, item[0].observation_id))
        for (left, owner_path), (right, _) in zip(members, members[1:]):
            _append_candidate(
                candidates,
                page_map=spatial_map,
                layout_region_references=layout_region_references,
                source=left,
                target=right,
                owner_path=owner_path,
                relationship_kind="provider_sequence",
                candidate_basis="provider_sequence",
                visibility="not_evaluated",
                coordinate_space=None,
                measurements={},
                drawing_parent_by_component=drawing_parent_by_component,
                drawing_parent_unavailable_reasons=drawing_parent_unavailable_reasons,
                max_candidate_edges=remaining_candidate_edge_budget,
            )

    for line_key, members in sorted(characters_by_line.items(), key=lambda item: item[0]):
        members.sort(key=lambda item: (item[0].source_order, item[0].observation_id))
        geometric_members = [
            (observation, owner_path, position_by_id[observation.observation_id])
            for observation, owner_path in members
            if observation.observation_id in position_by_id
        ]
        geometric_members.sort(key=lambda item: (
            item[2].along_origin, item[0].source_order, item[0].observation_id
        ))
        blockers = page_blockers_by_space.get(line_key[3], [])
        for (left, owner_path, left_position), (right, _, right_position) in zip(
            geometric_members, geometric_members[1:]
        ):
            start = _center(left.bounds) if left.bounds is not None else None
            end = _center(right.bounds) if right.bounds is not None else None
            if start is None or end is None:
                continue
            intervening = tuple(sorted(
                item.observation_id for item in blockers
                if item.observation_id not in {left.observation_id, right.observation_id}
                and item.bounds is not None
                and _segment_intersects_bounds(start, end, item.bounds)
            ))
            _append_candidate(
                candidates,
                page_map=spatial_map,
                layout_region_references=layout_region_references,
                source=left,
                target=right,
                owner_path=owner_path,
                relationship_kind="writing_direction_adjacency",
                candidate_basis="line_of_sight",
                visibility="blocked" if intervening else "clear",
                coordinate_space=left.coordinate_space,
                intervening_ids=intervening,
                measurements={
                    "along_origin_delta": (
                        right_position.along_origin - left_position.along_origin
                    ),
                },
                drawing_parent_by_component=drawing_parent_by_component,
                drawing_parent_unavailable_reasons=drawing_parent_unavailable_reasons,
                max_candidate_edges=remaining_candidate_edge_budget,
            )

    # A local-axis interval sweep finds cross-line geometric candidates. It is
    # an acceleration structure only; it does not partition the page or define owners.
    # Comparisons are made only when both observations share the same declared
    # writing-direction basis and coordinate frame.
    for (direction_key, observations) in sorted(
        characters_by_owner_direction.items(), key=lambda item: item[0]
    ):
        owner_key, coordinate_space, _direction = direction_key
        ordered = sorted(
            observations,
            key=lambda item: (
                position_by_id[item.observation_id].along_bounds[0],
                position_by_id[item.observation_id].along_bounds[1],
                item.observation_id,
            ),
        )
        active_by_line: dict[tuple[int, int], list[SpatialObservation]] = defaultdict(list)
        for current in ordered:
            if len(current.source_order) < 2:
                continue
            current_line = current.source_order[0], current.source_order[1]
            current_position = position_by_id[current.observation_id]
            for active_line in tuple(active_by_line):
                retained = [
                    previous for previous in active_by_line[active_line]
                    if position_by_id[previous.observation_id].along_bounds[1]
                    >= current_position.along_bounds[0]
                ]
                if retained:
                    active_by_line[active_line] = retained
                else:
                    del active_by_line[active_line]
            for previous_line, previous_members in active_by_line.items():
                if previous_line == current_line:
                    continue
                for previous in previous_members:
                    previous_position = position_by_id[previous.observation_id]
                    overlap = min(
                        previous_position.along_bounds[1],
                        current_position.along_bounds[1],
                    ) - max(
                        previous_position.along_bounds[0],
                        current_position.along_bounds[0],
                    )
                    if overlap < 0:
                        continue
                    owner_path = owner_paths.get(previous.source_address_id or "")
                    if owner_path is None or notation_owner_key(owner_path) != owner_key:
                        continue
                    _append_candidate(
                        candidates,
                        page_map=spatial_map,
                        layout_region_references=layout_region_references,
                        source=previous,
                        target=current,
                        owner_path=owner_path,
                        relationship_kind="cross_line_projection_overlap",
                        candidate_basis="non_line_of_sight_geometry",
                        visibility="not_evaluated",
                        coordinate_space=coordinate_space,
                        measurements={
                            "along_axis_overlap": overlap,
                        "normal_origin_delta": (
                            current_position.normal_origin
                            - previous_position.normal_origin
                        ),
                    },
                    drawing_parent_by_component=drawing_parent_by_component,
                    drawing_parent_unavailable_reasons=drawing_parent_unavailable_reasons,
                    max_candidate_edges=remaining_candidate_edge_budget,
                )
            active_by_line[current_line].append(current)

    # Horizontal drawing primitives receive neutral cross-line projection edges
    # to same-owner text characters. The resolver may evaluate these candidates;
    # this layer does not label them as fraction bars or assign operand roles.
    drawing_components_by_owner_space: dict[
        tuple[OwnerKey, str],
        list[tuple[SpatialObservation, tuple[NotationOwnerReference, ...]]],
    ] = defaultdict(list)
    for observation, owner_path in owned_observations:
        if (
            observation.kind == "drawing_component"
            and observation.attributes.get("provider_component_kind") == "l"
            and observation.bounds is not None
            and observation.coordinate_space is not None
        ):
            # Keep provider line primitives as raw geometry regardless of their
            # page-axis orientation or extent. The former fixed 0.25 page-unit
            # height cutoff was not a capture-precision bound and excluded vertical
            # or rotated line components. Projection overlap remains a neutral
            # candidate; it does not classify a primitive's semantic role.
            drawing_components_by_owner_space[
                (notation_owner_key(owner_path), observation.coordinate_space)
            ].append((observation, owner_path))

    for direction_key, text_members in sorted(
        characters_by_owner_direction.items(), key=lambda item: item[0]
    ):
        owner_key, coordinate_space, direction = direction_key
        drawing_members = drawing_components_by_owner_space.get(
            (owner_key, coordinate_space), ()
        )
        if not drawing_members:
            continue

        # Sweep projected intervals so work is proportional to overlapping
        # intervals/candidate edges rather than every drawing × character pair.
        events: list[tuple[float, int, str, str, Any]] = []
        for character in text_members:
            position = position_by_id[character.observation_id]
            events.append((
                position.along_bounds[0],
                1,
                character.observation_id,
                "text",
                (character, position),
            ))
        for drawing, owner_path in drawing_members:
            projected_bounds = _project_drawing_component(drawing, direction)
            if projected_bounds is None:
                continue
            along_bounds, normal_bounds = projected_bounds
            events.append((
                along_bounds[0],
                0,
                drawing.observation_id,
                "drawing",
                (drawing, owner_path, along_bounds, normal_bounds),
            ))
        events.sort(key=lambda item: (item[0], item[1], item[2]))

        active_text: dict[str, tuple[SpatialObservation, ScriptPositionEvidence]] = {}
        active_drawings: dict[
            str,
            tuple[
                SpatialObservation,
                tuple[NotationOwnerReference, ...],
                tuple[float, float],
                tuple[float, float],
            ],
        ] = {}
        for start, _kind_order, observation_id, event_kind, payload in events:
            active_text = {
                key: value for key, value in active_text.items()
                if value[1].along_bounds[1] >= start
            }
            active_drawings = {
                key: value for key, value in active_drawings.items()
                if value[2][1] >= start
            }
            if event_kind == "drawing":
                drawing, owner_path, along_bounds, normal_bounds = payload
                for character, position in active_text.values():
                    overlap = min(along_bounds[1], position.along_bounds[1]) - max(
                        along_bounds[0], position.along_bounds[0]
                    )
                    if overlap < 0:
                        continue
                    _append_candidate(
                        candidates,
                        page_map=spatial_map,
                        layout_region_references=layout_region_references,
                        source=drawing,
                        target=character,
                        owner_path=owner_path,
                        relationship_kind="cross_line_projection_overlap",
                        candidate_basis="non_line_of_sight_geometry",
                        visibility="not_evaluated",
                        coordinate_space=coordinate_space,
                        measurements={
                            "along_axis_overlap": overlap,
                            "normal_origin_delta": (
                                position.normal_origin
                                - (normal_bounds[0] + normal_bounds[1]) / 2
                            ),
                            "drawing_along_extent": along_bounds[1] - along_bounds[0],
                            "drawing_normal_extent": normal_bounds[1] - normal_bounds[0],
                        },
                        drawing_parent_by_component=drawing_parent_by_component,
                        drawing_parent_unavailable_reasons=drawing_parent_unavailable_reasons,
                        text_direction=direction,
                        max_candidate_edges=remaining_candidate_edge_budget,
                    )
                active_drawings[observation_id] = payload
            else:
                character, position = payload
                for drawing, owner_path, along_bounds, normal_bounds in active_drawings.values():
                    overlap = min(along_bounds[1], position.along_bounds[1]) - max(
                        along_bounds[0], position.along_bounds[0]
                    )
                    if overlap < 0:
                        continue
                    _append_candidate(
                        candidates,
                        page_map=spatial_map,
                        layout_region_references=layout_region_references,
                        source=drawing,
                        target=character,
                        owner_path=owner_path,
                        relationship_kind="cross_line_projection_overlap",
                        candidate_basis="non_line_of_sight_geometry",
                        visibility="not_evaluated",
                        coordinate_space=coordinate_space,
                        measurements={
                            "along_axis_overlap": overlap,
                            "normal_origin_delta": (
                                position.normal_origin
                                - (normal_bounds[0] + normal_bounds[1]) / 2
                            ),
                            "drawing_along_extent": along_bounds[1] - along_bounds[0],
                            "drawing_normal_extent": normal_bounds[1] - normal_bounds[0],
                        },
                        drawing_parent_by_component=drawing_parent_by_component,
                        drawing_parent_unavailable_reasons=drawing_parent_unavailable_reasons,
                        text_direction=direction,
                        max_candidate_edges=remaining_candidate_edge_budget,
                    )
                active_text[observation_id] = payload

    # General bounds-overlap candidates include owned drawing and image observations.
    # Aggregate text block/span boxes are excluded so they cannot occlude their own atoms.
    for (owner_space, observations) in sorted(
        bounded_by_owner_space.items(), key=lambda item: item[0]
    ):
        owner_key, coordinate_space = owner_space
        ordered = sorted(
            observations,
            key=lambda item: (
                item.bounds[0] if item.bounds is not None else 0.0,
                item.bounds[2] if item.bounds is not None else 0.0,
                item.observation_id,
            ),
        )
        active: list[SpatialObservation] = []
        for current in ordered:
            if current.bounds is None:
                continue
            active = [
                previous for previous in active
                if previous.bounds is not None and previous.bounds[2] >= current.bounds[0]
            ]
            for previous in active:
                if previous.bounds is None:
                    continue
                overlap_x = min(previous.bounds[2], current.bounds[2]) - max(
                    previous.bounds[0], current.bounds[0]
                )
                overlap_y = min(previous.bounds[3], current.bounds[3]) - max(
                    previous.bounds[1], current.bounds[1]
                )
                if overlap_x < 0 or overlap_y < 0:
                    continue
                owner_path = owner_paths.get(previous.source_address_id or "")
                if owner_path is None or notation_owner_key(owner_path) != owner_key:
                    continue
                _append_candidate(
                    candidates,
                    page_map=spatial_map,
                    layout_region_references=layout_region_references,
                    source=previous,
                    target=current,
                    owner_path=owner_path,
                    relationship_kind="bounds_overlap_candidate",
                    candidate_basis="non_line_of_sight_geometry",
                    visibility="not_evaluated",
                    coordinate_space=coordinate_space,
                    measurements={
                        "page_x_overlap": overlap_x,
                        "page_y_overlap": overlap_y,
                    },
                    drawing_parent_by_component=drawing_parent_by_component,
                    drawing_parent_unavailable_reasons=drawing_parent_unavailable_reasons,
                    max_candidate_edges=remaining_candidate_edge_budget,
                )
            active.append(current)


    # C1/C2 geometry uses existing P2-backed atoms in a shared declared frame.
    # Page-relative y ordering requires the observation frame to match the
    # captured page text coordinate frame. Row hypotheses use writing frames below.
    page_frame = spatial_map.page_frame
    page_coordinate_space = (
        PAGE_Y_DOWN_COORDINATE_SPACE
        if page_frame is not None
        and page_frame.page_rect_displayed is not None
        and page_frame.text_coordinate_space == PAGE_Y_DOWN_COORDINATE_SPACE
        else None
    )
    geometry_groups: dict[str, list[SpatialObservation]] = defaultdict(list)
    eligible_geometry_kinds = {"text_character", "drawing_component", "image_occurrence"}
    for observation in spatial_map.observations:
        if (
            observation.kind in eligible_geometry_kinds
            and observation.bounds is not None
            and observation.coordinate_space is not None
        ):
            geometry_groups[observation.coordinate_space].append(observation)

    for coordinate_space, members in sorted(geometry_groups.items()):
        by_id = {item.observation_id: item for item in members}
        horizontal_pairs, used = _nearest_projection_pairs(
            members, primary_axis=0,
            comparison_budget=max_geometry_comparisons - geometry_comparisons,
        )
        geometry_comparisons += used
        vertical_pairs, used = _nearest_projection_pairs(
            members,
            primary_axis=1,
            comparison_budget=max_geometry_comparisons - geometry_comparisons,
        )
        geometry_comparisons += used
        diagonal_pairs, used = _nearest_diagonal_pairs(
            members,
            comparison_budget=max_geometry_comparisons - geometry_comparisons,
        )
        geometry_comparisons += used

        for first_id, second_id in sorted(horizontal_pairs | vertical_pairs | diagonal_pairs):
            source, target = by_id[first_id], by_id[second_id]
            measurements, labels = _geometry_pair_measurements(source, target)
            search_axes = []
            pair = (first_id, second_id)
            if pair in horizontal_pairs:
                search_axes.append("horizontal")
            if pair in vertical_pairs:
                search_axes.append("vertical")
            if pair in diagonal_pairs:
                search_axes.append("diagonal")
            labels["neighbor_search_axes"] = "+".join(search_axes)
            _append_page_geometry_candidate(
                page_geometry_candidates,
                page_map=spatial_map,
                layout_region_references=layout_region_references,
                attribution_by_id=attribution_by_id,
                source=source,
                target=target,
                relationship_kind="alignment_edge_proximity",
                coordinate_space=coordinate_space,
                measurements=measurements,
                measurement_labels=labels,
                drawing_parent_by_component=drawing_parent_by_component,
                drawing_parent_unavailable_reasons=drawing_parent_unavailable_reasons,
                max_candidate_edges=remaining_candidate_edge_budget,
                existing_candidate_count=len(candidates),
            )

        # Above/below is page-relative, never derived from the text writing axis.
        # It is emitted only when the source frame is explicitly the captured
        # page text coordinate frame; otherwise the graph abstains for this family.
        if coordinate_space == page_coordinate_space:
            for first_id, second_id in sorted(vertical_pairs):
                first, second = by_id[first_id], by_id[second_id]
                assert first.bounds is not None and second.bounds is not None
                first_center_y = (first.bounds[1] + first.bounds[3]) / 2
                second_center_y = (second.bounds[1] + second.bounds[3]) / 2
                if first_center_y == second_center_y:
                    continue
                source, target = (
                    (first, second) if first_center_y < second_center_y
                    else (second, first)
                )
                measurements, labels = _geometry_pair_measurements(source, target)
                measurements["vertical_interval_gap"] = max(
                    0.0,
                    source.bounds[1] - target.bounds[3],
                    target.bounds[1] - source.bounds[3],
                )
                measurements["horizontal_interval_overlap"] = _interval_overlap(
                    (source.bounds[0], source.bounds[2]),
                    (target.bounds[0], target.bounds[2]),
                )
                measurements["page_y_center_delta"] = (
                    (target.bounds[1] + target.bounds[3])
                    - (source.bounds[1] + source.bounds[3])
                ) / 2
                labels["page_vertical_order"] = "source_above_target"
                _append_page_geometry_candidate(
                    page_geometry_candidates,
                    page_map=spatial_map,
                    layout_region_references=layout_region_references,
                    attribution_by_id=attribution_by_id,
                    source=source,
                    target=target,
                    relationship_kind="page_above_below",
                    coordinate_space=coordinate_space,
                    measurements=measurements,
                    measurement_labels=labels,
                    drawing_parent_by_component=drawing_parent_by_component,
                    drawing_parent_unavailable_reasons=drawing_parent_unavailable_reasons,
                    max_candidate_edges=remaining_candidate_edge_budget,
                    existing_candidate_count=len(candidates),
                )

    observations_by_id = {
        item.observation_id: item for item in spatial_map.observations
    }
    row_budget_report: NotationEnumerationReport | None = None
    for frame in writing_frames:
        if frame.status != "available":
            continue
        frame_members = [
            observations_by_id[item]
            for item in frame.scope_observation_ids
            if item in observations_by_id
        ]
        try:
            hypotheses, used = _row_hypotheses_for_group(
                spatial_map,
                frame,
                frame_members,
                comparison_budget=max_geometry_comparisons - geometry_comparisons,
                prior_comparisons=(
                    geometry_comparisons - correspondence_report.attempted_count
                ),
                previous_hypothesis_ids=tuple(
                    item.hypothesis_id for item in row_hypotheses
                ),
                previous_last_examined_candidate_key=(
                    tuple(sorted(row_hypotheses[-1].member_observation_ids))
                    if row_hypotheses else None
                ),
                region_ids_by_observation=region_ids_by_observation,
            )
        except NotationEnumerationLimitError as error:
            row_hypotheses.extend(
                item for item in error.partial_results
                if isinstance(item, RowHypothesis)
            )
            row_budget_report = error.report
            geometry_comparisons = (
                correspondence_report.attempted_count + error.report.attempted_count
            )
            break
        geometry_comparisons += used
        row_hypotheses.extend(hypotheses)

    row_report = row_budget_report or _relationship_enumeration_report(
        spatial_map,
        producer_id="notation_row_hypotheses",
        attempted_count=geometry_comparisons - correspondence_report.attempted_count,
        emitted_candidate_ids=tuple(
            item.hypothesis_id for item in sorted(
                row_hypotheses, key=lambda item: item.hypothesis_id
            )
        ),
        last_examined_candidate_key=(
            tuple(sorted(row_hypotheses[-1].member_observation_ids))
            if row_hypotheses else None
        ),
        next_unprocessed_candidate_key=None,
        limit_value=max(
            0, max_geometry_comparisons - correspondence_report.attempted_count
        ),
        complete=True,
        reason_code=None,
    )
    relationship_enumeration_reports = tuple(sorted(
        (correspondence_report, row_report), key=lambda item: item.report_id
    ))

    row_owner_scopes: list[RowHypothesis] = []
    for hypothesis in row_hypotheses:
        member_attributions = [attribution_by_id[item] for item in hypothesis.member_observation_ids]
        if any(item.status == "unattributed" for item in member_attributions):
            owner_scope = "contains_unattributed"
        elif len({item.owner_path for item in member_attributions}) > 1:
            owner_scope = "cross_owner"
        else:
            owner_scope = "single_owner"
        row_owner_scopes.append(hypothesis.model_copy(update={"owner_scope": owner_scope}))
    row_hypotheses = row_owner_scopes

    row_membership_counts: dict[str, int] = defaultdict(int)
    for hypothesis in row_hypotheses:
        for observation_id in hypothesis.member_observation_ids:
            row_membership_counts[observation_id] += 1
    row_hypotheses = [
        item.model_copy(update={
            "ambiguity_status": (
                "competing_memberships"
                if any(row_membership_counts[member] > 1 for member in item.member_observation_ids)
                else "unambiguous"
            )
        })
        for item in row_hypotheses
    ]

    coverage_reasons: set[str] = set()
    if layout_map.traversal.disposition == "partial":
        coverage_reasons.add("traversal_partial")
    elif layout_map.traversal.disposition == "unresolved":
        coverage_reasons.add("traversal_unresolved")
    if layout_map.disposition == "observation_unavailable" or spatial_map.page_status != "captured":
        coverage_reasons.add("layout_observation_unavailable")
    unassigned_region_observations = {
        item.observation_id
        for item in layout_map.spatial_elements
        if not item.region_candidate_ids and item.source_address_id is not None
    }
    if any(
        item.observation_id in unassigned_region_observations
        and item.kind == "text_character"
        for item in spatial_map.observations
    ):
        coverage_reasons.add("unassigned_native_text")
    if any(
        item.observation_id in unassigned_region_observations
        and item.kind == "drawing_component"
        for item in spatial_map.observations
    ):
        coverage_reasons.add("unassigned_native_drawing")
    if any(
        item.geometry_disposition != "complete"
        for item in layout_map.region_candidates
    ):
        coverage_reasons.add("region_geometry_incomplete")
    elements_by_region: dict[str, list[PageLayoutSpatialElement]] = defaultdict(list)
    for element in layout_map.spatial_elements:
        for region_id in element.region_candidate_ids:
            elements_by_region[region_id].append(element)
    for region_id, elements in elements_by_region.items():
        if (
            any(
                item.kind in {"image_occurrence", "image_resource"}
                and item.source_address_id is not None
                for item in elements
            )
            and not any(
                item.kind == "text_character" and item.source_address_id is not None
                for item in elements
            )
        ):
            coverage_reasons.add("image_only_content_unsupported")
            break
    if not row_report.complete:
        coverage_reasons.add("region_hypothesis_budget_exhausted")
    coverage_disposition = (
        "unavailable" if "layout_observation_unavailable" in coverage_reasons
        else "partial" if coverage_reasons
        else "complete"
    )
    scope_qualification = NotationScopeQualification(
        layout_map_id=layout_map.page_layout_id,
        reading_order_status=working_document.reading_order.status,
        page_layout_traversal_disposition=layout_map.traversal.disposition,
        region_coverage_disposition=coverage_disposition,
        region_coverage_reasons=tuple(sorted(coverage_reasons)),
        global_resolution_eligible=True,
        blocking_reasons=(),
    )

    graph_payload = {
        "archive_id": spatial_map.archive_id,
        "source_index_sha256": spatial_map.source_index_sha256,
        "document_id": working_document.document_id,
        "page_number": spatial_map.page_number,
        "layout_map_id": layout_map.page_layout_id,
        "scope_qualification": scope_qualification.model_dump(mode="json"),
        "owner_attributions": [
            item.model_dump(mode="json")
            for item in sorted(owner_attributions, key=lambda value: value.observation_id)
        ],
        "drawing_owner_bindings": [
            item.model_dump(mode="json")
            for item in drawing_owner_bindings
        ],
        "script_positions": [
            item.model_dump(mode="json")
            for item in sorted(script_positions, key=lambda value: value.observation_id)
        ],
        "candidates": [
            item.model_dump(mode="json")
            for item in sorted(candidates, key=lambda value: value.candidate_id)
        ],
        "page_geometry_candidates": [
            item.model_dump(mode="json")
            for item in sorted(page_geometry_candidates, key=lambda value: value.candidate_id)
        ],
        "row_hypotheses": [
            item.model_dump(mode="json")
            for item in sorted(row_hypotheses, key=lambda value: value.hypothesis_id)
        ],
        "observation_page_regions": [
            (observation_id, reference.model_dump(mode="json"))
            for observation_id, reference in observation_page_regions
        ],
        "unowned_observation_ids": sorted(unowned_ids),
        "unmeasured_character_ids": sorted(unmeasured_reasons),
        "measurement_dispositions": [
            item.model_dump(mode="json")
            for item in sorted(unmeasured_reasons.values(), key=lambda value: value.observation_id)
        ],
        "correspondences": [
            item.model_dump(mode="json")
            for item in sorted(correspondences, key=lambda value: value.correspondence_id)
        ],
        "unmatched_rawdict_observation_ids": sorted(unmatched_rawdict_ids),
        "unmatched_trace_observation_ids": sorted(unmatched_trace_ids),
        "enumeration_reports": [
            item.model_dump(mode="json")
            for item in relationship_enumeration_reports
        ],
        "writing_frames": [
            item.model_dump(mode="json")
            for item in sorted(writing_frames, key=lambda value: value.frame_id)
        ],
        "producer": RELATIONSHIP_PRODUCER,
        "rule_version": RELATIONSHIP_RULE_VERSION,
    }
    graph_id = _relationship_graph_identity_digest(graph_payload)
    return NotationRelationshipGraph(
        graph_id=graph_id,
        archive_id=spatial_map.archive_id,
        source_index_sha256=spatial_map.source_index_sha256,
        document_id=working_document.document_id,
        page_number=spatial_map.page_number,
        layout_map_id=layout_map.page_layout_id,
        scope_qualification=scope_qualification,
        owner_attributions=tuple(sorted(
            owner_attributions, key=lambda item: item.observation_id
        )),
        drawing_owner_bindings=drawing_owner_bindings,
        script_positions=tuple(sorted(
            script_positions, key=lambda item: item.observation_id
        )),
        candidates=tuple(sorted(
            candidates, key=lambda item: item.candidate_id
        )),
        page_geometry_candidates=tuple(sorted(
            page_geometry_candidates, key=lambda item: item.candidate_id
        )),
        row_hypotheses=tuple(sorted(
            row_hypotheses, key=lambda item: item.hypothesis_id
        )),
        observation_page_regions=observation_page_regions,
        unowned_observation_ids=tuple(sorted(unowned_ids)),
        unmeasured_character_ids=tuple(sorted(unmeasured_reasons)),
        measurement_dispositions=tuple(sorted(
            unmeasured_reasons.values(), key=lambda item: item.observation_id
        )),
        correspondences=correspondences,
        unmatched_rawdict_observation_ids=unmatched_rawdict_ids,
        unmatched_trace_observation_ids=unmatched_trace_ids,
        enumeration_reports=relationship_enumeration_reports,
        writing_frames=tuple(writing_frames),
    )
