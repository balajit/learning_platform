"""V1 page-wide notation evidence view over existing P1/P2 observations.

This module does not capture, extract, normalize, or create source observations.
Every map node points to an existing P2 identity and an exact archived location.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping, Sequence
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from learning_platform.models.v1.document import PageGeometry, SpatialBounds
from learning_platform.models.v1.notation import NotationEnumerationReport
from learning_platform.pipeline.v1.capture.archive import CaptureArchive
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    EvidenceLocation,
    FacetCoverage,
    SourceObservationEntry,
    SourceObservationIndex,
    SourceObservationResolver,
    reconcile_source_observation_index,
)

SpatialObservationKind = Literal[
    "text_block",
    "text_span",
    "text_character",
    "text_trace_character",
    "drawing",
    "drawing_context",
    "drawing_component",
    "image_occurrence",
    "image_resource",
    "bboxlog_event",
]


class NotationObservationLocator(BaseModel):
    """Locator into an existing P2 entry and one of its exact archive locations.

    nested_path is relative to evidence_location. It locates a member inside an
    already captured collection/record; it is not a new SourceAddress.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    p2_identity_key: tuple[str, ...] = Field(min_length=1)
    evidence_location: EvidenceLocation
    nested_path: tuple[str | int, ...] = ()


CorrespondenceMatchBasis = Literal[
    "exact_font_name", "exact_origin", "exact_text_sequence",
    "exact_bounds_union", "same_coordinate_space",
]


def _evidence_digest(payload: object) -> str:
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class ObservationCorrespondenceAlternative(BaseModel):
    """One exact, reversible RAWDICT-to-trace correspondence hypothesis."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    alternative_id: str = Field(min_length=64, max_length=64)
    rawdict_observation_ids: tuple[str, ...] = Field(min_length=1)
    trace_observation_ids: tuple[str, ...] = Field(min_length=1)
    match_basis: tuple[CorrespondenceMatchBasis, ...] = Field(min_length=1)
    rule_version: str = "1.0"

    @model_validator(mode="after")
    def validate_alternative(self) -> ObservationCorrespondenceAlternative:
        if tuple(sorted(set(self.rawdict_observation_ids))) != self.rawdict_observation_ids:
            raise ValueError("correspondence RAWDICT endpoints must be unique and sorted")
        if tuple(sorted(set(self.trace_observation_ids))) != self.trace_observation_ids:
            raise ValueError("correspondence trace endpoints must be unique and sorted")
        if len(set(self.match_basis)) != len(self.match_basis):
            raise ValueError("correspondence match basis values must be unique")
        payload = {
            "rawdict_observation_ids": list(self.rawdict_observation_ids),
            "trace_observation_ids": list(self.trace_observation_ids),
            "match_basis": list(self.match_basis),
            "rule_version": self.rule_version,
        }
        if _evidence_digest(payload) != self.alternative_id:
            raise ValueError("correspondence alternative identity mismatch")
        return self


class ObservationCorrespondence(BaseModel):
    """One connected component of competing exact correspondence alternatives."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    correspondence_id: str = Field(min_length=64, max_length=64)
    archive_id: str = Field(min_length=64, max_length=64)
    source_index_sha256: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    rawdict_observation_ids: tuple[str, ...] = Field(min_length=1)
    trace_observation_ids: tuple[str, ...] = Field(min_length=1)
    alternatives: tuple[ObservationCorrespondenceAlternative, ...] = Field(min_length=1)
    cardinality: Literal["one_to_one", "one_to_many", "many_to_one", "many_to_many"]
    disposition: Literal["unique_exact_candidate", "ambiguous"]
    reason_codes: tuple[str, ...] = ()
    rule_version: str = "1.0"

    def identity_payload(self) -> dict[str, object]:
        return {
            "archive_id": self.archive_id,
            "source_index_sha256": self.source_index_sha256,
            "page_number": self.page_number,
            "rawdict_observation_ids": list(self.rawdict_observation_ids),
            "trace_observation_ids": list(self.trace_observation_ids),
            "alternatives": [item.model_dump(mode="json") for item in self.alternatives],
            "cardinality": self.cardinality,
            "disposition": self.disposition,
            "reason_codes": list(self.reason_codes),
            "rule_version": self.rule_version,
        }

    @model_validator(mode="after")
    def validate_correspondence(self) -> ObservationCorrespondence:
        raw_ids = tuple(sorted({
            value for item in self.alternatives for value in item.rawdict_observation_ids
        }))
        trace_ids = tuple(sorted({
            value for item in self.alternatives for value in item.trace_observation_ids
        }))
        if raw_ids != self.rawdict_observation_ids or trace_ids != self.trace_observation_ids:
            raise ValueError("correspondence endpoint unions differ from alternatives")
        if tuple(sorted(self.alternatives, key=lambda item: item.alternative_id)) != self.alternatives:
            raise ValueError("correspondence alternatives must be sorted by identity")
        expected_cardinality = (
            "one_to_one" if len(raw_ids) == 1 and len(trace_ids) == 1
            else "one_to_many" if len(raw_ids) == 1
            else "many_to_one" if len(trace_ids) == 1
            else "many_to_many"
        )
        if self.cardinality != expected_cardinality:
            raise ValueError("correspondence cardinality differs from endpoint unions")
        expected_disposition = "unique_exact_candidate" if len(self.alternatives) == 1 else "ambiguous"
        if self.disposition != expected_disposition:
            raise ValueError("correspondence disposition differs from alternative count")
        if _evidence_digest(self.identity_payload()) != self.correspondence_id:
            raise ValueError("correspondence identity mismatch")
        return self


class NotationEnumerationLimitError(RuntimeError):
    """Bounded enumeration frontier with any completed partial results retained."""

    def __init__(
        self,
        report: NotationEnumerationReport,
        *,
        partial_results: Sequence[object] = (),
    ) -> None:
        self.report = report
        self.partial_results = tuple(partial_results)
        super().__init__(
            f"{report.producer_id} exhausted {report.limit_name} "
            f"({report.attempted_count}/{report.limit_value})"
        )


class PageFrameEvidence(BaseModel):
    """Page-frame facts preserved by capture; transforms are never invented."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    page_rect_displayed: tuple[float, float, float, float] | None = None
    page_rect_coordinate_space: str | None = None
    media_box_pdf: tuple[float, float, float, float] | None = None
    media_box_coordinate_space: str | None = None
    crop_box_pdf: tuple[float, float, float, float] | None = None
    crop_box_coordinate_space: str | None = None
    rotation_degrees: int | None = None
    text_coordinate_space: str | None = None
    transform_chain_status: Literal["not_captured"] = "not_captured"

    @model_validator(mode="after")
    def validate_page_frame(self) -> PageFrameEvidence:
        for name, bounds in (
            ("displayed page rectangle", self.page_rect_displayed),
            ("MediaBox", self.media_box_pdf),
            ("CropBox", self.crop_box_pdf),
        ):
            if bounds is not None and not _valid_frame_bounds(bounds):
                raise ValueError(f"{name} must be finite and have non-negative extent")
        coordinate_spaces = (
            self.page_rect_coordinate_space,
            self.media_box_coordinate_space,
            self.crop_box_coordinate_space,
            self.text_coordinate_space,
        )
        if any(value is not None and not value.strip() for value in coordinate_spaces):
            raise ValueError("page-frame coordinate-space labels must be non-empty")
        if (
            self.page_rect_displayed is not None
            and self.page_rect_coordinate_space is None
        ):
            raise ValueError(
                "displayed page rectangle requires its coordinate-space label"
            )
        if self.media_box_pdf is not None and self.media_box_coordinate_space is None:
            raise ValueError("MediaBox requires its coordinate-space label")
        if self.crop_box_pdf is not None and self.crop_box_coordinate_space is None:
            raise ValueError("CropBox requires its coordinate-space label")
        if self.rotation_degrees is not None and self.rotation_degrees not in {
            0, 90, 180, 270,
        }:
            raise ValueError("page rotation must be a right-angle rotation")
        return self


def _valid_frame_bounds(
    bounds: tuple[float, float, float, float],
) -> bool:
    x0, y0, x1, y1 = bounds
    return (
        all(math.isfinite(value) for value in bounds)
        and x1 >= x0
        and y1 >= y0
    )


class GlyphGeometryEvidence(BaseModel):
    """P4-derived character quad; never a captured transform or exact glyph outline."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    status: Literal["available", "invalid", "unavailable", "not_attempted_budget"]
    evidence_source: Literal["pymupdf_recovered_char_quad"] = "pymupdf_recovered_char_quad"
    basis_kind: Literal["provider_quad_basis"] | None = None
    corners_ul_ur_ll_lr: tuple[tuple[float, float], ...] | None = None
    coordinate_space: str | None = None
    source_address_id: str = Field(min_length=1)
    nested_path: tuple[str | int, ...] = Field(min_length=1)
    pymupdf_version: str | None = None
    mupdf_version: str | None = None
    reason: str | None = None

    @model_validator(mode="after")
    def validate_glyph_geometry(self) -> GlyphGeometryEvidence:
        if self.status == "available":
            if (
                self.basis_kind != "provider_quad_basis"
                or self.corners_ul_ur_ll_lr is None
                or len(self.corners_ul_ur_ll_lr) != 4
                or self.coordinate_space is None
                or self.pymupdf_version is None
                or self.mupdf_version is None
                or self.reason is not None
            ):
                raise ValueError("available glyph geometry requires exact quad and runtime provenance")
            if any(
                not math.isfinite(value)
                for point in self.corners_ul_ur_ll_lr for value in point
            ):
                raise ValueError("glyph geometry corners must be finite")
        elif self.corners_ul_ur_ll_lr is not None or self.basis_kind is not None:
            raise ValueError("unavailable glyph geometry cannot expose a usable basis")
        if self.status in {"invalid", "unavailable", "not_attempted_budget"} and not self.reason:
            raise ValueError("non-available glyph geometry requires a reason")
        return self


class SpatialObservation(BaseModel):
    """Neutral page observation; it carries no mathematical-role assertion."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    observation_id: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    kind: SpatialObservationKind
    locator: NotationObservationLocator
    source_address_id: str | None = None
    # Provider-native position only; this is not a reading-order assertion.
    source_order: tuple[int, ...] = ()
    text: str | None = None
    unicode_codepoint: int | None = Field(default=None, ge=0, le=0x10FFFF)
    glyph_id: int | None = Field(default=None, ge=0)
    origin: tuple[float, float] | None = None
    bounds: tuple[float, float, float, float] | None = None
    coordinate_space: str | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)
    glyph_geometry: GlyphGeometryEvidence | None = None

    @model_validator(mode="after")
    def validate_geometry(self) -> SpatialObservation:
        if self.bounds is not None:
            if not all(math.isfinite(value) for value in self.bounds):
                raise ValueError("observation bounds must be finite")
            x0, y0, x1, y1 = self.bounds
            if x1 < x0 or y1 < y0:
                raise ValueError("observation bounds must have non-negative extent")
        if self.origin is not None and not all(math.isfinite(value) for value in self.origin):
            raise ValueError("observation origin must be finite")
        if self.source_address_id is not None and self.locator.p2_identity_key != (
            "source", self.source_address_id
        ):
            raise ValueError("source-address observation must retain its exact P2 identity")
        if self.kind == "text_character" and self.source_address_id is None:
            raise ValueError("RAWDICT character locator must retain its parent SourceAddress")
        if self.glyph_geometry is not None and (
            self.kind != "text_character"
            or self.glyph_geometry.source_address_id != self.source_address_id
            or self.glyph_geometry.nested_path != self.locator.nested_path
        ):
            raise ValueError("glyph geometry must remain bound to its exact RAWDICT character locator")
        if self.kind in {"text_character", "text_trace_character", "drawing_context", "drawing_component", "bboxlog_event"}:
            if not self.locator.nested_path:
                raise ValueError("nested observation must retain its exact collection position")
        if self.kind in {"text_trace_character", "bboxlog_event"}:
            if self.locator.p2_identity_key[0] != "facet":
                raise ValueError("facet observation must retain its P2 facet-collection identity")
        return self


class PageSpatialMap(BaseModel):
    """Deterministic, page-scoped view over immutable P1/P2 source observations."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    archive_id: str = Field(min_length=64, max_length=64)
    source_index_sha256: str = Field(min_length=64, max_length=64)
    capture_profile_id: str = Field(min_length=1)
    capture_profile_version: str = Field(min_length=1)
    pymupdf_version: str | None = None
    mupdf_version: str | None = None
    page_number: int = Field(ge=1)
    page_status: Literal["captured", "failed", "unavailable"]
    page_geometry: PageGeometry | None = None
    page_frame: PageFrameEvidence | None = None
    facet_coverage: tuple[FacetCoverage, ...] = ()
    observations: tuple[SpatialObservation, ...] = ()
    derived_geometry_status: Literal["complete", "partial"] = "complete"
    enumeration_reports: tuple[NotationEnumerationReport, ...] = ()

    @model_validator(mode="after")
    def validate_observations(self) -> PageSpatialMap:
        observation_ids = [item.observation_id for item in self.observations]
        if len(observation_ids) != len(set(observation_ids)):
            raise ValueError("page spatial map contains duplicate derived observation IDs")
        if any(item.page_number != self.page_number for item in self.observations):
            raise ValueError("page spatial map contains an observation from another page")
        if any(item.page_number != self.page_number for item in self.facet_coverage):
            raise ValueError("page spatial map contains facet coverage from another page")
        if self.page_status == "captured" and self.page_geometry is None:
            raise ValueError("captured page spatial map requires its archived page geometry")
        incomplete_reports = [item for item in self.enumeration_reports if not item.complete]
        if (self.derived_geometry_status == "partial") != bool(incomplete_reports):
            raise ValueError("derived geometry status must reflect its explicit enumeration frontier")
        if len({item.report_id for item in self.enumeration_reports}) != len(self.enumeration_reports):
            raise ValueError("page spatial map enumeration reports must be unique")
        if any(
            item.scope_identity != (
                self.archive_id, self.source_index_sha256, str(self.page_number)
            )
            for item in self.enumeration_reports
        ):
            raise ValueError("page spatial map enumeration report scope differs from map")
        if (self.pymupdf_version is None) != (self.mupdf_version is None):
            raise ValueError("spatial map capture runtime must retain both PyMuPDF and MuPDF versions")
        if any(
            item.glyph_geometry is not None
            and item.glyph_geometry.status == "available"
            and (
                item.glyph_geometry.pymupdf_version != self.pymupdf_version
                or item.glyph_geometry.mupdf_version != self.mupdf_version
            )
            for item in self.observations
        ):
            raise ValueError("available glyph geometry runtime differs from archived capture runtime")
        return self


def _make_enumeration_report(
    *,
    spatial_map: PageSpatialMap,
    attempted: int,
    emitted_ids: list[str],
    last_key: tuple[str, ...] | None,
    next_key: tuple[str, ...] | None,
    limit_name: str,
    limit_value: int,
    complete: bool,
    reason_code: str | None,
) -> NotationEnumerationReport:
    payload: dict[str, object] = {
        "producer_id": "notation_observation_correspondence",
        "scope_identity": (
            spatial_map.archive_id, spatial_map.source_index_sha256,
            str(spatial_map.page_number),
        ),
        "rule_version": "1.0",
        "limit_name": limit_name,
        "limit_value": limit_value,
        "attempted_count": attempted,
        "emitted_count": len(emitted_ids),
        "emitted_candidate_ids": tuple(emitted_ids),
        "last_examined_candidate_key": last_key,
        "next_unprocessed_candidate_key": next_key,
        "complete": complete,
        "reason_code": reason_code,
    }
    return NotationEnumerationReport(
        report_id=_evidence_digest(payload),
        **payload,
    )


def correlate_glyph_observations(
    spatial_map: PageSpatialMap,
    *,
    max_candidate_edges: int = 100_000,
    max_geometry_comparisons: int = 1_000_000,
) -> tuple[
    tuple[ObservationCorrespondence, ...],
    tuple[str, ...],
    tuple[str, ...],
    NotationEnumerationReport,
]:
    """Enumerate every exact RAWDICT/trace correspondence without choosing a matching.

    RAWDICT remains lexical authority. Trace observations are supporting evidence;
    neither source identity is merged or rewritten.
    """
    if max_candidate_edges < 1 or max_geometry_comparisons < 1:
        raise ValueError("correspondence budgets must be positive")

    raw = sorted(
        (item for item in spatial_map.observations if item.kind == "text_character"),
        key=lambda item: (item.source_address_id or "", item.source_order, item.observation_id),
    )
    trace = sorted(
        (item for item in spatial_map.observations if item.kind == "text_trace_character"),
        key=lambda item: (
            item.locator.p2_identity_key,
            item.locator.nested_path,
            item.observation_id,
        ),
    )

    def raw_font(item: SpatialObservation) -> str | None:
        value = item.attributes.get("rawdict_font_name")
        return value if isinstance(value, str) and value else None

    def trace_font(item: SpatialObservation) -> str | None:
        value = item.attributes.get("font")
        return value if isinstance(value, str) and value else None

    def trace_span_key(item: SpatialObservation) -> tuple[object, ...]:
        path = item.locator.nested_path
        return (*item.locator.p2_identity_key, path[0] if path else None)

    def raw_span_key(item: SpatialObservation) -> tuple[str | None, tuple[int, ...]]:
        return item.source_address_id, item.source_order[:3]

    def exact_common(raw_items: Sequence[SpatialObservation],
                     trace_items: Sequence[SpatialObservation]) -> bool:
        if not raw_items or not trace_items:
            return False
        first_raw, first_trace = raw_items[0], trace_items[0]
        return (
            raw_font(first_raw) is not None
            and raw_font(first_raw) == trace_font(first_trace)
            and first_raw.origin is not None
            and first_raw.origin == first_trace.origin
            and first_raw.coordinate_space is not None
            and first_raw.coordinate_space == first_trace.coordinate_space
            and all(raw_font(item) == raw_font(first_raw) for item in raw_items)
            and all(trace_font(item) == trace_font(first_trace) for item in trace_items)
            and all(item.coordinate_space == first_raw.coordinate_space for item in raw_items)
            and all(item.coordinate_space == first_raw.coordinate_space for item in trace_items)
        )

    def bounds_union(items: Sequence[SpatialObservation]) -> tuple[float, float, float, float] | None:
        if not items or any(item.bounds is None for item in items):
            return None
        bounds = [item.bounds for item in items if item.bounds is not None]
        return (
            min(item[0] for item in bounds), min(item[1] for item in bounds),
            max(item[2] for item in bounds), max(item[3] for item in bounds),
        )

    alternatives: list[ObservationCorrespondenceAlternative] = []
    attempted = 0
    last_key: tuple[str, ...] | None = None
    next_key: tuple[str, ...] | None = None
    limit_name = "max_geometry_comparisons"
    limit_value = max_geometry_comparisons

    def add_alternative(
        raw_items: Sequence[SpatialObservation],
        trace_items: Sequence[SpatialObservation],
        *,
        bounds_required: bool,
    ) -> None:
        nonlocal attempted, last_key, next_key, limit_name, limit_value
        key = tuple(sorted(
            [item.observation_id for item in raw_items]
            + [item.observation_id for item in trace_items]
        ))
        if attempted >= max_geometry_comparisons:
            next_key = key
            report = _make_enumeration_report(
                spatial_map=spatial_map, attempted=attempted,
                emitted_ids=[item.alternative_id for item in alternatives],
                last_key=last_key, next_key=next_key,
                limit_name="max_geometry_comparisons",
                limit_value=max_geometry_comparisons, complete=False,
                reason_code="comparison_budget_exhausted",
            )
            raise NotationEnumerationLimitError(report)
        attempted += 1
        last_key = key
        if not exact_common(raw_items, trace_items):
            return
        raw_text = "".join(item.text or "" for item in raw_items)
        trace_text = "".join(item.text or "" for item in trace_items)
        if not raw_text or raw_text != trace_text:
            return
        raw_bounds = bounds_union(raw_items)
        trace_bounds = bounds_union(trace_items)
        if bounds_required and (
            raw_bounds is None or trace_bounds is None or raw_bounds != trace_bounds
        ):
            return
        if len(raw_items) == 1 and len(trace_items) == 1:
            pass
        elif raw_bounds is None or trace_bounds is None or raw_bounds != trace_bounds:
            return
        basis: list[str] = [
            "exact_font_name", "exact_origin", "exact_text_sequence",
            "same_coordinate_space",
        ]
        if raw_bounds is not None and raw_bounds == trace_bounds:
            basis.append("exact_bounds_union")
        raw_ids = tuple(sorted(item.observation_id for item in raw_items))
        trace_ids = tuple(sorted(item.observation_id for item in trace_items))
        payload = {
            "rawdict_observation_ids": list(raw_ids),
            "trace_observation_ids": list(trace_ids),
            "match_basis": basis,
            "rule_version": "1.0",
        }
        if len(alternatives) >= max_candidate_edges:
            next_key = key
            report = _make_enumeration_report(
                spatial_map=spatial_map, attempted=attempted,
                emitted_ids=[item.alternative_id for item in alternatives],
                last_key=last_key, next_key=next_key,
                limit_name="max_candidate_edges", limit_value=max_candidate_edges,
                complete=False, reason_code="candidate_edge_budget_exhausted",
            )
            raise NotationEnumerationLimitError(report)
        alternative = ObservationCorrespondenceAlternative(
            alternative_id=_evidence_digest(payload),
            rawdict_observation_ids=raw_ids,
            trace_observation_ids=trace_ids,
            match_basis=tuple(basis),  # type: ignore[arg-type]
        )
        alternatives.append(alternative)

    # Exact one-to-one candidates.
    for raw_item in raw:
        for trace_item in trace:
            add_alternative((raw_item,), (trace_item,), bounds_required=False)

    # Exact RAWDICT ligature -> contiguous trace run within one trace span.
    traces_by_span: dict[tuple[object, ...], list[SpatialObservation]] = {}
    for item in trace:
        traces_by_span.setdefault(trace_span_key(item), []).append(item)
    for raw_item in raw:
        target = raw_item.text or ""
        if len(target) <= 1:
            continue
        for members in traces_by_span.values():
            members = sorted(members, key=lambda item: item.source_order)
            for start in range(len(members)):
                run: list[SpatialObservation] = []
                text_value = ""
                for candidate in members[start:]:
                    if run and (
                        candidate.source_order[1] != run[-1].source_order[1] + 1
                    ):
                        break
                    run.append(candidate)
                    text_value += candidate.text or ""
                    if len(run) > 1:
                        add_alternative((raw_item,), tuple(run), bounds_required=True)
                    if len(text_value) >= len(target):
                        break

    # Exact contiguous RAWDICT run -> one trace glyph, confined to one source span.
    raw_by_span: dict[tuple[str | None, tuple[int, ...]], list[SpatialObservation]] = {}
    for item in raw:
        raw_by_span.setdefault(raw_span_key(item), []).append(item)
    for trace_item in trace:
        target = trace_item.text or ""
        if len(target) <= 1:
            continue
        for members in raw_by_span.values():
            members = sorted(members, key=lambda item: item.source_order)
            for start in range(len(members)):
                run = []
                text_value = ""
                for candidate in members[start:]:
                    if run and candidate.source_order[-1] != run[-1].source_order[-1] + 1:
                        break
                    run.append(candidate)
                    text_value += candidate.text or ""
                    if len(run) > 1:
                        add_alternative(tuple(run), (trace_item,), bounds_required=True)
                    if len(text_value) >= len(target):
                        break

    # Connected components of alternatives sharing any endpoint.
    alternatives.sort(key=lambda item: item.alternative_id)
    components: list[list[ObservationCorrespondenceAlternative]] = []
    remaining = set(range(len(alternatives)))
    endpoint_sets = [
        set(item.rawdict_observation_ids) | set(item.trace_observation_ids)
        for item in alternatives
    ]
    while remaining:
        seed = min(remaining)
        remaining.remove(seed)
        component_indices = {seed}
        frontier = [seed]
        while frontier:
            current = frontier.pop()
            linked = sorted(
                index for index in remaining
                if endpoint_sets[current] & endpoint_sets[index]
            )
            for index in linked:
                remaining.remove(index)
                component_indices.add(index)
                frontier.append(index)
        components.append([alternatives[index] for index in sorted(
            component_indices, key=lambda index: alternatives[index].alternative_id
        )])

    correspondences: list[ObservationCorrespondence] = []
    matched_raw: set[str] = set()
    matched_trace: set[str] = set()
    for component in components:
        if len(alternatives) + len(correspondences) >= max_candidate_edges:
            report = _make_enumeration_report(
                spatial_map=spatial_map, attempted=attempted,
                emitted_ids=(
                    [item.alternative_id for item in alternatives]
                    + [item.correspondence_id for item in correspondences]
                ),
                last_key=last_key,
                next_key=tuple(sorted({
                    value for item in component
                    for value in (*item.rawdict_observation_ids, *item.trace_observation_ids)
                })),
                limit_name="max_candidate_edges", limit_value=max_candidate_edges,
                complete=False, reason_code="component_budget_exhausted",
            )
            raise NotationEnumerationLimitError(report)
        raw_ids = tuple(sorted({
            value for item in component for value in item.rawdict_observation_ids
        }))
        trace_ids = tuple(sorted({
            value for item in component for value in item.trace_observation_ids
        }))
        matched_raw.update(raw_ids)
        matched_trace.update(trace_ids)
        payload = {
            "archive_id": spatial_map.archive_id,
            "source_index_sha256": spatial_map.source_index_sha256,
            "page_number": spatial_map.page_number,
            "rawdict_observation_ids": list(raw_ids),
            "trace_observation_ids": list(trace_ids),
            "alternatives": [item.model_dump(mode="json") for item in component],
            "cardinality": (
                "one_to_one" if len(raw_ids) == 1 and len(trace_ids) == 1
                else "one_to_many" if len(raw_ids) == 1
                else "many_to_one" if len(trace_ids) == 1
                else "many_to_many"
            ),
            "disposition": "unique_exact_candidate" if len(component) == 1 else "ambiguous",
            "reason_codes": () if len(component) == 1 else ("competing_exact_alternatives",),
            "rule_version": "1.0",
        }
        correspondences.append(ObservationCorrespondence(
            correspondence_id=_evidence_digest(payload),
            archive_id=spatial_map.archive_id,
            source_index_sha256=spatial_map.source_index_sha256,
            page_number=spatial_map.page_number,
            rawdict_observation_ids=raw_ids,
            trace_observation_ids=trace_ids,
            alternatives=tuple(component),
            cardinality=payload["cardinality"],  # type: ignore[arg-type]
            disposition=payload["disposition"],  # type: ignore[arg-type]
            reason_codes=payload["reason_codes"],  # type: ignore[arg-type]
        ))

    report = _make_enumeration_report(
        spatial_map=spatial_map, attempted=attempted,
        emitted_ids=(
            [item.alternative_id for item in alternatives]
            + [item.correspondence_id for item in correspondences]
        ),
        last_key=last_key, next_key=None,
        limit_name="max_geometry_comparisons", limit_value=max_geometry_comparisons,
        complete=True, reason_code=None,
    )
    raw_ids = {item.observation_id for item in raw}
    trace_ids = {item.observation_id for item in trace}
    return (
        tuple(sorted(correspondences, key=lambda item: item.correspondence_id)),
        tuple(sorted(raw_ids - matched_raw)),
        tuple(sorted(trace_ids - matched_trace)),
        report,
    )


def _stable_observation_id(
    archive_id: str,
    identity_key: tuple[str, ...],
    location: EvidenceLocation,
    nested_path: tuple[str | int, ...],
) -> str:
    payload = json.dumps(
        {
            "archive_id": archive_id,
            "p2_identity_key": identity_key,
            "evidence_location": location.model_dump(mode="json"),
            "nested_path": nested_path,
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _finite_number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    result = float(value)
    return result if math.isfinite(result) else None


def _bounds(value: object) -> tuple[float, float, float, float] | None:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)) or len(value) != 4:
        return None
    x0 = _finite_number(value[0])
    y0 = _finite_number(value[1])
    x1 = _finite_number(value[2])
    y1 = _finite_number(value[3])
    if x0 is None or y0 is None or x1 is None or y1 is None:
        return None
    if x1 < x0 or y1 < y0:
        return None
    return (x0, y0, x1, y1)


def _origin(value: object) -> tuple[float, float] | None:
    if hasattr(value, "x") and hasattr(value, "y"):
        raw_x, raw_y = value.x, value.y
    elif isinstance(value, Sequence) and not isinstance(value, (str, bytes)) and len(value) == 2:
        raw_x, raw_y = value[0], value[1]
    else:
        return None
    x = _finite_number(raw_x)
    y = _finite_number(raw_y)
    if x is None or y is None:
        return None
    return (x, y)


def _provider_quad_points(value: object) -> list[list[float]] | None:
    """Normalize one provider quadrilateral in its authoritative ul/ur/ll/lr order."""
    if all(hasattr(value, name) for name in ("ul", "ur", "ll", "lr")):
        raw_points = [getattr(value, name) for name in ("ul", "ur", "ll", "lr")]
    elif isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        if len(value) != 4:
            return None
        raw_points = list(value)
    else:
        return None

    points = [_origin(point) for point in raw_points]
    if len(points) != 4 or any(point is None for point in points):
        return None
    return [[point[0], point[1]] for point in points if point is not None]


def _drawing_component_points(component: object) -> list[list[float]] | None:
    """Expose provider-native line/curve/quadrilateral points in the captured frame."""
    if not isinstance(component, Sequence) or isinstance(component, (str, bytes)):
        return None
    if not component or not isinstance(component[0], str):
        return None
    if component[0] == "l":
        raw_points = component[1:3]
    elif component[0] == "c":
        raw_points = component[1:5]
    elif component[0] == "qu":
        return _provider_quad_points(component[1]) if len(component) == 2 else None
    else:
        return None
    points = [_origin(point) for point in raw_points]
    if len(points) != len(raw_points) or any(point is None for point in points):
        return None
    return [[point[0], point[1]] for point in points if point is not None]


def _drawing_component_bounds(
    component: object,
) -> tuple[float, float, float, float] | None:
    """Return captured primitive bounds without assigning a drawing semantic role.

    PyMuPDF drawing items use line endpoints, cubic-curve control points,
    rectangles, or quadrilaterals. Cubic curves use the conservative control-point
    envelope (not a tight curve bound). Unsupported/malformed shapes remain
    present through their archive locator but have no derived bounds.
    """
    if not isinstance(component, Sequence) or isinstance(component, (str, bytes)):
        return None
    if len(component) < 2 or not isinstance(component[0], str):
        return None

    kind = component[0]
    if kind == "re":
        return _bounds(component[1])

    if kind == "l":
        raw_points = component[1:3]
    elif kind == "c":
        raw_points = component[1:5]
    elif kind == "qu":
        if len(component) != 2:
            return None
        normalized = _provider_quad_points(component[1])
        if normalized is None:
            return None
        resolved = [(point[0], point[1]) for point in normalized]
    else:
        return None

    if kind != "qu":
        points = [_origin(point) for point in raw_points]
        if not points or any(point is None for point in points):
            return None
        resolved = [point for point in points if point is not None]
    return (
        min(point[0] for point in resolved),
        min(point[1] for point in resolved),
        max(point[0] for point in resolved),
        max(point[1] for point in resolved),
    )


def _identity_location(entry: SourceObservationEntry) -> EvidenceLocation:
    matches = [item for item in entry.evidence_locations if item.role == "identity"]
    if len(matches) != 1:
        raise ValueError(f"P2 entry {entry.identity_key} must have one identity location")
    return matches[0]


def _typed_record(
    resolved: Mapping[tuple[str, ...], tuple[Any, ...]],
    entry: SourceObservationEntry,
) -> Mapping[str, Any]:
    values = resolved.get(entry.identity_key)
    if values is None:
        raise ValueError(f"P2 resolver omitted {entry.identity_key}")
    records = [
        item for item in values
        if isinstance(item, Mapping) and isinstance(item.get("source_address"), Mapping)
    ]
    if len(records) != 1:
        raise ValueError(f"P2 entry {entry.identity_key} did not resolve to one typed record")
    return records[0]


def _observation(
    *,
    archive_id: str,
    page_number: int,
    entry: SourceObservationEntry,
    location: EvidenceLocation,
    nested_path: tuple[str | int, ...] = (),
    kind: SpatialObservationKind,
    source_address_id: str | None = None,
    source_order: tuple[int, ...] = (),
    text: str | None = None,
    unicode_codepoint: int | None = None,
    glyph_id: int | None = None,
    origin: tuple[float, float] | None = None,
    bounds: tuple[float, float, float, float] | None = None,
    coordinate_space: str | None = None,
    attributes: dict[str, Any] | None = None,
    glyph_geometry: GlyphGeometryEvidence | None = None,
) -> SpatialObservation:
    return SpatialObservation(
        observation_id=_stable_observation_id(
            archive_id, entry.identity_key, location, nested_path
        ),
        page_number=page_number,
        kind=kind,
        locator=NotationObservationLocator(
            p2_identity_key=entry.identity_key,
            evidence_location=location,
            nested_path=nested_path,
        ),
        source_address_id=source_address_id,
        source_order=source_order,
        text=text,
        unicode_codepoint=unicode_codepoint,
        glyph_id=glyph_id,
        origin=origin,
        bounds=bounds,
        coordinate_space=coordinate_space,
        attributes=attributes or {},
        glyph_geometry=glyph_geometry,
    )


def _page_envelope(archive: CaptureArchive, page_number: int) -> Mapping[str, Any] | None:
    for envelope in archive.evidence.page_observations:
        outcome = envelope.get("page_outcome")
        if isinstance(outcome, Mapping) and outcome.get("page_index") == page_number - 1:
            return envelope
    return None


def _page_geometry(archive: CaptureArchive, page_number: int) -> PageGeometry | None:
    pages = archive.evidence.mapper_input.get("pages", [])
    if not isinstance(pages, list):
        raise ValueError("sealed mapper_input.pages must be a list")
    matches = [
        item for item in pages
        if isinstance(item, Mapping) and item.get("page_number") == page_number
    ]
    if len(matches) > 1:
        raise ValueError(f"archive contains duplicate mapper pages for page {page_number}")
    if not matches:
        return None
    raw_geometry = matches[0].get("geometry")
    if not isinstance(raw_geometry, Mapping):
        raise ValueError(f"captured page {page_number} has no typed page geometry")
    return PageGeometry.model_validate(raw_geometry)


def _page_frame(
    archive: CaptureArchive, page_number: int
) -> PageFrameEvidence | None:
    envelope = _page_envelope(archive, page_number)
    if envelope is None:
        return None
    raw_geometry = envelope.get("geometry")
    if not isinstance(raw_geometry, Mapping):
        return None
    rotation = raw_geometry.get("rotation_degrees")
    return PageFrameEvidence(
        page_rect_displayed=_bounds(raw_geometry.get("page_rect_displayed")),
        page_rect_coordinate_space=(
            raw_geometry.get("page_rect_coordinate_space")
            if isinstance(raw_geometry.get("page_rect_coordinate_space"), str)
            else None
        ),
        media_box_pdf=_bounds(raw_geometry.get("media_box_pdf")),
        media_box_coordinate_space=(
            raw_geometry.get("media_box_coordinate_space")
            if isinstance(raw_geometry.get("media_box_coordinate_space"), str)
            else None
        ),
        crop_box_pdf=_bounds(raw_geometry.get("crop_box_pdf")),
        crop_box_coordinate_space=(
            raw_geometry.get("crop_box_coordinate_space")
            if isinstance(raw_geometry.get("crop_box_coordinate_space"), str)
            else None
        ),
        rotation_degrees=rotation if type(rotation) is int else None,
        text_coordinate_space=(
            raw_geometry.get("text_coordinate_space")
            if isinstance(raw_geometry.get("text_coordinate_space"), str)
            else None
        ),
    )


def _facet_values(
    resolved: Mapping[tuple[str, ...], tuple[Any, ...]],
    entry: SourceObservationEntry,
) -> list[Any]:
    values = resolved.get(entry.identity_key)
    if values is None or len(values) != 1 or not isinstance(values[0], list):
        raise ValueError(f"P2 facet {entry.identity_key} did not resolve to one collection")
    return values[0]


def build_page_spatial_map(
    archive: CaptureArchive,
    source_index: SourceObservationIndex,
    page_number: int,
    *,
    max_glyph_quad_derivations: int = 50_000,
) -> PageSpatialMap:
    """Build a neutral view over existing P1/P2 observations for one physical page.

    This function never opens a PDF and never creates source-observation identities.
    Character/path/trace members retain the parent P2 identity plus a nested locator.
    """
    if max_glyph_quad_derivations < 1:
        raise ValueError("max_glyph_quad_derivations must be positive")
    if page_number < 1 or page_number > archive.manifest.expected_page_count:
        raise ValueError("page_number is outside the admitted physical page range")
    if source_index.archive_id != archive.archive_id:
        raise ValueError("P2 source index belongs to another capture archive")

    reconcile_source_observation_index(archive, source_index)
    page_outcomes = [
        item for item in archive.manifest.page_outcomes
        if item.page_index == page_number - 1
    ]
    if len(page_outcomes) != 1:
        raise ValueError(f"archive must contain one outcome for page {page_number}")
    page_status = page_outcomes[0].status
    resolved = SourceObservationResolver().resolve_entries(archive, source_index)
    envelope = _page_envelope(archive, page_number)
    geometry = _page_geometry(archive, page_number)
    text_coordinate_space: str | None = None
    if envelope is not None:
        raw_geometry = envelope.get("geometry")
        if isinstance(raw_geometry, Mapping):
            candidate = raw_geometry.get("text_coordinate_space")
            if isinstance(candidate, str):
                text_coordinate_space = candidate

    # Resolve the exact archived line direction before visiting spans. This avoids
    # relying on source-index iteration order (a span need not follow its block).
    line_directions: dict[tuple[int, int], tuple[float, float]] = {}
    for block_entry in source_index.entries:
        address = block_entry.source_address
        if (
            block_entry.scope_kind != "page"
            or block_entry.page_number != page_number
            or block_entry.reference_kind != "source_address"
            or address is None
            or address.element_type != "text_block"
            or len(address.native_position) < 1
        ):
            continue
        block_record = _typed_record(resolved, block_entry)
        line_geometry = block_record.get("line_geometry", [])
        if not isinstance(line_geometry, list):
            continue
        block_index = address.native_position[0]
        for line in line_geometry:
            if not isinstance(line, Mapping):
                continue
            line_index = line.get("line_index")
            direction = _origin(line.get("direction"))
            if type(line_index) is int and direction is not None:
                line_directions[(block_index, line_index)] = direction

    archived_runtime = archive.manifest.runtime
    runtime_reason: str | None = None
    current_runtime = None
    try:
        from learning_platform.pipeline.v1.capture.pymupdf.profile import pymupdf_runtime
        current_runtime = pymupdf_runtime()
    except Exception:
        runtime_reason = "runtime_unavailable"
    if current_runtime is not None and (
        current_runtime.pymupdf_version != archived_runtime.pymupdf_version
        or current_runtime.mupdf_version != archived_runtime.mupdf_version
    ):
        runtime_reason = "runtime_mismatch"

    glyph_quad_attempts = 0
    glyph_quad_emitted_ids: list[str] = []
    glyph_quad_last_key: tuple[str, ...] | None = None
    glyph_quad_next_key: tuple[str, ...] | None = None
    glyph_quad_budget_exhausted = False
    observations: list[SpatialObservation] = []
    for entry in source_index.entries:
        if entry.scope_kind != "page" or entry.page_number != page_number:
            continue

        if entry.reference_kind == "source_address":
            address = entry.source_address
            if address is None:
                raise ValueError("P2 source-address entry has no SourceAddress")
            source_id = address.stable_id
            position = address.native_position
            record = _typed_record(resolved, entry)
            identity_location = _identity_location(entry)

            if address.element_type in {"text_block", "text_span"}:
                bounds = _bounds(record.get("bounds"))
                coordinate_space_value = record.get("coordinate_space")
                coordinate_space = (
                    coordinate_space_value if isinstance(coordinate_space_value, str) else None
                )
                if address.element_type == "text_block":
                    line_geometry = record.get("line_geometry", [])
                    observations.append(_observation(
                        archive_id=archive.archive_id,
                        page_number=page_number,
                        entry=entry,
                        location=identity_location,
                        kind="text_block",
                        source_address_id=source_id,
                        source_order=position,
                        bounds=bounds,
                        coordinate_space=coordinate_space,
                        attributes={
                            "native_block_type": record.get("native_block_type"),
                            "line_geometry": line_geometry if isinstance(line_geometry, list) else [],
                        },
                    ))
                else:
                    raw_text = record.get("text")
                    observations.append(_observation(
                        archive_id=archive.archive_id,
                        page_number=page_number,
                        entry=entry,
                        location=identity_location,
                        kind="text_span",
                        source_address_id=source_id,
                        source_order=position,
                        text=raw_text if isinstance(raw_text, str) else None,
                        bounds=bounds,
                        coordinate_space=coordinate_space,
                        attributes={
                            "style": record.get("style", {}),
                        },
                    ))
                    supporting = [
                        item for item in entry.evidence_locations
                        if item.role == "supporting" and "text_rawdict" in item.path
                    ]
                    if len(supporting) > 1:
                        raise ValueError(f"text span {source_id} has multiple RAWDICT source locations")
                    if supporting:
                        raw_spans = [
                            item for item in resolved[entry.identity_key]
                            if isinstance(item, Mapping) and isinstance(item.get("chars"), list)
                        ]
                        if len(raw_spans) != 1:
                            raise ValueError(
                                f"text span {source_id} RAWDICT support did not resolve exactly once"
                            )
                        chars = raw_spans[0]["chars"]
                        for char_index, raw_char in enumerate(chars):
                            if not isinstance(raw_char, Mapping):
                                raise ValueError(
                                    f"text span {source_id} contains a malformed RAWDICT character"
                                )
                            character = raw_char.get("c")
                            style = record.get("style", {})
                            style_font = (
                                style.get("font") if isinstance(style, Mapping) else None
                            )
                            rawdict_font_name = (
                                style_font if isinstance(style_font, str) else None
                            )
                            glyph_geometry: GlyphGeometryEvidence
                            line_direction = (
                                line_directions.get((position[0], position[1]))
                                if len(position) >= 2 else None
                            )
                            if runtime_reason is not None:
                                glyph_geometry = GlyphGeometryEvidence(
                                    status="unavailable",
                                    source_address_id=source_id,
                                    nested_path=("chars", char_index),
                                    reason=runtime_reason,
                                )
                            elif line_direction is None:
                                glyph_geometry = GlyphGeometryEvidence(
                                    status="unavailable",
                                    source_address_id=source_id,
                                    nested_path=("chars", char_index),
                                    reason="missing_line_direction",
                                )
                            elif glyph_quad_attempts >= max_glyph_quad_derivations:
                                glyph_quad_budget_exhausted = True
                                if glyph_quad_next_key is None:
                                    glyph_quad_next_key = (_stable_observation_id(
                                        archive.archive_id, entry.identity_key, supporting[0],
                                        ("chars", char_index),
                                    ),)
                                glyph_geometry = GlyphGeometryEvidence(
                                    status="not_attempted_budget",
                                    source_address_id=source_id,
                                    nested_path=("chars", char_index),
                                    pymupdf_version=archived_runtime.pymupdf_version,
                                    mupdf_version=archived_runtime.mupdf_version,
                                    reason="glyph_quad_derivation_budget_exhausted",
                                )
                            else:
                                glyph_quad_attempts += 1
                                glyph_quad_last_key = (
                                    _stable_observation_id(
                                        archive.archive_id, entry.identity_key, supporting[0],
                                        ("chars", char_index),
                                    ),
                                )
                                try:
                                    import pymupdf
                                    quad = pymupdf.recover_char_quad(
                                        tuple(line_direction), raw_spans[0], raw_char
                                    )
                                    corners = _provider_quad_points(quad)
                                    if corners is None:
                                        raise ValueError("provider returned malformed or non-finite quad")
                                    ul, ur, ll, lr = corners
                                    ux, uy = ur[0] - ul[0], ur[1] - ul[1]
                                    vx, vy = ll[0] - ul[0], ll[1] - ul[1]
                                    determinant = ux * vy - uy * vx
                                    expected_lr = (ur[0] + ll[0] - ul[0], ur[1] + ll[1] - ul[1])
                                    residual = math.hypot(
                                        lr[0] - expected_lr[0], lr[1] - expected_lr[1]
                                    )
                                    magnitude = max(
                                        1.0, *(abs(value) for point in corners for value in point),
                                        math.hypot(ux, uy), math.hypot(vx, vy),
                                    )
                                    gamma_64 = (64 * math.ulp(1.0)) / (1 - 64 * math.ulp(1.0))
                                    residual_bound = gamma_64 * magnitude
                                    if not math.isfinite(determinant) or determinant == 0.0:
                                        raise ArithmeticError("degenerate_provider_quad")
                                    if not math.isfinite(residual) or residual > residual_bound:
                                        raise ArithmeticError("non_affine_provider_quad")
                                    glyph_geometry = GlyphGeometryEvidence(
                                        status="available",
                                        basis_kind="provider_quad_basis",
                                        corners_ul_ur_ll_lr=tuple(
                                            (point[0], point[1]) for point in corners
                                        ),
                                        coordinate_space=coordinate_space,
                                        source_address_id=source_id,
                                        nested_path=("chars", char_index),
                                        pymupdf_version=archived_runtime.pymupdf_version,
                                        mupdf_version=archived_runtime.mupdf_version,
                                    )
                                    glyph_quad_emitted_ids.append(glyph_quad_last_key[0])
                                except ArithmeticError as exc:
                                    glyph_geometry = GlyphGeometryEvidence(
                                        status="invalid",
                                        source_address_id=source_id,
                                        nested_path=("chars", char_index),
                                        pymupdf_version=archived_runtime.pymupdf_version,
                                        mupdf_version=archived_runtime.mupdf_version,
                                        reason=str(exc),
                                    )
                                except Exception:
                                    glyph_geometry = GlyphGeometryEvidence(
                                        status="unavailable",
                                        source_address_id=source_id,
                                        nested_path=("chars", char_index),
                                        pymupdf_version=archived_runtime.pymupdf_version,
                                        mupdf_version=archived_runtime.mupdf_version,
                                        reason="provider_recovery_failed",
                                    )
                            observations.append(_observation(
                                archive_id=archive.archive_id,
                                page_number=page_number,
                                entry=entry,
                                location=supporting[0],
                                nested_path=("chars", char_index),
                                kind="text_character",
                                source_address_id=source_id,
                                source_order=(*position, char_index),
                                text=character if isinstance(character, str) else None,
                                origin=_origin(raw_char.get("origin")),
                                bounds=_bounds(raw_char.get("bbox")),
                                coordinate_space=coordinate_space,
                                attributes={
                                    "rawdict_font_name": rawdict_font_name,
                                },
                                glyph_geometry=glyph_geometry,
                            ))
                continue

            if address.element_type in {"drawing", "image_occurrence", "image_resource"}:
                bounds_record = record.get("bounds")
                drawing_bounds: tuple[float, float, float, float] | None = None
                drawing_coordinate_space: str | None = None
                if isinstance(bounds_record, Mapping):
                    parsed_bounds = SpatialBounds.model_validate(bounds_record)
                    drawing_bounds = (
                        parsed_bounds.x0, parsed_bounds.y0,
                        parsed_bounds.x1, parsed_bounds.y1,
                    )
                    drawing_coordinate_space = parsed_bounds.coordinate_space
                kind: SpatialObservationKind
                if address.element_type == "drawing":
                    kind = "drawing"
                elif address.element_type == "image_occurrence":
                    kind = "image_occurrence"
                else:
                    kind = "image_resource"
                payload = record.get("payload")
                payload_mapping = payload if isinstance(payload, Mapping) else {}
                record_type = payload_mapping.get("type")
                is_drawing_context = (
                    address.element_type == "drawing"
                    and record_type in ("clip", "group")
                )
                if address.element_type == "drawing":
                    attributes = {
                        key: payload_mapping[key]
                        for key in (
                            "type", "seqno", "level", "layer", "closePath",
                            "fill", "fill_opacity", "color", "width",
                            "stroke_opacity", "lineCap", "lineJoin", "dashes",
                            "even_odd", "scissor", "rect", "isolated", "knockout",
                            "blendmode", "opacity",
                        )
                        if key in payload_mapping
                    }
                    raw_items = payload_mapping.get("items")
                    if isinstance(raw_items, list):
                        attributes["component_count"] = len(raw_items)
                    if is_drawing_context:
                        kind = "drawing_context"
                else:
                    attributes = {
                        key: payload_mapping[key]
                        for key in (
                            "block_index", "asset_sha256", "width", "height",
                            "transform", "xref", "resource",
                        )
                        if key in payload_mapping
                    }
                observations.append(_observation(
                    archive_id=archive.archive_id,
                    page_number=page_number,
                    entry=entry,
                    location=identity_location,
                    nested_path=("payload",) if is_drawing_context else (),
                    kind=kind,
                    source_address_id=source_id,
                    source_order=position,
                    bounds=drawing_bounds,
                    coordinate_space=drawing_coordinate_space,
                    attributes=attributes,
                ))
                if (
                    address.element_type == "drawing"
                    and not is_drawing_context
                    and isinstance(payload_mapping.get("items"), list)
                ):
                    for component_index, component in enumerate(payload_mapping["items"]):
                        component_kind = (
                            component[0]
                            if isinstance(component, (list, tuple)) and component
                            and isinstance(component[0], str)
                            else None
                        )
                        component_points = _drawing_component_points(component)
                        component_bounds = _drawing_component_bounds(component)
                        observations.append(_observation(
                            archive_id=archive.archive_id,
                            page_number=page_number,
                            entry=entry,
                            location=identity_location,
                            nested_path=("payload", "items", component_index),
                            kind="drawing_component",
                            source_address_id=source_id,
                            source_order=(*position, component_index),
                            bounds=component_bounds,
                            coordinate_space=(
                                drawing_coordinate_space if component_bounds is not None else None
                            ),
                            attributes={
                                "provider_component_kind": component_kind,
                                **(
                                    {"provider_component_points": component_points}
                                    if component_points is not None else {}
                                ),
                                "bounds_basis": (
                                    "control_point_envelope"
                                    if component_kind == "c"
                                    else "provider_primitive_geometry"
                                ) if component_bounds is not None else "unavailable",
                            },
                        ))
            continue

        if entry.reference_kind != "facet_collection" or entry.facet_name not in {
            "texttrace", "bboxlog",
        }:
            continue

        collection = _facet_values(resolved, entry)
        location = _identity_location(entry)
        if entry.facet_name == "texttrace":
            for trace_index, trace in enumerate(collection):
                if not isinstance(trace, Mapping):
                    raise ValueError("P1 texttrace collection contains a non-mapping record")
                chars = trace.get("chars", [])
                if not isinstance(chars, (list, tuple)):
                    raise ValueError("P1 texttrace character collection is malformed")
                trace_attributes = {
                    key: trace[key]
                    for key in (
                        "font", "size", "flags", "wmode", "dir", "bidi_lvl",
                        "seqno", "type", "opacity",
                    )
                    if key in trace
                }
                for char_index, raw_char in enumerate(chars):
                    if not isinstance(raw_char, (list, tuple)) or len(raw_char) < 4:
                        raise ValueError("P1 texttrace character record is malformed")
                    raw_codepoint = raw_char[0]
                    codepoint = (
                        raw_codepoint
                        if type(raw_codepoint) is int and 0 <= raw_codepoint <= 0x10FFFF
                        else None
                    )
                    raw_glyph_id = raw_char[1]
                    glyph_id = (
                        raw_glyph_id
                        if type(raw_glyph_id) is int and raw_glyph_id >= 0
                        else None
                    )
                    character = (
                        chr(codepoint)
                        if codepoint is not None
                        and 0 <= codepoint <= 0x10FFFF
                        and not 0xD800 <= codepoint <= 0xDFFF
                        else None
                    )
                    observations.append(_observation(
                        archive_id=archive.archive_id,
                        page_number=page_number,
                        entry=entry,
                        location=location,
                        nested_path=(trace_index, "chars", char_index),
                        kind="text_trace_character",
                        source_order=(trace_index, char_index),
                        text=character,
                        unicode_codepoint=codepoint,
                        glyph_id=glyph_id,
                        origin=_origin(raw_char[2]),
                        bounds=_bounds(raw_char[3]),
                        coordinate_space=text_coordinate_space,
                        attributes=trace_attributes,
                    ))
        else:
            for event_index, event in enumerate(collection):
                event_type: str | None = None
                event_bounds: tuple[float, float, float, float] | None = None
                event_attributes: dict[str, Any] = {"paint_sequence": event_index}
                if isinstance(event, (list, tuple)):
                    if event and isinstance(event[0], str):
                        event_type = event[0]
                    if len(event) > 1:
                        event_bounds = _bounds(event[1])
                    if len(event) > 2:
                        event_attributes["layer"] = event[2]
                event_attributes["event_type"] = event_type
                observations.append(_observation(
                    archive_id=archive.archive_id,
                    page_number=page_number,
                    entry=entry,
                    location=location,
                    nested_path=(event_index,),
                    kind="bboxlog_event",
                    source_order=(event_index,),
                    bounds=event_bounds,
                    attributes=event_attributes,
                ))

    glyph_report_payload: dict[str, object] = {
        "producer_id": "glyph_geometry_derivation",
        "scope_identity": (
            archive.archive_id, source_index.index_sha256, str(page_number),
        ),
        "rule_version": "1.0",
        "limit_name": "max_glyph_quad_derivations",
        "limit_value": max_glyph_quad_derivations,
        "attempted_count": glyph_quad_attempts,
        "emitted_count": len(glyph_quad_emitted_ids),
        "emitted_candidate_ids": tuple(glyph_quad_emitted_ids),
        "last_examined_candidate_key": glyph_quad_last_key,
        "next_unprocessed_candidate_key": glyph_quad_next_key,
        "complete": not glyph_quad_budget_exhausted,
        "reason_code": (
            "glyph_quad_derivation_budget_exhausted"
            if glyph_quad_budget_exhausted else None
        ),
    }
    glyph_report = NotationEnumerationReport(
        report_id=_evidence_digest(glyph_report_payload),
        **glyph_report_payload,
    )
    return PageSpatialMap(
        archive_id=archive.archive_id,
        source_index_sha256=source_index.index_sha256,
        capture_profile_id=archive.manifest.profile.profile_id,
        capture_profile_version=archive.manifest.profile.profile_version,
        pymupdf_version=archive.manifest.runtime.pymupdf_version,
        mupdf_version=archive.manifest.runtime.mupdf_version,
        page_number=page_number,
        page_status=page_status,
        page_geometry=geometry,
        page_frame=_page_frame(archive, page_number),
        facet_coverage=tuple(
            item for item in source_index.coverage
            if item.scope_kind == "page" and item.page_number == page_number
        ),
        observations=tuple(observations),
        derived_geometry_status=(
            "partial" if glyph_quad_budget_exhausted else "complete"
        ),
        enumeration_reports=(glyph_report,),
    )
