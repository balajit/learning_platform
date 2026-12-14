from __future__ import annotations

from collections import Counter
from uuid import UUID, uuid4

import pytest

from learning_platform.models.v1.document import (
    CanonicalDocument,
    DocumentElement,
    ElementType,
    EquationPayload,
    ListItemPayload,
    ListPayload,
    PageElementInventory,
    PageElementInventoryItem,
    PageGeometry,
    PageRecord,
    ReadingOrder,
    SourceAddress,
    TableCellPayload,
    TablePayload,
    TableRowPayload,
    TextSegmentPayload,
)
from learning_platform.pipeline.v1.specialists.builder import CanonicalDocumentBuilder


def _address(stable_id: str, *, element_type: str = "text_span") -> SourceAddress:
    return SourceAddress(
        provider="pymupdf",
        document_id="m0-composition-document",
        page_number=1,
        element_type=element_type,
        native_position=(0,),
        stable_id=stable_id,
    )


def _document(source_ids: tuple[str, ...]) -> CanonicalDocument:
    page_address = _address("page-1", element_type="page")
    return CanonicalDocument(
        document_id="m0-composition-document",
        pages=[
            PageRecord(
                page_number=1,
                geometry=PageGeometry(width=300, height=200),
                source_address=page_address,
            )
        ],
        page_element_inventory=[
            PageElementInventory(
                page_number=1,
                elements=[
                    PageElementInventoryItem(source_id=source_id, type="text_span")
                    for source_id in source_ids
                ],
            )
        ],
        reading_order=ReadingOrder(),
    )


def _text(parent_id: UUID, sequence: int, text: str, source: SourceAddress) -> DocumentElement:
    return DocumentElement(
        id=uuid4(),
        type=ElementType.TEXT_SEGMENT,
        parent_id=parent_id,
        page_number=1,
        sequence=sequence,
        payload=TextSegmentPayload(text=text),
        source_addresses=[source],
    )


def _equation(parent_id: UUID | None, sequence: int, source: SourceAddress, *, display: bool) -> DocumentElement:
    return DocumentElement(
        id=uuid4(),
        type=ElementType.EQUATION,
        parent_id=parent_id,
        page_number=1,
        sequence=sequence,
        payload=EquationPayload(
            latex=r"\frac{x+2}{3}=5",
            plain_text="(x + 2) / 3 = 5",
            display=display,
        ),
        source_addresses=[source],
    )


def _compose(context: str) -> tuple[CanonicalDocument, tuple[str, ...]]:
    source_ids = (
        ("equation-source",)
        if context == "standalone"
        else ("before-source", "equation-source", "after-source")
    )
    addresses = {source_id: _address(source_id) for source_id in source_ids}
    builder = CanonicalDocumentBuilder(_document(source_ids))

    if context == "standalone":
        equation = _equation(None, 0, addresses["equation-source"], display=True)
        builder.add_root(equation)
    else:
        if context == "paragraph":
            owner = DocumentElement(
                id=uuid4(), type=ElementType.PARAGRAPH, page_number=1, sequence=0,
            )
            builder.add_root(owner)
            paragraph_id = owner.id
        elif context == "list_item":
            list_element = DocumentElement(
                id=uuid4(), type=ElementType.LIST, page_number=1, sequence=0,
                payload=ListPayload(style="numbered"),
            )
            builder.add_root(list_element)
            item = DocumentElement(
                id=uuid4(), type=ElementType.LIST_ITEM, parent_id=list_element.id,
                page_number=1, sequence=0, payload=ListItemPayload(marker="1."),
            )
            builder.add_child(list_element.id, item)
            owner = DocumentElement(
                id=uuid4(), type=ElementType.PARAGRAPH, parent_id=item.id,
                page_number=1, sequence=0,
            )
            builder.add_child(item.id, owner)
            paragraph_id = owner.id
        elif context == "table_cell":
            table = DocumentElement(
                id=uuid4(), type=ElementType.TABLE, page_number=1, sequence=0,
                payload=TablePayload(layout="grid"),
            )
            builder.add_root(table)
            row = DocumentElement(
                id=uuid4(), type=ElementType.TABLE_ROW, parent_id=table.id,
                page_number=1, sequence=0, payload=TableRowPayload(row_index=0),
            )
            builder.add_child(table.id, row)
            cell = DocumentElement(
                id=uuid4(), type=ElementType.TABLE_CELL, parent_id=row.id,
                page_number=1, sequence=0,
                payload=TableCellPayload(row_index=0, column_index=0),
            )
            builder.add_child(row.id, cell)
            owner = DocumentElement(
                id=uuid4(), type=ElementType.PARAGRAPH, parent_id=cell.id,
                page_number=1, sequence=0,
            )
            builder.add_child(cell.id, owner)
            paragraph_id = owner.id
        else:
            raise AssertionError(f"unknown owner context: {context}")

        before = _text(paragraph_id, 0, "Before ", addresses["before-source"])
        equation = _equation(
            paragraph_id, 1, addresses["equation-source"], display=False
        )
        after = _text(paragraph_id, 2, " after.", addresses["after-source"])
        builder.add_child(paragraph_id, before)
        builder.add_child(paragraph_id, equation)
        builder.add_child(paragraph_id, after)

    for source_id in source_ids:
        builder.mark_source_consumed(1, source_id)

    validated = builder.validate()
    return validated, source_ids


@pytest.mark.parametrize(
    ("context", "expected_owner"),
    [
        ("standalone", None),
        ("paragraph", ElementType.PARAGRAPH),
        ("list_item", ElementType.PARAGRAPH),
        ("table_cell", ElementType.PARAGRAPH),
    ],
)
def test_complete_equation_composes_once_with_source_lineage_and_accounting(
    context: str,
    expected_owner: ElementType | None,
) -> None:
    document, source_ids = _compose(context)
    equations = [
        item for item in document.nodes if item.type is ElementType.EQUATION
    ]
    assert len(equations) == 1
    equation = equations[0]
    assert isinstance(equation.payload, EquationPayload)
    assert equation.payload.latex == r"\frac{x+2}{3}=5"
    assert equation.child_ids == []
    assert [item.stable_id for item in equation.source_addresses] == [
        "equation-source"
    ]

    if context == "standalone":
        assert equation.parent_id is None
        assert equation.payload.display
    else:
        assert not equation.payload.display
        parent = next(item for item in document.nodes if item.id == equation.parent_id)
        assert parent.type is expected_owner

    address_occurrences = Counter(
        address.stable_id
        for element in document.nodes
        for address in element.source_addresses
    )
    assert address_occurrences == Counter(source_ids)

    inventory = document.page_element_inventory[0].elements
    assert {item.source_id for item in inventory} == set(source_ids)
    assert all(item.status == "consumed" for item in inventory)

    reloaded = CanonicalDocument.model_validate_json(document.model_dump_json())
    assert reloaded == document


def test_owner_contexts_keep_the_equation_under_their_existing_owner() -> None:
    for context, expected_chain in (
        ("paragraph", [ElementType.PARAGRAPH]),
        ("list_item", [ElementType.PARAGRAPH, ElementType.LIST_ITEM, ElementType.LIST]),
        ("table_cell", [
            ElementType.PARAGRAPH, ElementType.TABLE_CELL,
            ElementType.TABLE_ROW, ElementType.TABLE,
        ]),
    ):
        document, _source_ids = _compose(context)
        by_id = {item.id: item for item in document.nodes}
        equation = next(
            item for item in document.nodes if item.type is ElementType.EQUATION
        )
        chain = []
        current = equation
        while current.parent_id is not None:
            current = by_id[current.parent_id]
            chain.append(current.type)
        assert chain == expected_chain
