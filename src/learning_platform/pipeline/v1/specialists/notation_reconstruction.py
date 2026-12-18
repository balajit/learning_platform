"""Joint, bounded syntax/geometry reconstruction for Pipeline V1 notation.

The module joins independent SD-05 grammar hypotheses with SD-06/SD-07
source-addressed geometry. Geometry-seeded parse requests are hypotheses only;
the solver never promotes an unqualified measurement into a semantic role.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from learning_platform.models.v1.document import EquationPayload
from learning_platform.models.v1.notation import (
    NotationArtifact,
    NotationConstraint,
    NotationExpressionNode,
    NotationInterpretation,
    NotationJointGraph,
    NotationJointGraphEdge,
    NotationJointGraphNode,
    NotationOwnerReference as CanonicalNotationOwnerReference,
    NotationProjection,
    NotationSourceRange,
    NotationSourceReference,
)
from learning_platform.pipeline.v1.specialists.notation_candidates import (
    NotationCandidate,
    NotationCandidateSet,
    NotationToken,
)
from learning_platform.pipeline.v1.specialists.notation_evidence import (
    PageSpatialMap,
    SpatialObservation,
)
from learning_platform.pipeline.v1.specialists.notation_grammar import (
    GRAMMAR_VERSION,
    PARSER_VERSION,
    parse_alternative_dict,
    parse_notation_tokens,
)
from learning_platform.pipeline.v1.specialists.notation_relationships import (
    NotationOwnerReference,
    NotationRelationshipGraph,
    RELATIONSHIP_RULE_VERSION,
    require_global_resolution_scope,
)
from learning_platform.pipeline.v1.specialists.notation_resolver import (
    NotationResolutionResult,
    ResolvedNotationStructure,
    RESOLVER_RULE_VERSION,
)

RECONSTRUCTION_PRODUCER = "notation_joint_reconstruction"
RECONSTRUCTION_RULE_VERSION = "1.0"
MAX_GEOMETRY_SEEDED_PARSE_REQUESTS = 128
MAX_GEOMETRY_SEEDED_PARSE_TOKENS = 64
MAX_JOINT_GRAPH_NODES = 4096
MAX_JOINT_GRAPH_EDGES = 16_384


def _digest(value: object) -> str:
    encoded = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _owner_key(path: Sequence[NotationOwnerReference]) -> tuple[tuple[str, str], ...]:
    return tuple((item.element_id, item.element_type) for item in path)


def _canonical_owner(
    path: Sequence[NotationOwnerReference],
) -> tuple[CanonicalNotationOwnerReference, ...]:
    return tuple(
        CanonicalNotationOwnerReference(
            element_id=item.element_id, element_type=item.element_type
        )
        for item in path
    )


class GeometrySeededParseRequest(BaseModel):
    """A bounded text parse request seeded by a neutral geometry hypothesis."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    request_id: str = Field(min_length=64, max_length=64)
    geometry_candidate_id: str = Field(min_length=64, max_length=64)
    owner_path: tuple[NotationOwnerReference, ...] = Field(min_length=1)
    token_ids: tuple[str, ...] = Field(min_length=1)
    outcome: Literal["parsed", "no_match", "resource_limit_exceeded", "unavailable"]
    parse_alternatives: tuple[dict[str, object], ...] = ()
    grammar_root_node_ids: tuple[str, ...] = ()
    grammar_limit_name: str | None = None
    grammar_limit_value: int | None = Field(default=None, ge=1)
    component_role: Literal[
        "source", "target", "base", "script", "numerator", "denominator",
        "row_member", "attachment", "component", "evidence",
    ] = "attachment"
    geometry_kind: str = "script_attachment_candidate"
    source_observation_ids: tuple[str, ...] = ()
    reason: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_request(self) -> GeometrySeededParseRequest:
        if len(set(self.token_ids)) != len(self.token_ids):
            raise ValueError("geometry-seeded parse request token IDs must be unique")
        if len(set(self.source_observation_ids)) != len(self.source_observation_ids):
            raise ValueError("geometry-seeded source observation IDs must be unique")
        if self.outcome == "parsed" and not self.parse_alternatives:
            raise ValueError("parsed geometry-seeded requests require parse alternatives")
        if self.outcome == "resource_limit_exceeded" and not self.grammar_limit_name:
            raise ValueError("limited geometry-seeded requests require the parser limit name")
        return self


class JointNotationReconstructionResult(BaseModel):
    """Deterministic page result joining grammar and geometry hypotheses."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    reconstruction_id: str = Field(min_length=64, max_length=64)
    archive_id: str = Field(min_length=64, max_length=64)
    source_index_sha256: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    relationship_graph_id: str = Field(min_length=64, max_length=64)
    candidate_set_id: str = Field(min_length=64, max_length=64)
    resolution_id: str = Field(min_length=64, max_length=64)
    artifacts: tuple[NotationArtifact, ...] = ()
    geometry_seeded_parse_requests: tuple[GeometrySeededParseRequest, ...] = ()
    unprocessed_geometry_candidate_ids: tuple[str, ...] = ()
    resource_limit_exceeded: bool = False
    producer: str = RECONSTRUCTION_PRODUCER
    rule_version: str = RECONSTRUCTION_RULE_VERSION

    @model_validator(mode="after")
    def validate_reconstruction(self) -> JointNotationReconstructionResult:
        artifact_ids = [item.artifact_id for item in self.artifacts]
        request_ids = [item.request_id for item in self.geometry_seeded_parse_requests]
        if len(artifact_ids) != len(set(artifact_ids)):
            raise ValueError("joint notation reconstruction contains duplicate artifacts")
        if len(request_ids) != len(set(request_ids)):
            raise ValueError("joint notation reconstruction contains duplicate parse requests")
        if any(
            item.archive_id != self.archive_id
            or item.source_index_sha256 != self.source_index_sha256
            or item.page_number != self.page_number
            for item in self.artifacts
        ):
            raise ValueError("joint notation artifact provenance differs from its page result")
        if len(set(self.unprocessed_geometry_candidate_ids)) != len(
            self.unprocessed_geometry_candidate_ids
        ):
            raise ValueError("unprocessed geometry candidate IDs must be unique")
        return self


def _source_references(
    tokens: Sequence[NotationToken],
    observations_by_id: Mapping[str, SpatialObservation],
    *,
    additional_observation_ids: Sequence[str] = (),
) -> tuple[NotationSourceReference, ...]:
    references: list[NotationSourceReference] = []
    seen: set[str] = set()
    for token in tokens:
        for observation_id in token.source_observation_ids:
            if observation_id in seen:
                continue
            observation = observations_by_id.get(observation_id)
            if observation is None:
                continue
            locator = observation.locator
            location = locator.evidence_location
            references.append(NotationSourceReference(
                page_number=observation.page_number,
                source_address_id=token.source_range_address_id,
                source_observation_id=observation.observation_id,
                p2_identity_key=locator.p2_identity_key,
                archive_section=str(location.section),
                archive_path=location.path,
                archive_role=str(location.role),
                nested_path=locator.nested_path,
                source_range=NotationSourceRange(
                    source_address_id=token.source_range_address_id,
                    start=token.source_range_start,
                    end=token.source_range_end,
                ),
            ))
            seen.add(observation_id)
    for observation_id in sorted(set(additional_observation_ids)):
        if observation_id in seen:
            continue
        observation = observations_by_id.get(observation_id)
        if observation is None:
            continue
        locator = observation.locator
        location = locator.evidence_location
        references.append(NotationSourceReference(
            page_number=observation.page_number,
            source_address_id=observation.source_address_id,
            source_observation_id=observation.observation_id,
            p2_identity_key=locator.p2_identity_key,
            archive_section=str(location.section),
            archive_path=location.path,
            archive_role=str(location.role),
            nested_path=locator.nested_path,
        ))
        seen.add(observation_id)
    return tuple(sorted(
        references,
        key=lambda item: (
            item.source_address_id or "",
            item.source_range.start if item.source_range else -1,
            item.source_observation_id,
        ),
    ))


def _node_tree(
    raw_node: Mapping[str, object],
    *,
    seed: str,
    tokens_by_id: Mapping[str, NotationToken],
    references_by_token: Mapping[str, tuple[NotationSourceReference, ...]],
    path: tuple[int, ...] = (),
) -> tuple[str, tuple[NotationExpressionNode, ...]]:
    raw_children = raw_node.get("children", [])
    children = raw_children if isinstance(raw_children, list) else []
    child_roots: list[str] = []
    nodes: list[NotationExpressionNode] = []
    for index, child in enumerate(children):
        if not isinstance(child, Mapping):
            continue
        child_root, child_nodes = _node_tree(
            child, seed=seed, tokens_by_id=tokens_by_id,
            references_by_token=references_by_token, path=(*path, index),
        )
        child_roots.append(child_root)
        nodes.extend(child_nodes)

    raw_token_ids = raw_node.get("token_ids", [])
    token_values = raw_token_ids if isinstance(raw_token_ids, list) else []
    token_ids = tuple(
        str(item) for item in token_values if str(item) in tokens_by_id
    )
    references: list[NotationSourceReference] = []
    seen_observations: set[str] = set()
    for token_id in token_ids:
        for reference in references_by_token.get(token_id, ()):
            if reference.source_observation_id not in seen_observations:
                references.append(reference)
                seen_observations.add(reference.source_observation_id)

    raw_attributes = raw_node.get("attributes", {})
    attributes = (
        {str(key): str(value) for key, value in raw_attributes.items()}
        if isinstance(raw_attributes, Mapping) else {}
    )
    source_text = "".join(tokens_by_id[item].text for item in token_ids)
    kind = str(raw_node.get("kind", "expression"))
    node_id = _digest({
        "seed": seed, "path": list(path), "kind": kind,
        "token_ids": list(token_ids), "children": child_roots,
        "attributes": attributes,
    })
    node = NotationExpressionNode(
        node_id=node_id,
        kind=kind,
        source_text=source_text or None,
        child_node_ids=tuple(child_roots),
        source_token_ids=token_ids,
        source_references=tuple(references),
        attributes=attributes,
    )
    nodes.append(node)
    return node_id, tuple(nodes)


def _script_token_ids(tokens: Sequence[NotationToken]) -> tuple[str, ...]:
    return tuple(
        item.token_id for item in tokens
        if any(
            alternative.kind == "script_character_candidate"
            for alternative in item.alternatives
        )
    )


def _interpretation_status(
    candidate: NotationCandidate,
    alternative: Mapping[str, object],
    tokens_by_id: Mapping[str, NotationToken],
    neutral_geometry_candidate_ids: set[str],
    resolved_script_structures: Sequence[ResolvedNotationStructure],
) -> tuple[str, tuple[NotationConstraint, ...]]:
    raw_token_ids = alternative.get("token_ids", [])
    token_ids = tuple(
        str(item) for item in raw_token_ids
        if isinstance(raw_token_ids, list) and str(item) in tokens_by_id
    )
    selected_tokens = [tokens_by_id[item] for item in token_ids]
    scripts = _script_token_ids(selected_tokens)
    production_ids = alternative.get("production_ids", [])
    production_ids = (
        tuple(str(item) for item in production_ids)
        if isinstance(production_ids, list) else ()
    )
    script_production = any(
        item in production_ids
        for item in (
            "sd05.expression.script_attachment.v1",
            "sd05.physics_style.v_squared_relation.v1",
        )
    )
    unqualified_scripts = tuple(
        token_id for token_id in scripts
        if tokens_by_id[token_id].script_position_measurement_status != "qualified"
    )
    constraints: list[NotationConstraint] = []

    def constraint(kind: str, disposition: str, evidence: Sequence[str], reason: str) -> None:
        constraints.append(NotationConstraint(
            constraint_id=_digest({
                "candidate": candidate.candidate_id, "alternative": alternative.get("root_node_id"),
                "kind": kind, "disposition": disposition, "evidence": list(evidence),
                "reason": reason,
            }),
            kind=kind,  # type: ignore[arg-type]
            disposition=disposition,  # type: ignore[arg-type]
            evidence_ids=tuple(sorted(set(evidence))),
            reason=reason,
        ))

    significant = {
        item.token_id for item in candidate_tokens_for(candidate, tokens_by_id)
        if not item.text.isspace()
    }
    if set(token_ids) == significant:
        constraint("source_coverage", "satisfied", token_ids,
                   "the grammar alternative covers every significant token in the candidate")
    else:
        constraint("source_coverage", "unknown", token_ids,
                   "the grammar alternative covers only a source subrange of the candidate")

    constraint("page_scope", "satisfied", (candidate.candidate_id,),
               "candidate and source tokens are bound to one physical page")
    constraint("owner_scope", "satisfied", (candidate.candidate_id,),
               "all candidate tokens share the established canonical owner path")
    if candidate.outcome == "resource_limit_exceeded":
        return "resource_limit_exceeded", tuple(constraints)
    if candidate.outcome in {
        "unsupported", "unavailable", "excluded_by_scope", "failed",
        "pattern_only",
    }:
        return candidate.outcome, tuple(constraints)

    if script_production:
        if not scripts:
            constraint("script_position", "unknown", (),
                       "the grammar production requires script tokens, but none are source-addressed in this alternative")
            constraint("geometry_attachment", "unknown", tuple(sorted(neutral_geometry_candidate_ids)),
                       "no source-addressed script token is available for geometric attachment")
            return "insufficient_evidence", tuple(constraints)
        if unqualified_scripts:
            constraint("script_position", "unknown", unqualified_scripts,
                       "script displacement is retained but position classification is unqualified")
            constraint("geometry_attachment", "unknown", tuple(sorted(neutral_geometry_candidate_ids)),
                       "neutral attachment candidates do not establish a qualified base attachment")
            return "insufficient_evidence", tuple(constraints)

        constraint("script_position", "satisfied", scripts,
                   "every script token carries qualified position evidence")
        accepted_by_script = {
            item.script_token_id: item
            for item in resolved_script_structures
            if item.structure_kind == "script_attachment"
            and item.script_token_id is not None
            and item.base_token_id in token_ids
            and item.script_token_id in token_ids
            and _owner_key(item.owner_path) == _owner_key(candidate.owner_path)
        }
        unresolved_scripts = tuple(
            token_id for token_id in scripts
            if token_id not in accepted_by_script
        )
        if unresolved_scripts:
            constraint(
                "geometry_attachment", "unknown",
                tuple(sorted(neutral_geometry_candidate_ids)),
                "qualified displacement exists, but no accepted same-owner base/script structure resolves every script token",
            )
            return "insufficient_evidence", tuple(constraints)
        constraint(
            "geometry_attachment", "satisfied",
            tuple(sorted(
                accepted_by_script[token_id].structure_id for token_id in scripts
            )),
            "every script token has an accepted, source-addressed same-owner base attachment",
        )

    if candidate.outcome in {"insufficient_evidence", "ambiguous", "partially_recognized"}:
        return candidate.outcome, tuple(constraints)

    constraint("grammar_role", "satisfied", token_ids,
               "a bounded grammar alternative supplies the syntax structure")
    if len(token_ids) < len(significant):
        return "partially_recognized", tuple(constraints)
    return "recognized", tuple(constraints)


def candidate_tokens_for(
    candidate: NotationCandidate,
    tokens_by_id: Mapping[str, NotationToken],
) -> tuple[NotationToken, ...]:
    return tuple(
        tokens_by_id[item] for item in candidate.token_ids if item in tokens_by_id
    )


def _make_interpretation(
    candidate: NotationCandidate,
    alternative: Mapping[str, object],
    *,
    tokens_by_id: Mapping[str, NotationToken],
    references_by_token: Mapping[str, tuple[NotationSourceReference, ...]],
    neutral_geometry_candidate_ids: set[str],
    resolved_script_structures: Sequence[ResolvedNotationStructure],
    alternative_index: int,
) -> NotationInterpretation:
    raw_root = alternative.get("root")
    if not isinstance(raw_root, Mapping):
        raise ValueError("notation parse alternative has no typed root")
    seed = _digest({
        "candidate_id": candidate.candidate_id,
        "alternative_index": alternative_index,
        "token_ids": alternative.get("token_ids", []),
        "root": raw_root,
    })
    root_id, nodes = _node_tree(
        raw_root, seed=seed, tokens_by_id=tokens_by_id,
        references_by_token=references_by_token,
    )
    status, constraints = _interpretation_status(
        candidate, alternative, tokens_by_id,
        neutral_geometry_candidate_ids, resolved_script_structures,
    )
    token_ids = tuple(
        str(item) for item in alternative.get("token_ids", [])
        if str(item) in tokens_by_id
    )
    references = tuple(
        reference for token_id in token_ids
        for reference in references_by_token.get(token_id, ())
    )
    unique_references = {
        item.source_observation_id: item for item in references
    }
    raw_families = alternative.get("family_labels", [])
    families = tuple(
        str(item) for item in raw_families if isinstance(raw_families, list)
    )
    domain: Literal["mathematics", "physics", "chemistry", "unspecified"] = (
        "chemistry" if any("chemistry" in item for item in families)
        else "physics" if any("physics" in item for item in families)
        else "mathematics" if families else "unspecified"
    )
    root_node_ids = (root_id,)
    return NotationInterpretation(
        interpretation_id=_digest({
            "seed": seed, "status": status, "root_node_ids": list(root_node_ids),
        }),
        alternative_group_id=candidate.candidate_id,
        status=status,  # type: ignore[arg-type]
        domain=domain,
        root_node_ids=root_node_ids,
        nodes=nodes,
        source_token_ids=token_ids,
        source_references=tuple(unique_references[key] for key in sorted(unique_references)),
        syntax_labels=families,
        constraints=constraints,
    )


def _make_artifact(
    candidate: NotationCandidate,
    *,
    spatial_map: PageSpatialMap,
    candidate_set: NotationCandidateSet,
    resolution_result: NotationResolutionResult,
    extra_requests: Sequence[GeometrySeededParseRequest],
) -> NotationArtifact:
    observations_by_id = {
        item.observation_id: item for item in spatial_map.observations
    }
    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}
    candidate_tokens = candidate_tokens_for(candidate, tokens_by_id)
    source_references = _source_references(candidate_tokens, observations_by_id)
    references_by_token = {
        token.token_id: _source_references((token,), observations_by_id)
        for token in candidate_tokens
    }
    neutral_geometry_ids = {
        item.candidate_id for item in resolution_result.script_attachment_candidates
        if set(item.script_token_ids).intersection(candidate.token_ids)
        or any(set(base.token_ids).intersection(candidate.token_ids) for base in item.base_candidates)
    }
    resolved_script_structures = tuple(
        item for item in resolution_result.structures
        if item.structure_kind == "script_attachment"
        and item.script_token_id in candidate.token_ids
        and item.base_token_id in candidate.token_ids
        and _owner_key(item.owner_path) == _owner_key(candidate.owner_path)
    )

    alternatives: list[Mapping[str, object]] = [
        item for item in candidate.parse_alternatives if isinstance(item, Mapping)
    ]
    # A geometry-seeded parse over a strict subrange is supporting evidence for
    # the containing candidate, not a peer interpretation of the whole expression.
    # Keep it in the reconstruction result; only merge it into an artifact when
    # the request and candidate have exactly the same source-token scope.
    candidate_token_scope = set(candidate.token_ids)
    for request in extra_requests:
        if (
            len(request.token_ids) == len(candidate.token_ids)
            and set(request.token_ids) == candidate_token_scope
        ):
            alternatives.extend(
                item for item in request.parse_alternatives if isinstance(item, Mapping)
            )
    unique_alternatives: list[Mapping[str, object]] = []
    seen_alternatives: set[str] = set()
    for alternative in alternatives:
        signature = _digest(alternative)
        if signature not in seen_alternatives:
            unique_alternatives.append(alternative)
            seen_alternatives.add(signature)

    interpretations = tuple(
        _make_interpretation(
            candidate, alternative, tokens_by_id=tokens_by_id,
            references_by_token=references_by_token,
            neutral_geometry_candidate_ids=neutral_geometry_ids,
            resolved_script_structures=resolved_script_structures,
            alternative_index=index,
        )
        for index, alternative in enumerate(unique_alternatives)
    )
    if len(interpretations) > 1:
        status = "ambiguous"
    elif interpretations:
        status = interpretations[0].status
    else:
        status = candidate.outcome
    source_text = "".join(item.text for item in candidate_tokens)
    artifact_payload = {
        "archive_id": spatial_map.archive_id,
        "source_index_sha256": spatial_map.source_index_sha256,
        "page_number": spatial_map.page_number,
        "owner_path": [
            item.model_dump(mode="json") for item in _canonical_owner(candidate.owner_path)
        ],
        "candidate_id": candidate.candidate_id,
        "source_token_ids": list(candidate.token_ids),
        "source_references": [
            item.model_dump(mode="json") for item in source_references
        ],
        "interpretations": [
            item.model_dump(mode="json") for item in interpretations
        ],
        "status": status,
        "rule_version": RECONSTRUCTION_RULE_VERSION,
    }
    artifact_id = _digest(artifact_payload)
    return NotationArtifact(
        artifact_id=artifact_id,
        archive_id=spatial_map.archive_id,
        source_index_sha256=spatial_map.source_index_sha256,
        page_number=spatial_map.page_number,
        owner_path=_canonical_owner(candidate.owner_path),
        status=status,  # type: ignore[arg-type]
        source_text=source_text,
        source_token_ids=candidate.token_ids,
        source_references=source_references,
        interpretations=interpretations,
        projection=NotationProjection(
            status="succeeded" if source_text else "not_requested",
            plain_text=source_text or None,
        ),
        producer_versions={
            "reconstruction": RECONSTRUCTION_RULE_VERSION,
            "candidate": candidate.rule_version,
            "token": next((item.rule_version for item in candidate_tokens), "unknown"),
            "grammar": candidate.grammar_version,
            "parser": candidate.parser_version,
            "relationship": relationship_version(spatial_map, candidate_set),
            "resolver": resolution_result.rule_version,
        },
        diagnostics=tuple(candidate.diagnostics),
    )


def relationship_version(
    spatial_map: PageSpatialMap,
    candidate_set: NotationCandidateSet,
) -> str:
    # The candidate set is bound to one relationship graph; its ID already commits
    # to the graph's versioned contents. The explicit constant documents the producer.
    del spatial_map, candidate_set
    return RELATIONSHIP_RULE_VERSION


def _geometry_seed_specs(
    relationship_graph: NotationRelationshipGraph,
    candidate_set: NotationCandidateSet,
    resolution_result: NotationResolutionResult,
) -> tuple[dict[str, object], ...]:
    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}
    observation_to_tokens: dict[str, list[str]] = {}
    for token in candidate_set.tokens:
        for observation_id in token.source_observation_ids:
            observation_to_tokens.setdefault(observation_id, []).append(token.token_id)

    owner_by_observation = {
        item.observation_id: item for item in relationship_graph.owner_attributions
    }
    specs: list[dict[str, object]] = []
    seen: set[tuple[str, str, str, tuple[str, ...]]] = set()

    def add(
        candidate_id: str,
        geometry_kind: str,
        owner_path: Sequence[NotationOwnerReference],
        component_role: str,
        observation_ids: Sequence[str],
        token_ids: Sequence[str] | None = None,
    ) -> None:
        selected_token_ids = tuple(sorted(
            set(token_ids or (
                token_id
                for observation_id in observation_ids
                for token_id in observation_to_tokens.get(observation_id, ())
            )),
            key=lambda token_id: (
                tokens_by_id[token_id].source_order_start
                if token_id in tokens_by_id else ()
            ),
        ))
        if (
            not selected_token_ids
            or any(token_id not in tokens_by_id for token_id in selected_token_ids)
            or any(
                _owner_key(tokens_by_id[token_id].owner_path) != _owner_key(owner_path)
                for token_id in selected_token_ids
            )
        ):
            return
        observation_tuple = tuple(sorted(set(observation_ids)))
        key = (candidate_id, geometry_kind, component_role, selected_token_ids)
        if key in seen:
            return
        seen.add(key)
        specs.append({
            "candidate_id": candidate_id,
            "geometry_kind": geometry_kind,
            "owner_path": tuple(owner_path),
            "component_role": component_role,
            "source_observation_ids": observation_tuple,
            "token_ids": selected_token_ids,
        })

    for candidate in relationship_graph.candidates:
        if candidate.coordinate_space is None:
            continue
        if candidate.candidate_basis == "provider_sequence":
            continue
        add(
            candidate.candidate_id,
            "owner_relationship_candidate",
            candidate.owner_path,
            "source",
            (candidate.source_observation_id,),
        )
        add(
            candidate.candidate_id,
            "owner_relationship_candidate",
            candidate.owner_path,
            "target",
            (candidate.target_observation_id,),
        )

    for candidate in relationship_graph.page_geometry_candidates:
        if (
            candidate.source_owner_attribution_status != "attributed"
            or candidate.target_owner_attribution_status != "attributed"
            or _owner_key(candidate.source_owner_path)
            != _owner_key(candidate.target_owner_path)
        ):
            continue
        add(
            candidate.candidate_id,
            candidate.relationship_kind,
            candidate.source_owner_path,
            "source",
            (candidate.source_observation_id,),
        )
        add(
            candidate.candidate_id,
            candidate.relationship_kind,
            candidate.source_owner_path,
            "target",
            (candidate.target_observation_id,),
        )

    for hypothesis in relationship_graph.row_hypotheses:
        if hypothesis.owner_scope != "single_owner":
            continue
        for group in hypothesis.interval_groups:
            attributed = [
                owner_by_observation.get(observation_id)
                for observation_id in group.member_observation_ids
            ]
            if not attributed or any(
                item is None or item.status != "attributed" for item in attributed
            ):
                continue
            owner_paths = {_owner_key(item.owner_path) for item in attributed if item}
            if len(owner_paths) != 1:
                continue
            owner_path = next(item.owner_path for item in attributed if item)
            add(
                hypothesis.hypothesis_id,
                "row_hypothesis",
                owner_path,
                "row_member",
                group.member_observation_ids,
            )

    for candidate in resolution_result.script_attachment_candidates:
        script_observations = tuple(candidate.script_observation_ids)
        for base in candidate.base_candidates:
            add(
                candidate.candidate_id,
                "script_attachment_candidate",
                candidate.owner_path,
                "base",
                base.source_observation_ids,
                base.token_ids,
            )
            add(
                candidate.candidate_id,
                "script_attachment_candidate",
                candidate.owner_path,
                "script",
                script_observations,
                candidate.script_token_ids,
            )
            add(
                candidate.candidate_id,
                "script_attachment_candidate",
                candidate.owner_path,
                "attachment",
                (*base.source_observation_ids, *script_observations),
                (*base.token_ids, *candidate.script_token_ids),
            )

    for structure in resolution_result.structures:
        if structure.structure_kind == "fraction":
            add(
                structure.structure_id,
                "resolved_fraction",
                structure.owner_path,
                "numerator",
                structure.component_observation_ids,
                structure.numerator_token_ids,
            )
            add(
                structure.structure_id,
                "resolved_fraction",
                structure.owner_path,
                "denominator",
                structure.component_observation_ids,
                structure.denominator_token_ids,
            )
        elif structure.structure_kind == "script_attachment":
            if structure.base_token_id and structure.script_token_id:
                add(
                    structure.structure_id,
                    "resolved_script_attachment",
                    structure.owner_path,
                    "base",
                    structure.component_observation_ids,
                    (structure.base_token_id,),
                )
                add(
                    structure.structure_id,
                    "resolved_script_attachment",
                    structure.owner_path,
                    "script",
                    structure.component_observation_ids,
                    (structure.script_token_id,),
                )

    priority = {
        "resolved_fraction": 0,
        "resolved_script_attachment": 0,
        "script_attachment_candidate": 1,
        "page_above_below": 2,
        "alignment_edge_proximity": 2,
        "owner_relationship_candidate": 3,
        "row_hypothesis": 4,
    }
    return tuple(sorted(
        specs,
        key=lambda item: (
            priority.get(str(item["geometry_kind"]), 5),
            str(item["candidate_id"]),
            str(item["component_role"]),
            tuple(item["token_ids"]),
        ),
    ))


def reconstruct_notation_jointly(
    spatial_map: PageSpatialMap,
    relationship_graph: NotationRelationshipGraph,
    candidate_set: NotationCandidateSet,
    resolution_result: NotationResolutionResult,
    *,
    max_geometry_seeded_parse_requests: int = MAX_GEOMETRY_SEEDED_PARSE_REQUESTS,
    max_geometry_seeded_parse_tokens: int = MAX_GEOMETRY_SEEDED_PARSE_TOKENS,
) -> JointNotationReconstructionResult:
    """Join independent syntax and geometry hypotheses under bounded constraints.

    The ordinary owner-line Earley results remain available. Neutral geometry
    hypotheses additionally seed bounded parse requests over their exact
    base/script token groups. Every result remains source-addressed; unqualified
    script measurements are represented as unknown constraints and cannot be
    promoted to accepted semantic attachments.
    """
    if min(max_geometry_seeded_parse_requests, max_geometry_seeded_parse_tokens) < 1:
        raise ValueError("joint notation reconstruction limits must be positive")
    if not relationship_graph.verify_identity():
        raise ValueError("joint notation relationship graph identity is invalid")
    if (
        relationship_graph.archive_id != spatial_map.archive_id
        or relationship_graph.source_index_sha256 != spatial_map.source_index_sha256
        or relationship_graph.page_number != spatial_map.page_number
        or candidate_set.archive_id != spatial_map.archive_id
        or candidate_set.source_index_sha256 != spatial_map.source_index_sha256
        or candidate_set.page_number != spatial_map.page_number
        or candidate_set.relationship_graph_id != relationship_graph.graph_id
        or resolution_result.archive_id != spatial_map.archive_id
        or resolution_result.source_index_sha256 != spatial_map.source_index_sha256
        or resolution_result.page_number != spatial_map.page_number
        or resolution_result.relationship_graph_id != relationship_graph.graph_id
        or resolution_result.candidate_set_id != candidate_set.candidate_set_id
    ):
        raise ValueError("joint notation inputs do not describe the same archived page")
    require_global_resolution_scope(relationship_graph)

    # Geometry candidates are generated independently of grammar. Each neutral
    # script attachment candidate seeds one exact base+script interval per base
    # alternative; no proximity threshold or nearest-base selection is added here.
    requests: list[GeometrySeededParseRequest] = []
    unprocessed: list[str] = []
    limited = False
    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}
    for geometry_candidate in sorted(
        resolution_result.script_attachment_candidates,
        key=lambda item: item.candidate_id,
    ):
        if not geometry_candidate.base_candidates:
            unprocessed.append(geometry_candidate.candidate_id)
            continue
        for base in geometry_candidate.base_candidates:
            token_ids = tuple(sorted(
                set((*base.token_ids, *geometry_candidate.script_token_ids)),
                key=lambda token_id: (
                    tokens_by_id[token_id].source_order_start
                    if token_id in tokens_by_id else ()
                ),
            ))
            if not token_ids or any(item not in tokens_by_id for item in token_ids):
                unprocessed.append(geometry_candidate.candidate_id)
                continue
            if len(requests) >= max_geometry_seeded_parse_requests or (
                len(token_ids) > max_geometry_seeded_parse_tokens
            ):
                limited = True
                unprocessed.append(geometry_candidate.candidate_id)
                continue
            selected = tuple(tokens_by_id[item] for item in token_ids)
            if any(
                _owner_key(item.owner_path) != _owner_key(geometry_candidate.owner_path)
                for item in selected
            ):
                unprocessed.append(geometry_candidate.candidate_id)
                continue
            try:
                grammar = parse_notation_tokens(
                    selected,
                    allow_physics_patterns=(
                        geometry_candidate.owner_path[-1].element_type == "equation"
                    ),
                )
                alternatives = tuple(
                    parse_alternative_dict(item) for item in grammar.alternatives
                )
                outcome = (
                    "resource_limit_exceeded" if grammar.limit_exceeded
                    else "parsed" if alternatives else "no_match"
                )
                requests.append(GeometrySeededParseRequest(
                    request_id=_digest({
                        "geometry_candidate_id": geometry_candidate.candidate_id,
                        "base_candidate_id": base.candidate_id,
                        "token_ids": list(token_ids),
                        "grammar_version": GRAMMAR_VERSION,
                        "parser_version": PARSER_VERSION,
                        "rule_version": RECONSTRUCTION_RULE_VERSION,
                    }),
                    geometry_candidate_id=geometry_candidate.candidate_id,
                    owner_path=geometry_candidate.owner_path,
                    token_ids=token_ids,
                    outcome=outcome,  # type: ignore[arg-type]
                    parse_alternatives=alternatives,
                    grammar_root_node_ids=tuple(
                        item.root_node_id for item in grammar.alternatives
                        if item.root_node_id
                    ),
                    grammar_limit_name=grammar.limit_name,
                    grammar_limit_value=grammar.limit_value,
                    reason=(
                        f"bounded parser stopped at {grammar.limit_name}"
                        if grammar.limit_exceeded
                        else "shared SD-05 grammar parsed a geometry-seeded base/script interval"
                        if alternatives
                        else "geometry-seeded interval has no complete grammar alternative"
                    ),
                ))
                limited = limited or grammar.limit_exceeded
            except Exception as error:
                requests.append(GeometrySeededParseRequest(
                    request_id=_digest({
                        "geometry_candidate_id": geometry_candidate.candidate_id,
                        "base_candidate_id": base.candidate_id,
                        "token_ids": list(token_ids),
                        "error": type(error).__name__,
                        "rule_version": RECONSTRUCTION_RULE_VERSION,
                    }),
                    geometry_candidate_id=geometry_candidate.candidate_id,
                    owner_path=geometry_candidate.owner_path,
                    token_ids=token_ids,
                    outcome="unavailable",
                    reason=f"geometry-seeded parse unavailable: {type(error).__name__}",
                ))

    request_tuple = tuple(sorted(requests, key=lambda item: item.request_id))
    artifacts = tuple(
        _make_artifact(
            candidate, spatial_map=spatial_map, candidate_set=candidate_set,
            resolution_result=resolution_result, extra_requests=request_tuple,
        )
        for candidate in sorted(candidate_set.candidates, key=lambda item: item.candidate_id)
    )
    payload = {
        "archive_id": spatial_map.archive_id,
        "source_index_sha256": spatial_map.source_index_sha256,
        "page_number": spatial_map.page_number,
        "relationship_graph_id": relationship_graph.graph_id,
        "candidate_set_id": candidate_set.candidate_set_id,
        "resolution_id": resolution_result.resolution_id,
        "artifacts": [item.artifact_id for item in artifacts],
        "requests": [item.request_id for item in request_tuple],
        "unprocessed": sorted(set(unprocessed)),
        "limited": limited,
        "rule_version": RECONSTRUCTION_RULE_VERSION,
    }
    return JointNotationReconstructionResult(
        reconstruction_id=_digest(payload),
        archive_id=spatial_map.archive_id,
        source_index_sha256=spatial_map.source_index_sha256,
        page_number=spatial_map.page_number,
        relationship_graph_id=relationship_graph.graph_id,
        candidate_set_id=candidate_set.candidate_set_id,
        resolution_id=resolution_result.resolution_id,
        artifacts=artifacts,
        geometry_seeded_parse_requests=request_tuple,
        unprocessed_geometry_candidate_ids=tuple(sorted(set(unprocessed))),
        resource_limit_exceeded=limited,
    )


def equation_payload_from_notation_artifact(
    artifact: NotationArtifact,
    *,
    display: bool = False,
    label: str | None = None,
) -> EquationPayload:
    """Create the existing canonical Equation payload with a typed artifact."""
    return EquationPayload(
        plain_text=artifact.projection.plain_text or artifact.source_text or None,
        latex=artifact.projection.latex,
        mathml=artifact.projection.mathml,
        display=display,
        label=label,
        notation_artifact=artifact,
    )
