from __future__ import annotations

import hashlib
import json
from uuid import uuid4

from learning_platform.models.v1.document import (
    CanonicalDocument,
    NativeObjectRecord,
    ElementType,
    PageElementInventory,
    PageElementInventoryItem,
    PageGeometry,
    PageRecord,
    ReadingOrder,
    SourceAddress,
    TableCellPayload,
    SpatialBounds,
    TableRowPayload,
)
from learning_platform.pipeline.v1.mapper.canonical_document_mould import SealedCanonicalDocument
from learning_platform.pipeline.v1.mapper.pdfmapperpmp_to_cd_mapper import (
    CapturedTextBlock,
    CapturedTextSpan,
)
from learning_platform.pipeline.v1.specialists.tables.composer import (
    TableComposer,
    TableCompositionInput,
)
from learning_platform.pipeline.v1.specialists.tables.contracts import (
    TableCellSlot,
    TableContentAssignment,
    TableEdgeSupport,
    TablePageResult,
    TableRegionComponent,
    TableLogicalGroup,
    TableSlotDisposition,
    TableTopologyAlternative,
)


def _sealed(document: CanonicalDocument) -> SealedCanonicalDocument:
    canonical_json = json.dumps(
        document.model_dump(mode="json"), ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False,
    )
    report_json = "{}"
    return SealedCanonicalDocument(
        artifact_id=str(uuid4()),
        canonical_json=canonical_json,
        sha256=hashlib.sha256(canonical_json.encode()).hexdigest(),
        mapping_report_json=report_json,
        mapping_report_sha256=hashlib.sha256(report_json.encode()).hexdigest(),
    )


def test_table_composer_builds_cell_content_and_marks_exact_source_consumed() -> None:
    document_id = "test-document"
    page_address = SourceAddress(
        provider="pymupdf", document_id=document_id, page_number=1,
        element_type="page", stable_id="page-1",
    )
    source = SourceAddress(
        provider="pymupdf", document_id=document_id, page_number=1,
        element_type="text_span", native_position=(0, 0, 0), stable_id="span-1",
    )
    working = CanonicalDocument(
        document_id=document_id,
        pages=[PageRecord(
            page_number=1, geometry=PageGeometry(width=100, height=100),
            source_address=page_address,
        )],
        page_element_inventory=[PageElementInventory(
            page_number=1,
            elements=[
                PageElementInventoryItem(
                    source_id=source.stable_id, type="text_span", status="pending"
                ),
                PageElementInventoryItem(
                    source_id="annotation-1", type="annotation", status="pending"
                ),
            ],
        )],
        reading_order=ReadingOrder(root_ids=[]),
    )
    baseline = _sealed(working)
    span = CapturedTextSpan(
        source_address=source, text="Cell value", bounds=(10, 10, 40, 20),
        coordinate_space="mupdf-top-left-y-down-unrotated", style={},
    )
    block = CapturedTextBlock(
        source_address=SourceAddress(
            provider="pymupdf", document_id=document_id, page_number=1,
            element_type="text_block", native_position=(0,), stable_id="block-1",
        ),
        bounds=(10, 10, 40, 20),
        coordinate_space="mupdf-top-left-y-down-unrotated",
        spans=[span], line_geometry=[], native_block_type=0,
    )
    candidate_id = "attempt-1:table:0"
    slot = TableCellSlot(
        slot_id="slot-1", row_index=0, column_index=0,
        state="geometry", bounds=(0, 0, 50, 30), source_cell_index=0,
    )
    region = TableRegionComponent(
        component_id="component-1", page_number=1,
        bounds=(0, 0, 50, 30),
        edge_support=tuple(TableEdgeSupport(
            edge=edge, status="native_candidate_only",
            reason="native candidate bbox only",
        ) for edge in ("top", "right", "bottom", "left")),
    )
    annotation = NativeObjectRecord(
        kind="annotation",
        page_number=1,
        source_address=SourceAddress(
            provider="pymupdf", document_id=document_id, page_number=1,
            element_type="annotation", native_position=(0,), stable_id="annotation-1",
        ),
        bounds=SpatialBounds(
            x0=12, y0=22, x1=28, y1=28,
            coordinate_space="mupdf-top-left-y-down-unrotated",
        ),
        payload={
            "type": [0, "Text"],
            "info": {"content": "Check this value", "title": "Teacher", "subject": "Review"},
            "flags": 4,
        },
    )
    alternative = TableTopologyAlternative(
        candidate_id=candidate_id, attempt_id="attempt-1",
        attempt_family="baseline", table_index=0, region=region,
        row_count=1, column_count=1, rows=((slot,),),
        content_assignments=(
            TableContentAssignment(
                source_id=source.stable_id, source_kind="text_span",
                candidate_id=candidate_id, cell_slot_id=slot.slot_id,
                status="assigned", evidence=("complete text-span containment",),
            ),
            TableContentAssignment(
                source_id="annotation-1", source_kind="annotation",
                candidate_id=candidate_id, cell_slot_id=slot.slot_id,
                status="assigned", evidence=("annotation rectangle contained by one cell",),
            ),
        ),
    )
    page_result = TablePageResult(
        page_number=1, status="partial",
        alternatives=(alternative,),
        selected_candidate_ids=(candidate_id,),
        slot_dispositions=(TableSlotDisposition(
            candidate_id=candidate_id, slot_id=slot.slot_id,
            disposition="alternative_not_selected", reason="awaiting composition",
        ),),
    )

    result = TableComposer().compose(TableCompositionInput(
        page_result=page_result, working_document=working, baseline=baseline,
        text_blocks=(block,), native_objects=(annotation,),
    ))

    nodes = {item.id: item for item in result.working_document.nodes}
    table = next(item for item in nodes.values() if item.type is ElementType.TABLE)
    row = nodes[table.child_ids[0]]
    cell = nodes[row.child_ids[0]]
    text = nodes[next(
        child_id for child_id in cell.child_ids
        if nodes[child_id].type is ElementType.TEXT_SEGMENT
    )]
    annotation_node = nodes[next(
        child_id for child_id in cell.child_ids
        if nodes[child_id].type is ElementType.ANNOTATION
    )]

    assert table.payload.native_row_count == 1
    assert row.payload == TableRowPayload(row_index=0)
    assert cell.payload == TableCellPayload(
        row_index=0, column_index=0, slot_state="geometry",
        slot_id="slot-1", source_cell_index=0,
    )
    assert text.payload.text == "Cell value"
    assert result.reserved_text_source_ids == (source.stable_id,)
    assert result.working_document.page_element_inventory[0].elements[0].status == "consumed"
    dispositions = {item.source_id: item for item in result.page_result.source_dispositions}
    assert dispositions[source.stable_id].disposition == "represented"
    assert dispositions["annotation-1"].disposition == "represented"
    assert annotation_node.payload.annotation_kind == "Text"
    assert annotation_node.payload.content == "Check this value"
    assert annotation_node.payload.author == "Teacher"
    assert annotation_node.metadata["native_annotation_payload"] == annotation.payload
    inventory = {
        item.source_id: item.status
        for item in result.working_document.page_element_inventory[0].elements
    }
    assert inventory[source.stable_id] == "consumed"
    assert inventory["annotation-1"] == "consumed"
    assert result.page_result.slot_dispositions[0].disposition == "emitted"
    assert result.page_result.slot_dispositions[0].canonical_target_ids == (str(cell.id),)
    assert baseline.verify()


def test_discontiguous_components_keep_one_logical_table_identity() -> None:
    document_id = "grouped-document"
    page_address = SourceAddress(
        provider="pymupdf", document_id=document_id, page_number=1,
        element_type="page", stable_id="group-page",
    )
    working = CanonicalDocument(
        document_id=document_id,
        pages=[PageRecord(
            page_number=1, geometry=PageGeometry(width=100, height=100),
            source_address=page_address,
        )],
        reading_order=ReadingOrder(root_ids=[]),
    )
    baseline = _sealed(working)
    candidate_a = "attempt-a:table:0"
    candidate_b = "attempt-b:table:0"
    region_a = TableRegionComponent(
        component_id="component-a", page_number=1, bounds=(0, 0, 40, 40),
        edge_support=tuple(TableEdgeSupport(
            edge=edge, status="native_candidate_only", reason="native bbox only"
        ) for edge in ("top", "right", "bottom", "left")),
    )
    region_b = TableRegionComponent(
        component_id="component-b", page_number=1, bounds=(60, 60, 100, 100),
        edge_support=tuple(TableEdgeSupport(
            edge=edge, status="native_candidate_only", reason="native bbox only"
        ) for edge in ("top", "right", "bottom", "left")),
    )
    slot_a = TableCellSlot(
        slot_id="slot-a", row_index=0, column_index=0,
        state="geometry", bounds=(0, 0, 40, 40),
    )
    slot_b = TableCellSlot(
        slot_id="slot-b", row_index=0, column_index=0,
        state="geometry", bounds=(60, 60, 100, 100),
    )
    alt_a = TableTopologyAlternative(
        candidate_id=candidate_a, attempt_id="attempt-a",
        attempt_family="baseline", table_index=0, region=region_a,
        row_count=1, column_count=1, rows=((slot_a,),),
    )
    alt_b = TableTopologyAlternative(
        candidate_id=candidate_b, attempt_id="attempt-b",
        attempt_family="alternate", table_index=0, region=region_b,
        row_count=1, column_count=1, rows=((slot_b,),),
    )
    page_result = TablePageResult(
        page_number=1, status="partial",
        alternatives=(alt_a, alt_b),
        selected_candidate_ids=(candidate_a, candidate_b),
        slot_dispositions=(
            TableSlotDisposition(candidate_id=candidate_a, slot_id=slot_a.slot_id,
                                 disposition="alternative_not_selected", reason="awaiting composition"),
            TableSlotDisposition(candidate_id=candidate_b, slot_id=slot_b.slot_id,
                                 disposition="alternative_not_selected", reason="awaiting composition"),
        ),
        logical_groups=(TableLogicalGroup(
            logical_table_id="logical-table-1",
            candidate_ids=(candidate_a, candidate_b),
            relationship="two detached components adjudicated as one logical table",
            evidence=("independent source review",),
        ),),
    )

    result = TableComposer().compose(TableCompositionInput(
        page_result=page_result, working_document=working, baseline=baseline,
        text_blocks=(), native_objects=(),
    ))
    tables = [
        item for item in result.working_document.nodes
        if item.type is ElementType.TABLE
    ]

    assert len(tables) == 2
    assert {item.payload.logical_table_id for item in tables} == {"logical-table-1"}
    assert all(len(item.payload.region_components) == 2 for item in tables)
    assert all(len(item.payload.region_component_ids) == 2 for item in tables)
    assert all(len(item.payload.region_component_rotations) == 2 for item in tables)
    assert {item.payload.candidate_id for item in tables} == {candidate_a, candidate_b}
