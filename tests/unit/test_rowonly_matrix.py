"""RowonlyMatrixedGroup: single-column row stacks with no stable x-bands.

TOC entries, quantity columns, stacked labels — stub rows in one grid
column over contiguous grid rows become a 1-column table. No ruled
lattice required and none inferred.
"""

from learning_platform.pipeline.document import emit as emit_mod
from learning_platform.pipeline.document import segment as segment_mod
from learning_platform.pipeline.document.models import (
    Block,
    BlockKind,
    Column,
    Line,
    PageLayout,
    RowonlyMatrixedGroup,
    Span,
)


def _ln(text, x0, y0, x1, y1, row, col=0, math=False, bullet="none"):
    return Line(
        spans=[Span(text=text, bbox=(x0, y0, x1, y1), size=12.0)],
        bbox=(x0, y0, x1, y1),
        bullet=bullet,
        is_display_math=math,
        grid_col=col,
        grid_row=row,
    )


def _group(lines, regions=None, art=(), med_h=12.0):
    return segment_mod._rowonly_groups(lines, regions or [], list(art), med_h)


def _stub_rows(n=4, col=0, row0=3):
    return [
        (_ln(f"item {i}", 100.0, 100.0 + i * 14.0, 180.0, 112.0 + i * 14.0, row0 + i, col))
        for i in range(n)
    ]


def _wrap_lines(texts, x0=392.0, y0=388.0, w=110.0, col=2, row0=10):
    lines = []
    for i, t in enumerate(texts):
        lines.append(_ln(t, x0, y0 + i * 14.0, x0 + w, y0 + i * 14.0 + 12.0, row0 + i, col))
    return lines


def test_wrap_paragraph_never_groups() -> None:
    # 02b definition aside: one paragraph chopped into short lines.
    # Carry-word tails + lowercase continuations = wrap, not a stack.
    lines = _wrap_lines(
        [
            "A requirement that",
            "something happens, with",
            "the threat of a penalty or",
            "punishment if the law is",
        ]
    )
    assert _group(lines) == []


def test_wrap_with_terminal_period_never_groups() -> None:
    lines = _wrap_lines(["An exact duplicate of", "something at a smaller", "scale."])
    assert _group(lines) == []


def test_mid_sentence_aside_never_groups() -> None:
    # 02f body aside ending mid-sentence ('i.e.,'): flow, not a table.
    lines = _wrap_lines(
        [
            "measurements are expected to",
            "fall within one standard",
            "deviation of the mean, i.e.,",
        ],
        x0=144.0,
        y0=500.0,
    )
    assert _group(lines) == []


def test_scattered_margin_notes_never_group() -> None:
    # 01d glue: lines from different blocks at wildly different x.
    lines = [
        _ln("t", 304.0, 100.0, 310.0, 112.0, 10, 2),
        _ln("(Given & Unknown)", 140.0, 114.0, 230.0, 126.0, 11, 2),
        _ln("Find Equation", 123.0, 128.0, 204.0, 140.0, 12, 2),
    ]
    assert _group(lines) == []


def test_lowercase_noun_stack_survives() -> None:
    # A2 quantity column: lowercase nouns are values, not continuations
    # (no carry-word tail precedes them).
    lines = _wrap_lines(["angle", "area", "volume", "time"], x0=82.0, y0=200.0)
    groups = _group(lines)
    assert len(groups) == 1
    assert [ln.text for ln in groups[0][1]] == ["angle", "area", "volume", "time"]


def test_single_letter_symbols_survive() -> None:
    # Whole-line single letters are variables ('a' the variable, not the
    # article): the carry test requires a longer tail line.
    lines = _wrap_lines(["k", "Q", "W"], x0=244.0, y0=300.0)
    assert len(_group(lines)) == 1


def test_comma_list_with_digit_continuation_survives() -> None:
    # Trailing comma only cuts into lowercase prose; digits stay stacked.
    lines = _wrap_lines(["3, 5, 8,", "14", "10"], x0=483.0, y0=400.0)
    assert len(_group(lines)) == 1


def test_two_lane_symbol_unit_stack_survives() -> None:
    # A2 p3 shape: symbols in one lane, units in another. Two reused
    # lanes across three rows is a stack, not debris.
    lines = [
        _ln("volt", 317.0, 100.0, 333.0, 112.0, 10, 1),
        _ln("eps", 246.0, 114.0, 252.0, 126.0, 11, 1),
        _ln("R", 245.0, 128.0, 252.0, 140.0, 12, 1),
    ]
    assert len(_group(lines)) == 1


def test_four_stub_rows_group() -> None:
    lines = _stub_rows(4)
    groups = _group(lines)
    assert len(groups) == 1
    grp, glines = groups[0]
    assert isinstance(grp, RowonlyMatrixedGroup)
    assert grp.n_rows == 4
    assert [ln.text for ln in glines] == [f"item {i}" for i in range(4)]
    assert grp.grid_rows == [3, 4, 5, 6]


def test_min_rows_boundary() -> None:
    assert _group(_stub_rows(2)) == []
    assert len(_group(_stub_rows(3))) == 1


def test_two_columns_group_independently() -> None:
    lines = _stub_rows(4, col=0) + _stub_rows(4, col=1)
    for i, ln in enumerate(lines[4:]):
        ln.bbox = (300.0, 100.0 + i * 14.0, 380.0, 112.0 + i * 14.0)
        for sp in ln.spans:
            sp.bbox = ln.bbox
    # Two x-bands: one row-group per column (matrixed needs 3+ cols).
    groups = _group(lines)
    assert len(groups) == 2
    assert {g.grid_rows[0] for g, _ in groups} == {3}


def test_sentence_breaks_run() -> None:
    lines = (
        _stub_rows(2)
        + [_ln("This is a full sentence here.", 100.0, 128.0, 200.0, 140.0, 5, 0)]
        + _stub_rows(2)
    )
    for i, ln in enumerate(lines[3:]):
        ln.bbox = (100.0, 142.0 + i * 14.0, 180.0, 154.0 + i * 14.0)
        for sp in ln.spans:
            sp.bbox = ln.bbox
    assert _group(lines) == []


def test_math_lines_excluded() -> None:
    lines = _stub_rows(2) + [_ln("v_ave", 100.0, 128.0, 160.0, 140.0, 5, 0, math=True)]
    lines += _stub_rows(1)
    assert _group(lines) == []


def test_table_region_vetoes() -> None:
    lines = _stub_rows(4)
    regions = [{"bbox": (50.0, 90.0, 400.0, 400.0)}]
    assert _group(lines, regions=regions) == []


def test_art_overlap_excluded() -> None:
    lines = _stub_rows(4)
    art = [(50.0, 90.0, 400.0, 400.0)]
    assert _group(lines, art=art) == []


def test_emit_rowonly_keeps_all_rows_in_body() -> None:
    cells = [["alpha"], ["beta"], ["gamma"]]
    grp = RowonlyMatrixedGroup(
        bbox=(0.0, 0.0, 100.0, 40.0),
        grid_rows=[3, 4, 5],
        row_bands=[(0.0, 10.0), (10.0, 20.0), (20.0, 30.0)],
        rows=["alpha", "beta", "gamma"],
    )
    blk = Block(
        kind=BlockKind.TABLE,
        lines=[],
        bbox=(0.0, 0.0, 100.0, 40.0),
        table_rows=3,
        table_cols=1,
        table_cells=cells,
        rowonly_group=grp,
    )
    layout = PageLayout(
        page_no=1, width=612.0, height=792.0, columns=[Column(x0=0.0, x1=612.0, blocks=[blk])]
    )
    nodes = emit_mod.emit_nodes(layout)
    assert len(nodes) == 1
    content = nodes[0]["content"]
    assert content["type"] == "table"
    assert content["headers"] == []
    assert len(content["rows"]) == 3
    assert content["rows"][0]["cells"][0]["content"][0]["text"] == "alpha"


def test_emit_lattice_keeps_header_row() -> None:
    blk = Block(
        kind=BlockKind.TABLE,
        lines=[],
        bbox=(0.0, 0.0, 100.0, 40.0),
        table_rows=2,
        table_cols=1,
        table_cells=[["H"], ["b"]],
    )
    layout = PageLayout(
        page_no=1, width=612.0, height=792.0, columns=[Column(x0=0.0, x1=612.0, blocks=[blk])]
    )
    nodes = emit_mod.emit_nodes(layout)
    assert nodes[0]["content"]["headers"] == ["H"]
    assert len(nodes[0]["content"]["rows"]) == 1


def test_rule_cross_or_branch() -> None:
    from learning_platform.pipeline.document import segment as seg

    box = (0.0, 0.0, 200.0, 100.0)
    # Classic 1H x 1V cross still fires.
    assert seg._rule_cross_verified(box, [(0.0, 50.0, 200.0, 1.0)], [(100.0, 0.0, 100.0, 1.0)])
    # Two full horizontals, no vertical at all: new OR arm fires.
    assert seg._rule_cross_verified(box, [(0.0, 30.0, 200.0, 1.0), (0.0, 70.0, 200.0, 1.0)], [])
    # Single horizontal alone: still nothing.
    assert not seg._rule_cross_verified(box, [(0.0, 50.0, 200.0, 1.0)], [])


def test_rowonly_end_to_end_single_column(tmp_path) -> None:
    import pymupdf as fitz

    pdf = str(tmp_path / "rows.pdf")
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    y = 200.0
    for word in ["alpha one", "beta two", "gamma three", "delta four"]:
        page.insert_text((72.0, y), word, fontsize=12)
        y += 16.0
    doc.save(pdf)
    doc.close()

    segment_mod.clear_furniture_cache()
    doc = fitz.open(pdf)
    try:
        layout = segment_mod.segment_page(doc[0])
    finally:
        doc.close()
    tables = [
        b
        for b in layout.blocks_in_order()
        if b.kind == BlockKind.TABLE and getattr(b, "rowonly_group", None) is not None
    ]
    assert len(tables) >= 1
    assert sum(t.table_rows for t in tables) >= 3
    # Single ownership: grouped lines appear nowhere else.
    grouped = {id(ln) for t in tables for ln in t.lines}
    for b in layout.blocks_in_order():
        if b.kind == BlockKind.TABLE and getattr(b, "rowonly_group", None) is not None:
            continue
        assert not any(id(ln) in grouped for ln in b.lines)
