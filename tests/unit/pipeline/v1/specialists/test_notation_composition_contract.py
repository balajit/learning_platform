from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pymupdf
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
from learning_platform.pipeline.v1.admission import ProcessingLimits, admit_source
from learning_platform.pipeline.v1.capture.archive import load_capture_archive
from learning_platform.pipeline.v1.capture.coordinator import capture_pdf_to_archive
from learning_platform.pipeline.v1.capture.pymupdf.profile import (
    create_pymupdf_capture_profile,
)
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    build_source_observation_index,
)
from learning_platform.pipeline.v1.mapper.archive_adapter import ArchiveToMapperAdapter
from learning_platform.pipeline.v1.specialists.builder import CanonicalDocumentBuilder
from learning_platform.pipeline.v1.specialists.notation_evidence import (
    build_page_spatial_map,
)


def _address(
    stable_id: str,
    *,
    element_type: str = "text_span",
    document_id: str = "m0-composition-document",
) -> SourceAddress:
    return SourceAddress(
        provider="pymupdf",
        document_id=document_id,
        page_number=1,
        element_type=element_type,
        native_position=(0,),
        stable_id=stable_id,
    )


def _document(
    source_ids: tuple[str, ...],
    *,
    document_id: str = "m0-composition-document",
    page_record: PageRecord | None = None,
) -> CanonicalDocument:
    page_address = _address(
        "page-1", element_type="page", document_id=document_id
    )
    page = page_record or PageRecord(
        page_number=1,
        geometry=PageGeometry(width=300, height=200),
        source_address=page_address,
    )
    return CanonicalDocument(
        document_id=document_id,
        pages=[page],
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


def _text(
    parent_id: UUID,
    sequence: int,
    text: str,
    source: SourceAddress,
) -> DocumentElement:
    return DocumentElement(
        id=uuid4(),
        type=ElementType.TEXT_SEGMENT,
        parent_id=parent_id,
        page_number=1,
        sequence=sequence,
        payload=TextSegmentPayload(text=text),
        source_addresses=[source],
    )


def _equation(
    parent_id: UUID | None,
    sequence: int,
    source: SourceAddress,
    *,
    display: bool,
    latex: str = r"\frac{x+2}{3}=5",
    plain_text: str = "(x + 2) / 3 = 5",
) -> DocumentElement:
    return DocumentElement(
        id=uuid4(),
        type=ElementType.EQUATION,
        parent_id=parent_id,
        page_number=1,
        sequence=sequence,
        payload=EquationPayload(
            latex=latex,
            plain_text=plain_text,
            display=display,
        ),
        source_addresses=[source],
    )


def _compose(
    context: str,
    *,
    equation_source: SourceAddress | None = None,
    page_record: PageRecord | None = None,
    document_id: str = "m0-composition-document",
    equation_latex: str = r"\frac{x+2}{3}=5",
    equation_plain_text: str = "(x + 2) / 3 = 5",
    include_surrounding_text: bool = True,
) -> tuple[CanonicalDocument, tuple[str, ...]]:
    source_ids = (
        ("equation-source",)
        if context == "standalone" or not include_surrounding_text
        else ("before-source", "equation-source", "after-source")
    )
    if equation_source is not None:
        source_ids = tuple(
            equation_source.stable_id if source_id == "equation-source" else source_id
            for source_id in source_ids
        )
    addresses = {
        source_id: _address(source_id, document_id=document_id)
        for source_id in source_ids
    }
    if equation_source is not None:
        addresses["equation-source"] = equation_source
        addresses[equation_source.stable_id] = equation_source

    builder = CanonicalDocumentBuilder(
        _document(
            source_ids,
            document_id=document_id,
            page_record=page_record,
        )
    )

    if context == "standalone":
        equation = _equation(
            None,
            0,
            addresses["equation-source"],
            display=True,
            latex=equation_latex,
            plain_text=equation_plain_text,
        )
        builder.add_root(equation)
    else:
        if context == "paragraph":
            owner = DocumentElement(
                id=uuid4(),
                type=ElementType.PARAGRAPH,
                page_number=1,
                sequence=0,
            )
            builder.add_root(owner)
            paragraph_id = owner.id
        elif context == "list_item":
            list_element = DocumentElement(
                id=uuid4(),
                type=ElementType.LIST,
                page_number=1,
                sequence=0,
                payload=ListPayload(style="numbered"),
            )
            builder.add_root(list_element)
            item = DocumentElement(
                id=uuid4(),
                type=ElementType.LIST_ITEM,
                parent_id=list_element.id,
                page_number=1,
                sequence=0,
                payload=ListItemPayload(marker="1."),
            )
            builder.add_child(list_element.id, item)
            owner = DocumentElement(
                id=uuid4(),
                type=ElementType.PARAGRAPH,
                parent_id=item.id,
                page_number=1,
                sequence=0,
            )
            builder.add_child(item.id, owner)
            paragraph_id = owner.id
        elif context == "table_cell":
            table = DocumentElement(
                id=uuid4(),
                type=ElementType.TABLE,
                page_number=1,
                sequence=0,
                payload=TablePayload(layout="grid"),
            )
            builder.add_root(table)
            row = DocumentElement(
                id=uuid4(),
                type=ElementType.TABLE_ROW,
                parent_id=table.id,
                page_number=1,
                sequence=0,
                payload=TableRowPayload(row_index=0),
            )
            builder.add_child(table.id, row)
            cell = DocumentElement(
                id=uuid4(),
                type=ElementType.TABLE_CELL,
                parent_id=row.id,
                page_number=1,
                sequence=0,
                payload=TableCellPayload(row_index=0, column_index=0),
            )
            builder.add_child(row.id, cell)
            owner = DocumentElement(
                id=uuid4(),
                type=ElementType.PARAGRAPH,
                parent_id=cell.id,
                page_number=1,
                sequence=0,
            )
            builder.add_child(cell.id, owner)
            paragraph_id = owner.id
        else:
            raise AssertionError(f"unknown owner context: {context}")

        sequence = 0
        if include_surrounding_text:
            builder.add_child(
                paragraph_id,
                _text(paragraph_id, sequence, "Before ", addresses["before-source"]),
            )
            sequence += 1
        builder.add_child(
            paragraph_id,
            _equation(
                paragraph_id,
                sequence,
                addresses["equation-source"],
                display=False,
                latex=equation_latex,
                plain_text=equation_plain_text,
            ),
        )
        if include_surrounding_text:
            builder.add_child(
                paragraph_id,
                _text(paragraph_id, sequence + 1, " after.", addresses["after-source"]),
            )

    for source_id in source_ids:
        builder.mark_source_consumed(1, source_id)

    return builder.validate(), source_ids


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
        (
            "table_cell",
            [
                ElementType.PARAGRAPH,
                ElementType.TABLE_CELL,
                ElementType.TABLE_ROW,
                ElementType.TABLE,
            ],
        ),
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


def _capture_actual_equation_source(tmp_path: Path) -> tuple[Any, ...]:
    source = tmp_path / "actual-equation-source.pdf"
    pdf = pymupdf.open()
    page = pdf.new_page(width=300, height=200)
    page.insert_text((30, 60), "x = y + 2", fontsize=12)
    pdf.save(source)
    pdf.close()

    limits = ProcessingLimits(
        max_source_bytes=5_000_000,
        max_pages=5,
        max_text_bytes=100_000,
        max_drawings_per_page=500,
        max_image_bytes=2_000_000,
        max_image_width=4000,
        max_image_height=4000,
        max_image_pixels=8_000_000,
        max_page_seconds=60.0,
        max_worker_rss_bytes=512_000_000,
        max_document_seconds=120.0,
        max_document_worker_rss_bytes=1_000_000_000,
        max_total_rss_bytes=4_000_000_000,
        max_workers=1,
        max_queue_depth=1,
        max_temp_storage_bytes=10_000_000,
        max_retries=0,
        page_chunk_size=1,
    )
    admitted = admit_source(
        source, staging_directory=tmp_path / "admitted", limits=limits
    )
    capture = capture_pdf_to_archive(
        admitted,
        profile=create_pymupdf_capture_profile(limits),
        archive_directory=tmp_path / "capture-archive",
    )
    archive = load_capture_archive(capture.archive_path)
    source_index = build_source_observation_index(archive)
    mapper_input = ArchiveToMapperAdapter().to_mapper_input(archive)
    page_input = mapper_input.pages[0]
    span = next(
        item
        for block in page_input.text_blocks
        for item in block.spans
        if item.text == "x = y + 2"
    )
    page_map = build_page_spatial_map(archive, source_index, 1)
    return archive, source_index, mapper_input, page_input, span, page_map


def test_actual_p2_source_address_survives_equation_composition_in_every_owner(
    tmp_path: Path,
) -> None:
    (
        _archive,
        source_index,
        mapper_input,
        page_input,
        span,
        page_map,
    ) = _capture_actual_equation_source(tmp_path)
    source_address = span.source_address
    indexed = [
        item
        for item in source_index.entries
        if item.source_address is not None
        and item.source_address.stable_id == source_address.stable_id
    ]
    assert len(indexed) == 1
    assert indexed[0].identity_key == ("source", source_address.stable_id)
    assert any(
        item.kind == "text_span"
        and item.locator.p2_identity_key == indexed[0].identity_key
        for item in page_map.observations
    )

    page_record = PageRecord(
        page_number=page_input.page_number,
        geometry=page_input.geometry,
        source_address=page_input.source_address,
    )
    for context in ("standalone", "paragraph", "list_item", "table_cell"):
        document, source_ids = _compose(
            context,
            equation_source=source_address,
            page_record=page_record,
            document_id=mapper_input.document_id,
            equation_latex="x = y + 2",
            equation_plain_text="x = y + 2",
            include_surrounding_text=False,
        )
        assert source_ids == (source_address.stable_id,)
        equation = next(
            item for item in document.nodes if item.type is ElementType.EQUATION
        )
        assert isinstance(equation.payload, EquationPayload)
        assert equation.payload.latex == "x = y + 2"
        assert equation.payload.plain_text == "x = y + 2"
        assert equation.source_addresses == [source_address]
        assert equation.source_addresses[0].stable_id == indexed[0].source_address.stable_id
        address_occurrences = Counter(
            address.stable_id
            for element in document.nodes
            for address in element.source_addresses
        )
        assert address_occurrences[source_address.stable_id] == 1
        assert address_occurrences == Counter(source_ids)
        inventory = {
            item.source_id: item
            for item in document.page_element_inventory[0].elements
        }
        assert inventory[source_address.stable_id].status == "consumed"
