"""Typed, source-addressed notation artifact carried by canonical equations.

This is a consumer-facing expression contract. It deliberately excludes parser
charts, packed-forest internals, resolver work queues and other algorithm state.
"""
from __future__ import annotations

import hashlib
import json
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

NotationArtifactStatus = Literal[
    "recognized",
    "pattern_only",
    "partially_recognized",
    "ambiguous",
    "insufficient_evidence",
    "unsupported",
    "resource_limit_exceeded",
    "unavailable",
    "excluded_by_scope",
    "failed",
]


class NotationEnumerationReport(BaseModel):
    """Deterministic bounded-enumeration frontier shared by notation producers."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    report_id: str = Field(min_length=64, max_length=64)
    producer_id: str = Field(min_length=1)
    scope_identity: tuple[str, ...] = Field(min_length=1)
    rule_version: str = Field(min_length=1)
    limit_name: str = Field(min_length=1)
    limit_value: int = Field(ge=0)
    attempted_count: int = Field(ge=0)
    emitted_count: int = Field(ge=0)
    emitted_candidate_ids: tuple[str, ...] = ()
    last_examined_candidate_key: tuple[str, ...] | None = None
    next_unprocessed_candidate_key: tuple[str, ...] | None = None
    complete: bool
    reason_code: str | None = None

    def identity_payload(self) -> dict[str, object]:
        return {
            "producer_id": self.producer_id,
            "scope_identity": list(self.scope_identity),
            "rule_version": self.rule_version,
            "limit_name": self.limit_name,
            "limit_value": self.limit_value,
            "attempted_count": self.attempted_count,
            "emitted_count": self.emitted_count,
            "emitted_candidate_ids": list(self.emitted_candidate_ids),
            "last_examined_candidate_key": self.last_examined_candidate_key,
            "next_unprocessed_candidate_key": self.next_unprocessed_candidate_key,
            "complete": self.complete,
            "reason_code": self.reason_code,
        }

    @model_validator(mode="after")
    def validate_report(self) -> NotationEnumerationReport:
        if self.emitted_count != len(self.emitted_candidate_ids):
            raise ValueError("enumeration emitted count must equal emitted candidate IDs")
        if len(set(self.emitted_candidate_ids)) != len(self.emitted_candidate_ids):
            raise ValueError("enumeration candidate IDs must be unique")
        if self.complete:
            if self.next_unprocessed_candidate_key is not None or self.reason_code is not None:
                raise ValueError("complete enumeration cannot retain a frontier or reason")
        elif self.next_unprocessed_candidate_key is None or self.reason_code is None:
            raise ValueError("incomplete enumeration requires a frontier and reason")
        encoded = json.dumps(
            self.identity_payload(), sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
        if hashlib.sha256(encoded).hexdigest() != self.report_id:
            raise ValueError("enumeration report identity does not match its contents")
        return self


class NotationOwnerReference(BaseModel):
    """Reference to an already-established canonical content owner."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    element_id: str = Field(min_length=1)
    element_type: Literal["paragraph", "list_item", "table_cell", "equation", "page_root"]


class CandidateClaimCoverage(BaseModel):
    """Exact token intersection between one P3 candidate claim and a component."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    candidate_id: str = Field(min_length=64, max_length=64)
    claim_id: UUID
    covered_token_ids: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_coverage(self) -> CandidateClaimCoverage:
        if len(set(self.covered_token_ids)) != len(self.covered_token_ids):
            raise ValueError("claim coverage token references must be unique and source-ordered")
        if any(
            len(value) != 64
            or any(character not in "0123456789abcdef" for character in value)
            for value in (self.candidate_id, *self.covered_token_ids)
        ):
            raise ValueError("claim coverage identities must be lowercase SHA-256 values")
        return self


NotationMarkerRole = Literal[
    "accent_mark",
    "additive_operator",
    "argument_separator",
    "angle_prefix",
    "charge_marker",
    "composition_marker",
    "constraint_marker",
    "definition_marker",
    "delimiter_close",
    "delimiter_open",
    "differential_mark",
    "division_marker",
    "ellipsis_marker",
    "equality_marker",
    "fraction_bar",
    "integral_glyph",
    "isotope_marker",
    "multiplicative_operator",
    "nabla_operator",
    "operator_glyph",
    "operator_lower_marker",
    "operator_upper_marker",
    "participant_separator",
    "phase_marker",
    "plusminus_marker",
    "power_marker",
    "prefix_operator",
    "prime_marker",
    "prescript_anchor_open",
    "prescript_anchor_close",
    "quantifier_marker",
    "radical_sign",
    "radical_vinculum",
    "reaction_arrow",
    "relation_marker",
    "separator",
    "set_builder_bar",
    "set_operator_marker",
    "set_relation_marker",
    "script_upper_marker",
    "script_lower_marker",
    "stoichiometric_coefficient_marker",
    "vector_operator_marker",
    "vector_stroke",
    "unit_operator",
]


class NotationMarkerRoleReference(BaseModel):
    """Source-preserving marker evidence, separate from consuming operands."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    source_observation_id: str = Field(min_length=64, max_length=64)
    source_token_id: str | None = Field(default=None, min_length=64, max_length=64)
    source_text_codepoint_range: tuple[int, int] | None = None
    claim_coverage: tuple[CandidateClaimCoverage, ...] = ()
    consuming: bool
    role: NotationMarkerRole
    prime_multiplicity: int | None = Field(default=None, ge=1, le=4)
    ordinal: int | None = Field(default=None, ge=0)
    component_role_assignment_id: str | None = Field(default=None, min_length=64, max_length=64)
    coordinate_space: str | None = None
    owner_path: tuple[NotationOwnerReference, ...] = ()
    geometry_evidence_id: str | None = Field(default=None, min_length=64, max_length=64)

    @model_validator(mode="after")
    def validate_marker_reference(self) -> NotationMarkerRoleReference:
        if self.source_text_codepoint_range is not None:
            start, end = self.source_text_codepoint_range
            if start < 0 or end <= start:
                raise ValueError("marker codepoint range must be a non-empty half-open range")
        if self.consuming != (self.source_token_id is not None):
            raise ValueError("only text marker tokens are consuming marker references")
        if self.consuming and not self.claim_coverage:
            raise ValueError("consuming text markers require exact P3 claim coverage")
        if not self.consuming and self.claim_coverage:
            raise ValueError("non-consuming markers cannot claim token coverage")
        if self.source_token_id is None and self.source_text_codepoint_range is not None:
            raise ValueError("geometry-only markers cannot carry a text codepoint range")
        if self.source_token_id is not None and self.source_text_codepoint_range is None:
            raise ValueError("text marker references require an exact source codepoint range")
        if (self.role == "prime_marker") != (self.prime_multiplicity is not None):
            raise ValueError("prime markers require exact source-backed multiplicity only")
        if self.role == "prime_marker" and self.source_token_id is None:
            raise ValueError("prime markers require a source text token")
        return self


class NotationSourceRange(BaseModel):
    """Exact half-open range within one existing provider source address."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    source_address_id: str = Field(min_length=1)
    start: int = Field(ge=0)
    end: int = Field(ge=1)
    offset_unit: Literal["rawdict_span_character_index"] = (
        "rawdict_span_character_index"
    )
    indexing: Literal["half_open"] = "half_open"

    @model_validator(mode="after")
    def validate_range(self) -> NotationSourceRange:
        if self.end <= self.start:
            raise ValueError("notation source ranges must be non-empty and half-open")
        return self


class NotationSourceReference(BaseModel):
    """P2-resolvable observation and exact nested archive locator."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    page_number: int = Field(ge=1)
    source_address_id: str | None = Field(default=None, min_length=1)
    source_observation_id: str = Field(min_length=64, max_length=64)
    p2_identity_key: tuple[str, ...] = Field(min_length=1)
    archive_section: str = Field(min_length=1)
    archive_path: str = Field(min_length=1)
    archive_role: str = Field(min_length=1)
    nested_path: tuple[str | int, ...] = ()
    source_range: NotationSourceRange | None = None

    @model_validator(mode="after")
    def validate_source_reference(self) -> NotationSourceReference:
        if self.source_range is not None and (
            self.source_address_id is None
            or self.source_range.source_address_id != self.source_address_id
        ):
            raise ValueError("notation source range must use the referenced source address")
        return self


class NotationConstraint(BaseModel):
    """One auditable constraint outcome in a notation interpretation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    constraint_id: str = Field(min_length=64, max_length=64)
    kind: Literal[
        "source_coverage",
        "page_scope",
        "owner_scope",
        "grammar_role",
        "geometry_attachment",
        "script_position",
        "component_exclusivity",
    ]
    disposition: Literal["satisfied", "violated", "unknown"]
    evidence_ids: tuple[str, ...] = ()
    reason: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_constraint(self) -> NotationConstraint:
        if len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise ValueError("notation constraint evidence references must be unique")
        return self


NotationJointNodeKind = Literal[
    "source_token", "grammar_root", "geometry_candidate", "resolved_structure",
    "structure_hypothesis",
]
NotationJointNodeStatus = Literal[
    "candidate", "accepted", "ambiguous", "unresolved", "rejected",
    "unsupported", "recognized", "insufficient_evidence",
    "partially_recognized", "resource_limit_exceeded",
]
NotationJointEdgeKind = Literal[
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
]


class NotationJointGraphNode(BaseModel):
    """One source, grammar or geometry hypothesis in an owner-bounded joint graph."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    node_id: str = Field(min_length=64, max_length=64)
    kind: NotationJointNodeKind
    owner_path: tuple[NotationOwnerReference, ...] = Field(min_length=1)
    page_region_candidate_ids: tuple[str, ...] = ()
    row_hypothesis_ids: tuple[str, ...] = ()
    coordinate_space: str | None = None
    source_token_ids: tuple[str, ...] = ()
    source_observation_ids: tuple[str, ...] = ()
    status: NotationJointNodeStatus = "candidate"
    geometry_kind: str | None = None
    role: str | None = None
    evidence_ids: tuple[str, ...] = ()
    parse_request_ids: tuple[str, ...] = ()
    grammar_root_node_ids: tuple[str, ...] = ()
    rule_version: str = "1.0"

    @model_validator(mode="after")
    def validate_joint_node(self) -> NotationJointGraphNode:
        for name, values in (
            ("source token", self.source_token_ids),
            ("source observation", self.source_observation_ids),
            ("evidence", self.evidence_ids),
            ("parse request", self.parse_request_ids),
            ("grammar root", self.grammar_root_node_ids),
            ("page region", self.page_region_candidate_ids),
            ("row hypothesis", self.row_hypothesis_ids),
        ):
            if len(values) != len(set(values)):
                raise ValueError(f"joint graph {name} references must be unique")
        for name, values in (
            ("page region", self.page_region_candidate_ids),
            ("row hypothesis", self.row_hypothesis_ids),
        ):
            if tuple(sorted(values)) != values or any(len(item) != 64 for item in values):
                raise ValueError(f"joint graph {name} IDs must be sorted SHA-256 identities")
        if self.coordinate_space is not None and not self.coordinate_space.strip():
            raise ValueError("joint graph coordinate-space provenance must be non-empty")
        if not self.source_token_ids and not self.source_observation_ids:
            raise ValueError("joint graph nodes require source-token or source-observation lineage")
        if self.kind == "geometry_candidate" and not self.geometry_kind:
            raise ValueError("geometry candidate nodes require their neutral geometry kind")
        return self


class NotationJointGraphEdge(BaseModel):
    """A typed, auditable relation between two joint candidate-graph nodes."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    edge_id: str = Field(min_length=64, max_length=64)
    source_node_id: str = Field(min_length=64, max_length=64)
    target_node_id: str = Field(min_length=64, max_length=64)
    kind: NotationJointEdgeKind
    disposition: Literal["satisfied", "unknown", "violated"]
    evidence_ids: tuple[str, ...] = ()
    reason: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_joint_edge(self) -> NotationJointGraphEdge:
        if self.source_node_id == self.target_node_id:
            raise ValueError("joint graph edges must connect distinct nodes")
        if len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise ValueError("joint graph edge evidence references must be unique")
        return self


class NotationJointGraph(BaseModel):
    """Owner-bounded, source-addressed graph of syntax and geometry hypotheses."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    graph_id: str = Field(min_length=64, max_length=64)
    archive_id: str = Field(min_length=64, max_length=64)
    source_index_sha256: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    owner_path: tuple[NotationOwnerReference, ...] = Field(min_length=1)
    source_token_ids: tuple[str, ...] = ()
    nodes: tuple[NotationJointGraphNode, ...] = ()
    edges: tuple[NotationJointGraphEdge, ...] = ()
    unprocessed_candidate_ids: tuple[str, ...] = ()
    resource_limit_exceeded: bool = False
    rule_version: str = "1.0"

    def verify_identity(self) -> bool:
        payload = {
            "archive_id": self.archive_id,
            "source_index_sha256": self.source_index_sha256,
            "page_number": self.page_number,
            "owner_path": [item.model_dump(mode="json") for item in self.owner_path],
            "source_token_ids": list(self.source_token_ids),
            "nodes": [
                item.model_dump(mode="json")
                for item in sorted(self.nodes, key=lambda value: value.node_id)
            ],
            "edges": [
                item.model_dump(mode="json")
                for item in sorted(self.edges, key=lambda value: value.edge_id)
            ],
            "unprocessed_candidate_ids": sorted(self.unprocessed_candidate_ids),
            "resource_limit_exceeded": self.resource_limit_exceeded,
            "rule_version": self.rule_version,
        }
        encoded = json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest() == self.graph_id

    @model_validator(mode="after")
    def validate_joint_graph(self) -> NotationJointGraph:
        node_ids = [item.node_id for item in self.nodes]
        edge_ids = [item.edge_id for item in self.edges]
        if len(node_ids) != len(set(node_ids)):
            raise ValueError("joint graph contains duplicate node identities")
        if len(edge_ids) != len(set(edge_ids)):
            raise ValueError("joint graph contains duplicate edge identities")
        if len(set(self.source_token_ids)) != len(self.source_token_ids):
            raise ValueError("joint graph source token references must be unique")
        node_by_id = {item.node_id: item for item in self.nodes}
        if any(
            item.owner_path != self.owner_path
            or not set(item.source_token_ids).issubset(self.source_token_ids)
            for item in self.nodes
        ):
            raise ValueError("joint graph nodes must remain within its owner and token scope")
        if any(
            item.source_node_id not in node_by_id
            or item.target_node_id not in node_by_id
            for item in self.edges
        ):
            raise ValueError("joint graph edges must reference existing nodes")
        for edge in self.edges:
            source = node_by_id[edge.source_node_id]
            target = node_by_id[edge.target_node_id]
            if edge.kind == "direct_component_role" and (
                source.kind != "structure_hypothesis"
                or target.kind not in {"source_token", "structure_hypothesis"}
            ):
                raise ValueError("direct-component-role edges must project hypothesis ownership")
            if edge.kind == "recursive_containment" and (
                source.kind != "structure_hypothesis"
                or target.kind != "structure_hypothesis"
            ):
                raise ValueError("recursive-containment edges must connect structure hypotheses")
            if edge.kind == "marker_attachment" and (
                source.kind != "structure_hypothesis"
                or target.kind not in {"source_token", "geometry_candidate"}
            ):
                raise ValueError("marker-attachment edges must project marker evidence")
            if edge.kind == "enumeration_frontier" and (
                source.kind not in {"structure_hypothesis", "geometry_candidate"}
                or target.kind != "geometry_candidate"
                or target.geometry_kind != "enumeration_frontier"
            ):
                raise ValueError("enumeration-frontier edges must point to a frontier evidence node")
        containment: dict[str, set[str]] = {}
        for edge in self.edges:
            if edge.kind == "recursive_containment":
                containment.setdefault(edge.source_node_id, set()).add(edge.target_node_id)

        def visit_containment(node_id: str, active: set[str], complete: set[str]) -> None:
            if node_id in active:
                raise ValueError("joint graph recursive-containment edges must be acyclic")
            if node_id in complete:
                return
            active.add(node_id)
            for child_id in containment.get(node_id, ()):
                visit_containment(child_id, active, complete)
            active.remove(node_id)
            complete.add(node_id)

        complete_nodes: set[str] = set()
        for node_id in containment:
            visit_containment(node_id, set(), complete_nodes)
        if len(set(self.unprocessed_candidate_ids)) != len(
            self.unprocessed_candidate_ids
        ):
            raise ValueError("joint graph unprocessed candidate IDs must be unique")
        if not self.verify_identity():
            raise ValueError("joint graph identity does not match its source-addressed contents")
        return self


class NotationExpressionNode(BaseModel):
    """A typed expression node with explicit child and source lineage."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    node_id: str = Field(min_length=64, max_length=64)
    kind: str = Field(min_length=1)
    source_text: str | None = None
    child_node_ids: tuple[str, ...] = ()
    source_token_ids: tuple[str, ...] = ()
    source_references: tuple[NotationSourceReference, ...] = ()
    attributes: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_node(self) -> NotationExpressionNode:
        if len(set(self.child_node_ids)) != len(self.child_node_ids):
            raise ValueError("notation expression child references must be unique")
        if len(set(self.source_token_ids)) != len(self.source_token_ids):
            raise ValueError("notation expression token references must be unique")
        observation_ids = [
            item.source_observation_id for item in self.source_references
        ]
        if len(observation_ids) != len(set(observation_ids)):
            raise ValueError("notation expression source references must be unique")
        return self


class NotationGeometryParseRoot(BaseModel):
    """Typed parse tree for one exact geometry-seeded text component interval."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    parse_root_id: str = Field(min_length=64, max_length=64)
    request_id: str = Field(min_length=64, max_length=64)
    geometry_candidate_id: str = Field(min_length=64, max_length=64)
    geometry_kind: str = Field(min_length=1)
    component_role: str = Field(min_length=1)
    grammar_root_node_id: str = Field(min_length=64, max_length=64)
    parser_forest_root_id: str | None = Field(default=None, min_length=1)
    expression_root_node_id: str = Field(min_length=64, max_length=64)
    status: Literal["candidate", "unresolved", "resource_limit_exceeded"]
    source_token_ids: tuple[str, ...] = Field(min_length=1)
    source_references: tuple[NotationSourceReference, ...] = Field(min_length=1)
    grammar_production_ids: tuple[str, ...] = ()
    family_labels: tuple[str, ...] = ()
    nodes: tuple[NotationExpressionNode, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_geometry_parse_root(self) -> NotationGeometryParseRoot:
        node_ids = [item.node_id for item in self.nodes]
        if len(node_ids) != len(set(node_ids)):
            raise ValueError("geometry parse root expression node IDs must be unique")
        if self.expression_root_node_id not in set(node_ids):
            raise ValueError("geometry parse root must reference its expression root node")
        if len(set(self.source_token_ids)) != len(self.source_token_ids):
            raise ValueError("geometry parse root source token IDs must be unique")
        if any(
            not set(item.source_token_ids).issubset(self.source_token_ids)
            for item in self.nodes
        ):
            raise ValueError("geometry parse root nodes must remain within the component token interval")
        if any(
            child_id not in set(node_ids)
            for item in self.nodes
            for child_id in item.child_node_ids
        ):
            raise ValueError("geometry parse root child references must resolve within its tree")
        observation_ids = [
            item.source_observation_id for item in self.source_references
        ]
        if len(observation_ids) != len(set(observation_ids)):
            raise ValueError("geometry parse root source references must be unique")
        return self


class NotationInterpretation(BaseModel):
    """One source-backed interpretation; competing readings remain separate."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    interpretation_id: str = Field(min_length=64, max_length=64)
    alternative_group_id: str = Field(min_length=64, max_length=64)
    status: NotationArtifactStatus
    domain: Literal["mathematics", "physics", "chemistry", "unspecified"] = (
        "unspecified"
    )
    root_node_ids: tuple[str, ...] = ()
    nodes: tuple[NotationExpressionNode, ...] = ()
    source_token_ids: tuple[str, ...] = ()
    source_references: tuple[NotationSourceReference, ...] = ()
    syntax_labels: tuple[str, ...] = ()
    grammar_production_ids: tuple[str, ...] = ()
    constraints: tuple[NotationConstraint, ...] = ()
    diagnostics: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_interpretation(self) -> NotationInterpretation:
        node_ids = [item.node_id for item in self.nodes]
        if len(node_ids) != len(set(node_ids)):
            raise ValueError("notation interpretation contains duplicate node identities")
        node_id_set = set(node_ids)
        if not set(self.root_node_ids).issubset(node_id_set):
            raise ValueError("notation interpretation root references an unknown node")
        for node in self.nodes:
            if not set(node.child_node_ids).issubset(node_id_set):
                raise ValueError("notation expression references an unknown child node")
            if not set(node.source_token_ids).issubset(self.source_token_ids):
                raise ValueError("notation expression references an unknown source token")
        if len(set(self.source_token_ids)) != len(self.source_token_ids):
            raise ValueError("notation interpretation source tokens must be unique")
        if len(set(self.grammar_production_ids)) != len(self.grammar_production_ids):
            raise ValueError("notation interpretation grammar production references must be unique")
        if len({item.constraint_id for item in self.constraints}) != len(self.constraints):
            raise ValueError("notation interpretation constraints must be unique")
        if self.status == "recognized" and not self.root_node_ids:
            raise ValueError("recognized notation interpretations require an expression root")
        return self


class NotationProjection(BaseModel):
    """Optional derived output formats; never the authoritative notation model."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    status: Literal["not_requested", "succeeded", "failed", "unavailable"] = (
        "not_requested"
    )
    plain_text: str | None = None
    latex: str | None = None
    mathml: str | None = None
    renderer: str | None = None
    renderer_version: str | None = None
    diagnostics: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_projection(self) -> NotationProjection:
        if self.status == "succeeded" and not any(
            value is not None for value in (self.plain_text, self.latex, self.mathml)
        ):
            raise ValueError("successful notation projection requires an output")
        if self.status == "failed" and not self.diagnostics:
            raise ValueError("failed notation projection requires diagnostics")
        return self


class NotationArtifact(BaseModel):
    """Typed canonical notation artifact referenced by one Equation element."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    artifact_id: str = Field(min_length=64, max_length=64)
    schema_version: str = "notation-artifact-1.3"
    archive_id: str = Field(min_length=64, max_length=64)
    source_index_sha256: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    owner_path: tuple[NotationOwnerReference, ...] = Field(min_length=1)
    status: NotationArtifactStatus
    source_text: str = ""
    source_token_ids: tuple[str, ...] = ()
    source_references: tuple[NotationSourceReference, ...] = ()
    interpretations: tuple[NotationInterpretation, ...] = ()
    geometry_parse_roots: tuple[NotationGeometryParseRoot, ...] = ()
    joint_graph: NotationJointGraph | None = None
    projection: NotationProjection = Field(default_factory=NotationProjection)
    producer_versions: dict[str, str] = Field(default_factory=dict)
    diagnostics: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_artifact(self) -> NotationArtifact:
        if len(set(self.source_token_ids)) != len(self.source_token_ids):
            raise ValueError("notation artifact source tokens must be unique")
        observation_ids = [
            item.source_observation_id for item in self.source_references
        ]
        if len(observation_ids) != len(set(observation_ids)):
            raise ValueError("notation artifact source observations must be unique")
        if any(item.page_number != self.page_number for item in self.source_references):
            raise ValueError("notation artifact cannot reference another physical page")
        parse_root_ids = [item.parse_root_id for item in self.geometry_parse_roots]
        if len(parse_root_ids) != len(set(parse_root_ids)):
            raise ValueError("notation artifact geometry parse-root identities must be unique")
        if self.joint_graph is not None:
            if (
                self.joint_graph.archive_id != self.archive_id
                or self.joint_graph.source_index_sha256 != self.source_index_sha256
                or self.joint_graph.page_number != self.page_number
                or self.joint_graph.owner_path != self.owner_path
                or not self.joint_graph.verify_identity()
            ):
                raise ValueError("notation artifact joint graph provenance differs from its owner")
            graph_observation_ids = {
                observation_id
                for node in self.joint_graph.nodes
                for observation_id in node.source_observation_ids
            }
            if not graph_observation_ids.issubset(set(observation_ids)):
                raise ValueError("notation artifact joint graph references unknown source evidence")
        graph_request_ids = {
            request_id
            for node in self.joint_graph.nodes
            for request_id in node.parse_request_ids
        } if self.joint_graph is not None else set()
        graph_grammar_root_ids = {
            root_id
            for node in self.joint_graph.nodes
            for root_id in node.grammar_root_node_ids
        } if self.joint_graph is not None else set()
        for parse_root in self.geometry_parse_roots:
            if (
                not set(parse_root.source_token_ids).issubset(self.source_token_ids)
                or not {
                    item.source_observation_id
                    for item in parse_root.source_references
                }.issubset(set(observation_ids))
                or parse_root.request_id not in graph_request_ids
                or parse_root.grammar_root_node_id not in graph_grammar_root_ids
            ):
                raise ValueError("notation artifact geometry parse root is not linked to its joint graph and source")
        for interpretation in self.interpretations:
            if not set(interpretation.source_token_ids).issubset(self.source_token_ids):
                raise ValueError("notation interpretation references an unknown artifact token")
            if not {
                item.source_observation_id for item in interpretation.source_references
            }.issubset(set(observation_ids)):
                raise ValueError("notation interpretation references unknown source evidence")
        if self.status == "recognized" and not any(
            item.status == "recognized" for item in self.interpretations
        ):
            raise ValueError("recognized notation artifacts require a recognized interpretation")
        return self
