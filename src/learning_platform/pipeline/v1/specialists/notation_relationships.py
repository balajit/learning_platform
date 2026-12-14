"""Neutral, owner-bounded spatial relationships for Pipeline V1 notation.

This module records measured relationships and candidate links only. It does not
recognize mathematical roles, select attachments, or mutate CanonicalDocument.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from collections.abc import Mapping, Sequence
from statistics import median
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from learning_platform.models.v1.document import CanonicalDocument, ElementType
from learning_platform.pipeline.v1.specialists.notation_evidence import (
    PageSpatialMap,
    SpatialObservation,
)
from learning_platform.pipeline.v1.specialists.page_layout import (
    PageLayoutMap,
    qualify_page_layout_scope,
)

RELATIONSHIP_PRODUCER = "notation_relationships"
RELATIONSHIP_RULE_VERSION = "1.1"

OwnerElementType = Literal["paragraph", "list_item", "table_cell", "equation"]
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

_OWNER_TYPES: dict[ElementType, OwnerElementType] = {
    ElementType.PARAGRAPH: "paragraph",
    ElementType.LIST_ITEM: "list_item",
    ElementType.TABLE_CELL: "table_cell",
    ElementType.EQUATION: "equation",
}
_AGGREGATE_OBSERVATION_KINDS = {"text_block", "text_span"}

BoundaryQualification = Literal["established", "not_established"]
ScopeBlockingReason = Literal[
    "page_region_membership_not_established",
    "page_column_membership_not_established",
    "page_layout_review_artifact_not_trusted",
]
SCOPE_QUALIFICATION_VERSION = "1.1"


class NotationOwnerReference(BaseModel):
    """An existing canonical owner; never a Stage 4_M-created boundary."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    element_id: str = Field(min_length=1)
    element_type: OwnerElementType


class NotationScopeQualification(BaseModel):
    """Evidence-backed gate for resolving candidates within page layout scope.

    Page and canonical owner boundaries are validated by the graph builder.
    General page-region and page-column membership require a separate upstream
    layout contract and a trusted source-visual review artifact; they are never
    inferred from geometry or OrderSequence.region_id.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    qualification_version: str = SCOPE_QUALIFICATION_VERSION
    layout_map_id: str | None = Field(default=None, min_length=64, max_length=64)
    layout_review_digest: str | None = Field(default=None, min_length=64, max_length=64)
    layout_review_trust_status: Literal[
        "not_provided", "unverified", "verified"
    ] = "not_provided"
    page_boundary_status: Literal["established"] = "established"
    canonical_owner_boundary_status: Literal["established"] = "established"
    region_boundary_status: BoundaryQualification
    column_boundary_status: BoundaryQualification
    region_membership_evidence_ids: tuple[str, ...] = ()
    column_membership_evidence_ids: tuple[str, ...] = ()
    reading_order_status: str = Field(min_length=1)
    global_resolution_eligible: bool = False
    blocking_reasons: tuple[ScopeBlockingReason, ...]

    @model_validator(mode="after")
    def validate_scope_qualification(self) -> NotationScopeQualification:
        if len(set(self.region_membership_evidence_ids)) != len(
            self.region_membership_evidence_ids
        ):
            raise ValueError("region membership evidence references must be unique")
        if len(set(self.column_membership_evidence_ids)) != len(
            self.column_membership_evidence_ids
        ):
            raise ValueError("column membership evidence references must be unique")
        if (self.region_boundary_status == "established") != bool(
            self.region_membership_evidence_ids
        ):
            raise ValueError(
                "established region membership requires evidence references, "
                "and unestablished membership cannot claim them"
            )
        if (self.column_boundary_status == "established") != bool(
            self.column_membership_evidence_ids
        ):
            raise ValueError(
                "established column membership requires evidence references, "
                "and unestablished membership cannot claim them"
            )
        expected_reasons_list: list[ScopeBlockingReason] = []
        if self.region_boundary_status != "established":
            expected_reasons_list.append("page_region_membership_not_established")
        if self.column_boundary_status != "established":
            expected_reasons_list.append("page_column_membership_not_established")
        expected_reasons = tuple(expected_reasons_list)
        if self.layout_review_trust_status != "verified":
            expected_reasons = (
                *expected_reasons,
                "page_layout_review_artifact_not_trusted",
            )
        if self.blocking_reasons != expected_reasons:
            raise ValueError(
                "scope blocking reasons must exactly reflect missing boundaries and review trust"
            )
        if self.global_resolution_eligible != (not expected_reasons):
            raise ValueError(
                "global resolution is eligible only when all page and owner "
                "boundaries are established"
            )
        if self.global_resolution_eligible and (
            self.layout_map_id is None
            or self.layout_review_digest is None
            or self.layout_review_trust_status != "verified"
        ):
            raise ValueError(
                "global resolution eligibility requires a qualified page-layout "
                "map and review digest"
            )
        if self.layout_review_digest is not None and self.layout_map_id is None:
            raise ValueError(
                "page-layout review digest requires its page-layout map identity"
            )
        if (self.layout_review_digest is None) != (
            self.layout_review_trust_status == "not_provided"
        ):
            raise ValueError(
                "page-layout review trust status must match review digest presence"
            )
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
        return self


class NotationRelationshipCandidate(BaseModel):
    """A source-addressed neutral relationship candidate, not an accepted parse edge."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    candidate_id: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    source_observation_id: str = Field(min_length=64, max_length=64)
    target_observation_id: str = Field(min_length=64, max_length=64)
    owner_path: tuple[NotationOwnerReference, ...] = Field(min_length=1)
    relationship_kind: RelationshipKind
    candidate_basis: CandidateBasis
    visibility: VisibilityStatus
    coordinate_space: str | None = None
    intervening_observation_ids: tuple[str, ...] = ()
    measurements: dict[str, float] = Field(default_factory=dict)
    producer: str = RELATIONSHIP_PRODUCER
    rule_version: str = RELATIONSHIP_RULE_VERSION

    @model_validator(mode="after")
    def validate_candidate(self) -> NotationRelationshipCandidate:
        if self.source_observation_id == self.target_observation_id:
            raise ValueError("relationship candidate endpoints must be distinct")
        if len(set(self.intervening_observation_ids)) != len(self.intervening_observation_ids):
            raise ValueError("intervening observation references must be unique")
        if self.visibility == "blocked" and not self.intervening_observation_ids:
            raise ValueError("blocked line-of-sight candidates require intervening evidence")
        if self.candidate_basis != "line_of_sight" and self.visibility != "not_evaluated":
            raise ValueError("visibility is evaluated only for line-of-sight candidates")
        if not all(math.isfinite(value) for value in self.measurements.values()):
            raise ValueError("relationship measurements must be finite")
        return self


class NotationRelationshipGraph(BaseModel):
    """Deterministic graph over existing observations and existing canonical owners."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    graph_id: str = Field(min_length=64, max_length=64)
    archive_id: str = Field(min_length=64, max_length=64)
    source_index_sha256: str = Field(min_length=64, max_length=64)
    document_id: str = Field(min_length=1)
    page_number: int = Field(ge=1)
    layout_map_id: str | None = Field(default=None, min_length=64, max_length=64)
    layout_review_digest: str | None = Field(default=None, min_length=64, max_length=64)
    scope_qualification: NotationScopeQualification
    producer: str = RELATIONSHIP_PRODUCER
    rule_version: str = RELATIONSHIP_RULE_VERSION
    script_positions: tuple[ScriptPositionEvidence, ...] = ()
    candidates: tuple[NotationRelationshipCandidate, ...] = ()
    unowned_observation_ids: tuple[str, ...] = ()
    unmeasured_character_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_graph(self) -> NotationRelationshipGraph:
        candidate_ids = [item.candidate_id for item in self.candidates]
        if len(candidate_ids) != len(set(candidate_ids)):
            raise ValueError("relationship graph contains duplicate candidate identities")
        if any(item.page_number != self.page_number for item in self.candidates):
            raise ValueError("relationship graph contains a candidate from another page")
        if self.scope_qualification.global_resolution_eligible and (
            self.scope_qualification.blocking_reasons
        ):
            raise ValueError("eligible notation scope cannot retain blocking reasons")
        if self.layout_map_id != self.scope_qualification.layout_map_id:
            raise ValueError(
                "relationship graph and scope qualification layout IDs differ"
            )
        if self.layout_review_digest != self.scope_qualification.layout_review_digest:
            raise ValueError(
                "relationship graph and scope qualification review digests differ"
            )
        return self


def require_global_resolution_scope(graph: NotationRelationshipGraph) -> None:
    """Fail closed before any global resolver consumes this candidate graph."""
    qualification = graph.scope_qualification
    if not qualification.global_resolution_eligible:
        reasons = ", ".join(qualification.blocking_reasons)
        raise ValueError(f"global notation resolution is blocked: {reasons}")


OwnerKey = tuple[tuple[str, str], ...]
LineKey = tuple[OwnerKey, int, int, str]


def _owner_key(path: tuple[NotationOwnerReference, ...]) -> OwnerKey:
    return tuple((item.element_id, item.element_type) for item in path)


def _owner_paths(
    document: CanonicalDocument, page_number: int
) -> dict[str, tuple[NotationOwnerReference, ...]]:
    nodes = {str(item.id): item for item in document.nodes}
    paths: dict[str, tuple[NotationOwnerReference, ...]] = {}

    for element in document.nodes:
        if element.page_number not in (None, page_number):
            continue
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

        owner_path = tuple(reversed(chain))
        if not owner_path:
            continue
        for address in element.source_addresses:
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
) -> dict[tuple[int, int], tuple[tuple[float, float], int | None]]:
    result: dict[tuple[int, int], tuple[tuple[float, float], int | None]] = {}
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
            direction = _finite_pair(raw_line.get("direction"))
            writing_mode = raw_line.get("writing_mode")
            if type(line_index) is not int or direction is None:
                continue
            magnitude = math.hypot(*direction)
            if magnitude == 0:
                continue
            normalized = direction[0] / magnitude, direction[1] / magnitude
            mode = writing_mode if type(writing_mode) is int else None
            result[(block_index, line_index)] = normalized, mode
    return result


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


def _append_candidate(
    candidates: list[NotationRelationshipCandidate],
    *,
    page_map: PageSpatialMap,
    source: SpatialObservation,
    target: SpatialObservation,
    owner_path: tuple[NotationOwnerReference, ...],
    relationship_kind: RelationshipKind,
    candidate_basis: CandidateBasis,
    visibility: VisibilityStatus,
    coordinate_space: str | None = None,
    intervening_ids: tuple[str, ...] = (),
    measurements: dict[str, float] | None = None,
    max_candidate_edges: int,
) -> None:
    if len(candidates) >= max_candidate_edges:
        raise ValueError(
            "notation relationship candidate limit exceeded; no partial graph was returned"
        )
    candidates.append(NotationRelationshipCandidate(
        candidate_id=_candidate_id(
            page_map, source.observation_id, target.observation_id,
            relationship_kind, candidate_basis, owner_path,
        ),
        page_number=page_map.page_number,
        source_observation_id=source.observation_id,
        target_observation_id=target.observation_id,
        owner_path=owner_path,
        relationship_kind=relationship_kind,
        candidate_basis=candidate_basis,
        visibility=visibility,
        coordinate_space=coordinate_space,
        intervening_observation_ids=intervening_ids,
        measurements=measurements or {},
    ))


def build_notation_relationship_graph(
    spatial_map: PageSpatialMap,
    working_document: CanonicalDocument,
    *,
    layout_map: PageLayoutMap | None = None,
    max_candidate_edges: int = 100_000,
) -> NotationRelationshipGraph:
    """Build neutral relationships within the exact upstream canonical owner path.

    RAWDICT characters are the primary text atoms. Text-trace characters remain
    independently addressable evidence and are not joined to RAWDICT by array index.
    Missing owner attribution or geometry is reported, never guessed.
    """
    if max_candidate_edges < 1:
        raise ValueError("max_candidate_edges must be positive")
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

    if layout_map is not None:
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

    owner_paths = _owner_paths(working_document, spatial_map.page_number)
    line_metadata = _line_metadata(spatial_map)
    span_flags = _span_flags_by_source(spatial_map)

    owned_observations: list[tuple[SpatialObservation, tuple[NotationOwnerReference, ...]]] = []
    unowned_ids: list[str] = []
    for observation in spatial_map.observations:
        source_id = observation.source_address_id
        owner_path = owner_paths.get(source_id) if source_id is not None else None
        if owner_path is None:
            unowned_ids.append(observation.observation_id)
        else:
            owned_observations.append((observation, owner_path))

    characters_by_line: dict[LineKey, list[tuple[SpatialObservation, tuple[NotationOwnerReference, ...]]]] = defaultdict(list)
    bounded_by_owner_space: dict[tuple[OwnerKey, str], list[SpatialObservation]] = defaultdict(list)
    page_blockers_by_space: dict[str, list[SpatialObservation]] = defaultdict(list)
    unmeasured_ids: list[str] = []
    for observation in spatial_map.observations:
        if (
            observation.bounds is not None
            and observation.coordinate_space is not None
            and observation.kind not in _AGGREGATE_OBSERVATION_KINDS
            and observation.kind not in {"text_trace_character", "bboxlog_event"}
        ):
            page_blockers_by_space[observation.coordinate_space].append(observation)

    for observation, owner_path in owned_observations:
        owner_key = _owner_key(owner_path)
        if (
            observation.bounds is not None
            and observation.coordinate_space is not None
            and observation.kind not in _AGGREGATE_OBSERVATION_KINDS
        ):
            bounded_by_owner_space[(owner_key, observation.coordinate_space)].append(observation)
        if observation.kind != "text_character":
            continue
        if len(observation.source_order) < 4:
            unmeasured_ids.append(observation.observation_id)
            continue
        if observation.bounds is None or observation.coordinate_space is None:
            unmeasured_ids.append(observation.observation_id)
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
            unmeasured_ids.extend(item.observation_id for item, _ in members)
            continue
        direction, writing_mode = line_info
        raw_positions: list[tuple[SpatialObservation, tuple[NotationOwnerReference, ...], float, float, tuple[float, float], tuple[float, float]]] = []
        for observation, owner_path in members:
            if observation.origin is None:
                unmeasured_ids.append(observation.observation_id)
                continue
            along_origin, normal_origin = _project_point(observation.origin, direction)
            if observation.bounds is None:
                unmeasured_ids.append(observation.observation_id)
                continue
            along_bounds, normal_bounds = _project_bounds(observation.bounds, direction)
            raw_positions.append((
                observation, owner_path, along_origin, normal_origin,
                along_bounds, normal_bounds,
            ))
        if not raw_positions:
            continue
        line_reference_normal = median(item[3] for item in raw_positions)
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
            )
            script_positions.append(position)
            position_by_id[observation.observation_id] = position
            characters_by_owner_direction[(
                _owner_key(owner_path), coordinate_space, direction
            )].append(observation)

    candidates: list[NotationRelationshipCandidate] = []
    for line_key, members in sorted(characters_by_line.items(), key=lambda item: item[0]):
        members.sort(key=lambda item: (item[0].source_order, item[0].observation_id))
        for (left, owner_path), (right, _) in zip(members, members[1:]):
            _append_candidate(
                candidates,
                page_map=spatial_map,
                source=left,
                target=right,
                owner_path=owner_path,
                relationship_kind="provider_sequence",
                candidate_basis="provider_sequence",
                visibility="not_evaluated",
                coordinate_space=left.coordinate_space,
                measurements={},
                max_candidate_edges=max_candidate_edges,
            )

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
                max_candidate_edges=max_candidate_edges,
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
                    if owner_path is None or _owner_key(owner_path) != owner_key:
                        continue
                    _append_candidate(
                        candidates,
                        page_map=spatial_map,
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
                        max_candidate_edges=max_candidate_edges,
                    )
            active_by_line[current_line].append(current)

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
                if owner_path is None or _owner_key(owner_path) != owner_key:
                    continue
                _append_candidate(
                    candidates,
                    page_map=spatial_map,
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
                    max_candidate_edges=max_candidate_edges,
                )
            active.append(current)

    layout_evidence = (
        qualify_page_layout_scope(
            layout_map,
            tuple(
                (item.source_observation_id, item.target_observation_id)
                for item in candidates
            ),
        )
        if layout_map is not None
        else None
    )
    region_established = bool(
        layout_evidence and layout_evidence.region_membership_established
    )
    column_established = bool(
        layout_evidence and layout_evidence.column_membership_established
    )
    blocking_reasons: list[ScopeBlockingReason] = []
    if not region_established:
        blocking_reasons.append("page_region_membership_not_established")
    if not column_established:
        blocking_reasons.append("page_column_membership_not_established")
    review_trust_status = (
        layout_evidence.review_trust_status
        if layout_evidence is not None else "not_provided"
    )
    if review_trust_status != "verified":
        blocking_reasons.append("page_layout_review_artifact_not_trusted")
    scope_qualification = NotationScopeQualification(
        layout_map_id=layout_map.page_layout_id if layout_map is not None else None,
        layout_review_digest=(
            layout_evidence.review_digest if layout_evidence is not None else None
        ),
        layout_review_trust_status=review_trust_status,
        region_boundary_status=(
            "established" if region_established else "not_established"
        ),
        column_boundary_status=(
            "established" if column_established else "not_established"
        ),
        region_membership_evidence_ids=(
            layout_evidence.region_evidence_ids
            if region_established and layout_evidence
            else ()
        ),
        column_membership_evidence_ids=(
            layout_evidence.column_evidence_ids
            if column_established and layout_evidence
            else ()
        ),
        reading_order_status=working_document.reading_order.status,
        global_resolution_eligible=not blocking_reasons,
        blocking_reasons=tuple(blocking_reasons),
    )

    graph_payload = {
        "archive_id": spatial_map.archive_id,
        "source_index_sha256": spatial_map.source_index_sha256,
        "document_id": working_document.document_id,
        "page_number": spatial_map.page_number,
        "layout_map_id": layout_map.page_layout_id if layout_map is not None else None,
        "scope_qualification": scope_qualification.model_dump(mode="json"),
        "owner_paths": {
            source_id: [item.model_dump(mode="json") for item in path]
            for source_id, path in sorted(owner_paths.items())
        },
        "producer": RELATIONSHIP_PRODUCER,
        "rule_version": RELATIONSHIP_RULE_VERSION,
    }
    graph_id = hashlib.sha256(json.dumps(
        graph_payload, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")).hexdigest()
    return NotationRelationshipGraph(
        graph_id=graph_id,
        archive_id=spatial_map.archive_id,
        source_index_sha256=spatial_map.source_index_sha256,
        document_id=working_document.document_id,
        page_number=spatial_map.page_number,
        layout_map_id=layout_map.page_layout_id if layout_map is not None else None,
        layout_review_digest=(
            layout_evidence.review_digest if layout_evidence is not None else None
        ),
        scope_qualification=scope_qualification,
        script_positions=tuple(sorted(
            script_positions, key=lambda item: item.observation_id
        )),
        candidates=tuple(sorted(
            candidates, key=lambda item: item.candidate_id
        )),
        unowned_observation_ids=tuple(sorted(unowned_ids)),
        unmeasured_character_ids=tuple(sorted(set(unmeasured_ids))),
    )
