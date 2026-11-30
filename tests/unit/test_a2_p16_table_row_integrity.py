"""Regression coverage for matrixed row ownership on the a2_p16 fixture."""

from __future__ import annotations

import sys

import fitz

sys.path.insert(0, "src")

from learning_platform.pipeline.document.detect import detect_page  # noqa: E402
from learning_platform.pipeline.document.emit import emit_nodes  # noqa: E402
from learning_platform.pipeline.document.models import BlockKind  # noqa: E402
from learning_platform.pipeline.document.resolve import resolve_page  # noqa: E402
from learning_platform.pipeline.document.segment import (  # noqa: E402
    clear_furniture_cache,
    segment_page,
)


FIXTURE = "tests/unit/fixtures/pdfs/a2_p16.pdf"


def _extract():
    clear_furniture_cache()
    document = fitz.open(FIXTURE)
    try:
        page = document[0]
        layout = segment_page(page)
        detect_page(layout, page)
        layout = resolve_page(layout, page)
        return layout, emit_nodes(layout)
    finally:
        document.close()


def _cell_text(cell: dict) -> str:
    return "".join(
        str(part.get("text", ""))
        for part in cell.get("content", [])
        if isinstance(part, dict)
    ).strip()


def _table_rows(node: dict) -> list[list[str]]:
    return [
        [_cell_text(cell) for cell in row.get("cells", [])]
        for row in node.get("content", {}).get("rows", [])
    ]


def _matrixed(layout, y0: float, y1: float):
    for block in layout.blocks_in_order():
        if block.kind != BlockKind.MATRIXED_GROUP:
            continue
        if y0 <= block.bbox[1] <= y1:
            return block
    raise AssertionError(f"matrixed table not found in y range {y0}, {y1}")


def _canonical_table(nodes: list[dict], y0: float, y1: float) -> dict:
    for node in nodes:
        if node.get("content", {}).get("type") != "table":
            continue
        bbox = node.get("bbox", {}) or {}
        if y0 <= float(bbox.get("y", 0.0)) <= y1:
            return node
    raise AssertionError(f"canonical table not found in y range {y0}, {y1}")


def test_dd_and_ff_retain_rows_and_source_line_ownership():
    layout, nodes = _extract()
    dd = _matrixed(layout, 80.0, 190.0)
    ff = _matrixed(layout, 215.0, 310.0)

    for block, expected_rows, expected_columns in ((dd, 7, 3), (ff, 6, 2)):
        group = block.matrixed_group
        line_rows = [int(line.grid_row) for line in block.lines]
        assert len(group.grid_rows) == expected_rows
        assert len(group.x_bands) == expected_columns
        assert line_rows
        assert sorted(set(line_rows)) == list(group.grid_rows)
        assert all(row in group.grid_rows for row in line_rows)
        source_keys = [
            (
                line.text.strip(),
                tuple(round(float(value), 3) for value in line.bbox),
                int(line.grid_row),
                int(line.grid_col),
            )
            for line in block.lines
        ]
        assert len(source_keys) == len(set(source_keys))

    dd_rows = _table_rows(_canonical_table(nodes, 80.0, 190.0))
    ff_rows = _table_rows(_canonical_table(nodes, 215.0, 310.0))
    assert len(dd_rows) == 7
    assert len(ff_rows) == 6
    assert dd_rows[0] == ["Name", "Notation", "Symbol"]
    assert dd_rows[1][0] == "alpha particle"
    assert dd_rows[-1][0] == "positron"
    assert ff_rows[0] == ["Constant", "Value"]
    assert ff_rows[-1][0] == "Curie (Ci)"

    assert sum(row[0] == "positron" for row in dd_rows) == 1
    assert sum(row[0] == "Curie (Ci)" for row in ff_rows) == 1


def test_ee_and_graph_remain_present_on_the_multi_table_page():
    layout, nodes = _extract()
    ee = [
        block for block in layout.blocks_in_order()
        if block.kind == BlockKind.TABLE and abs(block.bbox[0] - 344.6) < 3.0
    ]
    figures = [
        node for node in nodes
        if node.get("content", {}).get("type") == "figure"
    ]
    assert len(ee) == 1
    assert (ee[0].table_rows, ee[0].table_cols) == (3, 3)
    assert len(figures) == 1


def test_tables_are_independent_even_when_page_grid_ids_are_reused():
    layout, _ = _extract()
    dd = _matrixed(layout, 80.0, 190.0)
    ff = _matrixed(layout, 215.0, 310.0)
    dd_rows = {int(line.grid_row) for line in dd.lines}
    ff_rows = {int(line.grid_row) for line in ff.lines}
    assert dd_rows & ff_rows
    assert {id(line) for line in dd.lines}.isdisjoint(
        {id(line) for line in ff.lines}
    )
    assert dd.bbox[3] < ff.bbox[1]


def test_two_tier_header_pre_row_mapping_remains_available():
    """The compatibility pre-row rule remains for a real split header."""
    from types import SimpleNamespace

    from learning_platform.pipeline.document.emit import _typed_table_rows
    from learning_platform.pipeline.document.models import Line, PageLayout, Span

    def line(text: str, row: int, x0: float) -> Line:
        span = Span(
            text=text,
            bbox=(x0, 10.0 + row * 10.0, x0 + 5.0, 18.0 + row * 10.0),
            font="Arial",
            size=9.0,
        )
        return Line(spans=[span], bbox=span.bbox, grid_row=row, grid_col=0)

    block = SimpleNamespace(
        lines=[line("Desired", 0, 0.0), line("Quantity", 1, 0.0), line("value", 2, 0.0)],
    )
    rows, _unresolved = _typed_table_rows(
        PageLayout(),
        block,
        [["Desired Quantity"], ["value"]],
        [(0.0, 20.0)],
        [1, 2],
        [(10.0, 20.0), (20.0, 30.0)],
    )
    assert len(rows) == 2
    header_text = "".join(
        part["text"] for part in rows[0]["cells"][0]["content"]
    )
    data_text = "".join(
        part["text"] for part in rows[1]["cells"][0]["content"]
    )
    assert "Desired" in header_text
    assert "Quantity" in header_text
    assert "value" in data_text
