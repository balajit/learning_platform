"""Typed, source-addressed notation artifact carried by canonical equations.

This is a consumer-facing expression contract. It deliberately excludes parser
charts, packed-forest internals, resolver work queues and other algorithm state.
"""
from __future__ import annotations

from typing import Literal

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


class NotationOwnerReference(BaseModel):
    """Reference to an already-established canonical content owner."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    element_id: str = Field(min_length=1)
    element_type: Literal["paragraph", "list_item", "table_cell", "equation"]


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
    source_address_id: str = Field(min_length=1)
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
            self.source_range.source_address_id != self.source_address_id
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
    schema_version: str = "notation-artifact-1.0"
    archive_id: str = Field(min_length=64, max_length=64)
    source_index_sha256: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    owner_path: tuple[NotationOwnerReference, ...] = Field(min_length=1)
    status: NotationArtifactStatus
    source_text: str = ""
    source_token_ids: tuple[str, ...] = ()
    source_references: tuple[NotationSourceReference, ...] = ()
    interpretations: tuple[NotationInterpretation, ...] = ()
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
