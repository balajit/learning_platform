from abc import ABC, abstractmethod
from ..core.evidence import EvidenceBundle
from ..core.model import CanonicalDocument
from ..core.relationships import CanonicalRelationship


class BaseAdapter(ABC):
    format_name: str

    @abstractmethod
    def supports(self, source: object) -> bool: ...

    @abstractmethod
    def capture(self, source: object, *, extraction_id: str,
                config: dict) -> EvidenceBundle: ...

    @abstractmethod
    def interpret(self, evidence: EvidenceBundle, *, config: dict
                  ) -> tuple[CanonicalDocument, list[CanonicalRelationship]]: ...
