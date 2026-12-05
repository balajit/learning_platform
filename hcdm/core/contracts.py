"""Protocols shared by every format adapter."""
from __future__ import annotations

from typing import Protocol
from .evidence import EvidenceBundle
from .model import CanonicalDocument
from .relationships import CanonicalRelationship


class DocumentAdapter(Protocol):
    format_name: str

    def supports(self, source: object) -> bool: ...
    def capture(self, source: object, *, extraction_id: str,
                config: dict) -> EvidenceBundle: ...
    def interpret(self, evidence: EvidenceBundle, *, config: dict
                  ) -> tuple[CanonicalDocument, list[CanonicalRelationship]]: ...
