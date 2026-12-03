"""Revisioned semantic Book domain, separate from canonical source and study plans."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from learning_platform.models.document import (
    Callout,
    CodeBlock,
    Definition,
    Equation,
    Exercise,
    FormAreaBlock,
    Heading,
    Link,
    ListBlock,
    Note,
    Paragraph,
    Question,
    Reference,
    SourceLocation,
    TableBlock,
)
from learning_platform.models.document import (
    TextItem as CanonicalTextItem,
)
from learning_platform.models.learning_unit import LearningUnit, UnitType


class BookDomainModel(BaseModel):
    """Base for Book-owned contracts; misspelled fields should not be ignored."""

    model_config = ConfigDict(extra="forbid")


_BOOK_ASSET_LOCATOR_FIELDS = frozenset(
    {"image_base64", "image_uri", "image_url", "asset_uri", "asset_url", "storage_key"}
)
_LEADING_HEADING_NUMBER_RE = re.compile(r"^\s*(\d+(?:\.\d+)*)\s*(?:[.):\-]|\s)")
_CANDIDATE_COMPARISON_EVIDENCE_KINDS = frozenset(
    {
        "same_level_typography_comparison",
        "distinctive_relative_typography",
        "repeated_page_edge_heading",
    }
)

SEMANTIC_RELATIONSHIP_LEGACY_SCHEMA_VERSION = 1
SEMANTIC_RELATIONSHIP_SCHEMA_VERSION = 2
SEMANTIC_RELATIONSHIP_BINDING_SCHEMA_VERSION = 1


def _canonical_digest(payload: Any) -> str:
    encoded = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


EMPTY_SEMANTIC_RELATIONSHIP_DIGEST = _canonical_digest(
    {"schema_version": SEMANTIC_RELATIONSHIP_LEGACY_SCHEMA_VERSION, "relationships": []}
)
EMPTY_SEMANTIC_RELATIONSHIP_BINDING_DIGEST = EMPTY_SEMANTIC_RELATIONSHIP_DIGEST
EMPTY_SEMANTIC_RELATIONSHIP_DIGEST_V2 = _canonical_digest(
    {"schema_version": SEMANTIC_RELATIONSHIP_SCHEMA_VERSION, "relationships": []}
)
EMPTY_BOOK_ASSEMBLY_CONFIGURATION_DIGEST = _canonical_digest({})


def require_replayable_book_configuration_digest(configuration_digest: str) -> None:
    """Reject revisions whose effective configuration is not persisted for replay."""
    if configuration_digest.lower() != EMPTY_BOOK_ASSEMBLY_CONFIGURATION_DIGEST:
        raise ValueError(
            "non-empty Book assembly configuration is unsupported for persisted replay"
        )


def sanitize_book_asset_locators(value: Any) -> Any:
    """Recursively remove source-controlled asset bytes and locator fields."""
    if isinstance(value, dict):
        return {
            key: sanitize_book_asset_locators(item)
            for key, item in value.items()
            if not (isinstance(key, str) and key.casefold() in _BOOK_ASSET_LOCATOR_FIELDS)
        }
    if isinstance(value, list):
        return [sanitize_book_asset_locators(item) for item in value]
    if isinstance(value, tuple):
        return tuple(sanitize_book_asset_locators(item) for item in value)
    return value


class BookStructureType(StrEnum):
    BOOK = "book"
    PART = "part"
    CHAPTER = "chapter"
    SECTION = "section"
    SUBSECTION = "subsection"
    TOPIC = "topic"
    APPENDIX = "appendix"
    REVIEW_SECTION = "review_section"
    FRONT_MATTER = "front_matter"
    BACK_MATTER = "back_matter"
    UNSTRUCTURED_CONTENT = "unstructured_content"


class AssemblyStatus(StrEnum):
    PENDING = "pending"
    ASSEMBLING = "assembling"
    ASSEMBLED = "assembled"
    FAILED = "failed"


class StructuralStatus(StrEnum):
    NOT_VALIDATED = "not_validated"
    VALID = "valid"
    INVALID = "invalid"
    DEGRADED = "degraded"


class SourceFidelityStatus(StrEnum):
    NOT_EVALUATED = "not_evaluated"
    VALID = "valid"
    INCOMPLETE = "incomplete"
    UNSUPPORTED = "unsupported"


class LearningReadinessStatus(StrEnum):
    NOT_EVALUATED = "not_evaluated"
    READY = "ready"
    BLOCKED = "blocked"
    UNAVAILABLE = "unavailable"


class PublicationStatus(StrEnum):
    DRAFT = "draft"
    PUBLISHED = "published"
    SUPERSEDED = "superseded"


class BookValidationStatus(StrEnum):
    NOT_RUN = "not_run"
    VALID = "valid"
    INVALID = "invalid"
    DEGRADED = "degraded"
    UNAVAILABLE = "unavailable"


class DiagnosticSeverity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class BookCandidateDecision(StrEnum):
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    UNRESOLVED = "unresolved"
    INFERRED = "inferred"


class EvidenceGrade(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNKNOWN = "unknown"


class SourceDispositionType(StrEnum):
    INCLUDED = "included"
    INTENTIONALLY_EXCLUDED = "intentionally_excluded"
    NON_CONTENT = "non_content"
    DUPLICATE_OR_ALIAS = "duplicate_or_alias"
    UNSUPPORTED_PRESERVED = "unsupported_preserved"
    UNRESOLVED = "unresolved"


class LearningMappingStatus(StrEnum):
    EXACT = "exact"
    SUPPORTED = "supported"
    INFERRED = "inferred"
    AMBIGUOUS = "ambiguous"
    UNMATCHED = "unmatched"
    INVALID = "invalid"


class LearningMappingMethod(StrEnum):
    EXPLICIT = "explicit"
    STRUCTURAL_EVIDENCE = "structural_evidence"
    ORDER_ONLY = "order_only"
    MANUAL = "manual"


class AssetReferenceStatus(StrEnum):
    AVAILABLE = "available"
    MISSING = "missing"
    CORRUPT = "corrupt"
    UNVERIFIED = "unverified"


class BookContentRelationshipType(StrEnum):
    NESTED = "nested"
    CAPTION = "caption"
    CONTINUATION = "continuation"
    FIGURE_REFERENCE = "figure_reference"


class BookContentRelationshipStatus(StrEnum):
    RESOLVED = "resolved"
    UNRESOLVED = "unresolved"


class BookSemanticRelationshipType(StrEnum):
    SUPPORTS_OBJECTIVE = "supports_objective"
    COVERS_CONCEPT = "covers_concept"
    LEARNING_UNIT_PREREQUISITE_OF = "learning_unit_prerequisite_of"
    CONCEPT_PREREQUISITE_OF = "concept_prerequisite_of"


class BookSemanticRelationshipStatus(StrEnum):
    ACCEPTED = "accepted"
    INFERRED = "inferred"
    UNRESOLVED = "unresolved"


class BookSemanticTargetKind(StrEnum):
    STRUCTURE = "structure"
    CONTENT = "content"


class ValidationDiagnostic(BookDomainModel):
    id: UUID = Field(default_factory=uuid4)
    code: str = Field(min_length=1)
    severity: DiagnosticSeverity
    message: str = Field(min_length=1)
    entity_key: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)


class BookValidationReport(BookDomainModel):
    id: UUID = Field(default_factory=uuid4)
    status: BookValidationStatus = BookValidationStatus.NOT_RUN
    diagnostics: list[ValidationDiagnostic] = Field(default_factory=list)
    validated_at: datetime | None = None

    @model_validator(mode="after")
    def diagnostic_ids_are_unique(self) -> BookValidationReport:
        ids = [diagnostic.id for diagnostic in self.diagnostics]
        if len(ids) != len(set(ids)):
            raise ValueError("validation diagnostic IDs must be unique")
        return self


class BookRevisionReadiness(BookDomainModel):
    """Readiness dimensions owned by one immutable readiness assessment."""

    assembly_status: AssemblyStatus = AssemblyStatus.PENDING
    structural_status: StructuralStatus = StructuralStatus.NOT_VALIDATED
    source_fidelity_status: SourceFidelityStatus = SourceFidelityStatus.NOT_EVALUATED
    learning_readiness: LearningReadinessStatus = LearningReadinessStatus.NOT_EVALUATED
    publication_status: PublicationStatus = PublicationStatus.DRAFT
    diagnostics: list[ValidationDiagnostic] = Field(default_factory=list)

    @model_validator(mode="after")
    def diagnostic_ids_are_unique(self) -> BookRevisionReadiness:
        ids = [diagnostic.id for diagnostic in self.diagnostics]
        if len(ids) != len(set(ids)):
            raise ValueError("readiness diagnostic IDs must be unique")
        return self


class BookReadinessAssessment(BookDomainModel):
    """Immutable evaluation of one Book revision against one StudyPlan version."""

    id: UUID = Field(default_factory=uuid4)
    book_revision_id: UUID
    processing_run_id: UUID | None = None
    study_plan_version_id: UUID | None = None
    unit_set_digest: str = Field(pattern=r"^[0-9a-fA-F]{64}$")
    rules_version: str = Field(min_length=1)
    readiness: BookRevisionReadiness
    validation_report: BookValidationReport
    assessed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @model_validator(mode="after")
    def assessment_identity_is_valid(self) -> BookReadinessAssessment:
        if (
            self.study_plan_version_id is None
            and self.readiness.learning_readiness == LearningReadinessStatus.READY
        ):
            raise ValueError("a READY assessment requires an exact StudyPlan version")
        entity_ids = [
            self.id,
            self.validation_report.id,
            *(item.id for item in self.validation_report.diagnostics),
            *(item.id for item in self.readiness.diagnostics),
        ]
        if len(entity_ids) != len(set(entity_ids)):
            raise ValueError("readiness assessment entity IDs must be unique")
        return self

    @property
    def legacy_non_authorizing(self) -> bool:
        """Whether missing run provenance makes this assessment legacy-only."""
        return self.processing_run_id is None

    @property
    def authorization_eligible(self) -> bool:
        """Whether this assessment can authorize work for its exact run."""
        return (
            self.processing_run_id is not None
            and self.readiness.learning_readiness == LearningReadinessStatus.READY
        )


class LearningUnitMappingInput(BookDomainModel):
    """Stable LearningUnit fields that can affect revision mapping."""

    learning_unit_id: UUID
    unit_type: UnitType
    parent_id: UUID | None = None
    children_ids: list[UUID] = Field(default_factory=list)
    source_node_ids: list[UUID] = Field(default_factory=list)
    content_reference_node_ids: list[UUID] = Field(default_factory=list)

    @classmethod
    def from_learning_unit(cls, unit: LearningUnit) -> LearningUnitMappingInput:
        reference_fields = (
            "content_references",
            "definitions",
            "examples",
            "figures",
            "tables",
            "equations",
            "exercises",
        )
        content_reference_ids = {
            reference.node_id
            for field_name in reference_fields
            for reference in getattr(unit, field_name, [])
        }
        return cls(
            learning_unit_id=unit.id,
            unit_type=unit.unit_type,
            parent_id=unit.parent_id,
            children_ids=sorted(set(unit.children_ids), key=str),
            source_node_ids=sorted(set(unit.source_node_ids), key=str),
            content_reference_node_ids=sorted(content_reference_ids, key=str),
        )

    @model_validator(mode="after")
    def reference_ids_are_unique(self) -> LearningUnitMappingInput:
        for field_name in ("children_ids", "source_node_ids", "content_reference_node_ids"):
            values = getattr(self, field_name)
            if len(values) != len(set(values)):
                raise ValueError(f"{field_name} must not contain duplicate IDs")
        return self


def canonical_learning_unit_mapping_inventory_digest(
    inventory: list[LearningUnitMappingInput],
) -> str:
    ordered_inventory = sorted(inventory, key=lambda item: str(item.learning_unit_id))
    return _canonical_digest([item.model_dump(mode="json") for item in ordered_inventory])


class BookSourceProvenance(BookDomainModel):
    """Exact immutable source snapshot and its producing ProcessingRun."""

    source_document_id: UUID
    processing_run_id: UUID
    source_snapshot_id: UUID
    source_snapshot_digest: str = Field(pattern=r"^[0-9a-fA-F]{64}$")
    source_type: str | None = None
    source_archive_id: str | None = None


class BookRevisionManifest(BookDomainModel):
    """Immutable source and algorithm identity used to reproduce a revision."""

    source_document_id: UUID
    source_provenance_version: Literal[0, 1] = 0
    processing_run_id: UUID | None = None
    source_snapshot_id: UUID | None = None
    source_snapshot_digest: str | None = Field(default=None, pattern=r"^[0-9a-fA-F]{64}$")
    source_digest: str = Field(pattern=r"^[0-9a-fA-F]{64}$")
    source_archive_id: str = Field(min_length=1)
    canonical_source_node_ids: list[UUID] = Field(min_length=1)
    domain_schema_version: str = Field(min_length=1)
    structural_analyzer_version: str = Field(min_length=1)
    assembler_version: str = Field(min_length=1)
    mapping_version: str = Field(min_length=1)
    normalization_version: str = Field(min_length=1)
    content_transformation_version: str = Field(min_length=1)
    configuration_digest: str = Field(pattern=r"^[0-9a-fA-F]{64}$")
    revision_fingerprint: str = Field(pattern=r"^[0-9a-fA-F]{64}$")
    learning_unit_mapping_digest: str = Field(pattern=r"^[0-9a-fA-F]{64}$")
    semantic_relationship_digest: str = Field(
        default=EMPTY_SEMANTIC_RELATIONSHIP_DIGEST, pattern=r"^[0-9a-f]{64}$"
    )
    semantic_relationship_binding_digest: str = Field(
        default=EMPTY_SEMANTIC_RELATIONSHIP_BINDING_DIGEST,
        pattern=r"^[0-9a-f]{64}$",
    )
    semantic_relationship_version: Literal[0, 1, 2] = 0
    learning_unit_mapping_inventory: list[LearningUnitMappingInput] = Field(default_factory=list)
    eligible_learning_unit_ids: list[UUID] = Field(default_factory=list)
    validation_report_id: UUID
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("canonical_source_node_ids")
    @classmethod
    def source_node_ids_are_unique(cls, value: list[UUID]) -> list[UUID]:
        if len(value) != len(set(value)):
            raise ValueError("canonical source node IDs must be unique")
        return value

    @field_validator("eligible_learning_unit_ids")
    @classmethod
    def eligible_learning_unit_ids_are_unique(cls, value: list[UUID]) -> list[UUID]:
        if len(value) != len(set(value)):
            raise ValueError("eligible LearningUnit IDs must be unique")
        return value

    @field_validator("learning_unit_mapping_inventory")
    @classmethod
    def mapping_inventory_ids_are_unique(
        cls, value: list[LearningUnitMappingInput]
    ) -> list[LearningUnitMappingInput]:
        identifiers = [item.learning_unit_id for item in value]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("LearningUnit mapping inventory IDs must be unique")
        return value

    @model_validator(mode="after")
    def eligible_ids_are_in_mapping_inventory(self) -> BookRevisionManifest:
        inventory_ids = {item.learning_unit_id for item in self.learning_unit_mapping_inventory}
        if inventory_ids and not set(self.eligible_learning_unit_ids).issubset(inventory_ids):
            raise ValueError("eligible LearningUnit IDs must be present in the mapping inventory")
        provenance = (
            self.processing_run_id,
            self.source_snapshot_id,
            self.source_snapshot_digest,
        )
        if self.source_provenance_version == 0 and any(value is not None for value in provenance):
            raise ValueError("legacy source provenance version 0 cannot claim run or snapshot IDs")
        if self.source_provenance_version == 1 and any(value is None for value in provenance):
            raise ValueError(
                "source provenance version 1 requires an exact run and snapshot digest"
            )
        return self


class BookStructureNode(BookDomainModel):
    """One revision-owned semantic node; physical pages remain source locations."""

    id: UUID = Field(default_factory=uuid4)
    stable_key: str = Field(min_length=1)
    type: BookStructureType
    title: str = ""
    order: int = Field(ge=0)
    children: list[BookStructureNode] = Field(default_factory=list)
    content_references: list[BookContentReference] = Field(default_factory=list)
    source_node_ids: list[UUID] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("stable_key")
    @classmethod
    def stable_key_is_not_whitespace(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("stable_key must not be blank")
        return value

    @field_validator("source_node_ids")
    @classmethod
    def source_anchors_are_unique(cls, value: list[UUID]) -> list[UUID]:
        if len(value) != len(set(value)):
            raise ValueError("source node anchors must be unique within a structure node")
        return value

    @model_validator(mode="after")
    def child_order_is_valid(self) -> BookStructureNode:
        _validate_orders([child.order for child in self.children], "child structure nodes")
        _validate_orders([ref.order for ref in self.content_references], "content references")
        if any(child.type == BookStructureType.BOOK for child in self.children):
            raise ValueError("BOOK may only appear as the revision root")
        return self


class BookSourceLocation(BookDomainModel):
    source_node_id: UUID
    location: SourceLocation


class BookSemanticTarget(BookDomainModel):
    """Revision-local Book target for an objective or concept relationship."""

    kind: BookSemanticTargetKind
    stable_key: str = Field(min_length=1)


class SupportsObjectiveEvidenceClaim(BookDomainModel):
    relationship_type: Literal[BookSemanticRelationshipType.SUPPORTS_OBJECTIVE]
    learning_unit_id: UUID
    objective_text: str = Field(min_length=1)
    book_target: BookSemanticTarget


class CoversConceptEvidenceClaim(BookDomainModel):
    relationship_type: Literal[BookSemanticRelationshipType.COVERS_CONCEPT]
    concept_semantic_id: UUID
    book_target: BookSemanticTarget


class LearningUnitPrerequisiteEvidenceClaim(BookDomainModel):
    relationship_type: Literal[BookSemanticRelationshipType.LEARNING_UNIT_PREREQUISITE_OF]
    prerequisite_learning_unit_id: UUID
    dependent_learning_unit_id: UUID
    declaration_source: Literal["LearningUnit.prerequisite_ids"]


class ConceptPrerequisiteEvidenceClaim(BookDomainModel):
    relationship_type: Literal[BookSemanticRelationshipType.CONCEPT_PREREQUISITE_OF]
    prerequisite_concept_semantic_id: UUID
    dependent_concept_semantic_id: UUID
    relationship_source_id: UUID
    relationship_target_id: UUID
    relationship_type_claim: Literal["prerequisite"] = "prerequisite"


BookSemanticEvidenceClaim = Annotated[
    SupportsObjectiveEvidenceClaim
    | CoversConceptEvidenceClaim
    | LearningUnitPrerequisiteEvidenceClaim
    | ConceptPrerequisiteEvidenceClaim,
    Field(discriminator="relationship_type"),
]


class BookConceptEndpoint(BookDomainModel):
    """Concept semantic identity plus its exact persisted version binding."""

    semantic_id: UUID
    version_digest: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    storage_id: UUID | None = None
    processing_run_id: UUID | None = None

    @model_validator(mode="after")
    def endpoint_binding_is_atomic(self) -> BookConceptEndpoint:
        if (self.storage_id is None) != (self.processing_run_id is None):
            raise ValueError(
                "Concept storage IDs and producing ProcessingRun IDs must be supplied together"
            )
        if self.storage_id is not None and self.version_digest is None:
            raise ValueError("a bound Concept endpoint requires its semantic version digest")
        return self


class BookSemanticRelationshipEvidence(BookDomainModel):
    """Canonical source evidence supporting one revision-owned semantic edge."""

    kind: str = Field(min_length=1)
    claim: BookSemanticEvidenceClaim | None = None
    source_node_ids: list[UUID] = Field(default_factory=list)
    source_locations: list[BookSourceLocation] = Field(default_factory=list)
    reference: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)

    @field_validator("source_node_ids")
    @classmethod
    def source_ids_are_unique(cls, value: list[UUID]) -> list[UUID]:
        if len(value) != len(set(value)):
            raise ValueError("relationship evidence source IDs must be unique")
        return value

    @model_validator(mode="after")
    def locations_match_evidence_sources(self) -> BookSemanticRelationshipEvidence:
        source_ids = set(self.source_node_ids)
        if any(location.source_node_id not in source_ids for location in self.source_locations):
            raise ValueError("relationship source locations must match evidence source IDs")
        return self


class BookSemanticRelationship(BookDomainModel):
    """Finite, typed, evidence-bearing semantic relationship owned by one revision."""

    id: UUID = Field(default_factory=uuid4)
    type: BookSemanticRelationshipType
    status: BookSemanticRelationshipStatus
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    processing_run_id: UUID
    book_target: BookSemanticTarget | None = None
    learning_unit_id: UUID | None = None
    objective_text: str | None = None
    prerequisite_learning_unit_id: UUID | None = None
    dependent_learning_unit_id: UUID | None = None
    concept: BookConceptEndpoint | None = None
    prerequisite_concept: BookConceptEndpoint | None = None
    dependent_concept: BookConceptEndpoint | None = None
    evidence: list[BookSemanticRelationshipEvidence] = Field(default_factory=list)
    provenance: dict[str, Any] = Field(default_factory=dict)
    findings: list[ValidationDiagnostic] = Field(default_factory=list)

    @model_validator(mode="after")
    def endpoint_matrix_is_valid(self) -> BookSemanticRelationship:
        has_unit = self.learning_unit_id is not None
        has_objective = self.objective_text is not None
        has_unit_prerequisite = self.prerequisite_learning_unit_id is not None
        has_unit_dependent = self.dependent_learning_unit_id is not None
        has_concept = self.concept is not None
        has_concept_prerequisite = self.prerequisite_concept is not None
        has_concept_dependent = self.dependent_concept is not None

        if self.type == BookSemanticRelationshipType.SUPPORTS_OBJECTIVE:
            valid = (
                self.book_target is not None
                and has_unit
                and has_objective
                and bool(self.objective_text and self.objective_text.strip())
                and not any(
                    (
                        has_unit_prerequisite,
                        has_unit_dependent,
                        has_concept,
                        has_concept_prerequisite,
                        has_concept_dependent,
                    )
                )
            )
        elif self.type == BookSemanticRelationshipType.COVERS_CONCEPT:
            valid = (
                self.book_target is not None
                and has_concept
                and not any(
                    (
                        has_unit,
                        has_objective,
                        has_unit_prerequisite,
                        has_unit_dependent,
                        has_concept_prerequisite,
                        has_concept_dependent,
                    )
                )
            )
        elif self.type == BookSemanticRelationshipType.LEARNING_UNIT_PREREQUISITE_OF:
            valid = (
                self.book_target is None
                and has_unit_prerequisite
                and has_unit_dependent
                and self.prerequisite_learning_unit_id != self.dependent_learning_unit_id
                and not any(
                    (
                        has_unit,
                        has_objective,
                        has_concept,
                        has_concept_prerequisite,
                        has_concept_dependent,
                    )
                )
            )
        else:
            valid = (
                self.book_target is None
                and has_concept_prerequisite
                and has_concept_dependent
                and self.prerequisite_concept.semantic_id != self.dependent_concept.semantic_id
                and not any(
                    (
                        has_unit,
                        has_objective,
                        has_unit_prerequisite,
                        has_unit_dependent,
                        has_concept,
                    )
                )
            )
        if not valid:
            raise ValueError("semantic relationship endpoints do not match its finite type")

        concept_endpoints = [
            endpoint
            for endpoint in (
                self.concept,
                self.prerequisite_concept,
                self.dependent_concept,
            )
            if endpoint is not None
        ]
        if any(
            endpoint.processing_run_id is not None
            and endpoint.processing_run_id != self.processing_run_id
            for endpoint in concept_endpoints
        ):
            raise ValueError("Concept endpoints must use the relationship's exact ProcessingRun")
        if self.status != BookSemanticRelationshipStatus.UNRESOLVED and not self.evidence:
            raise ValueError("accepted or inferred semantic relationships require evidence")
        for item in self.evidence:
            claim = item.claim
            if claim is None:
                continue  # LP014 evidence remains readable but is non-authorizing.
            if claim.relationship_type != self.type:
                raise ValueError("semantic evidence claim type does not match its relationship")
            if isinstance(claim, SupportsObjectiveEvidenceClaim) and (
                claim.learning_unit_id != self.learning_unit_id
                or claim.objective_text != self.objective_text
                or claim.book_target != self.book_target
            ):
                raise ValueError("objective evidence claim does not match relationship endpoints")
            if isinstance(claim, CoversConceptEvidenceClaim) and (
                self.concept is None
                or claim.concept_semantic_id != self.concept.semantic_id
                or claim.book_target != self.book_target
            ):
                raise ValueError("Concept coverage evidence claim does not match endpoints")
            if isinstance(claim, LearningUnitPrerequisiteEvidenceClaim) and (
                claim.prerequisite_learning_unit_id != self.prerequisite_learning_unit_id
                or claim.dependent_learning_unit_id != self.dependent_learning_unit_id
            ):
                raise ValueError(
                    "LearningUnit prerequisite evidence claim does not match endpoints"
                )
            if isinstance(claim, ConceptPrerequisiteEvidenceClaim) and (
                self.prerequisite_concept is None
                or self.dependent_concept is None
                or claim.prerequisite_concept_semantic_id != self.prerequisite_concept.semantic_id
                or claim.dependent_concept_semantic_id != self.dependent_concept.semantic_id
                or claim.relationship_source_id != self.prerequisite_concept.semantic_id
                or claim.relationship_target_id != self.dependent_concept.semantic_id
            ):
                raise ValueError("Concept prerequisite evidence claim does not match endpoints")
        if self.status != BookSemanticRelationshipStatus.UNRESOLVED and any(
            endpoint.version_digest is None for endpoint in concept_endpoints
        ):
            raise ValueError("resolved Concept relationships require endpoint version digests")
        if self.status in {
            BookSemanticRelationshipStatus.ACCEPTED,
            BookSemanticRelationshipStatus.INFERRED,
        } and any(endpoint.storage_id is None for endpoint in concept_endpoints):
            raise ValueError("resolved Concept relationships require exact storage bindings")
        return self

    @property
    def eligible_for_downstream(self) -> bool:
        """Only accepted relationships may be consumed as authoritative semantics."""
        return (
            self.status == BookSemanticRelationshipStatus.ACCEPTED
            and bool(self.evidence)
            and all(item.claim is not None for item in self.evidence)
        )


def semantic_relationship_identity_payload(
    relationship: BookSemanticRelationship,
) -> dict[str, Any]:
    """Return the finite logical endpoint key, excluding evidence and status."""
    payload: dict[str, Any] = {"type": relationship.type.value}
    if relationship.book_target is not None:
        payload["book_target"] = relationship.book_target.model_dump(mode="json")
    if relationship.learning_unit_id is not None:
        payload["learning_unit_id"] = str(relationship.learning_unit_id)
    if relationship.objective_text is not None:
        payload["objective_text"] = relationship.objective_text
    if relationship.prerequisite_learning_unit_id is not None:
        payload["prerequisite_learning_unit_id"] = str(relationship.prerequisite_learning_unit_id)
    if relationship.dependent_learning_unit_id is not None:
        payload["dependent_learning_unit_id"] = str(relationship.dependent_learning_unit_id)
    for field_name in ("concept", "prerequisite_concept", "dependent_concept"):
        endpoint = getattr(relationship, field_name)
        if endpoint is not None:
            payload[field_name] = {
                "semantic_id": str(endpoint.semantic_id),
                "version_digest": endpoint.version_digest,
            }
    return payload


def semantic_relationship_edge_key(relationship: BookSemanticRelationship) -> str:
    return _canonical_digest(semantic_relationship_identity_payload(relationship))


def semantic_relationship_digest(
    relationships: list[BookSemanticRelationship],
    *,
    schema_version: int = SEMANTIC_RELATIONSHIP_SCHEMA_VERSION,
) -> str:
    """Hash semantic endpoints, evidence, status, confidence and derivation provenance."""
    digest_schema_version = (
        SEMANTIC_RELATIONSHIP_LEGACY_SCHEMA_VERSION
        if schema_version in {0, SEMANTIC_RELATIONSHIP_LEGACY_SCHEMA_VERSION}
        else schema_version
    )
    if digest_schema_version not in {
        SEMANTIC_RELATIONSHIP_LEGACY_SCHEMA_VERSION,
        SEMANTIC_RELATIONSHIP_SCHEMA_VERSION,
    }:
        raise ValueError(f"unsupported semantic relationship digest version: {schema_version}")
    payloads: list[dict[str, Any]] = []
    for relationship in relationships:
        evidence = [
            item.model_dump(mode="json", exclude={"claim"})
            if digest_schema_version == SEMANTIC_RELATIONSHIP_LEGACY_SCHEMA_VERSION
            else item.model_dump(mode="json")
            for item in relationship.evidence
        ]
        evidence.sort(key=lambda item: json.dumps(item, ensure_ascii=False, sort_keys=True))
        payloads.append(
            {
                **semantic_relationship_identity_payload(relationship),
                "status": relationship.status.value,
                "confidence": relationship.confidence,
                "evidence": evidence,
                "provenance": relationship.provenance,
                "findings": [
                    {
                        "code": item.code,
                        "severity": item.severity.value,
                        "message": item.message,
                        "entity_key": item.entity_key,
                        "details": item.details,
                    }
                    for item in relationship.findings
                ],
            }
        )
    payloads.sort(key=lambda item: json.dumps(item, ensure_ascii=False, sort_keys=True))
    return _canonical_digest(
        {
            "schema_version": digest_schema_version,
            "relationships": payloads,
        }
    )


def semantic_relationship_binding_digest(
    relationships: list[BookSemanticRelationship],
) -> str:
    """Hash exact Concept storage-row and ProcessingRun bindings."""
    payloads = []
    for relationship in relationships:
        endpoints = []
        for field_name in ("concept", "prerequisite_concept", "dependent_concept"):
            endpoint = getattr(relationship, field_name)
            if endpoint is not None:
                endpoints.append(
                    {
                        "field": field_name,
                        "semantic_id": str(endpoint.semantic_id),
                        "storage_id": str(endpoint.storage_id) if endpoint.storage_id else None,
                        "processing_run_id": (
                            str(endpoint.processing_run_id) if endpoint.processing_run_id else None
                        ),
                    }
                )
        payloads.append(
            {
                "edge_key": semantic_relationship_edge_key(relationship),
                "processing_run_id": (
                    str(relationship.processing_run_id) if relationship.processing_run_id else None
                ),
                "concept_endpoints": endpoints,
            }
        )
    payloads.sort(key=lambda item: json.dumps(item, ensure_ascii=False, sort_keys=True))
    return _canonical_digest(
        {
            "schema_version": SEMANTIC_RELATIONSHIP_BINDING_SCHEMA_VERSION,
            "relationships": payloads,
        }
    )


class BookAssetReference(BookDomainModel):
    """A content-addressed image identity plus its source occurrence; bytes are absent."""

    asset_id: str = Field(min_length=1)
    source_node_id: UUID
    source_snapshot_id: UUID | None = None
    content_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    status: AssetReferenceStatus = AssetReferenceStatus.UNVERIFIED

    @model_validator(mode="before")
    @classmethod
    def reject_caller_supplied_storage_locator(cls, value: Any) -> Any:
        if isinstance(value, dict) and any(
            isinstance(key, str) and key.casefold() == "storage_key" for key in value
        ):
            raise ValueError(
                "Book asset references use exact snapshot/source IDs, not storage_key"
            )
        return value

    @model_validator(mode="after")
    def asset_identity_is_consistent(self) -> BookAssetReference:
        if self.content_sha256 is not None and self.asset_id != f"sha256:{self.content_sha256}":
            raise ValueError("asset_id must match the content SHA-256 identity")
        if self.status == AssetReferenceStatus.AVAILABLE and (
            self.content_sha256 is None or self.source_snapshot_id is None
        ):
            raise ValueError("available assets require a digest and exact source snapshot")
        return self


class BookFigureContent(BookDomainModel):
    type: Literal["figure"] = "figure"
    asset: BookAssetReference
    alt_text: str = ""
    caption: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)


class WorkedExampleContent(BookDomainModel):
    type: Literal["worked_example"] = "worked_example"
    title: str = ""
    problem: str = ""
    solution: str = ""
    explanation: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)


def is_book_caption_content(payload: Any) -> bool:
    """Whether a typed Book payload can safely represent a source figure caption."""
    return isinstance(
        payload,
        (
            Paragraph,
            CanonicalTextItem,
            Heading,
            Definition,
            Note,
            Callout,
            Reference,
            Exercise,
            Question,
            WorkedExampleContent,
            CodeBlock,
            Link,
        ),
    )


class UnknownBookContent(BookDomainModel):
    type: Literal["unknown"] = "unknown"
    original_type: str = Field(min_length=1)
    original_payload: dict[str, Any]

    @model_validator(mode="before")
    @classmethod
    def strip_asset_locators_from_preserved_content(cls, value: Any) -> Any:
        if not isinstance(value, dict) or "original_payload" not in value:
            return value
        sanitized = dict(value)
        sanitized["original_payload"] = sanitize_book_asset_locators(value["original_payload"])
        return sanitized


class BookContentRelationship(BookDomainModel):
    """Source-anchored relationship from a content block to another content block."""

    relation: BookContentRelationshipType
    source_node_id: UUID
    target_source_node_id: UUID
    target_content_block_key: str | None = None
    order: int = Field(ge=0)
    status: BookContentRelationshipStatus
    evidence: str = Field(min_length=1)

    @model_validator(mode="after")
    def target_matches_status(self) -> BookContentRelationship:
        if (self.status == BookContentRelationshipStatus.RESOLVED) != (
            self.target_content_block_key is not None
        ):
            raise ValueError("resolved content relationships require exactly one target block")
        return self


BookContentPayload = Annotated[
    Paragraph
    | CanonicalTextItem
    | Heading
    | Definition
    | Note
    | Callout
    | Reference
    | Exercise
    | Question
    | WorkedExampleContent
    | BookFigureContent
    | TableBlock
    | Equation
    | CodeBlock
    | ListBlock
    | FormAreaBlock
    | Link
    | UnknownBookContent,
    Field(discriminator="type"),
]

_KNOWN_CONTENT_TYPES = frozenset(
    {
        "paragraph",
        "text_item",
        "heading",
        "definition",
        "note",
        "callout",
        "reference",
        "exercise",
        "question",
        "worked_example",
        "figure",
        "table",
        "equation",
        "code_block",
        "list",
        "form_area",
        "link",
        "unknown",
    }
)


def _preserve_unknown_content(value: Any) -> Any:
    if not isinstance(value, dict):
        return value
    discriminator = value.get("type")
    if not isinstance(discriminator, str) or discriminator in _KNOWN_CONTENT_TYPES:
        return value
    return {
        "type": "unknown",
        "original_type": discriminator,
        "original_payload": value,
    }


BookContentValue = Annotated[BookContentPayload, BeforeValidator(_preserve_unknown_content)]


class BookContentBlock(BookDomainModel):
    id: UUID = Field(default_factory=uuid4)
    stable_key: str = Field(min_length=1)
    payload: BookContentValue
    source_node_ids: list[UUID] = Field(min_length=1)
    source_locations: list[BookSourceLocation] = Field(default_factory=list)
    transformation_lineage: list[str] = Field(default_factory=list)
    relationships: list[BookContentRelationship] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("stable_key")
    @classmethod
    def stable_key_is_not_whitespace(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("stable_key must not be blank")
        return value

    @field_validator("source_node_ids")
    @classmethod
    def source_lineage_is_unique(cls, value: list[UUID]) -> list[UUID]:
        if len(value) != len(set(value)):
            raise ValueError("content source node IDs must be unique")
        return value

    @model_validator(mode="after")
    def locations_match_lineage(self) -> BookContentBlock:
        lineage = set(self.source_node_ids)
        if any(location.source_node_id not in lineage for location in self.source_locations):
            raise ValueError(
                "source locations must reference a source node in the content lineage"
            )
        relationship_orders: set[tuple[BookContentRelationshipType, UUID, int]] = set()
        for relationship in self.relationships:
            if relationship.source_node_id not in lineage:
                raise ValueError("content relationship source must be in the block lineage")
            order_key = (
                relationship.relation,
                relationship.source_node_id,
                relationship.order,
            )
            if order_key in relationship_orders:
                raise ValueError("content relationship order must be unique per relation/source")
            relationship_orders.add(order_key)
        return self


class BookContentReference(BookDomainModel):
    id: UUID = Field(default_factory=uuid4)
    content_block_key: str = Field(min_length=1)
    order: int = Field(ge=0)
    shared_content_evidence: str | None = None


class CandidateEvidence(BookDomainModel):
    kind: str = Field(min_length=1)
    description: str = Field(min_length=1)
    source_node_ids: list[UUID] = Field(default_factory=list)
    grade: EvidenceGrade = EvidenceGrade.UNKNOWN
    details: dict[str, Any] = Field(default_factory=dict)


class BookStructuralCandidate(BookDomainModel):
    id: UUID = Field(default_factory=uuid4)
    candidate_key: str = Field(min_length=1)
    proposed_type: BookStructureType
    source_node_ids: list[UUID] = Field(min_length=1)
    heading_text: str = ""
    numbering_evidence: list[CandidateEvidence] = Field(default_factory=list)
    toc_evidence: list[CandidateEvidence] = Field(default_factory=list)
    layout_evidence: list[CandidateEvidence] = Field(default_factory=list)
    neighboring_hierarchy: list[str] = Field(default_factory=list)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    conflicts: list[str] = Field(default_factory=list)
    decision: BookCandidateDecision = BookCandidateDecision.UNRESOLVED
    resolved_structure_key: str | None = Field(default=None, min_length=1)
    findings: list[ValidationDiagnostic] = Field(default_factory=list)

    @field_validator("candidate_key")
    @classmethod
    def candidate_key_is_not_whitespace(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("candidate_key must not be blank")
        return value

    @field_validator("source_node_ids")
    @classmethod
    def candidate_anchors_are_unique(cls, value: list[UUID]) -> list[UUID]:
        if len(value) != len(set(value)):
            raise ValueError("candidate source node IDs must be unique")
        return value

    @field_validator("resolved_structure_key")
    @classmethod
    def resolved_structure_key_is_not_whitespace(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("resolved_structure_key must not be blank")
        return value

    @model_validator(mode="after")
    def resolution_matches_decision(self) -> BookStructuralCandidate:
        materialized_decisions = {
            BookCandidateDecision.ACCEPTED,
            BookCandidateDecision.INFERRED,
        }
        if self.decision in materialized_decisions and self.resolved_structure_key is None:
            raise ValueError("accepted or inferred candidates require a resolved structure key")
        if self.decision not in materialized_decisions and self.resolved_structure_key is not None:
            raise ValueError(
                "rejected or unresolved candidates cannot claim a resolved structure key"
            )
        return self


class BookSourceAliasInput(BookDomainModel):
    """Explicit non-persistent evidence for a direct alias to one canonical occurrence."""

    source_node_id: UUID
    canonical_source_node_id: UUID
    evidence: str = Field(min_length=1)

    @field_validator("evidence")
    @classmethod
    def evidence_is_not_whitespace(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("source aliases require explicit evidence")
        return value

    @model_validator(mode="after")
    def source_and_target_differ(self) -> BookSourceAliasInput:
        if self.source_node_id == self.canonical_source_node_id:
            raise ValueError("a source alias cannot target itself")
        return self


class BookSourceDisposition(BookDomainModel):
    id: UUID = Field(default_factory=uuid4)
    source_node_id: UUID
    disposition: SourceDispositionType
    owning_structure_keys: list[str] = Field(default_factory=list)
    reason: str | None = None
    alias_target_source_node_id: UUID | None = None
    shared_content_evidence: str | None = None
    findings: list[ValidationDiagnostic] = Field(default_factory=list)

    @model_validator(mode="after")
    def disposition_has_required_detail(self) -> BookSourceDisposition:
        if self.disposition == SourceDispositionType.INTENTIONALLY_EXCLUDED and not (
            self.reason and self.reason.strip()
        ):
            raise ValueError("intentionally excluded source nodes require a reason")
        if self.disposition == SourceDispositionType.DUPLICATE_OR_ALIAS:
            if self.alias_target_source_node_id is None:
                raise ValueError("duplicate or alias dispositions require an alias target")
            if self.alias_target_source_node_id == self.source_node_id:
                raise ValueError("an alias cannot target itself")
            if not (self.reason and self.reason.strip()):
                raise ValueError("alias dispositions require explicit evidence")
            if self.owning_structure_keys:
                raise ValueError("alias dispositions cannot own structural content")
        elif self.alias_target_source_node_id is not None:
            raise ValueError("only duplicate or alias dispositions may set an alias target")
        if len(self.owning_structure_keys) != len(set(self.owning_structure_keys)):
            raise ValueError("owning structure keys must be unique")
        if len(self.owning_structure_keys) > 1 and not (
            self.shared_content_evidence and self.shared_content_evidence.strip()
        ):
            raise ValueError("multiple structural owners require explicit shared-content evidence")
        if self.disposition == SourceDispositionType.INCLUDED and not self.owning_structure_keys:
            raise ValueError("included source nodes require at least one structural owner")
        return self


class LearningMappingEvidence(BookDomainModel):
    kind: str = Field(min_length=1)
    reference: str = Field(min_length=1)
    grade: EvidenceGrade = EvidenceGrade.UNKNOWN
    details: dict[str, Any] = Field(default_factory=dict)


class BookLearningUnitMapping(BookDomainModel):
    id: UUID = Field(default_factory=uuid4)
    learning_unit_id: UUID
    structural_node_key: str | None = None
    content_block_key: str | None = None
    method: LearningMappingMethod
    evidence: list[LearningMappingEvidence] = Field(default_factory=list)
    status: LearningMappingStatus
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    candidate_alternatives: list[UUID] = Field(default_factory=list)
    findings: list[ValidationDiagnostic] = Field(default_factory=list)

    @model_validator(mode="after")
    def mapping_has_target_and_order_only_is_inferred(self) -> BookLearningUnitMapping:
        if (self.structural_node_key is None) == (self.content_block_key is None):
            raise ValueError(
                "a learning-unit mapping must target exactly one structure node or content block"
            )
        if (
            self.method == LearningMappingMethod.ORDER_ONLY
            and self.status != LearningMappingStatus.INFERRED
        ):
            raise ValueError("order-only mappings must remain inferred")
        return self

    @property
    def eligible_for_learning_readiness(self) -> bool:
        """Order-only inference is display evidence, never readiness evidence."""
        return (
            self.method != LearningMappingMethod.ORDER_ONLY
            and self.status in {LearningMappingStatus.EXACT, LearningMappingStatus.SUPPORTED}
            and bool(self.evidence)
        )


class BookRevision(BookDomainModel):
    """Immutable semantic assembly result for one canonical source revision."""

    id: UUID = Field(default_factory=uuid4)
    book_id: UUID
    revision_number: int = Field(ge=1)
    revision_fingerprint: str = Field(pattern=r"^[0-9a-fA-F]{64}$")
    manifest: BookRevisionManifest
    validation_report: BookValidationReport
    is_current: bool = False
    root: BookStructureNode
    content_blocks: list[BookContentBlock] = Field(default_factory=list)
    structural_candidates: list[BookStructuralCandidate] = Field(default_factory=list)
    source_dispositions: list[BookSourceDisposition] = Field(default_factory=list)
    learning_unit_mappings: list[BookLearningUnitMapping] = Field(default_factory=list)
    semantic_relationships: list[BookSemanticRelationship] = Field(default_factory=list)

    def canonical_semantic_output(self) -> dict[str, Any]:
        """Return the complete semantic revision, excluding volatile lifecycle values.

        ``manifest.created_at`` and ``validation_report.validated_at`` describe when
        assembly/validation ran, while ``is_current`` is a mutable publication pointer.
        These fields do not alter semantic assembly output. Candidate order is normalized
        by candidate key; content, disposition, mapping, and relationship collections are
        normalized by their stable identities because none defines sequence semantics.
        Explicit hierarchy/reference order remains unchanged. All other fields, including
        provenance, versions, evidence, and endpoint bindings, remain in the comparison.
        """
        payload = self.model_dump(
            mode="json",
            exclude={
                "manifest": {"created_at"},
                "validation_report": {"validated_at"},
                "is_current": True,
            },
        )
        payload["structural_candidates"] = sorted(
            payload["structural_candidates"], key=lambda candidate: candidate["candidate_key"]
        )
        payload["content_blocks"] = sorted(
            payload["content_blocks"], key=lambda block: block["stable_key"]
        )
        payload["source_dispositions"] = sorted(
            payload["source_dispositions"], key=lambda item: item["source_node_id"]
        )
        payload["learning_unit_mappings"] = sorted(
            payload["learning_unit_mappings"], key=lambda mapping: mapping["id"]
        )
        payload["semantic_relationships"] = sorted(
            payload["semantic_relationships"], key=lambda relationship: relationship["id"]
        )
        return payload

    def canonical_semantic_output_digest(self) -> str:
        """Digest the full canonical semantic output for replay equivalence checks."""
        return _canonical_digest(self.canonical_semantic_output())

    @model_validator(mode="after")
    def validate_revision_contract(self) -> BookRevision:
        if self.root.type != BookStructureType.BOOK:
            raise ValueError("a BookRevision root must have type BOOK")
        if self.revision_fingerprint.lower() != self.manifest.revision_fingerprint.lower():
            raise ValueError("revision fingerprint must match the manifest")
        if self.validation_report.id != self.manifest.validation_report_id:
            raise ValueError("validation report ID must match the manifest")
        semantic_digest = semantic_relationship_digest(
            self.semantic_relationships,
            schema_version=self.manifest.semantic_relationship_version,
        )
        binding_digest = semantic_relationship_binding_digest(self.semantic_relationships)
        if (
            semantic_digest != self.manifest.semantic_relationship_digest
            or binding_digest != self.manifest.semantic_relationship_binding_digest
        ):
            raise ValueError("semantic relationship digest does not match revision relationships")
        if self.manifest.semantic_relationship_version == 0 and self.semantic_relationships:
            raise ValueError("legacy relationship version 0 cannot contain semantic relationships")
        if self.manifest.semantic_relationship_version == 1 and any(
            evidence.claim is not None
            for relationship in self.semantic_relationships
            for evidence in relationship.evidence
        ):
            raise ValueError("legacy semantic relationship version 1 cannot contain typed claims")
        if self.manifest.semantic_relationship_version == 2:
            if self.manifest.source_provenance_version != 1:
                raise ValueError("typed semantic relationships require exact source provenance")
            if any(
                evidence.claim is None
                for relationship in self.semantic_relationships
                for evidence in relationship.evidence
            ):
                raise ValueError("semantic relationship version 2 requires typed evidence claims")
        if self.manifest.source_provenance_version == 1 and (
            self.manifest.semantic_relationship_version != 2
        ):
            raise ValueError("exact source provenance requires semantic relationship version 2")
        if self.manifest.source_provenance_version == 1 and any(
            relationship.processing_run_id != self.manifest.processing_run_id
            for relationship in self.semantic_relationships
        ):
            raise ValueError("semantic relationships must use the revision's exact ProcessingRun")

        source_ids = set(self.manifest.canonical_source_node_ids)
        structure_by_key: dict[str, BookStructureNode] = {}
        structure_source_ids: set[UUID] = set()
        entity_ids: list[UUID] = [
            self.id,
            self.validation_report.id,
            *(diagnostic.id for diagnostic in self.validation_report.diagnostics),
        ]

        def visit_structure(node: BookStructureNode) -> None:
            if node.stable_key in structure_by_key:
                raise ValueError(f"duplicate stable key: {node.stable_key}")
            structure_by_key[node.stable_key] = node
            entity_ids.append(node.id)
            if not set(node.source_node_ids).issubset(source_ids):
                raise ValueError("structure node references a source node outside the manifest")
            structure_source_ids.update(node.source_node_ids)
            if node.type == BookStructureType.PART:
                if node.content_references:
                    raise ValueError("PART nodes cannot directly reference content")
                if not node.children:
                    raise ValueError("PART nodes require at least one CHAPTER child")
                if any(child.type != BookStructureType.CHAPTER for child in node.children):
                    raise ValueError("PART nodes may only have CHAPTER children")
            for child in node.children:
                if child.type == BookStructureType.PART and node.type != BookStructureType.BOOK:
                    raise ValueError("PART nodes must be direct children of BOOK")
                visit_structure(child)

        visit_structure(self.root)
        if len(structure_by_key) == 0:
            raise ValueError("a revision must have a structural root")

        content_by_key: dict[str, BookContentBlock] = {}
        content_block_by_source: dict[UUID, str] = {}
        for content in self.content_blocks:
            if content.stable_key in structure_by_key or content.stable_key in content_by_key:
                raise ValueError(f"duplicate stable key: {content.stable_key}")
            content_by_key[content.stable_key] = content
            entity_ids.append(content.id)
            if not set(content.source_node_ids).issubset(source_ids):
                raise ValueError("content references a source node outside the manifest")
            for source_id in content.source_node_ids:
                if source_id in content_block_by_source:
                    raise ValueError(
                        "a source node cannot be materialized by multiple content blocks"
                    )
                content_block_by_source[source_id] = content.stable_key
            if isinstance(content.payload, BookFigureContent):
                if content.payload.asset.source_node_id not in content.source_node_ids:
                    raise ValueError("figure asset source node must be in the content lineage")

        nested_content_graph: dict[str, list[str]] = {}
        for content in self.content_blocks:
            for relationship in content.relationships:
                source_payload = content.payload
                target: BookContentBlock | None = None
                if relationship.relation == BookContentRelationshipType.NESTED:
                    canonical_children = content.metadata.get("canonical_child_node_ids")
                    if isinstance(canonical_children, (list, tuple)) and str(
                        relationship.target_source_node_id
                    ) not in {str(source_id) for source_id in canonical_children}:
                        raise ValueError(
                            "nested relationship contradicts canonical child-node evidence"
                        )
                target_key = relationship.target_content_block_key
                if relationship.status == BookContentRelationshipStatus.RESOLVED:
                    if target_key is None or target_key not in content_by_key:
                        raise ValueError("resolved content relationship targets unknown content")
                    target = content_by_key[target_key]
                    if relationship.target_source_node_id not in source_ids:
                        raise ValueError(
                            "resolved content relationship target is outside the manifest"
                        )
                    if relationship.target_source_node_id not in target.source_node_ids:
                        raise ValueError(
                            "relationship target source must belong to its content block"
                        )

                if relationship.relation == BookContentRelationshipType.CONTINUATION:
                    if (
                        not isinstance(source_payload, ListBlock)
                        or source_payload.continues_from_node_id
                        != relationship.target_source_node_id
                    ):
                        raise ValueError(
                            "continuation relationship must match an explicit ListBlock target"
                        )
                    if target is not None and not isinstance(target.payload, ListBlock):
                        raise ValueError(
                            "continuation relationship targets must be ListBlock content"
                        )
                elif relationship.relation == BookContentRelationshipType.FIGURE_REFERENCE:
                    if not isinstance(source_payload, (Reference, Link)) or (
                        source_payload.target_id != relationship.target_source_node_id
                    ):
                        raise ValueError(
                            "figure-reference relationship must match an explicit Reference/Link target"
                        )
                    if target is not None and (
                        not isinstance(target.payload, BookFigureContent)
                        or target.payload.asset.source_node_id
                        != relationship.target_source_node_id
                    ):
                        raise ValueError(
                            "figure-reference relationships must target Figure content"
                        )
                elif relationship.relation == BookContentRelationshipType.CAPTION:
                    if not isinstance(source_payload, BookFigureContent):
                        raise ValueError(
                            "caption relationships must originate from Figure content"
                        )
                    caption_source_id = source_payload.metadata.get("caption_node_id")
                    if caption_source_id is None or str(caption_source_id) != str(
                        relationship.target_source_node_id
                    ):
                        raise ValueError(
                            "caption relationship must match the Figure caption-node anchor"
                        )
                    if target is not None and not is_book_caption_content(target.payload):
                        raise ValueError(
                            "caption target must use an allowed text-bearing content type"
                        )
                elif relationship.relation == BookContentRelationshipType.NESTED:
                    if target is not None and isinstance(
                        target.metadata.get("canonical_node_metadata"), dict
                    ):
                        child_parent_id = target.metadata["canonical_node_metadata"].get(
                            "parent_id"
                        )
                        if child_parent_id is not None and str(child_parent_id) != str(
                            relationship.source_node_id
                        ):
                            raise ValueError(
                                "nested relationship contradicts canonical parent-node evidence"
                            )
                    if target is not None and target_key is not None:
                        nested_content_graph.setdefault(content.stable_key, []).append(target_key)

        visiting_content_keys: set[str] = set()
        visited_content_keys: set[str] = set()

        def visit_nested_content(content_key: str) -> None:
            if content_key in visiting_content_keys:
                raise ValueError("nested content relationships cannot contain cycles")
            if content_key in visited_content_keys:
                return
            visiting_content_keys.add(content_key)
            for child_key in nested_content_graph.get(content_key, []):
                visit_nested_content(child_key)
            visiting_content_keys.remove(content_key)
            visited_content_keys.add(content_key)

        for content_key in nested_content_graph:
            visit_nested_content(content_key)

        reference_targets: dict[str, list[BookContentReference]] = {}
        reference_ids: set[UUID] = set()

        def visit_references(node: BookStructureNode) -> None:
            for reference in node.content_references:
                if reference.content_block_key not in content_by_key:
                    raise ValueError(
                        f"content reference targets unknown content key: {reference.content_block_key}"
                    )
                if reference.id in reference_ids:
                    raise ValueError("content reference IDs must be unique")
                reference_ids.add(reference.id)
                entity_ids.append(reference.id)
                reference_targets.setdefault(reference.content_block_key, []).append(reference)
            for child in node.children:
                visit_references(child)

        visit_references(self.root)
        for references in reference_targets.values():
            if len(references) > 1 and any(
                not reference.shared_content_evidence
                or not reference.shared_content_evidence.strip()
                for reference in references
            ):
                raise ValueError("shared content references require evidence on every reference")

        disposition_by_source: dict[UUID, BookSourceDisposition] = {}
        for disposition in self.source_dispositions:
            if disposition.source_node_id in disposition_by_source:
                raise ValueError("each source node must have exactly one primary disposition")
            disposition_by_source[disposition.source_node_id] = disposition
            entity_ids.append(disposition.id)
            if disposition.alias_target_source_node_id is not None and (
                disposition.alias_target_source_node_id not in source_ids
            ):
                raise ValueError("alias target must be a canonical source node in the manifest")
            if not set(disposition.owning_structure_keys).issubset(structure_by_key):
                raise ValueError("source disposition references an unknown structure key")
        if set(disposition_by_source) != source_ids:
            missing = source_ids - set(disposition_by_source)
            extra = set(disposition_by_source) - source_ids
            raise ValueError(
                f"source disposition inventory must exactly cover manifest nodes; "
                f"missing={len(missing)}, extra={len(extra)}"
            )

        for disposition in self.source_dispositions:
            if disposition.disposition != SourceDispositionType.DUPLICATE_OR_ALIAS:
                continue
            target_id = disposition.alias_target_source_node_id
            if target_id is None or target_id not in disposition_by_source:
                raise ValueError("alias target must be a canonical source node in the revision")
            target_disposition = disposition_by_source[target_id]
            if target_disposition.disposition not in {
                SourceDispositionType.INCLUDED,
                SourceDispositionType.UNSUPPORTED_PRESERVED,
            }:
                raise ValueError("alias target must be a retained canonical source occurrence")
            if target_disposition.disposition == SourceDispositionType.INCLUDED:
                if not target_disposition.owning_structure_keys:
                    raise ValueError("alias target must have a structural owner")
                if (
                    target_id not in structure_source_ids
                    and target_id not in content_block_by_source
                ):
                    raise ValueError(
                        "alias target must have a materialized canonical representation"
                    )
            else:
                target_block_key = content_block_by_source.get(target_id)
                if target_block_key is None:
                    raise ValueError("unsupported alias target must have preserved content")
                if not isinstance(content_by_key[target_block_key].payload, UnknownBookContent):
                    raise ValueError("unsupported alias target must retain typed unknown content")
            if (
                disposition.source_node_id in structure_source_ids
                or disposition.source_node_id in content_block_by_source
            ):
                raise ValueError("alias source cannot be independently materialized")

        candidate_keys: set[str] = set()
        for candidate in self.structural_candidates:
            if candidate.candidate_key in candidate_keys:
                raise ValueError(f"duplicate candidate key: {candidate.candidate_key}")
            candidate_keys.add(candidate.candidate_key)
            entity_ids.append(candidate.id)
            entity_ids.extend(finding.id for finding in candidate.findings)
            if not set(candidate.source_node_ids).issubset(source_ids):
                raise ValueError(
                    "structural candidate references a source node outside the manifest"
                )
            candidate_evidence = [
                *candidate.numbering_evidence,
                *candidate.toc_evidence,
                *candidate.layout_evidence,
            ]
            if any(
                not set(item.source_node_ids).issubset(source_ids) for item in candidate_evidence
            ):
                raise ValueError(
                    "candidate evidence references a source node outside the manifest"
                )
            if self.manifest.source_provenance_version == 1:
                candidate_source_ids = set(candidate.source_node_ids)
                for evidence in candidate_evidence:
                    evidence_source_ids = set(evidence.source_node_ids)
                    if not evidence_source_ids.issubset(candidate_source_ids):
                        if evidence.kind == "table_of_contents_entry":
                            anchor = evidence.details.get("anchor_node_id")
                            if anchor not in {
                                str(source_id) for source_id in candidate_source_ids
                            }:
                                raise ValueError(
                                    "TOC comparison evidence must identify the candidate's exact heading anchor"
                                )
                        elif evidence.kind in _CANDIDATE_COMPARISON_EVIDENCE_KINDS:
                            declared = evidence.details.get("comparison_source_node_ids")
                            if (
                                evidence.details.get("multi_node_comparison") != evidence.kind
                                or not isinstance(declared, list)
                                or set(declared)
                                != {str(source_id) for source_id in evidence_source_ids}
                                or not candidate_source_ids.issubset(evidence_source_ids)
                            ):
                                raise ValueError(
                                    "multi-node candidate evidence must declare its exact comparison anchors"
                                )
                        else:
                            raise ValueError(
                                "candidate evidence anchors must belong to the exact candidate"
                            )
                    if evidence.kind != "heading_numbering":
                        continue
                    anchor_value = evidence.details.get("anchor_node_id")
                    heading_text = evidence.details.get("heading_text")
                    number = evidence.details.get("number")
                    if (
                        not isinstance(anchor_value, str)
                        or not isinstance(number, str)
                        or not number.strip()
                        or evidence.grade != EvidenceGrade.HIGH
                        or len(evidence_source_ids) != 1
                        or anchor_value != str(next(iter(evidence_source_ids)))
                        or anchor_value
                        not in {str(source_id) for source_id in candidate_source_ids}
                        or heading_text != candidate.heading_text.strip()
                    ):
                        raise ValueError(
                            "heading numbering evidence must identify its exact candidate heading"
                        )
                    anchor_id = UUID(anchor_value)
                    block_key = content_block_by_source.get(anchor_id)
                    heading_block = (
                        content_by_key.get(block_key) if block_key is not None else None
                    )
                    if heading_block is None or not isinstance(heading_block.payload, Heading):
                        raise ValueError(
                            "heading numbering evidence must resolve to its canonical Heading payload"
                        )
                    source_heading_text = heading_block.payload.text.plain_text.strip()
                    source_number = heading_block.payload.number.strip()
                    if not source_number:
                        match = _LEADING_HEADING_NUMBER_RE.match(source_heading_text)
                        source_number = match.group(1) if match is not None else ""
                    if (
                        source_heading_text != candidate.heading_text.strip()
                        or number.strip() != source_number
                        or evidence.details.get("depth") != len(source_number.split("."))
                    ):
                        raise ValueError(
                            "heading numbering evidence disagrees with its canonical source Heading"
                        )
            if (
                candidate.resolved_structure_key is not None
                and candidate.resolved_structure_key not in structure_by_key
            ):
                raise ValueError("candidate resolves to an unknown structural node key")
            if (
                self.manifest.source_provenance_version == 1
                and candidate.decision == BookCandidateDecision.ACCEPTED
                and candidate.resolved_structure_key is not None
                and not set(candidate.source_node_ids).issubset(
                    structure_by_key[candidate.resolved_structure_key].source_node_ids
                )
            ):
                raise ValueError(
                    "accepted candidate source anchors must belong to its resolved structure"
                )

        root_types = {child.type for child in self.root.children}
        if BookStructureType.PART in root_types and BookStructureType.CHAPTER in root_types:
            candidate_by_structure = {
                candidate.resolved_structure_key: candidate
                for candidate in self.structural_candidates
                if candidate.resolved_structure_key is not None
            }
            sibling_relationships: list[tuple[UUID, int]] = []
            for child in self.root.children:
                if child.type not in {BookStructureType.PART, BookStructureType.CHAPTER}:
                    continue
                sibling_candidate = candidate_by_structure.get(child.stable_key)
                if (
                    sibling_candidate is None
                    or sibling_candidate.decision != BookCandidateDecision.ACCEPTED
                    or not sibling_candidate.heading_text.strip()
                ):
                    raise ValueError(
                        "mixed direct BOOK PART/CHAPTER siblings require accepted source evidence"
                    )
                candidate_source_ids = {
                    str(source_id) for source_id in sibling_candidate.source_node_ids
                }
                relationships: set[tuple[UUID, int]] = set()
                for evidence in sibling_candidate.toc_evidence:
                    indent = evidence.details.get("indent_level")
                    anchor_id = evidence.details.get("anchor_node_id")
                    label = evidence.details.get("label")
                    if (
                        not isinstance(indent, int)
                        or anchor_id not in candidate_source_ids
                        or not isinstance(label, str)
                        or not label.strip()
                        or " ".join(label.split()).casefold()
                        != " ".join(sibling_candidate.heading_text.split()).casefold()
                    ):
                        continue
                    relationships.update(
                        (toc_source_id, indent) for toc_source_id in evidence.source_node_ids
                    )
                if len(relationships) != 1:
                    raise ValueError(
                        "mixed direct BOOK PART/CHAPTER siblings require one anchored TOC relationship"
                    )
                sibling_relationships.append(next(iter(relationships)))
            if (
                len({toc_id for toc_id, _ in sibling_relationships}) != 1
                or len({indent for _, indent in sibling_relationships}) != 1
            ):
                raise ValueError(
                    "mixed direct BOOK PART/CHAPTER siblings lack a shared direct-sibling TOC context"
                )

        for disposition in self.source_dispositions:
            entity_ids.extend(finding.id for finding in disposition.findings)

        for mapping in self.learning_unit_mappings:
            entity_ids.append(mapping.id)
            entity_ids.extend(finding.id for finding in mapping.findings)
            if (
                mapping.structural_node_key is not None
                and mapping.structural_node_key not in structure_by_key
            ):
                raise ValueError("learning-unit mapping targets an unknown structure key")
            if (
                mapping.content_block_key is not None
                and mapping.content_block_key not in content_by_key
            ):
                raise ValueError("learning-unit mapping targets an unknown content key")

        relationship_keys: set[str] = set()
        relationship_run_ids = {
            relationship.processing_run_id
            for relationship in self.semantic_relationships
            if relationship.processing_run_id is not None
        }
        if len(relationship_run_ids) > 1:
            raise ValueError("semantic relationships in one revision must share one ProcessingRun")
        if self.manifest.source_provenance_version == 1 and any(
            run_id != self.manifest.processing_run_id for run_id in relationship_run_ids
        ):
            raise ValueError("semantic relationship run must match exact revision source run")
        eligible_unit_ids = set(self.manifest.eligible_learning_unit_ids)
        learning_prerequisites: dict[UUID, set[UUID]] = {}
        concept_prerequisites: dict[UUID, set[UUID]] = {}
        for relationship in self.semantic_relationships:
            entity_ids.append(relationship.id)
            entity_ids.extend(finding.id for finding in relationship.findings)
            relationship_key = semantic_relationship_edge_key(relationship)
            if relationship_key in relationship_keys:
                raise ValueError("duplicate semantic relationship endpoints")
            relationship_keys.add(relationship_key)
            if relationship.book_target is not None:
                known_targets = (
                    structure_by_key
                    if relationship.book_target.kind == BookSemanticTargetKind.STRUCTURE
                    else content_by_key
                )
                if (
                    relationship.book_target.stable_key not in known_targets
                    and relationship.status != BookSemanticRelationshipStatus.UNRESOLVED
                ):
                    raise ValueError("semantic relationship targets an unknown revision-local key")
            endpoint_units = [
                endpoint
                for endpoint in (
                    relationship.learning_unit_id,
                    relationship.prerequisite_learning_unit_id,
                    relationship.dependent_learning_unit_id,
                )
                if endpoint is not None
            ]
            if relationship.status != BookSemanticRelationshipStatus.UNRESOLVED and any(
                endpoint not in eligible_unit_ids for endpoint in endpoint_units
            ):
                raise ValueError(
                    "resolved semantic relationship LearningUnits must be eligible revision identities"
                )
            for evidence in relationship.evidence:
                if not set(evidence.source_node_ids).issubset(source_ids):
                    raise ValueError(
                        "semantic relationship evidence references a foreign source node"
                    )
                claim = evidence.claim
                if self.manifest.semantic_relationship_version != 2 or claim is None:
                    continue
                if isinstance(claim, SupportsObjectiveEvidenceClaim):
                    if relationship.book_target is None:
                        raise ValueError("objective evidence requires its exact Book target")
                    target_key = relationship.book_target.stable_key
                    mapping_matches = []
                    for mapping in self.learning_unit_mappings:
                        mapping_target_key = (
                            mapping.structural_node_key
                            if relationship.book_target.kind == BookSemanticTargetKind.STRUCTURE
                            else mapping.content_block_key
                        )
                        if (
                            mapping.learning_unit_id == claim.learning_unit_id
                            and mapping_target_key == target_key
                        ):
                            mapped_source_ids: set[UUID] = set()
                            for mapping_evidence in mapping.evidence:
                                try:
                                    anchor = UUID(mapping_evidence.reference)
                                except (TypeError, ValueError):
                                    continue
                                if anchor in source_ids:
                                    mapped_source_ids.add(anchor)
                            if mapped_source_ids == set(evidence.source_node_ids):
                                mapping_matches.append(mapping)
                    if len(mapping_matches) != 1:
                        raise ValueError(
                            "objective evidence must match one exact LearningUnit mapping and its source anchors"
                        )
                    mapping_status = mapping_matches[0].status
                    if relationship.status == BookSemanticRelationshipStatus.ACCEPTED and (
                        mapping_status
                        not in {
                            LearningMappingStatus.EXACT,
                            LearningMappingStatus.SUPPORTED,
                        }
                        or not evidence.source_node_ids
                    ):
                        raise ValueError(
                            "accepted objective support requires an exact source-anchored mapping"
                        )
                    if (
                        mapping_status == LearningMappingStatus.INFERRED
                        and relationship.status != BookSemanticRelationshipStatus.INFERRED
                    ):
                        raise ValueError(
                            "inferred mapping evidence cannot support an accepted objective"
                        )
                elif isinstance(claim, CoversConceptEvidenceClaim):
                    if relationship.book_target is None:
                        raise ValueError(
                            "Concept coverage evidence requires its exact Book target"
                        )
                    target_nodes = (
                        structure_by_key[relationship.book_target.stable_key].source_node_ids
                        if relationship.book_target.kind == BookSemanticTargetKind.STRUCTURE
                        and relationship.book_target.stable_key in structure_by_key
                        else content_by_key[relationship.book_target.stable_key].source_node_ids
                        if relationship.book_target.kind == BookSemanticTargetKind.CONTENT
                        and relationship.book_target.stable_key in content_by_key
                        else []
                    )
                    if target_nodes and (
                        not evidence.source_node_ids
                        or not set(evidence.source_node_ids).issubset(set(target_nodes))
                    ):
                        raise ValueError(
                            "Concept coverage evidence anchors must overlap the exact Book target lineage"
                        )
                    if (
                        not target_nodes
                        and relationship.status != BookSemanticRelationshipStatus.UNRESOLVED
                    ):
                        raise ValueError(
                            "resolved Concept coverage requires a revision-local target"
                        )
                elif isinstance(claim, ConceptPrerequisiteEvidenceClaim):
                    if (
                        relationship.status != BookSemanticRelationshipStatus.UNRESOLVED
                        and not evidence.source_node_ids
                    ):
                        raise ValueError(
                            "Concept prerequisite evidence requires exact source-mention anchors"
                        )
            if (
                relationship.type == BookSemanticRelationshipType.LEARNING_UNIT_PREREQUISITE_OF
                and relationship.status != BookSemanticRelationshipStatus.UNRESOLVED
            ):
                assert relationship.prerequisite_learning_unit_id is not None
                assert relationship.dependent_learning_unit_id is not None
                learning_prerequisites.setdefault(
                    relationship.prerequisite_learning_unit_id, set()
                ).add(relationship.dependent_learning_unit_id)
            elif (
                relationship.type == BookSemanticRelationshipType.CONCEPT_PREREQUISITE_OF
                and relationship.status != BookSemanticRelationshipStatus.UNRESOLVED
            ):
                assert relationship.prerequisite_concept is not None
                assert relationship.dependent_concept is not None
                concept_prerequisites.setdefault(
                    relationship.prerequisite_concept.semantic_id, set()
                ).add(relationship.dependent_concept.semantic_id)

        def validate_prerequisite_graph(graph: dict[UUID, set[UUID]]) -> None:
            visiting: set[UUID] = set()
            visited: set[UUID] = set()

            def visit(identifier: UUID) -> None:
                if identifier in visiting:
                    raise ValueError("prerequisite relationships cannot contain cycles")
                if identifier in visited:
                    return
                visiting.add(identifier)
                for dependent in graph.get(identifier, set()):
                    visit(dependent)
                visiting.remove(identifier)
                visited.add(identifier)

            for identifier in graph:
                visit(identifier)

        validate_prerequisite_graph(learning_prerequisites)
        validate_prerequisite_graph(concept_prerequisites)

        if len(entity_ids) != len(set(entity_ids)):
            raise ValueError("revision entity IDs must be unique")
        return self


class Book(BookDomainModel):
    """Stable per-document aggregate root; semantic structure lives in revisions."""

    id: UUID = Field(default_factory=uuid4)
    document_id: UUID
    book_shelf_id: UUID | None = None
    current_revision_id: UUID | None = None
    revisions: list[BookRevision] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def revisions_match_aggregate(self) -> Book:
        revision_ids = [revision.id for revision in self.revisions]
        if len(revision_ids) != len(set(revision_ids)):
            raise ValueError("Book revision IDs must be unique")
        revision_numbers = [revision.revision_number for revision in self.revisions]
        if len(revision_numbers) != len(set(revision_numbers)):
            raise ValueError("Book revision numbers must be unique")
        fingerprints = [revision.revision_fingerprint.lower() for revision in self.revisions]
        if len(fingerprints) != len(set(fingerprints)):
            raise ValueError(
                "equivalent revision fingerprints must not be duplicated within a Book"
            )
        if any(revision.book_id != self.id for revision in self.revisions):
            raise ValueError("each revision must belong to this Book aggregate")
        if any(
            revision.manifest.source_document_id != self.document_id for revision in self.revisions
        ):
            raise ValueError("each revision must reference this Book's source document")
        current_revisions = [revision for revision in self.revisions if revision.is_current]
        if len(current_revisions) > 1:
            raise ValueError("a Book may have at most one current revision")
        if self.current_revision_id is not None and self.current_revision_id not in revision_ids:
            raise ValueError("current_revision_id must reference a revision in this Book")
        marked_current_id = current_revisions[0].id if current_revisions else None
        if marked_current_id != self.current_revision_id:
            raise ValueError("current_revision_id must match the revision is_current marker")
        return self


def _validate_orders(orders: list[int], label: str) -> None:
    if any(order < 0 for order in orders):
        raise ValueError(f"{label} order values must be non-negative")
    if len(orders) != len(set(orders)):
        raise ValueError(f"{label} order values must be unique within their parent")


BookStructureNode.model_rebuild()
BookRevision.model_rebuild()
