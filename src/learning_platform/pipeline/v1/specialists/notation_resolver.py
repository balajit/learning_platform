"""Bounded deterministic notation structure rules over typed V1 candidates."""
from __future__ import annotations

import hashlib
import json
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
    NotationRelationshipGraph,
    ScriptPositionEvidence,
    _owner_key,
)


RESOLVER_PRODUCER = "notation_resolver"
RESOLVER_RULE_VERSION = "1.0"

StructureKind = Literal["fraction", "script_attachment"]
DecisionDisposition = Literal["accepted", "rejected", "unresolved"]


class NotationRelationDecision(BaseModel):
    """One auditable candidate-edge decision; never conflated with its evidence."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    decision_id: str = Field(min_length=64, max_length=64)
    structure_kind: StructureKind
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

    @model_validator(mode="after")
    def validate_decision(self) -> NotationRelationDecision:
        if self.disposition == "accepted" and not (
            self.source_observation_ids or self.source_token_ids
        ):
            raise ValueError("accepted notation decisions require source components")
        if self.structure_kind != "script_attachment" and self.position is not None:
            raise ValueError("only script attachment decisions may carry a position")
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

    @model_validator(mode="after")
    def validate_structure(self) -> ResolvedNotationStructure:
        if self.structure_kind == "fraction":
            if (
                len(self.numerator_token_ids) != 1
                or len(self.denominator_token_ids) != 1
                or self.base_token_id is not None
                or self.script_token_id is not None
                or self.position is not None
            ):
                raise ValueError("fraction structures require one numerator and one denominator token")
        elif (
            self.base_token_id is None
            or self.script_token_id is None
            or self.position is None
            or self.numerator_token_ids
            or self.denominator_token_ids
        ):
            raise ValueError("script structures require base, script and geometric position")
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
    kind: StructureKind,
    disposition: DecisionDisposition,
    owner_path: tuple[NotationOwnerReference, ...],
    source_observation_ids: tuple[str, ...] = (),
    source_token_ids: tuple[str, ...] = (),
    evidence_observation_ids: tuple[str, ...] = (),
    evidence_token_ids: tuple[str, ...] = (),
    rule_id: str,
    reason: str,
    position: Literal["raised", "lowered"] | None = None,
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
        if x0 == x1 or y0 != y1:
            continue
        owner_key = _owner_key(owner.owner_path)
        above: list[NotationToken] = []
        below: list[NotationToken] = []
        for token in candidate_set.tokens:
            if _owner_key(token.owner_path) != owner_key or token.text.isspace():
                continue
            geometry = token_geometry.get(token.token_id)
            if geometry is None or geometry[4] != bar.coordinate_space:
                continue
            center_x = (geometry[0] + geometry[2]) / 2
            center_y = (geometry[1] + geometry[3]) / 2
            if not x0 <= center_x <= x1:
                continue
            if center_y < y0:
                above.append(token)
            elif center_y > y1:
                below.append(token)

        rule_id = "horizontal-stroke-single-owner-centered-numerator-denominator"
        if len(above) == 1 and len(below) == 1:
            numerator, denominator = above[0], below[0]
            source_observations = (
                bar.observation_id,
                *numerator.source_observation_ids,
                *denominator.source_observation_ids,
            )
            source_tokens = (numerator.token_id, denominator.token_id)
            decision = _decision(
                kind="fraction",
                disposition="accepted",
                owner_path=owner.owner_path,
                source_observation_ids=source_observations,
                source_token_ids=source_tokens,
                evidence_observation_ids=(bar.observation_id,),
                evidence_token_ids=source_tokens,
                rule_id=rule_id,
                reason="one source line and exactly one owner-scoped token center above and below it",
            )
            decisions.append(decision)
            structures.append(_structure(
                kind="fraction",
                owner_path=owner.owner_path,
                observation_ids=source_observations,
                token_ids=source_tokens,
                numerator_token_ids=(numerator.token_id,),
                denominator_token_ids=(denominator.token_id,),
                rule_id=rule_id,
            ))
        elif above and below:
            decisions.append(_decision(
                kind="fraction",
                disposition="unresolved",
                owner_path=owner.owner_path,
                source_observation_ids=(bar.observation_id,),
                source_token_ids=tuple(sorted(
                    {item.token_id for item in (*above, *below)}
                )),
                evidence_observation_ids=(bar.observation_id,),
                evidence_token_ids=tuple(sorted(
                    {item.token_id for item in (*above, *below)}
                )),
                rule_id=rule_id,
                reason="multiple owner-scoped numerator or denominator token candidates remain",
            ))
        else:
            decisions.append(_decision(
                kind="fraction",
                disposition="rejected",
                owner_path=owner.owner_path,
                source_observation_ids=(bar.observation_id,),
                source_token_ids=tuple(sorted(
                    {item.token_id for item in (*above, *below)}
                )),
                evidence_observation_ids=(bar.observation_id,),
                evidence_token_ids=tuple(sorted(
                    {item.token_id for item in (*above, *below)}
                )),
                rule_id=rule_id,
                reason="horizontal stroke lacks both an aligned numerator and denominator in the same owner",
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
    decisions: list[NotationRelationDecision] = []
    structures: list[ResolvedNotationStructure] = []

    for position in graph.script_positions:
        if position.normal_offset_from_line_reference == 0:
            continue
        script = observations.get(position.observation_id)
        script_token = token_by_observation.get(position.observation_id)
        script_owner = owner_by_observation.get(position.observation_id)
        if (
            script is None or script_token is None or script_owner is None
            or len(script.source_order) < 4
        ):
            continue
        expected_order = (*script.source_order[:-1], script.source_order[-1] - 1)
        bases = [
            item for item in observations.values()
            if item.source_address_id == position.source_address_id
            and item.source_order == expected_order
            and item.observation_id in owner_by_observation
            and _owner_key(owner_by_observation[item.observation_id].owner_path)
            == _owner_key(position.owner_path)
        ]
        position_label: Literal["raised", "lowered"] = (
            "raised" if position.normal_offset_from_line_reference < 0 else "lowered"
        )
        rule_id = "same-span-immediate-provider-predecessor-with-nonbaseline-position"
        if len(bases) != 1:
            decisions.append(_decision(
                kind="script_attachment",
                disposition="unresolved",
                owner_path=position.owner_path,
                source_observation_ids=(position.observation_id,),
                source_token_ids=(script_token.token_id,),
                evidence_observation_ids=(position.observation_id,),
                evidence_token_ids=(script_token.token_id,),
                rule_id=rule_id,
                reason="no unique immediately preceding source character is available as a base",
                position=position_label,
            ))
            continue
        base = bases[0]
        base_token = token_by_observation.get(base.observation_id)
        if base_token is None:
            decisions.append(_decision(
                kind="script_attachment",
                disposition="unresolved",
                owner_path=position.owner_path,
                source_observation_ids=(base.observation_id, position.observation_id),
                source_token_ids=(script_token.token_id,),
                evidence_observation_ids=(base.observation_id, position.observation_id),
                evidence_token_ids=(script_token.token_id,),
                rule_id=rule_id,
                reason="immediate source predecessor has no token representation",
                position=position_label,
            ))
            continue
        source_tokens = tuple(dict.fromkeys((base_token.token_id, script_token.token_id)))
        source_observations = (base.observation_id, position.observation_id)
        decisions.append(_decision(
            kind="script_attachment",
            disposition="accepted",
            owner_path=position.owner_path,
            source_observation_ids=source_observations,
            source_token_ids=source_tokens,
            evidence_observation_ids=source_observations,
            evidence_token_ids=source_tokens,
            rule_id=rule_id,
            reason="one immediate same-span predecessor and a non-baseline geometric position support structural attachment; semantic role remains unassigned",
            position=position_label,
        ))
        structures.append(_structure(
            kind="script_attachment",
            owner_path=position.owner_path,
            observation_ids=source_observations,
            token_ids=source_tokens,
            base_token_id=base_token.token_id,
            script_token_id=script_token.token_id,
            position=position_label,
            rule_id=rule_id,
        ))
    return decisions, structures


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

    fraction_decisions, fraction_structures = _fraction_decisions(
        spatial_map, relationship_graph, candidate_set
    )
    script_decisions, script_structures = _script_decisions(
        spatial_map, relationship_graph, candidate_set
    )
    decisions = tuple(sorted(
        (*fraction_decisions, *script_decisions),
        key=lambda item: item.decision_id,
    ))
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
