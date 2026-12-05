"""Relationships that must not be encoded as containment."""
from dataclasses import dataclass
from enum import Enum


class RelationshipKind(str, Enum):
    CAPTION_OF = "caption_of"
    REFERENCES = "references"
    FOOTNOTE_FOR = "footnote_for"
    CONTINUES = "continues"
    READING_ORDER = "reading_order"
    ANNOTATES = "annotates"
    DERIVED_FROM = "derived_from"
    ALIGNS_WITH = "aligns_with"


@dataclass(frozen=True)
class CanonicalRelationship:
    source_node_id: str
    target_node_id: str
    kind: RelationshipKind
    evidence_ids: tuple[str, ...] = ()
    confidence: float | None = None
    attributes: dict | None = None
