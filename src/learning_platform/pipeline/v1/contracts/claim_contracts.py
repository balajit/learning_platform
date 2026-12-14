"""Versioned, immutable material-claim contracts for Pipeline V1 P3."""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping
from datetime import datetime
from heapq import heappop, heappush
from typing import Annotated, Literal, TypeAlias
from uuid import UUID

from pydantic import (
    AnyUrl,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictFloat,
    StrictInt,
    StrictStr,
    model_validator,
)

ClaimAssessmentLevel = Literal[
    "ESTABLISHED",
    "STRONGLY_SUPPORTED",
    "TENTATIVE",
    "UNRESOLVED",
    "CONFLICTING",
    "UNASSESSED",
]
ClaimDisposition = Literal[
    "accepted",
    "accepted_with_qualification",
    "alternatives_preserved",
    "abstained",
    "review_required",
    "unavailable",
]
EvidenceClass = Literal[
    "direct_source_observation",
    "structural_native_fact",
    "visual_render",
    "derived_observation",
    "inferred_relationship",
    "external_evidence",
    "human_review",
]
EvidenceSourceKind = Literal[
    "archive_observation", "external_source", "human_adjudication"
]
DependencyRelationship = Literal["supports", "contextualizes", "constrains"]
CorrelationBasis = Literal[
    "same_provider_call",
    "same_text_page",
    "same_layout_analysis",
    "same_render",
    "same_source_observation",
    "same_external_source",
    "shared_derivation",
    "other",
]


class ClaimScalarValue(BaseModel):
    """Immutable scalar value in a typed claim payload."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    kind: Literal["scalar"]
    value: StrictStr | StrictInt | StrictFloat | StrictBool | None

    @model_validator(mode="after")
    def validate_finite_float(self) -> ClaimScalarValue:
        if isinstance(self.value, float) and not math.isfinite(self.value):
            raise ValueError("claim scalar values cannot contain non-finite floats")
        return self


class ClaimSequenceValue(BaseModel):
    """Ordered immutable collection in a typed claim payload."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    kind: Literal["sequence"]
    items: tuple[ClaimValue, ...]


class ClaimField(BaseModel):
    """Named field in an immutable structured claim value."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    name: str = Field(min_length=1)
    value: ClaimValue


class ClaimObjectValue(BaseModel):
    """Keyed immutable object in a typed claim payload."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    kind: Literal["object"]
    fields: tuple[ClaimField, ...]

    @model_validator(mode="after")
    def validate_fields(self) -> ClaimObjectValue:
        names = [item.name for item in self.fields]
        if len(names) != len(set(names)):
            raise ValueError("claim object field names must be unique")
        if names != sorted(names):
            raise ValueError("claim object fields must be in canonical name order")
        return self


ClaimValue: TypeAlias = Annotated[
    ClaimScalarValue | ClaimSequenceValue | ClaimObjectValue,
    Field(discriminator="kind"),
]
ClaimSequenceValue.model_rebuild()
ClaimField.model_rebuild()
ClaimObjectValue.model_rebuild()


def claim_value_from_python(value: object) -> ClaimValue:
    """Convert JSON-compatible Python values into recursively immutable claim values.

    Dictionary keys are sorted so semantically identical objects serialize identically.
    Non-finite floats and non-string object keys are rejected.
    """
    if value is None or isinstance(value, (str, bool, int)):
        return ClaimScalarValue(kind="scalar", value=value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("claim values cannot contain non-finite floats")
        return ClaimScalarValue(kind="scalar", value=value)
    if isinstance(value, Mapping):
        if any(not isinstance(key, str) for key in value):
            raise TypeError("claim object keys must be strings")
        return ClaimObjectValue(
            kind="object",
            fields=tuple(
                ClaimField(name=key, value=claim_value_from_python(value[key]))
                for key in sorted(value)
            ),
        )
    if isinstance(value, (list, tuple)):
        return ClaimSequenceValue(
            kind="sequence",
            items=tuple(claim_value_from_python(item) for item in value),
        )
    raise TypeError(f"unsupported claim value type: {type(value).__name__}")


class ClaimPayload(BaseModel):
    """Typed subject/predicate/object payload; no unvalidated generic dictionaries."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    subject: ClaimValue
    predicate: str = Field(min_length=1)
    object: ClaimValue
    qualifiers: tuple[ClaimField, ...] = ()

    @model_validator(mode="after")
    def validate_qualifiers(self) -> ClaimPayload:
        names = [item.name for item in self.qualifiers]
        if len(names) != len(set(names)):
            raise ValueError("claim payload qualifier names must be unique")
        if names != sorted(names):
            raise ValueError("claim payload qualifiers must be in canonical name order")
        return self


class ClaimScope(BaseModel):
    """Explicit document/page/region/node/relation/source scope for a claim."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    scope_kind: Literal["source", "page", "region", "node", "relation", "document"]
    document_id: str = Field(min_length=1)
    page_number: int | None = Field(default=None, ge=1, strict=True)
    target_id: str | None = None
    source_observation_id: str | None = None

    @model_validator(mode="after")
    def validate_scope_shape(self) -> ClaimScope:
        if self.scope_kind == "source":
            if not self.source_observation_id:
                raise ValueError("source-scoped claims require source_observation_id")
            if self.target_id is not None:
                raise ValueError("source-scoped claims cannot declare target_id")
        elif self.scope_kind == "page":
            if self.page_number is None:
                raise ValueError("page-scoped claims require page_number")
            if self.target_id is not None or self.source_observation_id is not None:
                raise ValueError("page-scoped claims cannot declare target/source IDs")
        elif self.scope_kind in {"region", "node", "relation"}:
            if not self.target_id:
                raise ValueError(f"{self.scope_kind}-scoped claims require target_id")
            if self.source_observation_id is not None:
                raise ValueError("target-scoped claims cannot declare source_observation_id")
        elif self.page_number is not None or self.target_id is not None or self.source_observation_id is not None:
            raise ValueError("document-scoped claims cannot declare page or target IDs")
        return self


class ClaimMethod(BaseModel):
    """Reproducible method identity and recursively immutable configuration."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    method_id: str = Field(min_length=1)
    algorithm: str = Field(min_length=1)
    version: str = Field(min_length=1)
    configuration: ClaimObjectValue
    configuration_sha256: str = Field(min_length=64, max_length=64)

    @model_validator(mode="after")
    def validate_configuration_identity(self) -> ClaimMethod:
        canonical = json.dumps(
            self.configuration.model_dump(mode="json"),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
        expected_digest = hashlib.sha256(canonical).hexdigest()
        if self.configuration_sha256 != expected_digest:
            raise ValueError("claim method configuration digest does not match its configuration")
        return self

    @classmethod
    def from_configuration(
        cls,
        *,
        method_id: str,
        algorithm: str,
        version: str,
        configuration: ClaimObjectValue,
    ) -> ClaimMethod:
        canonical = json.dumps(
            configuration.model_dump(mode="json"),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
        return cls(
            method_id=method_id,
            algorithm=algorithm,
            version=version,
            configuration=configuration,
            configuration_sha256=hashlib.sha256(canonical).hexdigest(),
        )


class ExternalEvidenceSource(BaseModel):
    """Explicit declaration of an external evidence source; no implicit URL fetching."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    external_source_id: str = Field(min_length=1)
    uri: AnyUrl
    title: str = Field(min_length=1)
    publisher: str | None = None
    retrieved_at: datetime | None = None
    content_sha256: str | None = Field(default=None, min_length=64, max_length=64)

    @model_validator(mode="after")
    def validate_content_digest(self) -> ExternalEvidenceSource:
        if self.retrieved_at is not None and self.retrieved_at.utcoffset() is None:
            raise ValueError("external evidence retrieved_at must be timezone-aware")
        if self.content_sha256 is not None and any(
            character not in "0123456789abcdef" for character in self.content_sha256
        ):
            raise ValueError("external evidence content_sha256 must be lowercase hexadecimal")
        return self


class ClaimEvidenceReference(BaseModel):
    """Typed pointer to archive evidence, a declared external source, or a review record."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    reference_id: str = Field(min_length=1)
    source_kind: EvidenceSourceKind
    evidence_class: EvidenceClass
    independence_group_id: str | None = Field(default=None, min_length=1)
    source_observation_id: str | None = Field(default=None, min_length=64, max_length=64)
    external_source_id: str | None = None
    external_locator: str | None = None
    adjudication_id: UUID | None = None

    @model_validator(mode="after")
    def validate_reference_target(self) -> ClaimEvidenceReference:
        target_count = sum(
            value is not None
            for value in (
                self.source_observation_id,
                self.external_source_id,
                self.adjudication_id,
            )
        )
        if target_count != 1:
            raise ValueError("evidence reference must identify exactly one source target")
        if self.source_kind == "archive_observation":
            if not self.source_observation_id:
                raise ValueError("archive evidence requires source_observation_id")
            if any(
                character not in "0123456789abcdef"
                for character in self.source_observation_id
            ):
                raise ValueError("source_observation_id must be lowercase hexadecimal")
            if self.evidence_class in {"external_evidence", "human_review"}:
                raise ValueError("archive evidence has an incompatible evidence_class")
            if self.external_locator is not None:
                raise ValueError("archive evidence cannot declare external_locator")
        elif self.source_kind == "external_source":
            if not self.external_source_id or self.evidence_class != "external_evidence":
                raise ValueError("external evidence requires external_source_id and external_evidence class")
            if self.external_locator is not None and not self.external_locator.strip():
                raise ValueError("external_locator cannot be blank")
        elif self.source_kind == "human_adjudication":
            if self.adjudication_id is None or self.evidence_class != "human_review":
                raise ValueError("human-review evidence requires adjudication_id and human_review class")
            if self.external_locator is not None:
                raise ValueError("human-review evidence cannot declare external_locator")
        return self


class EvidenceCorrelationGroup(BaseModel):
    """Explicitly groups correlated observations so they count as one support source."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    group_id: str = Field(min_length=1)
    basis: CorrelationBasis
    evidence_reference_ids: tuple[str, ...]

    @model_validator(mode="after")
    def validate_members(self) -> EvidenceCorrelationGroup:
        if not self.evidence_reference_ids:
            raise ValueError("evidence correlation groups must contain at least one reference")
        if len(set(self.evidence_reference_ids)) != len(self.evidence_reference_ids):
            raise ValueError("evidence correlation group contains duplicate reference IDs")
        if self.basis == "other" and not self.group_id.startswith("declared:"):
            raise ValueError("other correlation basis requires an explicitly declared group ID")
        return self


class ClaimAlternativeSetSemantics(BaseModel):
    """Meaning of a candidate set, including whether its search space is closed."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    relationship: Literal["exclusive", "non_exclusive"]
    is_exhaustive: bool


class ClaimAlternative(BaseModel):
    """A preserved alternative interpretation and its independent rationale."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    alternative_id: str = Field(min_length=1)
    payload: ClaimPayload
    rationale: str = Field(min_length=1)
    supporting_evidence: tuple[ClaimEvidenceReference, ...] = ()
    counter_evidence: tuple[ClaimEvidenceReference, ...] = ()
    assessment: ClaimAssessmentLevel = "UNASSESSED"

    @model_validator(mode="after")
    def validate_evidence(self) -> ClaimAlternative:
        if not self.rationale.strip():
            raise ValueError("claim alternative rationale cannot be blank")
        if not self.supporting_evidence and not self.counter_evidence:
            raise ValueError("each claim alternative must cite evidence")
        return self


class ClaimAssessment(BaseModel):
    """Qualitative assessment; deliberately contains no uncalibrated numeric confidence."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    level: ClaimAssessmentLevel
    rationale: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_rationale(self) -> ClaimAssessment:
        if not self.rationale.strip():
            raise ValueError("claim assessment rationale cannot be blank")
        return self


class ClaimDependency(BaseModel):
    """Directed dependency from this claim to an upstream claim."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    claim_id: UUID
    relationship: DependencyRelationship


class ClaimDispositionDetail(BaseModel):
    """Reason and next action for abstained or unavailable claim outcomes."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    reason_code: str = Field(min_length=1)
    explanation: str = Field(min_length=1)
    required_evidence: tuple[str, ...] = ()
    next_action: str | None = None

    @model_validator(mode="after")
    def validate_next_action(self) -> ClaimDispositionDetail:
        if not self.reason_code.strip():
            raise ValueError("claim disposition reason_code cannot be blank")
        if not self.explanation.strip():
            raise ValueError("claim disposition explanation cannot be blank")
        if any(not item.strip() for item in self.required_evidence):
            raise ValueError("claim disposition required_evidence entries cannot be blank")
        if self.next_action is not None and not self.next_action.strip():
            raise ValueError("claim disposition next_action cannot be blank")
        return self


class ClaimOutputReference(BaseModel):
    """Canonical output affected by a claim, with complete immediate parent lineage."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    output_id: str = Field(min_length=1)
    parent_lineage: tuple[str, ...]

    @model_validator(mode="after")
    def validate_lineage(self) -> ClaimOutputReference:
        if not self.parent_lineage:
            raise ValueError("claim output references require complete parent lineage")
        if len(set(self.parent_lineage)) != len(self.parent_lineage):
            raise ValueError("claim output parent lineage IDs must be unique")
        if self.output_id in self.parent_lineage:
            raise ValueError("claim output cannot be its own ancestor")
        return self


class MaterialClaim(BaseModel):
    """One material interpretation claim; immutable after construction."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal["1.1"] = "1.1"
    claim_id: UUID
    claim_type: str = Field(min_length=1)
    owner: str = Field(min_length=1)
    scope: ClaimScope
    payload: ClaimPayload
    supporting_evidence: tuple[ClaimEvidenceReference, ...]
    counter_evidence: tuple[ClaimEvidenceReference, ...] = ()
    alternatives: tuple[ClaimAlternative, ...] = ()
    alternative_set: ClaimAlternativeSetSemantics | None = None
    evidence_correlation_groups: tuple[EvidenceCorrelationGroup, ...] = ()
    method: ClaimMethod
    dependencies: tuple[ClaimDependency, ...] = ()
    assessment: ClaimAssessment
    disposition: ClaimDisposition
    disposition_detail: ClaimDispositionDetail | None = None
    canonical_outputs: tuple[ClaimOutputReference, ...] = ()

    @model_validator(mode="after")
    def validate_claim(self) -> MaterialClaim:
        if self.alternatives and self.alternative_set is None:
            raise ValueError("claim alternatives require explicit set semantics")
        if not self.alternatives and self.alternative_set is not None:
            raise ValueError("alternative-set semantics require at least one alternative")
        if self.disposition == "alternatives_preserved" and not self.alternatives:
            raise ValueError("alternatives_preserved claims require at least one alternative")

        if (
            self.assessment.level == "ESTABLISHED"
            and self.disposition == "abstained"
        ):
            raise ValueError("ESTABLISHED claims cannot be abstained")

        if self.disposition in {"accepted", "accepted_with_qualification"}:
            if self.assessment.level in {"UNRESOLVED", "CONFLICTING", "UNASSESSED"}:
                raise ValueError(
                    "claim assessment level cannot be emitted as an accepted assertion"
                )
            if (
                self.disposition == "accepted"
                and self.assessment.level == "TENTATIVE"
            ):
                raise ValueError(
                    "claim assessment level TENTATIVE requires accepted_with_qualification"
                )

        if self.disposition in {"abstained", "unavailable"}:
            if self.disposition_detail is None:
                raise ValueError(
                    f"{self.disposition} claims require an explicit disposition detail"
                )
            if self.disposition == "unavailable" and not self.disposition_detail.next_action:
                raise ValueError("unavailable claims require a next action")
        elif self.disposition_detail is not None:
            raise ValueError(
                "disposition detail is only valid for abstained or unavailable claims"
            )

        if self.disposition not in {"abstained", "unavailable"} and not self.supporting_evidence:
            raise ValueError("asserted material claims require supporting evidence")

        alternative_ids = [item.alternative_id for item in self.alternatives]
        if len(alternative_ids) != len(set(alternative_ids)):
            raise ValueError("claim alternative IDs must be unique")
        dependency_ids = [item.claim_id for item in self.dependencies]
        if len(dependency_ids) != len(set(dependency_ids)):
            raise ValueError("claim dependency IDs must be unique")
        output_ids = [item.output_id for item in self.canonical_outputs]
        if len(output_ids) != len(set(output_ids)):
            raise ValueError("claim canonical output IDs must be unique")

        evidence_references = self.all_evidence_references
        reference_ids = [item.reference_id for item in evidence_references]
        if len(reference_ids) != len(set(reference_ids)):
            raise ValueError("claim evidence reference IDs must be unique")

        groups_by_id = {item.group_id: item for item in self.evidence_correlation_groups}
        if len(groups_by_id) != len(self.evidence_correlation_groups):
            raise ValueError("claim evidence correlation group IDs must be unique")
        expected_reference_ids = set(reference_ids)
        grouped_reference_ids = [
            reference_id
            for group in self.evidence_correlation_groups
            for reference_id in group.evidence_reference_ids
        ]
        if not set(grouped_reference_ids).issubset(expected_reference_ids):
            raise ValueError("correlation groups may reference only claim evidence references")
        if len(grouped_reference_ids) != len(set(grouped_reference_ids)):
            raise ValueError("an evidence reference cannot belong to multiple correlation groups")
        group_for_reference = {
            reference_id: group.group_id
            for group in self.evidence_correlation_groups
            for reference_id in group.evidence_reference_ids
        }
        for evidence_reference in evidence_references:
            if group_for_reference.get(evidence_reference.reference_id) != (
                evidence_reference.independence_group_id
            ):
                raise ValueError("evidence reference independence group differs from its group record")

        groups_by_observation: dict[str, str] = {}
        for evidence_reference in evidence_references:
            observation_id = evidence_reference.source_observation_id
            group_id = evidence_reference.independence_group_id
            if observation_id is None or group_id is None:
                continue
            previous_group = groups_by_observation.setdefault(observation_id, group_id)
            if previous_group != group_id:
                raise ValueError(
                    "references to the same source observation cannot be independent evidence"
                )
        return self

    @property
    def all_evidence_references(self) -> tuple[ClaimEvidenceReference, ...]:
        alternative_references = tuple(
            reference
            for alternative in self.alternatives
            for reference in (*alternative.supporting_evidence, *alternative.counter_evidence)
        )
        return (
            *self.supporting_evidence,
            *self.counter_evidence,
            *alternative_references,
        )

    @property
    def independent_support_group_ids(self) -> tuple[str, ...]:
        """Return explicitly declared support groups; ungrouped evidence is not counted."""
        return tuple(sorted({
            item.independence_group_id
            for item in self.supporting_evidence
            if item.independence_group_id is not None
        }))

    @property
    def independent_support_count(self) -> int:
        return len(self.independent_support_group_ids)


class ClaimAdjudication(BaseModel):
    """Append-only human decision; it never edits the machine-produced claim."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    adjudication_id: UUID
    claim_id: UUID
    version: int = Field(ge=1, strict=True)
    reviewer_id: str = Field(min_length=1)
    disposition: ClaimDisposition
    rationale: str = Field(min_length=1)
    evidence: tuple[ClaimEvidenceReference, ...]
    selected_alternative_id: str | None = None
    disposition_detail: ClaimDispositionDetail | None = None
    recorded_at: datetime
    supersedes_adjudication_id: UUID | None = None

    @model_validator(mode="after")
    def validate_review_evidence(self) -> ClaimAdjudication:
        if not self.rationale.strip():
            raise ValueError("human adjudication rationale cannot be blank")
        if not self.evidence:
            raise ValueError("human adjudication must cite evidence")
        if self.recorded_at.utcoffset() is None:
            raise ValueError("human adjudication recorded_at must be timezone-aware")
        if self.selected_alternative_id is not None and self.disposition not in {
            "accepted", "accepted_with_qualification"
        }:
            raise ValueError(
                "a selected alternative requires an accepted adjudication disposition"
            )
        if self.disposition in {"abstained", "unavailable"}:
            if self.disposition_detail is None:
                raise ValueError(
                    f"{self.disposition} adjudications require disposition detail"
                )
            if self.disposition == "unavailable" and not self.disposition_detail.next_action:
                raise ValueError("unavailable adjudications require a next action")
        elif self.disposition_detail is not None:
            raise ValueError(
                "adjudication disposition detail is only valid for abstained or unavailable outcomes"
            )
        if any(item.source_kind == "human_adjudication" for item in self.evidence):
            raise ValueError("an adjudication cannot cite another human-adjudication record")
        if len({item.reference_id for item in self.evidence}) != len(self.evidence):
            raise ValueError("adjudication evidence reference IDs must be unique")
        return self


class ReviewArtifactReference(BaseModel):
    """Content-addressed crop/render artifact supplied to a bounded human review."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    artifact_id: str = Field(min_length=1)
    sha256: str = Field(min_length=64, max_length=64)
    media_type: Literal["image/png", "image/jpeg", "image/webp", "application/pdf"]
    page_number: int = Field(ge=1, strict=True)

    @model_validator(mode="after")
    def validate_artifact_digest(self) -> ReviewArtifactReference:
        if any(character not in "0123456789abcdef" for character in self.sha256):
            raise ValueError("review artifact sha256 must be lowercase hexadecimal")
        return self


class ClaimReviewPacket(BaseModel):
    """Bounded, immutable review request tied to one claim/evidence-index revision."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    packet_id: UUID
    claim_id: UUID
    claim_set_revision: int = Field(ge=1, strict=True)
    archive_id: str = Field(min_length=64, max_length=64)
    claim_evidence_index_sha256: str = Field(min_length=64, max_length=64)
    evidence_reference_ids: tuple[str, ...] = Field(max_length=100)
    source_observation_ids: tuple[str, ...] = Field(max_length=100)
    external_source_ids: tuple[str, ...] = Field(max_length=20)
    adjudication_ids: tuple[UUID, ...] = Field(max_length=20)
    alternative_ids: tuple[str, ...] = Field(max_length=20)
    crop_render_references: tuple[ReviewArtifactReference, ...] = Field(max_length=20)
    affected_dependent_claim_ids: tuple[UUID, ...] = Field(max_length=100)
    evidence_summary: str = Field(min_length=1, max_length=4000)
    required_decision: Literal[
        "confirm_claim",
        "reject_claim",
        "select_alternative",
        "provide_evidence",
        "resolve_conflict",
    ]
    created_at: datetime

    @model_validator(mode="after")
    def validate_packet(self) -> ClaimReviewPacket:
        if any(
            character not in "0123456789abcdef"
            for digest in (
                self.archive_id,
                self.claim_evidence_index_sha256,
                *self.source_observation_ids,
            )
            for character in digest
        ):
            raise ValueError("review packet archive and observation IDs must be lowercase hexadecimal")
        if len(set(self.evidence_reference_ids)) != len(self.evidence_reference_ids):
            raise ValueError("review packet evidence reference IDs must be unique")
        if len(set(self.source_observation_ids)) != len(self.source_observation_ids):
            raise ValueError("review packet source observation IDs must be unique")
        if len(set(self.external_source_ids)) != len(self.external_source_ids):
            raise ValueError("review packet external source IDs must be unique")
        if len(set(self.adjudication_ids)) != len(self.adjudication_ids):
            raise ValueError("review packet adjudication IDs must be unique")
        if len(set(self.alternative_ids)) != len(self.alternative_ids):
            raise ValueError("review packet alternative IDs must be unique")
        if len(set(self.affected_dependent_claim_ids)) != len(
            self.affected_dependent_claim_ids
        ):
            raise ValueError("review packet dependent claim IDs must be unique")
        if self.claim_id in self.affected_dependent_claim_ids:
            raise ValueError("review packet cannot list its claim as its own dependent")
        if self.created_at.utcoffset() is None:
            raise ValueError("review packet created_at must be timezone-aware")
        return self


class ClaimAssessmentOverride(BaseModel):
    """Derived uncertainty projection; source claims remain immutable."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    claim_id: UUID
    caused_by_claim_id: UUID
    assessment_level: Literal["UNRESOLVED"] = "UNRESOLVED"
    reason: str = Field(min_length=1)


_ASSESSMENT_STRENGTH: dict[str, int] = {
    "TENTATIVE": 1,
    "STRONGLY_SUPPORTED": 2,
    "ESTABLISHED": 3,
}


class ClaimSet(BaseModel):
    """Versioned claim graph, external-source declarations and append-only reviews."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal["1.1"] = "1.1"
    revision: int = Field(default=1, ge=1, strict=True)
    claims: tuple[MaterialClaim, ...]
    external_sources: tuple[ExternalEvidenceSource, ...] = ()
    adjudications: tuple[ClaimAdjudication, ...] = ()

    @model_validator(mode="after")
    def validate_claim_set(self) -> ClaimSet:
        claims_by_id = {item.claim_id: item for item in self.claims}
        if len(claims_by_id) != len(self.claims):
            raise ValueError("claim IDs must be unique within a claim set")
        external_sources_by_id = {
            item.external_source_id: item for item in self.external_sources
        }
        if len(external_sources_by_id) != len(self.external_sources):
            raise ValueError("external evidence source IDs must be unique")

        adjudications_by_id = {
            item.adjudication_id: item for item in self.adjudications
        }
        if len(adjudications_by_id) != len(self.adjudications):
            raise ValueError("adjudication IDs must be unique")

        references_by_id: dict[str, ClaimEvidenceReference] = {}
        for evidence_reference in self.all_evidence_references():
            previous_reference = references_by_id.setdefault(
                evidence_reference.reference_id, evidence_reference
            )
            if previous_reference != evidence_reference:
                raise ValueError(
                    "evidence reference ID is reused for different source identities or classes"
                )

        correlation_basis_by_group: dict[str, CorrelationBasis] = {}
        group_by_evidence_target: dict[tuple[str, str], str] = {}
        for claim in self.claims:
            for group in claim.evidence_correlation_groups:
                previous_basis = correlation_basis_by_group.setdefault(
                    group.group_id, group.basis
                )
                if previous_basis != group.basis:
                    raise ValueError(
                        "one correlation group ID cannot declare conflicting bases"
                    )
            for evidence_reference in claim.all_evidence_references:
                target_id = (
                    evidence_reference.source_observation_id
                    or evidence_reference.external_source_id
                    or (
                        str(evidence_reference.adjudication_id)
                        if evidence_reference.adjudication_id is not None
                        else None
                    )
                )
                if target_id is None:
                    continue
                group_id = evidence_reference.independence_group_id
                if group_id is None:
                    continue
                target_key = (evidence_reference.source_kind, target_id)
                previous_group = group_by_evidence_target.setdefault(
                    target_key, group_id
                )
                if previous_group != group_id:
                    raise ValueError(
                        "the same evidence source cannot be declared independent across claims"
                    )

        for claim in self.claims:
            for dependency in claim.dependencies:
                if dependency.claim_id not in claims_by_id:
                    raise ValueError(f"claim dependency does not resolve: {dependency.claim_id}")
                if dependency.claim_id == claim.claim_id:
                    raise ValueError("claim cannot depend on itself")
            for evidence_reference in claim.all_evidence_references:
                self._validate_evidence_target(
                    evidence_reference, external_sources_by_id, adjudications_by_id
                )
                if evidence_reference.source_kind == "human_adjudication":
                    adjudication_id = evidence_reference.adjudication_id
                    if adjudication_id is None:
                        raise ValueError("human-review evidence requires an adjudication ID")
                    adjudication = adjudications_by_id.get(adjudication_id)
                    if adjudication is None:
                        raise ValueError("human-review evidence does not resolve to an adjudication")
                    if adjudication.claim_id == claim.claim_id:
                        raise ValueError(
                            "a claim cannot cite its own later adjudication as source evidence"
                        )
                    if not any(
                        dependency.claim_id == adjudication.claim_id
                        for dependency in claim.dependencies
                    ):
                        raise ValueError(
                            "human-review evidence requires a dependency on the adjudicated claim"
                        )

        self._validate_dependency_graph(claims_by_id)
        self._validate_dependency_strength(claims_by_id)
        self._validate_adjudication_history(claims_by_id, adjudications_by_id)
        for adjudication in self.adjudications:
            for evidence_reference in adjudication.evidence:
                self._validate_evidence_target(
                    evidence_reference, external_sources_by_id, adjudications_by_id
                )
        return self

    @staticmethod
    def _validate_evidence_target(
        evidence_reference: ClaimEvidenceReference,
        external_sources_by_id: Mapping[str, ExternalEvidenceSource],
        adjudications_by_id: Mapping[UUID, ClaimAdjudication],
    ) -> None:
        if evidence_reference.source_kind == "external_source":
            external_source_id = evidence_reference.external_source_id
            if (
                external_source_id is None
                or external_source_id not in external_sources_by_id
            ):
                raise ValueError(
                    "external evidence reference does not resolve to a declared source"
                )
        elif evidence_reference.source_kind == "human_adjudication":
            adjudication_id = evidence_reference.adjudication_id
            if adjudication_id is None or adjudication_id not in adjudications_by_id:
                raise ValueError("human-review evidence reference does not resolve to an adjudication")

    @staticmethod
    def _validate_dependency_graph(
        claims_by_id: Mapping[UUID, MaterialClaim],
    ) -> None:
        dependents_by_dependency: dict[UUID, list[UUID]] = {}
        remaining_dependencies: dict[UUID, int] = {
            claim_id: 0 for claim_id in claims_by_id
        }
        for claim in claims_by_id.values():
            for dependency in claim.dependencies:
                remaining_dependencies[claim.claim_id] += 1
                dependents_by_dependency.setdefault(
                    dependency.claim_id, []
                ).append(claim.claim_id)

        ready_claims: list[tuple[str, UUID]] = []
        for claim_id, dependency_count in remaining_dependencies.items():
            if dependency_count == 0:
                heappush(ready_claims, (str(claim_id), claim_id))

        visited_count = 0
        while ready_claims:
            _stable_id, resolved_claim_id = heappop(ready_claims)
            visited_count += 1
            for dependent_claim_id in dependents_by_dependency.get(
                resolved_claim_id, ()
            ):
                remaining_dependencies[dependent_claim_id] -= 1
                if remaining_dependencies[dependent_claim_id] == 0:
                    heappush(
                        ready_claims,
                        (str(dependent_claim_id), dependent_claim_id),
                    )

        if visited_count != len(claims_by_id):
            raise ValueError("claim dependency graph must be acyclic")

    @staticmethod
    def _validate_dependency_strength(
        claims_by_id: Mapping[UUID, MaterialClaim],
    ) -> None:
        dependents_by_dependency: dict[UUID, list[UUID]] = {}
        remaining_dependencies = {
            claim_id: len(claim.dependencies)
            for claim_id, claim in claims_by_id.items()
        }
        for claim in claims_by_id.values():
            for dependency in claim.dependencies:
                dependents_by_dependency.setdefault(
                    dependency.claim_id, []
                ).append(claim.claim_id)

        # Resolve the acyclic graph from upstream claims to dependents. Carrying
        # each claim's complete supporting evidence basis prevents an ancestor's
        # evidence from being counted as new corroboration several edges later.
        ready_claims: list[tuple[str, UUID]] = []
        for claim_id, dependency_count in remaining_dependencies.items():
            if dependency_count == 0:
                heappush(ready_claims, (str(claim_id), claim_id))

        supporting_basis_by_claim: dict[UUID, set[str]] = {}
        while ready_claims:
            _stable_id, claim_id = heappop(ready_claims)
            claim = claims_by_id[claim_id]
            own_support_groups = set(claim.independent_support_group_ids)
            supporting_dependencies = [
                dependency
                for dependency in claim.dependencies
                if dependency.relationship == "supports"
            ]
            inherited_groups = {
                group_id
                for dependency in supporting_dependencies
                for group_id in supporting_basis_by_claim[dependency.claim_id]
            }
            independent_groups = own_support_groups - inherited_groups
            claim_strength = _ASSESSMENT_STRENGTH.get(claim.assessment.level)

            if claim_strength is not None:
                for dependency in supporting_dependencies:
                    dependency_claim = claims_by_id[dependency.claim_id]
                    dependency_strength = _ASSESSMENT_STRENGTH.get(
                        dependency_claim.assessment.level
                    )
                    if (
                        dependency_strength is None
                        or claim_strength > dependency_strength
                    ) and not independent_groups:
                        raise ValueError(
                            "claim assessment cannot exceed its supporting dependencies "
                            "without independent supporting evidence"
                        )

            supporting_basis_by_claim[claim_id] = (
                own_support_groups | inherited_groups
            )
            for dependent_claim_id in dependents_by_dependency.get(claim_id, ()):
                remaining_dependencies[dependent_claim_id] -= 1
                if remaining_dependencies[dependent_claim_id] == 0:
                    heappush(
                        ready_claims,
                        (str(dependent_claim_id), dependent_claim_id),
                    )

        if len(supporting_basis_by_claim) != len(claims_by_id):
            raise ValueError("claim dependency graph must be acyclic")

    def _validate_adjudication_history(
        self,
        claims_by_id: Mapping[UUID, MaterialClaim],
        adjudications_by_id: Mapping[UUID, ClaimAdjudication],
    ) -> None:
        by_claim: dict[UUID, list[ClaimAdjudication]] = {}
        for adjudication in self.adjudications:
            claim = claims_by_id.get(adjudication.claim_id)
            if claim is None:
                raise ValueError("adjudication references an unknown claim")
            alternative_ids = {item.alternative_id for item in claim.alternatives}
            if (
                adjudication.selected_alternative_id is not None
                and adjudication.selected_alternative_id not in alternative_ids
            ):
                raise ValueError(
                    "adjudication selects an alternative that does not belong to its claim"
                )
            if (
                adjudication.disposition == "alternatives_preserved"
                and not claim.alternatives
            ):
                raise ValueError(
                    "alternatives_preserved adjudications require declared alternatives"
                )
            by_claim.setdefault(adjudication.claim_id, []).append(adjudication)

        for claim_id, records in by_claim.items():
            ordered_records = sorted(records, key=lambda item: item.version)
            if [item.version for item in ordered_records] != list(
                range(1, len(ordered_records) + 1)
            ):
                raise ValueError("adjudication versions must be contiguous from one")
            previous: ClaimAdjudication | None = None
            for record in ordered_records:
                expected_superseded_id = (
                    None if previous is None else previous.adjudication_id
                )
                if record.supersedes_adjudication_id != expected_superseded_id:
                    raise ValueError("adjudication history must form an explicit version chain")
                if previous is not None and record.recorded_at < previous.recorded_at:
                    raise ValueError("adjudication timestamps must be monotonic per claim")
                previous = record

        referenced_adjudication_ids = {
            evidence_reference.adjudication_id
            for claim in self.claims
            for evidence_reference in claim.all_evidence_references
            if evidence_reference.adjudication_id is not None
        }
        if not referenced_adjudication_ids.issubset(adjudications_by_id):
            raise ValueError("claim refers to a missing adjudication")

    def effective_disposition(self, claim_id: UUID) -> ClaimDisposition:
        """Return the latest human adjudication without mutating the machine claim."""
        claim = next((item for item in self.claims if item.claim_id == claim_id), None)
        if claim is None:
            raise KeyError(f"unknown claim ID: {claim_id}")
        latest = max(
            (
                item for item in self.adjudications
                if item.claim_id == claim_id
            ),
            key=lambda item: item.version,
            default=None,
        )
        if latest is None:
            return claim.disposition
        return latest.disposition

    def effective_selected_alternative_id(self, claim_id: UUID) -> str | None:
        """Return the selected alternative from the latest adjudication, if any."""
        if not any(item.claim_id == claim_id for item in self.claims):
            raise KeyError(f"unknown claim ID: {claim_id}")
        latest = max(
            (item for item in self.adjudications if item.claim_id == claim_id),
            key=lambda item: item.version,
            default=None,
        )
        return None if latest is None else latest.selected_alternative_id

    def propagate_uncertainty(
        self,
        claim_id: UUID,
        *,
        reason: str,
    ) -> tuple[ClaimAssessmentOverride, ...]:
        """Project uncertainty through support and constraint dependencies.

        The returned overrides are derived records. This method never changes the
        immutable claim set. Context-only relationships do not propagate uncertainty.
        """
        if not reason.strip():
            raise ValueError("uncertainty propagation requires a non-blank reason")
        claims_by_id = {item.claim_id: item for item in self.claims}
        if claim_id not in claims_by_id:
            raise KeyError(f"unknown claim ID: {claim_id}")

        dependents_by_dependency: dict[UUID, set[UUID]] = {}
        for claim in self.claims:
            for dependency in claim.dependencies:
                if dependency.relationship in {"supports", "constrains"}:
                    dependents_by_dependency.setdefault(
                        dependency.claim_id, set()
                    ).add(claim.claim_id)

        affected_claim_ids = {claim_id}
        pending = [claim_id]
        while pending:
            current_claim_id = pending.pop()
            for dependent_claim_id in sorted(
                dependents_by_dependency.get(current_claim_id, ()), key=str
            ):
                if dependent_claim_id not in affected_claim_ids:
                    affected_claim_ids.add(dependent_claim_id)
                    pending.append(dependent_claim_id)

        ordered_claim_ids = sorted(affected_claim_ids, key=str)
        return tuple(
            ClaimAssessmentOverride(
                claim_id=affected_claim_id,
                caused_by_claim_id=claim_id,
                reason=reason,
            )
            for affected_claim_id in ordered_claim_ids
        )

    def all_evidence_references(self) -> tuple[ClaimEvidenceReference, ...]:
        """Return evidence references from claims and review records in stable order."""
        claim_references = tuple(
            evidence_reference
            for claim in self.claims
            for evidence_reference in claim.all_evidence_references
        )
        review_references = tuple(
            evidence_reference
            for adjudication in self.adjudications
            for evidence_reference in adjudication.evidence
        )
        combined = (*claim_references, *review_references)
        return tuple(sorted(combined, key=lambda item: item.reference_id))
