"""Conservative association of vector paint events with archived clip/group scopes.

This specialist consumes only archived PageSpatialMap observations. It does not reopen
PDFs, infer associations from geometry, or evaluate visibility/compositing.
"""
from __future__ import annotations

import hashlib
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from learning_platform.pipeline.v1.specialists.notation_evidence import (
    NotationObservationLocator,
    PageSpatialMap,
    SpatialObservation,
)

PAINT_CONTEXT_ASSOCIATION_RULE_VERSION = "1.0"
PathPaintType = Literal["f", "s"]
PaintEventType = Literal["fill-path", "stroke-path"]


class PaintContextReference(BaseModel):
    """One exact archived clip/group record active for a vector path event."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    observation_id: str = Field(min_length=64, max_length=64)
    context_kind: Literal["clip", "group"]
    hierarchy_level: int = Field(ge=0)
    source_order: tuple[int, ...] = Field(min_length=1)
    locator: NotationObservationLocator

    @model_validator(mode="after")
    def validate_context_locator(self) -> PaintContextReference:
        if (
            not self.locator.p2_identity_key
            or self.locator.p2_identity_key[0] != "source"
            or self.locator.evidence_location.role != "identity"
            or self.locator.nested_path != ("payload",)
        ):
            raise ValueError("context reference must retain its exact drawing payload P2 locator")
        return self


class PaintEventContextAssociation(BaseModel):
    """An exact bboxlog-to-drawing match and its provider-defined active contexts."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    association_id: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    event_observation_id: str = Field(min_length=64, max_length=64)
    event_locator: NotationObservationLocator
    paint_sequence: int = Field(ge=0)
    event_type: PaintEventType
    drawing_observation_id: str = Field(min_length=64, max_length=64)
    drawing_locator: NotationObservationLocator
    drawing_record_type: PathPaintType
    drawing_source_order: tuple[int, ...] = Field(min_length=1)
    drawing_hierarchy_level: int = Field(ge=0)
    contexts: tuple[PaintContextReference, ...] = ()

    @model_validator(mode="after")
    def validate_association(self) -> PaintEventContextAssociation:
        expected_event_identity = ("facet", "page", str(self.page_number), "bboxlog")
        if (
            self.event_locator.p2_identity_key != expected_event_identity
            or self.event_locator.evidence_location.section != "page_observations"
            or self.event_locator.evidence_location.path != f"/{self.page_number - 1}/bboxlog"
            or self.event_locator.evidence_location.role != "identity"
            or self.event_locator.nested_path != (self.paint_sequence,)
        ):
            raise ValueError("paint event must retain its exact page-scoped bboxlog P2 locator")
        if (
            not self.drawing_locator.p2_identity_key
            or self.drawing_locator.p2_identity_key[0] != "source"
            or self.drawing_locator.evidence_location.role != "identity"
            or self.drawing_locator.nested_path
        ):
            raise ValueError("path drawing must retain its exact source-address P2 locator")
        expected_type = "f" if self.event_type == "fill-path" else "s"
        if self.drawing_record_type != expected_type:
            raise ValueError("drawing record type must agree with bboxlog path event type")
        if any(item.hierarchy_level >= self.drawing_hierarchy_level for item in self.contexts):
            raise ValueError("only contexts at strictly lower hierarchy levels may apply")
        ordered = tuple(sorted(
            self.contexts,
            key=lambda item: (item.hierarchy_level, item.source_order),
        ))
        if self.contexts != ordered:
            raise ValueError("active contexts must be ordered from outer to inner hierarchy")
        return self


class UnresolvedPaintContextEvent(BaseModel):
    """A paint event deliberately left without a clip/group association."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    observation_id: str = Field(min_length=64, max_length=64)
    locator: NotationObservationLocator
    paint_sequence: int | None = Field(default=None, ge=0)
    event_type: str | None = None
    reason: Literal[
        "non_vector_paint_event",
        "missing_paint_sequence",
        "ambiguous_paint_sequence",
        "bboxlog_locator_mismatch",
        "no_matching_drawing_record",
        "ambiguous_drawing_record",
        "unsupported_drawing_record_type",
        "drawing_event_type_mismatch",
        "drawing_hierarchy_level_unavailable",
        "drawing_locator_mismatch",
        "context_hierarchy_incomplete",
        "capture_incomplete",
    ]


class PagePaintContextAssociationMap(BaseModel):
    """Page-scoped exact path/context associations and unresolved event ledger."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    archive_id: str = Field(min_length=64, max_length=64)
    source_index_sha256: str = Field(min_length=64, max_length=64)
    capture_profile_id: str = Field(min_length=1)
    capture_profile_version: str = Field(min_length=1)
    page_number: int = Field(ge=1)
    rule_version: str = PAINT_CONTEXT_ASSOCIATION_RULE_VERSION
    status: Literal["associations_emitted", "no_associations", "abstained"]
    associations: tuple[PaintEventContextAssociation, ...] = ()
    unresolved_events: tuple[UnresolvedPaintContextEvent, ...] = ()
    abstention_reasons: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_map(self) -> PagePaintContextAssociationMap:
        ids = [item.association_id for item in self.associations]
        if len(ids) != len(set(ids)):
            raise ValueError("context association map contains duplicate association IDs")
        if any(item.page_number != self.page_number for item in self.associations):
            raise ValueError("context association belongs to another page")
        event_ids = [item.event_observation_id for item in self.associations]
        if len(event_ids) != len(set(event_ids)):
            raise ValueError("a paint event cannot have multiple context associations")
        unresolved_ids = [item.observation_id for item in self.unresolved_events]
        if len(unresolved_ids) != len(set(unresolved_ids)):
            raise ValueError("context association map contains duplicate unresolved events")
        if set(event_ids) & set(unresolved_ids):
            raise ValueError("an event cannot be both associated and unresolved")
        if self.status == "associations_emitted" and not self.associations:
            raise ValueError("association status requires at least one association")
        if self.status == "no_associations" and self.associations:
            raise ValueError("no-associations status cannot contain associations")
        if self.status == "abstained" and self.associations:
            raise ValueError("abstained map cannot contain associations")
        if self.status == "abstained" and not self.abstention_reasons:
            raise ValueError("abstained map requires explicit reasons")
        if self.status != "abstained" and self.abstention_reasons:
            raise ValueError("non-abstained map cannot carry blocking abstention reasons")
        return self


def _int_attribute(observation: SpatialObservation, name: str) -> int | None:
    value = observation.attributes.get(name)
    return value if type(value) is int and value >= 0 else None


def _association_id(
    page_map: PageSpatialMap,
    event: SpatialObservation,
    drawing: SpatialObservation,
    contexts: tuple[PaintContextReference, ...],
) -> str:
    payload = {
        "archive_id": page_map.archive_id,
        "source_index_sha256": page_map.source_index_sha256,
        "page_number": page_map.page_number,
        "rule_version": PAINT_CONTEXT_ASSOCIATION_RULE_VERSION,
        "event_observation_id": event.observation_id,
        "drawing_observation_id": drawing.observation_id,
        "context_observation_ids": [item.observation_id for item in contexts],
    }
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _valid_event_locator(
    event: SpatialObservation, page_number: int, sequence: int
) -> bool:
    return (
        event.locator.p2_identity_key
        == ("facet", "page", str(page_number), "bboxlog")
        and event.locator.evidence_location.section == "page_observations"
        and event.locator.evidence_location.path == f"/{page_number - 1}/bboxlog"
        and event.locator.evidence_location.role == "identity"
        and event.locator.nested_path == (sequence,)
    )


def _valid_drawing_locator(drawing: SpatialObservation) -> bool:
    return (
        drawing.source_address_id is not None
        and drawing.locator.p2_identity_key == ("source", drawing.source_address_id)
        and drawing.locator.evidence_location.role == "identity"
        and not drawing.locator.nested_path
    )


def _valid_context_locator(context: SpatialObservation) -> bool:
    return (
        context.source_address_id is not None
        and context.locator.p2_identity_key == ("source", context.source_address_id)
        and context.locator.evidence_location.role == "identity"
        and context.locator.nested_path == ("payload",)
    )


def _facet_status(page_map: PageSpatialMap, name: str) -> str | None:
    matches = [
        item.status for item in page_map.facet_coverage
        if item.facet_name == name
    ]
    if len(matches) != 1:
        return None
    return matches[0]


def build_page_paint_context_association_map(
    page_map: PageSpatialMap,
) -> PagePaintContextAssociationMap:
    """Associate only exact vector-path seqno matches with active clip/group scopes.

    PyMuPDF's extended-drawing hierarchy is evaluated in source order. A context
    applies only to paths at a strictly greater level. A path at an equal or lower
    level ends preceding contexts at that level or deeper; a same-level context of
    the same kind ends the preceding context of that kind. No geometric fallback
    or nearest-sequence matching is performed.
    """
    def unresolved(
        event: SpatialObservation,
        reason: str,
        sequence: int | None = None,
        event_type: str | None = None,
    ) -> UnresolvedPaintContextEvent:
        return UnresolvedPaintContextEvent(
            observation_id=event.observation_id,
            locator=event.locator,
            paint_sequence=sequence,
            event_type=event_type,
            reason=reason,  # type: ignore[arg-type]
        )

    def result(
        status: Literal["associations_emitted", "no_associations", "abstained"],
        *,
        associations: tuple[PaintEventContextAssociation, ...] = (),
        unresolved_events: tuple[UnresolvedPaintContextEvent, ...] = (),
        reasons: tuple[str, ...] = (),
    ) -> PagePaintContextAssociationMap:
        return PagePaintContextAssociationMap(
            archive_id=page_map.archive_id,
            source_index_sha256=page_map.source_index_sha256,
            capture_profile_id=page_map.capture_profile_id,
            capture_profile_version=page_map.capture_profile_version,
            page_number=page_map.page_number,
            status=status,
            associations=associations,
            unresolved_events=unresolved_events,
            abstention_reasons=reasons,
        )

    events = [item for item in page_map.observations if item.kind == "bboxlog_event"]
    if page_map.page_status != "captured":
        return result(
            "abstained",
            unresolved_events=tuple(
                unresolved(item, "capture_incomplete", _int_attribute(item, "paint_sequence"),
                           item.attributes.get("event_type"))
                for item in events
            ),
            reasons=("page_not_captured",),
        )
    if page_map.capture_profile_version != "6":
        return result(
            "abstained",
            unresolved_events=tuple(
                unresolved(item, "capture_incomplete", _int_attribute(item, "paint_sequence"),
                           item.attributes.get("event_type"))
                for item in events
            ),
            reasons=("capture_profile_v6_required",),
        )
    if not events:
        return result("abstained", reasons=("bboxlog_events_unavailable",))

    drawings_status = _facet_status(page_map, "drawings")
    bboxlog_status = _facet_status(page_map, "bboxlog")
    complete_statuses = {"observed", "checked_absent"}
    if drawings_status not in complete_statuses or bboxlog_status not in complete_statuses:
        return result(
            "abstained",
            unresolved_events=tuple(
                unresolved(item, "capture_incomplete", _int_attribute(item, "paint_sequence"),
                           item.attributes.get("event_type"))
                for item in events
            ),
            reasons=("drawings_or_bboxlog_capture_incomplete",),
        )

    sequence_events: dict[int, SpatialObservation] = {}
    duplicate_sequences: set[int] = set()
    unresolved_items: list[UnresolvedPaintContextEvent] = []
    for event in events:
        sequence = _int_attribute(event, "paint_sequence")
        event_type_value = event.attributes.get("event_type")
        event_type = event_type_value if isinstance(event_type_value, str) else None
        if sequence is None:
            unresolved_items.append(unresolved(event, "missing_paint_sequence", None, event_type))
            continue
        if sequence in duplicate_sequences:
            unresolved_items.append(
                unresolved(event, "ambiguous_paint_sequence", sequence, event_type)
            )
            continue
        if sequence in sequence_events:
            previous = sequence_events.pop(sequence)
            duplicate_sequences.add(sequence)
            unresolved_items = [
                item for item in unresolved_items
                if item.observation_id != previous.observation_id
            ]
            unresolved_items.append(
                unresolved(
                    previous,
                    "ambiguous_paint_sequence",
                    sequence,
                    previous.attributes.get("event_type"),
                )
            )
            unresolved_items.append(
                unresolved(event, "ambiguous_paint_sequence", sequence, event_type)
            )
            continue
        sequence_events[sequence] = event
        if not _valid_event_locator(event, page_map.page_number, sequence):
            unresolved_items.append(unresolved(event, "bboxlog_locator_mismatch", sequence, event_type))
        elif event_type not in {"fill-path", "stroke-path"}:
            unresolved_items.append(unresolved(event, "non_vector_paint_event", sequence, event_type))

    drawing_records = [
        item for item in page_map.observations
        if item.kind in {"drawing", "drawing_context"}
    ]
    ordered_records: list[tuple[int, SpatialObservation]] = []
    seen_positions: set[int] = set()
    for drawing in drawing_records:
        if not drawing.source_order or type(drawing.source_order[0]) is not int:
            return result(
                "abstained",
                unresolved_events=tuple(
                    [*unresolved_items, *(
                        unresolved(event, "context_hierarchy_incomplete",
                                   _int_attribute(event, "paint_sequence"),
                                   event.attributes.get("event_type"))
                        for event in events
                        if event.observation_id not in {item.observation_id for item in unresolved_items}
                    )]
                ),
                reasons=("drawing_source_order_unavailable",),
            )
        position = drawing.source_order[0]
        if position in seen_positions:
            return result(
                "abstained",
                unresolved_events=tuple(
                    unresolved(event, "context_hierarchy_incomplete",
                               _int_attribute(event, "paint_sequence"),
                               event.attributes.get("event_type"))
                    for event in events
                ),
                reasons=("drawing_source_order_ambiguous",),
            )
        seen_positions.add(position)
        ordered_records.append((position, drawing))
    ordered_records.sort(key=lambda item: item[0])

    records_by_sequence: dict[int, list[SpatialObservation]] = {}
    contexts_by_drawing_id: dict[str, tuple[SpatialObservation, ...]] = {}
    active: list[SpatialObservation] = []
    hierarchy_incomplete_from: int | None = None

    for position, drawing in ordered_records:
        record_type = drawing.attributes.get("type")
        level = _int_attribute(drawing, "level")
        if drawing.kind == "drawing_context":
            if record_type not in {"clip", "group"} or level is None:
                hierarchy_incomplete_from = position
                continue
            # A new context at level L supersedes active scopes at L or
            # deeper. Only contexts at strictly lower levels remain enclosing.
            active = [
                item for item in active
                if (_int_attribute(item, "level") or 0) < level
            ]
            active.append(drawing)
            continue

        if level is None:
            hierarchy_incomplete_from = position
        else:
            active = [
                item for item in active
                if (_int_attribute(item, "level") or 0) < level
            ]
            contexts_by_drawing_id[drawing.observation_id] = tuple(sorted(
                active,
                key=lambda item: (
                    _int_attribute(item, "level") or 0,
                    item.source_order,
                ),
            ))
        sequence = _int_attribute(drawing, "seqno")
        if sequence is not None:
            records_by_sequence.setdefault(sequence, []).append(drawing)

    associations: list[PaintEventContextAssociation] = []
    for sequence, event in sorted(sequence_events.items()):
        if any(item.observation_id == event.observation_id for item in unresolved_items):
            continue
        event_type = event.attributes.get("event_type")
        if event_type not in {"fill-path", "stroke-path"}:
            continue
        matching = records_by_sequence.get(sequence, [])
        if not matching:
            unresolved_items.append(
                unresolved(event, "no_matching_drawing_record", sequence, event_type)
            )
            continue
        if len(matching) != 1:
            unresolved_items.append(
                unresolved(event, "ambiguous_drawing_record", sequence, event_type)
            )
            continue
        drawing = matching[0]
        record_type = drawing.attributes.get("type")
        expected_type = "f" if event_type == "fill-path" else "s"
        if record_type not in {"f", "s"}:
            unresolved_items.append(
                unresolved(event, "unsupported_drawing_record_type", sequence, event_type)
            )
            continue
        if record_type != expected_type:
            unresolved_items.append(
                unresolved(event, "drawing_event_type_mismatch", sequence, event_type)
            )
            continue
        if not _valid_drawing_locator(drawing):
            unresolved_items.append(
                unresolved(event, "drawing_locator_mismatch", sequence, event_type)
            )
            continue
        level = _int_attribute(drawing, "level")
        if level is None:
            unresolved_items.append(
                unresolved(event, "drawing_hierarchy_level_unavailable", sequence, event_type)
            )
            continue
        if (
            hierarchy_incomplete_from is not None
            and drawing.source_order[0] >= hierarchy_incomplete_from
        ):
            # An earlier malformed context or drawing level makes this path's
            # active context stack incomplete, even when its seqno match is exact.
            unresolved_items.append(
                unresolved(event, "context_hierarchy_incomplete", sequence, event_type)
            )
            continue
        contexts = contexts_by_drawing_id.get(drawing.observation_id, ())
        if any(not _valid_context_locator(context) for context in contexts):
            unresolved_items.append(
                unresolved(event, "drawing_locator_mismatch", sequence, event_type)
            )
            continue
        refs = tuple(
            PaintContextReference(
                observation_id=context.observation_id,
                context_kind=context.attributes["type"],
                hierarchy_level=_int_attribute(context, "level") or 0,
                source_order=context.source_order,
                locator=context.locator,
            )
            for context in contexts
        )
        associations.append(PaintEventContextAssociation(
            association_id=_association_id(page_map, event, drawing, refs),
            page_number=page_map.page_number,
            event_observation_id=event.observation_id,
            event_locator=event.locator,
            paint_sequence=sequence,
            event_type=event_type,
            drawing_observation_id=drawing.observation_id,
            drawing_locator=drawing.locator,
            drawing_record_type=record_type,
            drawing_source_order=drawing.source_order,
            drawing_hierarchy_level=level,
            contexts=refs,
        ))

    associations.sort(key=lambda item: item.paint_sequence)
    unresolved_items.sort(
        key=lambda item: (
            item.paint_sequence if item.paint_sequence is not None else -1,
            item.observation_id,
        )
    )
    status: Literal["associations_emitted", "no_associations"] = (
        "associations_emitted" if associations else "no_associations"
    )
    return result(
        status,
        associations=tuple(associations),
        unresolved_events=tuple(unresolved_items),
    )
