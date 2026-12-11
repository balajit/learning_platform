"""Factory and sealing boundary for independent CanonicalDocument A/B instances."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from uuid import uuid4

from learning_platform.models.v1.document import CanonicalDocument
from learning_platform.pipeline.v1.mapper.pdfmapperpmp_to_cd_mapper import (
    BaselineMappingReport,
    BaselineMappingResult,
    CaptureObservationDocument,
    PdfMapperPmpToCdMapper,
)


@dataclass(frozen=True, slots=True)
class SealedCanonicalDocument:
    """Immutable serialized canonical snapshot; callers receive defensive copies."""

    artifact_id: str
    canonical_json: str
    sha256: str
    mapping_report_json: str
    mapping_report_sha256: str

    def load_document(self) -> CanonicalDocument:
        """Return a fresh model graph; mutations cannot alter the sealed snapshot."""
        return CanonicalDocument.model_validate_json(self.canonical_json)

    def load_mapping_report(self) -> BaselineMappingReport:
        return BaselineMappingReport.model_validate_json(self.mapping_report_json)

    def verify(self) -> bool:
        return (
            hashlib.sha256(self.canonical_json.encode("utf-8")).hexdigest() == self.sha256
            and hashlib.sha256(self.mapping_report_json.encode("utf-8")).hexdigest()
            == self.mapping_report_sha256
        )


class CanonicalDocumentMould:
    """Invoke one mapper contract independently for sealed A and working B."""

    def __init__(self, mapper: PdfMapperPmpToCdMapper | None = None) -> None:
        self._mapper = mapper or PdfMapperPmpToCdMapper()

    def create_sealed_baseline(self, capture: CaptureObservationDocument) -> SealedCanonicalDocument:
        """Create A, validate it, serialize it canonically, and seal the snapshot."""
        result = self._mapper.map_document(capture)
        canonical_json = json.dumps(
            result.document.model_dump(mode="json"),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        report_json = json.dumps(
            result.mapping_report.model_dump(mode="json"),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        return SealedCanonicalDocument(
            artifact_id=str(uuid4()),
            canonical_json=canonical_json,
            sha256=hashlib.sha256(canonical_json.encode("utf-8")).hexdigest(),
            mapping_report_json=report_json,
            mapping_report_sha256=hashlib.sha256(report_json.encode("utf-8")).hexdigest(),
        )

    def create_pipeline_document(
        self, capture: CaptureObservationDocument
    ) -> BaselineMappingResult:
        """Independently create B from the same capture input; B is not copied from A."""
        return self._mapper.map_document(capture)
