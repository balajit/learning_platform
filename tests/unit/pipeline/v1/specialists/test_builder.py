from uuid import uuid4

import pytest

from learning_platform.models.v1.document import (
    CanonicalDocument,
    DocumentElement,
    ElementType,
    PageElementInventory,
    PageElementInventoryItem,
    PageGeometry,
    PageRecord,
    ReadingOrder,
    SourceAddress,
)
from learning_platform.pipeline.v1.specialists.builder import CanonicalDocumentBuilder


def _document():
    address = SourceAddress(
        provider="pymupdf", document_id="doc", page_number=1,
        element_type="page", native_position=(0,), stable_id="page-1",
    )
    return CanonicalDocument(
        document_id="doc", pages=[PageRecord(
            page_number=1, geometry=PageGeometry(width=100, height=100), source_address=address,
        )],
        page_element_inventory=[PageElementInventory(
            page_number=1, elements=[PageElementInventoryItem(
                source_id="span-1", type="text_span", status="pending",
            )],
        )],
        reading_order=ReadingOrder(),
    )


def test_builder_attaches_children_and_validates_complete_graph():
    document = _document()
    builder = CanonicalDocumentBuilder(document)
    parent_id, child_id = uuid4(), uuid4()
    parent = DocumentElement(id=parent_id, type=ElementType.PARAGRAPH)
    builder.add_root(parent)
    child = DocumentElement(
        id=child_id, type=ElementType.TEXT_SEGMENT, parent_id=parent_id,
        payload={"type": "text_segment", "text": "Newton's second law"},
    )
    builder.add_child(parent_id, child)
    validated = builder.validate()
    assert validated.roots == [parent_id]
    assert validated.nodes[0].child_ids == [child_id]
    assert validated.nodes[1].parent_id == parent_id


def test_builder_rejects_duplicate_ids_and_unknown_parents():
    builder = CanonicalDocumentBuilder(_document())
    parent_id = uuid4()
    parent = DocumentElement(id=parent_id, type=ElementType.PARAGRAPH)
    builder.add_root(parent)
    with pytest.raises(ValueError, match="already exists"):
        builder.add_root(parent)
    with pytest.raises(ValueError, match="unknown canonical parent"):
        builder.add_child(uuid4(), DocumentElement(
            id=uuid4(), type=ElementType.TEXT_SEGMENT, parent_id=uuid4(),
            payload={"type": "text_segment", "text": "orphan"},
        ))


def test_builder_consumes_only_an_exactly_inventoried_source():
    builder = CanonicalDocumentBuilder(_document())
    builder.mark_source_consumed(1, "span-1")
    assert builder.document.page_element_inventory[0].elements[0].status == "consumed"
    with pytest.raises(ValueError, match="not uniquely inventoried"):
        builder.mark_source_consumed(1, "unknown-span")
