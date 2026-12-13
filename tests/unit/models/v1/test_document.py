from uuid import uuid4

import pytest
from pydantic import ValidationError

from learning_platform.models.v1.document import (
    AnnotationPayload,
    CanonicalDocument,
    DocumentElement,
    ElementType,
    EquationPayload,
    ExtractionBinding,
    FootnoteAssociation,
    GraphicPayload,
    ImagePayload,
    ListPayload,
    PageElementInventoryItem,
    ReadingOrder,
    TableCellPayload,
    TableOfContentsPayload,
    TextSegmentPayload,
    TocEntryPayload,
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


def test_page_element_inventory_items_default_to_pending() -> None:
    item = PageElementInventoryItem(
        source_id="pymupdf:doc-123:1:text_span:0.0.0",
        type="text_span",
    )

    assert item.status == "pending"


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



def test_table_cell_can_own_a_typed_annotation_child() -> None:
    table = _element(ElementType.TABLE)
    row = _element(ElementType.TABLE_ROW, parent_id=table.id)
    cell = _element(ElementType.TABLE_CELL, parent_id=row.id)
    annotation = _element(
        ElementType.ANNOTATION,
        parent_id=cell.id,
        payload=AnnotationPayload(
            annotation_kind="Text",
            content="Teacher note",
            title="Instructor",
            subject="Feedback",
            flags=4,
        ),
    )
    table.child_ids = [row.id]
    row.child_ids = [cell.id]
    cell.child_ids = [annotation.id]

    document = _document([table, row, cell, annotation], [table])

    assert document.schema_version == "1.2"
    assert document.nodes[3].payload.content == "Teacher note"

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



def test_figure_can_group_raster_vector_and_caption_elements() -> None:
    figure = _element(ElementType.FIGURE)
    image = _element(
        ElementType.IMAGE,
        parent_id=figure.id,
        payload=ImagePayload(resource_id="image-1", alt_text="A plotted curve"),
    )
    graphic = _element(
        ElementType.GRAPHIC,
        parent_id=figure.id,
        payload=GraphicPayload(graphic_kind="vector", resource_id="vector-1"),
    )
    caption = _element(ElementType.CAPTION, parent_id=figure.id)
    caption_text = _element(
        ElementType.TEXT_SEGMENT,
        parent_id=caption.id,
        payload=TextSegmentPayload(text="Figure 1. Example curve"),
    )
    figure.child_ids = [image.id, graphic.id, caption.id]
    caption.child_ids = [caption_text.id]

    document = _document([figure, image, graphic, caption, caption_text], [figure])

    assert document.nodes[0].child_ids == [image.id, graphic.id, caption.id]


def test_table_of_contents_entry_can_reference_a_canonical_target() -> None:
    paragraph = _element(ElementType.PARAGRAPH)
    text = _element(
        ElementType.TEXT_SEGMENT,
        parent_id=paragraph.id,
        payload=TextSegmentPayload(text="Chapter one"),
    )
    paragraph.child_ids = [text.id]
    toc = _element(
        ElementType.TABLE_OF_CONTENTS,
        payload=TableOfContentsPayload(title="Contents"),
    )
    entry = _element(
        ElementType.TOC_ENTRY,
        parent_id=toc.id,
        payload=TocEntryPayload(
            label="Chapter one",
            page_number=1,
            target_element_id=paragraph.id,
        ),
    )
    toc.child_ids = [entry.id]

    document = _document([paragraph, text, toc, entry], [paragraph, toc])

    assert document.nodes[3].payload.target_element_id == paragraph.id


def test_rejects_table_of_contents_entry_with_missing_target() -> None:
    toc = _element(ElementType.TABLE_OF_CONTENTS)
    entry = _element(
        ElementType.TOC_ENTRY,
        parent_id=toc.id,
        payload=TocEntryPayload(label="Missing target", target_element_id=uuid4()),
    )
    toc.child_ids = [entry.id]

    with pytest.raises(ValidationError, match="references missing target"):
        _document([toc, entry], [toc])



def test_table_cell_can_own_direct_inline_content_without_paragraph_wrapper() -> None:
    table = _element(ElementType.TABLE)
    row = _element(ElementType.TABLE_ROW, parent_id=table.id)
    cell = _element(ElementType.TABLE_CELL, parent_id=row.id)
    text = _element(
        ElementType.TEXT_SEGMENT,
        parent_id=cell.id,
        payload=TextSegmentPayload(text="x = "),
    )
    equation = _element(
        ElementType.EQUATION,
        parent_id=cell.id,
        payload=EquationPayload(latex="2", display=False),
    )
    listing = _element(ElementType.LIST, parent_id=cell.id)
    item = _element(ElementType.LIST_ITEM, parent_id=listing.id)
    item_text = _element(
        ElementType.TEXT_SEGMENT,
        parent_id=item.id,
        payload=TextSegmentPayload(text="An item"),
    )
    table.child_ids = [row.id]
    row.child_ids = [cell.id]
    cell.child_ids = [text.id, equation.id, listing.id]
    listing.child_ids = [item.id]
    item.child_ids = [item_text.id]

    document = _document(
        [table, row, cell, text, equation, listing, item, item_text],
        [table],
    )

    assert document.nodes[2].child_ids == [text.id, equation.id, listing.id]



def test_footnote_association_targets_exact_marker_range_and_note_paragraph() -> None:
    from learning_platform.models.v1.document import PageGeometry, PageRecord, SourceAddress

    marker_source = SourceAddress(
        provider="pymupdf", document_id="test-document", page_number=1,
        element_type="text_span", native_position=(0, 0, 1), stable_id="marker-source",
    )
    note_source = SourceAddress(
        provider="pymupdf", document_id="test-document", page_number=1,
        element_type="text_span", native_position=(1, 0, 0), stable_id="note-source",
    )
    anchor = DocumentElement(
        id=uuid4(), type=ElementType.PARAGRAPH, page_number=1,
        child_ids=[], source_addresses=[],
    )
    marker = DocumentElement(
        id=uuid4(), type=ElementType.TEXT_SEGMENT, parent_id=anchor.id,
        page_number=1, source_addresses=[marker_source],
        payload=TextSegmentPayload(text="A result.1"),
    )
    anchor.child_ids = [marker.id]
    note_body = DocumentElement(
        id=uuid4(), type=ElementType.PARAGRAPH, page_number=1,
        source_addresses=[note_source],
    )
    relation = FootnoteAssociation(
        association_id="footnote-association-1",
        marker_element_id=marker.id,
        marker_source_id="marker-source",
        marker_start=9,
        marker_end=10,
        marker_text="1",
        note_body_element_id=note_body.id,
        note_body_source_ids=("note-source",),
        page_number=1,
        evidence_source_ids=("marker-source", "note-source"),
        rule_version="1.0",
    )
    document = CanonicalDocument(
        document_id="test-document",
        pages=[PageRecord(
            page_number=1,
            geometry=PageGeometry(width=300, height=400),
            source_address=SourceAddress(
                provider="pymupdf", document_id="test-document", page_number=1,
                element_type="page", native_position=(0,), stable_id="page-source",
            ),
        )],
        roots=[anchor.id, note_body.id],
        nodes=[anchor, marker, note_body],
        reading_order=ReadingOrder(root_ids=[anchor.id, note_body.id]),
        footnote_associations=[relation],
    )

    restored = CanonicalDocument.model_validate_json(document.model_dump_json())
    assert restored.schema_version == "1.1"
    assert restored.footnote_associations == [relation]


def test_rejects_footnote_association_with_inexact_marker_source_range() -> None:
    from learning_platform.models.v1.document import PageGeometry, PageRecord, SourceAddress

    marker_source = SourceAddress(
        provider="pymupdf", document_id="test-document", page_number=1,
        element_type="text_span", native_position=(0, 0, 1), stable_id="marker-source",
    )
    note_source = SourceAddress(
        provider="pymupdf", document_id="test-document", page_number=1,
        element_type="text_span", native_position=(1, 0, 0), stable_id="note-source",
    )
    anchor = DocumentElement(
        id=uuid4(), type=ElementType.PARAGRAPH, page_number=1,
        child_ids=[], source_addresses=[],
    )
    marker = DocumentElement(
        id=uuid4(), type=ElementType.TEXT_SEGMENT, parent_id=anchor.id,
        page_number=1, source_addresses=[marker_source],
        payload=TextSegmentPayload(text="A result.1"),
    )
    anchor.child_ids = [marker.id]
    note_body = DocumentElement(
        id=uuid4(), type=ElementType.PARAGRAPH, page_number=1,
        source_addresses=[note_source],
    )
    relation = FootnoteAssociation(
        association_id="footnote-association-1",
        marker_element_id=marker.id,
        marker_source_id="marker-source",
        marker_start=8,
        marker_end=10,
        marker_text="x1",
        note_body_element_id=note_body.id,
        note_body_source_ids=("note-source",),
        page_number=1,
        evidence_source_ids=("marker-source", "note-source"),
        rule_version="1.0",
    )
    with pytest.raises(ValidationError, match="marker range does not match"):
        CanonicalDocument(
            document_id="test-document",
            pages=[PageRecord(
                page_number=1,
                geometry=PageGeometry(width=300, height=400),
                source_address=SourceAddress(
                    provider="pymupdf", document_id="test-document", page_number=1,
                    element_type="page", native_position=(0,), stable_id="page-source",
                ),
            )],
            roots=[anchor.id, note_body.id],
            nodes=[anchor, marker, note_body],
            reading_order=ReadingOrder(root_ids=[anchor.id, note_body.id]),
            footnote_associations=[relation],
        )
