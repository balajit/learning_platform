"""Bounded deterministic notation structure rules over typed V1 candidates."""
from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from learning_platform.pipeline.v1.specialists.notation_candidates import (
    NotationCandidateSet,
    NotationToken,
)
from learning_platform.pipeline.v1.specialists.notation_evidence import (
    PageSpatialMap,
    SpatialObservation,
)
from learning_platform.pipeline.v1.specialists.notation_relationships import (
    NotationOwnerReference,
    NotationRelationshipCandidate,
    NotationRelationshipGraph,
    require_global_resolution_scope,
    notation_owner_key,
)


RESOLVER_PRODUCER = "notation_resolver"
RESOLVER_RULE_VERSION = "1.1"

StructureKind = Literal["fraction", "script_attachment"]
DecisionKind = Literal["fraction", "script_attachment", "unsupported_pattern"]
DecisionDisposition = Literal[
    "accepted", "rejected", "ambiguous", "unresolved", "unsupported"
]


class NotationRelationDecision(BaseModel):
    """One auditable candidate-edge decision; never conflated with its evidence."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    decision_id: str = Field(min_length=64, max_length=64)
    structure_kind: DecisionKind
    disposition: DecisionDisposition
    owner_path: tuple[NotationOwnerReference, ...] = Field(min_length=1)
    source_observation_ids: tuple[str, ...] = ()
    source_token_ids: tuple[str, ...] = ()
    evidence_observation_ids: tuple[str, ...] = ()
    evidence_token_ids: tuple[str, ...] = ()
    rule_id: str = Field(min_length=1)
    rule_version: str = RESOLVER_RULE_VERSION
    reason: str = Field(min_length=1)
    position: Literal["raised", "lowered"] | None = None
    candidate_edge_ids: tuple[str, ...] = ()
    notation_candidate_ids: tuple[str, ...] = ()
    grammar_production_ids: tuple[str, ...] = ()
    measurements: dict[str, float] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_decision(self) -> NotationRelationDecision:
        if self.disposition == "accepted" and not (
            self.source_observation_ids or self.source_token_ids
        ):
            raise ValueError("accepted notation decisions require source components")
        if self.structure_kind != "script_attachment" and self.position is not None:
            raise ValueError("only script attachment decisions may carry a position")
        if self.structure_kind == "unsupported_pattern" and self.disposition not in {
            "unsupported", "unresolved"
        }:
            raise ValueError("unsupported-pattern decisions must remain unsupported or unresolved")
        if self.structure_kind != "unsupported_pattern" and self.disposition == "unsupported":
            raise ValueError("structural notation decisions cannot use the unsupported disposition")
        if len(set(self.candidate_edge_ids)) != len(self.candidate_edge_ids):
            raise ValueError("notation decision candidate-edge references must be unique")
        if any(len(item) != 64 for item in self.candidate_edge_ids):
            raise ValueError("notation decision candidate-edge references must be SHA-256 identities")
        if len(set(self.notation_candidate_ids)) != len(self.notation_candidate_ids):
            raise ValueError("notation decision notation-candidate references must be unique")
        if any(len(item) != 64 for item in self.notation_candidate_ids):
            raise ValueError("notation decision notation-candidate references must be SHA-256 identities")
        if len(set(self.grammar_production_ids)) != len(self.grammar_production_ids):
            raise ValueError("notation decision grammar-production references must be unique")
        if self.structure_kind in {"fraction", "script_attachment"} and self.disposition == "accepted" and (
            not self.notation_candidate_ids or not self.grammar_production_ids
        ):
            raise ValueError("accepted structural decisions require SD-05 candidate and grammar evidence")
        if not all(math.isfinite(value) for value in self.measurements.values()):
            raise ValueError("notation decision measurements must be finite")
        return self


class ResolvedNotationStructure(BaseModel):
    """A selected, source-addressed local structure, not a CanonicalDocument node."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    structure_id: str = Field(min_length=64, max_length=64)
    structure_kind: StructureKind
    owner_path: tuple[NotationOwnerReference, ...] = Field(min_length=1)
    component_observation_ids: tuple[str, ...] = Field(min_length=1)
    component_token_ids: tuple[str, ...] = ()
    numerator_token_ids: tuple[str, ...] = ()
    denominator_token_ids: tuple[str, ...] = ()
    base_token_id: str | None = None
    script_token_id: str | None = None
    position: Literal["raised", "lowered"] | None = None
    rule_id: str = Field(min_length=1)
    rule_version: str = RESOLVER_RULE_VERSION
    notation_candidate_id: str | None = None
    grammar_production_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_structure(self) -> ResolvedNotationStructure:
        if self.structure_kind == "fraction":
            if (
                len(self.numerator_token_ids) != 1
                or len(self.denominator_token_ids) != 1
                or self.base_token_id is not None
                or self.script_token_id is not None
                or self.position is not None
                or self.notation_candidate_id is None
                or not self.grammar_production_ids
            ):
                raise ValueError("fraction structures require operands and SD-05 grammar-backed candidate evidence")
        elif (
            self.base_token_id is None
            or self.script_token_id is None
            or self.position is None
            or self.numerator_token_ids
            or self.denominator_token_ids
            or self.notation_candidate_id is None
            or not self.grammar_production_ids
        ):
            raise ValueError("script structures require base, script, geometric position and SD-05 grammar evidence")
        return self


class NotationResolutionResult(BaseModel):
    """Deterministic selected structures plus all rejected and unresolved decisions."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    resolution_id: str = Field(min_length=64, max_length=64)
    archive_id: str = Field(min_length=64, max_length=64)
    source_index_sha256: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    relationship_graph_id: str = Field(min_length=64, max_length=64)
    candidate_set_id: str = Field(min_length=64, max_length=64)
    structures: tuple[ResolvedNotationStructure, ...] = ()
    decisions: tuple[NotationRelationDecision, ...] = ()
    producer: str = RESOLVER_PRODUCER
    rule_version: str = RESOLVER_RULE_VERSION

    @model_validator(mode="after")
    def validate_resolution(self) -> NotationResolutionResult:
        decision_ids = [item.decision_id for item in self.decisions]
        structure_ids = [item.structure_id for item in self.structures]
        if len(decision_ids) != len(set(decision_ids)):
            raise ValueError("notation resolution contains duplicate decision identities")
        if len(structure_ids) != len(set(structure_ids)):
            raise ValueError("notation resolution contains duplicate structure identities")
        accepted_ids = {
            item.decision_id for item in self.decisions
            if item.disposition == "accepted"
        }
        if len(self.structures) > len(accepted_ids):
            raise ValueError("resolved structures exceed accepted decisions")
        return self


def _digest(payload: object) -> str:
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _decision(
    *,
    kind: DecisionKind,
    disposition: DecisionDisposition,
    owner_path: tuple[NotationOwnerReference, ...],
    source_observation_ids: tuple[str, ...] = (),
    source_token_ids: tuple[str, ...] = (),
    evidence_observation_ids: tuple[str, ...] = (),
    evidence_token_ids: tuple[str, ...] = (),
    rule_id: str,
    reason: str,
    position: Literal["raised", "lowered"] | None = None,
    candidate_edge_ids: tuple[str, ...] = (),
    notation_candidate_ids: tuple[str, ...] = (),
    grammar_production_ids: tuple[str, ...] = (),
    measurements: dict[str, float] | None = None,
) -> NotationRelationDecision:
    payload = {
        "kind": kind,
        "disposition": disposition,
        "owner_path": [item.model_dump(mode="json") for item in owner_path],
        "source_observation_ids": source_observation_ids,
        "source_token_ids": source_token_ids,
        "evidence_observation_ids": evidence_observation_ids,
        "evidence_token_ids": evidence_token_ids,
        "rule_id": rule_id,
        "reason": reason,
        "position": position,
        "candidate_edge_ids": candidate_edge_ids,
        "notation_candidate_ids": notation_candidate_ids,
        "grammar_production_ids": grammar_production_ids,
        "measurements": measurements or {},
        "rule_version": RESOLVER_RULE_VERSION,
    }
    return NotationRelationDecision(
        decision_id=_digest(payload),
        structure_kind=kind,
        disposition=disposition,
        owner_path=owner_path,
        source_observation_ids=source_observation_ids,
        source_token_ids=source_token_ids,
        evidence_observation_ids=evidence_observation_ids,
        evidence_token_ids=evidence_token_ids,
        rule_id=rule_id,
        reason=reason,
        position=position,
        candidate_edge_ids=candidate_edge_ids,
        notation_candidate_ids=notation_candidate_ids,
        grammar_production_ids=grammar_production_ids,
        measurements=measurements or {},
    )


def _structure(
    *,
    kind: StructureKind,
    owner_path: tuple[NotationOwnerReference, ...],
    observation_ids: tuple[str, ...],
    token_ids: tuple[str, ...] = (),
    numerator_token_ids: tuple[str, ...] = (),
    denominator_token_ids: tuple[str, ...] = (),
    base_token_id: str | None = None,
    script_token_id: str | None = None,
    position: Literal["raised", "lowered"] | None = None,
    rule_id: str,
    notation_candidate_id: str | None = None,
    grammar_production_ids: tuple[str, ...] = (),
) -> ResolvedNotationStructure:
    payload = {
        "kind": kind,
        "owner_path": [item.model_dump(mode="json") for item in owner_path],
        "observation_ids": observation_ids,
        "token_ids": token_ids,
        "numerator_token_ids": numerator_token_ids,
        "denominator_token_ids": denominator_token_ids,
        "base_token_id": base_token_id,
        "script_token_id": script_token_id,
        "position": position,
        "rule_id": rule_id,
        "rule_version": RESOLVER_RULE_VERSION,
        "notation_candidate_id": notation_candidate_id,
        "grammar_production_ids": grammar_production_ids,
    }
    return ResolvedNotationStructure(
        structure_id=_digest(payload),
        structure_kind=kind,
        owner_path=owner_path,
        component_observation_ids=observation_ids,
        component_token_ids=token_ids,
        numerator_token_ids=numerator_token_ids,
        denominator_token_ids=denominator_token_ids,
        base_token_id=base_token_id,
        script_token_id=script_token_id,
        position=position,
        rule_id=rule_id,
        notation_candidate_id=notation_candidate_id,
        grammar_production_ids=grammar_production_ids,
    )


def _token_geometry(
    token: NotationToken,
    observations: dict[str, SpatialObservation],
) -> tuple[float, float, float, float, str] | None:
    members = [observations[item] for item in token.source_observation_ids if item in observations]
    bounded = [
        item for item in members
        if item.bounds is not None and item.coordinate_space is not None
    ]
    if len(bounded) != len(members) or not bounded:
        return None
    spaces = {item.coordinate_space for item in bounded}
    if len(spaces) != 1:
        return None
    return (
        min(item.bounds[0] for item in bounded if item.bounds is not None),
        min(item.bounds[1] for item in bounded if item.bounds is not None),
        max(item.bounds[2] for item in bounded if item.bounds is not None),
        max(item.bounds[3] for item in bounded if item.bounds is not None),
        next(iter(spaces)),
    )


def _fraction_decisions(
    spatial_map: PageSpatialMap,
    graph: NotationRelationshipGraph,
    candidate_set: NotationCandidateSet,
) -> tuple[list[NotationRelationDecision], list[ResolvedNotationStructure]]:
    observations = {item.observation_id: item for item in spatial_map.observations}
    attribution = {item.observation_id: item for item in graph.owner_attributions}
    tokens = {item.token_id: item for item in candidate_set.tokens}
    token_geometry = {
        token_id: _token_geometry(token, observations)
        for token_id, token in tokens.items()
    }
    decisions: list[NotationRelationDecision] = []
    structures: list[ResolvedNotationStructure] = []
    projection_edges_by_bar: dict[
        str, list[NotationRelationshipCandidate]
    ] = defaultdict(list)
    for edge in graph.candidates:
        source = observations.get(edge.source_observation_id)
        target = observations.get(edge.target_observation_id)
        if (
            edge.relationship_kind == "cross_line_projection_overlap"
            and source is not None
            and target is not None
            and source.kind == "drawing_component"
            and source.attributes.get("provider_component_kind") == "l"
            and target.kind == "text_character"
        ):
            projection_edges_by_bar[source.observation_id].append(edge)

    grammar_candidates = {
        item.candidate_id: item
        for item in candidate_set.candidates
        if item.outcome == "recognized"
        and item.grammar_production_ids
        and item.grammar_evidence_token_ids
    }
    grammar_candidate_ids_by_token: dict[str, set[str]] = defaultdict(set)
    for candidate_id, candidate in grammar_candidates.items():
        for token_id in candidate.grammar_evidence_token_ids:
            grammar_candidate_ids_by_token[token_id].add(candidate_id)

    for bar in spatial_map.observations:
        if (
            bar.kind != "drawing_component"
            or bar.attributes.get("provider_component_kind") != "l"
            or bar.bounds is None
            or bar.coordinate_space is None
        ):
            continue
        owner = attribution.get(bar.observation_id)
        if owner is None or owner.status != "attributed":
            continue
        x0, y0, x1, y1 = bar.bounds
        bar_width = x1 - x0
        if bar_width <= 0 or abs(y1 - y0) > 0.25:
            continue
        bar_y = (y0 + y1) / 2
        owner_key = notation_owner_key(owner.owner_path)
        owner_grammar_candidate_ids = {
            candidate_id
            for candidate_id, candidate in grammar_candidates.items()
            if notation_owner_key(candidate.owner_path) == owner_key
        }
        # Geometry is not a notation seed. Without a grammar-backed SD-05
        # candidate in this owner, retain the neutral graph evidence and stop.
        if not owner_grammar_candidate_ids:
            continue
        above: list[tuple[
            NotationToken, tuple[float, float, float, float, str], float, tuple[str, ...]
        ]] = []
        below: list[tuple[
            NotationToken, tuple[float, float, float, float, str], float, tuple[str, ...]
        ]] = []
        candidate_edges = projection_edges_by_bar.get(bar.observation_id, ())
        candidate_edges_by_observation: dict[str, list[str]] = defaultdict(list)
        for edge in candidate_edges:
            candidate_edges_by_observation[edge.target_observation_id].append(
                edge.candidate_id
            )
        for token in candidate_set.tokens:
            if (
                notation_owner_key(token.owner_path) != owner_key
                or token.text.isspace()
                or not (
                    grammar_candidate_ids_by_token.get(token.token_id, set())
                    & owner_grammar_candidate_ids
                )
            ):
                continue
            geometry = token_geometry.get(token.token_id)
            token_edge_ids = tuple(sorted({
                edge_id
                for observation_id in token.source_observation_ids
                for edge_id in candidate_edges_by_observation.get(observation_id, ())
            }))
            if (
                geometry is None
                or geometry[4] != bar.coordinate_space
                or not token_edge_ids
            ):
                continue
            token_x0, token_y0, token_x1, token_y1, _space = geometry
            token_width = token_x1 - token_x0
            token_height = token_y1 - token_y0
            if token_width <= 0 or token_height <= 0:
                continue
            horizontal_overlap = min(x1, token_x1) - max(x0, token_x0)
            overlap_ratio = horizontal_overlap / min(bar_width, token_width)
            center_x = (token_x0 + token_x1) / 2
            if center_x < x0 or center_x > x1 or overlap_ratio < 0.5:
                continue
            if token_y1 <= bar_y:
                gap = bar_y - token_y1
                if gap <= 2.5 * token_height:
                    above.append((token, geometry, gap, token_edge_ids))
            elif token_y0 >= bar_y:
                gap = token_y0 - bar_y
                if gap <= 2.5 * token_height:
                    below.append((token, geometry, gap, token_edge_ids))

        shared_grammar_candidate_ids = {
            candidate_id
            for numerator, _numerator_geometry, _numerator_gap, _numerator_edges in above
            for denominator, _denominator_geometry, _denominator_gap, _denominator_edges in below
            for candidate_id in (
                grammar_candidate_ids_by_token.get(numerator.token_id, set())
                & grammar_candidate_ids_by_token.get(denominator.token_id, set())
                & owner_grammar_candidate_ids
            )
        }
        # A bar and tokens on opposite sides are not enough. At least one
        # single SD-05 parse candidate must cover both sides of the bar.
        if not shared_grammar_candidate_ids:
            continue

        rule_id = "horizontal-stroke-local-single-owner-centered-operands"
        if len(above) == 1 and len(below) == 1:
            numerator, numerator_geometry, numerator_gap, numerator_edge_ids = above[0]
            denominator, denominator_geometry, denominator_gap, denominator_edge_ids = below[0]
            if len(shared_grammar_candidate_ids) != 1:
                decisions.append(_decision(
                    kind="fraction",
                    disposition="ambiguous",
                    owner_path=owner.owner_path,
                    source_observation_ids=(bar.observation_id,),
                    source_token_ids=(numerator.token_id, denominator.token_id),
                    evidence_observation_ids=(bar.observation_id,),
                    evidence_token_ids=(numerator.token_id, denominator.token_id),
                    rule_id=rule_id,
                    reason="multiple SD-05 grammar candidates cover the same geometric operands",
                    candidate_edge_ids=tuple(sorted((
                        *numerator_edge_ids, *denominator_edge_ids
                    ))),
                    notation_candidate_ids=tuple(sorted(shared_grammar_candidate_ids)),
                    grammar_production_ids=tuple(sorted({
                        production_id
                        for candidate_id in shared_grammar_candidate_ids
                        for production_id in grammar_candidates[candidate_id].grammar_production_ids
                    })),
                    measurements={"bar_width": bar_width},
                ))
                continue
            grammar_candidate_id = next(iter(shared_grammar_candidate_ids))
            grammar_candidate = grammar_candidates[grammar_candidate_id]
            max_operand_height = max(
                numerator_geometry[3] - numerator_geometry[1],
                denominator_geometry[3] - denominator_geometry[1],
            )
            if abs(numerator_gap - denominator_gap) > 1.5 * max_operand_height:
                decisions.append(_decision(
                    kind="fraction",
                    disposition="ambiguous",
                    owner_path=owner.owner_path,
                    source_observation_ids=(bar.observation_id,),
                    source_token_ids=(numerator.token_id, denominator.token_id),
                    evidence_observation_ids=(bar.observation_id,),
                    evidence_token_ids=(numerator.token_id, denominator.token_id),
                    rule_id=rule_id,
                    reason="operand rows are not vertically balanced around the candidate stroke",
                    candidate_edge_ids=tuple(sorted((
                        *numerator_edge_ids, *denominator_edge_ids
                    ))),
                    notation_candidate_ids=(grammar_candidate_id,),
                    grammar_production_ids=grammar_candidate.grammar_production_ids,
                    measurements={
                        "bar_width": bar_width,
                        "numerator_gap": numerator_gap,
                        "denominator_gap": denominator_gap,
                    },
                ))
                continue
            source_observations = (
                bar.observation_id,
                *numerator.source_observation_ids,
                *denominator.source_observation_ids,
            )
            source_tokens = (numerator.token_id, denominator.token_id)
            decisions.append(_decision(
                kind="fraction",
                disposition="accepted",
                owner_path=owner.owner_path,
                source_observation_ids=source_observations,
                source_token_ids=source_tokens,
                evidence_observation_ids=(bar.observation_id,),
                evidence_token_ids=source_tokens,
                rule_id=rule_id,
                reason="one explicitly owned horizontal stroke has exactly one locally aligned token above and below it",
                candidate_edge_ids=tuple(sorted((
                    *numerator_edge_ids, *denominator_edge_ids
                ))),
                notation_candidate_ids=(grammar_candidate_id,),
                grammar_production_ids=grammar_candidate.grammar_production_ids,
                measurements={
                    "bar_width": bar_width,
                    "numerator_gap": numerator_gap,
                    "denominator_gap": denominator_gap,
                    "horizontal_overlap_ratio": min(
                        min(x1, numerator_geometry[2]) - max(x0, numerator_geometry[0]),
                        min(x1, denominator_geometry[2]) - max(x0, denominator_geometry[0]),
                    ) / min(
                        bar_width,
                        numerator_geometry[2] - numerator_geometry[0],
                        denominator_geometry[2] - denominator_geometry[0],
                    ),
                },
            ))
            structures.append(_structure(
                kind="fraction",
                owner_path=owner.owner_path,
                observation_ids=source_observations,
                token_ids=source_tokens,
                numerator_token_ids=(numerator.token_id,),
                denominator_token_ids=(denominator.token_id,),
                rule_id=rule_id,
                notation_candidate_id=grammar_candidate_id,
                grammar_production_ids=grammar_candidate.grammar_production_ids,
            ))
        elif above or below:
            decisions.append(_decision(
                kind="fraction",
                disposition="ambiguous",
                owner_path=owner.owner_path,
                source_observation_ids=(bar.observation_id,),
                source_token_ids=tuple(sorted(
                    {item[0].token_id for item in (*above, *below)}
                )),
                evidence_observation_ids=(bar.observation_id,),
                evidence_token_ids=tuple(sorted(
                    {item[0].token_id for item in (*above, *below)}
                )),
                rule_id=rule_id,
                candidate_edge_ids=tuple(sorted({
                    edge_id for item in (*above, *below) for edge_id in item[3]
                })),
                notation_candidate_ids=tuple(sorted(shared_grammar_candidate_ids)),
                grammar_production_ids=tuple(sorted({
                    production_id
                    for candidate_id in shared_grammar_candidate_ids
                    for production_id in grammar_candidates[candidate_id].grammar_production_ids
                })),
                reason="multiple locally aligned operand assignments remain within SD-05 grammar candidates",
                measurements={"bar_width": bar_width},
            ))
    return decisions, structures


def _script_decisions(
    spatial_map: PageSpatialMap,
    graph: NotationRelationshipGraph,
    candidate_set: NotationCandidateSet,
) -> tuple[list[NotationRelationDecision], list[ResolvedNotationStructure]]:
    observations = {
        item.observation_id: item for item in spatial_map.observations
        if item.kind == "text_character"
    }
    token_by_observation = {
        source_id: token
        for token in candidate_set.tokens
        for source_id in token.source_observation_ids
    }
    owner_by_observation = {
        item.observation_id: item
        for item in graph.owner_attributions
        if item.status == "attributed"
    }
    positions = {
        item.observation_id: item for item in graph.script_positions
    }
    observations_by_token: dict[str, list[SpatialObservation]] = defaultdict(list)
    for token in candidate_set.tokens:
        observations_by_token[token.token_id] = [
            observations[item]
            for item in token.source_observation_ids
            if item in observations
        ]

    script_grammar_candidates = {
        item.candidate_id: item
        for item in candidate_set.candidates
        if item.outcome == "recognized"
        and (
            "sd05.expression.script_attachment.v1" in item.grammar_production_ids
            or "sd05.expression.juxtaposition.v1" in item.grammar_production_ids
        )
    }
    script_candidate_ids_by_token: dict[str, set[str]] = defaultdict(set)
    for candidate_id, candidate in script_grammar_candidates.items():
        for token_id in candidate.grammar_evidence_token_ids:
            script_candidate_ids_by_token[token_id].add(candidate_id)

    provider_predecessor_by_target: dict[
        str, list[NotationRelationshipCandidate]
    ] = defaultdict(list)
    for edge in graph.candidates:
        if edge.relationship_kind == "provider_sequence":
            provider_predecessor_by_target[edge.target_observation_id].append(edge)

    decisions: list[NotationRelationDecision] = []
    structures: list[ResolvedNotationStructure] = []
    processed_tokens: set[str] = set()

    for position in graph.script_positions:
        script_token = token_by_observation.get(position.observation_id)
        if (
            script_token is None
            or script_token.token_id in processed_tokens
            or not script_candidate_ids_by_token.get(script_token.token_id)
        ):
            continue
        processed_tokens.add(script_token.token_id)

        script_members = sorted(
            observations_by_token.get(script_token.token_id, ()),
            key=lambda item: (item.source_order, item.observation_id),
        )
        script_positions = [
            positions.get(item.observation_id) for item in script_members
        ]
        if not script_members:
            continue
        if any(item is None for item in script_positions):
            decisions.append(_decision(
                kind="script_attachment",
                disposition="unresolved",
                owner_path=script_token.owner_path,
                source_observation_ids=tuple(
                    item.observation_id for item in script_members
                ),
                source_token_ids=(script_token.token_id,),
                evidence_observation_ids=tuple(
                    item.observation_id for item in script_members
                ),
                evidence_token_ids=(script_token.token_id,),
                rule_id="same-owner-provider-sequence-predecessor-with-nonbaseline-position",
                reason="script token has incomplete geometric position evidence",
            ))
            continue

        offsets = [
            item.normal_offset_from_line_reference
            for item in script_positions if item is not None
        ]
        if all(value == 0 for value in offsets):
            continue
        if any(value == 0 for value in offsets):
            decisions.append(_decision(
                kind="script_attachment",
                disposition="ambiguous",
                owner_path=script_token.owner_path,
                source_observation_ids=tuple(
                    item.observation_id for item in script_members
                ),
                source_token_ids=(script_token.token_id,),
                evidence_observation_ids=tuple(
                    item.observation_id for item in script_members
                ),
                evidence_token_ids=(script_token.token_id,),
                rule_id="same-owner-provider-sequence-predecessor-with-nonbaseline-position",
                reason="script token characters do not share a consistent non-baseline displacement",
            ))
            continue
        raised = all(value < 0 for value in offsets)
        lowered = all(value > 0 for value in offsets)
        position_label: Literal["raised", "lowered"] | None = (
            "raised" if raised else "lowered" if lowered else None
        )
        first_script = script_members[0]
        script_owner = owner_by_observation.get(first_script.observation_id)
        if (
            position_label is None
            or script_owner is None
            or any(
                item.observation_id not in owner_by_observation
                or notation_owner_key(owner_by_observation[item.observation_id].owner_path)
                != notation_owner_key(script_token.owner_path)
                for item in script_members
            )
        ):
            decisions.append(_decision(
                kind="script_attachment",
                disposition="unresolved",
                owner_path=script_token.owner_path,
                source_observation_ids=tuple(
                    item.observation_id for item in script_members
                ),
                source_token_ids=(script_token.token_id,),
                evidence_observation_ids=tuple(
                    item.observation_id for item in script_members
                ),
                evidence_token_ids=(script_token.token_id,),
                rule_id="same-owner-provider-predecessor-with-consistent-script-position",
                reason="script token members do not share one attributed owner and a consistent raised/lowered displacement",
            ))
            continue

        predecessor_edges = [
            edge for edge in provider_predecessor_by_target.get(
                first_script.observation_id, ()
            )
            if notation_owner_key(edge.owner_path) == notation_owner_key(script_token.owner_path)
        ]
        rule_id = "same-owner-provider-sequence-predecessor-with-nonbaseline-position"
        if len(predecessor_edges) != 1:
            decisions.append(_decision(
                kind="script_attachment",
                disposition="ambiguous" if len(predecessor_edges) > 1 else "unresolved",
                owner_path=script_token.owner_path,
                source_observation_ids=tuple(
                    item.observation_id for item in script_members
                ),
                source_token_ids=(script_token.token_id,),
                evidence_observation_ids=tuple(
                    item.observation_id for item in script_members
                ),
                evidence_token_ids=(script_token.token_id,),
                rule_id=rule_id,
                reason=(
                    "multiple immediately preceding source characters remain in the same owner line"
                    if len(predecessor_edges) > 1
                    else "no immediately preceding source character is available in the same owner line"
                ),
                position=position_label,
            ))
            continue

        predecessor = predecessor_edges[0]
        base = observations.get(predecessor.source_observation_id)
        base_token = (
            token_by_observation.get(base.observation_id)
            if base is not None else None
        )
        if (
            base is None
            or base_token is None
            or base_token.token_id == script_token.token_id
            or notation_owner_key(base_token.owner_path) != notation_owner_key(script_token.owner_path)
        ):
            decisions.append(_decision(
                kind="script_attachment",
                disposition="unresolved",
                owner_path=script_token.owner_path,
                source_observation_ids=(
                    *((base.observation_id,) if base is not None else ()),
                    *(item.observation_id for item in script_members),
                ),
                source_token_ids=(script_token.token_id,),
                evidence_observation_ids=(
                    *((base.observation_id,) if base is not None else ()),
                    *(item.observation_id for item in script_members),
                ),
                evidence_token_ids=(script_token.token_id,),
                rule_id=rule_id,
                reason="the provider-sequence predecessor has no distinct token in the same canonical owner",
                position=position_label,
                candidate_edge_ids=(predecessor.candidate_id,),
            ))
            continue

        script_observation_ids = tuple(
            item.observation_id for item in script_members
        )
        shared_script_candidate_ids = (
            script_candidate_ids_by_token.get(base_token.token_id, set())
            & script_candidate_ids_by_token.get(script_token.token_id, set())
        )
        if len(shared_script_candidate_ids) != 1:
            continue
        script_candidate_id = next(iter(shared_script_candidate_ids))
        script_candidate = script_grammar_candidates[script_candidate_id]
        source_observations = (base.observation_id, *script_observation_ids)
        source_tokens = (base_token.token_id, script_token.token_id)
        decisions.append(_decision(
            kind="script_attachment",
            disposition="accepted",
            owner_path=script_token.owner_path,
            source_observation_ids=source_observations,
            source_token_ids=source_tokens,
            evidence_observation_ids=source_observations,
            evidence_token_ids=source_tokens,
            rule_id=rule_id,
            reason="one same-owner provider-sequence predecessor and consistent non-baseline geometry support attachment; exponent/subscript semantics remain unassigned",
            position=position_label,
            candidate_edge_ids=(predecessor.candidate_id,),
            notation_candidate_ids=(script_candidate_id,),
            grammar_production_ids=script_candidate.grammar_production_ids,
        ))
        structures.append(_structure(
            kind="script_attachment",
            owner_path=script_token.owner_path,
            observation_ids=source_observations,
            token_ids=source_tokens,
            base_token_id=base_token.token_id,
            script_token_id=script_token.token_id,
            position=position_label,
            rule_id=rule_id,
            notation_candidate_id=script_candidate_id,
            grammar_production_ids=script_candidate.grammar_production_ids,
        ))
    return decisions, structures


def _resolve_fraction_component_exclusivity(
    decisions: list[NotationRelationDecision],
    structures: list[ResolvedNotationStructure],
) -> tuple[list[NotationRelationDecision], list[ResolvedNotationStructure]]:
    """Abstain when separate fraction bars claim the same operand token."""
    structures_by_token: dict[str, list[str]] = defaultdict(list)
    for structure in structures:
        if structure.structure_kind != "fraction":
            continue
        for token_id in structure.component_token_ids:
            structures_by_token[token_id].append(structure.structure_id)
    conflicting_structure_ids = {
        structure_id
        for structure_ids in structures_by_token.values()
        if len(structure_ids) > 1
        for structure_id in structure_ids
    }
    if not conflicting_structure_ids:
        return decisions, structures

    conflicting_tokens = {
        token_id
        for token_id, structure_ids in structures_by_token.items()
        if len(structure_ids) > 1
    }
    revised: list[NotationRelationDecision] = []
    for decision in decisions:
        if (
            decision.structure_kind == "fraction"
            and decision.disposition == "accepted"
            and conflicting_tokens.intersection(decision.source_token_ids)
        ):
            revised.append(_decision(
                kind="fraction",
                disposition="ambiguous",
                owner_path=decision.owner_path,
                source_observation_ids=decision.source_observation_ids,
                source_token_ids=decision.source_token_ids,
                evidence_observation_ids=decision.evidence_observation_ids,
                evidence_token_ids=decision.evidence_token_ids,
                rule_id="global-fraction-component-exclusivity",
                reason="multiple candidate strokes claim at least one identical operand token; neither fraction is selected",
                candidate_edge_ids=decision.candidate_edge_ids,
                measurements=decision.measurements,
            ))
        else:
            revised.append(decision)
    return revised, [
        item for item in structures
        if item.structure_id not in conflicting_structure_ids
    ]


def _validate_resolution_inputs(
    spatial_map: PageSpatialMap,
    relationship_graph: NotationRelationshipGraph,
    candidate_set: NotationCandidateSet,
) -> None:
    """Verify that every token and candidate is a faithful view of archived observations."""
    observations = {
        item.observation_id: item for item in spatial_map.observations
    }
    if len(observations) != len(spatial_map.observations):
        raise ValueError("notation spatial map contains duplicate observation identities")

    attributions = {
        item.observation_id: item for item in relationship_graph.owner_attributions
    }
    if (
        len(attributions) != len(relationship_graph.owner_attributions)
        or set(attributions) != set(observations)
    ):
        raise ValueError("notation owner attributions do not exactly cover the spatial observation inventory")

    candidate_payload = {
        "archive_id": spatial_map.archive_id,
        "source_index_sha256": spatial_map.source_index_sha256,
        "relationship_graph_id": relationship_graph.graph_id,
        "page_number": spatial_map.page_number,
        "tokens": [item.model_dump(mode="json") for item in candidate_set.tokens],
        "candidates": [item.model_dump(mode="json") for item in candidate_set.candidates],
        "unconsumed_observation_ids": list(candidate_set.unconsumed_observation_ids),
        "rule_version": candidate_set.rule_version,
    }
    if _digest(candidate_payload) != candidate_set.candidate_set_id:
        raise ValueError("notation candidate-set identity does not match its contents")

    text_observation_ids = {
        item.observation_id for item in spatial_map.observations
        if item.kind == "text_character"
    }
    consumed_observation_ids: set[str] = set()
    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}
    if len(tokens_by_id) != len(candidate_set.tokens):
        raise ValueError("notation candidate set contains duplicate token identities")

    for token in candidate_set.tokens:
        members = [
            observations.get(item) for item in token.source_observation_ids
        ]
        if any(item is None for item in members):
            raise ValueError("notation token references an unknown source observation")
        resolved_members = [item for item in members if item is not None]
        if any(item.kind != "text_character" for item in resolved_members):
            raise ValueError("notation tokens may contain only RAWDICT text-character observations")
        if consumed_observation_ids.intersection(token.source_observation_ids):
            raise ValueError("a source text character is consumed by more than one notation token")
        consumed_observation_ids.update(token.source_observation_ids)

        ordered_members = sorted(
            resolved_members,
            key=lambda item: (item.source_order, item.observation_id),
        )
        if (
            token.text != "".join(item.text or "" for item in ordered_members)
            or token.source_order_start != ordered_members[0].source_order
            or token.source_order_end != ordered_members[-1].source_order
            or any(
                item.source_order[:-1] != ordered_members[0].source_order[:-1]
                for item in ordered_members
            )
        ):
            raise ValueError("notation token text or boundaries differ from its source observations")

        expected_addresses = tuple(dict.fromkeys(
            item.source_address_id for item in ordered_members
            if item.source_address_id is not None
        ))
        if token.source_address_ids != expected_addresses:
            raise ValueError("notation token source-address references differ from its source observations")
        for observation in ordered_members:
            attribution = attributions[observation.observation_id]
            if (
                attribution.status != "attributed"
                or attribution.owner_path != token.owner_path
                or attribution.source_address_id != observation.source_address_id
            ):
                raise ValueError("notation token crosses or contradicts its canonical owner attribution")

    if set(candidate_set.unconsumed_observation_ids) != (
        text_observation_ids - consumed_observation_ids
    ):
        raise ValueError("notation candidate source accounting does not reconcile all text characters")

    for candidate in candidate_set.candidates:
        referenced_tokens = [
            tokens_by_id[item] for item in candidate.token_ids
        ]
        if any(item.owner_path != candidate.owner_path for item in referenced_tokens):
            raise ValueError("notation candidate crosses canonical owner boundaries")
        expected_observations = tuple(
            source_id
            for token in referenced_tokens
            for source_id in token.source_observation_ids
        )
        if candidate.source_observation_ids != expected_observations:
            raise ValueError("notation candidate source observations differ from its token sequence")

    for edge in relationship_graph.candidates:
        source = observations.get(edge.source_observation_id)
        target = observations.get(edge.target_observation_id)
        if source is None or target is None:
            raise ValueError("notation relationship edge references an unknown source observation")
        source_owner = attributions[source.observation_id]
        target_owner = attributions[target.observation_id]
        if (
            source_owner.status != "attributed"
            or target_owner.status != "attributed"
            or source_owner.owner_path != edge.owner_path
            or target_owner.owner_path != edge.owner_path
        ):
            raise ValueError("notation relationship edge crosses or contradicts canonical owner attribution")


def resolve_notation_candidates(
    spatial_map: PageSpatialMap,
    relationship_graph: NotationRelationshipGraph,
    candidate_set: NotationCandidateSet,
) -> NotationResolutionResult:
    """Resolve only exact fraction and immediate script-attachment rules.

    Candidate graph edges remain untouched. Accepted structures, rejected strokes,
    and unresolved alternatives are returned as separate records. The function
    never crosses an existing owner boundary or assigns exponent/subscript meaning.
    """
    if not relationship_graph.verify_identity():
        raise ValueError("notation relationship graph identity does not match its contents")
    if (
        relationship_graph.archive_id != spatial_map.archive_id
        or relationship_graph.source_index_sha256 != spatial_map.source_index_sha256
        or relationship_graph.page_number != spatial_map.page_number
        or candidate_set.archive_id != spatial_map.archive_id
        or candidate_set.source_index_sha256 != spatial_map.source_index_sha256
        or candidate_set.page_number != spatial_map.page_number
        or candidate_set.relationship_graph_id != relationship_graph.graph_id
    ):
        raise ValueError("notation resolver inputs do not describe the same archived page and graph")

    require_global_resolution_scope(relationship_graph)
    _validate_resolution_inputs(spatial_map, relationship_graph, candidate_set)
    fraction_decisions, fraction_structures = _fraction_decisions(
        spatial_map, relationship_graph, candidate_set
    )
    fraction_decisions, fraction_structures = _resolve_fraction_component_exclusivity(
        fraction_decisions, fraction_structures
    )
    script_decisions, script_structures = _script_decisions(
        spatial_map, relationship_graph, candidate_set
    )
    structural_decisions = [*fraction_decisions, *script_decisions]
    covered_token_ids = {
        token_id
        for decision in structural_decisions
        for token_id in (*decision.source_token_ids, *decision.evidence_token_ids)
    }
    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}
    unsupported_decisions: list[NotationRelationDecision] = []
    for candidate in candidate_set.candidates:
        if candidate.outcome != "pattern_only":
            continue
        uncovered_token_ids = tuple(
            item for item in candidate.token_ids
            if item not in covered_token_ids
        )
        if not uncovered_token_ids:
            continue
        uncovered_tokens = [
            tokens_by_id[item] for item in uncovered_token_ids
        ]
        uncovered_observation_ids = tuple(
            source_id
            for token in uncovered_tokens
            for source_id in token.source_observation_ids
        )
        has_unresolved_script = any(
            alternative.kind == "script_character_candidate"
            for token in uncovered_tokens
            for alternative in token.alternatives
        )
        unsupported_decisions.append(_decision(
            kind="unsupported_pattern",
            disposition="unresolved" if has_unresolved_script else "unsupported",
            owner_path=candidate.owner_path,
            source_observation_ids=uncovered_observation_ids,
            source_token_ids=uncovered_token_ids,
            evidence_observation_ids=uncovered_observation_ids,
            evidence_token_ids=uncovered_token_ids,
            rule_id="bounded-fraction-and-script-structure-profile",
            reason=(
                "script-like source tokens remain without qualified attachment evidence"
                if has_unresolved_script
                else "source tokens are preserved but are outside the enabled fraction and script structural rules"
            ),
        ))
    decisions = tuple(sorted(
        (*structural_decisions, *unsupported_decisions),
        key=lambda item: item.decision_id,
    ))
    graph_candidate_ids = {
        item.candidate_id for item in relationship_graph.candidates
    }
    if any(
        not set(item.candidate_edge_ids).issubset(graph_candidate_ids)
        for item in decisions
    ):
        raise ValueError("notation decision references a candidate edge outside its relationship graph")
    structures = tuple(sorted(
        (*fraction_structures, *script_structures),
        key=lambda item: item.structure_id,
    ))
    payload = {
        "archive_id": spatial_map.archive_id,
        "source_index_sha256": spatial_map.source_index_sha256,
        "page_number": spatial_map.page_number,
        "relationship_graph_id": relationship_graph.graph_id,
        "candidate_set_id": candidate_set.candidate_set_id,
        "structures": [item.model_dump(mode="json") for item in structures],
        "decisions": [item.model_dump(mode="json") for item in decisions],
        "rule_version": RESOLVER_RULE_VERSION,
    }
    return NotationResolutionResult(
        resolution_id=_digest(payload),
        archive_id=spatial_map.archive_id,
        source_index_sha256=spatial_map.source_index_sha256,
        page_number=spatial_map.page_number,
        relationship_graph_id=relationship_graph.graph_id,
        candidate_set_id=candidate_set.candidate_set_id,
        structures=structures,
        decisions=decisions,
    )
