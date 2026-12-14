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
    bbox: tuple[float, float, float, float]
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
    """A proposed operand-ownership edge grounded in two-dimensional layout.

    Confidence is a heuristic ranking weight in this prototype, not a calibrated
    probability that the proposed ownership relation is correct.
    """

    relation: Literal["fraction", "superscript", "subscript", "radical"]
    anchor_glyph_indices: tuple[int, ...]
    operand_groups: tuple[tuple[str, tuple[int, ...]], ...]
    bbox: tuple[float, float, float, float] | None = None
    evidence: tuple[str, ...]
    confidence: float = Field(ge=0, le=1)
    candidate_group_id: str | None = None


class OperandValidation(PrototypeModel):
    role: str
    expected_text: str | None
    observed_text: str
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
    observed_relation_index: int | None = None
    operands: tuple[OperandValidation, ...]
    status: Literal["exact", "partial", "mismatch", "unresolved", "unscorable"]
    diagnostics: tuple[str, ...] = ()


class SpatialObservationNode(PrototypeModel):
    """One immutable, source-addressable page observation in the spatial map."""

    node_id: str
    kind: Literal["glyph", "drawing", "image", "text_trace"]
    page_index: int = Field(ge=0)
    bbox: tuple[float, float, float, float] | None = None
    value: str = ""
    source_index: int = Field(ge=0)
    block_index: int | None = None
    line_index: int | None = None
    span_index: int | None = None
    character_index: int | None = None
    trace_character_index: int | None = None
    glyph_id: int | None = None
    font: str | None = None
    font_size: float | None = None
    trace_text: str | None = None
    trace_character_count: int | None = None
    origin: tuple[float, float] | None = None
    sequence_number: int | None = None
    writing_mode: int | None = None
    bidi_level: int | None = None
    direction: tuple[float, float] | None = None


class RegionHypothesis(PrototypeModel):
    """Overlapping region proposal; never a source owner or hard partition."""

    region_id: str
    kind: Literal["page", "block", "line", "connected_component", "text_trace"]
    bbox: tuple[float, float, float, float]
    node_ids: tuple[str, ...]
    evidence: tuple[str, ...]


class SpatialCandidateEdge(PrototypeModel):
    """Candidate geometric relationship with its evidence channel."""

    edge_id: str
    source_node_id: str
    target_node_id: str
    relation: Literal[
        "line_of_sight", "horizontal_continuation", "above_below",
        "structural_candidate",
    ]
    channel: Literal["los", "non_los", "geometry"]
    evidence: tuple[str, ...]
    measurements: dict[str, float] = Field(default_factory=dict)


class TraceGlyphCorrespondence(PrototypeModel):
    """Conservative link between independent text-trace and RAWDICT observations."""

    trace_node_id: str
    status: Literal["matched", "ambiguous", "unmatched"]
    matched_glyph_node_id: str | None = None
    candidate_glyph_node_ids: tuple[str, ...] = ()
    score: float | None = Field(default=None, ge=0, le=1)
    evidence: tuple[str, ...] = ()


class PageSpatialMap(PrototypeModel):
    """Page-wide coordinate-faithful map and revisable region hypotheses."""

    page_index: int = Field(ge=0)
    coordinate_system: str
    nodes: tuple[SpatialObservationNode, ...]
    regions: tuple[RegionHypothesis, ...]
    candidate_edges: tuple[SpatialCandidateEdge, ...]
    trace_glyph_correspondences: tuple[TraceGlyphCorrespondence, ...] = ()


class GraphAlternative(PrototypeModel):
    """One globally compatible parse retained when resolution is ambiguous."""

    alternative_id: str
    relation_indices: tuple[int, ...]
    reason: str


class SymbolLayoutNode(PrototypeModel):
    """A selected structural relation in the Symbol Layout Tree."""

    node_id: str
    relation: Literal["fraction", "superscript", "subscript", "radical"]
    component_glyph_indices: tuple[int, ...]
    operand_groups: tuple[tuple[str, tuple[int, ...]], ...]
    child_node_ids: tuple[str, ...] = ()


class GraphResolution(PrototypeModel):
    """Deterministic global resolution; alternatives are never silently discarded."""

    selected_relation_indices: tuple[int, ...] = ()
    alternatives: tuple[GraphAlternative, ...] = ()
    unresolved_relation_indices: tuple[int, ...] = ()
    slt_nodes: tuple[SymbolLayoutNode, ...] = ()
    slt_root_node_ids: tuple[str, ...] = ()
    diagnostics: tuple[str, ...] = ()
    duplicate_relation_groups: tuple[tuple[int, ...], ...] = ()
    alternatives_complete: bool = True


class GeometryReconstruction(PrototypeModel):
    entry_id: str
    page_index: int = Field(ge=0)
    glyphs: tuple[GlyphBox, ...]
    candidates: tuple[GeometricRelationCandidate, ...]
    relations: tuple[LayoutRelation, ...] = ()
    spatial_map: PageSpatialMap | None = None
    graph_resolution: GraphResolution | None = None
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
    report_version: str = "3.0"
    parser_version: str
    case_count: int = Field(ge=1)
    cases: tuple[EquationReconstructionCase, ...]
    limitations: tuple[str, ...] = ()
