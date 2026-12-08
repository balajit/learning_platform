from uuid import uuid4

import pytest
from pydantic import ValidationError

from learning_platform.models.v1.document import (
    CanonicalDocument,
    DocumentElement,
    ElementType,
    EquationPayload,
    ExtractionBinding,
    ListPayload,
    ReadingOrder,
    TableCellPayload,
    TextSegmentPayload,
)


def _element(
    element_type: ElementType,
    *,
    parent_id=None,
    children=None,
    payload=None,
) -> DocumentElement:
    return DocumentElement(
        id=uuid4(),
        type=element_type,
        parent_id=parent_id,
        child_ids=children or [],
        payload=payload,
    )


def _document(elements: list[DocumentElement], roots: list[DocumentElement]) -> CanonicalDocument:
    root_ids = [element.id for element in roots]
    return CanonicalDocument(
        document_id="test-document",
        roots=root_ids,
        nodes=elements,
        reading_order=ReadingOrder(root_ids=root_ids),
    )


def test_table_cell_can_own_heterogeneous_block_content() -> None:
    table = _element(ElementType.TABLE)
    row = _element(ElementType.TABLE_ROW, parent_id=table.id)
    cell = _element(
        ElementType.TABLE_CELL,
        parent_id=row.id,
        payload=TableCellPayload(row_span=2, column_span=1),
    )
    paragraph = _element(ElementType.PARAGRAPH, parent_id=cell.id)
    text = _element(
        ElementType.TEXT_SEGMENT,
        parent_id=paragraph.id,
        payload=TextSegmentPayload(text="Area = "),
    )
    equation = _element(
        ElementType.EQUATION,
        parent_id=paragraph.id,
        payload=EquationPayload(latex="\\pi r^2", display=False),
    )
    listing = _element(
        ElementType.LIST,
        parent_id=cell.id,
        payload=ListPayload(style="bullet"),
    )
    item = _element(ElementType.LIST_ITEM, parent_id=listing.id)
    item_paragraph = _element(ElementType.PARAGRAPH, parent_id=item.id)
    item_text = _element(
        ElementType.TEXT_SEGMENT,
        parent_id=item_paragraph.id,
        payload=TextSegmentPayload(text="Additional explanation"),
    )

    table.child_ids = [row.id]
    row.child_ids = [cell.id]
    cell.child_ids = [paragraph.id, listing.id]
    paragraph.child_ids = [text.id, equation.id]
    listing.child_ids = [item.id]
    item.child_ids = [item_paragraph.id]
    item_paragraph.child_ids = [item_text.id]

    document = _document(
        [
            table, row, cell, paragraph, text, equation, listing, item,
            item_paragraph, item_text,
        ],
        [table],
    )

    assert document.nodes[2].type is ElementType.TABLE_CELL
    assert document.nodes[2].child_ids == [paragraph.id, listing.id]


def test_paragraph_accepts_inline_text_equation_and_link_label() -> None:
    paragraph = _element(ElementType.PARAGRAPH)
    text = _element(
        ElementType.TEXT_SEGMENT,
        parent_id=paragraph.id,
        payload=TextSegmentPayload(text="Read "),
    )
    link = _element(
        ElementType.LINK,
        parent_id=paragraph.id,
        children=[],
        payload={"type": "link", "target": "https://example.test"},
    )
    label = _element(
        ElementType.TEXT_SEGMENT,
        parent_id=link.id,
        payload=TextSegmentPayload(text="the reference"),
    )
    equation = _element(
        ElementType.EQUATION,
        parent_id=paragraph.id,
        payload=EquationPayload(latex="x^2", display=False),
    )
    paragraph.child_ids = [text.id, link.id, equation.id]
    link.child_ids = [label.id]

    document = _document([paragraph, text, link, label, equation], [paragraph])

    assert document.reading_order.root_ids == [paragraph.id]


def test_rejects_semantically_invalid_parent_child_relationship() -> None:
    table = _element(ElementType.TABLE)
    paragraph = _element(ElementType.PARAGRAPH, parent_id=table.id)
    table.child_ids = [paragraph.id]

    with pytest.raises(ValidationError, match="cannot contain"):
        _document([table, paragraph], [table])


def test_rejects_payload_discriminator_that_does_not_match_element_type() -> None:
    with pytest.raises(ValidationError, match="does not match payload type"):
        _element(
            ElementType.PARAGRAPH,
            payload=TextSegmentPayload(text="not a paragraph payload"),
        )


def test_rejects_inline_element_as_document_root() -> None:
    text = _element(
        ElementType.TEXT_SEGMENT,
        payload=TextSegmentPayload(text="orphan inline text"),
    )

    with pytest.raises(ValidationError, match="cannot be a document root"):
        _document([text], [text])


def test_rejects_non_positive_table_cell_spans() -> None:
    with pytest.raises(ValidationError):
        TableCellPayload(row_span=0)



def test_serialization_round_trip_preserves_element_types_and_extraction_binding() -> None:
    paragraph = _element(
        ElementType.PARAGRAPH,
        payload=None,
    )
    text = _element(
        ElementType.TEXT_SEGMENT,
        parent_id=paragraph.id,
        payload=TextSegmentPayload(text="Canonical text"),
    )
    paragraph.child_ids = [text.id]
    document = _document([paragraph, text], [paragraph])
    document.metadata.extraction = ExtractionBinding(
        manifest_id="manifest-1",
        archive_id="archive-1",
        source_sha256="abc123",
        page_count=1,
    )

    restored = CanonicalDocument.model_validate_json(document.model_dump_json())

    assert restored.nodes[0].type is ElementType.PARAGRAPH
    assert restored.nodes[1].payload == TextSegmentPayload(text="Canonical text")
    assert restored.metadata.extraction is not None
    assert restored.metadata.extraction.archive_id == "archive-1"



def test_rejects_display_equation_inside_paragraph() -> None:
    paragraph = _element(ElementType.PARAGRAPH)
    equation = _element(
        ElementType.EQUATION,
        parent_id=paragraph.id,
        payload=EquationPayload(latex="x^2", display=True),
    )
    paragraph.child_ids = [equation.id]

    with pytest.raises(ValidationError, match="display equations cannot be inline"):
        _document([paragraph, equation], [paragraph])
