"""Workspace-box inference is based on available gap size."""

from __future__ import annotations

import pytest

from learning_platform.pipeline.document.emit import _insert_workspace_boxes
from learning_platform.pipeline.document.models import PageLayout


@pytest.mark.parametrize(
    ("table_regions", "expected_workspace_count"),
    [
        ([], 1),
        ([{"bbox": (0.0, 0.0, 100.0, 100.0)}], 1),
        ([{"bbox": (0.0, 0.0, 100.0, 11.29)}], 1),
        ([{"bbox": (100.0, 0.0, 200.0, 100.0)}], 1),
    ],
    ids=["ordinary-gap", "gap-inside-table", "table-edge-overlap", "table-in-other-column"],
)
def test_workspace_boxes_follow_gap_size_independent_of_table_bounds(
    table_regions: list[dict[str, object]], expected_workspace_count: int
) -> None:
    layout = PageLayout(page_no=1, height=200.0, grid_med_h=10.0, table_regions=table_regions)
    nodes = [
        {
            "id": "before",
            "content": {"type": "paragraph"},
            "bbox": {"x": 10.0, "y": 0.0, "width": 20.0, "height": 10.0},
            "page": 1,
            "seq": 0,
            "column_no": 0,
            "metadata": {},
        },
        {
            "id": "after",
            "content": {"type": "paragraph"},
            "bbox": {"x": 10.0, "y": 50.0, "width": 20.0, "height": 10.0},
            "page": 1,
            "seq": 1,
            "column_no": 0,
            "metadata": {},
        },
    ]

    _insert_workspace_boxes(layout, nodes)

    workspace_boxes = [
        node for node in nodes if (node.get("content") or {}).get("type") == "form_area"
    ]
    assert len(workspace_boxes) == expected_workspace_count


def test_figure_to_footer_gap_can_be_used_as_workspace_for_notes() -> None:
    layout = PageLayout(page_no=1, height=200.0, grid_med_h=10.0)
    nodes = [
        {
            "id": "before",
            "content": {"type": "figure"},
            "bbox": {"x": 10.0, "y": 100.0, "width": 20.0, "height": 10.0},
            "page": 1,
            "seq": 0,
            "column_no": 0,
            "metadata": {},
        },
        {
            "id": "footer",
            "content": {"type": "heading"},
            "bbox": {"x": 10.0, "y": 160.0, "width": 20.0, "height": 10.0},
            "page": 1,
            "seq": 1,
            "column_no": 0,
            "metadata": {},
        },
    ]

    _insert_workspace_boxes(layout, nodes)

    assert [node for node in nodes if (node.get("content") or {}).get("type") == "form_area"]
