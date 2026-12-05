"""Format-neutral evidence contracts. Adapters retain native detail in payloads."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class EvidenceStatus(str, Enum):
    OBSERVED = "observed"
    OBSERVED_ABSENT = "observed_absent"
    UNSUPPORTED = "unsupported"
    UNAVAILABLE = "unavailable"
    FAILED = "failed"


@dataclass(frozen=True)
class SourceLocator:
    document_key: str
    part_key: str
    native_id: str
    page_number: int | None = None
    coordinate_system: str | None = None
    bbox: tuple[float, float, float, float] | None = None

    @property
    def stable_key(self) -> str:
        # Stable identity is adapter-defined, but must be deterministic for a
        # fixed immutable source and extraction configuration.
        return "|".join((
            self.document_key, self.part_key, self.native_id,
            "" if self.page_number is None else str(self.page_number),
        ))


@dataclass(frozen=True)
class SourceEvidence:
    evidence_id: str
    locator: SourceLocator
    evidence_kind: str
    status: EvidenceStatus
    raw_text: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)
    parent_evidence_id: str | None = None


@dataclass(frozen=True)
class Transformation:
    transformation_id: str
    operation: str
    version: str
    input_evidence_ids: tuple[str, ...]
    output_node_ids: tuple[str, ...]
    parameters_digest: str
    confidence: float | None = None
    diagnostics: tuple[str, ...] = ()


@dataclass
class EvidenceBundle:
    source_format: str
    document_key: str
    extraction_id: str
    evidence: list[SourceEvidence] = field(default_factory=list)
    expected_facets: dict[str, EvidenceStatus] = field(default_factory=dict)
    effective_config: dict[str, Any] = field(default_factory=dict)
    adapter_diagnostics: list[str] = field(default_factory=list)

    def evidence_index(self) -> dict[str, SourceEvidence]:
        result: dict[str, SourceEvidence] = {}
        for item in self.evidence:
            if item.evidence_id in result:
                raise ValueError(f"duplicate evidence id: {item.evidence_id}")
            result[item.evidence_id] = item
        return result
