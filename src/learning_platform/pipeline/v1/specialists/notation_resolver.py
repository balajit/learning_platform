"""Neutral notation attachment candidates and bounded typed structure rules."""
from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Literal, cast

from pydantic import BaseModel, ConfigDict, Field, model_validator

from learning_platform.models.v1.notation import (
    CandidateClaimCoverage,
    NotationEnumerationReport,
    NotationMarkerRole,
    NotationMarkerRoleReference,
    NotationOwnerReference,
)
from learning_platform.pipeline.v1.specialists.notation_candidates import (
    PRIME_MARK_MULTIPLICITIES,
    NotationCandidate,
    NotationCandidateSet,
    NotationToken,
)
from learning_platform.pipeline.v1.specialists.notation_claims import NotationClaimStageResult
from learning_platform.pipeline.v1.specialists.notation_evidence import (
    PageSpatialMap,
    SpatialObservation,
)
from learning_platform.pipeline.v1.specialists.notation_grammar import (
    SD05_PRODUCTION_ADMISSION,
    ComponentListKind,
    NotationStructureComponentRole,
    NotationStructureKind,
    RhsRolePosition,
)
from learning_platform.pipeline.v1.specialists.notation_policy import (
    EffectiveMathPolicy,
    NotationPolicyContext,
    NotationPolicyManifest,
    ThresholdAdjudicationRecord,
    resolve_effective_math_policy,
)
from learning_platform.pipeline.v1.specialists.notation_relationships import (
    NotationRelationshipCandidate,
    NotationRelationshipGraph,
    notation_owner_key,
    require_global_resolution_scope,
)

RESOLVER_PRODUCER = "notation_resolver"
RESOLVER_RULE_VERSION = "1.21"
_MAX_NEUTRAL_BASE_ALTERNATIVES = 256
_SCRIPT_RELEVANT_PRODUCTIONS = frozenset({
    production_id
    for production_id, entry in SD05_PRODUCTION_ADMISSION.items()
    if any(position.role in {
        "script_base", "script_operand", "script_operand_list",
        "prescript_operand_list", "prime_base", "atom_count_script",
    } for position in entry.rhs_role_map.positions)
} | {
    "sd05.expression.power.v1",
    "sd05.expression.power.unary_tighter.v1",
    "sd05.function.power_application.v1",
})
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
    source_order_relation: Literal["before_script", "after_script"] = "before_script"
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
    script_marker_token_ids: tuple[str, ...] = ()
    position: Literal["raised", "lowered"] | None = None
    vertical_role: Literal["upper", "lower"] | None = None
    vertical_role_basis: Literal[
        "explicit_marker", "unicode_script", "geometry_only", "unresolved",
    ] = "unresolved"
    script_slot_kind: Literal["single", "paired", "unresolved"] = "single"
    coordinate_space: str | None = None
    writing_direction: tuple[float, float] | None = None
    writing_mode: int | None = None
    disposition: Literal["candidate", "ambiguous", "unresolved"]
    measurement_status: Literal["unqualified"] = "unqualified"
    base_candidates: tuple[NeutralScriptBaseCandidate, ...] = Field(
        default=(), max_length=_MAX_NEUTRAL_BASE_ALTERNATIVES
    )
    enumeration_report_ids: tuple[str, ...] = ()
    rule_id: str = Field(min_length=1)
    reason: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_attachment_candidate(self) -> NeutralScriptAttachmentCandidate:
        if len(set(self.script_token_ids)) != len(self.script_token_ids):
            raise ValueError("neutral script token references must be unique")
        if len(set(self.script_observation_ids)) != len(self.script_observation_ids):
            raise ValueError("neutral script observation references must be unique")
        if len(set(self.script_marker_token_ids)) != len(self.script_marker_token_ids):
            raise ValueError("neutral script marker references must be unique")
        if len(set(self.enumeration_report_ids)) != len(self.enumeration_report_ids):
            raise ValueError("neutral script enumeration report references must be unique")
        if tuple(sorted(self.enumeration_report_ids)) != self.enumeration_report_ids:
            raise ValueError("neutral script enumeration report references must be sorted")
        if any(len(item) != 64 for item in self.enumeration_report_ids):
            raise ValueError("neutral script enumeration report references must be SHA-256 identities")
        if self.vertical_role_basis in {"explicit_marker", "unicode_script"}:
            if self.vertical_role is None:
                raise ValueError("exact lexical script evidence requires its vertical role")
            if self.vertical_role_basis == "explicit_marker" and not self.script_marker_token_ids:
                raise ValueError("explicit script roles require their exact marker token IDs")
        elif self.vertical_role is not None:
            raise ValueError("unqualified geometric evidence cannot assign a vertical role")
        if self.script_slot_kind == "paired" and not (
            len(self.script_token_ids) > 1 or len(self.script_marker_token_ids) > 1
        ):
            raise ValueError("paired script slots require multiple source-backed operands or markers")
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
    enumeration_reports: tuple[NotationEnumerationReport, ...] = ()
    structure_hypotheses: tuple[NotationStructureHypothesis, ...] = ()
    ownership_validations: tuple[StructureOwnershipValidationResult, ...] = ()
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
        report_ids = [item.report_id for item in self.enumeration_reports]
        hypothesis_ids = [item.hypothesis_id for item in self.structure_hypotheses]
        validation_ids = [item.hypothesis_id for item in self.ownership_validations]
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
        if len(report_ids) != len(set(report_ids)):
            raise ValueError("notation resolution contains duplicate enumeration report identities")
        if tuple(sorted(self.enumeration_reports, key=lambda item: item.report_id)) != self.enumeration_reports:
            raise ValueError("notation resolution enumeration reports must be sorted")
        reports_by_id = {item.report_id: item for item in self.enumeration_reports}
        for candidate in self.script_attachment_candidates:
            if any(item not in reports_by_id for item in candidate.enumeration_report_ids):
                raise ValueError("neutral script candidate references an unknown enumeration report")
            if any(
                not reports_by_id[item].complete
                for item in candidate.enumeration_report_ids
            ) and candidate.disposition != "unresolved":
                raise ValueError("incomplete script candidate enumeration cannot be resolved")
            if candidate.enumeration_report_ids:
                if any(
                    reports_by_id[item].emitted_candidate_ids
                    != tuple(base.candidate_id for base in candidate.base_candidates)
                    for item in candidate.enumeration_report_ids
                ):
                    raise ValueError("script enumeration reports must exactly match retained base alternatives")
        if len(hypothesis_ids) != len(set(hypothesis_ids)):
            raise ValueError("notation resolution contains duplicate structure hypotheses")
        if len(validation_ids) != len(set(validation_ids)):
            raise ValueError("notation resolution contains duplicate ownership validation results")
        if set(validation_ids) != set(hypothesis_ids):
            raise ValueError("every structure hypothesis requires exactly one ownership validation")
        validations_by_id = {item.hypothesis_id: item for item in self.ownership_validations}
        hypotheses_by_projection_id = {
            item.projected_structure_id: item
            for item in self.structure_hypotheses
            if item.projected_structure_id is not None
        }
        if any(
            structure.structure_id not in hypotheses_by_projection_id
            or validations_by_id[
                hypotheses_by_projection_id[structure.structure_id].hypothesis_id
            ].disposition != "valid"
            for structure in self.structures
        ):
            raise ValueError("accepted structure projections require valid ownership")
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


StructureComponentRole = NotationStructureComponentRole
StructureKindName = NotationStructureKind
StructureOriginKind = Literal["grammar_root", "source_synthesis"]
ComponentReferenceKind = Literal["token", "child_hypothesis"]
AssignmentComponentKind = Literal["token", "child_hypothesis", "marker_bundle"]
OwnershipDisposition = Literal["valid", "invalid", "incomplete"]
OwnershipViolationCode = Literal[
    "schema_mismatch",
    "role_cardinality_violation",
    "disallowed_child_kind",
    "duplicate_direct_reference",
    "duplicate_direct_token_owner",
    "multiple_child_parents",
    "leaf_overlap",
    "owner_mismatch",
    "coordinate_mismatch",
    "claim_coverage_incomplete",
    "active_cycle",
    "missing_child",
    "enumeration_incomplete",
]


@dataclass(frozen=True, slots=True)
class StructureKindSchema:
    structure_kind: StructureKindName
    component_list_kind: ComponentListKind | None
    origin_kind: StructureOriginKind
    structure_rule_id: str
    allowed_component_roles: tuple[StructureComponentRole, ...]
    required_role_cardinality: tuple[
        tuple[StructureComponentRole, int, int, tuple[ComponentReferenceKind, ...]], ...
    ]
    allowed_child_structure_kinds: tuple[StructureKindName, ...]
    required_marker_roles: tuple[tuple[str, int, int], ...]


STRUCTURE_KIND_SCHEMA_VERSION = "notation-structure-kinds-v6"
_COMPOSITE_EXPRESSION_CHILD_KINDS: tuple[StructureKindName, ...] = (
    "expression",
    "fence",
    "nary_expression",
    "power",
    "function_application",
    "prime_qualified_expression",
    "script_cluster",
)
STRUCTURE_KIND_SCHEMAS: Mapping[
    tuple[StructureKindName, str | None, StructureOriginKind, str],
    StructureKindSchema,
] = MappingProxyType({
    (
        "fraction", None, "source_synthesis",
        "m2.fraction.geometry_hypothesis.v1",
    ): StructureKindSchema(
        structure_kind="fraction",
        origin_kind="source_synthesis",
        structure_rule_id="m2.fraction.geometry_hypothesis.v1",
        component_list_kind=None,
        allowed_component_roles=("fraction_numerator", "fraction_denominator"),
        required_role_cardinality=(
            ("fraction_numerator", 1, 1, ("token", "child_hypothesis")),
            ("fraction_denominator", 1, 1, ("token", "child_hypothesis")),
        ),
        allowed_child_structure_kinds=("fraction", "script_cluster"),
        required_marker_roles=(("fraction_bar", 1, 1),),
    ),
    (
        "script_cluster", None, "source_synthesis",
        "m2.script.attachment_hypothesis.v1",
    ): StructureKindSchema(
        structure_kind="script_cluster",
        origin_kind="source_synthesis",
        structure_rule_id="m2.script.attachment_hypothesis.v1",
        component_list_kind=None,
        allowed_component_roles=("script_base", "script_operand"),
        required_role_cardinality=(
            ("script_base", 1, 1, ("token", "child_hypothesis")),
            ("script_operand", 1, 64, ("token", "child_hypothesis")),
        ),
        allowed_child_structure_kinds=("fraction", "script_cluster"),
        required_marker_roles=(
            ("script_upper_marker", 0, 64),
            ("script_lower_marker", 0, 64),
            ("prescript_anchor_open", 0, 1),
            ("prescript_anchor_close", 0, 1),
        ),
    ),
    (
        "script_cluster", None, "grammar_root",
        "sd05.expression.script_attachment.postfix_list.v1",
    ): StructureKindSchema(
        structure_kind="script_cluster",
        origin_kind="grammar_root",
        structure_rule_id="sd05.expression.script_attachment.postfix_list.v1",
        component_list_kind=None,
        allowed_component_roles=("script_base", "script_operand_list"),
        required_role_cardinality=(
            ("script_base", 1, 1, ("token", "child_hypothesis")),
            ("script_operand_list", 1, 1, ("child_hypothesis",)),
        ),
        allowed_child_structure_kinds=(
            "component_list", *_COMPOSITE_EXPRESSION_CHILD_KINDS,
        ),
        required_marker_roles=(),
    ),
    (
        "script_cluster", None, "grammar_root",
        "sd05.expression.script_attachment.unary_postfix_list.v1",
    ): StructureKindSchema(
        structure_kind="script_cluster",
        origin_kind="grammar_root",
        structure_rule_id="sd05.expression.script_attachment.unary_postfix_list.v1",
        component_list_kind=None,
        allowed_component_roles=("script_base", "script_operand_list"),
        required_role_cardinality=(
            ("script_base", 1, 1, ("child_hypothesis",)),
            ("script_operand_list", 1, 1, ("child_hypothesis",)),
        ),
        allowed_child_structure_kinds=(
            "component_list", *_COMPOSITE_EXPRESSION_CHILD_KINDS,
        ),
        required_marker_roles=(),
    ),
    (
        "script_cluster", None, "grammar_root",
        "notation.expression.script_attachment.after_prime.v1",
    ): StructureKindSchema(
        structure_kind="script_cluster",
        origin_kind="grammar_root",
        structure_rule_id="notation.expression.script_attachment.after_prime.v1",
        component_list_kind=None,
        allowed_component_roles=("script_base", "script_operand_list"),
        required_role_cardinality=(
            ("script_base", 1, 1, ("child_hypothesis",)),
            ("script_operand_list", 1, 1, ("child_hypothesis",)),
        ),
        allowed_child_structure_kinds=("component_list", "prime_qualified_expression"),
        required_marker_roles=(),
    ),
    (
        "prime_qualified_expression", None, "grammar_root",
        "notation.prime.postfix.v1",
    ): StructureKindSchema(
        structure_kind="prime_qualified_expression",
        origin_kind="grammar_root",
        structure_rule_id="notation.prime.postfix.v1",
        component_list_kind=None,
        allowed_component_roles=("prime_base",),
        required_role_cardinality=(
            ("prime_base", 1, 1, ("token", "child_hypothesis")),
        ),
        allowed_child_structure_kinds=_COMPOSITE_EXPRESSION_CHILD_KINDS,
        required_marker_roles=(("prime_marker", 1, 4),),
    ),
    (
        "expression", None, "grammar_root",
        "sd05.lexical.identifier_alternative.v1",
    ): StructureKindSchema(
        structure_kind="expression",
        origin_kind="grammar_root",
        structure_rule_id="sd05.lexical.identifier_alternative.v1",
        component_list_kind=None,
        allowed_component_roles=("identifier",),
        required_role_cardinality=(
            ("identifier", 1, 1, ("token",)),
        ),
        allowed_child_structure_kinds=(),
        required_marker_roles=(),
    ),
    (
        "fence", None, "grammar_root", "sd05.expression.grouped.v1",
    ): StructureKindSchema(
        structure_kind="fence",
        origin_kind="grammar_root",
        structure_rule_id="sd05.expression.grouped.v1",
        component_list_kind=None,
        allowed_component_roles=("general_expression",),
        required_role_cardinality=(
            ("general_expression", 1, 1, ("child_hypothesis",)),
        ),
        allowed_child_structure_kinds=_COMPOSITE_EXPRESSION_CHILD_KINDS,
        required_marker_roles=(
            ("delimiter_open", 1, 1),
            ("delimiter_close", 1, 1),
        ),
    ),
    (
        "fence", None, "grammar_root", "sd05.expression.grouped.bracket.v1",
    ): StructureKindSchema(
        structure_kind="fence",
        origin_kind="grammar_root",
        structure_rule_id="sd05.expression.grouped.bracket.v1",
        component_list_kind=None,
        allowed_component_roles=("general_expression",),
        required_role_cardinality=(
            ("general_expression", 1, 1, ("child_hypothesis",)),
        ),
        allowed_child_structure_kinds=_COMPOSITE_EXPRESSION_CHILD_KINDS,
        required_marker_roles=(
            ("delimiter_open", 1, 1),
            ("delimiter_close", 1, 1),
        ),
    ),
    (
        "nary_expression", None, "grammar_root",
        "sd05.expression.additive.binary.v1",
    ): StructureKindSchema(
        structure_kind="nary_expression",
        origin_kind="grammar_root",
        structure_rule_id="sd05.expression.additive.binary.v1",
        component_list_kind=None,
        allowed_component_roles=("additive_left_operand", "additive_right_operand"),
        required_role_cardinality=(
            ("additive_left_operand", 1, 1, ("child_hypothesis",)),
            ("additive_right_operand", 1, 1, ("child_hypothesis",)),
        ),
        allowed_child_structure_kinds=_COMPOSITE_EXPRESSION_CHILD_KINDS,
        required_marker_roles=(
            ("additive_operator", 1, 1),
        ),
    ),
    (
        "nary_expression", None, "grammar_root",
        "sd05.expression.additive.binary.right.v1",
    ): StructureKindSchema(
        structure_kind="nary_expression",
        origin_kind="grammar_root",
        structure_rule_id="sd05.expression.additive.binary.right.v1",
        component_list_kind=None,
        allowed_component_roles=("additive_left_operand", "additive_right_operand"),
        required_role_cardinality=(
            ("additive_left_operand", 1, 1, ("child_hypothesis",)),
            ("additive_right_operand", 1, 1, ("child_hypothesis",)),
        ),
        allowed_child_structure_kinds=_COMPOSITE_EXPRESSION_CHILD_KINDS,
        required_marker_roles=(
            ("additive_operator", 1, 1),
        ),
    ),
    (
        "function_application", None, "grammar_root",
        "sd05.function.application.v1",
    ): StructureKindSchema(
        structure_kind="function_application",
        origin_kind="grammar_root",
        structure_rule_id="sd05.function.application.v1",
        component_list_kind=None,
        allowed_component_roles=("function_name", "function_argument_list"),
        required_role_cardinality=(
            ("function_name", 1, 1, ("token",)),
            ("function_argument_list", 1, 1, ("child_hypothesis",)),
        ),
        allowed_child_structure_kinds=("component_list",),
        required_marker_roles=(
            ("delimiter_open", 1, 1),
            ("delimiter_close", 1, 1),
        ),
    ),
    (
        "function_application", None, "grammar_root",
        "sd05.function.application.ambiguous.v1",
    ): StructureKindSchema(
        structure_kind="function_application",
        origin_kind="grammar_root",
        structure_rule_id="sd05.function.application.ambiguous.v1",
        component_list_kind=None,
        allowed_component_roles=("identifier", "function_argument_list"),
        required_role_cardinality=(
            ("identifier", 1, 1, ("token",)),
            ("function_argument_list", 1, 1, ("child_hypothesis",)),
        ),
        allowed_child_structure_kinds=("component_list",),
        required_marker_roles=(
            ("delimiter_open", 1, 1),
            ("delimiter_close", 1, 1),
        ),
    ),
    (
        "function_application", None, "grammar_root",
        "notation.function.application.prime.v1",
    ): StructureKindSchema(
        structure_kind="function_application",
        origin_kind="grammar_root",
        structure_rule_id="notation.function.application.prime.v1",
        component_list_kind=None,
        allowed_component_roles=("function_name", "function_argument_list"),
        required_role_cardinality=(
            ("function_name", 1, 1, ("child_hypothesis",)),
            ("function_argument_list", 1, 1, ("child_hypothesis",)),
        ),
        allowed_child_structure_kinds=("component_list", "prime_qualified_expression"),
        required_marker_roles=(
            ("delimiter_open", 1, 1),
            ("delimiter_close", 1, 1),
        ),
    ),
    (
        "component_list", "function_argument_list", "grammar_root",
        "sd05.function.argument_list.single.v1",
    ): StructureKindSchema(
        structure_kind="component_list",
        origin_kind="grammar_root",
        structure_rule_id="sd05.function.argument_list.single.v1",
        component_list_kind="function_argument_list",
        allowed_component_roles=("function_argument",),
        required_role_cardinality=(
            ("function_argument", 1, 1, ("child_hypothesis",)),
        ),
        allowed_child_structure_kinds=_COMPOSITE_EXPRESSION_CHILD_KINDS,
        required_marker_roles=(),
    ),
    (
        "component_list", "function_argument_list", "grammar_root",
        "sd05.function.argument_list.pair.v1",
    ): StructureKindSchema(
        structure_kind="component_list",
        origin_kind="grammar_root",
        structure_rule_id="sd05.function.argument_list.pair.v1",
        component_list_kind="function_argument_list",
        allowed_component_roles=("function_argument",),
        required_role_cardinality=(
            ("function_argument", 2, 2, ("child_hypothesis",)),
        ),
        allowed_child_structure_kinds=_COMPOSITE_EXPRESSION_CHILD_KINDS,
        required_marker_roles=(("argument_separator", 1, 1),),
    ),
    (
        "component_list", "function_argument_list", "grammar_root",
        "sd05.function.argument_list.nary.v1",
    ): StructureKindSchema(
        structure_kind="component_list",
        origin_kind="grammar_root",
        structure_rule_id="sd05.function.argument_list.nary.v1",
        component_list_kind="function_argument_list",
        allowed_component_roles=("function_argument_list", "function_argument"),
        required_role_cardinality=(
            ("function_argument_list", 1, 1, ("child_hypothesis",)),
            ("function_argument", 1, 1, ("child_hypothesis",)),
        ),
        allowed_child_structure_kinds=(
            "component_list", *_COMPOSITE_EXPRESSION_CHILD_KINDS,
        ),
        required_marker_roles=(("argument_separator", 1, 1),),
    ),
    (
        "component_list", "script_operand_list", "grammar_root",
        "sd05.script_operand_list.single.v1",
    ): StructureKindSchema(
        structure_kind="component_list",
        origin_kind="grammar_root",
        structure_rule_id="sd05.script_operand_list.single.v1",
        component_list_kind="script_operand_list",
        allowed_component_roles=("script_operand",),
        required_role_cardinality=(
            ("script_operand", 1, 1, ("token",)),
        ),
        allowed_child_structure_kinds=(),
        required_marker_roles=(
            ("script_upper_marker", 0, 1),
            ("script_lower_marker", 0, 1),
        ),
    ),
    (
        "component_list", "script_operand_list", "grammar_root",
        "sd05.script_operand_list.recursive.v1",
    ): StructureKindSchema(
        structure_kind="component_list",
        origin_kind="grammar_root",
        structure_rule_id="sd05.script_operand_list.recursive.v1",
        component_list_kind="script_operand_list",
        allowed_component_roles=("script_operand_list", "script_operand"),
        required_role_cardinality=(
            ("script_operand_list", 1, 1, ("child_hypothesis",)),
            ("script_operand", 1, 1, ("token",)),
        ),
        allowed_child_structure_kinds=("component_list",),
        required_marker_roles=(
            ("script_upper_marker", 0, 1),
            ("script_lower_marker", 0, 1),
        ),
    ),
})

_COMPOSITE_EXPRESSION_PRODUCTION_KINDS: Mapping[str, StructureKindName] = MappingProxyType({
    "sd05.primary.number.v1": "expression",
    "sd05.expression.adjacent.identifier.v1": "expression",
    "sd05.expression.adjacent.number.v1": "expression",
    "sd05.expression.multiplicative.v1": "nary_expression",
    "sd05.expression.multiplicative.division.right.v1": "nary_expression",
    "sd05.expression.juxtaposition.standard.v1": "nary_expression",
    "sd05.expression.juxtaposition.v1": "nary_expression",
    "sd05.expression.power.v1": "power",
    "sd05.expression.power.unary_tighter.v1": "power",
    "sd05.expression.unary.v1": "expression",
    "sd05.expression.unary.tight_prefix.v1": "expression",
})


def _composite_expression_schema(
    production_id: str,
    structure_kind: StructureKindName,
) -> StructureKindSchema:
    admission = SD05_PRODUCTION_ADMISSION[production_id]
    positions = admission.rhs_role_map.positions
    components = tuple(
        item for item in positions if item.position_kind in {"token", "child"}
    )
    markers = tuple(
        item for item in positions if item.position_kind == "marker"
    )
    return StructureKindSchema(
        structure_kind=structure_kind,
        origin_kind="grammar_root",
        structure_rule_id=production_id,
        component_list_kind=None,
        allowed_component_roles=tuple(
            cast("StructureComponentRole", item.role) for item in components
        ),
        required_role_cardinality=tuple((
            cast("StructureComponentRole", item.role),
            1,
            1,
            ("token",) if (
                item.position_kind == "token"
                or item.child_component_kind == "role_only_projection"
            ) else ("child_hypothesis",),
        ) for item in components),
        allowed_child_structure_kinds=(
            () if not any(item.position_kind == "child" for item in components)
            else _COMPOSITE_EXPRESSION_CHILD_KINDS
        ),
        required_marker_roles=tuple((item.role, 1, 1) for item in markers),
    )


STRUCTURE_KIND_SCHEMAS = MappingProxyType({
    **STRUCTURE_KIND_SCHEMAS,
    **{
        (structure_kind, None, "grammar_root", production_id):
            _composite_expression_schema(production_id, structure_kind)
        for production_id, structure_kind
        in _COMPOSITE_EXPRESSION_PRODUCTION_KINDS.items()
    },
})


def _rhs_role_entries_for_exact_roles(
    exact_production_id: str,
    expected: tuple[tuple[str, str, str | None, str | None], ...],
) -> tuple[RhsRolePosition, ...] | None:
    admission = SD05_PRODUCTION_ADMISSION.get(exact_production_id)
    if admission is None:
        return None
    positions = admission.rhs_role_map.positions
    actual = tuple((
        item.position_kind,
        item.role,
        item.child_component_kind,
        item.parse_component_role,
    ) for item in positions)
    if actual != expected:
        return None
    return positions


def _rhs_positions_for_exact_roles(
    exact_production_id: str,
    expected: tuple[tuple[str, str, str | None, str | None], ...],
) -> dict[str, int] | None:
    positions = _rhs_role_entries_for_exact_roles(exact_production_id, expected)
    if positions is None:
        return None
    return {item.role: item.rhs_index for item in positions}


_FUNCTION_ARGUMENT_LIST_ROLE_EXPECTATIONS: Mapping[
    str, tuple[tuple[str, str, str | None, str | None], ...]
] = MappingProxyType({
    "sd05.function.argument_list.single.v1": (
        ("child", "function_argument", "child_hypothesis", "function_argument"),
    ),
    "sd05.function.argument_list.pair.v1": (
        ("child", "function_argument", "child_hypothesis", "function_argument"),
        ("marker", "argument_separator", None, None),
        ("child", "function_argument", "child_hypothesis", "function_argument"),
    ),
    "sd05.function.argument_list.nary.v1": (
        ("child", "function_argument_list", "child_hypothesis", "function_argument_list"),
        ("marker", "argument_separator", None, None),
        ("child", "function_argument", "child_hypothesis", "function_argument"),
    ),
})


def _function_argument_list_role_positions(
    exact_production_id: str,
) -> tuple[RhsRolePosition, ...] | None:
    expected = _FUNCTION_ARGUMENT_LIST_ROLE_EXPECTATIONS.get(exact_production_id)
    if expected is None:
        return None
    return _rhs_role_entries_for_exact_roles(exact_production_id, expected)


class NotationDirectComponentReference(BaseModel):
    """Authoritative direct consuming ownership of one token or child hypothesis."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    role: StructureComponentRole
    ordinal: int | None = Field(default=None, ge=0)
    reference_kind: ComponentReferenceKind
    reference_id: str = Field(min_length=1)
    source_token_ids: tuple[str, ...] = ()
    source_observation_ids: tuple[str, ...] = ()
    claim_coverage: tuple[CandidateClaimCoverage, ...] = ()
    consuming: Literal[True] = True

    @model_validator(mode="after")
    def validate_direct_reference(self) -> NotationDirectComponentReference:
        if self.reference_kind == "token":
            if (
                len(self.reference_id) != 64
                or self.source_token_ids != (self.reference_id,)
                or not self.source_observation_ids
            ):
                raise ValueError("direct token references require exact token and observation lineage")
        elif self.source_token_ids or self.source_observation_ids or self.claim_coverage:
            raise ValueError("direct child references cannot copy descendant token or claim coverage")
        if len(set(self.source_observation_ids)) != len(self.source_observation_ids):
            raise ValueError("direct component source observations must be unique")
        coverage_keys = [(item.candidate_id, item.claim_id) for item in self.claim_coverage]
        if len(coverage_keys) != len(set(coverage_keys)):
            raise ValueError("direct component claim coverage references must be unique")
        return self


class NotationComponentRoleAssignment(BaseModel):
    """A candidate/adjudication assignment; only accepted assignments consume."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    assignment_id: str = Field(min_length=64, max_length=64)
    component_id: str = Field(min_length=1)
    component_kind: AssignmentComponentKind
    role: StructureComponentRole
    ordinal: int | None = Field(default=None, ge=0)
    disposition: Literal["accepted", "ambiguous", "unresolved", "rejected"]
    evidence_edge_ids: tuple[str, ...] = ()
    measurement_ids: tuple[str, ...] = ()
    threshold_adjudication_ids: tuple[str, ...] = ()
    reason_codes: tuple[str, ...] = ()
    policy_digest: str | None = Field(default=None, min_length=64, max_length=64)

    @model_validator(mode="after")
    def validate_assignment(self) -> NotationComponentRoleAssignment:
        if len(set(self.evidence_edge_ids)) != len(self.evidence_edge_ids):
            raise ValueError("component assignment evidence edges must be unique")
        if tuple(sorted(set(self.reason_codes))) != self.reason_codes:
            raise ValueError("component assignment reason codes must be unique and sorted")
        return self


class NotationStructureHypothesis(BaseModel):
    """Typed structure alternative with authoritative direct ownership records."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    hypothesis_id: str = Field(min_length=64, max_length=64)
    projected_structure_id: str | None = Field(default=None, min_length=64, max_length=64)
    structure_kind: StructureKindName
    component_list_kind: ComponentListKind | None = None
    completeness: Literal["complete", "partial"] = "complete"
    missing_role_reason_codes: tuple[str, ...] = ()
    origin_kind: StructureOriginKind
    root_production_id: str | None = None
    grammar_root_node_id: str | None = None
    synthesis_rule_id: str | None = None
    structure_kind_schema_version: str = STRUCTURE_KIND_SCHEMA_VERSION
    structure_family_id: str
    archive_id: str = Field(min_length=64, max_length=64)
    source_index_sha256: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    coordinate_space: str | None = None
    owner_path: tuple[NotationOwnerReference, ...] = Field(min_length=1)
    direct_components: tuple[NotationDirectComponentReference, ...] = ()
    role_assignments: tuple[NotationComponentRoleAssignment, ...] = ()
    marker_role_references: tuple[NotationMarkerRoleReference, ...] = ()
    marker_observation_ids: tuple[str, ...] = ()
    direct_operand_token_ids: tuple[str, ...] = ()
    direct_marker_token_ids: tuple[str, ...] = ()
    recursive_source_token_ids: tuple[str, ...] = ()
    source_observation_ids: tuple[str, ...] = ()
    claim_ids: tuple[str, ...] = ()
    evidence_edge_ids: tuple[str, ...] = ()
    grammar_candidate_ids: tuple[str, ...] = ()
    grammar_production_ids: tuple[str, ...] = ()
    enumeration_report_ids: tuple[str, ...] = ()
    disposition: Literal[
        "candidate", "accepted", "rejected", "ambiguous", "unresolved", "unsupported",
    ] = "candidate"
    reason_codes: tuple[str, ...] = ()
    rule_version: str = RESOLVER_RULE_VERSION

    def identity_payload(self) -> dict[str, object]:
        return {
            key: value for key, value in self.model_dump(mode="json").items()
            if key != "hypothesis_id"
        }

    @model_validator(mode="after")
    def validate_hypothesis(self) -> NotationStructureHypothesis:
        if self.structure_kind_schema_version != STRUCTURE_KIND_SCHEMA_VERSION:
            raise ValueError("structure hypothesis uses an unknown schema registry version")
        if self.origin_kind == "grammar_root":
            if not self.root_production_id or not self.grammar_root_node_id or self.synthesis_rule_id:
                raise ValueError("grammar-root hypotheses require exact grammar identities only")
        elif self.root_production_id or self.grammar_root_node_id or not self.synthesis_rule_id:
            raise ValueError("source-synthesis hypotheses require one registered synthesis rule")
        if (self.structure_kind == "component_list") != (
            self.component_list_kind is not None
        ):
            raise ValueError("component-list hypotheses require exactly one list kind")
        if self.completeness == "complete" and self.missing_role_reason_codes:
            raise ValueError("complete structure hypotheses cannot have missing-role reasons")
        if tuple(sorted(set(self.missing_role_reason_codes))) != self.missing_role_reason_codes:
            raise ValueError("missing-role reason codes must be unique and sorted")
        expected_direct_tokens = tuple(
            token_id for item in self.direct_components
            if item.reference_kind == "token"
            for token_id in item.source_token_ids
        )
        if self.direct_operand_token_ids != expected_direct_tokens:
            raise ValueError("direct operand tokens must be the ordered direct-token projection")
        expected_marker_tokens = tuple(dict.fromkeys(
            item.source_token_id for item in self.marker_role_references
            if item.consuming and item.source_token_id is not None
        ))
        if self.direct_marker_token_ids != expected_marker_tokens:
            raise ValueError("direct marker tokens must be the ordered consuming-marker projection")
        expected_marker_observations = tuple(sorted({
            item.source_observation_id for item in self.marker_role_references
        }))
        if self.marker_observation_ids != expected_marker_observations:
            raise ValueError("marker observations must be the sorted marker-reference projection")
        if len(set(self.source_observation_ids)) != len(self.source_observation_ids):
            raise ValueError("structure source observations must be unique")
        if tuple(sorted(set(self.claim_ids))) != self.claim_ids:
            raise ValueError("structure claim IDs must be unique and sorted")
        if len(set(self.enumeration_report_ids)) != len(self.enumeration_report_ids):
            raise ValueError("structure enumeration reports must be unique")
        if tuple(sorted(self.enumeration_report_ids)) != self.enumeration_report_ids:
            raise ValueError("structure enumeration reports must be sorted")
        if _digest(self.identity_payload()) != self.hypothesis_id:
            raise ValueError("structure hypothesis identity does not match its contents")
        return self


class StructureOwnershipViolation(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    code: OwnershipViolationCode
    hypothesis_id: str = Field(min_length=64, max_length=64)
    component_role: StructureComponentRole | None = None
    reference_id: str | None = None
    related_hypothesis_id: str | None = Field(default=None, min_length=64, max_length=64)


class StructureOwnershipValidationResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    hypothesis_id: str = Field(min_length=64, max_length=64)
    disposition: OwnershipDisposition
    recursive_source_token_ids: tuple[str, ...] = ()
    violations: tuple[StructureOwnershipViolation, ...] = ()
    reason_codes: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_ownership_result(self) -> StructureOwnershipValidationResult:
        if tuple(sorted(set(self.reason_codes))) != self.reason_codes:
            raise ValueError("ownership reason codes must be unique and sorted")
        if tuple(sorted(
            self.violations,
            key=lambda item: (
                item.code, item.component_role or "", item.reference_id or "",
                item.related_hypothesis_id or "",
            ),
        )) != self.violations:
            raise ValueError("ownership violations must be deterministically sorted")
        if self.disposition == "valid" and (self.violations or self.reason_codes):
            raise ValueError("valid ownership cannot retain violations or reasons")
        if self.disposition == "invalid" and not self.violations:
            raise ValueError("invalid ownership requires at least one violation")
        if self.disposition == "incomplete" and not self.reason_codes:
            raise ValueError("incomplete ownership requires an explicit reason")
        return self


NotationResolutionResult.model_rebuild()


def _digest(payload: object) -> str:
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _p3_claims_by_candidate(
    claim_stage_result: NotationClaimStageResult | None,
    spatial_map: PageSpatialMap,
    candidate_set: NotationCandidateSet,
) -> dict[str, object] | None:
    if claim_stage_result is None:
        return None
    if (
        claim_stage_result.archive_id != spatial_map.archive_id
        or claim_stage_result.source_index_sha256 != spatial_map.source_index_sha256
        or claim_stage_result.page_number != spatial_map.page_number
        or claim_stage_result.candidate_set_id != candidate_set.candidate_set_id
    ):
        raise ValueError("P3 notation claim result does not match resolver archive, page or candidate set")
    candidates_by_id = {item.candidate_id: item for item in candidate_set.candidates}
    claims_by_candidate: dict[str, object] = {}
    for claim in claim_stage_result.claim_set.claims:
        candidate_id = claim.scope.target_id
        if (
            claim.claim_type != "notation_syntax_recognition"
            or claim.scope.scope_kind != "region"
            or candidate_id not in candidates_by_id
            or candidate_id in claims_by_candidate
            or claim.scope.page_number != spatial_map.page_number
        ):
            raise ValueError("P3 claim does not uniquely bind one resolver candidate")
        claims_by_candidate[candidate_id] = claim
    if set(claims_by_candidate) != set(candidates_by_id):
        raise ValueError("P3 claims must cover every resolver candidate exactly once")
    return claims_by_candidate


def _claim_coverage_for_tokens(
    token_ids: tuple[str, ...],
    candidate_set: NotationCandidateSet,
    claims_by_candidate: dict[str, object] | None,
) -> tuple[CandidateClaimCoverage, ...]:
    if claims_by_candidate is None:
        return ()
    selected = set(token_ids)
    tokens_by_candidate = {
        item.candidate_id: item.token_ids for item in candidate_set.candidates
    }
    coverage: list[CandidateClaimCoverage] = []
    for candidate_id, claim in sorted(claims_by_candidate.items()):
        candidate_token_ids = tokens_by_candidate[candidate_id]
        intersection = tuple(
            token_id for token_id in candidate_token_ids if token_id in selected
        )
        if intersection:
            coverage.append(CandidateClaimCoverage(
                candidate_id=candidate_id,
                claim_id=claim.claim_id,
                covered_token_ids=intersection,
            ))
    return tuple(coverage)


def _structure_hypotheses(
    structures: Sequence[ResolvedNotationStructure],
    spatial_map: PageSpatialMap,
    relationship_graph: NotationRelationshipGraph,
    candidate_set: NotationCandidateSet,
    claims_by_candidate: dict[str, object] | None,
) -> tuple[NotationStructureHypothesis, ...]:
    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}
    observations_by_id = {item.observation_id: item for item in spatial_map.observations}
    token_by_observation = {
        source_id: token
        for token in candidate_set.tokens
        for source_id in token.source_observation_ids
    }
    graph_report_ids = tuple(sorted(
        item.report_id for item in relationship_graph.enumeration_reports
    ))
    output: list[NotationStructureHypothesis] = []

    for structure in structures:
        if structure.structure_kind == "fraction":
            role_tokens = (
                ("fraction_numerator", structure.numerator_token_ids),
                ("fraction_denominator", structure.denominator_token_ids),
            )
            kind: StructureKindName = "fraction"
            rule_id = "m2.fraction.geometry_hypothesis.v1"
            family = "fraction"
        else:
            role_tokens = (
                ("script_base", (structure.base_token_id,)),
                ("script_operand", (structure.script_token_id,)),
            )
            kind = "script_cluster"
            rule_id = "m2.script.attachment_hypothesis.v1"
            family = "script"

        direct_components: list[NotationDirectComponentReference] = []
        role_assignments: list[NotationComponentRoleAssignment] = []
        for role, role_token_ids in role_tokens:
            for ordinal, token_id in enumerate(role_token_ids):
                if token_id is None or token_id not in tokens_by_id:
                    continue
                token = tokens_by_id[token_id]
                coverage = _claim_coverage_for_tokens(
                    (token_id,), candidate_set, claims_by_candidate
                )
                reference = NotationDirectComponentReference(
                    role=role,
                    ordinal=ordinal if len(role_token_ids) > 1 else None,
                    reference_kind="token",
                    reference_id=token_id,
                    source_token_ids=(token_id,),
                    source_observation_ids=token.source_observation_ids,
                    claim_coverage=coverage,
                )
                direct_components.append(reference)
                assignment_payload = {
                    "component_id": token_id,
                    "component_kind": "token",
                    "role": role,
                    "ordinal": reference.ordinal,
                    "disposition": "accepted",
                    "rule_id": rule_id,
                }
                role_assignments.append(NotationComponentRoleAssignment(
                    assignment_id=_digest(assignment_payload),
                    component_id=token_id,
                    component_kind="token",
                    role=role,
                    ordinal=reference.ordinal,
                    disposition="accepted",
                    reason_codes=(),
                ))

        direct_observation_ids = {
            source_id
            for component in direct_components
            for source_id in component.source_observation_ids
        }
        marker_ids = tuple(sorted(
            set(structure.component_observation_ids) - direct_observation_ids
        ))
        marker_references: list[NotationMarkerRoleReference] = []
        for observation_id in marker_ids:
            observation = observations_by_id.get(observation_id)
            if observation is None:
                continue
            marker_token = token_by_observation.get(observation_id)
            marker_token_id = marker_token.token_id if marker_token is not None else None
            marker_coverage = (
                _claim_coverage_for_tokens(
                    (marker_token_id,), candidate_set, claims_by_candidate
                )
                if marker_token_id is not None else ()
            )
            marker_range = (
                (0, len(observation.text))
                if marker_token_id is not None and observation.text else None
            )
            marker_references.append(NotationMarkerRoleReference(
                source_observation_id=observation_id,
                source_token_id=marker_token_id,
                source_text_codepoint_range=marker_range,
                claim_coverage=marker_coverage,
                consuming=marker_token_id is not None,
                role="fraction_bar" if kind == "fraction" else "script_upper_marker",
                ordinal=None,
                coordinate_space=observation.coordinate_space,
                owner_path=structure.owner_path,
                geometry_evidence_id=(
                    observation.observation_id
                    if observation.kind == "drawing_component" else None
                ),
            ))

        direct_operand_token_ids = tuple(
            token_id for component in direct_components
            for token_id in component.source_token_ids
        )
        direct_marker_token_ids = tuple(dict.fromkeys(
            item.source_token_id for item in marker_references
            if item.consuming and item.source_token_id is not None
        ))
        source_observation_ids = tuple(dict.fromkeys((
            *(source_id for item in direct_components for source_id in item.source_observation_ids),
            *(item.source_observation_id for item in marker_references),
        )))
        recursive_source_token_ids = tuple(sorted(
            set((*direct_operand_token_ids, *direct_marker_token_ids)),
            key=lambda token_id: (
                tokens_by_id[token_id].source_order_start,
                tokens_by_id[token_id].source_order_end,
                token_id,
            ),
        ))
        claim_ids = tuple(sorted({
            str(item.claim_id)
            for component in direct_components
            for item in component.claim_coverage
        } | {
            str(item.claim_id)
            for marker in marker_references
            for item in marker.claim_coverage
        }))
        coordinate_spaces = {
            observations_by_id[source_id].coordinate_space
            for source_id in source_observation_ids
            if source_id in observations_by_id
            and observations_by_id[source_id].coordinate_space is not None
        }
        coordinate_space = next(iter(coordinate_spaces)) if len(coordinate_spaces) == 1 else None
        payload: dict[str, object] = {
            "projected_structure_id": structure.structure_id,
            "structure_kind": kind,
            "completeness": "complete",
            "missing_role_reason_codes": (),
            "origin_kind": "source_synthesis",
            "root_production_id": None,
            "grammar_root_node_id": None,
            "synthesis_rule_id": rule_id,
            "structure_kind_schema_version": STRUCTURE_KIND_SCHEMA_VERSION,
            "structure_family_id": family,
            "archive_id": spatial_map.archive_id,
            "source_index_sha256": spatial_map.source_index_sha256,
            "page_number": spatial_map.page_number,
            "coordinate_space": coordinate_space,
            "owner_path": structure.owner_path,
            "direct_components": tuple(direct_components),
            "role_assignments": tuple(role_assignments),
            "marker_role_references": tuple(marker_references),
            "marker_observation_ids": tuple(sorted(marker_ids)),
            "direct_operand_token_ids": direct_operand_token_ids,
            "direct_marker_token_ids": direct_marker_token_ids,
            "recursive_source_token_ids": recursive_source_token_ids,
            "source_observation_ids": source_observation_ids,
            "claim_ids": claim_ids,
            "evidence_edge_ids": (),
            "grammar_candidate_ids": structure.notation_candidate_ids,
            "grammar_production_ids": structure.grammar_production_ids,
            "enumeration_report_ids": graph_report_ids,
            "disposition": "accepted",
            "reason_codes": (),
            "rule_version": RESOLVER_RULE_VERSION,
        }
        identity_template = NotationStructureHypothesis.model_construct(
            hypothesis_id="0" * 64,
            **cast("Any", payload),
        )
        output.append(NotationStructureHypothesis(
            hypothesis_id=_digest(identity_template.identity_payload()),
            **payload,
        ))
    return tuple(sorted(output, key=lambda item: item.hypothesis_id))


def _grammar_script_root_hypotheses(
    spatial_map: PageSpatialMap,
    relationship_graph: NotationRelationshipGraph,
    candidate_set: NotationCandidateSet,
    claims_by_candidate: dict[str, object] | None,
) -> tuple[tuple[NotationStructureHypothesis, ...], tuple[NotationRelationDecision, ...]]:
    """Project registered script and prime roots into G08 ownership validation."""
    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}
    observations_by_id = {item.observation_id: item for item in spatial_map.observations}
    reports = tuple(sorted(item.report_id for item in relationship_graph.enumeration_reports))
    script_root_production_id = "sd05.expression.script_attachment.postfix_list.v1"
    production_id = script_root_production_id
    prime_production_id = "notation.prime.postfix.v1"
    script_after_prime_production_id = (
        "notation.expression.script_attachment.after_prime.v1"
    )
    output: list[NotationStructureHypothesis] = []
    unsupported_projection_decisions: dict[str, NotationRelationDecision] = {}
    seen_roots: set[tuple[str, tuple[str, ...]]] = set()

    def forest_node_id(candidate: NotationCandidate, node: dict[str, object]) -> str | None:
        node_entry = SD05_PRODUCTION_ADMISSION.get(str(node.get("production_id", "")))
        if node_entry is None:
            return None
        token_ids = set(node.get("token_ids", ()))
        for packed in candidate.parse_forest_nodes:
            if (
                packed.kind == node_entry.manifest_entry.lhs
                and packed.start == node.get("start")
                and packed.end == node.get("end")
                and set(packed.token_ids) == token_ids
                and any(item.production_id == str(node.get("production_id", ""))
                        for item in packed.alternatives)
            ):
                return packed.node_id
        return None

    def source_observations(token_ids: Sequence[str]) -> tuple[str, ...]:
        return tuple(dict.fromkeys(
            source_id for token_id in token_ids if token_id in tokens_by_id
            for source_id in tokens_by_id[token_id].source_observation_ids
        ))

    def project_atomically(
        build: Callable[[], NotationStructureHypothesis | None],
    ) -> NotationStructureHypothesis | None:
        """Publish a root and every staged dependency only after it succeeds."""
        nonlocal output
        published = output
        staged: list[NotationStructureHypothesis] = []
        output = staged
        try:
            hypothesis = build()
        finally:
            output = published
        if hypothesis is None:
            return None
        published.extend((*staged, hypothesis))
        return hypothesis

    def record_unsupported_expression(
        candidate: NotationCandidate,
        node: dict[str, object],
    ) -> None:
        production_id = str(node.get("production_id", ""))
        raw_token_ids = node.get("token_ids", ())
        if not isinstance(raw_token_ids, (list, tuple)):
            raw_token_ids = ()
        token_ids = tuple(dict.fromkeys(
            token_id for token_id in raw_token_ids
            if isinstance(token_id, str) and token_id in tokens_by_id
        ))
        token_ids = tuple(sorted(
            token_ids,
            key=lambda token_id: (
                tokens_by_id[token_id].source_order_start,
                tokens_by_id[token_id].source_order_end,
                token_id,
            ),
        ))
        observation_ids = source_observations(token_ids)
        decision = _decision(
            kind="unsupported_pattern",
            disposition="unresolved",
            owner_path=candidate.owner_path,
            source_observation_ids=observation_ids,
            source_token_ids=token_ids,
            evidence_observation_ids=observation_ids,
            evidence_token_ids=token_ids,
            rule_id="composite-expression-projection",
            reason=(
                "A registered expression subtree has no authorized recursive projector; "
                "its source remains preserved but this prime-base projection is incomplete."
            ),
            notation_candidate_ids=(candidate.candidate_id,),
            grammar_production_ids=(production_id,) if production_id else (),
        )
        unsupported_projection_decisions[decision.decision_id] = decision

    def observation_text_range(
        observation_id: str,
    ) -> tuple[int, int] | None:
        observation = observations_by_id.get(observation_id)
        if observation is None or not observation.text:
            return None
        return (0, len(observation.text))

    def token_reference(
        token_id: str,
        role: StructureComponentRole,
        ordinal: int | None,
        *,
        rule_id: str = production_id,
    ) -> tuple[NotationDirectComponentReference, NotationComponentRoleAssignment] | None:
        token = tokens_by_id.get(token_id)
        if token is None:
            return None
        coverage = _claim_coverage_for_tokens((token_id,), candidate_set, claims_by_candidate)
        reference = NotationDirectComponentReference(
            role=role,
            ordinal=ordinal,
            reference_kind="token",
            reference_id=token_id,
            source_token_ids=(token_id,),
            source_observation_ids=token.source_observation_ids,
            claim_coverage=coverage,
        )
        payload = {
            "component_id": token_id,
            "component_kind": "token",
            "role": role,
            "ordinal": ordinal,
            "disposition": "accepted",
            "rule_id": rule_id,
        }
        assignment = NotationComponentRoleAssignment(
            assignment_id=_digest(payload),
            component_id=token_id,
            component_kind="token",
            role=role,
            ordinal=ordinal,
            disposition="accepted",
            reason_codes=(),
        )
        return reference, assignment

    def child_reference(
        child: NotationStructureHypothesis,
        role: StructureComponentRole,
        ordinal: int | None,
        parent_rule_id: str,
    ) -> tuple[NotationDirectComponentReference, NotationComponentRoleAssignment]:
        reference = NotationDirectComponentReference(
            role=role,
            ordinal=ordinal,
            reference_kind="child_hypothesis",
            reference_id=child.hypothesis_id,
        )
        payload = {
            "component_id": child.hypothesis_id,
            "component_kind": "child_hypothesis",
            "role": role,
            "ordinal": ordinal,
            "disposition": "accepted",
            "rule_id": parent_rule_id,
        }
        assignment = NotationComponentRoleAssignment(
            assignment_id=_digest(payload),
            component_id=child.hypothesis_id,
            component_kind="child_hypothesis",
            role=role,
            ordinal=ordinal,
            disposition="accepted",
            reason_codes=(),
        )
        return reference, assignment

    def make_hypothesis(payload: dict[str, object]) -> NotationStructureHypothesis:
        template = NotationStructureHypothesis.model_construct(
            hypothesis_id="0" * 64,
            **cast("Any", payload),
        )
        return NotationStructureHypothesis(
            hypothesis_id=_digest(template.identity_payload()),
            **payload,
        )

    def exact_token_ids(node: dict[str, object]) -> tuple[str, ...] | None:
        value = node.get("token_ids", ())
        if not isinstance(value, (list, tuple)) or any(
            not isinstance(token_id, str) for token_id in value
        ):
            return None
        return tuple(cast("str", token_id) for token_id in value)

    def marker_references_for_rhs(
        candidate: NotationCandidate,
        node: dict[str, object],
        owner_path: tuple[NotationOwnerReference, ...],
        role: NotationMarkerRole,
    ) -> tuple[
        tuple[NotationMarkerRoleReference, ...], str, tuple[str, ...]
    ] | None:
        token_ids = exact_token_ids(node)
        if token_ids is None or len(token_ids) != 1 or token_ids[0] not in tokens_by_id:
            return None
        token_id = token_ids[0]
        token = tokens_by_id[token_id]
        coverage = _claim_coverage_for_tokens(
            (token_id,), candidate_set, claims_by_candidate
        )
        if not coverage or not token.source_observation_ids:
            return None
        references: list[NotationMarkerRoleReference] = []
        for observation_id in token.source_observation_ids:
            observation = observations_by_id.get(observation_id)
            source_range = observation_text_range(observation_id)
            if observation is None or source_range is None:
                return None
            references.append(NotationMarkerRoleReference(
                source_observation_id=observation_id,
                source_token_id=token_id,
                source_text_codepoint_range=source_range,
                claim_coverage=coverage,
                consuming=True,
                role=role,
                coordinate_space=observation.coordinate_space,
                owner_path=owner_path,
            ))
        if not references:
            return None
        return (
            tuple(references),
            token_id,
            tuple(sorted({str(item.claim_id) for item in coverage})),
        )

    def make_grammar_root_hypothesis(
        candidate: NotationCandidate,
        node: dict[str, object],
        owner_path: tuple[NotationOwnerReference, ...],
        production_ids: tuple[str, ...],
        *,
        expected_disposition: str,
        structure_kind: StructureKindName,
        component_list_kind: ComponentListKind | None,
        direct_components: tuple[NotationDirectComponentReference, ...],
        role_assignments: tuple[NotationComponentRoleAssignment, ...],
        children: tuple[NotationStructureHypothesis, ...] = (),
        marker_references: tuple[NotationMarkerRoleReference, ...] = (),
    ) -> NotationStructureHypothesis | None:
        production_id = str(node.get("production_id", ""))
        admission = SD05_PRODUCTION_ADMISSION.get(production_id)
        if (
            admission is None
            or admission.disposition != expected_disposition
            or (
                admission.structure_kind is not None
                and admission.structure_kind != structure_kind
            )
            or (
                admission.structure_kind is None
                and expected_disposition != "LEXICAL_ONLY"
            )
            or (
                component_list_kind is not None
                and component_list_kind not in admission.component_list_kind_options
            )
            or STRUCTURE_KIND_SCHEMAS.get((
                structure_kind,
                component_list_kind,
                "grammar_root",
                production_id,
            )) is None
        ):
            return None
        forest_id = forest_node_id(candidate, node)
        if forest_id is None:
            return None

        children_by_id = {item.hypothesis_id: item for item in children}
        child_references = tuple(
            item for item in direct_components
            if item.reference_kind == "child_hypothesis"
        )
        if any(item.reference_id not in children_by_id for item in child_references):
            return None
        source_token_ids = {
            token_id
            for item in direct_components
            if item.reference_kind == "token"
            for token_id in item.source_token_ids
        }
        source_token_ids.update(
            token_id for child in children for token_id in child.recursive_source_token_ids
        )
        source_token_ids.update(
            item.source_token_id for item in marker_references
            if item.consuming and item.source_token_id is not None
        )
        ordered_token_ids = tuple(sorted(
            source_token_ids,
            key=lambda token_id: (
                tokens_by_id[token_id].source_order_start,
                tokens_by_id[token_id].source_order_end,
                token_id,
            ),
        ))
        node_token_ids = exact_token_ids(node)
        if (
            node_token_ids is None
            or not node_token_ids
            or any(token_id not in tokens_by_id for token_id in node_token_ids)
            or node_token_ids != ordered_token_ids
        ):
            return None
        source_observation_ids = tuple(dict.fromkeys((
            *(source_id for item in direct_components
              for source_id in item.source_observation_ids),
            *(source_id for child in children for source_id in child.source_observation_ids),
            *(item.source_observation_id for item in marker_references),
        )))
        if any(source_id not in observations_by_id for source_id in source_observation_ids):
            return None
        coordinate_spaces = {
            observations_by_id[source_id].coordinate_space
            for source_id in source_observation_ids
            if observations_by_id[source_id].coordinate_space is not None
        }
        direct_operand_token_ids = tuple(
            token_id for item in direct_components
            if item.reference_kind == "token"
            for token_id in item.source_token_ids
        )
        direct_marker_token_ids = tuple(dict.fromkeys(
            item.source_token_id for item in marker_references
            if item.consuming and item.source_token_id is not None
        ))
        claim_ids = tuple(sorted({
            str(coverage.claim_id)
            for item in direct_components for coverage in item.claim_coverage
        } | {
            claim_id for child in children for claim_id in child.claim_ids
        } | {
            str(coverage.claim_id)
            for marker in marker_references for coverage in marker.claim_coverage
        }))
        return make_hypothesis({
            "projected_structure_id": None,
            "structure_kind": structure_kind,
            "component_list_kind": component_list_kind,
            "completeness": "complete",
            "missing_role_reason_codes": (),
            "origin_kind": "grammar_root",
            "root_production_id": production_id,
            "grammar_root_node_id": forest_id,
            "synthesis_rule_id": None,
            "structure_kind_schema_version": STRUCTURE_KIND_SCHEMA_VERSION,
            "structure_family_id": _digest({
                "archive_id": spatial_map.archive_id,
                "grammar_root_node_id": forest_id,
                "production_id": production_id,
                "token_ids": ordered_token_ids,
            }),
            "archive_id": spatial_map.archive_id,
            "source_index_sha256": spatial_map.source_index_sha256,
            "page_number": spatial_map.page_number,
            "coordinate_space": next(iter(coordinate_spaces)) if len(coordinate_spaces) == 1 else None,
            "owner_path": owner_path,
            "direct_components": direct_components,
            "role_assignments": role_assignments,
            "marker_role_references": marker_references,
            "marker_observation_ids": tuple(sorted({
                item.source_observation_id for item in marker_references
            })),
            "direct_operand_token_ids": direct_operand_token_ids,
            "direct_marker_token_ids": direct_marker_token_ids,
            "recursive_source_token_ids": ordered_token_ids,
            "source_observation_ids": source_observation_ids,
            "claim_ids": claim_ids,
            "evidence_edge_ids": (),
            "grammar_candidate_ids": (candidate.candidate_id,),
            "grammar_production_ids": production_ids,
            "enumeration_report_ids": reports,
            "disposition": "candidate",
            "reason_codes": (),
            "rule_version": RESOLVER_RULE_VERSION,
        })

    def make_identifier_expression_hypothesis(
        candidate: NotationCandidate,
        node: dict[str, object],
        owner_path: tuple[NotationOwnerReference, ...],
        production_ids: tuple[str, ...],
    ) -> NotationStructureHypothesis | None:
        production_id = "sd05.lexical.identifier_alternative.v1"
        positions = _rhs_positions_for_exact_roles(production_id, (
            ("token", "identifier", None, "identifier"),
        ))
        if positions is None or node.get("production_id") != production_id:
            return None
        rhs = node.get("rhs_children", ())
        if not isinstance(rhs, list) or len(rhs) != len(positions):
            return None
        identifier_node = rhs[positions["identifier"]]
        if not isinstance(identifier_node, dict):
            return None
        token_ids = tuple(identifier_node.get("token_ids", ()))
        if len(token_ids) != 1:
            return None
        reference = token_reference(
            token_ids[0], "identifier", None, rule_id=production_id
        )
        if reference is None:
            return None
        return make_grammar_root_hypothesis(
            candidate,
            node,
            owner_path,
            production_ids,
            expected_disposition="CONDITIONAL_ROOT",
            structure_kind="expression",
            component_list_kind=None,
            direct_components=(reference[0],),
            role_assignments=(reference[1],),
        )

    def make_marker_references_for_rhs(
        candidate: NotationCandidate,
        marker_node: dict[str, object],
        role: str,
        owner_path: tuple[NotationOwnerReference, ...],
    ) -> tuple[tuple[NotationMarkerRoleReference, ...], str] | None:
        reference_data = marker_references_for_rhs(
            candidate,
            marker_node,
            owner_path,
            cast("NotationMarkerRole", role),
        )
        if reference_data is None:
            return None
        references, token_id, _claim_ids = reference_data
        return references, token_id

    def make_grouped_expression_hypothesis(
        candidate: NotationCandidate,
        node: dict[str, object],
        owner_path: tuple[NotationOwnerReference, ...],
        production_ids: tuple[str, ...],
    ) -> NotationStructureHypothesis | None:
        production_id = str(node.get("production_id", ""))
        expected = (
            ("marker", "delimiter_open", None, None),
            ("child", "general_expression", "child_hypothesis", "general_expression"),
            ("marker", "delimiter_close", None, None),
        )
        if production_id not in {
            "sd05.expression.grouped.v1",
            "sd05.expression.grouped.bracket.v1",
        }:
            return None
        positions = _rhs_positions_for_exact_roles(production_id, expected)
        if positions is None or node.get("production_id") != production_id:
            return None
        rhs = node.get("rhs_children", ())
        if not isinstance(rhs, list) or len(rhs) != len(positions):
            return None
        inner_node = rhs[positions["general_expression"]]
        open_node = rhs[positions["delimiter_open"]]
        close_node = rhs[positions["delimiter_close"]]
        if not all(isinstance(item, dict) for item in (inner_node, open_node, close_node)):
            return None
        inner = make_composite_expression_hypothesis(
            candidate, inner_node, owner_path, production_ids
        )
        if inner is None:
            return None
        open_marker = make_marker_references_for_rhs(
            candidate, open_node, "delimiter_open", owner_path
        )
        close_marker = make_marker_references_for_rhs(
            candidate, close_node, "delimiter_close", owner_path
        )
        if open_marker is None or close_marker is None:
            return None
        inner_reference = child_reference(
            inner, "general_expression", None, production_id
        )
        hypothesis = make_grammar_root_hypothesis(
            candidate,
            node,
            owner_path,
            production_ids,
            expected_disposition="STRUCTURAL_ROOT",
            structure_kind="fence",
            component_list_kind=None,
            direct_components=(inner_reference[0],),
            role_assignments=(inner_reference[1],),
            children=(inner,),
            marker_references=(*open_marker[0], *close_marker[0]),
        )
        if hypothesis is not None:
            output.append(inner)
        return hypothesis

    def make_additive_expression_hypothesis(
        candidate: NotationCandidate,
        node: dict[str, object],
        owner_path: tuple[NotationOwnerReference, ...],
        production_ids: tuple[str, ...],
    ) -> NotationStructureHypothesis | None:
        production_id = str(node.get("production_id", ""))
        expected = (
            ("child", "additive_left_operand", "child_hypothesis", None),
            ("marker", "additive_operator", None, None),
            ("child", "additive_right_operand", "child_hypothesis", None),
        )
        if production_id not in {
            "sd05.expression.additive.binary.v1",
            "sd05.expression.additive.binary.right.v1",
        }:
            return None
        positions = _rhs_positions_for_exact_roles(production_id, expected)
        if positions is None or node.get("production_id") != production_id:
            return None
        rhs = node.get("rhs_children", ())
        if not isinstance(rhs, list) or len(rhs) != len(positions):
            return None
        left_node = rhs[positions["additive_left_operand"]]
        marker_node = rhs[positions["additive_operator"]]
        right_node = rhs[positions["additive_right_operand"]]
        if not all(isinstance(item, dict) for item in (left_node, marker_node, right_node)):
            return None
        left = make_composite_expression_hypothesis(
            candidate, left_node, owner_path, production_ids
        )
        right = make_composite_expression_hypothesis(
            candidate, right_node, owner_path, production_ids
        )
        if left is None or right is None:
            return None
        operator_marker = make_marker_references_for_rhs(
            candidate, marker_node, "additive_operator", owner_path
        )
        if operator_marker is None:
            return None
        left_reference = child_reference(
            left, "additive_left_operand", None, production_id
        )
        right_reference = child_reference(
            right, "additive_right_operand", None, production_id
        )
        hypothesis = make_grammar_root_hypothesis(
            candidate,
            node,
            owner_path,
            production_ids,
            expected_disposition="STRUCTURAL_ROOT",
            structure_kind="nary_expression",
            component_list_kind=None,
            direct_components=(left_reference[0], right_reference[0]),
            role_assignments=(left_reference[1], right_reference[1]),
            children=(left, right),
            marker_references=operator_marker[0],
        )
        if hypothesis is not None:
            output.extend((left, right))
        return hypothesis

    def make_prime_hypothesis(
        candidate: NotationCandidate,
        node: dict[str, object],
        owner_path: tuple[NotationOwnerReference, ...],
        production_ids: tuple[str, ...],
    ) -> NotationStructureHypothesis | None:
        if node.get("production_id") != prime_production_id:
            return None
        rhs_positions = _rhs_positions_for_exact_roles(prime_production_id, (
            ("child", "prime_base", "role_only_projection", "prime_base"),
            ("marker", "prime_marker", None, None),
        ))
        if rhs_positions is None:
            return None
        rhs = node.get("rhs_children", ())
        if not isinstance(rhs, list) or len(rhs) != len(rhs_positions):
            return None
        base_node = rhs[rhs_positions["prime_base"]]
        marker_node = rhs[rhs_positions["prime_marker"]]
        if not isinstance(base_node, dict) or not isinstance(marker_node, dict):
            return None
        base_role = cast(
            "StructureComponentRole",
            next(role for role, index in rhs_positions.items()
                 if index == rhs_positions["prime_base"]),
        )
        marker_role = cast(
            "NotationMarkerRole",
            next(role for role, index in rhs_positions.items()
                 if index == rhs_positions["prime_marker"]),
        )

        base_child: NotationStructureHypothesis | None = None
        if base_node.get("production_id") == prime_production_id:
            base_child = make_prime_hypothesis(
                candidate, base_node, owner_path, production_ids
            )
            if base_child is None:
                return None
            base_reference = child_reference(
                base_child, base_role, None, prime_production_id
            )
            direct = (base_reference[0],)
            assignments = (base_reference[1],)
            base_token_ids = base_child.recursive_source_token_ids
        elif base_node.get("production_id") == script_root_production_id:
            base_child = make_composite_script_attachment_hypothesis(
                candidate, base_node, owner_path, production_ids
            )
            if base_child is None:
                return None
            base_reference = child_reference(
                base_child, base_role, None, prime_production_id
            )
            direct = (base_reference[0],)
            assignments = (base_reference[1],)
            base_token_ids = base_child.recursive_source_token_ids
        elif str(base_node.get("production_id", "")) in SD05_PRODUCTION_ADMISSION:
            base_child = make_composite_expression_hypothesis(
                candidate, base_node, owner_path, production_ids
            )
            if base_child is None:
                return None
            base_reference = child_reference(
                base_child, base_role, None, prime_production_id
            )
            direct = (base_reference[0],)
            assignments = (base_reference[1],)
            base_token_ids = base_child.recursive_source_token_ids
        else:
            base_ids = tuple(base_node.get("token_ids", ()))
            if len(base_ids) != 1 or base_ids[0] not in tokens_by_id:
                return None
            base_token_ids = (base_ids[0],)
            token_base_reference = token_reference(
                base_ids[0],
                base_role,
                None,
                rule_id=prime_production_id,
            )
            if token_base_reference is None:
                return None
            direct = (token_base_reference[0],)
            assignments = (token_base_reference[1],)

        marker_ids = tuple(marker_node.get("token_ids", ()))
        if len(marker_ids) != 1 or marker_ids[0] not in tokens_by_id:
            return None
        marker_token = tokens_by_id[marker_ids[0]]
        marker_attributes = marker_node.get("attributes", {})
        if isinstance(marker_attributes, Mapping):
            multiplicity_value = marker_attributes.get("prime_multiplicity", 1)
        else:
            multiplicity_value = 1
        try:
            prime_multiplicity = int(multiplicity_value)
        except (TypeError, ValueError):
            return None
        if not 1 <= prime_multiplicity <= 4 or not marker_token.source_observation_ids:
            return None
        marker_coverage = _claim_coverage_for_tokens(
            marker_ids, candidate_set, claims_by_candidate
        )
        if not marker_coverage:
            return None
        marker_references_list: list[NotationMarkerRoleReference] = []
        observed_source_multiplicity = 0
        for observation_id in marker_token.source_observation_ids:
            observation = observations_by_id.get(observation_id)
            source_text_range = observation_text_range(observation_id)
            if observation is None or source_text_range is None or not observation.text:
                return None
            observation_multiplicity = sum(
                PRIME_MARK_MULTIPLICITIES.get(character, 0)
                for character in observation.text
            )
            if observation_multiplicity < 1:
                return None
            observed_source_multiplicity += observation_multiplicity
            marker_references_list.append(NotationMarkerRoleReference(
                source_observation_id=observation_id,
                source_token_id=marker_token.token_id,
                source_text_codepoint_range=source_text_range,
                claim_coverage=marker_coverage,
                consuming=True,
                role=marker_role,
                prime_multiplicity=observation_multiplicity,
                ordinal=0,
                coordinate_space=observation.coordinate_space,
                owner_path=owner_path,
            ))
        if observed_source_multiplicity != prime_multiplicity:
            return None
        marker_references = tuple(marker_references_list)
        forest_id = forest_node_id(candidate, node)
        if forest_id is None:
            return None
        source_token_ids = tuple(sorted(
            {*base_token_ids, *marker_ids},
            key=lambda token_id: (
                tokens_by_id[token_id].source_order_start,
                tokens_by_id[token_id].source_order_end,
                token_id,
            ),
        ))
        source_observation_ids = tuple(dict.fromkeys((
            *(source_id for item in direct for source_id in item.source_observation_ids),
            *(source_id for child in (base_child,) if child is not None
              for source_id in child.source_observation_ids),
            *(item.source_observation_id for item in marker_references),
        )))
        coordinate_spaces = {
            observations_by_id[source_id].coordinate_space
            for source_id in source_observation_ids
            if source_id in observations_by_id
            and observations_by_id[source_id].coordinate_space is not None
        }
        child_claim_ids = base_child.claim_ids if base_child is not None else ()
        payload: dict[str, object] = {
            "projected_structure_id": None,
            "structure_kind": "prime_qualified_expression",
            "component_list_kind": None,
            "completeness": "complete",
            "missing_role_reason_codes": (),
            "origin_kind": "grammar_root",
            "root_production_id": prime_production_id,
            "grammar_root_node_id": forest_id,
            "synthesis_rule_id": None,
            "structure_kind_schema_version": STRUCTURE_KIND_SCHEMA_VERSION,
            "structure_family_id": _digest({
                "archive_id": spatial_map.archive_id,
                "grammar_root_node_id": forest_id,
                "production_id": prime_production_id,
                "token_ids": source_token_ids,
            }),
            "archive_id": spatial_map.archive_id,
            "source_index_sha256": spatial_map.source_index_sha256,
            "page_number": spatial_map.page_number,
            "coordinate_space": next(iter(coordinate_spaces)) if len(coordinate_spaces) == 1 else None,
            "owner_path": owner_path,
            "direct_components": direct,
            "role_assignments": assignments,
            "marker_role_references": marker_references,
            "marker_observation_ids": tuple(sorted({
                item.source_observation_id for item in marker_references
            })),
            "direct_operand_token_ids": (
                direct[0].source_token_ids if direct[0].reference_kind == "token" else ()
            ),
            "direct_marker_token_ids": (marker_token.token_id,),
            "recursive_source_token_ids": source_token_ids,
            "source_observation_ids": source_observation_ids,
            "claim_ids": tuple(sorted({
                str(item.claim_id) for component in direct
                for item in component.claim_coverage
            } | {
                str(item.claim_id) for item in marker_coverage
            } | set(child_claim_ids))),
            "evidence_edge_ids": (),
            "grammar_candidate_ids": (candidate.candidate_id,),
            "grammar_production_ids": production_ids,
            "enumeration_report_ids": reports,
            "disposition": "candidate",
            "reason_codes": (),
            "rule_version": RESOLVER_RULE_VERSION,
        }
        if base_child is not None:
            output.append(base_child)
        return make_hypothesis(payload)

    def make_operand_list(
        candidate: NotationCandidate,
        node: dict[str, object],
        owner_path: tuple[NotationOwnerReference, ...],
        production_ids: tuple[str, ...],
    ) -> NotationStructureHypothesis | None:
        list_production_id = str(node.get("production_id", ""))
        single_list_id = "sd05.script_operand_list.single.v1"
        recursive_list_id = "sd05.script_operand_list.recursive.v1"
        if list_production_id == single_list_id:
            positions = _rhs_positions_for_exact_roles(single_list_id, (
                ("child", "script_operand", "role_only_projection", "script_operand"),
            ))
        elif list_production_id == recursive_list_id:
            positions = _rhs_positions_for_exact_roles(recursive_list_id, (
                ("child", "script_operand_list", "child_hypothesis", "script_operand_list"),
                ("child", "script_operand", "role_only_projection", "script_operand"),
            ))
        else:
            return None
        if positions is None:
            return None
        rhs = node.get("rhs_children", ())
        if not isinstance(rhs, list) or len(rhs) != len(positions):
            return None
        direct: list[NotationDirectComponentReference] = []
        assignments: list[NotationComponentRoleAssignment] = []
        children: list[NotationStructureHypothesis] = []
        marker_references: list[NotationMarkerRoleReference] = []
        marker_token_ids: list[str] = []
        marker_claim_ids: set[str] = set()
        if list_production_id == single_list_id:
            operands = [rhs[positions["script_operand"]]]
            child_lists: list[dict[str, object]] = []
        else:
            child_list_node = rhs[positions["script_operand_list"]]
            if not isinstance(child_list_node, dict):
                return None
            operands = [rhs[positions["script_operand"]]]
            child_lists = [child_list_node]
        for child_node in child_lists:
            child_list = make_operand_list(
                candidate, child_node, owner_path, production_ids
            )
            if child_list is None:
                return None
            children.append(child_list)
            reference, assignment = child_reference(
                child_list,
                "script_operand_list",
                None,
                list_production_id,
            )
            direct.append(reference)
            assignments.append(assignment)
        for operand in operands:
            if not isinstance(operand, dict):
                return None
            operand_production_id = str(operand.get("production_id", ""))
            operand_positions: dict[str, int] | None = None
            marker_role: str | None = None
            if operand_production_id == "sd05.script_operand.subscript.v1":
                marker_role = "script_lower_marker"
                operand_positions = _rhs_positions_for_exact_roles(operand_production_id, (
                    ("marker", marker_role, None, None),
                    ("child", "script_operand", "role_only_projection", "script_operand"),
                ))
            elif operand_production_id == "sd05.script_operand.superscript.v1":
                marker_role = "script_upper_marker"
                operand_positions = _rhs_positions_for_exact_roles(operand_production_id, (
                    ("marker", marker_role, None, None),
                    ("child", "script_operand", "role_only_projection", "script_operand"),
                ))
            if operand_positions is not None:
                operand_rhs = operand.get("rhs_children", ())
                if not isinstance(operand_rhs, list) or len(operand_rhs) != len(operand_positions):
                    return None
                marker_node = operand_rhs[operand_positions[marker_role or ""]]
                operand_child = operand_rhs[operand_positions["script_operand"]]
                if not isinstance(marker_node, dict) or not isinstance(operand_child, dict):
                    return None
                marker_ids = tuple(marker_node.get("token_ids", ()))
                if len(marker_ids) != 1 or marker_ids[0] not in tokens_by_id:
                    return None
                marker_token = tokens_by_id[marker_ids[0]]
                marker_coverage = _claim_coverage_for_tokens(
                    marker_ids, candidate_set, claims_by_candidate
                )
                if not marker_coverage or not marker_token.source_observation_ids:
                    return None
                marker_token_ids.extend(marker_ids)
                marker_claim_ids.update(str(item.claim_id) for item in marker_coverage)
                for observation_id in marker_token.source_observation_ids:
                    observation = observations_by_id.get(observation_id)
                    source_text_range = observation_text_range(observation_id)
                    if observation is None or source_text_range is None:
                        return None
                    marker_references.append(NotationMarkerRoleReference(
                        source_observation_id=observation_id,
                        source_token_id=marker_token.token_id,
                        source_text_codepoint_range=source_text_range,
                        claim_coverage=marker_coverage,
                        consuming=True,
                        role=marker_role,
                        coordinate_space=observation.coordinate_space,
                        owner_path=owner_path,
                    ))
                operand_token_ids = tuple(operand_child.get("token_ids", ()))
            else:
                operand_token_ids = tuple(operand.get("token_ids", ()))
            if len(operand_token_ids) != 1 or operand_token_ids[0] not in tokens_by_id:
                return None
            token_value = token_reference(
                operand_token_ids[0],
                "script_operand",
                None,
                rule_id=list_production_id,
            )
            if token_value is None:
                return None
            direct.append(token_value[0])
            assignments.append(token_value[1])
        direct_token_ids = tuple(
            token_id for item in direct if item.reference_kind == "token"
            for token_id in item.source_token_ids
        )
        recursive_token_ids = {
            *direct_token_ids,
            *marker_token_ids,
            *(token_id for child in children for token_id in child.recursive_source_token_ids),
        }
        ordered_recursive = tuple(sorted(
            recursive_token_ids,
            key=lambda token_id: (
                tokens_by_id[token_id].source_order_start,
                tokens_by_id[token_id].source_order_end,
                token_id,
            ),
        ))
        observations = tuple(dict.fromkeys((
            *(source_id for item in direct for source_id in item.source_observation_ids),
            *(source_id for child in children for source_id in child.source_observation_ids),
            *(item.source_observation_id for item in marker_references),
        )))
        coordinate_spaces = {
            observations_by_id[source_id].coordinate_space
            for source_id in observations if source_id in observations_by_id
            and observations_by_id[source_id].coordinate_space is not None
        }
        forest_id = forest_node_id(candidate, node)
        if forest_id is None:
            return None
        family_id = _digest({
            "archive_id": spatial_map.archive_id,
            "grammar_root_node_id": forest_id,
            "production_id": list_production_id,
            "token_ids": list(ordered_recursive),
        })
        payload: dict[str, object] = {
            "projected_structure_id": None,
            "structure_kind": "component_list",
            "component_list_kind": "script_operand_list",
            "completeness": "complete",
            "missing_role_reason_codes": (),
            "origin_kind": "grammar_root",
            "root_production_id": list_production_id,
            "grammar_root_node_id": forest_id,
            "synthesis_rule_id": None,
            "structure_kind_schema_version": STRUCTURE_KIND_SCHEMA_VERSION,
            "structure_family_id": family_id,
            "archive_id": spatial_map.archive_id,
            "source_index_sha256": spatial_map.source_index_sha256,
            "page_number": spatial_map.page_number,
            "coordinate_space": next(iter(coordinate_spaces)) if len(coordinate_spaces) == 1 else None,
            "owner_path": owner_path,
            "direct_components": tuple(direct),
            "role_assignments": tuple(assignments),
            "marker_role_references": tuple(marker_references),
            "marker_observation_ids": tuple(sorted({
                item.source_observation_id for item in marker_references
            })),
            "direct_operand_token_ids": direct_token_ids,
            "direct_marker_token_ids": tuple(dict.fromkeys(marker_token_ids)),
            "recursive_source_token_ids": ordered_recursive,
            "source_observation_ids": observations,
            "claim_ids": tuple(sorted({
                str(coverage.claim_id)
                for item in direct for coverage in item.claim_coverage
            } | {
                claim_id for child in children for claim_id in child.claim_ids
            } | marker_claim_ids)),
            "evidence_edge_ids": (),
            "grammar_candidate_ids": (candidate.candidate_id,),
            "grammar_production_ids": production_ids,
            "enumeration_report_ids": reports,
            "disposition": "candidate",
            "reason_codes": (),
            "rule_version": RESOLVER_RULE_VERSION,
        }
        output.extend(children)
        return make_hypothesis(payload)

    def make_script_after_prime_hypothesis(
        candidate: NotationCandidate,
        node: dict[str, object],
        owner_path: tuple[NotationOwnerReference, ...],
        production_ids: tuple[str, ...],
    ) -> NotationStructureHypothesis | None:
        positions = _rhs_positions_for_exact_roles(script_after_prime_production_id, (
            ("child", "script_base", "child_hypothesis", "script_base"),
            ("child", "script_operand_list", "child_hypothesis", "script_operand_list"),
        ))
        if positions is None or node.get("production_id") != script_after_prime_production_id:
            return None
        rhs = node.get("rhs_children", ())
        if not isinstance(rhs, list) or len(rhs) != len(positions):
            return None
        base_node = rhs[positions["script_base"]]
        list_node = rhs[positions["script_operand_list"]]
        if not isinstance(base_node, dict) or not isinstance(list_node, dict):
            return None
        prime_base = make_prime_hypothesis(
            candidate, base_node, owner_path, production_ids
        )
        if prime_base is None:
            return None
        operand_list = make_operand_list(
            candidate, list_node, owner_path, production_ids
        )
        if operand_list is None:
            return None
        forest_id = forest_node_id(candidate, node)
        if forest_id is None:
            return None
        base_reference = child_reference(
            prime_base,
            "script_base",
            None,
            script_after_prime_production_id,
        )
        list_reference = child_reference(
            operand_list,
            "script_operand_list",
            None,
            script_after_prime_production_id,
        )
        direct = (base_reference[0], list_reference[0])
        assignments = (base_reference[1], list_reference[1])
        source_token_ids = tuple(sorted(
            set((*prime_base.recursive_source_token_ids,
                 *operand_list.recursive_source_token_ids)),
            key=lambda token_id: (
                tokens_by_id[token_id].source_order_start,
                tokens_by_id[token_id].source_order_end,
                token_id,
            ),
        ))
        observations = tuple(dict.fromkeys((
            *prime_base.source_observation_ids,
            *operand_list.source_observation_ids,
        )))
        coordinate_spaces = {
            observations_by_id[source_id].coordinate_space
            for source_id in observations if source_id in observations_by_id
            and observations_by_id[source_id].coordinate_space is not None
        }
        hypothesis = make_hypothesis({
            "projected_structure_id": None,
            "structure_kind": "script_cluster",
            "component_list_kind": None,
            "completeness": "complete",
            "missing_role_reason_codes": (),
            "origin_kind": "grammar_root",
            "root_production_id": script_after_prime_production_id,
            "grammar_root_node_id": forest_id,
            "synthesis_rule_id": None,
            "structure_kind_schema_version": STRUCTURE_KIND_SCHEMA_VERSION,
            "structure_family_id": _digest({
                "archive_id": spatial_map.archive_id,
                "grammar_root_node_id": forest_id,
                "production_id": script_after_prime_production_id,
                "token_ids": source_token_ids,
            }),
            "archive_id": spatial_map.archive_id,
            "source_index_sha256": spatial_map.source_index_sha256,
            "page_number": spatial_map.page_number,
            "coordinate_space": next(iter(coordinate_spaces)) if len(coordinate_spaces) == 1 else None,
            "owner_path": owner_path,
            "direct_components": direct,
            "role_assignments": assignments,
            "marker_role_references": (),
            "marker_observation_ids": (),
            "direct_operand_token_ids": (),
            "direct_marker_token_ids": (),
            "recursive_source_token_ids": source_token_ids,
            "source_observation_ids": observations,
            "claim_ids": tuple(sorted(
                set(prime_base.claim_ids) | set(operand_list.claim_ids)
            )),
            "evidence_edge_ids": (),
            "grammar_candidate_ids": (candidate.candidate_id,),
            "grammar_production_ids": production_ids,
            "enumeration_report_ids": reports,
            "disposition": "candidate",
            "reason_codes": (),
            "rule_version": RESOLVER_RULE_VERSION,
        })
        output.extend((prime_base, operand_list))
        return hypothesis

    def make_function_argument_list(
        candidate: NotationCandidate,
        node: dict[str, object],
        owner_path: tuple[NotationOwnerReference, ...],
        production_ids: tuple[str, ...],
    ) -> tuple[NotationStructureHypothesis, tuple[NotationStructureHypothesis, ...]] | None:
        list_production_id = str(node.get("production_id", ""))
        role_positions = _function_argument_list_role_positions(list_production_id)
        if role_positions is None:
            return None
        rhs = node.get("rhs_children", ())
        if not isinstance(rhs, list) or len(rhs) != len(role_positions):
            return None
        direct: list[NotationDirectComponentReference] = []
        assignments: list[NotationComponentRoleAssignment] = []
        children: list[NotationStructureHypothesis] = []
        marker_references: tuple[NotationMarkerRoleReference, ...] = ()

        if list_production_id == "sd05.function.argument_list.single.v1":
            if role_positions[0].ordinal != 0 or role_positions[0].ordinal_mode != "fixed":
                return None
            argument_node = rhs[role_positions[0].rhs_index]
            if not isinstance(argument_node, dict):
                return None
            argument = make_composite_expression_hypothesis(
                candidate, argument_node, owner_path, production_ids
            )
            if argument is None:
                return None
            argument_reference = child_reference(
                argument, "function_argument", None, list_production_id
            )
            direct.append(argument_reference[0])
            assignments.append(argument_reference[1])
            children.append(argument)
        elif list_production_id == "sd05.function.argument_list.pair.v1":
            argument_positions = (role_positions[0], role_positions[2])
            if tuple(item.ordinal for item in argument_positions) != (0, 1) or any(
                item.ordinal_mode != "fixed" for item in argument_positions
            ) or (
                role_positions[1].ordinal is not None
                or role_positions[1].ordinal_mode != "fixed"
            ):
                return None
            arguments: list[NotationStructureHypothesis] = []
            for position in argument_positions:
                argument_node = rhs[position.rhs_index]
                if not isinstance(argument_node, dict):
                    return None
                argument = make_composite_expression_hypothesis(
                    candidate, argument_node, owner_path, production_ids
                )
                if argument is None:
                    return None
                reference, assignment = child_reference(
                    argument, "function_argument", position.ordinal,
                    list_production_id,
                )
                direct.append(reference)
                assignments.append(assignment)
                arguments.append(argument)
            separator = rhs[role_positions[1].rhs_index]
            if not isinstance(separator, dict):
                return None
            separator_projection = make_marker_references_for_rhs(
                candidate, separator, "argument_separator", owner_path
            )
            if separator_projection is None:
                return None
            marker_references = separator_projection[0]
            children.extend(arguments)
        else:
            list_position, separator_position, argument_position = role_positions
            if (
                list_position.ordinal != 0
                or list_position.ordinal_mode != "fixed"
                or separator_position.ordinal is not None
                or separator_position.ordinal_mode != "fixed"
                or argument_position.ordinal_mode != "append"
                or argument_position.ordinal is not None
            ):
                return None
            child_list_node = rhs[list_position.rhs_index]
            separator_node = rhs[separator_position.rhs_index]
            argument_node = rhs[argument_position.rhs_index]
            if not all(isinstance(item, dict) for item in (
                child_list_node, separator_node, argument_node,
            )):
                return None
            child_list_result = make_function_argument_list(
                candidate, child_list_node, owner_path, production_ids
            )
            if child_list_result is None:
                return None
            child_list, child_list_children = child_list_result
            argument = make_composite_expression_hypothesis(
                candidate, argument_node, owner_path, production_ids
            )
            separator_projection = make_marker_references_for_rhs(
                candidate, separator_node, "argument_separator", owner_path
            )
            if argument is None or separator_projection is None:
                return None
            list_reference = child_reference(
                child_list, "function_argument_list", None, list_production_id
            )
            argument_reference = child_reference(
                argument, "function_argument", None, list_production_id
            )
            direct.extend((list_reference[0], argument_reference[0]))
            assignments.extend((list_reference[1], argument_reference[1]))
            children.extend((*child_list_children, child_list, argument))
            marker_references = separator_projection[0]
        hypothesis = make_grammar_root_hypothesis(
            candidate,
            node,
            owner_path,
            production_ids,
            expected_disposition="STRUCTURAL_COMPONENT",
            structure_kind="component_list",
            component_list_kind="function_argument_list",
            direct_components=tuple(direct),
            role_assignments=tuple(assignments),
            children=tuple(children),
            marker_references=marker_references,
        )
        if hypothesis is None:
            return None
        return hypothesis, tuple(children)

    def make_function_application_hypothesis(
        candidate: NotationCandidate,
        node: dict[str, object],
        owner_path: tuple[NotationOwnerReference, ...],
        production_ids: tuple[str, ...],
    ) -> NotationStructureHypothesis | None:
        production_id = str(node.get("production_id", ""))
        if production_id == "sd05.function.application.v1":
            name_role = "function_name"
        elif production_id == "sd05.function.application.ambiguous.v1":
            name_role = "identifier"
        else:
            return None
        positions = _rhs_positions_for_exact_roles(production_id, (
            ("token", name_role, None, name_role),
            ("marker", "delimiter_open", None, None),
            ("child", "function_argument_list", "child_hypothesis", "function_argument_list"),
            ("marker", "delimiter_close", None, None),
        ))
        if positions is None:
            return None
        rhs = node.get("rhs_children", ())
        if not isinstance(rhs, list) or len(rhs) != len(positions):
            return None
        name_node = rhs[positions[name_role]]
        open_node = rhs[positions["delimiter_open"]]
        argument_list_node = rhs[positions["function_argument_list"]]
        close_node = rhs[positions["delimiter_close"]]
        if not all(isinstance(item, dict) for item in (
            name_node, open_node, argument_list_node, close_node,
        )):
            return None
        name_token_ids = tuple(name_node.get("token_ids", ()))
        if len(name_token_ids) != 1 or name_token_ids[0] not in tokens_by_id:
            return None
        name_reference = token_reference(
            name_token_ids[0],
            cast("StructureComponentRole", name_role),
            None,
            rule_id=production_id,
        )
        if name_reference is None:
            return None
        # Validate delimiter markers before projecting the argument list so
        # that child hypotheses are not published if the parent structure is
        # rejected (atomic publication, F02).
        open_markers = make_marker_references_for_rhs(
            candidate, open_node, "delimiter_open", owner_path
        )
        close_markers = make_marker_references_for_rhs(
            candidate, close_node, "delimiter_close", owner_path
        )
        if open_markers is None or close_markers is None:
            return None
        argument_list_result = make_function_argument_list(
            candidate, argument_list_node, owner_path, production_ids
        )
        if argument_list_result is None:
            return None
        argument_list, argument_children = argument_list_result
        argument_reference = child_reference(
            argument_list, "function_argument_list", None, production_id
        )
        hypothesis = make_grammar_root_hypothesis(
            candidate,
            node,
            owner_path,
            production_ids,
            expected_disposition="STRUCTURAL_ROOT",
            structure_kind="function_application",
            component_list_kind=None,
            direct_components=(name_reference[0], argument_reference[0]),
            role_assignments=(name_reference[1], argument_reference[1]),
            children=(argument_list,),
            marker_references=(*open_markers[0], *close_markers[0]),
        )
        if hypothesis is not None:
            output.extend((*argument_children, argument_list))
        return hypothesis

    def make_function_prime_hypothesis(
        candidate: NotationCandidate,
        node: dict[str, object],
        owner_path: tuple[NotationOwnerReference, ...],
        production_ids: tuple[str, ...],
    ) -> NotationStructureHypothesis | None:
        function_production_id = "notation.function.application.prime.v1"
        positions = _rhs_positions_for_exact_roles(function_production_id, (
            ("child", "function_name", "child_hypothesis", "function_name"),
            ("marker", "delimiter_open", None, None),
            ("child", "function_argument_list", "child_hypothesis", "function_argument_list"),
            ("marker", "delimiter_close", None, None),
        ))
        if positions is None or node.get("production_id") != function_production_id:
            return None
        rhs = node.get("rhs_children", ())
        if not isinstance(rhs, list) or len(rhs) != len(positions):
            return None
        function_node = rhs[positions["function_name"]]
        argument_list_node = rhs[positions["function_argument_list"]]
        if not isinstance(function_node, dict) or not isinstance(argument_list_node, dict):
            return None
        # Validate delimiter markers before projecting children so that child
        # hypotheses are not published if the parent structure is rejected
        # (atomic publication, F02).
        marker_references: list[NotationMarkerRoleReference] = []
        marker_token_ids: list[str] = []
        marker_claim_ids: set[str] = set()
        for marker_role in ("delimiter_open", "delimiter_close"):
            marker_index = positions[marker_role]
            marker_node = rhs[marker_index]
            if not isinstance(marker_node, dict):
                return None
            source_token_ids = tuple(marker_node.get("token_ids", ()))
            if len(source_token_ids) != 1 or source_token_ids[0] not in tokens_by_id:
                return None
            marker_token_id = source_token_ids[0]
            marker_token = tokens_by_id[marker_token_id]
            marker_coverage = _claim_coverage_for_tokens(
                (marker_token_id,), candidate_set, claims_by_candidate
            )
            if not marker_coverage or not marker_token.source_observation_ids:
                return None
            marker_token_ids.append(marker_token_id)
            marker_claim_ids.update(str(item.claim_id) for item in marker_coverage)
            for observation_id in marker_token.source_observation_ids:
                observation = observations_by_id.get(observation_id)
                source_text_range = observation_text_range(observation_id)
                if observation is None or source_text_range is None:
                    return None
                marker_references.append(NotationMarkerRoleReference(
                    source_observation_id=observation_id,
                    source_token_id=marker_token_id,
                    source_text_codepoint_range=source_text_range,
                    claim_coverage=marker_coverage,
                    consuming=True,
                    role=marker_role,
                    coordinate_space=observation.coordinate_space,
                    owner_path=owner_path,
                ))

        prime_name = make_prime_hypothesis(
            candidate, function_node, owner_path, production_ids
        )
        argument_list_result = make_function_argument_list(
            candidate, argument_list_node, owner_path, production_ids
        )
        if argument_list_result is None:
            return None
        argument_list, argument_children = argument_list_result
        forest_id = forest_node_id(candidate, node)
        if prime_name is None or argument_list is None or forest_id is None:
            return None

        function_name_reference = child_reference(
            prime_name, "function_name", None, function_production_id
        )
        argument_list_reference = child_reference(
            argument_list, "function_argument_list", None, function_production_id
        )
        direct = (function_name_reference[0], argument_list_reference[0])
        assignments = (function_name_reference[1], argument_list_reference[1])
        source_token_ids = tuple(sorted(
            set((*prime_name.recursive_source_token_ids,
                 *argument_list.recursive_source_token_ids,
                 *marker_token_ids)),
            key=lambda token_id: (
                tokens_by_id[token_id].source_order_start,
                tokens_by_id[token_id].source_order_end,
                token_id,
            ),
        ))
        observations = tuple(dict.fromkeys((
            *prime_name.source_observation_ids,
            *argument_list.source_observation_ids,
            *(item.source_observation_id for item in marker_references),
        )))
        coordinate_spaces = {
            observations_by_id[source_id].coordinate_space
            for source_id in observations if source_id in observations_by_id
            and observations_by_id[source_id].coordinate_space is not None
        }
        hypothesis = make_hypothesis({
            "projected_structure_id": None,
            "structure_kind": "function_application",
            "component_list_kind": None,
            "completeness": "complete",
            "missing_role_reason_codes": (),
            "origin_kind": "grammar_root",
            "root_production_id": function_production_id,
            "grammar_root_node_id": forest_id,
            "synthesis_rule_id": None,
            "structure_kind_schema_version": STRUCTURE_KIND_SCHEMA_VERSION,
            "structure_family_id": _digest({
                "archive_id": spatial_map.archive_id,
                "grammar_root_node_id": forest_id,
                "production_id": function_production_id,
                "token_ids": source_token_ids,
            }),
            "archive_id": spatial_map.archive_id,
            "source_index_sha256": spatial_map.source_index_sha256,
            "page_number": spatial_map.page_number,
            "coordinate_space": next(iter(coordinate_spaces)) if len(coordinate_spaces) == 1 else None,
            "owner_path": owner_path,
            "direct_components": direct,
            "role_assignments": assignments,
            "marker_role_references": tuple(marker_references),
            "marker_observation_ids": tuple(sorted({
                item.source_observation_id for item in marker_references
            })),
            "direct_operand_token_ids": (),
            "direct_marker_token_ids": tuple(dict.fromkeys(marker_token_ids)),
            "recursive_source_token_ids": source_token_ids,
            "source_observation_ids": observations,
            "claim_ids": tuple(sorted(
                set(prime_name.claim_ids)
                | set(argument_list.claim_ids)
                | marker_claim_ids
            )),
            "evidence_edge_ids": (),
            "grammar_candidate_ids": (candidate.candidate_id,),
            "grammar_production_ids": production_ids,
            "enumeration_report_ids": reports,
            "disposition": "candidate",
            "reason_codes": (),
            "rule_version": RESOLVER_RULE_VERSION,
        })
        output.extend((prime_name, *argument_children, argument_list))
        return hypothesis

    def make_composite_script_attachment_hypothesis(
        candidate: NotationCandidate,
        node: dict[str, object],
        owner_path: tuple[NotationOwnerReference, ...],
        production_ids: tuple[str, ...],
    ) -> NotationStructureHypothesis | None:
        production_id = str(node.get("production_id", ""))
        positions = _rhs_positions_for_exact_roles(production_id, (
            ("child", "script_base", "child_hypothesis", "script_base"),
            ("child", "script_operand_list", "child_hypothesis", "script_operand_list"),
        ))
        if positions is None:
            return None
        rhs = node.get("rhs_children", ())
        if not isinstance(rhs, list) or len(rhs) != len(positions):
            return None
        base_node = rhs[positions["script_base"]]
        operand_list_node = rhs[positions["script_operand_list"]]
        if not isinstance(base_node, dict) or not isinstance(operand_list_node, dict):
            return None
        base = make_composite_expression_hypothesis(
            candidate, base_node, owner_path, production_ids
        )
        operand_list = make_operand_list(
            candidate, operand_list_node, owner_path, production_ids
        )
        if base is None or operand_list is None:
            return None
        base_reference = child_reference(
            base, "script_base", None, production_id
        )
        list_reference = child_reference(
            operand_list, "script_operand_list", None, production_id
        )
        admission = SD05_PRODUCTION_ADMISSION.get(production_id)
        if admission is None:
            return None
        hypothesis = make_grammar_root_hypothesis(
            candidate,
            node,
            owner_path,
            production_ids,
            expected_disposition=admission.disposition,
            structure_kind="script_cluster",
            component_list_kind=None,
            direct_components=(base_reference[0], list_reference[0]),
            role_assignments=(base_reference[1], list_reference[1]),
            children=(base, operand_list),
        )
        if hypothesis is not None:
            output.extend((base, operand_list))
        return hypothesis

    def make_composite_expression_hypothesis(
        candidate: NotationCandidate,
        node: dict[str, object],
        owner_path: tuple[NotationOwnerReference, ...],
        production_ids: tuple[str, ...],
    ) -> NotationStructureHypothesis | None:
        """Project only the registered composite productions used by prime bases."""
        production_id = str(node.get("production_id", ""))
        if production_id in {
            "sd05.expression.grouped.v1",
            "sd05.expression.grouped.bracket.v1",
        }:
            return make_grouped_expression_hypothesis(
                candidate, node, owner_path, production_ids
            )
        if production_id in {
            "sd05.expression.additive.binary.v1",
            "sd05.expression.additive.binary.right.v1",
        }:
            return make_additive_expression_hypothesis(
                candidate, node, owner_path, production_ids
            )
        if production_id in {
            "sd05.function.application.v1",
            "sd05.function.application.ambiguous.v1",
        }:
            return make_function_application_hypothesis(
                candidate, node, owner_path, production_ids
            )
        if production_id == "sd05.lexical.identifier_alternative.v1":
            return make_identifier_expression_hypothesis(
                candidate, node, owner_path, production_ids
            )
        if production_id == prime_production_id:
            return make_prime_hypothesis(
                candidate, node, owner_path, production_ids
            )
        if production_id == script_root_production_id:
            return make_composite_script_attachment_hypothesis(
                candidate, node, owner_path, production_ids
            )
        if production_id == script_after_prime_production_id:
            return make_script_after_prime_hypothesis(
                candidate, node, owner_path, production_ids
            )
        if production_id == "notation.function.application.prime.v1":
            return make_function_prime_hypothesis(
                candidate, node, owner_path, production_ids
            )
        if production_id in {
            "sd05.expression.script_attachment.postfix_list.v1",
            "sd05.expression.script_attachment.unary_postfix_list.v1",
        }:
            return make_composite_script_attachment_hypothesis(
                candidate, node, owner_path, production_ids
            )
        admission = SD05_PRODUCTION_ADMISSION.get(production_id)
        if admission is None:
            record_unsupported_expression(candidate, node)
            return None
        disposition = admission.manifest_entry.admission_disposition

        # Transparent wrappers: recurse on the single child without
        # creating a structural boundary.
        if disposition == "TRANSPARENT_WRAPPER":
            child_positions = [
                p for p in admission.rhs_role_map.positions
                if p.position_kind == "child"
            ]
            if len(child_positions) != 1:
                return None
            rhs = node.get("rhs_children", ())
            if not isinstance(rhs, list) or child_positions[0].rhs_index >= len(rhs):
                return None
            child = rhs[child_positions[0].rhs_index]
            if not isinstance(child, dict):
                return None
            return make_composite_expression_hypothesis(
                candidate, child, owner_path, production_ids
            )

        # Lexical leaves: project a single token as a leaf hypothesis.
        if disposition == "LEXICAL_ONLY":
            token_positions = [
                p for p in admission.rhs_role_map.positions
                if p.position_kind == "token"
            ]
            if len(token_positions) != 1:
                record_unsupported_expression(candidate, node)
                return None
            rhs = node.get("rhs_children", ())
            if not isinstance(rhs, list) or token_positions[0].rhs_index >= len(rhs):
                return None
            token_node = rhs[token_positions[0].rhs_index]
            if not isinstance(token_node, dict):
                return None
            token_ids = tuple(token_node.get("token_ids", ()))
            if len(token_ids) != 1 or token_ids[0] not in tokens_by_id:
                return None
            reference = token_reference(
                token_ids[0],
                cast("StructureComponentRole", token_positions[0].role),
                None,
                rule_id=production_id,
            )
            if reference is None:
                return None
            structure_kind = admission.structure_kind
            if structure_kind is None and production_id in _COMPOSITE_EXPRESSION_PRODUCTION_KINDS and (
                token_positions[0].role in {"identifier", "numeric_value"}
            ):
                structure_kind = _COMPOSITE_EXPRESSION_PRODUCTION_KINDS[production_id]
            if structure_kind is None:
                record_unsupported_expression(candidate, node)
                return None
            return make_grammar_root_hypothesis(
                candidate,
                node,
                owner_path,
                production_ids,
                expected_disposition="LEXICAL_ONLY",
                structure_kind=cast("StructureKindName", structure_kind),
                component_list_kind=None,
                direct_components=(reference[0],),
                role_assignments=(reference[1],),
            )

        # Structural roots: dispatch to production-specific handlers.
        if disposition != "STRUCTURAL_ROOT":
            record_unsupported_expression(candidate, node)
            return None

        if production_id in {
            "sd05.expression.additive.binary.v1",
            "sd05.expression.additive.binary.right.v1",
        }:
            return _make_binary_expression_hypothesis(
                candidate, node, owner_path, production_ids,
                left_role="additive_left_operand",
                marker_role="additive_operator",
                right_role="additive_right_operand",
                structure_kind="nary_expression",
            )
        if production_id == "sd05.expression.multiplicative.v1":
            return _make_binary_expression_hypothesis(
                candidate, node, owner_path, production_ids,
                left_role="multiplicative_left_operand",
                marker_role="multiplicative_operator",
                right_role="multiplicative_right_operand",
                structure_kind="nary_expression",
            )
        if production_id == "sd05.expression.multiplicative.division.right.v1":
            return _make_binary_expression_hypothesis(
                candidate, node, owner_path, production_ids,
                left_role="multiplicative_left_operand",
                marker_role="division_marker",
                right_role="multiplicative_right_operand",
                structure_kind="nary_expression",
            )
        if production_id == "sd05.expression.power.v1":
            return _make_binary_expression_hypothesis(
                candidate, node, owner_path, production_ids,
                left_role="power_base",
                marker_role="power_marker",
                right_role="power_exponent",
                structure_kind="power",
            )
        if production_id == "sd05.expression.power.unary_tighter.v1":
            return _make_binary_expression_hypothesis(
                candidate, node, owner_path, production_ids,
                left_role="power_base",
                marker_role="power_marker",
                right_role="power_exponent",
                structure_kind="power",
            )
        if production_id in {
            "sd05.expression.juxtaposition.standard.v1",
            "sd05.expression.juxtaposition.v1",
        }:
            return _make_binary_expression_hypothesis(
                candidate, node, owner_path, production_ids,
                left_role="multiplicative_left_operand",
                marker_role=None,
                right_role="multiplicative_right_operand",
                structure_kind="nary_expression",
            )
        if production_id == "sd05.expression.unary.v1":
            return _make_unary_expression_hypothesis(
                candidate, node, owner_path, production_ids,
                marker_role="prefix_operator",
                operand_role="unary_operand",
                structure_kind="expression",
            )
        if production_id == "sd05.expression.unary.tight_prefix.v1":
            return _make_unary_expression_hypothesis(
                candidate, node, owner_path, production_ids,
                marker_role="prefix_operator",
                operand_role="unary_operand",
                structure_kind="expression",
            )
        record_unsupported_expression(candidate, node)
        return None

    def _make_binary_expression_hypothesis(
        candidate: NotationCandidate,
        node: dict[str, object],
        owner_path: tuple[NotationOwnerReference, ...],
        production_ids: tuple[str, ...],
        *,
        left_role: StructureComponentRole,
        marker_role: NotationMarkerRole | None,
        right_role: StructureComponentRole,
        structure_kind: StructureKindName,
    ) -> NotationStructureHypothesis | None:
        """Build a binary structural hypothesis for one registered production."""
        production_id = str(node.get("production_id", ""))
        admission = SD05_PRODUCTION_ADMISSION.get(production_id)
        if admission is None:
            return None
        left_index: int | None = None
        marker_index: int | None = None
        right_index: int | None = None
        for position in admission.rhs_role_map.positions:
            if position.position_kind == "child" and position.role == left_role:
                left_index = position.rhs_index
            elif (
                marker_role is not None
                and position.position_kind == "marker"
                and position.role == marker_role
            ):
                marker_index = position.rhs_index
            elif position.position_kind == "child" and position.role == right_role:
                right_index = position.rhs_index
        if left_index is None or right_index is None or (
            marker_role is not None and marker_index is None
        ):
            return None
        rhs = node.get("rhs_children", ())
        rhs_positions = admission.rhs_role_map.positions
        if (
            not isinstance(rhs, list)
            or len(rhs) != len(rhs_positions)
            or {item.rhs_index for item in rhs_positions} != set(range(len(rhs)))
            or left_index >= len(rhs)
            or right_index >= len(rhs)
        ):
            return None
        left_node = rhs[left_index]
        right_node = rhs[right_index]
        if not all(isinstance(item, dict) for item in (left_node, right_node)):
            return None
        left = make_composite_expression_hypothesis(
            candidate, left_node, owner_path, production_ids
        )
        right = make_composite_expression_hypothesis(
            candidate, right_node, owner_path, production_ids
        )
        if left is None or right is None:
            return None
        marker_references: tuple[NotationMarkerRoleReference, ...] = ()
        if marker_role is not None and marker_index is not None:
            marker_node = rhs[marker_index]
            if not isinstance(marker_node, dict):
                return None
            marker_projection = make_marker_references_for_rhs(
                candidate, marker_node, marker_role, owner_path
            )
            if marker_projection is None:
                return None
            marker_references = marker_projection[0]
        left_reference = child_reference(
            left, left_role, None, production_id
        )
        right_reference = child_reference(
            right, right_role, None, production_id
        )
        ordered_components: list[
            tuple[int, NotationDirectComponentReference, NotationComponentRoleAssignment]
        ] = [
            (left_index, left_reference[0], left_reference[1]),
            (right_index, right_reference[0], right_reference[1]),
        ]
        ordered_components.sort(key=lambda item: item[0])
        hypothesis = make_grammar_root_hypothesis(
            candidate,
            node,
            owner_path,
            production_ids,
            expected_disposition="STRUCTURAL_ROOT",
            structure_kind=structure_kind,
            component_list_kind=None,
            direct_components=tuple(item[1] for item in ordered_components),
            role_assignments=tuple(item[2] for item in ordered_components),
            children=(left, right),
            marker_references=marker_references,
        )
        if hypothesis is not None:
            output.extend((left, right))
        return hypothesis

    def _make_unary_expression_hypothesis(
        candidate: NotationCandidate,
        node: dict[str, object],
        owner_path: tuple[NotationOwnerReference, ...],
        production_ids: tuple[str, ...],
        *,
        marker_role: NotationMarkerRole,
        operand_role: StructureComponentRole,
        structure_kind: StructureKindName,
    ) -> NotationStructureHypothesis | None:
        """Build a unary structural hypothesis for one registered production."""
        production_id = str(node.get("production_id", ""))
        admission = SD05_PRODUCTION_ADMISSION.get(production_id)
        if admission is None:
            return None
        marker_index: int | None = None
        operand_index: int | None = None
        for position in admission.rhs_role_map.positions:
            if position.position_kind == "marker" and position.role == marker_role:
                marker_index = position.rhs_index
            elif position.position_kind == "child" and position.role == operand_role:
                operand_index = position.rhs_index
        if marker_index is None or operand_index is None:
            return None
        rhs = node.get("rhs_children", ())
        if not isinstance(rhs, list) or marker_index >= len(rhs) or operand_index >= len(rhs):
            return None
        marker_node = rhs[marker_index]
        operand_node = rhs[operand_index]
        if not all(isinstance(item, dict) for item in (marker_node, operand_node)):
            return None
        operand = make_composite_expression_hypothesis(
            candidate, operand_node, owner_path, production_ids
        )
        if operand is None:
            return None
        marker_projection = make_marker_references_for_rhs(
            candidate, marker_node, marker_role, owner_path
        )
        if marker_projection is None:
            return None
        operand_reference = child_reference(
            operand, operand_role, None, production_id
        )
        hypothesis = make_grammar_root_hypothesis(
            candidate,
            node,
            owner_path,
            production_ids,
            expected_disposition="STRUCTURAL_ROOT",
            structure_kind=structure_kind,
            component_list_kind=None,
            direct_components=(operand_reference[0],),
            role_assignments=(operand_reference[1],),
            children=(operand,),
            marker_references=marker_projection[0],
        )
        if hypothesis is not None:
            output.append(operand)
        return hypothesis

    def make_script_cluster_hypothesis(
        candidate: NotationCandidate,
        node: dict[str, object],
        owner_path: tuple[NotationOwnerReference, ...],
        production_ids: tuple[str, ...],
    ) -> NotationStructureHypothesis | None:
        forest_id = forest_node_id(candidate, node)
        rhs = node.get("rhs_children", ())
        if forest_id is None or not isinstance(rhs, list) or len(rhs) != 2:
            return None
        base_node, list_node = rhs
        if not isinstance(base_node, dict) or not isinstance(list_node, dict):
            return None
        base_token_ids = tuple(base_node.get("token_ids", ()))
        if len(base_token_ids) != 1 or base_token_ids[0] not in tokens_by_id:
            return None
        operand_list = make_operand_list(
            candidate, list_node, owner_path, production_ids
        )
        if operand_list is None:
            return None
        source_token_ids = tuple(dict.fromkeys((
            base_token_ids[0], *operand_list.recursive_source_token_ids,
        )))
        root_key = (forest_id, source_token_ids)
        if root_key in seen_roots:
            return None
        base = token_reference(base_token_ids[0], "script_base", None)
        if base is None:
            return None
        list_reference = child_reference(
            operand_list, "script_operand_list", None, production_id
        )
        direct = (base[0], list_reference[0])
        assignments = (base[1], list_reference[1])
        observations = tuple(dict.fromkeys((
            *base[0].source_observation_ids,
            *operand_list.source_observation_ids,
        )))
        coordinate_spaces = {
            observations_by_id[source_id].coordinate_space
            for source_id in observations if source_id in observations_by_id
            and observations_by_id[source_id].coordinate_space is not None
        }
        payload: dict[str, object] = {
            "projected_structure_id": None,
            "structure_kind": "script_cluster",
            "component_list_kind": None,
            "completeness": "complete",
            "missing_role_reason_codes": (),
            "origin_kind": "grammar_root",
            "root_production_id": production_id,
            "grammar_root_node_id": forest_id,
            "synthesis_rule_id": None,
            "structure_kind_schema_version": STRUCTURE_KIND_SCHEMA_VERSION,
            "structure_family_id": _digest({
                "archive_id": spatial_map.archive_id,
                "grammar_root_node_id": forest_id,
                "production_id": production_id,
                "token_ids": list(source_token_ids),
            }),
            "archive_id": spatial_map.archive_id,
            "source_index_sha256": spatial_map.source_index_sha256,
            "page_number": spatial_map.page_number,
            "coordinate_space": next(iter(coordinate_spaces)) if len(coordinate_spaces) == 1 else None,
            "owner_path": owner_path,
            "direct_components": direct,
            "role_assignments": assignments,
            "marker_role_references": (),
            "marker_observation_ids": (),
            "direct_operand_token_ids": base[0].source_token_ids,
            "direct_marker_token_ids": (),
            "recursive_source_token_ids": tuple(sorted(
                set(source_token_ids),
                key=lambda token_id: (
                    tokens_by_id[token_id].source_order_start,
                    tokens_by_id[token_id].source_order_end,
                    token_id,
                ),
            )),
            "source_observation_ids": observations,
            "claim_ids": tuple(sorted({
                str(coverage.claim_id)
                for item in (base[0],) for coverage in item.claim_coverage
            } | set(operand_list.claim_ids))),
            "evidence_edge_ids": (),
            "grammar_candidate_ids": (candidate.candidate_id,),
            "grammar_production_ids": production_ids,
            "enumeration_report_ids": reports,
            "disposition": "candidate",
            "reason_codes": (),
            "rule_version": RESOLVER_RULE_VERSION,
        }
        hypothesis = make_hypothesis(payload)
        output.append(operand_list)
        seen_roots.add(root_key)
        return hypothesis

    for candidate in candidate_set.candidates:
        for alternative in candidate.parse_alternatives:
            if (
                alternative.get("admission_context") != "document_root"
                or not alternative.get("complete", False)
            ):
                continue
            owner_path = candidate.owner_path
            production_ids = tuple(sorted(set(
                str(item) for item in alternative.get("production_ids", ())
            )))
            pending = [alternative.get("root")]
            while pending:
                value = pending.pop()
                if not isinstance(value, dict):
                    continue
                children = value.get("rhs_children", value.get("children", ()))
                if isinstance(children, list):
                    pending.extend(reversed(children))
                node_production_id = value.get("production_id")
                if node_production_id == prime_production_id:
                    project_atomically(lambda: make_prime_hypothesis(
                        candidate, value, owner_path, production_ids
                    ))
                    continue
                if node_production_id == "notation.function.application.prime.v1":
                    project_atomically(lambda: make_function_prime_hypothesis(
                        candidate, value, owner_path, production_ids
                    ))
                    continue
                if node_production_id == script_after_prime_production_id:
                    project_atomically(lambda: make_script_after_prime_hypothesis(
                        candidate, value, owner_path, production_ids
                    ))
                    continue
                if value.get("production_id") != production_id:
                    continue
                project_atomically(lambda: make_script_cluster_hypothesis(
                    candidate, value, owner_path, production_ids
                ))
    unique = {item.hypothesis_id: item for item in output}
    hypotheses = tuple(sorted(unique.values(), key=lambda item: item.hypothesis_id))
    decisions = tuple(sorted(
        unsupported_projection_decisions.values(),
        key=lambda item: item.decision_id,
    ))
    return hypotheses, decisions


def _validate_structure_ownership(
    hypothesis_id: str,
    hypotheses: Mapping[str, NotationStructureHypothesis],
    tokens_by_id: Mapping[str, NotationToken],
    observations_by_id: Mapping[str, SpatialObservation],
    owner_paths_by_observation: Mapping[
        str, tuple[NotationOwnerReference, ...]
    ],
    candidate_set: NotationCandidateSet,
    claims_by_candidate: dict[str, object] | None,
    enumeration_reports_by_id: Mapping[str, NotationEnumerationReport],
    selected_hypothesis_ids: tuple[str, ...],
) -> StructureOwnershipValidationResult:
    """Validate schemas and derive recursive leaves without mutating source records."""
    root = hypotheses.get(hypothesis_id)
    if root is None:
        raise ValueError("ownership validation requires an existing root hypothesis")
    violations: list[StructureOwnershipViolation] = []

    def add(
        code: OwnershipViolationCode,
        *,
        owner_id: str = hypothesis_id,
        role: StructureComponentRole | None = None,
        reference_id: str | None = None,
        related_id: str | None = None,
    ) -> None:
        violations.append(StructureOwnershipViolation(
            code=code,
            hypothesis_id=owner_id,
            component_role=role,
            reference_id=reference_id,
            related_hypothesis_id=related_id,
        ))

    incomplete_codes = {
        "claim_coverage_incomplete", "active_cycle", "missing_child",
        "enumeration_incomplete",
    }
    claims_by_candidate_token_ids = {
        item.candidate_id: item.token_ids for item in candidate_set.candidates
    }
    token_order = {
        item.token_id: (item.source_order_start, item.source_order_end, item.token_id)
        for item in candidate_set.tokens
    }
    recursive_cache: dict[str, set[str]] = {}
    active_path: list[str] = []
    cycle_affected_hypothesis_ids: set[str] = set()

    def expected_claim_coverage(
        token_ids: tuple[str, ...],
    ) -> tuple[CandidateClaimCoverage, ...] | None:
        if claims_by_candidate is None:
            return None
        return _claim_coverage_for_tokens(token_ids, candidate_set, claims_by_candidate)

    def visit(current_id: str) -> set[str]:
        if current_id in recursive_cache:
            return recursive_cache[current_id]
        current = hypotheses.get(current_id)
        if current is None:
            add("missing_child", reference_id=current_id)
            return set()
        if current_id in active_path:
            cycle_affected_hypothesis_ids.update(active_path)
            add("active_cycle", owner_id=active_path[-1], reference_id=current_id)
            return set()
        active_path.append(current_id)
        leaves: set[str] = set()
        schema_rule_id = current.synthesis_rule_id or current.root_production_id or ""
        schema = STRUCTURE_KIND_SCHEMAS.get((
            current.structure_kind, current.component_list_kind,
            current.origin_kind, schema_rule_id,
        ))
        if schema is None:
            add("schema_mismatch", owner_id=current_id, reference_id=schema_rule_id)
        else:
            role_counts: dict[str, int] = defaultdict(int)
            role_reference_kinds = {
                role: set(reference_kinds)
                for role, _minimum, _maximum, reference_kinds
                in schema.required_role_cardinality
            }
            for component in current.direct_components:
                role_counts[component.role] += 1
                if (
                    component.role not in schema.allowed_component_roles
                    or component.reference_kind
                    not in role_reference_kinds.get(component.role, set())
                ):
                    add(
                        "schema_mismatch", owner_id=current_id,
                        role=component.role, reference_id=component.reference_id,
                    )
            for role, minimum, maximum, allowed_kinds in schema.required_role_cardinality:
                count = role_counts.get(role, 0)
                if count < minimum or count > maximum:
                    add(
                        "role_cardinality_violation", owner_id=current_id,
                        role=role,
                    )
                ordinals = sorted(
                    (
                        item.ordinal for item in current.direct_components
                        if item.role == role
                    ),
                    key=lambda ordinal: -1 if ordinal is None else ordinal,
                )
                expected_ordinals = (
                    list(range(count)) if maximum > 1 else [None] * count
                )
                if ordinals != expected_ordinals:
                    add(
                        "role_cardinality_violation", owner_id=current_id,
                        role=role,
                    )
            marker_counts: dict[str, int] = defaultdict(int)
            marker_ordinals: dict[str, list[int | None]] = defaultdict(list)
            marker_role_owner_keys: set[tuple[str, str, int | None]] = set()
            for marker in current.marker_role_references:
                marker_identity = marker.source_token_id or marker.source_observation_id
                marker_role_owner = (marker_identity, marker.role, marker.ordinal)
                if marker_role_owner in marker_role_owner_keys:
                    continue
                marker_role_owner_keys.add(marker_role_owner)
                marker_counts[marker.role] += 1
                marker_ordinals[marker.role].append(marker.ordinal)
                if marker.role not in {
                    marker_role for marker_role, _minimum, _maximum
                    in schema.required_marker_roles
                }:
                    add(
                        "schema_mismatch", owner_id=current_id,
                        reference_id=marker.role,
                    )
            for marker_role, minimum, maximum in schema.required_marker_roles:
                count = marker_counts.get(marker_role, 0)
                if count < minimum or count > maximum:
                    add(
                        "role_cardinality_violation", owner_id=current_id,
                        reference_id=marker_role,
                    )
                ordinals = sorted(
                    marker_ordinals.get(marker_role, ()),
                    key=lambda ordinal: -1 if ordinal is None else ordinal,
                )
                expected_ordinals = (
                    list(range(count)) if maximum > 1 else [None] * count
                )
                if ordinals != expected_ordinals:
                    add(
                        "role_cardinality_violation", owner_id=current_id,
                        reference_id=marker_role,
                    )
            if marker_counts.get("prescript_anchor_open", 0) != marker_counts.get(
                "prescript_anchor_close", 0
            ):
                add(
                    "role_cardinality_violation", owner_id=current_id,
                    reference_id="prescript_anchor_pair",
                )

        if current.completeness == "partial":
            for reason in current.missing_role_reason_codes:
                add("role_cardinality_violation", owner_id=current_id, reference_id=reason)

        direct_reference_counts: dict[
            tuple[StructureComponentRole, ComponentReferenceKind, str, int | None], int
        ] = defaultdict(int)
        for component in current.direct_components:
            direct_reference_counts[(
                component.role,
                component.reference_kind,
                component.reference_id,
                component.ordinal,
            )] += 1
        for reference_key, count in direct_reference_counts.items():
            if count > 1:
                add(
                    "duplicate_direct_reference", owner_id=current_id,
                    role=reference_key[0], reference_id=reference_key[2],
                )

        accepted_assignment_counts: dict[
            tuple[str, AssignmentComponentKind, StructureComponentRole, int | None], int
        ] = defaultdict(int)
        for assignment in current.role_assignments:
            if assignment.disposition == "accepted":
                accepted_assignment_counts[(
                    assignment.component_id,
                    assignment.component_kind,
                    assignment.role,
                    assignment.ordinal,
                )] += 1
        for assignment_key, count in accepted_assignment_counts.items():
            if count > 1:
                add(
                    "duplicate_direct_reference", owner_id=current_id,
                    role=assignment_key[2], reference_id=assignment_key[0],
                )

        local_direct_owners: dict[str, list[StructureComponentRole | None]] = defaultdict(list)
        registered_marker_owners: set[tuple[str, str, int | None]] = set()
        source_observation_union: set[str] = set()
        claim_id_union: set[str] = set()
        observed_coordinate_spaces: set[str] = set()
        child_leaf_sets: dict[str, set[str]] = {}

        for component in current.direct_components:
            expected_kind = (
                "token" if component.reference_kind == "token" else "child_hypothesis"
            )
            assignment_key = (
                component.reference_id,
                expected_kind,
                component.role,
                component.ordinal,
            )
            if accepted_assignment_counts.get(assignment_key, 0) != 1:
                add(
                    "role_cardinality_violation", owner_id=current_id,
                    role=component.role, reference_id=component.reference_id,
                )

            if component.reference_kind == "token":
                token = tokens_by_id.get(component.reference_id)
                if token is None:
                    add(
                        "schema_mismatch", owner_id=current_id,
                        role=component.role, reference_id=component.reference_id,
                    )
                    continue
                local_direct_owners[token.token_id].append(component.role)
                leaves.add(token.token_id)
                source_observation_union.update(token.source_observation_ids)
                if component.source_token_ids != (token.token_id,):
                    add(
                        "schema_mismatch", owner_id=current_id,
                        role=component.role, reference_id=component.reference_id,
                    )
                if component.source_observation_ids != token.source_observation_ids:
                    add(
                        "schema_mismatch", owner_id=current_id,
                        role=component.role, reference_id=component.reference_id,
                    )
                if token.owner_path != current.owner_path:
                    add(
                        "owner_mismatch", owner_id=current_id,
                        role=component.role, reference_id=token.token_id,
                    )
                for observation_id in token.source_observation_ids:
                    observation = observations_by_id.get(observation_id)
                    if observation is None or observation.page_number != current.page_number:
                        add(
                            "schema_mismatch", owner_id=current_id,
                            role=component.role, reference_id=observation_id,
                        )
                        continue
                    source_observation_union.add(observation_id)
                    if observation.coordinate_space is not None:
                        observed_coordinate_spaces.add(observation.coordinate_space)
                    if owner_paths_by_observation.get(observation_id) != current.owner_path:
                        add(
                            "owner_mismatch", owner_id=current_id,
                            role=component.role, reference_id=observation_id,
                        )
                    if (
                        current.coordinate_space is not None
                        and observation.coordinate_space != current.coordinate_space
                    ):
                        add(
                            "coordinate_mismatch", owner_id=current_id,
                            role=component.role, reference_id=observation_id,
                        )
                expected_coverage = expected_claim_coverage((token.token_id,))
                actual_token_coverage = tuple(component.claim_coverage)
                covered = {
                    token_id
                    for item in actual_token_coverage
                    for token_id in item.covered_token_ids
                }
                if (
                    expected_coverage is None
                    or actual_token_coverage != expected_coverage
                    or covered != {token.token_id}
                ):
                    add(
                        "claim_coverage_incomplete", owner_id=current_id,
                        role=component.role, reference_id=token.token_id,
                    )
                claim_id_union.update(
                    str(item.claim_id) for item in actual_token_coverage
                )
            else:
                child = hypotheses.get(component.reference_id)
                if child is None:
                    add(
                        "missing_child", owner_id=current_id,
                        role=component.role, reference_id=component.reference_id,
                    )
                    continue
                if schema is not None and child.structure_kind not in schema.allowed_child_structure_kinds:
                    add(
                        "disallowed_child_kind", owner_id=current_id,
                        role=component.role, reference_id=child.hypothesis_id,
                    )
                if (
                    child.archive_id != current.archive_id
                    or child.source_index_sha256 != current.source_index_sha256
                    or child.page_number != current.page_number
                ):
                    add(
                        "schema_mismatch", owner_id=current_id,
                        role=component.role, reference_id=child.hypothesis_id,
                    )
                if child.owner_path != current.owner_path:
                    add(
                        "owner_mismatch", owner_id=current_id,
                        role=component.role, reference_id=child.hypothesis_id,
                    )
                if child.coordinate_space != current.coordinate_space:
                    add(
                        "coordinate_mismatch", owner_id=current_id,
                        role=component.role, reference_id=child.hypothesis_id,
                    )
                child_leaves = visit(child.hypothesis_id)
                for prior_child_id, prior_leaves in child_leaf_sets.items():
                    for token_id in sorted(prior_leaves.intersection(child_leaves)):
                        add(
                            "leaf_overlap", owner_id=current_id,
                            role=component.role, reference_id=token_id,
                            related_id=prior_child_id,
                        )
                child_leaf_sets[child.hypothesis_id] = set(child_leaves)
                leaves.update(child_leaves)
                source_observation_union.update(child.source_observation_ids)
                claim_id_union.update(child.claim_ids)

        for marker in current.marker_role_references:
            observation = observations_by_id.get(marker.source_observation_id)
            if observation is None or observation.page_number != current.page_number:
                add(
                    "schema_mismatch", owner_id=current_id,
                    reference_id=marker.source_observation_id,
                )
                continue
            source_observation_union.add(marker.source_observation_id)
            if observation.coordinate_space is not None:
                observed_coordinate_spaces.add(observation.coordinate_space)
            if owner_paths_by_observation.get(marker.source_observation_id) != current.owner_path:
                add(
                    "owner_mismatch", owner_id=current_id,
                    reference_id=marker.source_observation_id,
                )
            if marker.owner_path != current.owner_path:
                add(
                    "owner_mismatch", owner_id=current_id,
                    reference_id=marker.source_observation_id,
                )
            if (
                marker.coordinate_space != observation.coordinate_space
                or (current.coordinate_space is not None
                    and observation.coordinate_space != current.coordinate_space)
            ):
                add(
                    "coordinate_mismatch", owner_id=current_id,
                    reference_id=marker.source_observation_id,
                )
            if marker.consuming and marker.source_token_id is not None:
                token = tokens_by_id.get(marker.source_token_id)
                if token is None or marker.source_observation_id not in token.source_observation_ids:
                    add(
                        "schema_mismatch", owner_id=current_id,
                        reference_id=marker.source_token_id,
                    )
                    continue
                if token.owner_path != current.owner_path:
                    add(
                        "owner_mismatch", owner_id=current_id,
                        reference_id=token.token_id,
                    )
                leaves.add(token.token_id)
                source_observation_union.update(token.source_observation_ids)
                marker_owner_key = (token.token_id, marker.role, marker.ordinal)
                if marker_owner_key not in registered_marker_owners:
                    registered_marker_owners.add(marker_owner_key)
                    local_direct_owners[token.token_id].append(None)
                expected_coverage = expected_claim_coverage((token.token_id,))
                if expected_coverage is None or marker.claim_coverage != expected_coverage:
                    add(
                        "claim_coverage_incomplete", owner_id=current_id,
                        reference_id=token.token_id,
                    )
                claim_id_union.update(str(item.claim_id) for item in marker.claim_coverage)

        for token_id, owners in local_direct_owners.items():
            if len(owners) > 1:
                for component_role in owners:
                    add(
                        "duplicate_direct_token_owner", owner_id=current_id,
                        role=component_role, reference_id=token_id,
                    )

        direct_owned_token_ids = set(local_direct_owners)
        for child_id, child_leaves in child_leaf_sets.items():
            for token_id in sorted(direct_owned_token_ids.intersection(child_leaves)):
                add(
                    "duplicate_direct_token_owner", owner_id=current_id,
                    reference_id=token_id, related_id=child_id,
                )

        for report_id in current.enumeration_report_ids:
            report = enumeration_reports_by_id.get(report_id)
            if report is None or not report.complete:
                add(
                    "enumeration_incomplete", owner_id=current_id,
                    reference_id=report_id,
                )
        if tuple(sorted(source_observation_union)) != tuple(sorted(current.source_observation_ids)):
            add("schema_mismatch", owner_id=current_id, reference_id="source_observation_ids")
        if len(observed_coordinate_spaces) > 1 or (
            current.coordinate_space is not None
            and observed_coordinate_spaces
            and observed_coordinate_spaces != {current.coordinate_space}
        ):
            add("coordinate_mismatch", owner_id=current_id, reference_id="coordinate_space")
        if tuple(sorted(claim_id_union)) != current.claim_ids:
            add("claim_coverage_incomplete", owner_id=current_id, reference_id="claim_ids")
        ordered_leaves = tuple(sorted(
            leaves,
            key=lambda token_id: token_order.get(token_id, ((), (), token_id)),
        ))
        if (
            current_id not in cycle_affected_hypothesis_ids
            and ordered_leaves != current.recursive_source_token_ids
        ):
            add("schema_mismatch", owner_id=current_id, reference_id="recursive_source_token_ids")
        active_path.pop()
        recursive_cache[current_id] = leaves
        return leaves

    root_leaves = visit(hypothesis_id)

    child_parent_map: dict[str, list[str]] = defaultdict(list)
    direct_token_owner_map: dict[str, list[str]] = defaultdict(list)
    for selected_id in selected_hypothesis_ids:
        selected = hypotheses.get(selected_id)
        if selected is None:
            continue
        for component in selected.direct_components:
            if component.reference_kind == "child_hypothesis":
                child_parent_map[component.reference_id].append(selected_id)
            else:
                direct_token_owner_map[component.reference_id].append(selected_id)
        for marker in selected.marker_role_references:
            if marker.consuming and marker.source_token_id is not None:
                direct_token_owner_map[marker.source_token_id].append(selected_id)

    def reaches(ancestor_id: str, descendant_id: str, seen: set[str] | None = None) -> bool:
        if ancestor_id == descendant_id:
            return True
        seen_ids = set() if seen is None else seen
        if ancestor_id in seen_ids:
            return False
        seen_ids.add(ancestor_id)
        ancestor = hypotheses.get(ancestor_id)
        if ancestor is None:
            return False
        return any(
            component.reference_kind == "child_hypothesis"
            and (
                component.reference_id == descendant_id
                or reaches(component.reference_id, descendant_id, seen_ids)
            )
            for component in ancestor.direct_components
        )

    for token_id, owner_ids in direct_token_owner_map.items():
        unique_owners = tuple(sorted(set(owner_ids)))
        if len(unique_owners) > 1 and hypothesis_id in unique_owners:
            for related_id in unique_owners:
                if related_id != hypothesis_id:
                    add(
                        "duplicate_direct_token_owner", owner_id=hypothesis_id,
                        reference_id=token_id, related_id=related_id,
                    )
    for child_id, parent_ids in child_parent_map.items():
        unique_parents = tuple(sorted(set(parent_ids)))
        if len(unique_parents) > 1 and (
            hypothesis_id in unique_parents or hypothesis_id == child_id
        ):
            related_ids = (
                tuple(item for item in unique_parents if item != hypothesis_id)
                if hypothesis_id in unique_parents
                else unique_parents
            )
            for related_id in related_ids:
                add(
                    "multiple_child_parents", owner_id=hypothesis_id,
                    reference_id=child_id, related_id=related_id,
                )

    for other_id in selected_hypothesis_ids:
        if other_id == hypothesis_id or other_id not in hypotheses:
            continue
        if reaches(hypothesis_id, other_id) or reaches(other_id, hypothesis_id):
            continue
        other_leaves = recursive_cache.get(other_id)
        if other_leaves is None:
            # Derive competing coverage without importing that alternative's
            # local validation failures into this root's result.
            prior_violation_count = len(violations)
            other_leaves = visit(other_id)
            del violations[prior_violation_count:]
        overlap = root_leaves.intersection(other_leaves)
        if overlap:
            for token_id in sorted(overlap):
                add(
                    "leaf_overlap", owner_id=hypothesis_id,
                    reference_id=token_id, related_id=other_id,
                )

    ordered_violations = tuple(sorted(
        set(violations),
        key=lambda item: (
            item.code, item.component_role or "", item.reference_id or "",
            item.related_hypothesis_id or "", item.hypothesis_id,
        ),
    ))
    reason_codes = tuple(sorted({item.code for item in ordered_violations}))
    if any(item.code not in incomplete_codes for item in ordered_violations):
        disposition: OwnershipDisposition = "invalid"
    elif ordered_violations:
        disposition = "incomplete"
    else:
        disposition = "valid"
    return StructureOwnershipValidationResult(
        hypothesis_id=hypothesis_id,
        disposition=disposition,
        recursive_source_token_ids=tuple(sorted(
            root_leaves,
            key=lambda token_id: token_order.get(token_id, ((), (), token_id)),
        )),
        violations=ordered_violations,
        reason_codes=reason_codes,
    )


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


@dataclass(frozen=True, slots=True)
class _ScriptTokenGroup:
    owner_path: tuple[NotationOwnerReference, ...]
    line_key: tuple[tuple[tuple[str, str], ...], tuple[int, ...]]
    script_tokens: tuple[NotationToken, ...]
    marker_tokens: tuple[NotationToken, ...]
    sequence_start_index: int
    sequence_end_index: int
    vertical_role: Literal["upper", "lower"] | None
    vertical_role_basis: Literal[
        "explicit_marker", "unicode_script", "geometry_only", "unresolved",
    ]
    script_slot_kind: Literal["single", "paired", "unresolved"]

    @property
    def script_token_ids(self) -> tuple[str, ...]:
        return tuple(item.token_id for item in self.script_tokens)

    @property
    def script_marker_token_ids(self) -> tuple[str, ...]:
        return tuple(item.token_id for item in self.marker_tokens)


def _script_enumeration_report(
    *,
    archive_id: str,
    source_index_sha256: str,
    page_number: int,
    group_id: str,
    attempted: int,
    emitted_candidate_ids: tuple[str, ...],
    last_key: tuple[str, ...] | None,
    next_key: tuple[str, ...] | None,
    limit_name: str,
    limit_value: int,
    complete: bool,
    reason_code: str | None,
) -> NotationEnumerationReport:
    payload: dict[str, object] = {
        "producer_id": "notation_neutral_script_candidates",
        "scope_identity": (
            archive_id,
            source_index_sha256,
            str(page_number),
            group_id,
        ),
        "rule_version": RESOLVER_RULE_VERSION,
        "limit_name": limit_name,
        "limit_value": limit_value,
        "attempted_count": attempted,
        "emitted_count": len(emitted_candidate_ids),
        "emitted_candidate_ids": emitted_candidate_ids,
        "last_examined_candidate_key": last_key,
        "next_unprocessed_candidate_key": next_key,
        "complete": complete,
        "reason_code": reason_code,
    }
    return NotationEnumerationReport(
        report_id=_digest(payload),
        **payload,
    )


def _shared_script_comparison_budget(
    graph: NotationRelationshipGraph,
) -> tuple[int, int, str | None]:
    """Use the relationship graph's existing comparison budget remainder."""
    row_reports = [
        item for item in graph.enumeration_reports
        if item.producer_id == "notation_row_hypotheses"
        and item.limit_name == "max_geometry_comparisons"
    ]
    if len(row_reports) != 1:
        return 0, 0, "relationship_comparison_budget_unavailable"
    report = row_reports[0]
    if not report.complete:
        return 0, report.limit_value, "relationship_enumeration_incomplete"
    return max(0, report.limit_value - report.attempted_count), report.limit_value, None


def _neutral_script_attachment_candidates(
    graph: NotationRelationshipGraph,
    candidate_set: NotationCandidateSet,
) -> tuple[
    tuple[NeutralScriptAttachmentCandidate, ...],
    tuple[NotationEnumerationReport, ...],
]:
    """Enumerate neutral source-order script/base alternatives lazily.

    Exact Unicode direction and explicit markers are retained as lexical role
    evidence. Unqualified geometry can add a candidate or describe it, but no
    coordinate tolerance controls candidate inclusion, grouping or nesting.
    """
    positions = {item.observation_id: item for item in graph.script_positions}
    tokens_by_line: dict[
        tuple[tuple[tuple[str, str], ...], tuple[int, ...]], list[NotationToken]
    ] = defaultdict(list)

    for token in candidate_set.tokens:
        if len(token.source_order_start) < 3:
            continue
        # Provider lines are observations, not canonical attachment boundaries.
        line_key = (notation_owner_key(token.owner_path), ())
        tokens_by_line[line_key].append(token)

    for line_tokens in tokens_by_line.values():
        line_tokens.sort(key=lambda item: (
            item.source_order_start, item.source_order_end, item.token_id
        ))

    provider_edges_by_pair: dict[
        tuple[str, str], list[NotationRelationshipCandidate]
    ] = defaultdict(list)
    provider_sources_by_target: dict[str, set[str]] = defaultdict(set)
    provider_targets_by_source: dict[str, set[str]] = defaultdict(set)
    for edge in graph.candidates:
        if edge.relationship_kind == "provider_sequence":
            provider_edges_by_pair[(
                edge.source_observation_id, edge.target_observation_id
            )].append(edge)
            provider_sources_by_target[edge.target_observation_id].add(
                edge.source_observation_id
            )
            provider_targets_by_source[edge.source_observation_id].add(
                edge.target_observation_id
            )

    def contiguous(left: NotationToken, right: NotationToken) -> bool:
        return bool(
            left.source_observation_ids
            and right.source_observation_ids
            and provider_edges_by_pair.get((
                left.source_observation_ids[-1], right.source_observation_ids[0]
            ))
        )

    def base_measurements(
        base_tokens: tuple[NotationToken, ...],
        script_tokens: tuple[NotationToken, ...],
    ) -> dict[str, float]:
        expected_observation_count = sum(
            len(item.source_observation_ids)
            for item in (*base_tokens, *script_tokens)
        )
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
        if len(base_positions) + len(script_positions) != expected_observation_count:
            return {}
        bases = [*base_positions, *script_positions]
        coordinate_spaces = {item.coordinate_space for item in bases}
        writing_directions = {item.writing_direction for item in bases}
        writing_modes = {item.writing_mode for item in bases}
        if (
            len(coordinate_spaces) != 1
            or len(writing_directions) != 1
            or len(writing_modes) != 1
        ):
            return {}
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
    reports: list[NotationEnumerationReport] = []
    comparison_budget, _comparison_limit, upstream_reason = (
        _shared_script_comparison_budget(graph)
    )
    output_by_script_group: dict[tuple[str, ...], list[str]] = defaultdict(list)

    def source_token_role(token: NotationToken) -> Literal["upper", "lower"] | None:
        return token.script_vertical_role

    for line_key, line_tokens in sorted(tokens_by_line.items(), key=lambda item: item[0]):
        token_index_by_id = {
            token.token_id: index for index, token in enumerate(line_tokens)
        }
        token_index_by_observation = {
            observation_id: index
            for index, token in enumerate(line_tokens)
            for observation_id in token.source_observation_ids
        }
        groups_by_key: dict[tuple[object, ...], _ScriptTokenGroup] = {}
        explicit_marker_groups: list[tuple[str, _ScriptTokenGroup]] = []

        def retain_group(group: _ScriptTokenGroup) -> None:
            # Unknown coordinates do not establish incompatibility. Known
            # coordinate spaces, including marker evidence, must agree.
            known_spaces = {
                positions[source_id].coordinate_space
                for token in (*group.script_tokens, *group.marker_tokens)
                for source_id in token.source_observation_ids
                if source_id in positions
            }
            if len(known_spaces) > 1:
                return
            group_key = (
                notation_owner_key(group.owner_path),
                group.line_key[1],
                group.sequence_start_index,
                group.sequence_end_index,
                group.script_token_ids,
                group.script_marker_token_ids,
                group.vertical_role,
                group.vertical_role_basis,
                group.script_slot_kind,
            )
            groups_by_key.setdefault(group_key, group)

        for marker_index, marker in enumerate(line_tokens):
            if marker.text not in {"^", "_"} or marker_index + 1 >= len(line_tokens):
                continue
            first_operand_index = marker_index + 1
            first_operand = line_tokens[first_operand_index]
            if first_operand.text.isspace() or not contiguous(marker, first_operand):
                continue
            operand_end = first_operand_index
            while operand_end + 1 < len(line_tokens):
                current = line_tokens[operand_end]
                next_token = line_tokens[operand_end + 1]
                if (
                    next_token.text.isspace()
                    or next_token.text in {"^", "_"}
                    or not contiguous(current, next_token)
                    or any(
                        alternative.kind in {
                            "operator_candidate", "delimiter_candidate",
                            "punctuation_candidate",
                        }
                        for alternative in next_token.alternatives
                    )
                ):
                    break
                operand_end += 1
            # Retain every prefix; a maximal run is not an authoritative operand.
            for selected_end in range(first_operand_index, operand_end + 1):
                operand_tokens = tuple(line_tokens[first_operand_index:selected_end + 1])
                group = _ScriptTokenGroup(
                    owner_path=marker.owner_path,
                    line_key=line_key,
                    script_tokens=operand_tokens,
                    marker_tokens=(marker,),
                    sequence_start_index=marker_index,
                    sequence_end_index=selected_end,
                    vertical_role="upper" if marker.text == "^" else "lower",
                    vertical_role_basis="explicit_marker",
                    script_slot_kind="single",
                )
                explicit_marker_groups.append((marker.text, group))
                retain_group(group)

        for first_marker_text, first_group in explicit_marker_groups:
            for second_marker_text, second_group in explicit_marker_groups:
                if (
                    first_group.sequence_end_index + 1 != second_group.sequence_start_index
                    or first_marker_text == second_marker_text
                    or not contiguous(
                        line_tokens[first_group.sequence_end_index],
                        line_tokens[second_group.sequence_start_index],
                    )
                ):
                    continue
                retain_group(_ScriptTokenGroup(
                    owner_path=first_group.owner_path,
                    line_key=line_key,
                    script_tokens=tuple(sorted(
                        (*first_group.script_tokens, *second_group.script_tokens),
                        key=lambda item: (
                            item.source_order_start, item.source_order_end, item.token_id
                        ),
                    )),
                    marker_tokens=(
                        *first_group.marker_tokens, *second_group.marker_tokens
                    ),
                    sequence_start_index=first_group.sequence_start_index,
                    sequence_end_index=second_group.sequence_end_index,
                    vertical_role=None,
                    vertical_role_basis="unresolved",
                    script_slot_kind="paired",
                ))

        lexical_script_indices = [
            index for index, token in enumerate(line_tokens)
            if token.is_script_candidate
            and not token.text.isspace()
        ]
        for index in lexical_script_indices:
            token = line_tokens[index]
            role = source_token_role(token)
            retain_group(_ScriptTokenGroup(
                owner_path=token.owner_path,
                line_key=line_key,
                script_tokens=(token,),
                marker_tokens=(),
                sequence_start_index=index,
                sequence_end_index=index,
                vertical_role=role,
                vertical_role_basis=("unicode_script" if role is not None else "unresolved"),
                script_slot_kind="single",
            ))

        lexical_runs: list[list[int]] = []
        current_run: list[int] = []
        for index in lexical_script_indices:
            if current_run and (
                index != current_run[-1] + 1
                or not contiguous(line_tokens[current_run[-1]], line_tokens[index])
            ):
                lexical_runs.append(current_run)
                current_run = []
            current_run.append(index)
        if current_run:
            lexical_runs.append(current_run)
        for run in lexical_runs:
            for start_offset in range(len(run)):
                for end_offset in range(start_offset + 1, len(run) + 1):
                    selected_indices = run[start_offset:end_offset]
                    if len(selected_indices) == 1:
                        continue
                    run_tokens = tuple(line_tokens[index] for index in selected_indices)
                    roles = {source_token_role(item) for item in run_tokens}
                    if roles == {"upper", "lower"}:
                        vertical_role = None
                        role_basis: Literal[
                            "explicit_marker", "unicode_script", "geometry_only", "unresolved",
                        ] = "unresolved"
                        slot_kind: Literal["single", "paired", "unresolved"] = "paired"
                    elif len(roles) == 1 and None not in roles:
                        vertical_role = next(iter(roles))
                        role_basis = "unicode_script"
                        slot_kind = "single"
                    else:
                        vertical_role = None
                        role_basis = "unresolved"
                        slot_kind = "unresolved"
                    retain_group(_ScriptTokenGroup(
                        owner_path=run_tokens[0].owner_path,
                        line_key=line_key,
                        script_tokens=run_tokens,
                        marker_tokens=(),
                        sequence_start_index=selected_indices[0],
                        sequence_end_index=selected_indices[-1],
                        vertical_role=vertical_role,
                        vertical_role_basis=role_basis,
                        script_slot_kind=slot_kind,
                    ))

        geometry_script_indices = [
            index for index, token in enumerate(line_tokens)
            if (
                not token.is_script_candidate
                and any(
                    source_id in positions for source_id in token.source_observation_ids
                )
                and not token.text.isspace()
            )
        ]
        for index in geometry_script_indices:
            token = line_tokens[index]
            retain_group(_ScriptTokenGroup(
                owner_path=token.owner_path,
                line_key=line_key,
                script_tokens=(token,),
                marker_tokens=(),
                sequence_start_index=index,
                sequence_end_index=index,
                vertical_role=None,
                vertical_role_basis="geometry_only",
                script_slot_kind="single",
            ))

        script_groups = tuple(sorted(
            groups_by_key.values(),
            key=lambda item: (
                item.sequence_start_index,
                item.sequence_end_index,
                item.script_token_ids,
                item.script_marker_token_ids,
                item.script_slot_kind,
            ),
        ))

        for group in script_groups:
            script_observation_ids = tuple(
                source_id
                for token in group.script_tokens
                for source_id in token.source_observation_ids
            )
            script_positions = [
                positions.get(source_id) for source_id in script_observation_ids
            ]
            known_script_positions = [
                item for item in script_positions if item is not None
            ]
            script_coordinate_spaces = {
                item.coordinate_space for item in known_script_positions
            }
            script_directions = {
                item.writing_direction for item in known_script_positions
            }
            script_modes = {item.writing_mode for item in known_script_positions}
            has_complete_script_frame = (
                len(known_script_positions) == len(script_observation_ids)
                and len(script_coordinate_spaces) == 1
                and len(script_directions) == 1
                and len(script_modes) == 1
            )
            coordinate_space = (
                next(iter(script_coordinate_spaces))
                if has_complete_script_frame else None
            )
            writing_direction = (
                next(iter(script_directions)) if has_complete_script_frame else None
            )
            writing_mode = next(iter(script_modes)) if has_complete_script_frame else None
            offsets = [
                positions[source_id].normal_offset_from_line_reference
                if source_id in positions else None
                for source_id in script_observation_ids
            ]
            known_offsets = [item for item in offsets if item is not None]
            position_label: Literal["raised", "lowered"] | None = None
            if has_complete_script_frame and known_offsets:
                if all(value < 0 for value in known_offsets):
                    position_label = "raised"
                elif all(value > 0 for value in known_offsets):
                    position_label = "lowered"

            group_identity = _digest({
                "archive_id": candidate_set.archive_id,
                "source_index_sha256": candidate_set.source_index_sha256,
                "page_number": candidate_set.page_number,
                "owner_path": [item.model_dump(mode="json") for item in group.owner_path],
                "line_key": list(group.line_key[1]),
                "sequence_start_index": group.sequence_start_index,
                "sequence_end_index": group.sequence_end_index,
                "script_token_ids": list(group.script_token_ids),
                "script_marker_token_ids": list(group.script_marker_token_ids),
                "slot_kind": group.script_slot_kind,
                "rule_version": RESOLVER_RULE_VERSION,
            })

            first_script_token = line_tokens[group.sequence_start_index]
            last_script_token = line_tokens[group.sequence_end_index]
            script_sequence_indices = tuple(sorted(
                token_index_by_id[token.token_id]
                for token in (*group.marker_tokens, *group.script_tokens)
                if token.token_id in token_index_by_id
            ))
            incoming_base_indices = sorted({
                token_index_by_observation[source_observation_id]
                for source_observation_id in provider_sources_by_target.get(
                    first_script_token.source_observation_ids[0], ()
                )
                if source_observation_id in token_index_by_observation
                and token_index_by_observation[source_observation_id]
                < group.sequence_start_index
            })
            outgoing_base_indices = sorted({
                token_index_by_observation[target_observation_id]
                for target_observation_id in provider_targets_by_source.get(
                    last_script_token.source_observation_ids[-1], ()
                )
                if target_observation_id in token_index_by_observation
                and token_index_by_observation[target_observation_id]
                > group.sequence_end_index
            })

            def base_intervals():
                seen_intervals: set[tuple[str, int, int]] = set()
                for endpoint_index in incoming_base_indices:
                    run_start = endpoint_index
                    while run_start > 0:
                        previous = line_tokens[run_start - 1]
                        current = line_tokens[run_start]
                        if (
                            previous.text.isspace()
                            or previous.text in {"^", "_"}
                            or current.text.isspace()
                            or current.text in {"^", "_"}
                            or not contiguous(previous, current)
                        ):
                            break
                        run_start -= 1
                    for start_index in range(run_start, endpoint_index + 1):
                        interval = ("before_script", start_index, endpoint_index)
                        if interval not in seen_intervals:
                            seen_intervals.add(interval)
                            yield interval
                for endpoint_index in outgoing_base_indices:
                    run_end = endpoint_index
                    while run_end + 1 < len(line_tokens):
                        current = line_tokens[run_end]
                        following = line_tokens[run_end + 1]
                        if (
                            current.text.isspace()
                            or current.text in {"^", "_"}
                            or following.text.isspace()
                            or following.text in {"^", "_"}
                            or not contiguous(current, following)
                        ):
                            break
                        run_end += 1
                    for end_index in range(endpoint_index, run_end + 1):
                        interval = ("after_script", endpoint_index, end_index)
                        if interval not in seen_intervals:
                            seen_intervals.add(interval)
                            yield interval

            def interval_key(
                relation: Literal["before_script", "after_script"],
                start_index: int,
                end_index: int,
                edge_ids: tuple[str, ...] = (),
            ) -> tuple[str, ...]:
                first_token = line_tokens[start_index]
                last_token = line_tokens[end_index]
                return (
                    relation,
                    "start",
                    ".".join(str(item) for item in first_token.source_order_start),
                    "end",
                    ".".join(str(item) for item in last_token.source_order_end),
                    "edges",
                    *edge_ids,
                    "tokens",
                    *(line_tokens[index].token_id for index in range(start_index, end_index + 1)),
                )

            base_candidates: list[NeutralScriptBaseCandidate] = []
            emitted_base_ids: list[str] = []
            attempted = 0
            last_key: tuple[str, ...] | None = None
            next_key: tuple[str, ...] | None = None
            report_limit_name = "max_base_alternatives_per_script_group"
            report_limit_value = _MAX_NEUTRAL_BASE_ALTERNATIVES
            reason_code: str | None = upstream_reason
            complete = upstream_reason is None
            group_comparison_limit = comparison_budget
            if upstream_reason is not None:
                upstream_report = next((
                    item for item in graph.enumeration_reports
                    if item.producer_id == "notation_row_hypotheses"
                    and item.limit_name == "max_geometry_comparisons"
                    and not item.complete
                ), None)
                report_limit_name = "max_geometry_comparisons"
                report_limit_value = group_comparison_limit
                next_key = (
                    (
                        "relationship_report_frontier",
                        upstream_report.report_id,
                        *(upstream_report.next_unprocessed_candidate_key or ()),
                    )
                    if upstream_report is not None
                    else ("relationship_budget_unavailable", upstream_reason, group_identity)
                )

            for relation, start_index, end_index in (
                base_intervals() if complete else ()
            ):
                if comparison_budget <= 0:
                    next_key = interval_key(relation, start_index, end_index)
                    report_limit_name = "max_geometry_comparisons"
                    report_limit_value = group_comparison_limit
                    complete = False
                    reason_code = upstream_reason or "comparison_budget_exhausted"
                    break
                comparison_budget -= 1
                attempted += 1
                sequence_edge_ids: list[str] = []
                sequence_complete = True
                previous_index: int | None = None
                base_index = start_index
                script_index = 0
                while base_index <= end_index or script_index < len(script_sequence_indices):
                    next_base_index = (
                        base_index if base_index <= end_index else None
                    )
                    next_script_index = (
                        script_sequence_indices[script_index]
                        if script_index < len(script_sequence_indices) else None
                    )
                    if next_base_index is None:
                        current_index = next_script_index
                        script_index += 1
                    elif next_script_index is None or next_base_index < next_script_index:
                        current_index = next_base_index
                        base_index += 1
                    else:
                        current_index = next_script_index
                        script_index += 1
                    assert current_index is not None
                    if current_index == previous_index:
                        continue
                    if previous_index is not None:
                        left = line_tokens[previous_index]
                        right = line_tokens[current_index]
                        if not contiguous(left, right):
                            sequence_complete = False
                            break
                        sequence_edge_ids.extend(
                            item.candidate_id
                            for item in provider_edges_by_pair[(
                                left.source_observation_ids[-1],
                                right.source_observation_ids[0],
                            )]
                        )
                    previous_index = current_index
                if not sequence_complete or not sequence_edge_ids:
                    last_key = interval_key(relation, start_index, end_index)
                    continue
                edge_ids = tuple(sorted(set(sequence_edge_ids)))
                candidate_key = interval_key(relation, start_index, end_index, edge_ids)
                known_spaces = {
                    positions[source_id].coordinate_space
                    for token_index in range(start_index, end_index + 1)
                    for source_id in line_tokens[token_index].source_observation_ids
                    if source_id in positions
                } | {
                    positions[source_id].coordinate_space
                    for token in (*group.script_tokens, *group.marker_tokens)
                    for source_id in token.source_observation_ids
                    if source_id in positions
                }
                if len(known_spaces) > 1:
                    last_key = candidate_key
                    continue
                if len(base_candidates) >= _MAX_NEUTRAL_BASE_ALTERNATIVES:
                    next_key = candidate_key
                    report_limit_name = "max_base_alternatives_per_script_group"
                    report_limit_value = _MAX_NEUTRAL_BASE_ALTERNATIVES
                    complete = False
                    reason_code = "base_alternative_limit_exceeded"
                    break
                base_tokens = tuple(line_tokens[start_index:end_index + 1])
                base_observation_ids = tuple(
                    source_id for token in base_tokens
                    for source_id in token.source_observation_ids
                )
                measurements = base_measurements(base_tokens, group.script_tokens)
                normal_delta = measurements.get("normal_origin_delta")
                relative_position: Literal["raised", "lowered"] | None = (
                    "raised" if normal_delta is not None and normal_delta < 0
                    else "lowered" if normal_delta is not None and normal_delta > 0
                    else None
                )
                parent_attachment_candidate_ids = tuple(sorted({
                    candidate_id
                    for prior_group, candidate_ids in output_by_script_group.items()
                    if prior_group
                    and set(prior_group).issubset({item.token_id for item in base_tokens})
                    for candidate_id in candidate_ids
                }))
                base_identity = {
                    "group_id": group_identity,
                    "token_ids": [item.token_id for item in base_tokens],
                    "source_observation_ids": list(base_observation_ids),
                    "candidate_edge_ids": list(edge_ids),
                    "source_order_relation": relation,
                    "relative_position": relative_position,
                    "parent_attachment_candidate_ids": list(parent_attachment_candidate_ids),
                    "measurements": measurements,
                    "rule_version": RESOLVER_RULE_VERSION,
                }
                base_candidate = NeutralScriptBaseCandidate(
                    candidate_id=_digest(base_identity),
                    token_ids=tuple(item.token_id for item in base_tokens),
                    source_observation_ids=base_observation_ids,
                    candidate_edge_ids=edge_ids,
                    source_order_relation=relation,
                    relative_position=relative_position,
                    parent_attachment_candidate_ids=parent_attachment_candidate_ids,
                    measurements=measurements,
                )
                base_candidates.append(base_candidate)
                emitted_base_ids.append(base_candidate.candidate_id)
                last_key = candidate_key

            enumeration_report = _script_enumeration_report(
                archive_id=candidate_set.archive_id,
                source_index_sha256=candidate_set.source_index_sha256,
                page_number=candidate_set.page_number,
                group_id=group_identity,
                attempted=attempted,
                emitted_candidate_ids=tuple(emitted_base_ids),
                last_key=last_key,
                next_key=next_key,
                limit_name=report_limit_name,
                limit_value=report_limit_value,
                complete=complete,
                reason_code=reason_code,
            )
            reports.append(enumeration_report)
            if not complete:
                disposition: Literal["candidate", "ambiguous", "unresolved"] = "unresolved"
                reason = (
                    "script base alternatives have an explicit unprocessed frontier"
                )
            elif not base_candidates:
                disposition = "unresolved"
                reason = "no source-order-linked base alternative is available"
            elif len(base_candidates) == 1:
                disposition = "candidate"
                reason = "one bounded source-order base alternative is retained without semantic selection"
            else:
                disposition = "ambiguous"
                reason = "multiple bounded source-order base alternatives are retained"

            candidate_payload = {
                "group_id": group_identity,
                "owner_path": [item.model_dump(mode="json") for item in group.owner_path],
                "script_token_ids": list(group.script_token_ids),
                "script_observation_ids": list(script_observation_ids),
                "script_marker_token_ids": list(group.script_marker_token_ids),
                "position": position_label,
                "vertical_role": group.vertical_role,
                "vertical_role_basis": group.vertical_role_basis,
                "script_slot_kind": group.script_slot_kind,
                "coordinate_space": coordinate_space,
                "writing_direction": writing_direction,
                "writing_mode": writing_mode,
                "disposition": disposition,
                "base_candidates": [item.model_dump(mode="json") for item in base_candidates],
                "enumeration_report_ids": [enumeration_report.report_id],
                "rule_id": "source_order_script_base_alternatives",
                "reason": reason,
                "measurement_status": "unqualified",
                "rule_version": RESOLVER_RULE_VERSION,
            }
            script_candidate = NeutralScriptAttachmentCandidate(
                candidate_id=_digest(candidate_payload),
                owner_path=group.owner_path,
                script_token_ids=group.script_token_ids,
                script_observation_ids=script_observation_ids,
                script_marker_token_ids=group.script_marker_token_ids,
                position=position_label,
                vertical_role=group.vertical_role,
                vertical_role_basis=group.vertical_role_basis,
                script_slot_kind=group.script_slot_kind,
                coordinate_space=coordinate_space,
                writing_direction=writing_direction,
                writing_mode=writing_mode,
                disposition=disposition,
                measurement_status="unqualified",
                base_candidates=tuple(base_candidates),
                enumeration_report_ids=(enumeration_report.report_id,),
                rule_id="source_order_script_base_alternatives",
                reason=reason,
            )
            output.append(script_candidate)
            output_by_script_group[group.script_token_ids].append(script_candidate.candidate_id)

    return (
        tuple(sorted(output, key=lambda item: item.candidate_id)),
        tuple(sorted(reports, key=lambda item: item.report_id)),
    )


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
        marker_tokens = [
            tokens_by_id[token_id] for token_id in candidate.script_marker_token_ids
            if token_id in tokens_by_id
        ]
        if len(marker_tokens) != len(candidate.script_marker_token_ids):
            raise ValueError("neutral script candidate references an unknown marker token")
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
                    or not set(parent.script_token_ids).issubset(base.token_ids)
                    or not set(parent.script_observation_ids).issubset(
                        base.source_observation_ids
                    )
                    or parent.candidate_id == candidate.candidate_id
                    or parent_last_token.source_order_end
                    >= script_tokens[0].source_order_start
                ):
                    raise ValueError("nested script base references an unrelated or non-preceding parent candidate")
            sequence_tokens = sorted(
                (*base_tokens, *script_tokens, *marker_tokens),
                key=lambda item: (
                    item.source_order_start, item.source_order_end, item.token_id
                ),
            )
            expected_edge_ids: set[str] = set()
            for left, right in zip(sequence_tokens, sequence_tokens[1:], strict=False):
                pair_edges = [
                    edge for edge in edges_by_id.values()
                    if edge.relationship_kind == "provider_sequence"
                    and edge.source_observation_id == left.source_observation_ids[-1]
                    and edge.target_observation_id == right.source_observation_ids[0]
                    and edge.owner_path == candidate.owner_path
                ]
                if not pair_edges:
                    raise ValueError("neutral script candidate has a discontinuous provider-sequence path")
                expected_edge_ids.update(item.candidate_id for item in pair_edges)
            if tuple(sorted(expected_edge_ids)) != base.candidate_edge_ids:
                raise ValueError("neutral script base candidate does not retain its exact sequence path")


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
                        for production_id in grammar_candidates[candidate_id].grammar_production_ids
                    })),
                    measurements={"bar_width": bar_width},
                ))
                continue
            grammar_candidate_ids = tuple(sorted(shared_grammar_candidate_ids))
            grammar_production_ids = tuple(sorted({
                production_id
                for candidate_id in grammar_candidate_ids
                for production_id in grammar_candidates[candidate_id].grammar_production_ids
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
                        for production_id in grammar_candidates[candidate_id].grammar_production_ids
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
                    for production_id in grammar_candidates[candidate_id].grammar_production_ids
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
            bool(_SCRIPT_RELEVANT_PRODUCTIONS.intersection(
                item.grammar_production_ids
            ))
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
            disposition="unresolved",
            owner_path=script_token.owner_path,
            source_observation_ids=source_observations,
            source_token_ids=source_tokens,
            evidence_observation_ids=source_observations,
            evidence_token_ids=source_tokens,
            rule_id="deferred_script_attachment_adjudication",
            reason=(
                "the source-backed script candidate is retained, but M1-B remains "
                "unqualified and geometry cannot select or reject an attachment"
            ),
            position=position_label,
            candidate_edge_ids=(predecessor.candidate_id,),
            notation_candidate_ids=(script_candidate_id,),
            grammar_production_ids=script_candidate.grammar_production_ids,
        ))
    return decisions, structures


def _rehash_structure_hypothesis(
    hypothesis: NotationStructureHypothesis,
    *,
    disposition: Literal["candidate", "accepted", "rejected", "ambiguous", "unresolved", "unsupported"],
    projected_structure_id: str | None,
    reason_codes: tuple[str, ...],
) -> NotationStructureHypothesis:
    payload = hypothesis.model_dump(mode="python", exclude={"hypothesis_id"})
    json_payload = hypothesis.identity_payload()
    payload.update({
        "disposition": disposition,
        "projected_structure_id": projected_structure_id,
        "reason_codes": reason_codes,
    })
    json_payload.update({
        "disposition": disposition,
        "projected_structure_id": projected_structure_id,
        "reason_codes": reason_codes,
    })
    return NotationStructureHypothesis(
        hypothesis_id=_digest(json_payload),
        **payload,
    )


def _validate_fraction_ownership(
    decisions: list[NotationRelationDecision],
    structures: list[ResolvedNotationStructure],
    spatial_map: PageSpatialMap,
    relationship_graph: NotationRelationshipGraph,
    candidate_set: NotationCandidateSet,
    claims_by_candidate: dict[str, object] | None,
) -> tuple[
    list[NotationRelationDecision],
    list[ResolvedNotationStructure],
    tuple[NotationStructureHypothesis, ...],
    tuple[StructureOwnershipValidationResult, ...],
]:
    """Retain typed ownership findings and project only valid structures."""
    source_hypotheses = _structure_hypotheses(
        structures,
        spatial_map,
        relationship_graph,
        candidate_set,
        claims_by_candidate,
    )
    grammar_hypotheses, projection_decisions = _grammar_script_root_hypotheses(
        spatial_map,
        relationship_graph,
        candidate_set,
        claims_by_candidate,
    )
    decisions.extend(projection_decisions)
    hypotheses = tuple(sorted(
        (*source_hypotheses, *grammar_hypotheses),
        key=lambda item: item.hypothesis_id,
    ))
    hypotheses_by_id = {item.hypothesis_id: item for item in hypotheses}
    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}
    observations_by_id = {item.observation_id: item for item in spatial_map.observations}
    owner_paths_by_observation = {
        item.observation_id: item.owner_path
        for item in relationship_graph.owner_attributions
        if item.status == "attributed"
    }
    reports_by_id = {
        item.report_id: item for item in relationship_graph.enumeration_reports
    }
    source_selected_ids = tuple(sorted(
        item.hypothesis_id for item in source_hypotheses
    ))
    validations_by_id = {
        hypothesis_id: _validate_structure_ownership(
            hypothesis_id,
            hypotheses_by_id,
            tokens_by_id,
            observations_by_id,
            owner_paths_by_observation,
            candidate_set,
            claims_by_candidate,
            reports_by_id,
            source_selected_ids,
        )
        for hypothesis_id in source_selected_ids
    }
    for hypothesis in grammar_hypotheses:
        validations_by_id[hypothesis.hypothesis_id] = _validate_structure_ownership(
            hypothesis.hypothesis_id,
            hypotheses_by_id,
            tokens_by_id,
            observations_by_id,
            owner_paths_by_observation,
            candidate_set,
            claims_by_candidate,
            reports_by_id,
            (hypothesis.hypothesis_id,),
        )
    structure_by_projection_id = {
        item.structure_id: item for item in structures
    }
    updated_hypotheses: list[NotationStructureHypothesis] = []
    updated_validations: list[StructureOwnershipValidationResult] = []
    accepted_structure_ids: set[str] = set()
    revised_decisions: list[NotationRelationDecision] = list(decisions)

    for hypothesis in hypotheses:
        validation = validations_by_id[hypothesis.hypothesis_id]
        if validation.disposition == "valid":
            updated_hypotheses.append(hypothesis)
            updated_validations.append(validation)
            if hypothesis.projected_structure_id is not None:
                accepted_structure_ids.add(hypothesis.projected_structure_id)
            continue

        disposition: Literal["ambiguous", "unresolved"] = (
            "ambiguous" if validation.disposition == "invalid" else "unresolved"
        )
        updated = _rehash_structure_hypothesis(
            hypothesis,
            disposition=disposition,
            projected_structure_id=None,
            reason_codes=validation.reason_codes,
        )
        updated_hypotheses.append(updated)
        updated_violations = tuple(
            item.model_copy(update={
                "hypothesis_id": updated.hypothesis_id,
                "related_hypothesis_id": (
                    updated.hypothesis_id
                    if item.related_hypothesis_id == hypothesis.hypothesis_id
                    else item.related_hypothesis_id
                ),
            })
            for item in validation.violations
        )
        updated_validations.append(validation.model_copy(update={
            "hypothesis_id": updated.hypothesis_id,
            "violations": updated_violations,
        }))
        projection_id = hypothesis.projected_structure_id
        structure = structure_by_projection_id.get(projection_id or "")
        if structure is not None:
            revised_decisions = [
                _decision(
                    kind=decision.structure_kind,
                    disposition=disposition,
                    owner_path=decision.owner_path,
                    source_observation_ids=decision.source_observation_ids,
                    source_token_ids=decision.source_token_ids,
                    evidence_observation_ids=decision.evidence_observation_ids,
                    evidence_token_ids=decision.evidence_token_ids,
                    rule_id="typed_structure_ownership_validation",
                    reason=(
                        "structure ownership is "
                        f"{validation.disposition}: {', '.join(validation.reason_codes)}"
                    ),
                    position=decision.position,
                    candidate_edge_ids=decision.candidate_edge_ids,
                    notation_candidate_ids=decision.notation_candidate_ids,
                    grammar_production_ids=decision.grammar_production_ids,
                    measurements=decision.measurements,
                )
                if (
                    decision.structure_kind == structure.structure_kind
                    and decision.disposition == "accepted"
                    and set(decision.source_token_ids) == set(structure.component_token_ids)
                    and decision.owner_path == structure.owner_path
                )
                else decision
                for decision in revised_decisions
            ]

    return (
        revised_decisions,
        [
            item for item in structures
            if item.structure_id in accepted_structure_ids
        ],
        tuple(sorted(updated_hypotheses, key=lambda item: item.hypothesis_id)),
        tuple(sorted(updated_validations, key=lambda item: item.hypothesis_id)),
    )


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
    claim_stage_result: NotationClaimStageResult | None = None,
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
    neutral_script_candidates, script_enumeration_reports = _neutral_script_attachment_candidates(
        relationship_graph, candidate_set
    )
    _validate_neutral_script_candidates(
        relationship_graph, candidate_set, neutral_script_candidates
    )
    fraction_decisions, fraction_structures = _fraction_decisions(
        spatial_map, relationship_graph, candidate_set
    )
    claims_by_candidate = _p3_claims_by_candidate(
        claim_stage_result, spatial_map, candidate_set
    )
    (
        fraction_decisions,
        fraction_structures,
        structure_hypotheses,
        ownership_validations,
    ) = _validate_fraction_ownership(
        fraction_decisions,
        fraction_structures,
        spatial_map,
        relationship_graph,
        candidate_set,
        claims_by_candidate,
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
            token.is_script_candidate for token in uncovered_tokens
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
        "structure_hypotheses": [
            item.model_dump(mode="json") for item in structure_hypotheses
        ],
        "ownership_validations": [
            item.model_dump(mode="json") for item in ownership_validations
        ],
        "enumeration_reports": [
            item.model_dump(mode="json") for item in script_enumeration_reports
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
        enumeration_reports=script_enumeration_reports,
        structure_hypotheses=structure_hypotheses,
        ownership_validations=ownership_validations,
        policy_context_digest=policy_context.context_digest,
        policy_manifest_sha256=policy_manifest.manifest_sha256,
        effective_policy_digests=effective_policy_digests,
        policy_adjudications=policy_adjudications_tuple,
    )
