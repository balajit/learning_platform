"""Generic orchestration; no format-library imports."""
from dataclasses import dataclass
from .contracts import DocumentAdapter
from .evidence import EvidenceBundle
from .model import CanonicalDocument
from .relationships import CanonicalRelationship
from .validation import validate_document
@dataclass
class PipelineResult:
    evidence:EvidenceBundle; document:CanonicalDocument
    relationships:list[CanonicalRelationship]; validation_errors:list[str]
class CanonicalizationPipeline:
    def __init__(self,adapters:list[DocumentAdapter]): self.adapters=adapters
    def run(self,source:object,*,extraction_id:str,config:dict|None=None)->PipelineResult:
        effective=config or {}; candidates=[a for a in self.adapters if a.supports(source)]
        if len(candidates)!=1: raise ValueError(f"expected exactly one adapter; found {len(candidates)}")
        adapter=candidates[0]; evidence=adapter.capture(source,extraction_id=extraction_id,config=effective)
        document,relationships=adapter.interpret(evidence,config=effective)
        return PipelineResult(evidence,document,relationships,validate_document(document,relationships))
