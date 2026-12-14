"""Conservative page-layout inventory over existing P1/P2 observations.

This module builds source-hierarchy region candidates and neutral geometric
relationships. It never infers semantic regions, columns, reading order, or
hard membership from geometry. Those memberships require an explicit review
bound to the exact archived page and its source visual evidence.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from learning_platform.models.v1.document import PageGeometry
from learning_platform.pipeline.v1.specialists.notation_evidence import (
    PageFrameEvidence,
    PageSpatialMap,
    SpatialObservation,
)

PAGE_LAYOUT_PRODUCER = "page_layout"
PAGE_LAYOUT_RULE_VERSION = "1.0"

LayoutDisposition = Literal[
    "supported_region_map",
    "partial_region_map",
    "conflicting_region_map",
    "insufficient_evidence",
    "observation_unavailable",
]
MembershipDisposition = Literal["supported", "candidate", "conflicting", "unresolved"]


def _digest(payload: object) -> str:
    encoded = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _valid_bounds(bounds: tuple[float, float, float, float]) -> bool:
    x0, y0, x1, y1 = bounds
    return (
        all(math.isfinite(value) for value in bounds)
        and x1 >= x0
        and y1 >= y0
    )


class PageLayoutComponentBounds(BaseModel):
    """One component's original bounds; never replaced by a region envelope."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    observation_id: str = Field(min_length=64, max_length=64)
    bounds: tuple[float, float, float, float]
    coordinate_space: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_bounds(self) -> PageLayoutComponentBounds:
        if not _valid_bounds(self.bounds):
            raise ValueError("component bounds must be finite and non-negative")
        return self


class PageLayoutRegionCandidate(BaseModel):
    """A native source-hierarchy grouping, not an accepted semantic page region."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    candidate_id: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    anchor_observation_id: str = Field(min_length=64, max_length=64)
    component_observation_ids: tuple[str, ...] = Field(min_length=1)
    grouping_basis: Literal[
        "p1_text_block_hierarchy",
        "p1_drawing_hierarchy",
        "single_p1_observation",
    ]
    component_bounds: tuple[PageLayoutComponentBounds, ...] = ()
    envelope_bounds: tuple[float, float, float, float] | None = None
    coordinate_space: str | None = None
    disposition: Literal["candidate"] = "candidate"

    @model_validator(mode="after")
    def validate_candidate(self) -> PageLayoutRegionCandidate:
        if self.anchor_observation_id not in self.component_observation_ids:
            raise ValueError("region candidate must contain its anchor observation")
        if len(set(self.component_observation_ids)) != len(self.component_observation_ids):
            raise ValueError("region candidate component identities must be unique")
        bound_ids = [item.observation_id for item in self.component_bounds]
        if len(set(bound_ids)) != len(bound_ids):
            raise ValueError("region candidate component bounds must be unique")
        if not set(bound_ids).issubset(self.component_observation_ids):
            raise ValueError("region candidate bounds reference a non-member observation")
        if self.envelope_bounds is not None:
            if not _valid_bounds(self.envelope_bounds):
                raise ValueError("region candidate envelope must be finite and non-negative")
            if len(self.component_bounds) != len(self.component_observation_ids):
                raise ValueError("region envelope requires bounds for every source component")
            spaces = {item.coordinate_space for item in self.component_bounds}
            if spaces != {self.coordinate_space}:
                raise ValueError("region envelope requires one shared coordinate space")
            expected_envelope = (
                min(item.bounds[0] for item in self.component_bounds),
                min(item.bounds[1] for item in self.component_bounds),
                max(item.bounds[2] for item in self.component_bounds),
                max(item.bounds[3] for item in self.component_bounds),
            )
            if self.envelope_bounds != expected_envelope:
                raise ValueError("region envelope must equal the descriptive component union")
        if (self.envelope_bounds is None) != (self.coordinate_space is None):
            raise ValueError("region envelope and coordinate space must be supplied together")
        return self


class PageLayoutObservationAccounting(BaseModel):
    """Explicit accounting for each P1/P2 observation in the page inventory."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    observation_id: str = Field(min_length=64, max_length=64)
    disposition: Literal["grouped_by_source_hierarchy", "unassigned"]
    region_candidate_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_accounting(self) -> PageLayoutObservationAccounting:
        if len(set(self.region_candidate_ids)) != len(self.region_candidate_ids):
            raise ValueError("observation accounting contains duplicate region candidates")
        if (self.disposition == "grouped_by_source_hierarchy") != bool(
            self.region_candidate_ids
        ):
            raise ValueError("source-hierarchy accounting must exactly match candidate membership")
        return self


class PageLayoutSpatialRelationship(BaseModel):
    """Measured bounds intersection between components of two region candidates."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    relationship_id: str = Field(min_length=64, max_length=64)
    source_region_candidate_id: str = Field(min_length=64, max_length=64)
    target_region_candidate_id: str = Field(min_length=64, max_length=64)
    source_component_observation_id: str = Field(min_length=64, max_length=64)
    target_component_observation_id: str = Field(min_length=64, max_length=64)
    relationship_kind: Literal["bounds_intersection", "bounds_contains", "bounds_touch"]
    coordinate_space: str = Field(min_length=1)
    overlap_x: float
    overlap_y: float

    @model_validator(mode="after")
    def validate_measurements(self) -> PageLayoutSpatialRelationship:
        if self.source_region_candidate_id == self.target_region_candidate_id:
            raise ValueError("spatial relationship endpoints must be distinct")
        if self.source_component_observation_id == self.target_component_observation_id:
            raise ValueError("spatial relationship components must be distinct")
        if not all(math.isfinite(value) and value >= 0 for value in (
            self.overlap_x, self.overlap_y
        )):
            raise ValueError("bounds relationship measurements must be finite and non-negative")
        if self.relationship_kind == "bounds_intersection" and (
            self.overlap_x == 0 or self.overlap_y == 0
        ):
            raise ValueError("bounds intersection requires positive overlap on both axes")
        if self.relationship_kind == "bounds_touch" and (
            self.overlap_x > 0 and self.overlap_y > 0
        ):
            raise ValueError("bounds touch requires at least one zero-overlap axis")
        return self


class ReviewedPageRegion(BaseModel):
    """A source-visually reviewed region and its possibly overlapping components."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    region_id: str = Field(min_length=1)
    region_role: Literal[
        "content", "header", "footer", "margin", "sidebar", "table",
        "figure", "caption", "page_furniture", "other", "unknown",
    ]
    component_observation_ids: tuple[str, ...] = Field(min_length=1)
    parent_region_ids: tuple[str, ...] = ()
    alternative_group_id: str | None = Field(default=None, min_length=1)
    disposition: MembershipDisposition
    reason: str | None = None
    evidence_ids: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_region(self) -> ReviewedPageRegion:
        if len(set(self.component_observation_ids)) != len(self.component_observation_ids):
            raise ValueError("reviewed region component identities must be unique")
        if self.region_id in self.parent_region_ids:
            raise ValueError("page region cannot be its own parent")
        if len(set(self.parent_region_ids)) != len(self.parent_region_ids):
            raise ValueError("reviewed region parent identities must be unique")
        if self.disposition != "supported" and not self.reason:
            raise ValueError("non-supported region membership requires an explicit reason")
        if len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise ValueError("reviewed region evidence identities must be unique")
        return self


class ReviewedPageColumn(BaseModel):
    """An explicitly reviewed page column; not a table-local column."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    column_id: str = Field(min_length=1)
    region_ids: tuple[str, ...] = Field(min_length=1)
    component_observation_ids: tuple[str, ...] = Field(min_length=1)
    alternative_group_id: str | None = Field(default=None, min_length=1)
    disposition: MembershipDisposition
    reason: str | None = None
    evidence_ids: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_column(self) -> ReviewedPageColumn:
        if len(set(self.region_ids)) != len(self.region_ids):
            raise ValueError("reviewed column region identities must be unique")
        if len(set(self.component_observation_ids)) != len(self.component_observation_ids):
            raise ValueError("reviewed column component identities must be unique")
        if self.disposition != "supported" and not self.reason:
            raise ValueError("non-supported column membership requires an explicit reason")
        if len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise ValueError("reviewed column evidence identities must be unique")
        return self


class PageLayoutReview(BaseModel):
    """Explicit adjudication tied to the exact page-layout map and source visual."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    review_id: str = Field(min_length=1)
    page_layout_id: str = Field(min_length=64, max_length=64)
    archive_id: str = Field(min_length=64, max_length=64)
    source_index_sha256: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    source_visual_evidence_id: str = Field(min_length=1)
    disposition: LayoutDisposition
    regions: tuple[ReviewedPageRegion, ...] = ()
    columns: tuple[ReviewedPageColumn, ...] = ()
    excluded_observation_ids: tuple[str, ...] = ()
    unresolved_observation_ids: tuple[str, ...] = ()
    exclusion_reason: str | None = None
    unresolved_reason: str | None = None
    disposition_reason: str | None = None
    review_source: Literal["original_pdf_visual_review"] = "original_pdf_visual_review"

    @model_validator(mode="after")
    def validate_review(self) -> PageLayoutReview:
        region_ids = [item.region_id for item in self.regions]
        column_ids = [item.column_id for item in self.columns]
        if len(region_ids) != len(set(region_ids)):
            raise ValueError("page-layout review contains duplicate region identities")
        if len(column_ids) != len(set(column_ids)):
            raise ValueError("page-layout review contains duplicate column identities")
        if len(set(self.excluded_observation_ids)) != len(self.excluded_observation_ids):
            raise ValueError("excluded observation identities must be unique")
        if len(set(self.unresolved_observation_ids)) != len(self.unresolved_observation_ids):
            raise ValueError("unresolved observation identities must be unique")
        if set(self.excluded_observation_ids) & set(self.unresolved_observation_ids):
            raise ValueError("an observation cannot be both excluded and unresolved")
        if self.excluded_observation_ids and not self.exclusion_reason:
            raise ValueError("excluded observations require an explicit exclusion reason")
        if self.unresolved_observation_ids and not self.unresolved_reason:
            raise ValueError("unresolved observations require an explicit reason")
        if self.disposition != "supported_region_map" and not self.disposition_reason:
            raise ValueError("non-supported page-layout review requires an explicit reason")
        region_alternatives: dict[str, list[ReviewedPageRegion]] = {}
        for region in self.regions:
            if region.alternative_group_id is not None:
                region_alternatives.setdefault(region.alternative_group_id, []).append(region)
        for group_id, alternatives in region_alternatives.items():
            if len(alternatives) < 2:
                raise ValueError(
                    f"region alternative group {group_id} must contain multiple alternatives"
                )
            signatures = {
                (
                    item.region_role,
                    item.component_observation_ids,
                    item.parent_region_ids,
                )
                for item in alternatives
            }
            if len(signatures) < 2:
                raise ValueError(
                    f"region alternative group {group_id} contains duplicate alternatives"
                )
        column_alternatives: dict[str, list[ReviewedPageColumn]] = {}
        for column in self.columns:
            if column.alternative_group_id is not None:
                column_alternatives.setdefault(column.alternative_group_id, []).append(column)
        for group_id, alternatives in column_alternatives.items():
            if len(alternatives) < 2:
                raise ValueError(
                    f"column alternative group {group_id} must contain multiple alternatives"
                )
            signatures = {
                (item.region_ids, item.component_observation_ids)
                for item in alternatives
            }
            if len(signatures) < 2:
                raise ValueError(
                    f"column alternative group {group_id} contains duplicate alternatives"
                )
        if self.disposition == "supported_region_map":
            column_memberships: dict[str, set[str]] = {}
            for column in self.columns:
                if column.disposition == "supported":
                    for observation_id in column.component_observation_ids:
                        column_memberships.setdefault(observation_id, set()).add(
                            column.column_id
                        )
            if any(len(column_ids) > 1 for column_ids in column_memberships.values()):
                raise ValueError(
                    "supported page columns cannot assign one observation to multiple columns"
                )
            if self.unresolved_observation_ids:
                raise ValueError("supported region map cannot retain unresolved observations")
            if not self.regions or not self.columns:
                raise ValueError("supported region map requires reviewed regions and columns")
            if any(item.disposition != "supported" for item in (*self.regions, *self.columns)):
                raise ValueError(
                    "supported region map requires supported region and column memberships"
                )
            if any(
                item.alternative_group_id is not None
                for item in (*self.regions, *self.columns)
            ):
                raise ValueError("supported region map cannot retain competing alternatives")
            if any(
                self.source_visual_evidence_id not in item.evidence_ids
                for item in (*self.regions, *self.columns)
            ):
                raise ValueError(
                    "supported memberships must cite the source visual review evidence"
                )
        return self


class PageLayoutMap(BaseModel):
    """Deterministic page-local layout inventory over one sealed P1/P2 page."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    page_layout_id: str = Field(min_length=64, max_length=64)
    archive_id: str = Field(min_length=64, max_length=64)
    source_index_sha256: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    page_geometry: PageGeometry | None = None
    page_frame: PageFrameEvidence | None = None
    region_candidates: tuple[PageLayoutRegionCandidate, ...] = ()
    spatial_relationships: tuple[PageLayoutSpatialRelationship, ...] = ()
    observation_accounting: tuple[PageLayoutObservationAccounting, ...] = ()
    disposition: Literal["insufficient_evidence", "observation_unavailable"]
    review: PageLayoutReview | None = None
    producer: str = PAGE_LAYOUT_PRODUCER
    rule_version: str = PAGE_LAYOUT_RULE_VERSION

    @model_validator(mode="after")
    def validate_layout_map(self) -> PageLayoutMap:
        if self.page_frame is not None and self.page_geometry is not None:
            if (
                self.page_frame.rotation_degrees is not None
                and self.page_frame.rotation_degrees != self.page_geometry.rotation
            ):
                raise ValueError("page-frame rotation differs from page geometry")
            if (
                self.page_frame.text_coordinate_space is not None
                and self.page_frame.text_coordinate_space != self.page_geometry.coordinate_space
            ):
                raise ValueError("page-frame text coordinate space differs from page geometry")
        candidate_ids = [item.candidate_id for item in self.region_candidates]
        if len(candidate_ids) != len(set(candidate_ids)):
            raise ValueError("page layout contains duplicate region candidate identities")
        accounting_ids = [item.observation_id for item in self.observation_accounting]
        if len(accounting_ids) != len(set(accounting_ids)):
            raise ValueError("page layout contains duplicate observation accounting identities")
        known_observations = set(accounting_ids)
        component_ids = [
            observation_id
            for candidate in self.region_candidates
            for observation_id in candidate.component_observation_ids
        ]
        if len(component_ids) != len(set(component_ids)):
            raise ValueError(
                "source-hierarchy region candidates cannot duplicate component membership"
            )
        if not set(component_ids).issubset(known_observations):
            raise ValueError(
                "region candidate references an observation outside the page inventory"
            )
        expected_memberships: dict[str, set[str]] = {}
        for candidate in self.region_candidates:
            for observation_id in candidate.component_observation_ids:
                expected_memberships.setdefault(observation_id, set()).add(
                    candidate.candidate_id
                )
        for item in self.observation_accounting:
            expected_ids = expected_memberships.get(item.observation_id, set())
            if set(item.region_candidate_ids) != expected_ids:
                raise ValueError("observation accounting differs from source-hierarchy membership")
            expected_disposition = (
                "grouped_by_source_hierarchy" if expected_ids else "unassigned"
            )
            if item.disposition != expected_disposition:
                raise ValueError("observation accounting disposition is inconsistent")
        relationship_ids = [item.relationship_id for item in self.spatial_relationships]
        if len(relationship_ids) != len(set(relationship_ids)):
            raise ValueError("page layout contains duplicate spatial relationship identities")
        for candidate in self.region_candidates:
            expected_candidate_id = _digest({
                "archive_id": self.archive_id,
                "source_index_sha256": self.source_index_sha256,
                "page_number": self.page_number,
                "anchor_observation_id": candidate.anchor_observation_id,
                "component_observation_ids": candidate.component_observation_ids,
                "grouping_basis": candidate.grouping_basis,
                "rule_version": self.rule_version,
            })
            if candidate.candidate_id != expected_candidate_id:
                raise ValueError("region candidate identity differs from its source hierarchy")
        if any(
            item.page_number != self.page_number
            for item in self.region_candidates
        ):
            raise ValueError("page layout contains a region candidate from another page")
        candidates_by_id = {
            item.candidate_id: item for item in self.region_candidates
        }
        for relationship in self.spatial_relationships:
            source_candidate = candidates_by_id.get(
                relationship.source_region_candidate_id
            )
            target_candidate = candidates_by_id.get(
                relationship.target_region_candidate_id
            )
            if source_candidate is None or target_candidate is None:
                raise ValueError("spatial relationship references an unknown region candidate")
            source_components = {
                item.observation_id: item for item in source_candidate.component_bounds
            }
            target_components = {
                item.observation_id: item for item in target_candidate.component_bounds
            }
            source_component = source_components.get(
                relationship.source_component_observation_id
            )
            target_component = target_components.get(
                relationship.target_component_observation_id
            )
            if source_component is None or target_component is None:
                raise ValueError("spatial relationship references a component without bounds")
            if (
                source_component.coordinate_space != relationship.coordinate_space
                or target_component.coordinate_space != relationship.coordinate_space
            ):
                raise ValueError(
                    "spatial relationship coordinate space differs from its components"
                )
            expected_overlap_x = min(
                source_component.bounds[2], target_component.bounds[2]
            ) - max(source_component.bounds[0], target_component.bounds[0])
            expected_overlap_y = min(
                source_component.bounds[3], target_component.bounds[3]
            ) - max(source_component.bounds[1], target_component.bounds[1])
            if (
                expected_overlap_x < 0
                or expected_overlap_y < 0
                or relationship.overlap_x != expected_overlap_x
                or relationship.overlap_y != expected_overlap_y
            ):
                raise ValueError("spatial relationship measurements differ from component bounds")
            source_contains_target = (
                source_component.bounds[0] <= target_component.bounds[0]
                and source_component.bounds[1] <= target_component.bounds[1]
                and source_component.bounds[2] >= target_component.bounds[2]
                and source_component.bounds[3] >= target_component.bounds[3]
            )
            if relationship.relationship_kind == "bounds_contains" and not source_contains_target:
                raise ValueError("bounds containment direction differs from component geometry")
            target_contains_source = (
                target_component.bounds[0] <= source_component.bounds[0]
                and target_component.bounds[1] <= source_component.bounds[1]
                and target_component.bounds[2] >= source_component.bounds[2]
                and target_component.bounds[3] >= source_component.bounds[3]
            )
            if relationship.relationship_kind == "bounds_intersection" and (
                source_contains_target or target_contains_source
            ):
                raise ValueError("containment must not be emitted as a partial intersection")
            if relationship.relationship_kind == "bounds_touch" and (
                source_contains_target or target_contains_source
            ):
                raise ValueError("containment must not be emitted as a bounds touch")
            expected_relationship_id = _digest({
                "source_region": relationship.source_region_candidate_id,
                "target_region": relationship.target_region_candidate_id,
                "source_component": relationship.source_component_observation_id,
                "target_component": relationship.target_component_observation_id,
                "coordinate_space": relationship.coordinate_space,
                "relationship_kind": relationship.relationship_kind,
                "overlap_x": relationship.overlap_x,
                "overlap_y": relationship.overlap_y,
                "rule_version": self.rule_version,
            })
            if relationship.relationship_id != expected_relationship_id:
                raise ValueError("spatial relationship identity differs from its measurements")
        expected_layout_id = _digest({
            "archive_id": self.archive_id,
            "source_index_sha256": self.source_index_sha256,
            "page_number": self.page_number,
            "page_geometry": (
                self.page_geometry.model_dump(mode="json")
                if self.page_geometry is not None else None
            ),
            "page_frame": (
                self.page_frame.model_dump(mode="json")
                if self.page_frame is not None else None
            ),
            "region_candidates": [
                item.model_dump(mode="json") for item in self.region_candidates
            ],
            "spatial_relationships": [
                item.model_dump(mode="json") for item in self.spatial_relationships
            ],
            "observation_accounting": [
                item.model_dump(mode="json") for item in self.observation_accounting
            ],
            "disposition": self.disposition,
            "producer": self.producer,
            "rule_version": self.rule_version,
        })
        if self.page_layout_id != expected_layout_id:
            raise ValueError("page layout identity differs from its archived evidence inventory")
        if self.review is not None:
            _validate_review_bindings(self, self.review)
        return self


def _validate_review_bindings(
    layout_map: PageLayoutMap,
    review: PageLayoutReview,
) -> PageLayoutReview:
    review = PageLayoutReview.model_validate(review.model_dump(mode="python"))
    if (
        review.page_layout_id != layout_map.page_layout_id
        or review.archive_id != layout_map.archive_id
        or review.source_index_sha256 != layout_map.source_index_sha256
        or review.page_number != layout_map.page_number
    ):
        raise ValueError("page-layout review identity does not match the supplied map")
    if review.disposition == "supported_region_map" and (
        layout_map.page_geometry is None
        or layout_map.page_frame is None
        or layout_map.page_frame.page_rect_displayed is None
        or layout_map.page_frame.page_rect_coordinate_space is None
        or layout_map.page_frame.media_box_pdf is None
        or layout_map.page_frame.media_box_coordinate_space is None
        or layout_map.page_frame.crop_box_pdf is None
        or layout_map.page_frame.crop_box_coordinate_space is None
        or layout_map.page_frame.rotation_degrees is None
        or layout_map.page_frame.text_coordinate_space is None
    ):
        raise ValueError(
            "supported page-layout review requires complete archived page-frame facts"
        )
    if review.disposition == "supported_region_map":
        page_frame = layout_map.page_frame
        page_geometry = layout_map.page_geometry
        if (
            page_frame is None
            or page_geometry is None
            or page_frame.rotation_degrees != 0
            or page_frame.media_box_pdf != page_frame.crop_box_pdf
            or page_frame.page_rect_coordinate_space
            != "mupdf-top-left-y-down-displayed"
            or page_frame.media_box_coordinate_space != "pdf-bottom-left-y-up"
            or page_frame.crop_box_coordinate_space != "pdf-bottom-left-y-up"
            or page_frame.text_coordinate_space
            != "mupdf-top-left-y-down-unrotated"
            or page_geometry.coordinate_space != "mupdf-top-left-y-down-unrotated"
            or page_frame.page_rect_displayed
            != (0.0, 0.0, page_geometry.width, page_geometry.height)
        ):
            raise ValueError(
                "rotated, offset, or non-identity page frames require a captured "
                "transform chain before scope qualification"
            )
    known_observations = {
        item.observation_id for item in layout_map.observation_accounting
    }
    known_regions = {item.region_id for item in review.regions}
    referenced_regions = {
        region_id for column in review.columns for region_id in column.region_ids
    }
    if not referenced_regions.issubset(known_regions):
        raise ValueError("reviewed column references an unknown page region")
    parent_map = {
        region.region_id: set(region.parent_region_ids)
        for region in review.regions
    }
    if any(
        not parents.issubset(known_regions)
        for parents in parent_map.values()
    ):
        raise ValueError("reviewed region references an unknown parent region")
    completed: set[str] = set()
    active: set[str] = set()

    def visit_region(region_id: str) -> None:
        if region_id in active:
            raise ValueError("reviewed page-region hierarchy contains a cycle")
        if region_id in completed:
            return
        active.add(region_id)
        for parent_id in parent_map[region_id]:
            visit_region(parent_id)
        active.remove(region_id)
        completed.add(region_id)

    for region_id in parent_map:
        visit_region(region_id)
    region_observations = {
        observation_id
        for region in review.regions
        for observation_id in region.component_observation_ids
    }
    column_observations = {
        observation_id
        for column in review.columns
        for observation_id in column.component_observation_ids
    }
    if not region_observations.issubset(known_observations):
        raise ValueError("reviewed region references an observation outside the page map")
    if not column_observations.issubset(known_observations):
        raise ValueError("reviewed column references an observation outside the page map")
    if not column_observations.issubset(region_observations):
        raise ValueError("reviewed column components must belong to a reviewed page region")
    regions_by_id = {item.region_id: item for item in review.regions}
    for column in review.columns:
        for observation_id in column.component_observation_ids:
            matching_regions = [
                regions_by_id[region_id]
                for region_id in column.region_ids
                if observation_id in regions_by_id[region_id].component_observation_ids
            ]
            if not matching_regions:
                raise ValueError(
                    "reviewed column component must belong to one of its referenced regions"
                )
            if column.disposition == "supported" and not any(
                region.disposition == "supported" for region in matching_regions
            ):
                raise ValueError(
                    "supported page column cannot depend only on non-supported regions"
                )
    excluded = set(review.excluded_observation_ids)
    unresolved = set(review.unresolved_observation_ids)
    if (excluded | unresolved) - known_observations:
        raise ValueError("page-layout review references an unknown observation")
    if (excluded | unresolved) & region_observations:
        raise ValueError(
            "excluded or unresolved observations cannot also be accepted region members"
        )
    accounted = region_observations | excluded | unresolved
    if accounted != known_observations:
        raise ValueError("page-layout review must account for every archived page observation")
    return review


class PageLayoutScopeEvidence(BaseModel):
    """Membership evidence needed by notation scope qualification."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    region_membership_established: bool
    column_membership_established: bool
    region_evidence_ids: tuple[str, ...] = ()
    column_evidence_ids: tuple[str, ...] = ()
    review_digest: str | None = Field(default=None, min_length=64, max_length=64)

    @model_validator(mode="after")
    def validate_scope_evidence(self) -> PageLayoutScopeEvidence:
        if self.region_membership_established != bool(self.region_evidence_ids):
            raise ValueError("region scope status must match its evidence references")
        if self.column_membership_established != bool(self.column_evidence_ids):
            raise ValueError("column scope status must match its evidence references")
        if (
            self.region_membership_established or self.column_membership_established
        ) and self.review_digest is None:
            raise ValueError("established layout scope requires the exact review digest")
        return self


def _candidate_region(
    spatial_map: PageSpatialMap,
    anchor: SpatialObservation,
    members: tuple[SpatialObservation, ...],
    grouping_basis: Literal[
        "p1_text_block_hierarchy",
        "p1_drawing_hierarchy",
        "single_p1_observation",
    ],
) -> PageLayoutRegionCandidate:
    component_ids = tuple(item.observation_id for item in members)
    component_bounds = tuple(
        PageLayoutComponentBounds(
            observation_id=item.observation_id,
            bounds=item.bounds,
            coordinate_space=item.coordinate_space,
        )
        for item in members
        if item.bounds is not None and item.coordinate_space is not None
    )
    coordinate_spaces = {item.coordinate_space for item in component_bounds}
    envelope: tuple[float, float, float, float] | None = None
    coordinate_space: str | None = None
    if len(component_bounds) == len(members) and len(coordinate_spaces) == 1:
        envelope = (
            min(item.bounds[0] for item in component_bounds),
            min(item.bounds[1] for item in component_bounds),
            max(item.bounds[2] for item in component_bounds),
            max(item.bounds[3] for item in component_bounds),
        )
        coordinate_space = component_bounds[0].coordinate_space
    candidate_id = _digest({
        "archive_id": spatial_map.archive_id,
        "source_index_sha256": spatial_map.source_index_sha256,
        "page_number": spatial_map.page_number,
        "anchor_observation_id": anchor.observation_id,
        "component_observation_ids": component_ids,
        "grouping_basis": grouping_basis,
        "rule_version": PAGE_LAYOUT_RULE_VERSION,
    })
    return PageLayoutRegionCandidate(
        candidate_id=candidate_id,
        page_number=spatial_map.page_number,
        anchor_observation_id=anchor.observation_id,
        component_observation_ids=component_ids,
        grouping_basis=grouping_basis,
        component_bounds=component_bounds,
        envelope_bounds=envelope,
        coordinate_space=coordinate_space,
    )


def _region_candidates(
    spatial_map: PageSpatialMap,
) -> tuple[PageLayoutRegionCandidate, ...]:
    observations = spatial_map.observations
    candidates: list[PageLayoutRegionCandidate] = []
    for anchor in observations:
        if anchor.kind == "text_block":
            block_index = anchor.source_order[0] if anchor.source_order else None
            members = tuple(
                item for item in observations
                if item.observation_id == anchor.observation_id
                or (
                    item.kind in {"text_span", "text_character"}
                    and block_index is not None
                    and item.source_order
                    and item.source_order[0] == block_index
                )
            )
            basis: Literal[
                "p1_text_block_hierarchy",
                "p1_drawing_hierarchy",
                "single_p1_observation",
            ] = "p1_text_block_hierarchy"
        elif anchor.kind == "drawing":
            drawing_index = anchor.source_order[0] if anchor.source_order else None
            members = tuple(
                item for item in observations
                if item.observation_id == anchor.observation_id
                or (
                    item.kind == "drawing_component"
                    and anchor.source_address_id is not None
                    and item.source_address_id == anchor.source_address_id
                    and drawing_index is not None
                    and item.source_order
                    and item.source_order[0] == drawing_index
                )
            )
            basis = "p1_drawing_hierarchy"
        elif anchor.kind == "image_occurrence":
            members = (anchor,)
            basis = "single_p1_observation"
        else:
            continue
        candidates.append(_candidate_region(spatial_map, anchor, members, basis))
    return tuple(sorted(candidates, key=lambda item: item.candidate_id))


def _spatial_relationships(
    candidates: tuple[PageLayoutRegionCandidate, ...],
    *,
    max_relationships: int,
) -> tuple[PageLayoutSpatialRelationship, ...]:
    if max_relationships < 1:
        raise ValueError("max_relationships must be positive")
    bounded = sorted(
        (
            (candidate.candidate_id, component)
            for candidate in candidates
            for component in candidate.component_bounds
        ),
        key=lambda item: (
            item[1].coordinate_space,
            item[1].bounds[0],
            item[1].bounds[2],
            item[0],
            item[1].observation_id,
        ),
    )
    relationships: list[PageLayoutSpatialRelationship] = []
    active: list[tuple[str, PageLayoutComponentBounds]] = []
    active_space: str | None = None
    for current_candidate_id, current in bounded:
        if current.coordinate_space != active_space:
            active = []
            active_space = current.coordinate_space
        active = [
            (candidate_id, component)
            for candidate_id, component in active
            if component.bounds[2] >= current.bounds[0]
        ]
        for previous_candidate_id, previous in active:
            if previous_candidate_id == current_candidate_id:
                continue
            overlap_x = min(previous.bounds[2], current.bounds[2]) - max(
                previous.bounds[0], current.bounds[0]
            )
            overlap_y = min(previous.bounds[3], current.bounds[3]) - max(
                previous.bounds[1], current.bounds[1]
            )
            if overlap_x < 0 or overlap_y < 0:
                continue
            source_candidate_id = previous_candidate_id
            target_candidate_id = current_candidate_id
            source_component = previous
            target_component = current
            source_contains_target = (
                previous.bounds[0] <= current.bounds[0]
                and previous.bounds[1] <= current.bounds[1]
                and previous.bounds[2] >= current.bounds[2]
                and previous.bounds[3] >= current.bounds[3]
            )
            target_contains_source = (
                current.bounds[0] <= previous.bounds[0]
                and current.bounds[1] <= previous.bounds[1]
                and current.bounds[2] >= previous.bounds[2]
                and current.bounds[3] >= previous.bounds[3]
            )
            if source_contains_target:
                relationship_kind: Literal[
                    "bounds_intersection", "bounds_contains", "bounds_touch"
                ] = "bounds_contains"
            elif target_contains_source:
                source_candidate_id, target_candidate_id = (
                    current_candidate_id, previous_candidate_id
                )
                source_component, target_component = current, previous
                relationship_kind = "bounds_contains"
            elif overlap_x == 0 or overlap_y == 0:
                relationship_kind = "bounds_touch"
            else:
                relationship_kind = "bounds_intersection"
            if len(relationships) >= max_relationships:
                raise ValueError(
                    "page layout relationship limit exceeded; no partial map was returned"
                )
            relationship_id = _digest({
                "source_region": source_candidate_id,
                "target_region": target_candidate_id,
                "source_component": source_component.observation_id,
                "target_component": target_component.observation_id,
                "coordinate_space": current.coordinate_space,
                "relationship_kind": relationship_kind,
                "overlap_x": overlap_x,
                "overlap_y": overlap_y,
                "rule_version": PAGE_LAYOUT_RULE_VERSION,
            })
            relationships.append(PageLayoutSpatialRelationship(
                relationship_id=relationship_id,
                source_region_candidate_id=source_candidate_id,
                target_region_candidate_id=target_candidate_id,
                source_component_observation_id=source_component.observation_id,
                target_component_observation_id=target_component.observation_id,
                relationship_kind=relationship_kind,
                coordinate_space=current.coordinate_space,
                overlap_x=overlap_x,
                overlap_y=overlap_y,
            ))
        active.append((current_candidate_id, current))
    return tuple(sorted(relationships, key=lambda item: item.relationship_id))


def build_page_layout_map(
    spatial_map: PageSpatialMap,
    *,
    max_spatial_relationships: int = 100_000,
) -> PageLayoutMap:
    """Build source-hierarchy region candidates from the existing page evidence.

    No PDF is opened, no extraction is repeated, and no region/column membership
    or reading order is inferred. Candidate envelopes are descriptive only.
    """
    candidates = (
        _region_candidates(spatial_map)
        if spatial_map.page_status == "captured"
        else ()
    )
    relationships = _spatial_relationships(
        candidates, max_relationships=max_spatial_relationships
    )
    grouped: dict[str, list[str]] = {}
    for candidate in candidates:
        for observation_id in candidate.component_observation_ids:
            grouped.setdefault(observation_id, []).append(candidate.candidate_id)
    accounting = tuple(
        PageLayoutObservationAccounting(
            observation_id=item.observation_id,
            disposition=(
                "grouped_by_source_hierarchy"
                if item.observation_id in grouped else "unassigned"
            ),
            region_candidate_ids=tuple(sorted(grouped.get(item.observation_id, ()))),
        )
        for item in spatial_map.observations
    )
    disposition: Literal["insufficient_evidence", "observation_unavailable"] = (
        "insufficient_evidence"
        if spatial_map.page_status == "captured"
        else "observation_unavailable"
    )
    identity = _digest({
        "archive_id": spatial_map.archive_id,
        "source_index_sha256": spatial_map.source_index_sha256,
        "page_number": spatial_map.page_number,
        "page_geometry": (
            spatial_map.page_geometry.model_dump(mode="json")
            if spatial_map.page_geometry is not None else None
        ),
        "page_frame": (
            spatial_map.page_frame.model_dump(mode="json")
            if spatial_map.page_frame is not None else None
        ),
        "region_candidates": [item.model_dump(mode="json") for item in candidates],
        "spatial_relationships": [
            item.model_dump(mode="json") for item in relationships
        ],
        "observation_accounting": [
            item.model_dump(mode="json") for item in accounting
        ],
        "disposition": disposition,
        "producer": PAGE_LAYOUT_PRODUCER,
        "rule_version": PAGE_LAYOUT_RULE_VERSION,
    })
    return PageLayoutMap(
        page_layout_id=identity,
        archive_id=spatial_map.archive_id,
        source_index_sha256=spatial_map.source_index_sha256,
        page_number=spatial_map.page_number,
        page_geometry=spatial_map.page_geometry,
        page_frame=spatial_map.page_frame,
        region_candidates=candidates,
        spatial_relationships=relationships,
        observation_accounting=accounting,
        disposition=disposition,
    )


def apply_page_layout_review(
    layout_map: PageLayoutMap,
    review: PageLayoutReview,
) -> PageLayoutMap:
    """Attach a source-visual review after validating exact page/evidence identity."""
    layout_map = PageLayoutMap.model_validate(layout_map.model_dump(mode="python"))
    review = _validate_review_bindings(layout_map, review)
    return layout_map.model_copy(update={"review": review})


def qualify_page_layout_scope(
    layout_map: PageLayoutMap,
    observation_pairs: Sequence[tuple[str, str]],
) -> PageLayoutScopeEvidence:
    """Qualify only reviewed endpoint pairs sharing supported region and column scope."""
    layout_map = PageLayoutMap.model_validate(layout_map.model_dump(mode="python"))
    known_observation_ids = {
        item.observation_id for item in layout_map.observation_accounting
    }
    if any(
        source_id == target_id
        or source_id not in known_observation_ids
        or target_id not in known_observation_ids
        for source_id, target_id in observation_pairs
    ):
        raise ValueError(
            "notation scope pairs must reference two distinct observations in the exact page inventory"
        )
    review = layout_map.review
    if review is None:
        return PageLayoutScopeEvidence(
            region_membership_established=False,
            column_membership_established=False,
        )
    review_digest = _digest(review.model_dump(mode="json"))
    # PageLayoutReview is currently an untrusted assessment payload. Its
    # source_visual_evidence_id is a caller-supplied reference, not a verified
    # registry record. Until the trusted review-artifact boundary exists, no
    # structural review can establish global notation scope.
    if review.disposition != "supported_region_map" or not observation_pairs:
        return PageLayoutScopeEvidence(
            region_membership_established=False,
            column_membership_established=False,
            review_digest=review_digest,
        )
    return PageLayoutScopeEvidence(
        region_membership_established=False,
        column_membership_established=False,
        review_digest=review_digest,
    )
    if review.disposition != "supported_region_map" or not observation_pairs:
        return PageLayoutScopeEvidence(
            region_membership_established=False,
            column_membership_established=False,
            review_digest=review_digest,
        )
    region_memberships: dict[str, list[ReviewedPageRegion]] = {}
    for region in review.regions:
        if region.disposition != "supported":
            continue
        for observation_id in region.component_observation_ids:
            region_memberships.setdefault(observation_id, []).append(region)

    column_memberships: dict[str, list[ReviewedPageColumn]] = {}
    for column in review.columns:
        if column.disposition != "supported":
            continue
        for observation_id in column.component_observation_ids:
            column_memberships.setdefault(observation_id, []).append(column)

    region_evidence: set[str] = set()
    column_evidence: set[str] = set()
    regions_established = True
    columns_established = True
    for source_id, target_id in observation_pairs:
        source_regions = region_memberships.get(source_id, ())
        target_regions = region_memberships.get(target_id, ())
        source_columns = column_memberships.get(source_id, ())
        target_columns = column_memberships.get(target_id, ())
        shared_regions = {
            item.region_id for item in source_regions
        } & {
            item.region_id for item in target_regions
        }
        shared_columns = {
            item.column_id for item in source_columns
        } & {
            item.column_id for item in target_columns
        }
        source_scopes = {
            (region.region_id, column.column_id)
            for region in source_regions
            for column in source_columns
            if region.region_id in column.region_ids
        }
        target_scopes = {
            (region.region_id, column.column_id)
            for region in target_regions
            for column in target_columns
            if region.region_id in column.region_ids
        }
        shared_scopes = source_scopes & target_scopes
        if not shared_regions:
            regions_established = False
        else:
            for observation_id in (source_id, target_id):
                region_evidence.update(
                    evidence_id
                    for item in region_memberships.get(observation_id, ())
                    if item.region_id in shared_regions
                    for evidence_id in item.evidence_ids
                )
        if not shared_columns:
            columns_established = False
        else:
            for observation_id in (source_id, target_id):
                column_evidence.update(
                    evidence_id
                    for item in column_memberships.get(observation_id, ())
                    if item.column_id in shared_columns
                    for evidence_id in item.evidence_ids
                )
        if shared_regions and shared_columns and not shared_scopes:
            regions_established = False
            columns_established = False

    return PageLayoutScopeEvidence(
        region_membership_established=regions_established and bool(region_evidence),
        column_membership_established=columns_established and bool(column_evidence),
        region_evidence_ids=tuple(sorted(region_evidence)) if regions_established else (),
        column_evidence_ids=tuple(sorted(column_evidence)) if columns_established else (),
        review_digest=review_digest,
    )
