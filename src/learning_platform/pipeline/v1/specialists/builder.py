"""Minimal mutation-only builder for the single CanonicalDocument B."""
from __future__ import annotations

from uuid import UUID

from learning_platform.models.v1.document import (
    CanonicalDocument,
    DocumentElement,
    FootnoteAssociation,
)


class CanonicalDocumentBuilder:
    """Perform explicit graph mutations without making semantic decisions."""

    def __init__(self, document: CanonicalDocument) -> None:
        self.document = document
        self._nodes = {item.id: item for item in document.nodes}
        if len(self._nodes) != len(document.nodes):
            raise ValueError("working CanonicalDocument contains duplicate element IDs")

    def add_root(self, element: DocumentElement) -> None:
        if element.parent_id is not None:
            raise ValueError("a root element cannot declare a parent")
        self._add(element)
        self.document.roots.append(element.id)
        self.document.reading_order.root_ids.append(element.id)

    def add_child(self, parent_id: UUID, element: DocumentElement) -> None:
        parent = self._nodes.get(parent_id)
        if parent is None:
            raise ValueError(f"unknown canonical parent: {parent_id}")
        if element.parent_id != parent_id:
            raise ValueError("child parent_id must match the requested parent")
        self._add(element)
        parent.child_ids.append(element.id)

    def add_footnote_association(self, association: FootnoteAssociation) -> None:
        """Add one explicit typed relation without changing source-node ownership."""
        if any(
            item.association_id == association.association_id
            for item in self.document.footnote_associations
        ):
            raise ValueError(
                f"footnote association already exists: {association.association_id}"
            )
        self.document.footnote_associations.append(association)

    def _add(self, element: DocumentElement) -> None:
        if element.id in self._nodes:
            raise ValueError(f"canonical element ID already exists: {element.id}")
        self._nodes[element.id] = element
        self.document.nodes.append(element)

    def mark_source_consumed(self, page_number: int, source_id: str) -> None:
        pages = [
            item for item in self.document.page_element_inventory
            if item.page_number == page_number
        ]
        if len(pages) != 1:
            raise ValueError(
                f"working document has no unique inventory for page {page_number}"
            )
        matches = [item for item in pages[0].elements if item.source_id == source_id]
        if len(matches) != 1:
            raise ValueError(
                f"source {source_id} is not uniquely inventoried on page {page_number}"
            )
        matches[0].status = "consumed"

    def validate(self) -> CanonicalDocument:
        """Re-validate the complete graph and return an independent validated model."""
        validated = CanonicalDocument.model_validate(
            self.document.model_dump(mode="python")
        )
        self.document = validated
        self._nodes = {item.id: item for item in validated.nodes}
        return validated
