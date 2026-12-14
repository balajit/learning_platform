"""Page-coordinate layout inventory over existing P1/P2 observations.

The producer preserves source identities and geometry. It never opens the PDF,
repeats extraction, or introduces a manual review artifact into production.
"""
from __future__ import annotations

import hashlib
import json
import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from learning_platform.models.v1.document import (
    CanonicalDocument,
    ElementType,
    PageGeometry,
    TablePayload,
)
from learning_platform.pipeline.v1.specialists.notation_evidence import (
    NotationObservationLocator,
    PageFrameEvidence,
    PageSpatialMap,
    SpatialObservation,
    SpatialObservationKind,
)
from learning_platform.pipeline.v1.specialists.tables.contracts import TablePageResult

PAGE_LAYOUT_PRODUCER = "page_layout"
PAGE_LAYOUT_RULE_VERSION = "3.2"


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


class PageLayoutSpatialElement(BaseModel):
    """One positioned or explicitly unplaced P1/P2 observation on the page map."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    observation_id: str = Field(min_length=64, max_length=64)
    locator: NotationObservationLocator
    source_address_id: str | None = Field(default=None, min_length=1)
    kind: SpatialObservationKind
    source_order: tuple[int, ...] = ()
    origin: tuple[float, float] | None = None
    bounds: tuple[float, float, float, float] | None = None
    coordinate_space: str | None = None
    region_candidate_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_element(self) -> PageLayoutSpatialElement:
        if self.bounds is not None and not _valid_bounds(self.bounds):
            raise ValueError("spatial element bounds must be finite and non-negative")
        if self.origin is not None and not all(math.isfinite(value) for value in self.origin):
            raise ValueError("spatial element origin must be finite")
        if self.coordinate_space is not None and not self.coordinate_space.strip():
            raise ValueError("spatial element coordinate-space label must be non-empty")
        # Preserve source geometry even when capture did not identify its frame.
        # Such values remain unqualified evidence and are excluded from geometric
        # comparisons, which require PageLayoutComponentBounds with a coordinate space.
        if self.source_address_id is not None and self.locator.p2_identity_key != (
            "source", self.source_address_id
        ):
            raise ValueError("spatial element locator differs from its source address")
        if len(set(self.region_candidate_ids)) != len(self.region_candidate_ids):
            raise ValueError("spatial element region memberships must be unique")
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
    geometry_disposition: Literal[
        "complete", "partial", "unavailable", "conflicting_coordinate_spaces"
    ]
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
        spaces = {item.coordinate_space for item in self.component_bounds}
        if not self.component_bounds:
            if (
                self.geometry_disposition != "unavailable"
                or self.envelope_bounds is not None
                or self.coordinate_space is not None
            ):
                raise ValueError("region without component bounds must have unavailable geometry")
        elif len(spaces) > 1:
            if (
                self.geometry_disposition != "conflicting_coordinate_spaces"
                or self.envelope_bounds is not None
                or self.coordinate_space is not None
            ):
                raise ValueError(
                    "region with incompatible component frames cannot have an envelope"
                )
        else:
            expected_disposition = (
                "complete"
                if len(self.component_bounds) == len(self.component_observation_ids)
                else "partial"
            )
            if self.geometry_disposition != expected_disposition:
                raise ValueError("region geometry disposition differs from component coverage")
            anchor_has_bounds = self.anchor_observation_id in bound_ids
            if not anchor_has_bounds and self.geometry_disposition == "partial":
                if self.envelope_bounds is not None or self.coordinate_space is not None:
                    raise ValueError(
                        "partial region without anchor bounds cannot claim an envelope"
                    )
            else:
                if self.envelope_bounds is None or self.coordinate_space not in spaces:
                    raise ValueError("region bounds require one shared coordinate space")
                if not _valid_bounds(self.envelope_bounds):
                    raise ValueError("region candidate envelope must be finite and non-negative")
                expected_envelope = (
                    min(item.bounds[0] for item in self.component_bounds),
                    min(item.bounds[1] for item in self.component_bounds),
                    max(item.bounds[2] for item in self.component_bounds),
                    max(item.bounds[3] for item in self.component_bounds),
                )
                if self.envelope_bounds != expected_envelope:
                    raise ValueError("region envelope must equal the descriptive component union")
        return self


class PageLayoutColumnCandidate(BaseModel):
    """A conservative column lane derived from repeated text-block alignment."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    column_candidate_id: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    coordinate_space: str = Field(min_length=1)
    alignment_basis: Literal["shared_left_edge", "shared_right_edge"] = "shared_left_edge"
    alignment_coordinate: float
    region_candidate_ids: tuple[str, ...] = Field(min_length=2)
    component_observation_ids: tuple[str, ...] = Field(min_length=2)
    bounds: tuple[float, float, float, float]
    traversal_index: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_column(self) -> PageLayoutColumnCandidate:
        if not math.isfinite(self.alignment_coordinate) or not _valid_bounds(self.bounds):
            raise ValueError("column geometry must be finite and non-negative")
        aligned_edge = (
            self.bounds[2]
            if self.alignment_basis == "shared_right_edge"
            else self.bounds[0]
        )
        if self.alignment_coordinate != aligned_edge:
            raise ValueError("column alignment coordinate differs from its aligned edge")
        if not self.coordinate_space.strip():
            raise ValueError("column coordinate-space label must be non-empty")
        if len(set(self.region_candidate_ids)) != len(self.region_candidate_ids):
            raise ValueError("column region references must be unique")
        if len(set(self.component_observation_ids)) != len(self.component_observation_ids):
            raise ValueError("column component references must be unique")
        return self


class PageLayoutTraversalEntry(BaseModel):
    """One region in the derived page-level traversal."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    sequence_index: int = Field(ge=0)
    region_candidate_id: str = Field(min_length=64, max_length=64)
    column_candidate_id: str | None = Field(default=None, min_length=64, max_length=64)
    ordering_basis: Literal[
        "column_flow",
        "spanning_band",
        "vertical_flow",
    ]
    bounds: tuple[float, float, float, float]

    @model_validator(mode="after")
    def validate_entry(self) -> PageLayoutTraversalEntry:
        if not _valid_bounds(self.bounds):
            raise ValueError("traversal entry bounds must be finite and non-negative")
        if self.ordering_basis == "column_flow" and self.column_candidate_id is None:
            raise ValueError("column-flow traversal entries require a column identity")
        if self.ordering_basis != "column_flow" and self.column_candidate_id is not None:
            raise ValueError("non-column traversal entries cannot claim column membership")
        return self


class PageLayoutTraversal(BaseModel):
    """Page-level region traversal with explicit unresolved region identities."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    disposition: Literal["ordered", "partial", "unresolved", "observation_unavailable"]
    entries: tuple[PageLayoutTraversalEntry, ...] = ()
    unresolved_region_candidate_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_traversal(self) -> PageLayoutTraversal:
        indices = [item.sequence_index for item in self.entries]
        region_ids = [item.region_candidate_id for item in self.entries]
        if indices != list(range(len(indices))):
            raise ValueError("page traversal sequence indexes must be contiguous")
        if len(set(region_ids)) != len(region_ids):
            raise ValueError("page traversal cannot contain a region more than once")
        if len(set(self.unresolved_region_candidate_ids)) != len(
            self.unresolved_region_candidate_ids
        ):
            raise ValueError("unresolved traversal region references must be unique")
        if set(region_ids) & set(self.unresolved_region_candidate_ids):
            raise ValueError("a region cannot be both ordered and unresolved")
        if self.disposition == "ordered" and self.unresolved_region_candidate_ids:
            raise ValueError("ordered traversal cannot retain unresolved regions")
        if self.disposition == "unresolved" and self.entries:
            raise ValueError("unresolved traversal cannot contain ordered entries")
        if self.disposition == "observation_unavailable" and (
            self.entries or self.unresolved_region_candidate_ids
        ):
            raise ValueError("unavailable traversal cannot contain region references")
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
    """Measured intersection, containment, or touch between source components."""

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


class PageLayoutCanonicalRegionReference(BaseModel):
    """Spatial overlay linked to an existing canonical table element, never its owner."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    candidate_id: str = Field(min_length=64, max_length=64)
    component_id: str = Field(min_length=1)
    canonical_element_id: str | None = None
    disposition: Literal["active", "alternative_not_selected"]
    bounds: tuple[float, float, float, float] | None = None
    coordinate_space: str | None = None
    local_rotation_degrees: float | None = None

    @model_validator(mode="after")
    def validate_reference(self) -> PageLayoutCanonicalRegionReference:
        if self.disposition == "active" and self.canonical_element_id is None:
            raise ValueError("active canonical region references require an existing element identity")
        if self.disposition == "alternative_not_selected" and self.canonical_element_id is not None:
            raise ValueError("unselected table alternatives cannot claim canonical element ownership")
        if self.bounds is not None and not _valid_bounds(self.bounds):
            raise ValueError("canonical region bounds must be finite and non-negative")
        if self.bounds is not None and not self.coordinate_space:
            raise ValueError("canonical region bounds require their captured coordinate space")
        if self.coordinate_space is not None and not self.coordinate_space.strip():
            raise ValueError("canonical region coordinate space must be non-empty")
        if self.local_rotation_degrees is not None and not math.isfinite(self.local_rotation_degrees):
            raise ValueError("canonical region rotation must be finite")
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
    spatial_elements: tuple[PageLayoutSpatialElement, ...] = ()
    region_candidates: tuple[PageLayoutRegionCandidate, ...] = ()
    column_candidates: tuple[PageLayoutColumnCandidate, ...] = ()
    traversal: PageLayoutTraversal
    spatial_relationships: tuple[PageLayoutSpatialRelationship, ...] = ()
    canonical_region_references: tuple[PageLayoutCanonicalRegionReference, ...] = ()
    observation_accounting: tuple[PageLayoutObservationAccounting, ...] = ()
    disposition: Literal["constructed", "partial", "observation_unavailable"]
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
        spatial_element_ids = [item.observation_id for item in self.spatial_elements]
        if len(spatial_element_ids) != len(set(spatial_element_ids)):
            raise ValueError("page layout contains duplicate spatial element identities")
        if set(spatial_element_ids) != known_observations:
            raise ValueError("spatial element inventory differs from observation accounting")
        spatial_elements_by_id = {
            item.observation_id: item for item in self.spatial_elements
        }
        component_ids = [
            observation_id
            for candidate in self.region_candidates
            for observation_id in candidate.component_observation_ids
        ]
        if not set(component_ids).issubset(known_observations):
            raise ValueError(
                "region candidate references an observation outside the page inventory"
            )
        for candidate in self.region_candidates:
            for component in candidate.component_bounds:
                element = spatial_elements_by_id[component.observation_id]
                if (
                    element.bounds != component.bounds
                    or element.coordinate_space != component.coordinate_space
                ):
                    raise ValueError(
                        "region component geometry differs from its spatial element"
                    )
        expected_memberships: dict[str, set[str]] = {}
        for candidate in self.region_candidates:
            for observation_id in candidate.component_observation_ids:
                expected_memberships.setdefault(observation_id, set()).add(
                    candidate.candidate_id
                )
        for element in self.spatial_elements:
            expected_region_ids = expected_memberships.get(element.observation_id, set())
            if set(element.region_candidate_ids) != expected_region_ids:
                raise ValueError(
                    "spatial element region memberships differ from region components"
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
        canonical_region_keys = [
            (item.candidate_id, item.component_id)
            for item in self.canonical_region_references
        ]
        if len(canonical_region_keys) != len(set(canonical_region_keys)):
            raise ValueError("canonical region references must be unique per candidate component")
        candidates_by_id = {item.candidate_id: item for item in self.region_candidates}
        column_ids = [item.column_candidate_id for item in self.column_candidates]
        if len(column_ids) != len(set(column_ids)):
            raise ValueError("page layout contains duplicate column candidate identities")
        column_traversal_indices = sorted(
            item.traversal_index for item in self.column_candidates
        )
        if column_traversal_indices != list(range(len(column_traversal_indices))):
            raise ValueError("column traversal indexes must be unique and contiguous")
        for column in self.column_candidates:
            if column.page_number != self.page_number:
                raise ValueError("column candidate belongs to another page")
            if any(
                region_id not in candidates_by_id
                for region_id in column.region_candidate_ids
            ):
                raise ValueError("column candidate references an unknown region")
            expected_components = {
                observation_id
                for region_id in column.region_candidate_ids
                for observation_id in candidates_by_id[region_id].component_observation_ids
            }
            if set(column.component_observation_ids) != expected_components:
                raise ValueError("column component membership differs from its region members")
            expected_column_id = _digest({
                "archive_id": self.archive_id,
                "source_index_sha256": self.source_index_sha256,
                "page_number": self.page_number,
                "coordinate_space": column.coordinate_space,
                "alignment_basis": column.alignment_basis,
                "alignment_coordinate": column.alignment_coordinate,
                "region_candidate_ids": column.region_candidate_ids,
                "rule_version": self.rule_version,
            })
            if column.column_candidate_id != expected_column_id:
                raise ValueError("column candidate identity differs from its source geometry")
        traversal_region_ids = {
            item.region_candidate_id for item in self.traversal.entries
        } | set(self.traversal.unresolved_region_candidate_ids)
        if traversal_region_ids != set(candidate_ids):
            raise ValueError("page traversal must account for every region candidate")
        if self.disposition == "observation_unavailable" and (
            self.traversal.disposition != "observation_unavailable"
        ):
            raise ValueError("unavailable page layout requires unavailable traversal")
        if self.disposition == "constructed" and self.traversal.disposition != "ordered":
            raise ValueError("constructed page layout requires an ordered traversal")
        if self.disposition == "partial" and self.traversal.disposition not in {
            "partial", "unresolved",
        }:
            raise ValueError("partial page layout requires a partial or unresolved traversal")
        if any(
            item.region_candidate_id not in candidates_by_id
            for item in self.traversal.entries
        ):
            raise ValueError("page traversal references an unknown region candidate")
        if any(
            item.column_candidate_id is not None
            and item.column_candidate_id not in set(column_ids)
            for item in self.traversal.entries
        ):
            raise ValueError("page traversal references an unknown column candidate")
        columns_by_id = {
            item.column_candidate_id: item for item in self.column_candidates
        }
        for entry in self.traversal.entries:
            candidate = candidates_by_id[entry.region_candidate_id]
            if candidate.envelope_bounds != entry.bounds:
                raise ValueError("page traversal bounds differ from the region envelope")
            if entry.column_candidate_id is not None:
                column = columns_by_id[entry.column_candidate_id]
                if candidate.coordinate_space != column.coordinate_space:
                    raise ValueError("traversal column and region use different coordinate spaces")
                if entry.region_candidate_id not in column.region_candidate_ids:
                    center_x = (entry.bounds[0] + entry.bounds[2]) / 2
                    containing_columns = [
                        item for item in self.column_candidates
                        if item.coordinate_space == candidate.coordinate_space
                        and item.bounds[0] <= center_x <= item.bounds[2]
                    ]
                    if (
                        len(containing_columns) != 1
                        or containing_columns[0].column_candidate_id
                        != column.column_candidate_id
                    ):
                        raise ValueError(
                            "traversal region is not uniquely assigned to its column"
                        )
            elif entry.ordering_basis == "spanning_band":
                if len(self.column_candidates) < 2:
                    raise ValueError("spanning-band traversal requires multiple columns")
                min_column_x = min(item.bounds[0] for item in self.column_candidates)
                max_column_x = max(item.bounds[2] for item in self.column_candidates)
                if entry.bounds[0] > min_column_x or entry.bounds[2] < max_column_x:
                    raise ValueError("spanning region does not cross the column layout")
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
            "spatial_elements": [
                item.model_dump(mode="json") for item in self.spatial_elements
            ],
            "region_candidates": [
                item.model_dump(mode="json") for item in self.region_candidates
            ],
            "column_candidates": [
                item.model_dump(mode="json") for item in self.column_candidates
            ],
            "traversal": self.traversal.model_dump(mode="json"),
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
    geometry_disposition: Literal[
        "complete", "partial", "unavailable", "conflicting_coordinate_spaces"
    ] = "unavailable"
    if len(coordinate_spaces) == 1:
        geometry_disposition = (
            "complete" if len(component_bounds) == len(members) else "partial"
        )
        if (
            len(component_bounds) == len(members)
            or anchor.observation_id in {item.observation_id for item in component_bounds}
        ):
            envelope = (
                min(item.bounds[0] for item in component_bounds),
                min(item.bounds[1] for item in component_bounds),
                max(item.bounds[2] for item in component_bounds),
                max(item.bounds[3] for item in component_bounds),
            )
            coordinate_space = component_bounds[0].coordinate_space
    elif len(coordinate_spaces) > 1:
        geometry_disposition = "conflicting_coordinate_spaces"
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
        geometry_disposition=geometry_disposition,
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


def _spatial_elements(
    spatial_map: PageSpatialMap,
    candidates: tuple[PageLayoutRegionCandidate, ...],
) -> tuple[PageLayoutSpatialElement, ...]:
    memberships: dict[str, list[str]] = {}
    for candidate in candidates:
        for observation_id in candidate.component_observation_ids:
            memberships.setdefault(observation_id, []).append(candidate.candidate_id)
    return tuple(sorted(
        (
            PageLayoutSpatialElement(
                observation_id=item.observation_id,
                locator=item.locator,
                source_address_id=item.source_address_id,
                kind=item.kind,
                source_order=item.source_order,
                origin=item.origin,
                bounds=item.bounds,
                coordinate_space=item.coordinate_space,
                region_candidate_ids=tuple(sorted(
                    memberships.get(item.observation_id, ())
                )),
            )
            for item in spatial_map.observations
        ),
        key=lambda item: item.observation_id,
    ))


def _page_direction_x(spatial_map: PageSpatialMap) -> float | None:
    """Return the dominant horizontal writing direction; default to LTR."""
    directions: list[float] = []
    for observation in spatial_map.observations:
        if observation.kind != "text_block":
            continue
        raw_lines = observation.attributes.get("line_geometry")
        if not isinstance(raw_lines, list):
            continue
        for line in raw_lines:
            if not isinstance(line, dict):
                continue
            direction = line.get("direction")
            if (
                isinstance(direction, (list, tuple))
                and len(direction) == 2
                and isinstance(direction[0], (int, float))
                and not isinstance(direction[0], bool)
                and math.isfinite(float(direction[0]))
            ):
                directions.append(float(direction[0]))
    if not directions:
        return None
    if (
        any(value == 0 for value in directions)
        or (
            any(value > 0 for value in directions)
            and any(value < 0 for value in directions)
        )
    ):
        return 0.0
    if all(value == 0 for value in directions):
        return 0.0
    return -1.0 if sum(directions) < 0 else 1.0


def _column_candidates(
    spatial_map: PageSpatialMap,
    candidates: tuple[PageLayoutRegionCandidate, ...],
) -> tuple[PageLayoutColumnCandidate, ...]:
    """Find conservative columns from repeated direction-appropriate alignment.

    Wide text regions that cross another candidate lane's alignment edge are
    kept out of the lane and can be represented as spanning regions in traversal.
    No tolerance or fuzzy score is introduced.
    """
    direction_x = _page_direction_x(spatial_map)
    if direction_x is None or direction_x == 0:
        return ()
    alignment_basis: Literal["shared_left_edge", "shared_right_edge"] = (
        "shared_right_edge" if direction_x < 0 else "shared_left_edge"
    )
    text_regions = [
        item for item in candidates
        if item.grouping_basis == "p1_text_block_hierarchy"
        and item.envelope_bounds is not None
        and item.coordinate_space is not None
    ]
    alignment_edges_by_space: dict[str, set[float]] = {}
    for item in text_regions:
        assert item.envelope_bounds is not None
        alignment_coordinate = (
            item.envelope_bounds[2]
            if direction_x < 0
            else item.envelope_bounds[0]
        )
        alignment_edges_by_space.setdefault(item.coordinate_space or "", set()).add(
            alignment_coordinate
        )

    groups: dict[tuple[str, float], list[PageLayoutRegionCandidate]] = {}
    for item in text_regions:
        assert item.envelope_bounds is not None
        x0, _y0, x1, _y1 = item.envelope_bounds
        alignment_coordinate = x1 if direction_x < 0 else x0
        alignment_edges = alignment_edges_by_space[item.coordinate_space or ""]
        crosses_another_lane = any(
            x0 < other_edge < x1 for other_edge in alignment_edges
        )
        if crosses_another_lane:
            continue
        groups.setdefault(
            (item.coordinate_space or "", alignment_coordinate), []
        ).append(item)

    ordered_groups = sorted(
        (
            (space, alignment_coordinate, members)
            for (space, alignment_coordinate), members in groups.items()
            if len(members) >= 2
        ),
        key=lambda item: (
            item[0],
            -item[1] if direction_x < 0 else item[1],
            tuple(sorted(candidate.candidate_id for candidate in item[2])),
        ),
    )
    columns: list[PageLayoutColumnCandidate] = []
    for traversal_index, (space, alignment_coordinate, members) in enumerate(
        ordered_groups
    ):
        ordered_members = tuple(sorted(
            members,
            key=lambda item: (
                item.envelope_bounds[1] if item.envelope_bounds else 0.0,
                item.envelope_bounds[0] if item.envelope_bounds else 0.0,
                item.candidate_id,
            ),
        ))
        region_ids = tuple(item.candidate_id for item in ordered_members)
        component_ids = tuple(sorted({
            observation_id
            for item in ordered_members
            for observation_id in item.component_observation_ids
        }))
        bounds = (
            min(item.envelope_bounds[0] for item in ordered_members if item.envelope_bounds),
            min(item.envelope_bounds[1] for item in ordered_members if item.envelope_bounds),
            max(item.envelope_bounds[2] for item in ordered_members if item.envelope_bounds),
            max(item.envelope_bounds[3] for item in ordered_members if item.envelope_bounds),
        )
        identity = _digest({
            "archive_id": spatial_map.archive_id,
            "source_index_sha256": spatial_map.source_index_sha256,
            "page_number": spatial_map.page_number,
            "coordinate_space": space,
            "alignment_basis": alignment_basis,
            "alignment_coordinate": alignment_coordinate,
            "region_candidate_ids": region_ids,
            "rule_version": PAGE_LAYOUT_RULE_VERSION,
        })
        columns.append(PageLayoutColumnCandidate(
            column_candidate_id=identity,
            page_number=spatial_map.page_number,
            coordinate_space=space,
            alignment_basis=alignment_basis,
            alignment_coordinate=alignment_coordinate,
            region_candidate_ids=region_ids,
            component_observation_ids=component_ids,
            bounds=bounds,
            traversal_index=traversal_index,
        ))
    return tuple(columns)


def _non_overlapping_vertical_order(
    items: list[PageLayoutRegionCandidate],
) -> tuple[list[PageLayoutRegionCandidate], set[str]]:
    """Return vertically orderable regions and every region in an overlap conflict."""
    ordered = sorted(
        items,
        key=lambda item: (
            item.envelope_bounds[1] if item.envelope_bounds else 0.0,
            item.envelope_bounds[0] if item.envelope_bounds else 0.0,
            item.candidate_id,
        ),
    )
    active: list[PageLayoutRegionCandidate] = []
    conflicts: set[str] = set()
    for current in ordered:
        assert current.envelope_bounds is not None
        current_y0 = current.envelope_bounds[1]
        active = [
            previous for previous in active
            if previous.envelope_bounds is not None
            and previous.envelope_bounds[3] > current_y0
        ]
        if active:
            conflicts.add(current.candidate_id)
            conflicts.update(item.candidate_id for item in active)
        active.append(current)
    return (
        [item for item in ordered if item.candidate_id not in conflicts],
        conflicts,
    )


def _page_traversal(
    spatial_map: PageSpatialMap,
    candidates: tuple[PageLayoutRegionCandidate, ...],
    columns: tuple[PageLayoutColumnCandidate, ...],
) -> PageLayoutTraversal:
    """Derive a region traversal from column flow and spanning interruptions."""
    if spatial_map.page_status != "captured":
        return PageLayoutTraversal(disposition="observation_unavailable")
    bounded = {
        item.candidate_id: item
        for item in candidates
        if item.envelope_bounds is not None and item.coordinate_space is not None
    }
    unresolved = {item.candidate_id for item in candidates} - set(bounded)
    coordinate_spaces = {item.coordinate_space for item in bounded.values()}
    if len(coordinate_spaces) > 1:
        return PageLayoutTraversal(
            disposition="unresolved",
            unresolved_region_candidate_ids=tuple(sorted(
                item.candidate_id for item in candidates
            )),
        )
    if not bounded:
        return PageLayoutTraversal(
            disposition="unresolved",
            unresolved_region_candidate_ids=tuple(sorted(unresolved)),
        )

    element_by_id = {
        item.observation_id: item for item in spatial_map.observations
    }
    entries: list[PageLayoutTraversalEntry] = []

    if not columns:
        if _page_direction_x(spatial_map) == 0:
            return PageLayoutTraversal(
                disposition="unresolved",
                unresolved_region_candidate_ids=tuple(sorted(
                    item.candidate_id for item in candidates
                )),
            )
        ordered = sorted(
            bounded.values(),
            key=lambda item: (
                item.envelope_bounds[1] if item.envelope_bounds else 0.0,
                item.envelope_bounds[0] if item.envelope_bounds else 0.0,
                element_by_id.get(item.anchor_observation_id).source_order
                if element_by_id.get(item.anchor_observation_id) is not None else (),
                item.candidate_id,
            ),
        )
        vertical_flow = all(
            previous.envelope_bounds is not None
            and current.envelope_bounds is not None
            and previous.coordinate_space == current.coordinate_space
            and previous.envelope_bounds[3] <= current.envelope_bounds[1]
            and min(previous.envelope_bounds[2], current.envelope_bounds[2])
            > max(previous.envelope_bounds[0], current.envelope_bounds[0])
            for previous, current in zip(ordered, ordered[1:])
        )
        if not vertical_flow:
            unresolved.update(item.candidate_id for item in ordered)
            return PageLayoutTraversal(
                disposition="unresolved",
                unresolved_region_candidate_ids=tuple(sorted(unresolved)),
            )
        for item in ordered:
            assert item.envelope_bounds is not None
            entries.append(PageLayoutTraversalEntry(
                sequence_index=len(entries),
                region_candidate_id=item.candidate_id,
                ordering_basis="vertical_flow",
                bounds=item.envelope_bounds,
            ))
        return PageLayoutTraversal(
            disposition="ordered",
            entries=tuple(entries),
            unresolved_region_candidate_ids=tuple(sorted(unresolved)),
        )

    ordered_columns = tuple(sorted(columns, key=lambda item: item.traversal_index))
    column_by_region = {
        region_id: column
        for column in ordered_columns
        for region_id in column.region_candidate_ids
    }
    assigned: dict[str, list[PageLayoutRegionCandidate]] = {
        column.column_candidate_id: [] for column in ordered_columns
    }
    spanning: list[PageLayoutRegionCandidate] = []
    min_column_x = min(item.bounds[0] for item in ordered_columns)
    max_column_x = max(item.bounds[2] for item in ordered_columns)

    for candidate in bounded.values():
        if candidate.candidate_id in column_by_region:
            column = column_by_region[candidate.candidate_id]
            assigned[column.column_candidate_id].append(candidate)
            continue
        assert candidate.envelope_bounds is not None
        x0, _y0, x1, _y1 = candidate.envelope_bounds
        center_x = (x0 + x1) / 2
        containing_columns = [
            column for column in ordered_columns
            if column.bounds[0] <= center_x <= column.bounds[2]
        ]
        if len(containing_columns) == 1:
            assigned[containing_columns[0].column_candidate_id].append(candidate)
        elif len(ordered_columns) > 1 and x0 <= min_column_x and x1 >= max_column_x:
            spanning.append(candidate)
        else:
            unresolved.add(candidate.candidate_id)

    spanning.sort(key=lambda item: (
        item.envelope_bounds[1] if item.envelope_bounds else 0.0,
        item.candidate_id,
    ))
    for previous, current in zip(spanning, spanning[1:]):
        if (
            previous.envelope_bounds is not None
            and current.envelope_bounds is not None
            and current.envelope_bounds[1] < previous.envelope_bounds[3]
        ):
            unresolved.update((previous.candidate_id, current.candidate_id))
    spanning = [
        item for item in spanning if item.candidate_id not in unresolved
    ]
    cursor_y = float("-inf")
    for span in spanning:
        assert span.envelope_bounds is not None
        span_y0, span_y1 = span.envelope_bounds[1], span.envelope_bounds[3]
        for column in ordered_columns:
            column_items = assigned[column.column_candidate_id]
            before = [
                item for item in column_items
                if item.envelope_bounds is not None
                and item.envelope_bounds[1] >= cursor_y
                and item.envelope_bounds[3] <= span_y0
            ]
            overlapping = [
                item for item in column_items
                if item not in before
                and item.envelope_bounds is not None
                and item.envelope_bounds[1] < span_y1
                and item.envelope_bounds[3] > span_y0
            ]
            unresolved.update(item.candidate_id for item in overlapping)
            ordered_before, overlap_conflicts = _non_overlapping_vertical_order(before)
            unresolved.update(overlap_conflicts)
            for item in ordered_before:
                assert item.envelope_bounds is not None
                entries.append(PageLayoutTraversalEntry(
                    sequence_index=len(entries),
                    region_candidate_id=item.candidate_id,
                    column_candidate_id=column.column_candidate_id,
                    ordering_basis="column_flow",
                    bounds=item.envelope_bounds,
                ))
            before_ids = {item.candidate_id for item in before}
            column_items[:] = [
                item for item in column_items
                if item.candidate_id not in before_ids
            ]
        entries.append(PageLayoutTraversalEntry(
            sequence_index=len(entries),
            region_candidate_id=span.candidate_id,
            ordering_basis="spanning_band",
            bounds=span.envelope_bounds,
        ))
        cursor_y = max(cursor_y, span_y1)

    for column in ordered_columns:
        remaining = assigned[column.column_candidate_id]
        ordered_remaining, overlap_conflicts = _non_overlapping_vertical_order(
            remaining
        )
        unresolved.update(overlap_conflicts)
        for item in ordered_remaining:
            assert item.envelope_bounds is not None
            if item.envelope_bounds[1] < cursor_y:
                unresolved.add(item.candidate_id)
                continue
            entries.append(PageLayoutTraversalEntry(
                sequence_index=len(entries),
                region_candidate_id=item.candidate_id,
                column_candidate_id=column.column_candidate_id,
                ordering_basis="column_flow",
                bounds=item.envelope_bounds,
            ))

    if unresolved:
        disposition: Literal["ordered", "partial", "unresolved"] = (
            "partial" if entries else "unresolved"
        )
    else:
        disposition = "ordered"
    return PageLayoutTraversal(
        disposition=disposition,
        entries=tuple(entries),
        unresolved_region_candidate_ids=tuple(sorted(unresolved)),
    )


def _spatial_relationships(
    candidates: tuple[PageLayoutRegionCandidate, ...],
    *,
    max_relationships: int,
    max_comparisons: int,
) -> tuple[PageLayoutSpatialRelationship, ...]:
    if max_relationships < 1:
        raise ValueError("max_relationships must be positive")
    if max_comparisons < 1:
        raise ValueError("max_comparisons must be positive")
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
    comparisons = 0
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
            comparisons += 1
            if comparisons > max_comparisons:
                raise ValueError(
                    "page layout comparison limit exceeded; no partial map was returned"
                )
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




def _table_region_references(
    page_result: TablePageResult | None,
    canonical_document: CanonicalDocument | None,
    page_number: int,
) -> tuple[PageLayoutCanonicalRegionReference, ...]:
    """Link P4 table hypotheses to existing canonical TABLE identities without reparenting."""
    if page_result is None:
        if canonical_document is not None:
            raise ValueError("canonical document requires a corresponding table page result")
        return ()
    if canonical_document is None:
        raise ValueError("table page result requires its composed CanonicalDocument B")
    if page_result.page_number != page_number:
        raise ValueError("table page result belongs to another physical page")
    selected = set(page_result.selected_candidate_ids)
    if selected and not page_result.composition_applied:
        raise ValueError("selected SD-18 table overlays require completed canonical table composition")

    tables_by_candidate: dict[str, list[tuple[str, TablePayload, int | None]]] = {}
    for element in canonical_document.nodes:
        if element.type is ElementType.TABLE and isinstance(element.payload, TablePayload):
            candidate_id = element.payload.candidate_id
            if candidate_id:
                tables_by_candidate.setdefault(candidate_id, []).append(
                    (str(element.id), element.payload, element.page_number)
                )
    references: list[PageLayoutCanonicalRegionReference] = []
    for alternative in page_result.alternatives:
        is_selected = alternative.candidate_id in selected
        canonical_matches = tables_by_candidate.get(alternative.candidate_id, [])
        if is_selected and len(canonical_matches) != 1:
            raise ValueError(
                "each selected table candidate must resolve to exactly one canonical TABLE element"
            )
        if not is_selected and canonical_matches:
            raise ValueError("unselected table alternatives cannot have canonical TABLE elements")
        if is_selected:
            canonical_id, payload, canonical_page = canonical_matches[0]
            if canonical_page != page_number:
                raise ValueError("canonical table element belongs to another physical page")
            if alternative.region.bounds is not None:
                component_index = (
                    payload.region_component_ids.index(alternative.region.component_id)
                    if alternative.region.component_id in payload.region_component_ids else -1
                )
                if component_index < 0:
                    raise ValueError("canonical table payload does not retain its region component identity")
                if payload.coordinate_space != alternative.region.coordinate_space:
                    raise ValueError("canonical table coordinate space differs from its region evidence")
                if component_index >= len(payload.region_components) or (
                    payload.region_components[component_index] != alternative.region.bounds
                ):
                    raise ValueError("canonical table geometry differs from its region evidence")
                if component_index >= len(payload.region_component_rotations) or (
                    payload.region_component_rotations[component_index]
                    != alternative.region.local_rotation_degrees
                ):
                    raise ValueError("canonical table rotation differs from its region evidence")
        else:
            canonical_id = None
        component = alternative.region
        references.append(PageLayoutCanonicalRegionReference(
            candidate_id=alternative.candidate_id,
            component_id=component.component_id,
            canonical_element_id=canonical_id,
            disposition="active" if is_selected else "alternative_not_selected",
            bounds=component.bounds,
            coordinate_space=component.coordinate_space if component.bounds is not None else None,
            local_rotation_degrees=component.local_rotation_degrees,
        ))
    return tuple(sorted(references, key=lambda item: (item.candidate_id, item.component_id)))


def build_page_layout_map(
    spatial_map: PageSpatialMap,
    *,
    table_page_result: TablePageResult | None = None,
    canonical_document: CanonicalDocument | None = None,
    max_spatial_relationships: int = 100_000,
    max_spatial_comparisons: int = 1_000_000,
) -> PageLayoutMap:
    """Build a page-coordinate spatial model and region traversal from P1/P2.

    The page map is derived only from already captured observations. It retains
    source identities, source-hierarchy regions, measured spatial relationships,
    conservative column candidates and an explicit page-level traversal.
    """
    canonical_region_references = _table_region_references(
        table_page_result, canonical_document, spatial_map.page_number
    )
    candidates = (
        _region_candidates(spatial_map)
        if spatial_map.page_status == "captured"
        else ()
    )
    spatial_elements = _spatial_elements(spatial_map, candidates)
    columns = (
        _column_candidates(spatial_map, candidates)
        if spatial_map.page_status == "captured"
        else ()
    )
    traversal = _page_traversal(spatial_map, candidates, columns)
    relationships = _spatial_relationships(
        candidates,
        max_relationships=max_spatial_relationships,
        max_comparisons=max_spatial_comparisons,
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
    disposition: Literal["constructed", "partial", "observation_unavailable"] = (
        "observation_unavailable"
        if spatial_map.page_status != "captured"
        else "constructed" if traversal.disposition == "ordered"
        else "partial"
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
        "spatial_elements": [
            item.model_dump(mode="json") for item in spatial_elements
        ],
        "region_candidates": [item.model_dump(mode="json") for item in candidates],
        "column_candidates": [item.model_dump(mode="json") for item in columns],
        "traversal": traversal.model_dump(mode="json"),
        "spatial_relationships": [
            item.model_dump(mode="json") for item in relationships
        ],
        "canonical_region_references": [
            item.model_dump(mode="json") for item in canonical_region_references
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
        spatial_elements=spatial_elements,
        region_candidates=candidates,
        column_candidates=columns,
        traversal=traversal,
        spatial_relationships=relationships,
        canonical_region_references=canonical_region_references,
        observation_accounting=accounting,
        disposition=disposition,
    )
