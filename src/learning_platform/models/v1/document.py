"""Versioned, format-neutral CanonicalDocument contract.

The v1 envelope owns ordered roots and a flat node inventory. Provider-native
objects are represented by typed source observations, never provider objects.
Existing content payloads are reused to avoid a parallel content vocabulary.
"""
from __future__ import annotations

from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from learning_platform.models.document import (
    ContentBlock,
    DocumentMetadata as ExistingDocumentMetadata,
)


class SourceAddress(BaseModel):
    """Stable address of a native source observation."""

    model_config = ConfigDict(frozen=True)

    provider: str
    document_id: str
    page_number: int | None = None
    element_type: str
    native_position: tuple[int, ...] = ()
    stable_id: str


class PageGeometry(BaseModel):
    """Page dimensions and coordinate-space declaration."""

    width: float
    height: float
    rotation: int = 0
    coordinate_space: str = "mupdf-top-left-y-down"
    media_box: tuple[float, float, float, float] | None = None
    crop_box: tuple[float, float, float, float] | None = None


class SpatialBounds(BaseModel):
    """A bounding box in the declared page coordinate space."""

    x0: float
    y0: float
    x1: float
    y1: float
    coordinate_space: str = "mupdf-top-left-y-down"


class DocumentNodeV1(BaseModel):
    """One canonical content node; containment is expressed by node IDs."""

    id: UUID
    parent_id: UUID | None = None
    child_ids: list[UUID] = Field(default_factory=list)
    content: ContentBlock
    page_number: int | None = None
    sequence: int = 0
    bounds: SpatialBounds | None = None
    source_addresses: list[SourceAddress] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class PageRecord(BaseModel):
    page_number: int
    geometry: PageGeometry
    source_address: SourceAddress


class NativeObjectRecord(BaseModel):
    """Typed inventory record for source facets not emitted as content nodes."""

    kind: str
    page_number: int | None = None
    source_address: SourceAddress
    bounds: SpatialBounds | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    disposition: str = "retained_as_source_observation"


class OrderSequence(BaseModel):
    """An ordered sequence with explicit scope and evidence origin.

    Source/extraction order is not interchangeable with reconstructed reading
    order. Multiple page/region sequences may coexist without forcing a total
    document traversal.
    """

    sequence_id: str
    scope: str
    page_number: int | None = None
    region_id: str | None = None
    node_ids: list[UUID] = Field(default_factory=list)
    origin: str
    status: str = "source_order"
    evidence: dict[str, Any] = Field(default_factory=dict)


class ReadingOrder(BaseModel):
    """Separate source-order sequences from any established reading order."""

    root_ids: list[UUID] = Field(default_factory=list)
    # Populated only when a document-wide reading order has been established.
    node_ids: list[UUID] = Field(default_factory=list)
    sequences: list[OrderSequence] = Field(default_factory=list)
    status: str = "not_established"


class CanonicalDocumentV1(BaseModel):
    """Format-neutral canonical document envelope (schema v1)."""

    schema_version: str = "1.0"
    document_id: str
    source: str = ""
    metadata: ExistingDocumentMetadata = Field(default_factory=ExistingDocumentMetadata)
    pages: list[PageRecord] = Field(default_factory=list)
    roots: list[UUID] = Field(default_factory=list)
    nodes: list[DocumentNodeV1] = Field(default_factory=list)
    reading_order: ReadingOrder = Field(default_factory=ReadingOrder)
    native_objects: list[NativeObjectRecord] = Field(default_factory=list)
    diagnostics: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_node_graph(self) -> "CanonicalDocumentV1":
        by_id = {node.id: node for node in self.nodes}
        if len(by_id) != len(self.nodes):
            raise ValueError("Canonical node IDs must be unique")
        expected_roots = [node.id for node in self.nodes if node.parent_id is None]
        if set(self.roots) != set(expected_roots) or len(self.roots) != len(expected_roots):
            raise ValueError("roots must contain every and only parentless node exactly once")
        for node in self.nodes:
            for child_id in node.child_ids:
                child = by_id.get(child_id)
                if child is None:
                    raise ValueError(f"node {node.id} references missing child {child_id}")
                if child.parent_id != node.id:
                    raise ValueError(f"parent/child mismatch for node {child_id}")
            if node.parent_id is not None:
                parent = by_id.get(node.parent_id)
                if parent is None or node.id not in parent.child_ids:
                    raise ValueError(f"missing or inconsistent parent for node {node.id}")
        visited: set[UUID] = set()
        active: set[UUID] = set()

        def visit(node_id: UUID) -> None:
            if node_id in active:
                raise ValueError("Canonical node hierarchy contains a cycle")
            if node_id in visited:
                raise ValueError("Canonical node is reachable more than once")
            active.add(node_id)
            node = by_id[node_id]
            for child_id in node.child_ids:
                visit(child_id)
            active.remove(node_id)
            visited.add(node_id)

        for root_id in self.roots:
            visit(root_id)
        if len(visited) != len(self.nodes):
            raise ValueError("Every canonical node must be reachable from exactly one root")
        if self.reading_order.root_ids != self.roots:
            raise ValueError("reading_order.root_ids must preserve the canonical root sequence")
        if len(set(self.reading_order.node_ids)) != len(self.reading_order.node_ids):
            raise ValueError("A reading-order sequence cannot contain duplicate node IDs")
        sequence_ids = [sequence.sequence_id for sequence in self.reading_order.sequences]
        if len(set(sequence_ids)) != len(sequence_ids):
            raise ValueError("Order sequence IDs must be unique")
        for node_id in self.reading_order.node_ids:
            if node_id not in by_id:
                raise ValueError(f"reading order references missing node {node_id}")
        for sequence in self.reading_order.sequences:
            if len(set(sequence.node_ids)) != len(sequence.node_ids):
                raise ValueError(f"order sequence {sequence.sequence_id} contains duplicate node IDs")
            for node_id in sequence.node_ids:
                if node_id not in by_id:
                    raise ValueError(
                        f"order sequence {sequence.sequence_id} references missing node {node_id}"
                    )
        return self


# Stable public aliases within the v1 namespace.
CanonicalDocument = CanonicalDocumentV1
DocumentNode = DocumentNodeV1
