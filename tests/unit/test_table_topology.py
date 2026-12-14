"""Focused tests for the additive table topology foundation."""

from typing import Any, cast

import pytest

from learning_platform.pipeline.document.extraction import RawTable, RawTableCell, SourceReference
from learning_platform.pipeline.document.models import Block
from learning_platform.pipeline.document.table_topology import (
    BoundaryEvidence,
    CellState,
    EvidenceKind,
    LogicalTableCell,
    MergeProvenance,
    PhysicalTableCell,
    ProvenanceKind,
    TableCandidateEvidence,
    TableOutcome,
    TableTopology,
    TopologyFinding,
    TopologyValidation,
    candidate_from_observation,
    reconcile_table_candidates,
    table_outcome,
    validate_table_topology,
)


def _emit_nodes(block: Block) -> list[dict[str, Any]]:
    from learning_platform.pipeline.document.emit import emit_nodes
    from learning_platform.pipeline.document.models import Column, PageLayout

    layout = PageLayout(
        page_no=1,
        width=100.0,
        height=100.0,
        columns=[Column(x0=0.0, x1=100.0, blocks=[block])],
    )
    return cast("list[dict[str, Any]]", emit_nodes(layout))


def _emit_table(block: Block) -> dict[str, Any]:
    return cast("dict[str, Any]", _emit_nodes(block)[0]["content"])


def test_partial_colspan_occupies_only_requested_columns() -> None:
    topology = TableTopology(
        rows=2,
        columns=5,
        cells=(
            LogicalTableCell(
                row=0,
                column=1,
                colspan=2,
                physical_cells=((0, 1), (0, 2)),
                merge_provenance=MergeProvenance(
                    kind=ProvenanceKind.INFERRED,
                    method="rule-gap",
                ),
            ),
            LogicalTableCell(row=0, column=0),
            LogicalTableCell(row=0, column=3),
            LogicalTableCell(row=0, column=4),
            LogicalTableCell(row=1, column=0),
        ),
    )

    report = validate_table_topology(topology)

    assert report.valid
    assert report.findings == ()


def test_compatibility_adapter_preserves_optional_source_geometry() -> None:
    from learning_platform.pipeline.document.table_topology import topology_from_legacy_grid

    topology = topology_from_legacy_grid(
        [["value"]],
        cell_source_references={(0, 0): ("doc/page/1/table/0/cell/0",)},
        cell_bboxes={(0, 0): (1.0, 2.0, 10.0, 12.0)},
    )

    assert topology.status == "valid"
    assert topology.physical_cells[0].source_references == ("doc/page/1/table/0/cell/0",)
    assert topology.physical_cells[0].bbox == (1.0, 2.0, 10.0, 12.0)
    assert topology.cells[0].source_references == ("doc/page/1/table/0/cell/0",)


def test_legacy_grid_topology_validates_physical_cells_without_logical_fields() -> None:
    from learning_platform.pipeline.document.table_topology import topology_from_legacy_grid

    topology = topology_from_legacy_grid([["native-like text"]])
    report = validate_table_topology(topology)

    assert topology.status == "valid"
    assert report.valid
    assert topology.physical_cells[0].content == "native-like text"
    assert not hasattr(topology.physical_cells[0], "confidence")


def test_emission_preserves_empty_header_column_coordinates() -> None:
    from learning_platform.pipeline.document.models import Block, BlockKind
    from learning_platform.pipeline.document.table_topology import topology_from_legacy_grid

    block = Block(
        kind=BlockKind.TABLE,
        table_rows=2,
        table_cols=3,
        table_cells=[["Name", "", "Value"], ["left", "middle", "right"]],
    )
    block.table_topology = topology_from_legacy_grid(
        block.table_cells,
        row_count=2,
        column_count=3,
    ).to_dict()

    content = _emit_table(block)

    assert content["headers"] == ["Name", "", "Value"]
    row = content["rows"][0]
    assert [cell["content"][0]["text"] for cell in row["cells"]] == [
        "left",
        "middle",
        "right",
    ]
    assert [cell["metadata"]["source_coordinates"]["column"] for cell in row["cells"]] == [
        0,
        1,
        2,
    ]


def test_emission_uses_topology_spans_and_omits_covered_cells() -> None:
    from learning_platform.pipeline.document.models import Block, BlockKind
    from learning_platform.pipeline.document.table_topology import topology_from_legacy_grid

    block = Block(
        kind=BlockKind.TABLE,
        table_rows=3,
        table_cols=3,
        table_cells=[
            ["H1", "H2", "H3"],
            ["wide", "", "tail"],
            ["bottom", "other", "last"],
        ],
        table_cell_spans=[(1, 0, 2)],
    )
    block.table_topology = topology_from_legacy_grid(
        block.table_cells,
        row_count=3,
        column_count=3,
        colspans=((1, 0, 2),),
    ).to_dict()

    content = _emit_table(block)

    row = content["rows"][0]
    assert len(row["cells"]) == 2
    assert row["cells"][0]["col_span"] == 2
    assert row["cells"][0]["metadata"]["source_coordinates"] == {
        "row": 1,
        "column": 0,
        "row_span": 1,
        "col_span": 2,
        "state": "observed_content",
        "provenance": "compatibility",
    }
    assert row["cells"][1]["metadata"]["source_coordinates"]["column"] == 2


def test_topology_span_authority_survives_legacy_span_disagreement() -> None:
    from learning_platform.pipeline.document.models import Block, BlockKind
    from learning_platform.pipeline.document.table_topology import topology_from_legacy_grid

    block = Block(
        kind=BlockKind.TABLE,
        table_rows=2,
        table_cols=3,
        table_cells=[
            ["H1", "H2", "H3"],
            ["wide", "", "tail"],
        ],
        table_cell_spans=[],
    )
    block.table_topology = topology_from_legacy_grid(
        block.table_cells,
        row_count=2,
        column_count=3,
        colspans=((1, 0, 2),),
    ).to_dict()

    content = _emit_table(block)

    row = content["rows"][0]
    assert len(row["cells"]) == 2
    assert row["cells"][0]["col_span"] == 2
    assert row["cells"][0]["metadata"]["source_coordinates"]["col_span"] == 2


def test_topology_content_authority_survives_legacy_text_disagreement() -> None:
    from learning_platform.pipeline.document.models import Block, BlockKind
    from learning_platform.pipeline.document.table_topology import topology_from_legacy_grid

    block = Block(
        kind=BlockKind.TABLE,
        table_rows=2,
        table_cols=2,
        table_cells=[["H1", "H2"], ["legacy", "tail"]],
    )
    block.table_topology = topology_from_legacy_grid(
        [["H1", "H2"], ["topology", "tail"]],
        row_count=2,
        column_count=2,
    ).to_dict()

    content = _emit_table(block)

    assert content["rows"][0]["cells"][0]["content"][0]["text"] == "topology"


def test_invalid_topology_cannot_fall_back_to_legacy_grid() -> None:
    from learning_platform.pipeline.document.models import Block, BlockKind

    block = Block(
        kind=BlockKind.TABLE,
        table_rows=2,
        table_cols=2,
        table_cells=[["legacy-header", "legacy-value"], ["old", "data"]],
    )
    block.table_topology = {
        "rows": 2,
        "columns": 2,
        "cells": [],
        "physical_cells": [],
        "status": "unresolved",
        "observation_status": "native_observed",
        "findings": [{"code": "missing_logical_cells"}],
    }

    content = _emit_table(block)

    assert content["headers"] == []
    assert content["rows"] == []
    assert content["metadata"]["topology_outcome"] == "preserved_unresolved"
    assert content["metadata"]["topology_findings"] == [{"code": "missing_logical_cells"}]


def test_unresolved_topology_survives_title_header_split() -> None:
    from learning_platform.pipeline.document.models import Block, BlockKind

    block = Block(
        kind=BlockKind.TABLE,
        table_rows=3,
        table_cols=2,
        table_cells=[["Title", ""], ["Header A", "Header B"], ["A", "B"]],
        table_topology={
            "rows": 3,
            "columns": 2,
            "cells": [],
            "physical_cells": [],
            "status": "unresolved",
            "outcome": "unresolved",
            "observation_status": "native_observed",
            "findings": [{"code": "missing_logical_cells"}],
        },
    )

    nodes = _emit_nodes(block)
    contents = [node["content"] for node in nodes]

    assert len(contents) == 2
    for content in contents:
        assert content["headers"] == []
        assert content["rows"] == []
        assert content["metadata"]["topology_outcome"] == "preserved_unresolved"
        assert content["metadata"]["table_topology"]["status"] == "unresolved"
        assert content["metadata"]["topology_findings"] == [
            {"code": "missing_logical_cells"}
        ]


def test_resolved_topology_keeps_title_header_split_emission() -> None:
    from learning_platform.pipeline.document.models import Block, BlockKind
    from learning_platform.pipeline.document.table_topology import topology_from_legacy_grid

    cells = [["Title", ""], ["Header A", "Header B"], ["A", "B"]]
    block = Block(
        kind=BlockKind.TABLE,
        table_rows=3,
        table_cols=2,
        table_cells=cells,
    )
    block.table_topology = topology_from_legacy_grid(
        cells,
        row_count=3,
        column_count=2,
    ).to_dict()

    nodes = _emit_nodes(block)
    title_content, header_content = [node["content"] for node in nodes]

    assert len(nodes) == 2
    assert title_content["headers"] == ["Title"]
    assert [
        [cell["content"][0]["text"] for cell in row["cells"]]
        for row in title_content["rows"]
    ] == [["Header A", "Header B"], ["A", "B"]]
    assert header_content["headers"] == ["Header A", "Header B"]
    assert header_content["rows"] == []
    assert all(
        node["content"]["metadata"]["topology_outcome"] == "legacy_compatibility"
        for node in nodes
    )


def test_nested_topology_emits_explicit_unsupported_outcome() -> None:
    from learning_platform.pipeline.document.models import Block, BlockKind

    block = Block(
        kind=BlockKind.TABLE,
        table_rows=1,
        table_cols=1,
        table_cells=[["nested legacy"]],
        table_topology={
            "rows": 1,
            "columns": 1,
            "cells": [{"row": 0, "column": 0, "content": "nested"}],
            "status": "valid",
            "nested": True,
        },
    )

    content = _emit_table(block)

    assert content["headers"] == []
    assert content["rows"] == []
    assert content["metadata"]["topology_outcome"] == "unsupported"
    assert content["metadata"]["topology_findings"][0]["code"] == ("unsupported_topology_scope")


def test_header_projection_preserves_body_rowspan_source_origin() -> None:
    from learning_platform.pipeline.document.models import Block, BlockKind
    from learning_platform.pipeline.document.table_topology import topology_from_legacy_grid

    block = Block(
        kind=BlockKind.TABLE,
        table_rows=3,
        table_cols=2,
        table_cells=[["H1", "H2"], ["body", "tail"], ["", "last"]],
        table_cell_rowspans=[(1, 0, 2)],
    )
    block.table_topology = topology_from_legacy_grid(
        block.table_cells,
        row_count=3,
        column_count=2,
        rowspans=((1, 0, 2),),
    ).to_dict()

    content = _emit_table(block)

    first_body_cell = content["rows"][0]["cells"][0]
    assert first_body_cell["row_span"] == 2
    assert first_body_cell["metadata"]["source_coordinates"] == {
        "row": 1,
        "column": 0,
        "row_span": 2,
        "col_span": 1,
        "state": "observed_content",
        "provenance": "compatibility",
    }


def test_rowspan_and_colspan_can_be_combined() -> None:
    topology = TableTopology(
        rows=3,
        columns=4,
        cells=(
            LogicalTableCell(
                row=0,
                column=1,
                rowspan=2,
                colspan=2,
                physical_cells=((0, 1), (0, 2), (1, 1), (1, 2)),
                merge_origin=(0, 1),
                merge_provenance=MergeProvenance(
                    kind=ProvenanceKind.NATIVE,
                    method="table-provider",
                ),
            ),
            LogicalTableCell(row=0, column=0),
            LogicalTableCell(row=0, column=3),
            LogicalTableCell(row=1, column=0),
            LogicalTableCell(row=1, column=3),
            LogicalTableCell(row=2, column=0),
        ),
    )

    assert validate_table_topology(topology).valid


def test_empty_continuation_and_missing_are_distinct() -> None:
    topology = TableTopology(
        rows=1,
        columns=3,
        physical_cells=(
            PhysicalTableCell(0, 0, CellState.PHYSICAL_EMPTY),
            PhysicalTableCell(
                0,
                1,
                CellState.MERGED_CONTINUATION,
                merge_origin=(0, 0),
            ),
            PhysicalTableCell(0, 2, CellState.MISSING_GEOMETRY),
        ),
    )

    assert [cell.state for cell in topology.physical_cells] == [
        CellState.PHYSICAL_EMPTY,
        CellState.MERGED_CONTINUATION,
        CellState.MISSING_GEOMETRY,
    ]
    assert validate_table_topology(topology).valid


def test_overlap_and_duplicate_physical_ownership_are_reported() -> None:
    topology = TableTopology(
        rows=1,
        columns=2,
        cells=(
            LogicalTableCell(0, 0, colspan=2, physical_cells=((0, 0),)),
            LogicalTableCell(0, 1, physical_cells=((0, 0),)),
        ),
    )

    report = validate_table_topology(topology)

    assert not report.valid
    assert [finding.code for finding in report.findings] == [
        "duplicate_physical_ownership",
        "overlapping_logical_cells",
    ]


def test_physical_cell_rejects_reversed_geometry() -> None:
    topology = TableTopology(
        rows=1,
        columns=1,
        physical_cells=(PhysicalTableCell(0, 0, bbox=(5.0, 0.0, 1.0, 1.0)),),
    )

    report = validate_table_topology(topology)

    assert not report.valid
    assert any(
        finding.code == "invalid_geometry" and finding.coordinates == (0, 0)
        for finding in report.findings
    )


def test_invalid_merge_origin_is_reported() -> None:
    topology = TableTopology(
        rows=2,
        columns=2,
        cells=(LogicalTableCell(1, 1, rowspan=2, merge_origin=(4, 0)),),
    )

    report = validate_table_topology(topology)

    assert not report.valid
    assert report.findings[0].code == "invalid_merge_origin"


def test_unresolved_findings_and_serialization_are_deterministic() -> None:
    finding = TopologyFinding(
        code="source-ambiguous",
        message="two physical interpretations remain",
        coordinates=(0, 1),
        unresolved=True,
    )
    topology = TableTopology(
        rows=1,
        columns=2,
        findings=(finding,),
        physical_cells=(PhysicalTableCell(0, 1, CellState.UNRESOLVED),),
    )
    first = topology.to_json()
    second = TableTopology(
        rows=1,
        columns=2,
        findings=(finding,),
        physical_cells=(PhysicalTableCell(0, 1, CellState.UNRESOLVED),),
    ).to_json()
    report = validate_table_topology(topology)

    assert first == second
    assert '"physical_cells"' in first
    assert '"state":"unresolved"' in first
    assert not report.valid
    assert len(report.unresolved) == 2


def test_native_table_topology_preserves_physical_source_observations(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from learning_platform.pipeline.document import table_topology as topology_module

    validation_statuses = []
    validate = topology_module.validate_table_topology

    def record_validation(topology: TableTopology) -> TopologyValidation:
        validation_statuses.append(topology.observation_status)
        return validate(topology)

    monkeypatch.setattr(topology_module, "validate_table_topology", record_validation)

    reference = SourceReference(
        document_id="doc-1",
        page_number=1,
        element_type="span",
        native_position=(0, 0, 0),
        extraction_id="page-1",
    )
    table = RawTable(
        row_count=1,
        column_count=2,
        detection_method="native-lines-strict",
        source_reference=SourceReference(
            document_id="doc-1",
            page_number=1,
            element_type="table",
            native_position=(0,),
            extraction_id="page-1",
        ),
        cells=(
            RawTableCell(
                row_index=0,
                column_index=0,
                bbox=(10.0, 10.0, 50.0, 30.0),
                extracted_text="left",
                raw_text="left",
                status="extracted",
                source_references=(reference,),
            ),
            RawTableCell(
                row_index=0,
                column_index=1,
                bbox=(50.0, 10.0, 90.0, 30.0),
                extracted_text="",
                raw_text="",
                status="empty_source_cell",
            ),
        ),
    )
    topology = topology_module.topology_from_native_table(table)
    assert topology.status == "valid"
    assert topology.observation_status == "native_observed"
    assert validation_statuses == ["native_observed"]
    assert [cell.state for cell in topology.physical_cells] == [
        CellState.OBSERVED_CONTENT,
        CellState.PHYSICAL_EMPTY,
    ]
    assert topology.physical_cells[0].source_references == (reference.stable_id,)
    assert topology.cells[0].provenance is ProvenanceKind.NATIVE
    assert topology.cells[0].merge_provenance is None
    assert topology.coordinate_dispositions == (
        (0, 0, "logical_cell"),
        (0, 1, "logical_cell"),
    )
    assert topology.physical_dispositions == (
        (0, 0, "observed_content"),
        (0, 1, "physical_empty"),
    )


def test_native_table_topology_rejects_missing_source_references(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from learning_platform.pipeline.document import table_topology as topology_module

    table = RawTable(
        row_count=1,
        column_count=1,
        detection_method="native-lines-strict",
        source_reference=SourceReference(
            document_id="doc-1",
            page_number=1,
            element_type="table",
            native_position=(0,),
            extraction_id="page-1",
        ),
        cells=(
            RawTableCell(
                row_index=0,
                column_index=0,
                extracted_text="observed text",
                status="extracted",
            ),
        ),
    )
    validation_statuses = []
    validate = topology_module.validate_table_topology

    def record_validation(topology: TableTopology) -> TopologyValidation:
        validation_statuses.append(topology.observation_status)
        return validate(topology)

    monkeypatch.setattr(topology_module, "validate_table_topology", record_validation)

    topology = topology_module.topology_from_native_table(table)
    codes = {finding.code for finding in topology.findings}

    assert validation_statuses == ["native_observed"]
    assert topology.status == "unresolved"
    assert "physical_cell_source_reference_missing" in codes
    assert "logical_cell_source_reference_missing" in codes


def test_native_table_topology_does_not_assert_compatibility_spans() -> None:
    from learning_platform.pipeline.document.table_topology import topology_from_native_table

    table = RawTable(
        row_count=1,
        column_count=2,
        detection_method="native-lines-strict",
        source_reference=SourceReference(
            document_id="doc-1",
            page_number=1,
            element_type="table",
            native_position=(0,),
            extraction_id="page-1",
        ),
        cells=(
            RawTableCell(row_index=0, column_index=0, status="extracted"),
            RawTableCell(row_index=0, column_index=1, status="extracted"),
        ),
    )
    topology = topology_from_native_table(table, compatibility_colspans=((0, 0, 2),))
    assert topology.status == "unresolved"
    assert topology.observation_status == "native_observed"
    assert any(f.code == "compatibility-spans-not-native" for f in topology.findings)
    assert all(cell.colspan == 1 for cell in topology.cells)


def test_attach_table_topologies_prefers_geometry_matched_native_table() -> None:
    from learning_platform.pipeline.document.models import Block, BlockKind, Column, PageLayout
    from learning_platform.pipeline.document.segment import _attach_table_topologies

    table_ref = SourceReference(
        document_id="doc-1",
        page_number=1,
        element_type="table",
        native_position=(0,),
        extraction_id="page-1",
    )
    cell_ref = SourceReference(
        document_id="doc-1",
        page_number=1,
        element_type="table_cell",
        native_position=(0, 0),
        extraction_id="page-1",
    )
    native = RawTable(
        bbox=(10.0, 10.0, 90.0, 50.0),
        row_count=1,
        column_count=2,
        detection_method="native-lines-strict",
        source_reference=table_ref,
        cells=(
            RawTableCell(
                row_index=0,
                column_index=0,
                raw_text="left",
                extracted_text="left",
                status="extracted",
                source_references=(cell_ref,),
            ),
            RawTableCell(
                row_index=0,
                column_index=1,
                raw_text="",
                extracted_text="",
                status="empty_source_cell",
            ),
        ),
    )
    block = Block(
        kind=BlockKind.TABLE,
        bbox=(10.0, 10.0, 90.0, 50.0),
        table_rows=1,
        table_cols=2,
        table_cells=[["left", ""]],
    )
    layout = PageLayout(
        page_no=1, width=100.0, height=100.0, columns=[Column(x0=0.0, x1=100.0, blocks=[block])]
    )
    _attach_table_topologies(layout, native_tables=(native,))
    assert block.table_topology["status"] == "valid"
    assert block.table_topology["observation_status"] == "native_observed"
    assert block.table_topology["physical_cells"][0]["source_references"] == [
        cell_ref.stable_id
    ]
    assert block.table_topology["cells"][0]["provenance"] == "native"


def test_native_reconciliation_revalidates_with_native_observation_status(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from dataclasses import replace

    from learning_platform.pipeline.document import table_topology as topology_module
    from learning_platform.pipeline.document.models import Block, BlockKind, Column, PageLayout
    from learning_platform.pipeline.document.segment import attach_table_topologies

    table_ref = SourceReference(
        document_id="doc-1",
        page_number=1,
        element_type="table",
        native_position=(0,),
        extraction_id="page-1",
    )
    cell_ref = SourceReference(
        document_id="doc-1",
        page_number=1,
        element_type="table_cell",
        native_position=(0, 0),
        extraction_id="page-1",
    )
    native = RawTable(
        bbox=(10.0, 10.0, 90.0, 50.0),
        row_count=1,
        column_count=1,
        detection_method="native-lines-strict",
        source_reference=table_ref,
        cells=(
            RawTableCell(
                row_index=0,
                column_index=0,
                extracted_text="value",
                status="extracted",
                source_references=(cell_ref,),
            ),
        ),
    )
    block = Block(
        kind=BlockKind.TABLE,
        bbox=(10.0, 10.0, 90.0, 50.0),
        table_rows=1,
        table_cols=1,
        table_cells=[["value"]],
    )
    layout = PageLayout(
        page_no=1,
        width=100.0,
        height=100.0,
        columns=[Column(x0=0.0, x1=100.0, blocks=[block])],
    )
    validation_statuses = []
    validate = topology_module.validate_table_topology
    reconcile = topology_module.reconcile_table_candidates

    def record_validation(topology: TableTopology) -> TopologyValidation:
        validation_statuses.append(topology.observation_status)
        return validate(topology)

    def reconcile_without_source_references(
        candidates: tuple[TableCandidateEvidence, ...],
        *,
        rows: int,
        columns: int,
        cells: tuple[LogicalTableCell, ...] = (),
        physical_cells: tuple[PhysicalTableCell, ...] = (),
    ) -> TableTopology:
        topology = reconcile(
            candidates,
            rows=rows,
            columns=columns,
            cells=cells,
            physical_cells=physical_cells,
        )
        return replace(
            topology,
            cells=tuple(replace(cell, source_references=()) for cell in topology.cells),
            physical_cells=tuple(
                replace(cell, source_references=()) for cell in topology.physical_cells
            ),
            observation_status="compatibility_projection",
        )

    monkeypatch.setattr(topology_module, "validate_table_topology", record_validation)
    monkeypatch.setattr(
        topology_module,
        "reconcile_table_candidates",
        reconcile_without_source_references,
    )

    attach_table_topologies(layout, native_tables=(native,))
    codes = {item["code"] for item in block.table_topology["findings"]}

    assert validation_statuses == [
        "native_observed",
        "compatibility_projection",
        "native_observed",
    ]
    assert block.table_topology["observation_status"] == "native_observed"
    assert block.table_topology["status"] == "unresolved"
    assert "physical_cell_source_reference_missing" in codes
    assert "logical_cell_source_reference_missing" in codes


def test_attach_table_topologies_covers_rowonly_groups() -> None:
    from learning_platform.pipeline.document.models import (
        Block,
        Column,
        PageLayout,
        RowonlyMatrixedGroup,
    )
    from learning_platform.pipeline.document.segment import _attach_table_topologies

    block = Block(
        bbox=(0.0, 0.0, 100.0, 30.0),
        rowonly_group=RowonlyMatrixedGroup(
            grid_rows=[0, 1],
            rows=["first", "second"],
        ),
    )
    layout = PageLayout(
        page_no=1,
        width=100.0,
        height=100.0,
        columns=[Column(x0=0.0, x1=100.0, blocks=[block])],
    )

    _attach_table_topologies(layout)

    assert block.table_topology["status"] == "valid"
    assert block.table_topology["rows"] == 2
    assert [cell["content"] for cell in block.table_topology["cells"]] == [
        "first",
        "second",
    ]


def test_attach_compatibility_topology_carries_line_source_evidence() -> None:
    from learning_platform.pipeline.document.models import (
        Block,
        BlockKind,
        Column,
        Line,
        PageLayout,
        Span,
        SpanProvenance,
    )
    from learning_platform.pipeline.document.segment import _attach_table_topologies

    block = Block(
        kind=BlockKind.TABLE,
        table_rows=1,
        table_cols=1,
        table_cells=[["observed"]],
        table_cell_lines=[
            [
                [
                    Line(
                        spans=[
                            Span(
                                text="observed",
                                bbox=(10.0, 20.0, 40.0, 30.0),
                                provenance=SpanProvenance(source_reference="doc/page/1/span/0"),
                            )
                        ],
                        bbox=(10.0, 20.0, 40.0, 30.0),
                    )
                ]
            ]
        ],
    )
    layout = PageLayout(
        page_no=1,
        width=100.0,
        height=100.0,
        columns=[Column(x0=0.0, x1=100.0, blocks=[block])],
    )

    _attach_table_topologies(layout)

    physical = block.table_topology["physical_cells"][0]
    logical = block.table_topology["cells"][0]
    assert physical["source_references"] == ["doc/page/1/span/0"]
    assert physical["bbox"] == [10.0, 20.0, 40.0, 30.0]
    assert logical["source_references"] == ["doc/page/1/span/0"]


def test_ambiguous_native_match_is_unresolved_at_emission_boundary() -> None:
    from learning_platform.pipeline.document.models import Block, BlockKind, Column, PageLayout
    from learning_platform.pipeline.document.segment import _attach_table_topologies

    def native(position: int) -> RawTable:
        return RawTable(
            bbox=(10.0, 10.0, 90.0, 50.0),
            row_count=1,
            column_count=1,
            detection_method="native-lines-strict",
            source_reference=SourceReference(
                document_id="doc-1",
                page_number=1,
                element_type="table",
                native_position=(position,),
                extraction_id=f"page-1-{position}",
            ),
            cells=(RawTableCell(row_index=0, column_index=0, status="extracted"),),
        )

    block = Block(
        kind=BlockKind.TABLE,
        bbox=(10.0, 10.0, 90.0, 50.0),
        table_rows=1,
        table_cols=1,
        table_cells=[["legacy"]],
    )
    layout = PageLayout(
        page_no=1,
        width=100.0,
        height=100.0,
        columns=[Column(x0=0.0, x1=100.0, blocks=[block])],
    )

    _attach_table_topologies(layout, native_tables=(native(0), native(1)))

    assert block.table_topology["status"] == "unresolved"
    assert block.table_topology["outcome"] == "unresolved"
    assert block.table_topology["observation_status"] == "ambiguous_native_match"
    assert _emit_table(block)["metadata"]["topology_outcome"] == "preserved_unresolved"


def test_public_and_compatibility_topology_attachers_are_equivalent() -> None:
    from learning_platform.pipeline.document.models import Block, BlockKind, Column, PageLayout
    from learning_platform.pipeline.document.segment import (
        _attach_table_topologies,
        attach_table_topologies,
    )

    def layout() -> PageLayout:
        return PageLayout(
            page_no=1,
            width=100.0,
            height=100.0,
            columns=[
                Column(
                    x0=0.0,
                    x1=100.0,
                    blocks=[
                        Block(
                            kind=BlockKind.TABLE,
                            table_rows=2,
                            table_cols=2,
                            table_cells=[["h1", "h2"], ["a", "b"]],
                            table_cell_spans=[(1, 0, 2)],
                        )
                    ],
                )
            ],
        )

    public = layout()
    compatibility = layout()
    attach_table_topologies(public)
    _attach_table_topologies(compatibility)

    assert public.columns[0].blocks[0].table_topology == (
        compatibility.columns[0].blocks[0].table_topology
    )


def test_immutable_candidate_and_boundary_evidence_serializes_deterministically() -> None:
    boundary = BoundaryEvidence(
        axis="x",
        coordinate=25,
        start=10,
        end=90,
        kind=EvidenceKind.TEXT_GUTTER,
        source_id="page/1/span/4",
        confidence=0.75,
    )
    candidate = TableCandidateEvidence(
        candidate_id="candidate-1",
        bbox=(10, 10, 90, 50),
        evidence=(boundary,),
        source_methods=("alignment", "alignment"),
        ambiguous=True,
    )

    assert candidate.source_methods == ("alignment",)
    assert candidate.bbox == (
        10.0,
        10.0,
        90.0,
        50.0,
    )
    assert boundary.kind is EvidenceKind.TEXT_GUTTER
    assert candidate.to_json() == candidate.to_json()
    assert '"source_id":"page/1/span/4"' in candidate.to_json()


def test_detector_observation_normalizes_to_immutable_candidate_evidence() -> None:
    candidate = candidate_from_observation(
        {
            "strategy": "text-alignment",
            "status": "proposed",
            "bbox": (0, 0, 100, 100),
            "boundary_evidence": [
                {
                    "axis": "y",
                    "coordinate": 50,
                    "start": 0,
                    "end": 100,
                    "kind": "row_band",
                    "confidence": 0.8,
                }
            ],
        }
    )

    assert candidate.candidate_id.startswith("text-alignment:")
    assert candidate.ambiguous
    assert candidate.evidence[0].kind is EvidenceKind.ROW_BAND


def test_source_assignments_and_obligations_are_validated() -> None:
    topology = TableTopology(
        rows=1,
        columns=2,
        physical_cells=(
            PhysicalTableCell(
                row=0,
                column=0,
                source_references=("source/a",),
            ),
            PhysicalTableCell(
                row=0,
                column=1,
                source_references=("source/b",),
            ),
        ),
        cells=(
            LogicalTableCell(row=0, column=0, source_references=("source/a",)),
            LogicalTableCell(row=0, column=1, source_references=("source/b",)),
        ),
        source_assignments=(("source/a", 0, 0), ("source/b", 0, 1)),
        ownership_dispositions=(("source/a", "owned"), ("source/b", "owned")),
        obligations=(("physical_observations", "satisfied"),),
    )

    validation = validate_table_topology(topology)

    assert validation.valid
    assert table_outcome(topology, validation) is TableOutcome.ACCEPTED


def test_duplicate_source_assignment_is_unresolved() -> None:
    topology = TableTopology(
        rows=1,
        columns=2,
        physical_cells=(
            PhysicalTableCell(row=0, column=0, source_references=("source/a",)),
            PhysicalTableCell(row=0, column=1, source_references=("source/a",)),
        ),
        source_assignments=(("source/a", 0, 0), ("source/a", 0, 1)),
        ownership_dispositions=(("source/a", "ambiguous"),),
    )

    validation = validate_table_topology(topology)

    assert not validation.valid
    assert any(item.code == "duplicate_source_assignment" for item in validation.findings)
    assert table_outcome(topology, validation) is TableOutcome.UNRESOLVED


def test_alignment_candidate_requires_independent_row_and_column_evidence() -> None:
    candidate = TableCandidateEvidence(
        candidate_id="borderless-1",
        bbox=(0, 0, 100, 100),
        source_methods=("alignment",),
        evidence=(
            BoundaryEvidence(
                axis="x",
                coordinate=50,
                start=0,
                end=100,
                kind=EvidenceKind.TEXT_GUTTER,
                confidence=0.9,
            ),
        ),
    )

    topology = reconcile_table_candidates((candidate,), rows=2, columns=2)

    assert topology.outcome is TableOutcome.UNRESOLVED
    assert any(item.code == "insufficient_alignment_evidence" for item in topology.findings)


def test_reconciled_hybrid_candidate_is_accepted() -> None:
    candidate = TableCandidateEvidence(
        candidate_id="hybrid-1",
        bbox=(0, 0, 100, 100),
        source_methods=("lattice", "alignment"),
        evidence=(
            BoundaryEvidence(
                axis="y",
                coordinate=50,
                start=0,
                end=100,
                kind=EvidenceKind.ROW_BAND,
                confidence=1.0,
            ),
            BoundaryEvidence(
                axis="x",
                coordinate=50,
                start=0,
                end=100,
                kind=EvidenceKind.TEXT_GUTTER,
                confidence=0.8,
            ),
        ),
    )

    topology = reconcile_table_candidates((candidate,), rows=2, columns=2)

    assert topology.status == "valid"
    assert topology.outcome is TableOutcome.ACCEPTED
    assert topology.candidate_id == "hybrid-1"


def test_table_candidate_budget_produces_resource_unsafe_topology() -> None:
    from learning_platform.pipeline.document.models import Block, BlockKind, Column, PageLayout
    from learning_platform.pipeline.document.segment import attach_table_topologies

    block = Block(
        kind=BlockKind.TABLE,
        table_rows=1,
        table_cols=1,
        table_cells=[["value"]],
    )
    layout = PageLayout(
        page_no=1,
        width=100.0,
        height=100.0,
        table_candidate_observations=[
            {"strategy": "one", "status": "accepted", "bbox": (0, 0, 10, 10)},
            {"strategy": "two", "status": "accepted", "bbox": (0, 0, 10, 10)},
        ],
        table_reconstruction_limits={"max_candidates": 1},
        columns=[Column(x0=0.0, x1=100.0, blocks=[block])],
    )

    attach_table_topologies(layout)

    assert block.table_topology["status"] == "resource_unsafe"
    assert block.table_topology["outcome"] == "resource_unsafe"
    assert block.table_topology["findings"][0]["details"]["limit"] == "max_candidates"


def test_native_topology_validates_extraction_content_and_confidence_dimensions() -> None:
    topology = TableTopology(
        rows=1,
        columns=1,
        observation_status="native_observed",
        physical_cells=(
            PhysicalTableCell(
                row=0,
                column=0,
                state=CellState.EXTRACTION_FAILED,
                content=None,
                source_references=(),
            ),
        ),
        cells=(
            LogicalTableCell(
                row=0,
                column=0,
                state=CellState.OBSERVED_CONTENT,
                content=None,
                confidence=1.2,
                physical_cells=((0, 0),),
                source_references=(),
                provenance=ProvenanceKind.NATIVE,
            ),
        ),
    )

    validation = validate_table_topology(topology)
    codes = {finding.code for finding in validation.findings}

    assert not validation.valid
    assert "physical_cell_extraction_failed" in codes
    assert "logical_cell_content_missing" in codes
    assert "logical_cell_confidence_invalid" in codes
    assert "logical_cell_source_reference_missing" in codes
