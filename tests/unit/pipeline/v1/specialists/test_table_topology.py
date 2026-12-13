from __future__ import annotations

from learning_platform.models.v1.document import NativeObjectRecord, SourceAddress
from learning_platform.pipeline.v1.specialists.tables.reconstruction import (
    _edge_support,
    _line_segments,
    _row_slots,
)


def _available(value):
    return {"status": "available", "value": value}


def test_native_row_slots_preserve_missing_empty_and_merged_positions() -> None:
    table = {
        "rows": _available([
            {"cells": _available([(0, 0, 10, 10), None, "invalid-bounds"])},
            {"cells": _available([None, None, (30, 10, 40, 20)])},
        ]),
        "placements": {
            "status": "available",
            "rows": [
                [
                    {"status": "available",
                     "rowspan": _available(2), "colspan": _available(2)},
                    {"status": "empty_slot"},
                    {"status": "available",
                     "rowspan": _available(1), "colspan": _available(1)},
                ],
                [
                    {"status": "empty_slot"},
                    {"status": "empty_slot"},
                    {"status": "available",
                     "rowspan": _available(1), "colspan": _available(1)},
                ],
            ],
        },
    }

    rows = _row_slots(
        attempt_id="attempt", candidate_id="candidate", table_index=0,
        raw_table=table,
    )

    assert [slot.state for slot in rows[0]] == [
        "geometry", "covered_by_span", "empty_geometry",
    ]
    assert rows[0][0].row_span == 2
    assert rows[0][0].column_span == 2
    assert [slot.state for slot in rows[1]] == [
        "covered_by_span", "covered_by_span", "geometry",
    ]
    assert rows[0][2].source_cell_index == 2
    assert rows[1][2].source_cell_index == 5


def test_table_boundary_edges_are_supported_independently() -> None:
    segments = (
        ("top-source", (0, 0), (100, 0)),
        ("right-source", (100, 0), (100, 50)),
        ("bottom-source", (0, 50), (100, 50)),
        ("left-source", (0, 0), (0, 50)),
    )

    support = _edge_support((0, 0, 100, 50), segments)

    assert {item.edge for item in support} == {"top", "right", "bottom", "left"}
    assert all(item.status == "supported" for item in support)
    assert {item.source_ids[0] for item in support} == {
        "top-source", "right-source", "bottom-source", "left-source",
    }


def test_rectangle_drawing_is_independent_support_for_each_table_edge() -> None:
    drawing = NativeObjectRecord(
        kind="drawing",
        page_number=1,
        source_address=SourceAddress(
            provider="pymupdf", document_id="doc", page_number=1,
            element_type="drawing", native_position=(0,), stable_id="drawing-0",
        ),
        payload={"items": [["re", [0, 0, 100, 50], None]]},
    )

    support = _edge_support((0, 0, 100, 50), _line_segments((drawing,)))

    assert all(item.status == "supported" for item in support)
    assert all(item.coverage_ratio == 1.0 for item in support)


def test_partial_rule_support_is_not_misreported_as_a_complete_edge() -> None:
    support = _edge_support(
        (0, 0, 100, 50),
        (("short-top-rule", (0, 0), (30, 0)),),
    )
    by_edge = {item.edge: item for item in support}

    assert by_edge["top"].status == "partially_supported"
    assert by_edge["top"].coverage_ratio == 0.3
    assert by_edge["right"].status == "native_candidate_only"
