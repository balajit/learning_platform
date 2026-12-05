"""Generic orchestration. No PyMuPDF/python-docx/HTML library imports here."""
from dataclasses import dataclass
from .contracts import DocumentAdapter
from .evidence import EvidenceBundle
from .model import CanonicalDocument
from .relationships import CanonicalRelationship
from .validation import validate_document


@dataclass
class PipelineResult:
    evidence: EvidenceBundle
    document: CanonicalDocument
    relationships: list[CanonicalRelationship]
    validation_errors: list[str]


class CanonicalizationPipeline:
    def __init__(self, adapters: list[DocumentAdapter]):
        self.adapters = adapters

    def run(self, source: object, *, extraction_id: str,
            config: dict | None = None) -> PipelineResult:
        config = config or {}
        candidates = [a for a in self.adapters if a.supports(source)]
        if len(candidates) != 1:
            raise ValueError(f"expected exactly one adapter; found {len(candidates)}")
        adapter = candidates[0]
        evidence = adapter.capture(source, extraction_id=extraction_id, config=config)
        document, relationships = adapter.interpret(evidence, config=config)
        errors = validate_document(document, relationships)
        return PipelineResult(evidence, document, relationships, errors)
