"""Table ownership + lattice fence for math assembly.

Ownership: lines centered inside a ruled lattice belong to the table
subtree and never enter flow equation assembly (the fold claims them).
Fence: of the lines that do enter, no union may cross lattice row walls
— same table different rows, or different tables, never merge.
"""

from types import SimpleNamespace

from learning_platform.pipeline.document import resolve as resolve_mod
from learning_platform.pipeline.document.models import (
    Block,
    BlockKind,
    Column,
    Line,
    PageLayout,
    Span,
)


def _ln(text, x0, y0, x1, y1):
    return Line(spans=[Span(text=text, bbox=(x0, y0, x1, y1), size=12.0)],
                bbox=(x0, y0, x1, y1), bullet="none", is_display_math=True)


def _layout(lines):
    lns = [_ln(t, *b) for t, b in lines]
    x0 = min(b[0] for _, b in lines)
    y0 = min(b[1] for _, b in lines)
    x1 = max(b[2] for _, b in lines)
    y1 = max(b[3] for _, b in lines)
    return PageLayout(
        page_no=1, width=612.0, height=792.0,
        columns=[Column(x0=0.0, x1=612.0, blocks=[
            Block(kind=BlockKind.PROSE, lines=lns, bbox=(x0, y0, x1, y1))])])


def _flow_lines(layout):
    return [ln for b in layout.blocks_in_order() for ln in b.lines]


def _two_row_regions():
    rows = [SimpleNamespace(bbox=(90.0, 99.0, 300.0, 113.0)),
            SimpleNamespace(bbox=(90.0, 113.0, 300.0, 127.0))]
    return [{"bbox": (90.0, 95.0, 300.0, 130.0),
             "table": SimpleNamespace(rows=rows)}]


def test_cross_row_pair_does_not_merge() -> None:
    """Stacked 'y = mx' / '+ b' across two lattice rows stays two lines."""
    layout = _layout([("y = mx", (100.0, 100.0, 200.0, 112.0)),
                      ("+ b", (100.0, 114.0, 200.0, 126.0))])
    resolve_mod._merge_math_groups(layout, _two_row_regions())
    texts = sorted(ln.text for ln in _flow_lines(layout))
    assert texts == ["+ b", "y = mx"]


def test_same_row_table_lines_left_for_fold() -> None:
    """In-table lines never enter flow assembly, even unmergeable alone.

    Ownership preempts: both lines stay separate in flow for the fold to
    claim (single owner), instead of merging into a cross-cell equation.
    """
    rows = [SimpleNamespace(bbox=(90.0, 99.0, 300.0, 130.0))]
    regions = [{"bbox": (90.0, 95.0, 300.0, 132.0),
                "table": SimpleNamespace(rows=rows)}]
    layout = _layout([("y = mx", (100.0, 100.0, 200.0, 112.0)),
                      ("+ b", (100.0, 114.0, 200.0, 126.0))])
    resolve_mod._merge_math_groups(layout, regions)
    assert len(_flow_lines(layout)) == 2


def test_fence_blocks_borderline_cross_row() -> None:
    """Edge-hugging lines (inside the 1pt ownership inset) still obey walls.

    Centers within 1pt of the region edge are not owned, so they enter the
    union loop — the fence must block their cross-row merge.
    """
    rows = [SimpleNamespace(bbox=(90.0, 99.0, 300.0, 113.0)),
            SimpleNamespace(bbox=(90.0, 113.0, 300.0, 127.0))]
    regions = [{"bbox": (90.0, 95.0, 300.0, 130.0),
                "table": SimpleNamespace(rows=rows)}]
    # cx=90.5: inside the region, outside the 1pt ownership inset.
    layout = _layout([("y = mx", (88.0, 100.0, 93.0, 112.0)),
                      ("+ b", (88.0, 114.0, 93.0, 126.0))])
    resolve_mod._merge_math_groups(layout, regions)
    assert len(_flow_lines(layout)) == 2


def test_fence_allows_borderline_same_row() -> None:
    """Same edge geometry, same row: the merge proceeds (fence is narrow)."""
    rows = [SimpleNamespace(bbox=(90.0, 99.0, 300.0, 113.0)),
            SimpleNamespace(bbox=(90.0, 113.0, 300.0, 127.0))]
    regions = [{"bbox": (90.0, 95.0, 300.0, 130.0),
                "table": SimpleNamespace(rows=rows)}]
    layout = _layout([("y = mx", (88.0, 100.0, 93.0, 112.0)),
                      ("+ b", (88.0, 104.0, 93.0, 116.0))])
    resolve_mod._merge_math_groups(layout, regions)
    assert len(_flow_lines(layout)) == 1


def test_outside_region_merges_as_before() -> None:
    """Identical geometry outside any lattice merges (legacy behavior)."""
    layout = _layout([("y = mx", (400.0, 100.0, 500.0, 112.0)),
                      ("+ b", (400.0, 114.0, 500.0, 126.0))])
    resolve_mod._merge_math_groups(layout, _two_row_regions())
    lines = _flow_lines(layout)
    assert len(lines) == 1


def test_no_regions_merges_as_before() -> None:
    """regions=None preserves today's behavior exactly."""
    layout = _layout([("y = mx", (100.0, 100.0, 200.0, 112.0)),
                      ("+ b", (100.0, 114.0, 200.0, 126.0))])
    resolve_mod._merge_math_groups(layout)
    assert len(_flow_lines(layout)) == 1


def test_table_owned_lines_skip_assembly() -> None:
    """Lines centered inside the lattice never enter the merge at all."""
    layout = _layout([("y = mx", (100.0, 100.0, 200.0, 112.0)),
                      ("+ b", (100.0, 104.0, 200.0, 116.0))])
    # Same y-band: without ownership these band-merge into one line.
    resolve_mod._merge_math_groups(layout, None)
    assert len(_flow_lines(layout)) == 1
    layout2 = _layout([("y = mx", (100.0, 100.0, 200.0, 112.0)),
                       ("+ b", (100.0, 104.0, 200.0, 116.0))])
    resolve_mod._merge_math_groups(layout2, _two_row_regions())
    assert len(_flow_lines(layout2)) == 2


def test_cross_table_pair_does_not_merge() -> None:
    """Lines from two separate lattices never merge."""
    rows_a = [SimpleNamespace(bbox=(90.0, 99.0, 300.0, 113.0))]
    rows_b = [SimpleNamespace(bbox=(90.0, 200.0, 300.0, 214.0))]
    regions = [{"bbox": (90.0, 95.0, 300.0, 115.0),
                "table": SimpleNamespace(rows=rows_a)},
               {"bbox": (90.0, 196.0, 300.0, 216.0),
                "table": SimpleNamespace(rows=rows_b)}]
    layout = _layout([("y = mx", (100.0, 100.0, 200.0, 112.0)),
                      ("+ b", (100.0, 202.0, 200.0, 214.0))])
    resolve_mod._merge_math_groups(layout, regions)
    assert len(_flow_lines(layout)) == 2
