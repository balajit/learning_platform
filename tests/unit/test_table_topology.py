"""Focused tests for the additive table topology foundation."""

from learning_platform.pipeline.document.table_topology import (
    CellState,
    LogicalTableCell,
    MergeProvenance,
    PhysicalTableCell,
    ProvenanceKind,
    TableTopology,
    TopologyFinding,
    validate_table_topology,
)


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
