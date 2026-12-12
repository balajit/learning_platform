"""Typed, immutable contracts shared by Pipeline V1 specialists."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

SpecialistStatus = Literal[
    "completed", "partial", "not_applicable", "unavailable", "unsupported",
    "not_implemented", "failed",
]


class SpecialistProposal(BaseModel):
    """Explainable scheduling proposal; never a semantic classification."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    specialist_id: str = Field(min_length=1)
    page_number: int = Field(ge=1)
    status: Literal[
        "applicable", "not_applicable", "ambiguous", "unavailable",
        "unsupported", "not_implemented",
    ]
    evidence_source_ids: tuple[str, ...] = ()
    reasons: tuple[str, ...] = ()

    @model_validator(mode="after")
    def require_evidence_for_applicability(self) -> SpecialistProposal:
        if self.status == "applicable" and not self.evidence_source_ids:
            raise ValueError("an applicable specialist proposal requires source evidence")
        if self.status == "applicable" and not self.reasons:
            raise ValueError("an applicable specialist proposal requires an explanation")
        return self


class SpecialistFinding(BaseModel):
    """Auditable specialist observation or qualification limitation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    code: str = Field(min_length=1)
    severity: Literal["info", "warning", "error"]
    message: str = Field(min_length=1)
    source_ids: tuple[str, ...] = ()


class SourceDisposition(BaseModel):
    """One family-specific disposition for one declared terminal source unit."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    source_id: str = Field(min_length=1)
    source_kind: str = Field(min_length=1)
    disposition: Literal[
        "represented", "excluded_empty", "unresolved", "unsupported", "failed",
    ]
    canonical_target_ids: tuple[str, ...] = ()
    reason: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_targets(self) -> SourceDisposition:
        if self.disposition == "represented" and not self.canonical_target_ids:
            raise ValueError("represented source units require canonical targets")
        if self.disposition == "excluded_empty" and self.canonical_target_ids:
            raise ValueError("empty source units cannot have canonical targets")
        if len(set(self.canonical_target_ids)) != len(self.canonical_target_ids):
            raise ValueError("source disposition contains duplicate canonical targets")
        return self


class TransformationRecord(BaseModel):
    """Deterministic source-to-derived lineage for a specialist operation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    transformation_id: str = Field(min_length=1)
    operation: str = Field(min_length=1)
    rule_version: str = Field(min_length=1)
    input_source_ids: tuple[str, ...]
    output_element_ids: tuple[str, ...]
    evidence: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_lineage(self) -> TransformationRecord:
        if not self.input_source_ids or not self.output_element_ids:
            raise ValueError("transformations require source inputs and canonical outputs")
        if len(set(self.input_source_ids)) != len(self.input_source_ids):
            raise ValueError("transformation input source IDs must be unique")
        if len(set(self.output_element_ids)) != len(self.output_element_ids):
            raise ValueError("transformation output IDs must be unique")
        return self


class PageSpecialistResult(BaseModel):
    """Immutable page-scoped result; it is not another CanonicalDocument."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    specialist_id: str = Field(min_length=1)
    specialist_version: str = Field(min_length=1)
    page_number: int = Field(ge=1)
    status: SpecialistStatus
    source_dispositions: tuple[SourceDisposition, ...] = ()
    transformations: tuple[TransformationRecord, ...] = ()
    findings: tuple[SpecialistFinding, ...] = ()
    output_element_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_unique_accounting(self) -> PageSpecialistResult:
        source_ids = [item.source_id for item in self.source_dispositions]
        if len(source_ids) != len(set(source_ids)):
            raise ValueError("a page result must contain exactly one disposition per source unit")
        if len(set(self.output_element_ids)) != len(self.output_element_ids):
            raise ValueError("page result contains duplicate output element IDs")
        return self
