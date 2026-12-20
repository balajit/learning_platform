"""Neutral notation attachment candidates and bounded typed structure rules."""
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
from learning_platform.pipeline.v1.specialists.notation_policy import (
    EffectiveMathPolicy,
    NotationPolicyContext,
    NotationPolicyManifest,
    ThresholdAdjudicationRecord,
    resolve_effective_math_policy,
)


RESOLVER_PRODUCER = "notation_resolver"
RESOLVER_RULE_VERSION = "1.12"
_GRAMMAR_LEXICAL_OPERAND = "sd05.lexical.operand_candidate.v1"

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
    notation_candidate_ids: tuple[str, ...] = ()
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
                or (self.notation_candidate_id is None and not self.notation_candidate_ids)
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


class NeutralScriptBaseCandidate(BaseModel):
    """One source-backed base/group alternative for a neutral script attachment."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    candidate_id: str = Field(min_length=64, max_length=64)
    token_ids: tuple[str, ...] = Field(min_length=1)
    source_observation_ids: tuple[str, ...] = Field(min_length=1)
    candidate_edge_ids: tuple[str, ...] = Field(min_length=1)
    relative_position: Literal["raised", "lowered"] | None = None
    parent_attachment_candidate_ids: tuple[str, ...] = ()
    measurements: dict[str, float] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_base_candidate(self) -> NeutralScriptBaseCandidate:
        if len(set(self.token_ids)) != len(self.token_ids):
            raise ValueError("neutral script base token references must be unique")
        if len(set(self.source_observation_ids)) != len(self.source_observation_ids):
            raise ValueError("neutral script base observation references must be unique")
        if len(set(self.candidate_edge_ids)) != len(self.candidate_edge_ids):
            raise ValueError("neutral script base edge references must be unique")
        if len(set(self.parent_attachment_candidate_ids)) != len(
            self.parent_attachment_candidate_ids
        ):
            raise ValueError("nested script parent candidate references must be unique")
        if any(len(item) != 64 for item in self.parent_attachment_candidate_ids):
            raise ValueError("nested script parent candidate references must be SHA-256 identities")
        if self.parent_attachment_candidate_ids and self.relative_position is None:
            raise ValueError("nested script bases require a measured relative position")
        if not all(math.isfinite(value) for value in self.measurements.values()):
            raise ValueError("neutral script base measurements must be finite")
        return self


class NeutralScriptAttachmentCandidate(BaseModel):
    """Provisional geometry hypotheses; never qualified, selected or semantic relations."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    candidate_id: str = Field(min_length=64, max_length=64)
    owner_path: tuple[NotationOwnerReference, ...] = Field(min_length=1)
    script_token_ids: tuple[str, ...] = Field(min_length=1)
    script_observation_ids: tuple[str, ...] = Field(min_length=1)
    position: Literal["raised", "lowered"] | None = None
    coordinate_space: str | None = None
    writing_direction: tuple[float, float] | None = None
    writing_mode: int | None = None
    disposition: Literal["candidate", "ambiguous", "unresolved"]
    measurement_status: Literal["unqualified"] = "unqualified"
    base_candidates: tuple[NeutralScriptBaseCandidate, ...] = ()
    rule_id: str = Field(min_length=1)
    reason: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_attachment_candidate(self) -> NeutralScriptAttachmentCandidate:
        if len(set(self.script_token_ids)) != len(self.script_token_ids):
            raise ValueError("neutral script token references must be unique")
        if len(set(self.script_observation_ids)) != len(self.script_observation_ids):
            raise ValueError("neutral script observation references must be unique")
        if self.position is None and self.disposition != "unresolved":
            raise ValueError("neutral script candidates without measured position must remain unresolved")
        if self.position is not None and (
            self.coordinate_space is None or self.writing_direction is None
        ):
            raise ValueError("measured neutral script candidates require their coordinate basis")
        if self.writing_direction is not None and (
            not all(math.isfinite(value) for value in self.writing_direction)
            or not math.isclose(
                math.hypot(*self.writing_direction), 1.0,
                rel_tol=1e-9, abs_tol=1e-9,
            )
        ):
            raise ValueError("neutral script candidate direction must be normalized and finite")
        candidate_ids = [item.candidate_id for item in self.base_candidates]
        if len(candidate_ids) != len(set(candidate_ids)):
            raise ValueError("neutral script base candidates must be unique")
        if self.disposition == "candidate" and len(self.base_candidates) != 1:
            raise ValueError("a singular neutral script candidate requires exactly one base alternative")
        if self.disposition == "ambiguous" and len(self.base_candidates) < 2:
            raise ValueError("an ambiguous neutral script candidate requires multiple base alternatives")
        if self.disposition == "unresolved" and self.base_candidates:
            raise ValueError("unresolved neutral script candidates cannot select base alternatives")
        return self


class NotationResolutionResult(BaseModel):
    """Selected structures, resolver decisions and neutral attachment alternatives."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    resolution_id: str = Field(min_length=64, max_length=64)
    archive_id: str = Field(min_length=64, max_length=64)
    source_index_sha256: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    relationship_graph_id: str = Field(min_length=64, max_length=64)
    candidate_set_id: str = Field(min_length=64, max_length=64)
    structures: tuple[ResolvedNotationStructure, ...] = ()
    decisions: tuple[NotationRelationDecision, ...] = ()
    script_attachment_candidates: tuple[NeutralScriptAttachmentCandidate, ...] = ()
    policy_context_digest: str = Field(min_length=64, max_length=64)
    policy_manifest_sha256: str = Field(min_length=64, max_length=64)
    effective_policy_digests: tuple[str, ...] = ()
    policy_adjudications: tuple[ThresholdAdjudicationRecord, ...] = ()
    producer: str = RESOLVER_PRODUCER
    rule_version: str = RESOLVER_RULE_VERSION

    @model_validator(mode="after")
    def validate_resolution(self) -> NotationResolutionResult:
        decision_ids = [item.decision_id for item in self.decisions]
        structure_ids = [item.structure_id for item in self.structures]
        attachment_ids = [item.candidate_id for item in self.script_attachment_candidates]
        if len(set(self.effective_policy_digests)) != len(self.effective_policy_digests):
            raise ValueError("effective policy digests must be unique")
        if any(len(item) != 64 for item in self.effective_policy_digests):
            raise ValueError("effective policy digests must be SHA-256 identities")
        if any(
            item.policy_digest not in self.effective_policy_digests
            for item in self.policy_adjudications
        ):
            raise ValueError("policy adjudication references an unknown effective policy")
        if len(attachment_ids) != len(set(attachment_ids)):
            raise ValueError("notation resolution contains duplicate neutral attachment candidate identities")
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
    notation_candidate_ids: tuple[str, ...] = (),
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
        "notation_candidate_ids": notation_candidate_ids,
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
        notation_candidate_ids=notation_candidate_ids,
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


_PROVISIONAL_POSITION_GROUPING_TOLERANCE = 0.5
_MAX_NEUTRAL_BASE_ALTERNATIVES = 256


def _neutral_script_attachment_candidates(
    graph: NotationRelationshipGraph,
    candidate_set: NotationCandidateSet,
) -> tuple[NeutralScriptAttachmentCandidate, ...]:
    """Generate source-neutral base/group alternatives without consulting SD-05.

    The legacy 0.5 coordinate-unit band is retained only as a provisional
    grouping heuristic for exploring neutral base alternatives. It is explicitly
    marked unqualified and must never authorize an accepted script structure.
    Candidate generation is intentionally permissive: multiple contiguous base
    groups remain alternatives rather than being reduced to a semantic choice.
    """
    positions = {item.observation_id: item for item in graph.script_positions}
    token_by_observation = {
        source_id: token
        for token in candidate_set.tokens
        for source_id in token.source_observation_ids
    }
    tokens_by_line: dict[
        tuple[tuple[tuple[str, str], ...], tuple[int, ...]], list[NotationToken]
    ] = defaultdict(list)
    token_state: dict[str, Literal["baseline", "raised", "lowered", "unresolved"]] = {}
    token_normal_offset: dict[str, float] = {}

    for token in candidate_set.tokens:
        if len(token.source_order_start) < 3:
            continue
        line_key = (notation_owner_key(token.owner_path), token.source_order_start[:2])
        tokens_by_line[line_key].append(token)
        offsets = [
            positions[source_id].normal_offset_from_line_reference
            if source_id in positions else None
            for source_id in token.source_observation_ids
        ]
        known = [value for value in offsets if value is not None]
        if len(known) == len(offsets) and known:
            token_normal_offset[token.token_id] = sum(known) / len(known)
        if len(known) != len(offsets) or not known:
            # A partially measured (or wholly unmeasured) token cannot establish
            # baseline membership. Missing offsets must not become base evidence.
            token_state[token.token_id] = "unresolved"
        elif all(value < -_PROVISIONAL_POSITION_GROUPING_TOLERANCE for value in known):
            token_state[token.token_id] = "raised"
        elif all(value > _PROVISIONAL_POSITION_GROUPING_TOLERANCE for value in known):
            token_state[token.token_id] = "lowered"
        elif all(abs(value) <= _PROVISIONAL_POSITION_GROUPING_TOLERANCE for value in known):
            token_state[token.token_id] = "baseline"
        else:
            token_state[token.token_id] = "unresolved"

    for line_tokens in tokens_by_line.values():
        line_tokens.sort(key=lambda item: (
            item.source_order_start, item.source_order_end, item.token_id
        ))

    provider_predecessors: dict[str, list[NotationRelationshipCandidate]] = defaultdict(list)
    provider_sequence_pairs: set[tuple[str, str]] = set()
    for edge in graph.candidates:
        if edge.relationship_kind == "provider_sequence":
            provider_predecessors[edge.target_observation_id].append(edge)
            provider_sequence_pairs.add((
                edge.source_observation_id, edge.target_observation_id
            ))

    def contiguous(left: NotationToken, right: NotationToken) -> bool:
        return (
            bool(left.source_observation_ids)
            and bool(right.source_observation_ids)
            and (
                left.source_observation_ids[-1],
                right.source_observation_ids[0],
            ) in provider_sequence_pairs
        )

    def same_script_level(left: NotationToken, right: NotationToken) -> bool:
        left_offset = token_normal_offset.get(left.token_id)
        right_offset = token_normal_offset.get(right.token_id)
        return (
            left_offset is not None
            and right_offset is not None
            and abs(left_offset - right_offset)
            <= _PROVISIONAL_POSITION_GROUPING_TOLERANCE
        )

    def nested_base_supported(
        base_token: NotationToken,
        script_tokens: tuple[NotationToken, ...],
    ) -> bool:
        base_state = token_state.get(base_token.token_id)
        if base_state == "baseline":
            return True
        if base_state not in {"raised", "lowered"}:
            return False
        base_offset = token_normal_offset.get(base_token.token_id)
        script_offsets = [
            token_normal_offset.get(item.token_id) for item in script_tokens
        ]
        if base_offset is None or any(item is None for item in script_offsets):
            return False
        script_offset = sum(
            item for item in script_offsets if item is not None
        ) / len(script_offsets)
        # A nested child must occupy a distinct local normal level from its
        # proposed script-group base. It may lie either closer to or farther
        # from the line reference; relative_position records that direction.
        return (
            abs(base_offset - script_offset)
            > _PROVISIONAL_POSITION_GROUPING_TOLERANCE
        )

    def base_measurements(
        base_tokens: tuple[NotationToken, ...],
        script_tokens: tuple[NotationToken, ...],
    ) -> dict[str, float]:
        base_positions = [
            positions[source_id]
            for token in base_tokens
            for source_id in token.source_observation_ids
            if source_id in positions
        ]
        script_positions = [
            positions[source_id]
            for token in script_tokens
            for source_id in token.source_observation_ids
            if source_id in positions
        ]
        base_along_start = min(item.along_bounds[0] for item in base_positions)
        base_along_end = max(item.along_bounds[1] for item in base_positions)
        script_along_start = min(item.along_bounds[0] for item in script_positions)
        script_along_end = max(item.along_bounds[1] for item in script_positions)
        base_normal = sum(item.normal_origin for item in base_positions) / len(base_positions)
        script_normal = sum(item.normal_origin for item in script_positions) / len(script_positions)
        return {
            "along_gap": script_along_start - base_along_end,
            "base_group_along_width": base_along_end - base_along_start,
            "script_group_along_width": script_along_end - script_along_start,
            "normal_origin_delta": script_normal - base_normal,
        }

    output: list[NeutralScriptAttachmentCandidate] = []
    for line_key, line_tokens in sorted(tokens_by_line.items(), key=lambda item: item[0]):
        index_by_token = {item.token_id: index for index, item in enumerate(line_tokens)}
        script_indices = [
            index for index, token in enumerate(line_tokens)
            if token_state.get(token.token_id) in {"raised", "lowered", "unresolved"}
            and not token.text.isspace()
        ]
        consumed_script_tokens: set[str] = set()
        for script_index in script_indices:
            first_token = line_tokens[script_index]
            if first_token.token_id in consumed_script_tokens:
                continue
            state = token_state[first_token.token_id]
            if state == "unresolved":
                script_group = (first_token,)
                position_label = None
            else:
                position_label = state
                group_end = script_index
                while group_end + 1 < len(line_tokens):
                    next_token = line_tokens[group_end + 1]
                    if (
                        token_state.get(next_token.token_id) != state
                        or next_token.text.isspace()
                        or not contiguous(line_tokens[group_end], next_token)
                        or not same_script_level(
                            line_tokens[group_end], next_token
                        )
                    ):
                        break
                    group_end += 1
                script_group = tuple(line_tokens[script_index:group_end + 1])
            consumed_script_tokens.update(item.token_id for item in script_group)
            script_observation_ids = tuple(
                source_id for token in script_group for source_id in token.source_observation_ids
            )
            first_script_observation = script_group[0].source_observation_ids[0]
            script_position_reference = next(
                (
                    positions[source_id]
                    for source_id in script_observation_ids
                    if source_id in positions
                ),
                None,
            )
            coordinate_space = (
                script_position_reference.coordinate_space
                if script_position_reference is not None else None
            )
            writing_direction = (
                script_position_reference.writing_direction
                if script_position_reference is not None else None
            )
            writing_mode = (
                script_position_reference.writing_mode
                if script_position_reference is not None else None
            )
            base_groups: dict[tuple[str, ...], dict[str, object]] = {}

            if position_label is not None:
                for edge in provider_predecessors.get(first_script_observation, ()):
                    base_token = token_by_observation.get(edge.source_observation_id)
                    if (
                        base_token is None
                        or base_token.text.isspace()
                        or notation_owner_key(base_token.owner_path) != line_key[0]
                        or base_token.source_order_start[:2] != line_key[1]
                        or not nested_base_supported(base_token, script_group)
                    ):
                        continue
                    base_index = index_by_token.get(base_token.token_id)
                    if base_index is None:
                        continue
                    base_state = token_state.get(base_token.token_id)
                    run_start = base_index
                    while run_start > 0:
                        previous = line_tokens[run_start - 1]
                        current = line_tokens[run_start]
                        if (
                            previous.text.isspace()
                            or token_state.get(previous.token_id) != base_state
                            or not contiguous(previous, current)
                            or not same_script_level(previous, current)
                        ):
                            break
                        run_start -= 1
                    for start in range(run_start, base_index + 1):
                        group = tuple(line_tokens[start:base_index + 1])
                        group_ids = tuple(item.token_id for item in group)
                        if group_ids not in base_groups:
                            base_groups[group_ids] = {
                                "tokens": group,
                                "edge_ids": set(),
                            }
                        cast_edge_ids = base_groups[group_ids]["edge_ids"]
                        assert isinstance(cast_edge_ids, set)
                        cast_edge_ids.add(edge.candidate_id)

            base_candidates: list[NeutralScriptBaseCandidate] = []
            if len(base_groups) <= _MAX_NEUTRAL_BASE_ALTERNATIVES:
                for token_ids, entry in sorted(base_groups.items()):
                    group = entry["tokens"]
                    edge_ids = tuple(sorted(entry["edge_ids"]))
                    assert isinstance(group, tuple)
                    source_ids = tuple(
                        source_id for token in group for source_id in token.source_observation_ids
                    )
                    measurements = base_measurements(group, script_group)
                    normal_delta = measurements["normal_origin_delta"]
                    relative_position: Literal["raised", "lowered"] | None = (
                        "raised" if normal_delta < 0
                        else "lowered" if normal_delta > 0
                        else None
                    )
                    parent_attachment_candidate_ids = tuple(sorted(
                        item.candidate_id
                        for item in output
                        if (
                            item.owner_path == first_token.owner_path
                            and item.script_token_ids == token_ids
                        )
                    ))
                    payload = {
                        "token_ids": token_ids,
                        "source_observation_ids": source_ids,
                        "candidate_edge_ids": edge_ids,
                        "relative_position": relative_position,
                        "parent_attachment_candidate_ids": parent_attachment_candidate_ids,
                        "measurements": measurements,
                        "rule_version": RESOLVER_RULE_VERSION,
                    }
                    base_candidates.append(NeutralScriptBaseCandidate(
                        candidate_id=_digest(payload),
                        token_ids=token_ids,
                        source_observation_ids=source_ids,
                        candidate_edge_ids=edge_ids,
                        relative_position=relative_position,
                        parent_attachment_candidate_ids=parent_attachment_candidate_ids,
                        measurements=measurements,
                    ))

            if state == "unresolved" or len(base_groups) > _MAX_NEUTRAL_BASE_ALTERNATIVES:
                disposition: Literal["candidate", "ambiguous", "unresolved"] = "unresolved"
                base_candidates = []
                reason = (
                    "script token members have incomplete or inconsistent positional evidence"
                    if state == "unresolved"
                    else "neutral base alternative limit exceeded; no partial candidate set returned"
                )
            elif len(base_candidates) == 1:
                disposition = "candidate"
                reason = "one same-owner provider-sequence predecessor supports a provisional neutral base/group hypothesis; position measurement is unqualified"
            elif len(base_candidates) > 1:
                disposition = "ambiguous"
                reason = "multiple contiguous same-owner base groups remain plausible; alternatives are preserved provisionally because position measurement is unqualified"
            else:
                disposition = "unresolved"
                reason = "no measured same-owner baseline or nested-script predecessor is available"

            payload = {
                "owner_path": [item.model_dump(mode="json") for item in first_token.owner_path],
                "script_token_ids": tuple(item.token_id for item in script_group),
                "script_observation_ids": script_observation_ids,
                "position": position_label,
                "coordinate_space": coordinate_space,
                "writing_direction": writing_direction,
                "writing_mode": writing_mode,
                "disposition": disposition,
                "base_candidates": [
                    item.model_dump(mode="json") for item in base_candidates
                ],
                "rule_id": "source-neutral-hierarchical-same-owner-provider-sequence-base-group-candidate",
                "reason": reason,
                "measurement_status": "unqualified",
                "rule_version": RESOLVER_RULE_VERSION,
            }
            output.append(NeutralScriptAttachmentCandidate(
                candidate_id=_digest(payload),
                owner_path=first_token.owner_path,
                script_token_ids=tuple(item.token_id for item in script_group),
                script_observation_ids=script_observation_ids,
                position=position_label,
                coordinate_space=coordinate_space,
                writing_direction=writing_direction,
                writing_mode=writing_mode,
                disposition=disposition,
                measurement_status="unqualified",
                base_candidates=tuple(base_candidates),
                rule_id="source-neutral-hierarchical-same-owner-provider-sequence-base-group-candidate",
                reason=reason,
            ))
    return tuple(sorted(output, key=lambda item: item.candidate_id))


def _validate_neutral_script_candidates(
    graph: NotationRelationshipGraph,
    candidate_set: NotationCandidateSet,
    candidates: tuple[NeutralScriptAttachmentCandidate, ...],
) -> None:
    """Fail closed if neutral attachment references drift from their inputs."""
    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}
    edges_by_id = {item.candidate_id: item for item in graph.candidates}
    candidates_by_id = {item.candidate_id: item for item in candidates}
    for candidate in candidates:
        script_tokens = [
            tokens_by_id[token_id] for token_id in candidate.script_token_ids
            if token_id in tokens_by_id
        ]
        if len(script_tokens) != len(candidate.script_token_ids):
            raise ValueError("neutral script candidate references an unknown token")
        if any(item.owner_path != candidate.owner_path for item in script_tokens):
            raise ValueError("neutral script candidate crosses a canonical owner boundary")
        expected_script_observations = tuple(
            source_id for token in script_tokens for source_id in token.source_observation_ids
        )
        if expected_script_observations != candidate.script_observation_ids:
            raise ValueError("neutral script candidate observations differ from its token group")
        for base in candidate.base_candidates:
            base_tokens = [
                tokens_by_id[token_id] for token_id in base.token_ids
                if token_id in tokens_by_id
            ]
            if len(base_tokens) != len(base.token_ids):
                raise ValueError("neutral script base candidate references an unknown token")
            if any(item.owner_path != candidate.owner_path for item in base_tokens):
                raise ValueError("neutral script base candidate crosses a canonical owner boundary")
            expected_base_observations = tuple(
                source_id for token in base_tokens for source_id in token.source_observation_ids
            )
            if expected_base_observations != base.source_observation_ids:
                raise ValueError("neutral script base observations differ from their token group")
            for parent_id in base.parent_attachment_candidate_ids:
                parent = candidates_by_id.get(parent_id)
                parent_last_token = (
                    tokens_by_id.get(parent.script_token_ids[-1])
                    if parent is not None else None
                )
                if (
                    parent is None
                    or parent_last_token is None
                    or parent.owner_path != candidate.owner_path
                    or parent.script_token_ids != base.token_ids
                    or parent.script_observation_ids != base.source_observation_ids
                    or parent.candidate_id == candidate.candidate_id
                    or parent_last_token.source_order_end
                    >= script_tokens[0].source_order_start
                ):
                    raise ValueError("nested script base references an unrelated or non-preceding parent candidate")
            for edge_id in base.candidate_edge_ids:
                edge = edges_by_id.get(edge_id)
                if (
                    edge is None
                    or edge.relationship_kind != "provider_sequence"
                    or edge.target_observation_id != candidate.script_observation_ids[0]
                    or edge.source_observation_id != base.source_observation_ids[-1]
                    or edge.owner_path != candidate.owner_path
                ):
                    raise ValueError("neutral script base candidate references an unrelated graph edge")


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
        if (
            item.outcome in {"recognized", "ambiguous", "partially_recognized"}
            and item.grammar_production_ids
            and item.grammar_evidence_token_ids
        ) or item.lexical_operand_candidate_token_ids
    }
    grammar_candidate_ids_by_token: dict[str, set[str]] = defaultdict(set)
    for candidate_id, candidate in grammar_candidates.items():
        for token_id in (
            *candidate.grammar_evidence_token_ids,
            *candidate.lexical_operand_candidate_token_ids,
        ):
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
        bar_thickness = abs(y1 - y0)
        # Drawing bounds include stroke width. Use a scale-relative aspect
        # check rather than rejecting ordinary PDF rules solely because their
        # captured stroke is wider than 0.25 page units.
        if bar_width <= 0 or bar_thickness > max(0.25, 0.1 * bar_width):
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

        # M2 emits source-addressed lexical operand candidates independently
        # for each owner line. M3 is the first stage allowed to combine those
        # candidates across the bar using geometry; a single textual grammar
        # candidate cannot span provider lines in the current M2 grammar.
        numerator_candidate_ids = {
            candidate_id
            for item in above
            for candidate_id in grammar_candidate_ids_by_token.get(item[0].token_id, set())
            if candidate_id in owner_grammar_candidate_ids
        }
        denominator_candidate_ids = {
            candidate_id
            for item in below
            for candidate_id in grammar_candidate_ids_by_token.get(item[0].token_id, set())
            if candidate_id in owner_grammar_candidate_ids
        }
        if not numerator_candidate_ids or not denominator_candidate_ids:
            continue
        shared_grammar_candidate_ids = numerator_candidate_ids | denominator_candidate_ids

        rule_id = "horizontal-stroke-local-single-owner-centered-operands"
        if len(above) == 1 and len(below) == 1:
            numerator, numerator_geometry, numerator_gap, numerator_edge_ids = above[0]
            denominator, denominator_geometry, denominator_gap, denominator_edge_ids = below[0]
            if len(numerator_candidate_ids) != 1 or len(denominator_candidate_ids) != 1:
                decisions.append(_decision(
                    kind="fraction",
                    disposition="ambiguous",
                    owner_path=owner.owner_path,
                    source_observation_ids=(bar.observation_id,),
                    source_token_ids=(numerator.token_id, denominator.token_id),
                    evidence_observation_ids=(bar.observation_id,),
                    evidence_token_ids=(numerator.token_id, denominator.token_id),
                    rule_id=rule_id,
                    reason="multiple M2 lexical operand candidates cover one or both geometric operands",
                    candidate_edge_ids=tuple(sorted((
                        *numerator_edge_ids, *denominator_edge_ids
                    ))),
                    notation_candidate_ids=tuple(sorted(shared_grammar_candidate_ids)),
                    grammar_production_ids=tuple(sorted({
                        production_id
                        for candidate_id in shared_grammar_candidate_ids
                        for production_id in (
                            grammar_candidates[candidate_id].grammar_production_ids
                            or (_GRAMMAR_LEXICAL_OPERAND,)
                        )
                    })),
                    measurements={"bar_width": bar_width},
                ))
                continue
            grammar_candidate_ids = tuple(sorted(shared_grammar_candidate_ids))
            grammar_production_ids = tuple(sorted({
                production_id
                for candidate_id in grammar_candidate_ids
                for production_id in (
                    grammar_candidates[candidate_id].grammar_production_ids
                    or (_GRAMMAR_LEXICAL_OPERAND,)
                )
            }))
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
                    notation_candidate_ids=tuple(sorted(shared_grammar_candidate_ids)),
                    grammar_production_ids=tuple(sorted({
                        production_id
                        for candidate_id in shared_grammar_candidate_ids
                        for production_id in (
                            grammar_candidates[candidate_id].grammar_production_ids
                            or (_GRAMMAR_LEXICAL_OPERAND,)
                        )
                    })),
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
                notation_candidate_ids=grammar_candidate_ids,
                grammar_production_ids=grammar_production_ids,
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
                notation_candidate_ids=grammar_candidate_ids,
                grammar_production_ids=grammar_production_ids,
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
                    for production_id in (
                        grammar_candidates[candidate_id].grammar_production_ids
                        or (_GRAMMAR_LEXICAL_OPERAND,)
                    )
                })),
                reason="multiple locally aligned operand assignments remain within SD-05 grammar candidates",
                measurements={"bar_width": bar_width},
            ))
    # Competing strokes that claim the same operand pair are one unresolved
    # structural choice, not multiple accepted fractions.
    accepted_by_operands: dict[tuple[str, ...], list[NotationRelationDecision]] = defaultdict(list)
    for decision in decisions:
        if decision.structure_kind == "fraction" and decision.disposition == "accepted":
            accepted_by_operands[tuple(sorted(decision.source_token_ids))].append(decision)
    competing_groups = {
        operand_ids: group
        for operand_ids, group in accepted_by_operands.items()
        if len(group) > 1
    }
    if competing_groups:
        competing_decision_ids = {
            item.decision_id for group in competing_groups.values() for item in group
        }
        competing_operand_ids = set(competing_groups)
        decisions = [
            item for item in decisions if item.decision_id not in competing_decision_ids
        ]
        structures = [
            item for item in structures
            if tuple(sorted(item.component_token_ids)) not in competing_operand_ids
        ]
        for operand_ids, group in sorted(competing_groups.items()):
            bar_ids = tuple(sorted(item.source_observation_ids[0] for item in group))
            decisions.append(_decision(
                kind="fraction",
                disposition="ambiguous",
                owner_path=group[0].owner_path,
                source_observation_ids=bar_ids,
                source_token_ids=operand_ids,
                evidence_observation_ids=bar_ids,
                evidence_token_ids=operand_ids,
                rule_id="competing-horizontal-strokes-for-same-operands",
                reason="multiple candidate strokes claim the same numerator and denominator; no fraction bar is selected",
                candidate_edge_ids=tuple(sorted({
                    edge_id for item in group for edge_id in item.candidate_edge_ids
                })),
                notation_candidate_ids=tuple(sorted({
                    candidate_id for item in group for candidate_id in item.notation_candidate_ids
                })),
                grammar_production_ids=tuple(sorted({
                    production_id for item in group for production_id in item.grammar_production_ids
                })),
                measurements={"competing_bar_count": float(len(group))},
            ))
    return decisions, structures


def _script_decisions(
    spatial_map: PageSpatialMap,
    graph: NotationRelationshipGraph,
    candidate_set: NotationCandidateSet,
    neutral_script_candidates: tuple[NeutralScriptAttachmentCandidate, ...],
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
    neutral_script_observation_ids = {
        source_id
        for candidate in neutral_script_candidates
        for source_id in candidate.script_observation_ids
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
        if item.outcome in {"recognized", "ambiguous", "partially_recognized"}
        and (
            item.grammar_evidence_token_ids or item.grammar_partial_token_ids
        )
        and (
            "sd05.expression.script_attachment.v1" in item.grammar_production_ids
            or "sd05.expression.juxtaposition.v1" in item.grammar_production_ids
            or any(
                production_id.startswith("sd05.expression.power.")
                for production_id in item.grammar_production_ids
            )
        )
    }
    # Complete and partial grammar evidence have different authority. Both may
    # seed an unresolved script decision; only complete-root evidence may
    # authorize an accepted attachment.
    script_candidate_ids_by_token: dict[str, set[str]] = defaultdict(set)
    complete_script_candidate_ids_by_token: dict[str, set[str]] = defaultdict(set)
    for candidate_id, candidate in script_grammar_candidates.items():
        for token_id in (
            *candidate.grammar_evidence_token_ids,
            *candidate.grammar_partial_token_ids,
        ):
            script_candidate_ids_by_token[token_id].add(candidate_id)
        for token_id in candidate.grammar_evidence_token_ids:
            complete_script_candidate_ids_by_token[token_id].add(candidate_id)

    provider_predecessor_by_target: dict[
        str, list[NotationRelationshipCandidate]
    ] = defaultdict(list)
    for edge in graph.candidates:
        if edge.relationship_kind == "provider_sequence":
            provider_predecessor_by_target[edge.target_observation_id].append(edge)

    investigated_token_ids = {
        token_id
        for candidate in candidate_set.candidates
        for token_id in candidate.token_ids
    }

    decisions: list[NotationRelationDecision] = []
    structures: list[ResolvedNotationStructure] = []
    processed_tokens: set[str] = set()

    for position in graph.script_positions:
        script_token = token_by_observation.get(position.observation_id)
        if (
            script_token is None
            or script_token.token_id in processed_tokens
            or position.observation_id not in neutral_script_observation_ids
        ):
            continue
        processed_tokens.add(script_token.token_id)

        # Measurement abstention requires a notation candidate covering this
        # token, not a successful script production. Geometry alone remains
        # neutral when no notation candidate covers the token.
        if script_token.token_id not in investigated_token_ids:
            continue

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
                rule_id="source-supported-script-position-measurement-contract",
                reason="script token has incomplete geometric position evidence",
            ))
            continue

        if any(
            item is None
            or item.position_classification_status != "qualified"
            or item.measurement_uncertainty_status != "bounded"
            for item in script_positions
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
                rule_id="source-supported-script-position-measurement-contract",
                reason=(
                    "raw displacement is retained, but no source-supported baseline "
                    "reference and measurement-uncertainty bound qualify a raised/lowered decision"
                ),
            ))
            continue

        # Qualified geometry is not sufficient to infer a semantic relation.
        if not script_candidate_ids_by_token.get(script_token.token_id):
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
        source_observations = (base.observation_id, *script_observation_ids)
        source_tokens = (base_token.token_id, script_token.token_id)
        shared_script_candidate_ids = (
            script_candidate_ids_by_token.get(base_token.token_id, set())
            & script_candidate_ids_by_token.get(script_token.token_id, set())
        )
        if not shared_script_candidate_ids:
            continue
        complete_shared_candidate_ids = (
            complete_script_candidate_ids_by_token.get(base_token.token_id, set())
            & complete_script_candidate_ids_by_token.get(script_token.token_id, set())
        )
        if (
            len(complete_shared_candidate_ids) != 1
            or shared_script_candidate_ids != complete_shared_candidate_ids
        ):
            decisions.append(_decision(
                kind="script_attachment",
                disposition="unresolved",
                owner_path=script_token.owner_path,
                source_observation_ids=source_observations,
                source_token_ids=source_tokens,
                evidence_observation_ids=source_observations,
                evidence_token_ids=source_tokens,
                rule_id="complete-grammar-evidence-required-for-script-attachment",
                reason=(
                    "script syntax is retained only as partial grammar evidence; "
                    "no accepted attachment is inferred from an incomplete root"
                ),
                position=position_label,
                candidate_edge_ids=(predecessor.candidate_id,),
                notation_candidate_ids=tuple(sorted(shared_script_candidate_ids)),
                grammar_production_ids=tuple(sorted({
                    production_id
                    for candidate_id in shared_script_candidate_ids
                    for production_id in script_grammar_candidates[
                        candidate_id
                    ].grammar_production_ids
                })),
            ))
            continue
        script_candidate_id = next(iter(complete_shared_candidate_ids))
        script_candidate = script_grammar_candidates[script_candidate_id]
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
        "terminal_dispositions": [
            item.model_dump(mode="json") for item in candidate_set.terminal_dispositions
        ],
        "source_text_observation_ids": list(candidate_set.source_text_observation_ids),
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
    *,
    policy_context: NotationPolicyContext,
    policy_manifest: NotationPolicyManifest,
) -> NotationResolutionResult:
    """Emit neutral script attachment alternatives and resolve bounded structures.

    Neutral base/group candidates use measured positions and provider-sequence
    evidence only; they do not inspect SD-05 grammar candidates. The separate
    accepted-structure path remains grammar-backed. Candidate graph edges remain
    untouched, owner boundaries are hard gates, and no exponent/subscript meaning
    is assigned here.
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
    if (
        policy_context.archive_id != spatial_map.archive_id
        or policy_context.source_index_sha256 != spatial_map.source_index_sha256
        or policy_context.page_number != spatial_map.page_number
        or policy_context.relationship_graph_id != relationship_graph.graph_id
        or policy_context.manifest_sha256 != policy_manifest.manifest_sha256
    ):
        raise ValueError("notation policy context does not match resolver evidence and manifest")
    _validate_resolution_inputs(spatial_map, relationship_graph, candidate_set)
    neutral_script_candidates = _neutral_script_attachment_candidates(
        relationship_graph, candidate_set
    )
    _validate_neutral_script_candidates(
        relationship_graph, candidate_set, neutral_script_candidates
    )
    fraction_decisions, fraction_structures = _fraction_decisions(
        spatial_map, relationship_graph, candidate_set
    )
    fraction_decisions, fraction_structures = _resolve_fraction_component_exclusivity(
        fraction_decisions, fraction_structures
    )
    script_decisions, script_structures = _script_decisions(
        spatial_map, relationship_graph, candidate_set, neutral_script_candidates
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
    observations_by_id = {
        item.observation_id: item for item in spatial_map.observations
    }
    effective_policies: dict[str, EffectiveMathPolicy] = {}
    policy_adjudications: list[ThresholdAdjudicationRecord] = []
    for decision in decisions:
        family_id = (
            "fraction" if decision.structure_kind == "fraction"
            else "script" if decision.structure_kind == "script_attachment"
            else "default"
        )
        observation_ids = tuple(sorted(set(
            decision.source_observation_ids or decision.evidence_observation_ids
        )))
        font_keys = tuple(
            observations_by_id[item].attributes.get("rawdict_font_name")
            if item in observations_by_id else None
            for item in observation_ids
        )
        source_digest = _digest(list(observation_ids))
        effective = resolve_effective_math_policy(
            policy_context, policy_manifest,
            structure_family_id=family_id,
            role_ordered_font_face_keys=font_keys,
            owner_path=decision.owner_path,
            source_reference_digest=source_digest,
        )
        effective_policies[effective.policy_digest] = effective
        if effective.rule_ids:
            for rule_id in effective.rule_ids:
                features = (
                    dict(decision.measurements)
                    if decision.measurements else {"source_measurement": None}
                )
                policy_adjudications.append(effective.evaluate(
                    rule_id, observation_ids, features,
                    scale_source_observation_ids=(),
                    uncertainty_available=False,
                ))
    policy_adjudications_tuple = tuple(sorted(
        policy_adjudications, key=lambda item: item.record_id
    ))
    effective_policy_digests = tuple(sorted(effective_policies))
    payload = {
        "archive_id": spatial_map.archive_id,
        "source_index_sha256": spatial_map.source_index_sha256,
        "page_number": spatial_map.page_number,
        "relationship_graph_id": relationship_graph.graph_id,
        "candidate_set_id": candidate_set.candidate_set_id,
        "policy_context_digest": policy_context.context_digest,
        "policy_manifest_sha256": policy_manifest.manifest_sha256,
        "effective_policy_digests": list(effective_policy_digests),
        "policy_adjudications": [
            item.model_dump(mode="json") for item in policy_adjudications_tuple
        ],
        "structures": [item.model_dump(mode="json") for item in structures],
        "decisions": [item.model_dump(mode="json") for item in decisions],
        "script_attachment_candidates": [
            item.model_dump(mode="json") for item in neutral_script_candidates
        ],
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
        script_attachment_candidates=neutral_script_candidates,
        policy_context_digest=policy_context.context_digest,
        policy_manifest_sha256=policy_manifest.manifest_sha256,
        effective_policy_digests=effective_policy_digests,
        policy_adjudications=policy_adjudications_tuple,
    )
