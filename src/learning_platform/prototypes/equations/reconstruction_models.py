"""Typed output models for source-to-PDF reconstruction experiments."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from learning_platform.prototypes.equations.models import PrototypeModel

ExpressionKind = Literal[
    "sequence", "group", "symbol", "number", "operator", "command",
    "fraction", "radical", "script", "environment", "text", "unknown",
]


class SourceExpressionNode(PrototypeModel):
    node_id: str
    kind: ExpressionKind
    value: str = ""
    children: tuple[SourceExpressionNode, ...] = ()
    source_start: int = Field(ge=0)
    source_end: int = Field(ge=0)


class SourceExpressionTree(PrototypeModel):
    entry_id: str
    source_latex: str
    parser_version: str
    root: SourceExpressionNode
    diagnostics: tuple[str, ...] = ()


class GlyphBox(PrototypeModel):
    value: str
    bbox: tuple[float, float, float, float] | None = None
    origin: tuple[float, float] | None = None
    font: str | None = None
    font_size: float | None = None
    block_index: int = Field(ge=0)
    line_index: int = Field(ge=0)
    span_index: int = Field(ge=0)
    character_index: int = Field(ge=0)


class GeometricRelationCandidate(PrototypeModel):
    relation: Literal["fraction_bar", "superscript", "subscript", "radical_sign", "delimiter_pair", "matrix_region", "accent"]
    source_glyph_indices: tuple[int, ...]
    target_glyph_indices: tuple[int, ...] = ()
    evidence: tuple[str, ...]
    confidence: float = Field(ge=0, le=1)


class LayoutRelation(PrototypeModel):
    """A proposed operand-ownership edge grounded in two-dimensional layout."""

    relation: Literal["fraction", "superscript", "subscript", "radical"]
    anchor_glyph_indices: tuple[int, ...]
    operand_groups: tuple[tuple[str, tuple[int, ...]], ...]
    bbox: tuple[float, float, float, float] | None = None
    evidence: tuple[str, ...]
    confidence: float = Field(ge=0, le=1)


class OperandValidation(PrototypeModel):
    role: str
    expected_text: str | None
    expected_tokens: tuple[str, ...] = ()
    observed_text: str
    observed_glyph_indices: tuple[int, ...] = ()
    matched_characters: int = Field(ge=0)
    missing_text: str = ""
    unexpected_text: str = ""
    precision: float | None = Field(default=None, ge=0, le=1)
    recall: float | None = Field(default=None, ge=0, le=1)
    exact: bool = False
    status: Literal["exact", "partial", "mismatch", "unscorable"]
    ownership_conflicts: tuple[int, ...] = ()
    diagnostics: tuple[str, ...] = ()


class RelationshipValidation(PrototypeModel):
    source_node_id: str
    relation: Literal["fraction", "superscript", "subscript", "radical"]
    parent_relationship_id: str | None = None
    depth: int = Field(default=0, ge=0)
    observed_relation_index: int | None = None
    operands: tuple[OperandValidation, ...]
    status: Literal["exact", "partial", "mismatch", "unresolved", "unscorable"]
    diagnostics: tuple[str, ...] = ()

    @property
    def relationship_id(self) -> str:
        return f"{self.relation}:{self.source_node_id}"


class ContainmentEdge(PrototypeModel):
    layer: Literal["source", "observed"]
    parent_id: str
    child_id: str
    evidence: tuple[str, ...]


class GlyphOwnershipDisposition(PrototypeModel):
    glyph_index: int = Field(ge=0)
    disposition: Literal["assigned", "unassigned", "multiply_assigned", "incorrectly_assigned"]
    assigned_relationship_ids: tuple[str, ...] = ()
    assigned_operand_roles: tuple[str, ...] = ()
    is_unassigned: bool = False
    is_multiply_assigned: bool = False
    is_incorrectly_assigned: bool = False
    diagnostics: tuple[str, ...] = ()


class RelationTypeMetrics(PrototypeModel):
    relation: Literal["fraction", "superscript", "subscript", "radical"]
    expected_relationship_count: int = Field(ge=0)
    scorable_expected_relationship_count: int = Field(ge=0)
    unscorable_expected_relationship_count: int = Field(ge=0)
    observed_relationship_count: int = Field(ge=0)
    scorable_observed_relationship_count: int = Field(ge=0)
    exact_relationship_count: int = Field(ge=0)
    unmatched_observed_relationship_count: int = Field(ge=0)
    expected_token_count: int = Field(ge=0)
    observed_token_count: int = Field(ge=0)
    matched_token_count: int = Field(ge=0)
    precision: float | None = Field(default=None, ge=0, le=1)
    recall: float | None = Field(default=None, ge=0, le=1)
    token_precision: float | None = Field(default=None, ge=0, le=1)
    token_recall: float | None = Field(default=None, ge=0, le=1)


class GeometryReconstruction(PrototypeModel):
    entry_id: str
    page_index: int = Field(ge=0)
    glyphs: tuple[GlyphBox, ...]
    candidates: tuple[GeometricRelationCandidate, ...]
    relations: tuple[LayoutRelation, ...] = ()
    reader_character_observation_count: int = Field(default=0, ge=0)
    input_character_observation_count: int = Field(default=0, ge=0)
    preserved_character_observation_count: int = Field(default=0, ge=0)
    observation_accounting_complete: bool = False
    diagnostics: tuple[str, ...] = ()


class StructuralFeatureCount(PrototypeModel):
    feature: str
    count: int = Field(ge=0)


class ReconstructionComparison(PrototypeModel):
    entry_id: str
    source_features: tuple[StructuralFeatureCount, ...]
    observed_candidates: tuple[StructuralFeatureCount, ...]
    matched_features: tuple[str, ...] = ()
    missing_features: tuple[str, ...] = ()
    extra_candidates: tuple[str, ...] = ()
    matched_relationships: tuple[str, ...] = ()
    unresolved_relationships: tuple[str, ...] = ()
    extra_relationships: tuple[str, ...] = ()
    relationship_validations: tuple[RelationshipValidation, ...] = ()
    containment_edges: tuple[ContainmentEdge, ...] = ()
    matched_containment_edges: tuple[str, ...] = ()
    missing_containment_edges: tuple[str, ...] = ()
    extra_containment_edges: tuple[str, ...] = ()
    containment_status: Literal["exact", "mismatch", "not_applicable"] = "not_applicable"
    glyph_ownership: tuple[GlyphOwnershipDisposition, ...] = ()
    unassigned_glyph_indices: tuple[int, ...] = ()
    multiply_assigned_glyph_indices: tuple[int, ...] = ()
    incorrectly_assigned_glyph_indices: tuple[int, ...] = ()
    invalid_glyph_references: tuple[int, ...] = ()
    glyph_count: int = Field(default=0, ge=0)
    accounted_glyph_count: int = Field(default=0, ge=0)
    ownership_accounting_complete: bool = False
    end_to_end_glyph_accounting_complete: bool = False
    relation_type_metrics: tuple[RelationTypeMetrics, ...] = ()
    validation_precision: float | None = Field(default=None, ge=0, le=1)
    validation_recall: float | None = Field(default=None, ge=0, le=1)
    exact_relationship_count: int = Field(default=0, ge=0)
    expected_relationship_count: int = Field(default=0, ge=0)
    extra_observed_relationship_count: int = Field(default=0, ge=0)
    status: Literal["relationship_match", "partial_relationship_match", "relationship_mismatch", "not_comparable"]
    notes: tuple[str, ...] = ()


class EquationReconstructionCase(PrototypeModel):
    entry_id: str
    source_tree: SourceExpressionTree
    geometry: GeometryReconstruction
    comparison: ReconstructionComparison


class EquationReconstructionReport(PrototypeModel):
    report_version: str = "4.0"
    parser_version: str
    case_count: int = Field(ge=1)
    cases: tuple[EquationReconstructionCase, ...]
    limitations: tuple[str, ...] = ()
