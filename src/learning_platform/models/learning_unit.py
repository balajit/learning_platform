"""Learning Unit models — discrete units of learning content.

A ``LearningUnit`` is a self-contained chunk of educational material
(a topic, lesson, or module) composed of references back into the
canonical document.  Content is *never* duplicated — every reference
is a ``NodeRef`` UUID that points to the source ``DocumentNode``.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

# ──────────────────────────────────────────────────────────────────────────────
# Enums
# ──────────────────────────────────────────────────────────────────────────────


class UnitType(StrEnum):
    """Hierarchy of learning unit granularity."""

    COURSE = "course"
    MODULE = "module"
    LESSON = "lesson"
    TOPIC = "topic"


class Difficulty(StrEnum):
    """Estimated difficulty level for a learning unit."""

    BASIC = "basic"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


# ──────────────────────────────────────────────────────────────────────────────
# Node Reference
# ──────────────────────────────────────────────────────────────────────────────


class NodeRef(BaseModel):
    """A reference to a ``DocumentNode`` in the canonical document.

    Carries only the UUID of the referenced node plus a human-readable
    summary.  The actual content lives exclusively in the canonical
    document — never duplicated here.
    """

    node_id: UUID
    summary: str = ""


# ──────────────────────────────────────────────────────────────────────────────
# Learning Unit
# ──────────────────────────────────────────────────────────────────────────────


class LearningUnit(BaseModel):
    """A single discrete unit of learning content.

    Units form a tree: COURSE → MODULE → LESSON → TOPIC.

    Every list field (``content_references``, ``definitions``, …) holds
    ``NodeRef`` instances that point back to the canonical document.
    Content is never stored inside the unit itself.

    Attributes
    ----------
    id : UUID
        Globally unique identifier.
    unit_type : UnitType
        Granularity level within the hierarchy.
    title : str
        Human-readable title derived from the section heading.
    learning_objectives : list[str]
        Strings extracted from ``ObjectiveAnnotation`` instances scoped
        to this unit's content nodes.
    content_references : list[NodeRef]
        Paragraphs, lists, notes, and callouts that make up the body.
    definitions : list[NodeRef]
        Key term–definition pairs scoped to this unit.
    examples : list[NodeRef]
        Example callouts or example-annotated paragraphs.
    figures : list[NodeRef]
        Figures (images, diagrams) that appear in this unit.
    tables : list[NodeRef]
        Table blocks that appear in this unit.
    equations : list[NodeRef]
        Equations that appear in this unit.
    exercises : list[NodeRef]
        Exercises or problems scoped to this unit.
    estimated_study_time_minutes : int
        Rough estimate based on word count and exercise count.
    difficulty : Difficulty
        Estimated difficulty derived from content and exercise analysis.
    parent_id : UUID | None
        ``None`` only for the root COURSE unit.
    children_ids : list[UUID]
        Ordered child unit IDs (reading order).
    prerequisite_ids : list[UUID]
        Other unit IDs this unit depends on (set by sequence builder).
    metadata : dict[str, Any]
        Open key-value store for stage-specific data.
    """

    id: UUID = Field(default_factory=uuid4)
    # ``id`` remains the logical identity. These optional fields identify one
    # immutable content version when a caller is operating in run-aware code.
    version_id: UUID | None = None
    processing_run_id: UUID | None = None
    unit_type: UnitType
    title: str
    description: str = ""

    # ── learning objectives (plain strings, not node refs) ──
    learning_objectives: list[str] = Field(default_factory=list)

    # ── node references — all point into the canonical document ──
    content_references: list[NodeRef] = Field(default_factory=list)
    definitions: list[NodeRef] = Field(default_factory=list)
    examples: list[NodeRef] = Field(default_factory=list)
    figures: list[NodeRef] = Field(default_factory=list)
    tables: list[NodeRef] = Field(default_factory=list)
    equations: list[NodeRef] = Field(default_factory=list)
    exercises: list[NodeRef] = Field(default_factory=list)

    # ── study metadata ──
    estimated_study_time_minutes: int = 0
    difficulty: Difficulty = Difficulty.BASIC

    # ── hierarchy ──
    parent_id: UUID | None = None
    children_ids: list[UUID] = Field(default_factory=list)
    prerequisite_ids: list[UUID] = Field(default_factory=list)

    # ── internal: tracks all document node IDs belonging to this unit ──
    source_node_ids: list[UUID] = Field(default_factory=list)

    # ── open metadata ──
    metadata: dict[str, Any] = Field(default_factory=dict)


class LearningUnitIdentity(BaseModel):
    """Stable logical identity shared by zero or more unit versions."""

    model_config = ConfigDict(frozen=True)

    id: UUID
    created_processing_run_id: UUID | None = None


class LearningUnitVersion(BaseModel):
    """One immutable LearningUnit representation produced by a run."""

    model_config = ConfigDict(frozen=True)

    version_id: UUID = Field(default_factory=uuid4)
    processing_run_id: UUID
    unit: LearningUnit

    @model_validator(mode="after")
    def validate_embedded_version_identity(self) -> LearningUnitVersion:
        if self.unit.version_id is not None and self.unit.version_id != self.version_id:
            raise ValueError("LearningUnit.version_id must match its LearningUnitVersion")
        if (
            self.unit.processing_run_id is not None
            and self.unit.processing_run_id != self.processing_run_id
        ):
            raise ValueError("LearningUnit.processing_run_id must match its LearningUnitVersion")
        return self

    @property
    def identity_id(self) -> UUID:
        """Return the logical identity represented by the enclosed unit."""
        return self.unit.id


class LearningUnitLineageRelation(StrEnum):
    """Supported identity transitions between adjacent processing runs."""

    UNCHANGED = "unchanged"
    REPLACED = "replaced"
    SPLIT = "split"
    MERGED = "merged"
    REMOVED = "removed"
    CREATED = "created"
    UNRESOLVED = "unresolved"


class SourceNodeEvidence(BaseModel):
    """Exact canonical source-node anchors asserted for one unit version."""

    model_config = ConfigDict(frozen=True)

    version_id: UUID
    canonical_node_ids: tuple[UUID, ...] = ()
    stable_canonical: bool = True

    @model_validator(mode="after")
    def validate_unique_nodes(self) -> SourceNodeEvidence:
        if len(set(self.canonical_node_ids)) != len(self.canonical_node_ids):
            raise ValueError("Source-node evidence cannot contain duplicate anchors")
        return self


class LearningUnitLineageEvidence(BaseModel):
    """Evidence and provenance supplied for one explicit lineage decision."""

    model_config = ConfigDict(frozen=True)

    source_node_ids: tuple[UUID, ...]
    description: str = Field(min_length=1)
    provenance: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_unique_nodes(self) -> LearningUnitLineageEvidence:
        if len(set(self.source_node_ids)) != len(self.source_node_ids):
            raise ValueError("Lineage evidence cannot contain duplicate source-node IDs")
        return self


class LearningUnitLineageDecision(BaseModel):
    """Explicit decision input, grouped before it is expanded to directed rows."""

    model_config = ConfigDict(frozen=True)

    relation: LearningUnitLineageRelation
    predecessor_version_ids: tuple[UUID, ...] = ()
    successor_version_ids: tuple[UUID, ...] = ()
    evidence: LearningUnitLineageEvidence


class LearningUnitLineage(BaseModel):
    """One directed, evidence-backed lineage row between unit versions."""

    model_config = ConfigDict(frozen=True)

    relation: LearningUnitLineageRelation
    predecessor_identity_id: UUID | None = None
    successor_identity_id: UUID | None = None
    predecessor_version_id: UUID | None = None
    successor_version_id: UUID | None = None
    evidence: LearningUnitLineageEvidence
    decision_id: UUID = Field(default_factory=uuid4)


class LearningUnitLineageResolution(BaseModel):
    """Normalized current versions, their logical IDs, and lineage records."""

    model_config = ConfigDict(frozen=True)

    current_versions: tuple[LearningUnitVersion, ...]
    lineage: tuple[LearningUnitLineage, ...]
    identity_assignments: tuple[tuple[UUID, UUID], ...]

    def identity_for_version(self, version_id: UUID) -> UUID:
        """Look up the resolved logical identity for a current version."""
        try:
            return dict(self.identity_assignments)[version_id]
        except KeyError as exc:
            raise KeyError(f"No current version {version_id} in this resolution") from exc
