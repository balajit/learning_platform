"""Conservative page-wide paint-order overlap candidates from archived evidence.

This module does not evaluate clipping, transparency, optional-content visibility,
or final pixels, and it does not associate paint events with clip/group contexts. A
positive-area bbox overlap between ordered paint-log events is only a candidate for
visual interaction, never proof of occlusion.
"""
from __future__ import annotations

import hashlib
import json
import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from learning_platform.pipeline.v1.specialists.notation_evidence import (
    NotationObservationLocator,
    PageSpatialMap,
    SpatialObservation,
)

PAINT_RELATIONSHIP_RULE_VERSION = "1.1"


class PagePaintOverlapCandidate(BaseModel):
    """Two ordered paint events whose captured bounds overlap positively."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    candidate_id: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    relationship_kind: Literal["later_paint_bbox_overlap"] = "later_paint_bbox_overlap"
    earlier_observation_id: str = Field(min_length=64, max_length=64)
    later_observation_id: str = Field(min_length=64, max_length=64)
    earlier_locator: NotationObservationLocator
    later_locator: NotationObservationLocator
    earlier_event_type: str = Field(min_length=1)
    later_event_type: str = Field(min_length=1)
    earlier_paint_sequence: int = Field(ge=0)
    later_paint_sequence: int = Field(ge=0)
    sequence_delta: int = Field(gt=0)
    earlier_bounds: tuple[float, float, float, float]
    later_bounds: tuple[float, float, float, float]
    intersection_bounds: tuple[float, float, float, float]
    intersection_area: float = Field(gt=0)
    earlier_layer: int | str | None = None
    later_layer: int | str | None = None
    layer_relation: Literal["same", "different", "unavailable"]
    clip_group_association_status: Literal["not_attempted"] = "not_attempted"
    render_adjudication_status: Literal["not_performed"] = "not_performed"

    @model_validator(mode="after")
    def validate_candidate(self) -> PagePaintOverlapCandidate:
        if self.earlier_observation_id == self.later_observation_id:
            raise ValueError("paint overlap candidate requires distinct events")
        if self.later_paint_sequence <= self.earlier_paint_sequence:
            raise ValueError("later paint event must have a greater sequence")
        if self.sequence_delta != self.later_paint_sequence - self.earlier_paint_sequence:
            raise ValueError("paint sequence delta must match event sequence positions")
        for bounds in (self.earlier_bounds, self.later_bounds, self.intersection_bounds):
            if not all(math.isfinite(value) for value in bounds):
                raise ValueError("paint event bounds must be finite")
            if bounds[2] < bounds[0] or bounds[3] < bounds[1]:
                raise ValueError("paint event bounds must have non-negative extent")
        x0 = max(self.earlier_bounds[0], self.later_bounds[0])
        y0 = max(self.earlier_bounds[1], self.later_bounds[1])
        x1 = min(self.earlier_bounds[2], self.later_bounds[2])
        y1 = min(self.earlier_bounds[3], self.later_bounds[3])
        expected = (x0, y0, x1, y1)
        if x1 <= x0 or y1 <= y0:
            raise ValueError("paint overlap candidate requires positive-area intersection")
        if self.intersection_bounds != expected:
            raise ValueError("intersection bounds must match the source event bounds")
        if not math.isclose(self.intersection_area, (x1 - x0) * (y1 - y0)):
            raise ValueError("intersection area must match the measured intersection")
        expected_layer_relation = (
            "unavailable"
            if self.earlier_layer is None or self.later_layer is None
            else "same" if self.earlier_layer == self.later_layer else "different"
        )
        if self.layer_relation != expected_layer_relation:
            raise ValueError("layer relation must match the captured layer values")
        expected_p2_identity = (
            "facet", "page", str(self.page_number), "bboxlog"
        )
        expected_evidence_path = f"/{self.page_number - 1}/bboxlog"
        for locator in (self.earlier_locator, self.later_locator):
            if (
                locator.p2_identity_key != expected_p2_identity
                or locator.evidence_location.section != "page_observations"
                or locator.evidence_location.path != expected_evidence_path
                or locator.evidence_location.role != "identity"
            ):
                raise ValueError(
                    "paint event locators must retain the exact page-scoped P2 bboxlog identity"
                )
        if (
            self.earlier_locator.nested_path != (self.earlier_paint_sequence,)
            or self.later_locator.nested_path != (self.later_paint_sequence,)
        ):
            raise ValueError("paint event locators must match exact bboxlog sequence positions")
        return self


class PagePaintRelationshipMap(BaseModel):
    """Deterministic, page-scoped paint overlap candidates and abstention ledger."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    archive_id: str = Field(min_length=64, max_length=64)
    source_index_sha256: str = Field(min_length=64, max_length=64)
    capture_profile_id: str = Field(min_length=1)
    capture_profile_version: str = Field(min_length=1)
    page_number: int = Field(ge=1)
    rule_version: str = PAINT_RELATIONSHIP_RULE_VERSION
    status: Literal["candidates_emitted", "no_overlap_candidates", "abstained"]
    candidates: tuple[PagePaintOverlapCandidate, ...] = ()
    unresolved_event_ids: tuple[str, ...] = ()
    comparison_count: int = Field(ge=0)
    comparison_budget: int = Field(gt=0)
    abstention_reasons: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_map(self) -> PagePaintRelationshipMap:
        candidate_ids = [item.candidate_id for item in self.candidates]
        if len(candidate_ids) != len(set(candidate_ids)):
            raise ValueError("paint relationship map contains duplicate candidate IDs")
        if len(self.unresolved_event_ids) != len(set(self.unresolved_event_ids)):
            raise ValueError("paint relationship map contains duplicate unresolved events")
        if any(item.page_number != self.page_number for item in self.candidates):
            raise ValueError("paint relationship candidate belongs to another page")
        if self.comparison_count > self.comparison_budget:
            raise ValueError("paint relationship comparison budget was exceeded")
        if self.status == "candidates_emitted" and not self.candidates:
            raise ValueError("candidate status requires at least one candidate")
        if self.status == "no_overlap_candidates" and self.candidates:
            raise ValueError("no-overlap status cannot contain candidates")
        if self.status == "abstained" and self.candidates:
            raise ValueError("abstained map cannot contain candidates")
        if self.status == "abstained" and not self.abstention_reasons:
            raise ValueError("abstained map requires explicit reasons")
        if self.status != "abstained" and self.abstention_reasons:
            raise ValueError("non-abstained map cannot carry blocking abstention reasons")
        return self


def _candidate_id(
    page_map: PageSpatialMap,
    earlier: SpatialObservation,
    later: SpatialObservation,
) -> str:
    payload = {
        "archive_id": page_map.archive_id,
        "source_index_sha256": page_map.source_index_sha256,
        "page_number": page_map.page_number,
        "rule_version": PAINT_RELATIONSHIP_RULE_VERSION,
        "earlier_observation_id": earlier.observation_id,
        "later_observation_id": later.observation_id,
    }
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _event_layer(observation: SpatialObservation) -> int | str | None:
    value = observation.attributes.get("layer")
    if type(value) is int:
        return value
    if isinstance(value, str) and value.strip():
        return value
    return None


def _event_sequence(observation: SpatialObservation) -> int | None:
    value = observation.attributes.get("paint_sequence")
    if type(value) is int and value >= 0:
        return value
    return None


def _event_type(observation: SpatialObservation) -> str | None:
    value = observation.attributes.get("event_type")
    return value if isinstance(value, str) and value else None


def _valid_positive_bounds(
    bounds: tuple[float, float, float, float] | None,
) -> bool:
    return (
        bounds is not None
        and all(math.isfinite(value) for value in bounds)
        and bounds[2] > bounds[0]
        and bounds[3] > bounds[1]
    )


def _make_candidate(
    page_map: PageSpatialMap,
    earlier: SpatialObservation,
    later: SpatialObservation,
) -> PagePaintOverlapCandidate:
    assert earlier.bounds is not None and later.bounds is not None
    earlier_sequence = _event_sequence(earlier)
    later_sequence = _event_sequence(later)
    earlier_type = _event_type(earlier)
    later_type = _event_type(later)
    if (
        earlier_sequence is None or later_sequence is None
        or earlier_type is None or later_type is None
    ):
        raise ValueError("internal error: unqualified paint event reached candidate builder")
    x0 = max(earlier.bounds[0], later.bounds[0])
    y0 = max(earlier.bounds[1], later.bounds[1])
    x1 = min(earlier.bounds[2], later.bounds[2])
    y1 = min(earlier.bounds[3], later.bounds[3])
    earlier_layer = _event_layer(earlier)
    later_layer = _event_layer(later)
    layer_relation: Literal["same", "different", "unavailable"] = (
        "unavailable"
        if earlier_layer is None or later_layer is None
        else "same" if earlier_layer == later_layer else "different"
    )
    if earlier_sequence < later_sequence:
        first, second = earlier, later
        first_sequence, second_sequence = earlier_sequence, later_sequence
        first_type, second_type = earlier_type, later_type
        first_layer, second_layer = earlier_layer, later_layer
        first_bounds, second_bounds = earlier.bounds, later.bounds
    else:
        first, second = later, earlier
        first_sequence, second_sequence = later_sequence, earlier_sequence
        first_type, second_type = later_type, earlier_type
        first_layer, second_layer = later_layer, earlier_layer
        first_bounds, second_bounds = later.bounds, earlier.bounds
    return PagePaintOverlapCandidate(
        candidate_id=_candidate_id(page_map, first, second),
        page_number=page_map.page_number,
        earlier_observation_id=first.observation_id,
        later_observation_id=second.observation_id,
        earlier_locator=first.locator,
        later_locator=second.locator,
        earlier_event_type=first_type,
        later_event_type=second_type,
        earlier_paint_sequence=first_sequence,
        later_paint_sequence=second_sequence,
        sequence_delta=second_sequence - first_sequence,
        earlier_bounds=first_bounds,
        later_bounds=second_bounds,
        intersection_bounds=(x0, y0, x1, y1),
        intersection_area=(x1 - x0) * (y1 - y0),
        earlier_layer=first_layer,
        later_layer=second_layer,
        layer_relation=layer_relation,
    )


def build_page_paint_relationship_map(
    page_map: PageSpatialMap,
    *,
    max_geometry_comparisons: int = 1_000_000,
) -> PagePaintRelationshipMap:
    """Emit bounded bbox-overlap candidates from the ordered archived paint log.

    A sweep on x-min limits comparisons to currently overlapping x intervals.
    The budget is fail-closed: no partial candidate map is returned. Candidate
    direction follows paint-log sequence, not reading order or semantic order.
    """
    if max_geometry_comparisons < 1:
        raise ValueError("max_geometry_comparisons must be positive")

    def result(
        *,
        status: Literal["candidates_emitted", "no_overlap_candidates", "abstained"],
        candidates: tuple[PagePaintOverlapCandidate, ...] = (),
        unresolved: tuple[str, ...] = (),
        comparisons: int = 0,
        reasons: tuple[str, ...] = (),
    ) -> PagePaintRelationshipMap:
        return PagePaintRelationshipMap(
            archive_id=page_map.archive_id,
            source_index_sha256=page_map.source_index_sha256,
            capture_profile_id=page_map.capture_profile_id,
            capture_profile_version=page_map.capture_profile_version,
            page_number=page_map.page_number,
            status=status,
            candidates=candidates,
            unresolved_event_ids=unresolved,
            comparison_count=comparisons,
            comparison_budget=max_geometry_comparisons,
            abstention_reasons=reasons,
        )

    if page_map.page_status != "captured":
        return result(status="abstained", reasons=("page_not_captured",))
    if page_map.capture_profile_version != "6":
        return result(status="abstained", reasons=("capture_profile_v6_required",))

    events = [item for item in page_map.observations if item.kind == "bboxlog_event"]
    if not events:
        return result(status="abstained", reasons=("bboxlog_events_unavailable",))

    sequences = [_event_sequence(item) for item in events]
    known_sequences = [value for value in sequences if value is not None]
    if len(known_sequences) != len(set(known_sequences)):
        raise ValueError("bboxlog paint sequence positions must be unique")

    eligible: list[SpatialObservation] = []
    unresolved: list[str] = []
    for event in events:
        if (
            _event_sequence(event) is None
            or _event_type(event) is None
            or not _valid_positive_bounds(event.bounds)
        ):
            unresolved.append(event.observation_id)
        else:
            eligible.append(event)

    if not eligible:
        return result(
            status="abstained",
            unresolved=tuple(sorted(unresolved)),
            reasons=("no_paint_events_with_sequence_type_and_positive_bounds",),
        )

    ordered = sorted(
        eligible,
        key=lambda item: (
            item.bounds[0] if item.bounds is not None else math.inf,
            item.bounds[2] if item.bounds is not None else math.inf,
            _event_sequence(item) if _event_sequence(item) is not None else math.inf,
            item.observation_id,
        ),
    )
    active: list[SpatialObservation] = []
    candidates: list[PagePaintOverlapCandidate] = []
    comparisons = 0
    for current in ordered:
        assert current.bounds is not None
        active = [
            prior for prior in active
            if prior.bounds is not None and prior.bounds[2] > current.bounds[0]
        ]
        for prior in active:
            comparisons += 1
            if comparisons > max_geometry_comparisons:
                raise ValueError(
                    "page paint geometry comparison budget exceeded; no partial map emitted"
                )
            assert prior.bounds is not None
            overlap_y = min(prior.bounds[3], current.bounds[3]) - max(
                prior.bounds[1], current.bounds[1]
            )
            if overlap_y <= 0:
                continue
            # Positive x overlap is guaranteed by the active interval condition.
            first_sequence = _event_sequence(prior)
            second_sequence = _event_sequence(current)
            assert first_sequence is not None and second_sequence is not None
            if first_sequence == second_sequence:
                raise ValueError("bboxlog paint sequence positions must be unique")
            earlier, later = (
                (prior, current) if first_sequence < second_sequence else (current, prior)
            )
            candidates.append(_make_candidate(page_map, earlier, later))
        active.append(current)

    candidates.sort(
        key=lambda item: (
            item.earlier_paint_sequence,
            item.later_paint_sequence,
            item.candidate_id,
        )
    )
    status: Literal["candidates_emitted", "no_overlap_candidates"] = (
        "candidates_emitted" if candidates else "no_overlap_candidates"
    )
    return result(
        status=status,
        candidates=tuple(candidates),
        unresolved=tuple(sorted(unresolved)),
        comparisons=comparisons,
    )
