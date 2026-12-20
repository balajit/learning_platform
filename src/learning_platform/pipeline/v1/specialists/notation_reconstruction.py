"""Joint, bounded syntax/geometry reconstruction for Pipeline V1 notation.

The module joins independent SD-05 grammar hypotheses with SD-06/SD-07
source-addressed geometry. Geometry-seeded parse requests are hypotheses only;
the solver never promotes an unqualified measurement into a semantic role.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Literal, TypedDict

from pydantic import BaseModel, ConfigDict, Field, model_validator

from learning_platform.models.v1.document import EquationPayload
from learning_platform.models.v1.notation import (
    NotationArtifact,
    NotationConstraint,
    NotationExpressionNode,
    NotationGeometryParseRoot,
    NotationInterpretation,
    NotationJointGraph,
    NotationJointGraphEdge,
    NotationJointGraphNode,
    NotationOwnerReference,
    NotationProjection,
    NotationSourceRange,
    NotationSourceReference,
)
from learning_platform.models.v1.notation import (
    NotationOwnerReference as CanonicalNotationOwnerReference,
)
from learning_platform.pipeline.v1.specialists.notation_candidates import (
    TOKEN_RULE_VERSION,
    NotationCandidate,
    NotationCandidateSet,
    NotationToken,
)
from learning_platform.pipeline.v1.specialists.notation_evidence import (
    PageSpatialMap,
    SpatialObservation,
)
from learning_platform.pipeline.v1.specialists.notation_grammar import (
    CONVENTION_PROFILE_VERSION,
    GRAMMAR_VERSION,
    MATERIALIZER_VERSION,
    PARSER_VERSION,
    PRODUCTION_ADMISSION_VERSION,
    RHS_ROLE_MAP_VERSION,
    SD05_PRODUCTION_ADMISSION,
    GrammarLimitEvent,
    NotationStructureComponentRole,
    ParseAdmissionContext,
    ParseComponentRole,
    SD05ProductionAdmission,
    parse_alternative_dict,
    parse_notation_tokens,
)
from learning_platform.pipeline.v1.specialists.notation_manifest import MANIFEST_VERSION
from learning_platform.pipeline.v1.specialists.notation_policy import (
    NotationPolicyContext,
    NotationPolicyManifest,
)
from learning_platform.pipeline.v1.specialists.notation_relationships import (
    RELATIONSHIP_RULE_VERSION,
    NotationDrawingOwnerBinding,
    NotationPageRegionReference,
    NotationRelationshipGraph,
    require_global_resolution_scope,
)
from learning_platform.pipeline.v1.specialists.notation_resolver import (
    NotationResolutionResult,
    NotationStructureHypothesis,
    ResolvedNotationStructure,
)

RECONSTRUCTION_PRODUCER = "notation_joint_reconstruction"
RECONSTRUCTION_RULE_VERSION = "1.9"
MAX_GEOMETRY_SEEDED_PARSE_REQUESTS = 128
MAX_GEOMETRY_SEEDED_PARSE_TOKENS = 64
MAX_JOINT_GRAPH_NODES = 4096
MAX_JOINT_GRAPH_EDGES = 16_384


class GeometrySeedSpec(TypedDict):
    candidate_id: str
    geometry_kind: str
    owner_path: tuple[NotationOwnerReference, ...]
    component_role: str
    coordinate_space: str
    page_region_candidate_ids: tuple[str, ...]
    row_hypothesis_ids: tuple[str, ...]
    source_observation_ids: tuple[str, ...]
    token_ids: tuple[str, ...]


class JointGeometrySpec(TypedDict):
    candidate_id: str
    geometry_kind: str
    status: str
    source_observation_ids: tuple[str, ...]
    source_token_ids: tuple[str, ...]
    evidence_ids: tuple[str, ...]
    role: str
    source_object: object | None
    page_region_candidate_ids: tuple[str, ...]
    row_hypothesis_ids: tuple[str, ...]
    coordinate_space: str | None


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
    page_region_candidate_ids: tuple[str, ...] = ()
    row_hypothesis_ids: tuple[str, ...] = ()
    coordinate_space: str | None = None
    token_ids: tuple[str, ...] = Field(min_length=1)
    outcome: Literal["parsed", "no_match", "resource_limit_exceeded", "unavailable"]
    parse_alternatives: tuple[dict[str, object], ...] = ()
    grammar_root_node_ids: tuple[str, ...] = ()
    admission_context: ParseAdmissionContext | None = None
    parse_component_role: ParseComponentRole | None = None
    structure_component_role: NotationStructureComponentRole | None = None
    parent_hypothesis_id: str | None = Field(default=None, min_length=64, max_length=64)
    parent_production_id: str | None = None
    parent_rhs_index: int | None = Field(default=None, ge=0)
    grammar_limit_events: tuple[GrammarLimitEvent, ...] = ()
    component_role: Literal[
        "source", "target", "base", "script", "numerator", "denominator",
        "row_member", "attachment", "component", "evidence",
    ] = "attachment"
    geometry_kind: str = "script_attachment_candidate"
    source_observation_ids: tuple[str, ...] = ()
    reason: str = Field(min_length=1)
    grammar_version: str = GRAMMAR_VERSION
    convention_profile_version: str = CONVENTION_PROFILE_VERSION
    parser_version: str = PARSER_VERSION
    materializer_version: str = MATERIALIZER_VERSION
    manifest_version: str = MANIFEST_VERSION
    admission_registry_version: str = PRODUCTION_ADMISSION_VERSION
    rhs_role_map_version: str = RHS_ROLE_MAP_VERSION

    @model_validator(mode="after")
    def validate_request(self) -> GeometrySeededParseRequest:
        for name, values in (
            ("page region", self.page_region_candidate_ids),
            ("row hypothesis", self.row_hypothesis_ids),
        ):
            if tuple(sorted(values)) != values or len(set(values)) != len(values):
                raise ValueError(f"geometry-seeded {name} IDs must be unique and sorted")
            if any(len(item) != 64 for item in values):
                raise ValueError(f"geometry-seeded {name} IDs must be SHA-256 identities")
        if self.coordinate_space is None or not self.coordinate_space.strip():
            raise ValueError("geometry-seeded requests require one coordinate-space identity")
        if len(set(self.token_ids)) != len(self.token_ids):
            raise ValueError("geometry-seeded parse request token IDs must be unique")
        if len(set(self.source_observation_ids)) != len(self.source_observation_ids):
            raise ValueError("geometry-seeded source observation IDs must be unique")
        if self.outcome == "parsed" and not self.parse_alternatives:
            raise ValueError("parsed geometry-seeded requests require parse alternatives")
        if self.outcome in {"parsed", "resource_limit_exceeded"} and (
            self.admission_context != "geometry_component"
            or self.parent_hypothesis_id is None
            or self.parent_production_id is None
            or self.parent_rhs_index is None
            or self.parse_component_role is None
            or self.structure_component_role is None
        ):
            raise ValueError("geometry parse results require their exact admitted parent RHS context")
        if self.outcome == "resource_limit_exceeded" and not self.grammar_limit_events:
            raise ValueError("limited geometry-seeded requests require ordered limit events")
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
    policy_context_digest: str = Field(min_length=64, max_length=64)
    policy_manifest_sha256: str = Field(min_length=64, max_length=64)
    effective_policy_digests: tuple[str, ...] = ()
    region_coverage_disposition: Literal["complete", "partial", "unavailable"] = "complete"
    region_coverage_reasons: tuple[str, ...] = ()
    drawing_owner_bindings: tuple[NotationDrawingOwnerBinding, ...] = ()
    artifacts: tuple[NotationArtifact, ...] = ()
    geometry_seeded_parse_requests: tuple[GeometrySeededParseRequest, ...] = ()
    unprocessed_geometry_candidate_ids: tuple[str, ...] = ()
    resource_limit_exceeded: bool = False
    producer: str = RECONSTRUCTION_PRODUCER
    rule_version: str = RECONSTRUCTION_RULE_VERSION

    @model_validator(mode="after")
    def validate_reconstruction(self) -> JointNotationReconstructionResult:
        if tuple(sorted(set(self.region_coverage_reasons))) != self.region_coverage_reasons:
            raise ValueError("reconstruction region coverage reasons must be unique and sorted")
        if self.region_coverage_disposition == "complete" and self.region_coverage_reasons:
            raise ValueError("complete reconstruction region coverage cannot retain reasons")
        if self.region_coverage_disposition == "partial" and not self.region_coverage_reasons:
            raise ValueError("partial reconstruction region coverage requires a reason")
        if self.region_coverage_disposition == "unavailable" and (
            "layout_observation_unavailable" not in self.region_coverage_reasons
        ):
            raise ValueError("unavailable reconstruction coverage requires unavailable layout evidence")
        artifact_ids = [item.artifact_id for item in self.artifacts]
        request_ids = [item.request_id for item in self.geometry_seeded_parse_requests]
        binding_ids = [item.binding_id for item in self.drawing_owner_bindings]
        binding_source_ids = [item.source_address_id for item in self.drawing_owner_bindings]
        if len(artifact_ids) != len(set(artifact_ids)):
            raise ValueError("joint notation reconstruction contains duplicate artifacts")
        if len(request_ids) != len(set(request_ids)):
            raise ValueError("joint notation reconstruction contains duplicate parse requests")
        if (
            len(binding_ids) != len(set(binding_ids))
            or len(binding_source_ids) != len(set(binding_source_ids))
            or tuple(sorted(self.drawing_owner_bindings, key=lambda item: item.binding_id))
            != self.drawing_owner_bindings
        ):
            raise ValueError("reconstruction drawing owner bindings must be unique and sorted")
        if any(
            item.archive_id != self.archive_id
            or item.source_index_sha256 != self.source_index_sha256
            or item.page_number != self.page_number
            for item in self.artifacts
        ):
            raise ValueError("joint notation artifact provenance differs from its page result")
        if len(set(self.effective_policy_digests)) != len(self.effective_policy_digests):
            raise ValueError("reconstruction effective policy digests must be unique")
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
    raw_attributes = raw_node.get("attributes", {})
    attributes = (
        {str(key): str(value) for key, value in raw_attributes.items()}
        if isinstance(raw_attributes, Mapping) else {}
    )

    # A lexical terminal can represent only a subspan of a larger provider
    # token (for example, "Na" and "Cl" alternatives inside "NaCl"). Keep
    # that exact codepoint interval in both its displayed source text and P2
    # source reference. Parent nodes without a lexical_subspan retain the
    # complete source-token range.
    lexical_subspan: tuple[int, int] | None = None
    raw_subspan = attributes.get("lexical_subspan")
    if raw_subspan is not None:
        parts = raw_subspan.split(":")
        if len(parts) != 2:
            raise ValueError("notation lexical_subspan must be a start:end pair")
        try:
            subspan_start, subspan_end = (int(part) for part in parts)
        except ValueError as error:
            raise ValueError("notation lexical_subspan boundaries must be integers") from error
        if len(token_ids) != 1:
            raise ValueError("notation lexical_subspan must identify exactly one source token")
        token = tokens_by_id[token_ids[0]]
        if not (0 <= subspan_start < subspan_end <= len(token.text)):
            raise ValueError("notation lexical_subspan must be within its source token")
        lexical_subspan = (subspan_start, subspan_end)

    references: list[NotationSourceReference] = []
    seen_observations: set[str] = set()
    for token_id in token_ids:
        token = tokens_by_id[token_id]
        selected_reference_count = 0
        for reference in references_by_token.get(token_id, ()):
            if reference.source_observation_id in seen_observations:
                continue
            if lexical_subspan is not None:
                start, end = lexical_subspan
                absolute_start = token.source_range_start + start
                absolute_end = token.source_range_start + end
                if (
                    not reference.nested_path
                    or not isinstance(reference.nested_path[-1], int)
                ):
                    raise ValueError(
                        "notation lexical subspan requires exact P2 character locators"
                    )
                character_index = reference.nested_path[-1]
                if not absolute_start <= character_index < absolute_end:
                    continue
                reference = reference.model_copy(update={
                    "source_range": NotationSourceRange(
                        source_address_id=token.source_range_address_id,
                        start=absolute_start,
                        end=absolute_end,
                    ),
                })
            references.append(reference)
            seen_observations.add(reference.source_observation_id)
            selected_reference_count += 1
        if lexical_subspan is not None and selected_reference_count == 0:
            raise ValueError(
                "notation lexical subspan has no matching P2 character observations"
            )

    source_text = "".join(
        tokens_by_id[item].text[slice(*lexical_subspan)]
        if lexical_subspan is not None else tokens_by_id[item].text
        for item in token_ids
    )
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
        if item.is_script_candidate
    )


def _interpretation_status(
    candidate: NotationCandidate,
    alternative: Mapping[str, object],
    tokens_by_id: Mapping[str, NotationToken],
    neutral_geometry_candidate_ids: set[str],
    geometry_script_token_ids: set[str],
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

    # The resolver can propose a script attachment for an ordinary lexical
    # token without establishing its semantic role. Preserve that evidence on
    # overlapping grammar interpretations as unresolved constraints.
    geometry_marked_tokens = tuple(
        item for item in selected_tokens
        if item.token_id in geometry_script_token_ids
        and item.script_position_evidence_ids
        and item.script_position_measurement_status == "unqualified"
    )
    if geometry_marked_tokens:
        geometry_evidence = tuple(sorted({
            evidence_id
            for item in geometry_marked_tokens
            for evidence_id in (
                item.token_id, *item.script_position_evidence_ids
            )
        }))
        constraint(
            "script_position",
            "unknown",
            geometry_evidence,
            "source geometry marks one or more ordinary lexical tokens as raised, but position classification is unqualified; no script meaning is assigned",
        )
        constraint(
            "geometry_attachment",
            "unknown",
            tuple(sorted(neutral_geometry_candidate_ids)),
            "raised-token geometry overlaps this interpretation, but no accepted same-owner base attachment establishes a semantic script relationship",
        )
        return "insufficient_evidence", tuple(constraints)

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
    geometry_script_token_ids: set[str],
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
        neutral_geometry_candidate_ids, geometry_script_token_ids,
        resolved_script_structures,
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
    raw_production_ids = alternative.get("production_ids", [])
    grammar_production_ids = tuple(
        str(item) for item in raw_production_ids
    ) if isinstance(raw_production_ids, (list, tuple)) else ()
    root_node_ids = (root_id,)
    return NotationInterpretation(
        interpretation_id=_digest({
            "seed": seed,
            "status": status,
            "root_node_ids": list(root_node_ids),
            "grammar_production_ids": list(grammar_production_ids),
        }),
        alternative_group_id=candidate.candidate_id,
        status=status,  # type: ignore[arg-type]
        domain=domain,
        root_node_ids=root_node_ids,
        nodes=nodes,
        source_token_ids=token_ids,
        source_references=tuple(unique_references[key] for key in sorted(unique_references)),
        syntax_labels=families,
        grammar_production_ids=grammar_production_ids,
        constraints=constraints,
    )


def _geometry_parser_root_id(
    request: GeometrySeededParseRequest,
    alternative_index: int,
    alternative: Mapping[str, object],
) -> str:
    raw_root_id = alternative.get("root_node_id")
    if raw_root_id:
        return str(raw_root_id)
    if alternative_index < len(request.grammar_root_node_ids):
        return request.grammar_root_node_ids[alternative_index]
    return ""


def _geometry_root_identity_pairs(
    request: GeometrySeededParseRequest,
) -> tuple[tuple[str, str], ...]:
    """Return stable artifact root IDs paired with parser-local forest IDs."""
    pairs: list[tuple[str, str]] = []
    if request.parse_alternatives:
        alternatives = enumerate(request.parse_alternatives)
    else:
        alternatives = enumerate(
            {"root_node_id": root_id, "root": {}}
            for root_id in request.grammar_root_node_ids
        )
    for alternative_index, alternative in alternatives:
        if not isinstance(alternative, Mapping):
            continue
        if (
            request.parse_alternatives
            and not isinstance(alternative.get("root"), Mapping)
        ):
            continue
        parser_root_id = _geometry_parser_root_id(
            request, alternative_index, alternative
        )
        if not parser_root_id:
            continue
        stable_root_id = _digest({
            "request_id": request.request_id,
            "parser_forest_root_id": parser_root_id,
        })
        pair = (stable_root_id, parser_root_id)
        if pair not in pairs:
            pairs.append(pair)
    return tuple(pairs)


def _build_geometry_parse_roots(
    geometry_requests: Sequence[GeometrySeededParseRequest],
    *,
    candidate_tokens: Sequence[NotationToken],
    references_by_token: Mapping[str, tuple[NotationSourceReference, ...]],
    represented_request_ids: set[str],
) -> tuple[NotationGeometryParseRoot, ...]:
    tokens_by_id = {item.token_id: item for item in candidate_tokens}
    roots: list[NotationGeometryParseRoot] = []
    for request in geometry_requests:
        if (
            request.request_id not in represented_request_ids
            or request.outcome != "parsed"
            or not set(request.token_ids).issubset(tokens_by_id)
        ):
            continue
        for alternative_index, alternative in enumerate(request.parse_alternatives):
            raw_root = alternative.get("root")
            if not isinstance(raw_root, Mapping):
                continue
            raw_token_ids = alternative.get("token_ids", request.token_ids)
            alternative_token_ids = tuple(
                str(item) for item in raw_token_ids
                if str(item) in tokens_by_id
            ) if isinstance(raw_token_ids, (list, tuple)) else request.token_ids
            if not alternative_token_ids:
                continue
            parser_forest_root_id = _geometry_parser_root_id(
                request, alternative_index, alternative
            )
            if not parser_forest_root_id:
                continue
            # Earley SPPF IDs are parser-local labels (for example,
            # symbol:Content:0:7), not stable artifact identities.
            grammar_root_node_id = _digest({
                "request_id": request.request_id,
                "parser_forest_root_id": parser_forest_root_id,
            })
            seed = _digest({
                "request_id": request.request_id,
                "alternative_index": alternative_index,
                "root": raw_root,
                "token_ids": list(alternative_token_ids),
            })
            expression_root_id, nodes = _node_tree(
                raw_root,
                seed=seed,
                tokens_by_id=tokens_by_id,
                references_by_token=references_by_token,
            )
            node_token_ids = {
                token_id for node in nodes for token_id in node.source_token_ids
            }
            if not node_token_ids.issubset(request.token_ids):
                continue
            component_token_ids = tuple(
                token_id for token_id in request.token_ids
                if token_id in set(alternative_token_ids).union(node_token_ids)
            )
            references = tuple({
                item.source_observation_id: item
                for token_id in component_token_ids
                for item in references_by_token.get(token_id, ())
            }[key] for key in sorted({
                item.source_observation_id
                for token_id in component_token_ids
                for item in references_by_token.get(token_id, ())
            }))
            production_ids = alternative.get("production_ids", [])
            family_labels = alternative.get("family_labels", [])
            roots.append(NotationGeometryParseRoot(
                parse_root_id=_digest({
                    "request_id": request.request_id,
                    "grammar_root_node_id": grammar_root_node_id,
                    "parser_forest_root_id": parser_forest_root_id,
                    "expression_root_node_id": expression_root_id,
                }),
                request_id=request.request_id,
                geometry_candidate_id=request.geometry_candidate_id,
                geometry_kind=request.geometry_kind,
                component_role=request.component_role,
                grammar_root_node_id=grammar_root_node_id,
                parser_forest_root_id=parser_forest_root_id,
                expression_root_node_id=expression_root_id,
                status="candidate",
                source_token_ids=component_token_ids,
                source_references=references,
                grammar_production_ids=tuple(
                    str(item) for item in production_ids
                ) if isinstance(production_ids, (list, tuple)) else (),
                family_labels=tuple(
                    str(item) for item in family_labels
                ) if isinstance(family_labels, (list, tuple)) else (),
                nodes=nodes,
            ))
    return tuple(sorted(roots, key=lambda item: item.parse_root_id))


def _build_joint_graph(
    candidate: NotationCandidate,
    *,
    spatial_map: PageSpatialMap,
    candidate_tokens: Sequence[NotationToken],
    candidate_set: NotationCandidateSet,
    relationship_graph: NotationRelationshipGraph,
    resolution_result: NotationResolutionResult,
    interpretations: Sequence[NotationInterpretation],
    geometry_requests: Sequence[GeometrySeededParseRequest],
    unprocessed_candidate_ids: Sequence[str],
) -> NotationJointGraph:
    candidate_token_ids = set(candidate.token_ids)
    all_tokens_by_id = {item.token_id: item for item in candidate_set.tokens}
    for structure in resolution_result.structures:
        if _owner_key(structure.owner_path) == _owner_key(candidate.owner_path):
            candidate_token_ids.update(structure.component_token_ids)
    for hypothesis in resolution_result.structure_hypotheses:
        if (
            _owner_key(hypothesis.owner_path) == _owner_key(candidate.owner_path)
            and all(
                token_id in all_tokens_by_id
                and all_tokens_by_id[token_id].owner_path == candidate.owner_path
                for token_id in hypothesis.recursive_source_token_ids
            )
        ):
            candidate_token_ids.update(hypothesis.recursive_source_token_ids)
    candidate_graph_tokens = tuple(
        item for item in candidate_set.tokens
        if item.token_id in candidate_token_ids
    )
    token_by_id = {item.token_id: item for item in candidate_graph_tokens}
    observation_to_token_ids: dict[str, list[str]] = {}
    for token in candidate_set.tokens:
        for observation_id in token.source_observation_ids:
            observation_to_token_ids.setdefault(observation_id, []).append(token.token_id)

    observation_by_id = {
        item.observation_id: item for item in spatial_map.observations
    }
    owner_by_observation = {
        item.observation_id: item for item in relationship_graph.owner_attributions
    }
    region_ids_by_observation: dict[str, set[str]] = {}
    for observation_id, reference in relationship_graph.observation_page_regions:
        region_ids_by_observation.setdefault(observation_id, set()).add(
            reference.region_candidate_id
        )
    row_by_id = {
        item.hypothesis_id: item for item in relationship_graph.row_hypotheses
    }
    row_ids_by_observation: dict[str, set[str]] = {}
    for row in relationship_graph.row_hypotheses:
        for observation_id in row.member_observation_ids:
            row_ids_by_observation.setdefault(observation_id, set()).add(
                row.hypothesis_id
            )

    def node_provenance(
        source_observation_ids: Sequence[str],
        node_owner_path: Sequence[NotationOwnerReference],
    ) -> tuple[tuple[str, ...], tuple[str, ...], str | None]:
        expected_owner = _owner_key(node_owner_path)
        selected_ids = tuple(sorted(set(source_observation_ids)))
        eligible_ids = tuple(
            observation_id for observation_id in selected_ids
            if (attribution := owner_by_observation.get(observation_id)) is not None
            and attribution.status == "attributed"
            and _owner_key(attribution.owner_path) == expected_owner
        )
        region_ids = tuple(sorted({
            region_id
            for observation_id in eligible_ids
            for region_id in region_ids_by_observation.get(observation_id, ())
        }))
        observation_spaces = {
            observation_by_id[observation_id].coordinate_space
            for observation_id in eligible_ids
            if observation_id in observation_by_id
        }
        coordinate_space: str | None = None
        if (
            len(eligible_ids) == len(selected_ids)
            and len(observation_spaces) == 1
            and None not in observation_spaces
        ):
            only_coordinate_space = next(iter(observation_spaces))
            if isinstance(only_coordinate_space, str):
                coordinate_space = only_coordinate_space
        eligible_row_ids: set[str] = set()
        if coordinate_space is not None:
            for observation_id in eligible_ids:
                for row_id in row_ids_by_observation.get(observation_id, ()):
                    row = row_by_id.get(row_id)
                    if (
                        row is not None
                        and row.owner_scope == "single_owner"
                        and row.coordinate_space == coordinate_space
                        and all(
                            (attribution := owner_by_observation.get(member_id)) is not None
                            and attribution.status == "attributed"
                            and _owner_key(attribution.owner_path) == expected_owner
                            for member_id in row.member_observation_ids
                        )
                    ):
                        eligible_row_ids.add(row_id)
        row_ids = tuple(sorted(eligible_row_ids))
        return region_ids, row_ids, coordinate_space

    nodes_by_id: dict[str, NotationJointGraphNode] = {}
    edges_by_id: dict[str, NotationJointGraphEdge] = {}
    owner_path = _canonical_owner(candidate.owner_path)

    def add_node(
        *,
        kind: Literal[
            "source_token", "grammar_root", "geometry_candidate", "resolved_structure",
            "structure_hypothesis",
        ],
        identity: Mapping[str, object],
        source_token_ids: Sequence[str],
        source_observation_ids: Sequence[str],
        status: str,
        geometry_kind: str | None = None,
        role: str | None = None,
        evidence_ids: Sequence[str] = (),
        parse_request_ids: Sequence[str] = (),
        grammar_root_node_ids: Sequence[str] = (),
        page_region_candidate_ids: Sequence[str] | None = None,
        row_hypothesis_ids: Sequence[str] | None = None,
        coordinate_space: str | None = None,
    ) -> str:
        selected_token_ids = tuple(sorted(
            set(source_token_ids).intersection(candidate_token_ids)
        ))
        selected_observation_ids = tuple(sorted(set(source_observation_ids)))
        inferred_region_ids, inferred_row_ids, inferred_coordinate_space = node_provenance(
            selected_observation_ids, candidate.owner_path
        )
        selected_region_ids = tuple(sorted(set(
            inferred_region_ids if page_region_candidate_ids is None
            else page_region_candidate_ids
        )))
        selected_row_ids = tuple(sorted(set(
            inferred_row_ids if row_hypothesis_ids is None else row_hypothesis_ids
        )))
        selected_coordinate_space = coordinate_space or inferred_coordinate_space
        node_id = _digest({
            "kind": kind,
            "identity": dict(identity),
            "owner_path": _owner_key(candidate.owner_path),
            "coordinate_space": selected_coordinate_space,
            "page_region_candidate_ids": selected_region_ids,
            "row_hypothesis_ids": selected_row_ids,
        })
        allowed_statuses = {
            "candidate", "accepted", "ambiguous", "unresolved", "rejected",
            "unsupported", "recognized", "insufficient_evidence",
            "partially_recognized", "resource_limit_exceeded",
        }
        normalized_status = status if status in allowed_statuses else "unresolved"
        node = NotationJointGraphNode(
            node_id=node_id,
            kind=kind,
            owner_path=owner_path,
            page_region_candidate_ids=selected_region_ids,
            row_hypothesis_ids=selected_row_ids,
            coordinate_space=selected_coordinate_space,
            source_token_ids=selected_token_ids,
            source_observation_ids=selected_observation_ids,
            status=normalized_status,  # type: ignore[arg-type]
            geometry_kind=geometry_kind,
            role=role,
            evidence_ids=tuple(sorted(set(evidence_ids))),
            parse_request_ids=tuple(sorted(set(parse_request_ids))),
            grammar_root_node_ids=tuple(sorted(set(grammar_root_node_ids))),
            rule_version=RECONSTRUCTION_RULE_VERSION,
        )
        nodes_by_id[node_id] = node
        return node_id

    def add_edge(
        source_node_id: str,
        target_node_id: str,
        kind: Literal[
            "grammar_token_membership",
            "geometry_token_membership",
            "geometry_parse_overlap",
            "geometry_structure_resolution",
            "structure_grammar_compatibility",
            "direct_component_role",
            "recursive_containment",
            "marker_attachment",
            "policy_adjudication",
            "semantic_support",
            "operator_scope",
            "enumeration_frontier",
        ],
        disposition: Literal["satisfied", "unknown", "violated"],
        evidence_ids: Sequence[str],
        reason: str,
    ) -> None:
        if source_node_id == target_node_id:
            return
        edge_id = _digest({
            "source_node_id": source_node_id,
            "target_node_id": target_node_id,
            "kind": kind,
            "disposition": disposition,
            "evidence_ids": sorted(set(evidence_ids)),
            "reason": reason,
        })
        edges_by_id[edge_id] = NotationJointGraphEdge(
            edge_id=edge_id,
            source_node_id=source_node_id,
            target_node_id=target_node_id,
            kind=kind,
            disposition=disposition,
            evidence_ids=tuple(sorted(set(evidence_ids))),
            reason=reason,
        )

    token_node_ids: dict[str, str] = {}
    for token in candidate_graph_tokens:
        token_node_ids[token.token_id] = add_node(
            kind="source_token",
            identity={"token_id": token.token_id},
            source_token_ids=(token.token_id,),
            source_observation_ids=token.source_observation_ids,
            status="candidate",
            role="source_token",
            evidence_ids=token.source_observation_ids,
        )

    grammar_node_ids: dict[str, str] = {}
    for interpretation in interpretations:
        observation_ids = tuple(
            observation_id
            for token_id in interpretation.source_token_ids
            for observation_id in (
                token_by_id[token_id].source_observation_ids
                if token_id in token_by_id else ()
            )
        )
        node_id = add_node(
            kind="grammar_root",
            identity={"interpretation_id": interpretation.interpretation_id},
            source_token_ids=interpretation.source_token_ids,
            source_observation_ids=observation_ids,
            status=interpretation.status,
            role="grammar_interpretation",
            evidence_ids=interpretation.grammar_production_ids,
            grammar_root_node_ids=interpretation.root_node_ids,
        )
        grammar_node_ids[interpretation.interpretation_id] = node_id
        for token_id in interpretation.source_token_ids:
            token_node_id = token_node_ids.get(token_id)
            if token_node_id is not None:
                add_edge(
                    node_id,
                    token_node_id,
                    "grammar_token_membership",
                    "satisfied",
                    (interpretation.interpretation_id, token_id),
                    "the grammar interpretation is source-addressed to this token",
                )

    request_by_candidate: dict[str, list[GeometrySeededParseRequest]] = {}
    for request in geometry_requests:
        request_by_candidate.setdefault(request.geometry_candidate_id, []).append(request)

    geometry_specs: list[JointGeometrySpec] = []

    def add_geometry_spec(
        candidate_id: str,
        geometry_kind: str,
        geometry_status: str,
        source_observation_ids: Sequence[str],
        source_token_ids: Sequence[str],
        evidence_ids: Sequence[str],
        role: str,
        source_object: object | None = None,
    ) -> None:
        selected_tokens = tuple(sorted(
            set(source_token_ids).intersection(candidate_token_ids)
        ))
        selected_observations = tuple(sorted(set(source_observation_ids)))
        if not selected_tokens:
            return
        if source_object is not None:
            source_owner_path = getattr(source_object, "owner_path", ())
            if source_owner_path and _owner_key(source_owner_path) != _owner_key(candidate.owner_path):
                return
        region_ids, row_ids, coordinate_space = node_provenance(
            selected_observations, candidate.owner_path
        )
        geometry_specs.append({
            "candidate_id": candidate_id,
            "geometry_kind": geometry_kind,
            "status": geometry_status,
            "source_observation_ids": selected_observations,
            "source_token_ids": selected_tokens,
            "evidence_ids": tuple(sorted(set(evidence_ids))),
            "role": role,
            "source_object": source_object,
            "page_region_candidate_ids": region_ids,
            "row_hypothesis_ids": row_ids,
            "coordinate_space": coordinate_space,
        })

    for relation in relationship_graph.candidates:
        if _owner_key(relation.owner_path) != _owner_key(candidate.owner_path):
            continue
        observation_ids = (
            relation.source_observation_id,
            relation.target_observation_id,
            *relation.intervening_observation_ids,
        )
        token_ids = tuple(
            token_id for observation_id in observation_ids
            for token_id in observation_to_token_ids.get(observation_id, ())
        )
        add_geometry_spec(
            relation.candidate_id,
            "owner_relationship_candidate",
            "candidate",
            observation_ids,
            token_ids,
            (relation.candidate_id, *relation.intervening_observation_ids),
            "source_target",
            relation,
        )

    for relation in relationship_graph.page_geometry_candidates:
        if (
            relation.source_owner_attribution_status != "attributed"
            or relation.target_owner_attribution_status != "attributed"
            or _owner_key(relation.source_owner_path) != _owner_key(candidate.owner_path)
            or _owner_key(relation.target_owner_path) != _owner_key(candidate.owner_path)
        ):
            continue
        observation_ids = (
            relation.source_observation_id, relation.target_observation_id
        )
        token_ids = tuple(
            token_id for observation_id in observation_ids
            for token_id in observation_to_token_ids.get(observation_id, ())
        )
        add_geometry_spec(
            relation.candidate_id,
            "page_geometry_candidate",
            "candidate",
            observation_ids,
            token_ids,
            (relation.candidate_id,),
            "source_target",
            None,
        )

    owner_by_observation = {
        item.observation_id: item for item in relationship_graph.owner_attributions
    }
    for hypothesis in relationship_graph.row_hypotheses:
        if hypothesis.owner_scope != "single_owner":
            continue
        attributed = [
            owner_by_observation.get(item)
            for item in hypothesis.member_observation_ids
        ]
        if not attributed or any(
            item is None or item.status != "attributed" for item in attributed
        ):
            continue
        owner_keys = {_owner_key(item.owner_path) for item in attributed if item}
        if owner_keys != {_owner_key(candidate.owner_path)}:
            continue
        token_ids = tuple(
            token_id for observation_id in hypothesis.member_observation_ids
            for token_id in observation_to_token_ids.get(observation_id, ())
        )
        add_geometry_spec(
            hypothesis.hypothesis_id,
            "row_hypothesis",
            "ambiguous" if hypothesis.ambiguity_status == "competing_memberships" else "candidate",
            hypothesis.member_observation_ids,
            token_ids,
            (hypothesis.hypothesis_id,),
            "row_members",
            None,
        )

    for attachment in resolution_result.script_attachment_candidates:
        if _owner_key(attachment.owner_path) != _owner_key(candidate.owner_path):
            continue
        if not attachment.base_candidates:
            add_geometry_spec(
                attachment.candidate_id,
                "script_attachment_candidate",
                "unresolved",
                attachment.script_observation_ids,
                attachment.script_token_ids,
                (attachment.candidate_id,),
                "script_without_base",
                attachment,
            )
            continue
        for base in attachment.base_candidates:
            observation_ids = (*base.source_observation_ids, *attachment.script_observation_ids)
            token_ids = (*base.token_ids, *attachment.script_token_ids)
            add_geometry_spec(
                attachment.candidate_id,
                "script_attachment_candidate",
                attachment.disposition,
                observation_ids,
                token_ids,
                (
                    attachment.candidate_id,
                    *(
                        edge_id
                        for item in attachment.base_candidates
                        for edge_id in item.candidate_edge_ids
                    ),
                ),
                "base_script",
                attachment,
            )

    structure_by_node: dict[str, ResolvedNotationStructure] = {}
    for structure in resolution_result.structures:
        if (
            _owner_key(structure.owner_path) != _owner_key(candidate.owner_path)
            or not set(structure.component_token_ids).issubset(candidate_token_ids)
        ):
            continue
        node_id = add_node(
            kind="resolved_structure",
            identity={"structure_id": structure.structure_id},
            source_token_ids=structure.component_token_ids,
            source_observation_ids=structure.component_observation_ids,
            status="accepted",
            geometry_kind=structure.structure_kind,
            role="resolved_notation_structure",
            evidence_ids=(
                structure.structure_id,
                *structure.component_observation_ids,
                *structure.grammar_production_ids,
            ),
        )
        structure_by_node[node_id] = structure
        add_geometry_spec(
            structure.structure_id,
            f"resolved_{structure.structure_kind}",
            "accepted",
            structure.component_observation_ids,
            structure.component_token_ids,
            (structure.structure_id, *structure.grammar_production_ids),
            structure.structure_kind,
            structure,
        )

    structure_hypotheses = tuple(
        item for item in resolution_result.structure_hypotheses
        if (
            _owner_key(item.owner_path) == _owner_key(candidate.owner_path)
            and set(item.recursive_source_token_ids).issubset(candidate_token_ids)
        )
    )
    structure_hypothesis_node_ids: dict[str, str] = {}
    for hypothesis in structure_hypotheses:
        node_id = add_node(
            kind="structure_hypothesis",
            identity={
                "hypothesis_id": hypothesis.hypothesis_id,
                "hypothesis": hypothesis.model_dump(mode="json"),
            },
            source_token_ids=hypothesis.recursive_source_token_ids,
            source_observation_ids=hypothesis.source_observation_ids,
            status=hypothesis.disposition,
            geometry_kind=hypothesis.structure_kind,
            role="structure_hypothesis",
            evidence_ids=(
                hypothesis.hypothesis_id,
                *hypothesis.claim_ids,
                *hypothesis.evidence_edge_ids,
                *hypothesis.grammar_production_ids,
                *hypothesis.enumeration_report_ids,
            ),
            coordinate_space=hypothesis.coordinate_space,
        )
        structure_hypothesis_node_ids[hypothesis.hypothesis_id] = node_id

    hypotheses_by_id = {item.hypothesis_id: item for item in structure_hypotheses}
    marker_node_ids: dict[tuple[str, str], str] = {}
    for hypothesis in structure_hypotheses:
        source_node_id = structure_hypothesis_node_ids[hypothesis.hypothesis_id]
        for component in hypothesis.direct_components:
            target_node_id = (
                token_node_ids.get(component.reference_id)
                if component.reference_kind == "token"
                else structure_hypothesis_node_ids.get(component.reference_id)
            )
            if target_node_id is None:
                continue
            assignment_ids = tuple(
                assignment.assignment_id
                for assignment in hypothesis.role_assignments
                if assignment.component_id == component.reference_id
                and assignment.component_kind == component.reference_kind
                and assignment.role == component.role
                and assignment.ordinal == component.ordinal
                and assignment.disposition == "accepted"
            )
            add_edge(
                source_node_id,
                target_node_id,
                "direct_component_role",
                "satisfied",
                (
                    hypothesis.hypothesis_id,
                    component.reference_id,
                    *assignment_ids,
                ),
                f"directly owns role={component.role}, ordinal={component.ordinal}",
            )

        pending = [
            item.reference_id for item in hypothesis.direct_components
            if item.reference_kind == "child_hypothesis"
        ]
        descendants: set[str] = set()
        while pending:
            child_id = pending.pop()
            if child_id in descendants or child_id == hypothesis.hypothesis_id:
                continue
            child = hypotheses_by_id.get(child_id)
            if child is None:
                continue
            descendants.add(child_id)
            pending.extend(
                item.reference_id for item in child.direct_components
                if item.reference_kind == "child_hypothesis"
            )
        for descendant_id in sorted(descendants):
            target_node_id = structure_hypothesis_node_ids.get(descendant_id)
            if target_node_id is None:
                continue
            add_edge(
                source_node_id,
                target_node_id,
                "recursive_containment",
                "satisfied",
                (hypothesis.hypothesis_id, descendant_id),
                "derived descendant relation; direct ownership remains on component-role edges",
            )

        for marker in hypothesis.marker_role_references:
            if marker.source_token_id is not None:
                target_node_id = token_node_ids.get(marker.source_token_id)
            else:
                marker_key = (marker.source_observation_id, marker.role)
                target_node_id = marker_node_ids.get(marker_key)
                if target_node_id is None:
                    observation = observation_by_id.get(marker.source_observation_id)
                    target_node_id = add_node(
                        kind="geometry_candidate",
                        identity={
                            "marker_observation_id": marker.source_observation_id,
                            "marker_role": marker.role,
                            "geometry_evidence_id": marker.geometry_evidence_id,
                        },
                        source_token_ids=(),
                        source_observation_ids=(marker.source_observation_id,),
                        status=(
                            "candidate" if observation is not None
                            else "unresolved"
                        ),
                        geometry_kind=f"marker:{marker.role}",
                        role=marker.role,
                        evidence_ids=(
                            marker.source_observation_id,
                            *((marker.geometry_evidence_id,)
                              if marker.geometry_evidence_id else ()),
                        ),
                        coordinate_space=marker.coordinate_space,
                    )
                    marker_node_ids[marker_key] = target_node_id
            if target_node_id is not None:
                add_edge(
                    source_node_id,
                    target_node_id,
                    "marker_attachment",
                    "satisfied" if marker.consuming else "unknown",
                    (
                        marker.source_observation_id,
                        *((marker.source_token_id,)
                          if marker.source_token_id else ()),
                        *((marker.geometry_evidence_id,)
                          if marker.geometry_evidence_id else ()),
                    ),
                    f"marker role={marker.role}; consuming={marker.consuming}",
                )

    for decision in resolution_result.decisions:
        if _owner_key(decision.owner_path) != _owner_key(candidate.owner_path):
            continue
        decision_tokens = (*decision.source_token_ids, *decision.evidence_token_ids)
        decision_observations = (
            *decision.source_observation_ids,
            *decision.evidence_observation_ids,
        )
        add_geometry_spec(
            decision.decision_id,
            f"decision:{decision.structure_kind}",
            decision.disposition,
            decision_observations,
            decision_tokens,
            (decision.decision_id, *decision.candidate_edge_ids),
            "decision",
            decision,
        )

    # Requests are themselves source-addressed geometry hypotheses. Materialize
    # them even when no resolver-selected structure exists yet; this is the
    # geometry-to-syntax direction of the joint algorithm.
    for request in geometry_requests:
        if _owner_key(request.owner_path) != _owner_key(candidate.owner_path):
            continue
        request_status = (
            "candidate" if request.outcome in {"parsed", "no_match"}
            else "resource_limit_exceeded"
            if request.outcome == "resource_limit_exceeded"
            else "unresolved"
        )
        add_geometry_spec(
            request.geometry_candidate_id,
            request.geometry_kind,
            request_status,
            request.source_observation_ids,
            request.token_ids,
            (request.request_id,),
            request.component_role,
        )

    geometry_node_ids: list[str] = []
    geometry_node_to_candidate_id: dict[str, str] = {}
    geometry_node_to_spec: dict[str, JointGeometrySpec] = {}
    unprocessed = list(unprocessed_candidate_ids)
    resource_limited = False
    geometry_specs.sort(key=lambda item: (
        item["geometry_kind"],
        item["candidate_id"],
        item["role"],
        item["source_token_ids"],
    ))
    for spec in geometry_specs:
        if len(nodes_by_id) >= MAX_JOINT_GRAPH_NODES:
            resource_limited = True
            unprocessed.append(str(spec["candidate_id"]))
            continue
        candidate_id = spec["candidate_id"]
        geometry_kind = spec["geometry_kind"]
        spec_token_scope = set(spec["source_token_ids"])
        relevant_requests = tuple(
            item for item in request_by_candidate.get(candidate_id, ())
            if item.geometry_kind == geometry_kind
            and set(item.token_ids).issubset(spec_token_scope)
        )
        request_ids = tuple(item.request_id for item in relevant_requests)
        grammar_root_ids = tuple(
            stable_root_id
            for item in relevant_requests
            for stable_root_id, _parser_root_id
            in _geometry_root_identity_pairs(item)
        )
        node_id = add_node(
            kind="geometry_candidate",
            identity={
                "candidate_id": candidate_id,
                "geometry_kind": geometry_kind,
                "role": spec["role"],
            },
            source_token_ids=spec["source_token_ids"],
            source_observation_ids=spec["source_observation_ids"],
            status=spec["status"],
            geometry_kind=geometry_kind,
            role=spec["role"],
            evidence_ids=spec["evidence_ids"],
            parse_request_ids=request_ids,
            grammar_root_node_ids=grammar_root_ids,
            page_region_candidate_ids=spec["page_region_candidate_ids"],
            row_hypothesis_ids=spec["row_hypothesis_ids"],
            coordinate_space=spec["coordinate_space"],
        )
        geometry_node_ids.append(node_id)
        geometry_node_to_candidate_id[node_id] = candidate_id
        geometry_node_to_spec[node_id] = spec
        for token_id in spec["source_token_ids"]:
            token_node_id = token_node_ids.get(token_id)
            if token_node_id is not None:
                add_edge(
                    node_id,
                    token_node_id,
                    "geometry_token_membership",
                    "satisfied",
                    (candidate_id, str(token_id)),
                    "the geometry candidate explicitly references this source token",
                )

    script_reports_by_id = {
        item.report_id: item for item in resolution_result.enumeration_reports
    }
    for attachment in resolution_result.script_attachment_candidates:
        if (
            _owner_key(attachment.owner_path) != _owner_key(candidate.owner_path)
            or not set(attachment.script_token_ids).issubset(candidate_token_ids)
        ):
            continue
        source_geometry_nodes = tuple(
            node_id for node_id, candidate_id in geometry_node_to_candidate_id.items()
            if candidate_id == attachment.candidate_id
        )
        for report_id in attachment.enumeration_report_ids:
            report = script_reports_by_id.get(report_id)
            if report is None or report.complete:
                continue
            frontier_node_id = add_node(
                kind="geometry_candidate",
                identity={
                    "report_id": report.report_id,
                    "next_unprocessed_candidate_key": report.next_unprocessed_candidate_key,
                },
                source_token_ids=attachment.script_token_ids,
                source_observation_ids=attachment.script_observation_ids,
                status="resource_limit_exceeded",
                geometry_kind="enumeration_frontier",
                role=report.producer_id,
                evidence_ids=(report.report_id,),
            )
            for source_node_id in source_geometry_nodes:
                add_edge(
                    source_node_id,
                    frontier_node_id,
                    "enumeration_frontier",
                    "unknown",
                    (report.report_id,),
                    "script base enumeration retained a prefix and an exact unprocessed frontier",
                )

    represented_geometry_candidate_ids = set(geometry_node_to_candidate_id.values())
    request_grammar_nodes: dict[tuple[str, str], str] = {}
    represented_request_ids = {
        request_id
        for node in nodes_by_id.values()
        for request_id in node.parse_request_ids
    }
    for request in geometry_requests:
        if (
            request.geometry_candidate_id not in represented_geometry_candidate_ids
            or request.request_id not in represented_request_ids
            or _owner_key(request.owner_path) != _owner_key(candidate.owner_path)
            or not set(request.token_ids).issubset(candidate_token_ids)
        ):
            continue
        production_ids = tuple(sorted({
            str(production_id)
            for alternative in request.parse_alternatives
            for production_id in alternative.get("production_ids", ())
        }))
        for stable_root_id, parser_root_id in _geometry_root_identity_pairs(
            request
        ):
            if len(nodes_by_id) >= MAX_JOINT_GRAPH_NODES:
                resource_limited = True
                unprocessed.append(request.geometry_candidate_id)
                break
            grammar_node_id = add_node(
                kind="grammar_root",
                identity={
                    "request_id": request.request_id,
                    "grammar_root_node_id": stable_root_id,
                },
                source_token_ids=request.token_ids,
                source_observation_ids=request.source_observation_ids,
                status=(
                    "ambiguous"
                    if request.outcome == "parsed" and len(request.parse_alternatives) > 1
                    else "recognized" if request.outcome == "parsed"
                    else "resource_limit_exceeded" if request.outcome == "resource_limit_exceeded"
                    else "unresolved"
                ),
                role=f"geometry_component:{request.component_role}",
                evidence_ids=(request.request_id, *production_ids, parser_root_id),
                grammar_root_node_ids=(stable_root_id,),
                page_region_candidate_ids=request.page_region_candidate_ids,
                row_hypothesis_ids=request.row_hypothesis_ids,
                coordinate_space=request.coordinate_space,
            )
            request_grammar_nodes[(request.request_id, stable_root_id)] = grammar_node_id
            for token_id in request.token_ids:
                token_node_id = token_node_ids.get(token_id)
                if token_node_id is not None:
                    add_edge(
                        grammar_node_id,
                        token_node_id,
                        "grammar_token_membership",
                        "satisfied",
                        (request.request_id, token_id),
                        "the geometry-seeded grammar root is source-addressed to this component token",
                    )

    for geometry_node_id in geometry_node_ids:
        spec = geometry_node_to_spec[geometry_node_id]
        source_object = spec.get("source_object")
        candidate_id = geometry_node_to_candidate_id[geometry_node_id]
        for structure_node_id, structure in structure_by_node.items():
            if (
                candidate_id == structure.structure_id
                or (
                    source_object is not None
                    and getattr(source_object, "structure_kind", None)
                    == structure.structure_kind
                    and bool(
                        set(getattr(source_object, "notation_candidate_ids", ())).intersection(
                            {
                                structure.notation_candidate_id,
                                *structure.notation_candidate_ids,
                            }
                        )
                    )
                )
            ):
                add_edge(
                    geometry_node_id,
                    structure_node_id,
                    "geometry_structure_resolution",
                    "satisfied",
                    (candidate_id, structure.structure_id),
                    "the neutral geometry hypothesis is linked to the resolver's source-addressed accepted structure",
                )

    for geometry_node_id in geometry_node_ids:
        geometry_node = nodes_by_id[geometry_node_id]
        geometry_tokens = set(geometry_node.source_token_ids)
        for interpretation in interpretations:
            grammar_node_id = grammar_node_ids.get(interpretation.interpretation_id)
            if grammar_node_id is None:
                continue
            overlap = geometry_tokens.intersection(interpretation.source_token_ids)
            if not overlap:
                continue
            add_edge(
                geometry_node_id,
                grammar_node_id,
                "geometry_parse_overlap",
                "unknown",
                tuple(sorted(overlap)),
                "shared source tokens identify a candidate interaction, not a semantic role assignment",
            )
        for request in geometry_requests:
            if request.geometry_candidate_id != geometry_node_to_candidate_id.get(
                geometry_node_id
            ):
                continue
            if not set(request.token_ids).issubset(geometry_tokens):
                continue
            for stable_root_id, _parser_root_id in _geometry_root_identity_pairs(
                request
            ):
                request_node_id = request_grammar_nodes.get(
                    (request.request_id, stable_root_id)
                )
                if request_node_id is None:
                    continue
                add_edge(
                    geometry_node_id,
                    request_node_id,
                    "geometry_parse_overlap",
                    "unknown",
                    (request.request_id, *request.token_ids),
                    "a bounded geometry component produced a grammar root; role acceptance remains a separate constraint",
                )

    for structure_node_id, structure_object in structure_by_node.items():
        structure = structure_object
        for interpretation in interpretations:
            grammar_node_id = grammar_node_ids.get(interpretation.interpretation_id)
            if grammar_node_id is None:
                continue
            production_match = bool(
                set(structure.grammar_production_ids).intersection(
                    interpretation.grammar_production_ids
                )
            )
            token_match = set(structure.component_token_ids).issubset(
                set(interpretation.source_token_ids)
            )
            disposition = "satisfied" if production_match and token_match else "unknown"
            add_edge(
                structure_node_id,
                grammar_node_id,
                "structure_grammar_compatibility",
                disposition,
                (
                    structure.structure_id,
                    *structure.grammar_production_ids,
                    *interpretation.grammar_production_ids,
                ),
                (
                    "accepted geometry structure and grammar production share exact source scope"
                    if disposition == "satisfied"
                    else "accepted geometry structure is retained as an alternative without a matching grammar root"
                ),
            )

    edges = list(edges_by_id.values())
    if len(edges) > MAX_JOINT_GRAPH_EDGES:
        resource_limited = True
        edges = sorted(edges, key=lambda item: item.edge_id)[:MAX_JOINT_GRAPH_EDGES]
        unprocessed.extend(
            item.geometry_candidate_id
            for item in geometry_requests
            if item.request_id not in {
                request_id
                for node in nodes_by_id.values()
                for request_id in node.parse_request_ids
            }
        )
    nodes = tuple(sorted(nodes_by_id.values(), key=lambda item: item.node_id))
    edge_tuple = tuple(sorted(edges, key=lambda item: item.edge_id))
    unprocessed_tuple = tuple(sorted(set(unprocessed)))
    graph_payload = {
        "archive_id": candidate_set.archive_id,
        "source_index_sha256": candidate_set.source_index_sha256,
        "page_number": candidate_set.page_number,
        "owner_path": [item.model_dump(mode="json") for item in owner_path],
        "source_token_ids": sorted(candidate_token_ids),
        "nodes": [item.model_dump(mode="json") for item in nodes],
        "edges": [item.model_dump(mode="json") for item in edge_tuple],
        "unprocessed_candidate_ids": list(unprocessed_tuple),
        "resource_limit_exceeded": resource_limited,
        "rule_version": RECONSTRUCTION_RULE_VERSION,
    }
    return NotationJointGraph(
        graph_id=_digest(graph_payload),
        archive_id=candidate_set.archive_id,
        source_index_sha256=candidate_set.source_index_sha256,
        page_number=candidate_set.page_number,
        owner_path=owner_path,
        source_token_ids=tuple(sorted(candidate_token_ids)),
        nodes=nodes,
        edges=edge_tuple,
        unprocessed_candidate_ids=unprocessed_tuple,
        resource_limit_exceeded=resource_limited,
        rule_version=RECONSTRUCTION_RULE_VERSION,
    )


def _make_artifact(
    candidate: NotationCandidate,
    *,
    spatial_map: PageSpatialMap,
    candidate_set: NotationCandidateSet,
    relationship_graph: NotationRelationshipGraph,
    resolution_result: NotationResolutionResult,
    extra_requests: Sequence[GeometrySeededParseRequest],
    unprocessed_candidate_ids: Sequence[str],
) -> NotationArtifact:
    observations_by_id = {
        item.observation_id: item for item in spatial_map.observations
    }
    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}
    candidate_tokens = candidate_tokens_for(candidate, tokens_by_id)
    references_by_token = {
        token.token_id: _source_references((token,), observations_by_id)
        for token in candidate_tokens
    }
    neutral_geometry_ids = {
        item.candidate_id for item in resolution_result.script_attachment_candidates
        if set(item.script_token_ids).intersection(candidate.token_ids)
        or any(set(base.token_ids).intersection(candidate.token_ids) for base in item.base_candidates)
    }
    geometry_script_token_ids = {
        token_id
        for item in resolution_result.script_attachment_candidates
        if _owner_key(item.owner_path) == _owner_key(candidate.owner_path)
        for token_id in item.script_token_ids
        if token_id in candidate.token_ids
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
            geometry_script_token_ids=geometry_script_token_ids,
            resolved_script_structures=resolved_script_structures,
            alternative_index=index,
        )
        for index, alternative in enumerate(unique_alternatives)
    )
    if len(interpretations) > 1:
        status = "ambiguous"
    elif interpretations:
        status = interpretations[0].status
    elif candidate.outcome == "recognized":
        # A candidate-level coverage claim is not an expression interpretation.
        # Do not publish a recognized canonical artifact without a typed root.
        status = "insufficient_evidence"
    else:
        status = candidate.outcome
    joint_graph = _build_joint_graph(
        candidate,
        spatial_map=spatial_map,
        candidate_tokens=candidate_tokens,
        candidate_set=candidate_set,
        relationship_graph=relationship_graph,
        resolution_result=resolution_result,
        interpretations=interpretations,
        geometry_requests=extra_requests,
        unprocessed_candidate_ids=unprocessed_candidate_ids,
    )
    represented_request_ids = {
        request_id
        for node in joint_graph.nodes
        for request_id in node.parse_request_ids
    }
    geometry_parse_roots = _build_geometry_parse_roots(
        extra_requests,
        candidate_tokens=candidate_tokens,
        references_by_token=references_by_token,
        represented_request_ids=represented_request_ids,
    )
    graph_observation_ids = tuple(
        observation_id
        for node in joint_graph.nodes
        for observation_id in node.source_observation_ids
    )
    source_references = _source_references(
        candidate_tokens,
        observations_by_id,
        additional_observation_ids=graph_observation_ids,
    )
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
        "geometry_parse_roots": [
            item.model_dump(mode="json") for item in geometry_parse_roots
        ],
        "joint_graph": joint_graph.model_dump(mode="json"),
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
        geometry_parse_roots=geometry_parse_roots,
        joint_graph=joint_graph,
        projection=NotationProjection(
            status="succeeded" if source_text else "not_requested",
            plain_text=source_text or None,
        ),
        producer_versions={
            "reconstruction": RECONSTRUCTION_RULE_VERSION,
            "candidate": candidate.rule_version,
            "token": TOKEN_RULE_VERSION,
            "grammar": candidate.grammar_version,
            "parser": candidate.parser_version,
            "relationship": relationship_version(spatial_map, candidate_set),
            "resolver": resolution_result.rule_version,
            "joint_graph": RECONSTRUCTION_RULE_VERSION,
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
    spatial_map: PageSpatialMap,
    relationship_graph: NotationRelationshipGraph,
    candidate_set: NotationCandidateSet,
    resolution_result: NotationResolutionResult,
) -> tuple[GeometrySeedSpec, ...]:
    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}
    observation_to_tokens: dict[str, list[str]] = {}
    for token in candidate_set.tokens:
        for observation_id in token.source_observation_ids:
            observation_to_tokens.setdefault(observation_id, []).append(token.token_id)

    def observations_for_tokens(token_ids: Sequence[str]) -> tuple[str, ...]:
        return tuple(sorted({
            observation_id
            for token_id in token_ids
            if token_id in tokens_by_id
            for observation_id in tokens_by_id[token_id].source_observation_ids
        }))

    owner_by_observation = {
        item.observation_id: item for item in relationship_graph.owner_attributions
    }
    observation_by_id = {
        item.observation_id: item for item in spatial_map.observations
    }
    region_references_by_observation: dict[
        str, list[NotationPageRegionReference]
    ] = {}
    for observation_id, reference in relationship_graph.observation_page_regions:
        region_references_by_observation.setdefault(observation_id, []).append(reference)
    row_by_id = {
        item.hypothesis_id: item for item in relationship_graph.row_hypotheses
    }
    row_ids_by_observation: dict[str, set[str]] = {}
    for row in relationship_graph.row_hypotheses:
        for observation_id in row.member_observation_ids:
            row_ids_by_observation.setdefault(observation_id, set()).add(
                row.hypothesis_id
            )
    eligible_row_cache: dict[
        tuple[str, tuple[tuple[str, str], ...]], bool
    ] = {}

    def row_is_seedable(
        row_id: str,
        expected_owner: tuple[tuple[str, str], ...],
        coordinate_space: str,
    ) -> bool:
        cache_key = (row_id, expected_owner)
        cached = eligible_row_cache.get(cache_key)
        if cached is not None:
            row = row_by_id.get(row_id)
            return bool(cached and row is not None and row.coordinate_space == coordinate_space)
        row = row_by_id.get(row_id)
        eligible = bool(
            row is not None
            and row.owner_scope == "single_owner"
            and row.coordinate_space == coordinate_space
            and all(
                (attribution := owner_by_observation.get(member_id)) is not None
                and attribution.status == "attributed"
                and _owner_key(attribution.owner_path) == expected_owner
                and (observation := observation_by_id.get(member_id)) is not None
                and observation.coordinate_space == coordinate_space
                for member_id in row.member_observation_ids
            )
        )
        eligible_row_cache[cache_key] = eligible
        return eligible

    specs: list[GeometrySeedSpec] = []
    seen: set[tuple[object, ...]] = set()

    def add(
        candidate_id: str,
        geometry_kind: str,
        owner_path: Sequence[NotationOwnerReference],
        component_role: str,
        observation_ids: Sequence[str],
        token_ids: Sequence[str] | None = None,
        coordinate_space: str | None = None,
    ) -> None:
        selected_token_ids = tuple(sorted(
            set(token_ids or (
                token_id
                for observation_id in observation_ids
                for token_id in observation_to_tokens.get(observation_id, ())
            )),
            key=lambda token_id: (
                tokens_by_id[token_id].source_order_start, token_id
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
        observation_tuple = tuple(sorted(
            set(observation_ids).union(observations_for_tokens(selected_token_ids))
        ))
        expected_owner = _owner_key(owner_path)
        candidate_observations = tuple(
            observation_by_id.get(observation_id)
            for observation_id in observation_tuple
        )
        selected_attributions = [
            owner_by_observation.get(observation_id)
            for observation_id in observation_tuple
        ]
        if any(
            observation is None
            or attribution is None
            or attribution.status != "attributed"
            or _owner_key(attribution.owner_path) != expected_owner
            for observation, attribution in zip(
                candidate_observations, selected_attributions, strict=True
            )
        ):
            return
        selected_observations = tuple(
            observation for observation in candidate_observations
            if observation is not None
        )
        if any(item.coordinate_space is None for item in selected_observations):
            return
        coordinate_spaces = {
            item.coordinate_space for item in selected_observations
            if item.coordinate_space is not None
        }
        if len(coordinate_spaces) != 1:
            return
        observed_coordinate_space = next(iter(coordinate_spaces))
        if coordinate_space is not None and coordinate_space != observed_coordinate_space:
            return
        coordinate_space = observed_coordinate_space
        page_region_candidate_ids = tuple(sorted({
            reference.region_candidate_id
            for observation_id in observation_tuple
            for reference in region_references_by_observation.get(observation_id, ())
        }))
        eligible_row_ids: set[str] = set()
        for observation_id in observation_tuple:
            for row_id in row_ids_by_observation.get(observation_id, ()):
                if row_is_seedable(row_id, expected_owner, coordinate_space):
                    eligible_row_ids.add(row_id)
        row_hypothesis_ids = tuple(sorted(eligible_row_ids))
        key = (
            candidate_id, geometry_kind, component_role,
            expected_owner, coordinate_space, page_region_candidate_ids,
            row_hypothesis_ids, selected_token_ids, observation_tuple,
        )
        if key in seen:
            return
        seen.add(key)
        specs.append({
            "candidate_id": candidate_id,
            "geometry_kind": geometry_kind,
            "owner_path": tuple(owner_path),
            "component_role": component_role,
            "coordinate_space": coordinate_space,
            "page_region_candidate_ids": page_region_candidate_ids,
            "row_hypothesis_ids": row_hypothesis_ids,
            "source_observation_ids": observation_tuple,
            "token_ids": selected_token_ids,
        })

    for candidate in relationship_graph.candidates:
        if (
            candidate.coordinate_space is None
            or candidate.candidate_basis == "provider_sequence"
        ):
            continue
        add(
            candidate.candidate_id,
            "owner_relationship_candidate",
            candidate.owner_path,
            "source",
            (candidate.source_observation_id,),
            coordinate_space=candidate.coordinate_space,
        )
        add(
            candidate.candidate_id,
            "owner_relationship_candidate",
            candidate.owner_path,
            "target",
            (candidate.target_observation_id,),
            coordinate_space=candidate.coordinate_space,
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
            "page_geometry_candidate",
            candidate.source_owner_path,
            "source",
            (candidate.source_observation_id,),
            coordinate_space=candidate.coordinate_space,
        )
        add(
            candidate.candidate_id,
            "page_geometry_candidate",
            candidate.source_owner_path,
            "target",
            (candidate.target_observation_id,),
            coordinate_space=candidate.coordinate_space,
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
                coordinate_space=hypothesis.coordinate_space,
            )

    for candidate in resolution_result.script_attachment_candidates:
        if not candidate.base_candidates:
            continue
        for base in candidate.base_candidates:
            add(
                candidate.candidate_id,
                "script_attachment_candidate",
                candidate.owner_path,
                "base",
                base.source_observation_ids,
                base.token_ids,
                coordinate_space=candidate.coordinate_space,
            )
            add(
                candidate.candidate_id,
                "script_attachment_candidate",
                candidate.owner_path,
                "script",
                candidate.script_observation_ids,
                candidate.script_token_ids,
                coordinate_space=candidate.coordinate_space,
            )
            add(
                candidate.candidate_id,
                "script_attachment_candidate",
                candidate.owner_path,
                "attachment",
                (*base.source_observation_ids, *candidate.script_observation_ids),
                (*base.token_ids, *candidate.script_token_ids),
                coordinate_space=candidate.coordinate_space,
            )

    # Geometry-first fraction operand hypotheses. A source-attributed drawing
    # stroke plus neutral cross-line projection edges can seed exact text
    # intervals before a complete notation parse or accepted fraction exists.
    observations_by_id = {
        item.observation_id: item for item in spatial_map.observations
    }
    attribution_by_id = {
        item.observation_id: item for item in relationship_graph.owner_attributions
    }
    projection_targets_by_bar: dict[str, set[str]] = {}
    for edge in relationship_graph.candidates:
        if edge.relationship_kind != "cross_line_projection_overlap":
            continue
        source = observations_by_id.get(edge.source_observation_id)
        target = observations_by_id.get(edge.target_observation_id)
        if (
            source is None
            or target is None
            or source.kind != "drawing_component"
            or source.attributes.get("provider_component_kind") != "l"
            or target.kind != "text_character"
        ):
            continue
        projection_targets_by_bar.setdefault(source.observation_id, set()).add(
            target.observation_id
        )

    for bar_id, projected_observation_ids in sorted(
        projection_targets_by_bar.items()
    ):
        bar = observations_by_id.get(bar_id)
        attribution = attribution_by_id.get(bar_id)
        if (
            bar is None
            or attribution is None
            or attribution.status != "attributed"
            or bar.bounds is None
            or bar.coordinate_space is None
        ):
            continue
        bar_y = (bar.bounds[1] + bar.bounds[3]) / 2
        projected_by_role: dict[str, list[NotationToken]] = {
            "numerator": [],
            "denominator": [],
        }
        for token in candidate_set.tokens:
            if (
                _owner_key(token.owner_path) != _owner_key(attribution.owner_path)
                or token.text.isspace()
            ):
                continue
            members = [
                observations_by_id[item]
                for item in token.source_observation_ids
                if item in observations_by_id
            ]
            if not members or not any(
                item.observation_id in projected_observation_ids
                for item in members
            ):
                continue
            if any(
                item.bounds is None or item.coordinate_space != bar.coordinate_space
                for item in members
            ):
                continue
            token_y0 = min(item.bounds[1] for item in members if item.bounds is not None)
            token_y1 = max(item.bounds[3] for item in members if item.bounds is not None)
            if token_y1 <= bar_y:
                projected_by_role["numerator"].append(token)
            elif token_y0 >= bar_y:
                projected_by_role["denominator"].append(token)

        # Keep each operand interval on its original provider line. Include
        # intervening tokens (including whitespace and punctuation) between
        # the projected members so the parser receives an exact source interval.
        for role, projected_tokens in projected_by_role.items():
            by_line: dict[tuple[int, ...], list[NotationToken]] = {}
            for token in projected_tokens:
                by_line.setdefault(token.source_order_start[:2], []).append(token)
            for line_key, line_members in sorted(by_line.items()):
                all_line_tokens = [
                    token for token in candidate_set.tokens
                    if (
                        _owner_key(token.owner_path) == _owner_key(attribution.owner_path)
                        and token.source_order_start[:2] == line_key
                    )
                ]
                lower = min(item.source_order_start for item in line_members)
                upper = max(item.source_order_end for item in line_members)
                interval_tokens = tuple(sorted(
                    (
                        item for item in all_line_tokens
                        if item.source_order_end >= lower
                        and item.source_order_start <= upper
                    ),
                    key=lambda item: (item.source_order_start, item.token_id),
                ))
                if not interval_tokens:
                    continue
                interval_token_ids = tuple(item.token_id for item in interval_tokens)
                candidate_id = _digest({
                    "geometry_kind": "fraction_bar_candidate",
                    "bar_observation_id": bar_id,
                    "owner_path": _owner_key(attribution.owner_path),
                    "component_role": role,
                    "line_key": line_key,
                    "token_ids": list(interval_token_ids),
                    "rule_version": RECONSTRUCTION_RULE_VERSION,
                })
                add(
                    candidate_id,
                    "fraction_bar_candidate",
                    attribution.owner_path,
                    role,
                    (bar_id, *(
                        observation_id
                        for item in interval_tokens
                        for observation_id in item.source_observation_ids
                    )),
                    interval_token_ids,
                )

    for structure in resolution_result.structures:
        if structure.structure_kind == "fraction":
            add(
                structure.structure_id,
                "resolved_fraction",
                structure.owner_path,
                "numerator",
                observations_for_tokens(structure.numerator_token_ids),
                structure.numerator_token_ids,
            )
            add(
                structure.structure_id,
                "resolved_fraction",
                structure.owner_path,
                "denominator",
                observations_for_tokens(structure.denominator_token_ids),
                structure.denominator_token_ids,
            )
        elif structure.structure_kind == "script_attachment":
            if structure.base_token_id and structure.script_token_id:
                add(
                    structure.structure_id,
                    "resolved_script_attachment",
                    structure.owner_path,
                    "base",
                    observations_for_tokens((structure.base_token_id,)),
                    (structure.base_token_id,),
                )
                add(
                    structure.structure_id,
                    "resolved_script_attachment",
                    structure.owner_path,
                    "script",
                    observations_for_tokens((structure.script_token_id,)),
                    (structure.script_token_id,),
                )

    priority = {
        "resolved_fraction": 0,
        "resolved_script_attachment": 0,
        "script_attachment_candidate": 1,
        "page_geometry_candidate": 2,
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


def _validated_geometry_parent_request(
    resolution_result: NotationResolutionResult,
    *,
    candidate_id: str,
    component_role: str,
    token_ids: tuple[str, ...],
    owner_path: Sequence[NotationOwnerReference],
) -> tuple[str, str, int, ParseComponentRole, NotationStructureComponentRole] | None:
    """Resolve one geometry seed through an accepted grammar-root hypothesis."""
    structure_roles: dict[str, NotationStructureComponentRole] = {
        "numerator": "fraction_numerator",
        "denominator": "fraction_denominator",
        "base": "script_base",
        "script": "script_operand_list",
    }
    structure_role = structure_roles.get(component_role)
    if structure_role is None:
        return None
    hypotheses_by_id = {
        item.hypothesis_id: item for item in resolution_result.structure_hypotheses
    }
    validations_by_id = {
        item.hypothesis_id: item for item in resolution_result.ownership_validations
    }
    matching_parents: list[
        tuple[NotationStructureHypothesis, SD05ProductionAdmission]
    ] = []
    for candidate_hypothesis in resolution_result.structure_hypotheses:
        if (
            candidate_hypothesis.origin_kind != "grammar_root"
            or candidate_hypothesis.root_production_id is None
            or candidate_hypothesis.completeness != "complete"
            or candidate_hypothesis.disposition in {"rejected", "ambiguous", "unsupported"}
            or _owner_key(candidate_hypothesis.owner_path) != _owner_key(owner_path)
            or validations_by_id.get(candidate_hypothesis.hypothesis_id) is None
            or validations_by_id[candidate_hypothesis.hypothesis_id].disposition != "valid"
        ):
            continue
        parent_entry = SD05_PRODUCTION_ADMISSION.get(candidate_hypothesis.root_production_id)
        if parent_entry is None:
            continue
        referenced_tokens: set[str] = set()
        for component in candidate_hypothesis.direct_components:
            if component.role != structure_role:
                continue
            if component.reference_kind == "token":
                referenced_tokens.update(component.source_token_ids)
            else:
                child = hypotheses_by_id.get(component.reference_id)
                child_validation = (
                    validations_by_id.get(child.hypothesis_id) if child is not None else None
                )
                if child is not None and child_validation is not None and child_validation.disposition == "valid":
                    referenced_tokens.update(child.recursive_source_token_ids)
        if set(token_ids) == referenced_tokens:
            matching_parents.append((candidate_hypothesis, parent_entry))
    if len(matching_parents) != 1:
        return None
    hypothesis, parent = matching_parents[0]
    requests = tuple(
        item for item in parent.authorized_component_requests
        if item[1] == "child" and item[2] == structure_role
    )
    if len(requests) != 1:
        return None
    rhs_index, _position_kind, _structure_role, parse_role = requests[0]
    if parse_role not in parent.allowed_parse_component_roles:
        return None
    return (
        hypothesis.hypothesis_id,
        parent.production_id,
        rhs_index,
        parse_role,
        structure_role,
    )


def reconstruct_notation_jointly(
    spatial_map: PageSpatialMap,
    relationship_graph: NotationRelationshipGraph,
    candidate_set: NotationCandidateSet,
    resolution_result: NotationResolutionResult,
    *,
    policy_context: NotationPolicyContext,
    policy_manifest: NotationPolicyManifest,
    max_geometry_seeded_parse_requests: int = MAX_GEOMETRY_SEEDED_PARSE_REQUESTS,
    max_geometry_seeded_parse_tokens: int = MAX_GEOMETRY_SEEDED_PARSE_TOKENS,
) -> JointNotationReconstructionResult:
    """Join independent syntax and geometry hypotheses under bounded constraints.

    The ordinary owner-line Earley results remain available. Owner-scoped and
    page-wide geometry hypotheses additionally seed bounded parse requests over
    exact text components (including source/target, row-member, fraction operand,
    and script base/script intervals). The owner-bounded graph links those roots
    to source tokens and neutral or resolved geometry nodes without treating
    geometric overlap as semantic acceptance. Unqualified script measurements
    remain unknown and cannot be promoted to accepted attachments.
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
    if (
        policy_context.archive_id != spatial_map.archive_id
        or policy_context.source_index_sha256 != spatial_map.source_index_sha256
        or policy_context.page_number != spatial_map.page_number
        or policy_context.relationship_graph_id != relationship_graph.graph_id
        or policy_context.manifest_sha256 != policy_manifest.manifest_sha256
        or resolution_result.policy_context_digest != policy_context.context_digest
        or resolution_result.policy_manifest_sha256 != policy_manifest.manifest_sha256
    ):
        raise ValueError("joint reconstruction must reuse the exact resolver policy context and manifest")
    require_global_resolution_scope(relationship_graph)

    # Geometry candidates are generated independently of grammar. Each neutral
    # script attachment candidate seeds one exact base+script interval per base
    # alternative; no proximity threshold or nearest-base selection is added here.
    requests: list[GeometrySeededParseRequest] = []
    unprocessed: list[str] = [
        item.candidate_id
        for item in resolution_result.script_attachment_candidates
        if not item.base_candidates
    ]
    limited = False
    geometry_request_budget_exceeded = False
    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}
    for seed in _geometry_seed_specs(
        spatial_map, relationship_graph, candidate_set, resolution_result
    ):
        candidate_id = str(seed["candidate_id"])
        geometry_kind = str(seed["geometry_kind"])
        component_role = str(seed["component_role"])
        owner_path = tuple(seed["owner_path"])
        token_ids = tuple(seed["token_ids"])
        source_observation_ids = tuple(seed["source_observation_ids"])
        if len(requests) >= max_geometry_seeded_parse_requests or (
            len(token_ids) > max_geometry_seeded_parse_tokens
        ):
            limited = True
            geometry_request_budget_exceeded = True
            unprocessed.append(candidate_id)
            continue
        selected = tuple(tokens_by_id[item] for item in token_ids)
        if any(
            _owner_key(item.owner_path) != _owner_key(owner_path)
            for item in selected
        ):
            unprocessed.append(candidate_id)
            continue
        parent_request = _validated_geometry_parent_request(
            resolution_result,
            candidate_id=candidate_id,
            component_role=component_role,
            token_ids=token_ids,
            owner_path=owner_path,
        )
        if parent_request is None:
            request_identity = {
                "geometry_candidate_id": candidate_id,
                "geometry_kind": geometry_kind,
                "component_role": component_role,
                "token_ids": list(token_ids),
                "owner_path": [
                    {"element_id": item.element_id, "element_type": item.element_type}
                    for item in owner_path
                ],
                "admission_context": "geometry_component",
                "admission_unavailable": "accepted_exact_grammar_parent_missing",
                "grammar_version": GRAMMAR_VERSION,
                "convention_profile_version": CONVENTION_PROFILE_VERSION,
                "manifest_version": MANIFEST_VERSION,
                "admission_registry_version": PRODUCTION_ADMISSION_VERSION,
                "rhs_role_map_version": RHS_ROLE_MAP_VERSION,
                "materializer_version": MATERIALIZER_VERSION,
                "parser_version": PARSER_VERSION,
                "rule_version": RECONSTRUCTION_RULE_VERSION,
            }
            requests.append(GeometrySeededParseRequest(
                request_id=_digest(request_identity),
                geometry_candidate_id=candidate_id,
                owner_path=owner_path,
                page_region_candidate_ids=tuple(seed["page_region_candidate_ids"]),
                row_hypothesis_ids=tuple(seed["row_hypothesis_ids"]),
                coordinate_space=str(seed["coordinate_space"]),
                token_ids=token_ids,
                outcome="unavailable",
                component_role=component_role,  # type: ignore[arg-type]
                geometry_kind=geometry_kind,
                source_observation_ids=source_observation_ids,
                reason="exact accepted grammar-root parent and RHS role are unavailable",
            ))
            continue
        (
            parent_hypothesis_id,
            parent_production_id,
            parent_rhs_index,
            parse_component_role,
            structure_component_role,
        ) = parent_request
        request_identity = {
            "geometry_candidate_id": candidate_id,
            "geometry_kind": geometry_kind,
            "component_role": component_role,
            "owner_path": [
                {"element_id": item.element_id, "element_type": item.element_type}
                for item in owner_path
            ],
            "coordinate_space": seed["coordinate_space"],
            "page_region_candidate_ids": list(seed["page_region_candidate_ids"]),
            "row_hypothesis_ids": list(seed["row_hypothesis_ids"]),
            "source_observation_ids": list(source_observation_ids),
            "token_ids": list(token_ids),
            "admission_context": "geometry_component",
            "parse_component_role": parse_component_role,
            "structure_component_role": structure_component_role,
            "parent_hypothesis_id": parent_hypothesis_id,
            "parent_production_id": parent_production_id,
            "parent_rhs_index": parent_rhs_index,
            "grammar_version": GRAMMAR_VERSION,
            "convention_profile_version": CONVENTION_PROFILE_VERSION,
            "manifest_version": MANIFEST_VERSION,
            "admission_registry_version": PRODUCTION_ADMISSION_VERSION,
            "rhs_role_map_version": RHS_ROLE_MAP_VERSION,
            "materializer_version": MATERIALIZER_VERSION,
            "parser_version": PARSER_VERSION,
            "rule_version": RECONSTRUCTION_RULE_VERSION,
        }
        try:
            grammar = parse_notation_tokens(
                selected,
                admission_context="geometry_component",
                parse_component_role=parse_component_role,
                structure_component_role=structure_component_role,
                parent_hypothesis_id=parent_hypothesis_id,
                parent_production_id=parent_production_id,
                parent_rhs_index=parent_rhs_index,
            )
            alternatives = tuple(
                parse_alternative_dict(item) for item in grammar.alternatives
            )
            outcome = (
                "resource_limit_exceeded" if grammar.limit_exceeded
                else "parsed" if alternatives else "no_match"
            )
            requests.append(GeometrySeededParseRequest(
                request_id=_digest(request_identity),
                geometry_candidate_id=candidate_id,
                owner_path=owner_path,
                page_region_candidate_ids=tuple(seed["page_region_candidate_ids"]),
                row_hypothesis_ids=tuple(seed["row_hypothesis_ids"]),
                coordinate_space=str(seed["coordinate_space"]),
                token_ids=token_ids,
                outcome=outcome,  # type: ignore[arg-type]
                parse_alternatives=alternatives,
                grammar_root_node_ids=tuple(
                    item.root_node_id for item in grammar.alternatives
                    if item.root_node_id
                ),
                admission_context="geometry_component",
                parse_component_role=parse_component_role,
                structure_component_role=structure_component_role,
                parent_hypothesis_id=parent_hypothesis_id,
                parent_production_id=parent_production_id,
                parent_rhs_index=parent_rhs_index,
                grammar_limit_events=grammar.limit_events,
                component_role=component_role,  # type: ignore[arg-type]
                geometry_kind=geometry_kind,
                source_observation_ids=source_observation_ids,
                reason=(
                    "bounded parser reached ordered resource limits: "
                    + ", ".join(item.limit_name for item in grammar.limit_events)
                    if grammar.limit_exceeded
                    else f"shared SD-05 grammar parsed geometry component {geometry_kind}/{component_role}"
                    if alternatives
                    else f"geometry component {geometry_kind}/{component_role} has no complete grammar alternative"
                ),
            ))
            limited = limited or grammar.limit_exceeded
        except Exception as error:
            requests.append(GeometrySeededParseRequest(
                request_id=_digest({
                    **request_identity,
                    "error": type(error).__name__,
                }),
                geometry_candidate_id=candidate_id,
                owner_path=owner_path,
                page_region_candidate_ids=tuple(seed["page_region_candidate_ids"]),
                row_hypothesis_ids=tuple(seed["row_hypothesis_ids"]),
                coordinate_space=str(seed["coordinate_space"]),
                token_ids=token_ids,
                outcome="unavailable",
                component_role=component_role,  # type: ignore[arg-type]
                geometry_kind=geometry_kind,
                source_observation_ids=source_observation_ids,
                reason=f"geometry component parse unavailable: {type(error).__name__}",
            ))

    request_tuple = tuple(sorted(requests, key=lambda item: item.request_id))
    artifacts = tuple(
        _make_artifact(
            candidate,
            spatial_map=spatial_map,
            candidate_set=candidate_set,
            relationship_graph=relationship_graph,
            resolution_result=resolution_result,
            extra_requests=request_tuple,
            unprocessed_candidate_ids=tuple(sorted(set(unprocessed))),
        )
        for candidate in sorted(candidate_set.candidates, key=lambda item: item.candidate_id)
    )
    joint_graph_budget_exceeded = any(
        item.joint_graph is not None and item.joint_graph.resource_limit_exceeded
        for item in artifacts
    )
    region_coverage_reasons = set(
        relationship_graph.scope_qualification.region_coverage_reasons
    )
    if geometry_request_budget_exceeded or joint_graph_budget_exceeded:
        region_coverage_reasons.add("region_hypothesis_budget_exhausted")
    region_coverage_disposition = (
        "unavailable"
        if relationship_graph.scope_qualification.region_coverage_disposition == "unavailable"
        else "partial" if region_coverage_reasons else "complete"
    )
    payload = {
        "archive_id": spatial_map.archive_id,
        "source_index_sha256": spatial_map.source_index_sha256,
        "page_number": spatial_map.page_number,
        "relationship_graph_id": relationship_graph.graph_id,
        "candidate_set_id": candidate_set.candidate_set_id,
        "resolution_id": resolution_result.resolution_id,
        "policy_context_digest": policy_context.context_digest,
        "policy_manifest_sha256": policy_manifest.manifest_sha256,
        "effective_policy_digests": list(resolution_result.effective_policy_digests),
        "region_coverage_disposition": region_coverage_disposition,
        "region_coverage_reasons": sorted(region_coverage_reasons),
        "drawing_owner_bindings": [
            item.model_dump(mode="json")
            for item in relationship_graph.drawing_owner_bindings
        ],
        "artifacts": [item.artifact_id for item in artifacts],
        "requests": [item.request_id for item in request_tuple],
        "unprocessed": sorted(set(unprocessed)),
        "limited": limited or joint_graph_budget_exceeded,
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
        policy_context_digest=policy_context.context_digest,
        policy_manifest_sha256=policy_manifest.manifest_sha256,
        effective_policy_digests=resolution_result.effective_policy_digests,
        region_coverage_disposition=region_coverage_disposition,
        region_coverage_reasons=tuple(sorted(region_coverage_reasons)),
        drawing_owner_bindings=relationship_graph.drawing_owner_bindings,
        artifacts=artifacts,
        geometry_seeded_parse_requests=request_tuple,
        unprocessed_geometry_candidate_ids=tuple(sorted(set(unprocessed))),
        resource_limit_exceeded=(
            limited or joint_graph_budget_exceeded
        ),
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
