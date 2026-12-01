"""Census band roles are document-based: no fixed page coordinates.

CHECK 132-156 and MIXED_SPLIT 130 were measurements of one Cornell
page baked in as constants. Body = most ink among eligible bands;
mixed = starts spanning the detected rail edge. Each behavior is
pinned at two scales: the same layout at 1x and 2x must get the same
roles. A hardcoded point cannot do that (it fires at one scale and
misses at the other); a page-derived rule can.
"""

from learning_platform.pipeline.document.models import (
    Block,
    BlockKind,
    Column,
    Line,
    PageCensus,
    PageLayout,
    Span,
)
from learning_platform.pipeline.document.segment import _finish_census


def _ln(x0: float, y0: float, text: str = "body text here") -> Line:
    box = (x0, y0, x0 + 60.0, y0 + 11.0)
    return Line(spans=[Span(text=text, bbox=box, size=11.0)], bbox=box)


def _col(x0: float, x1: float, starts: list[float], y0: float = 100.0) -> Column:
    lines = [_ln(x, y0 + i * 14.0) for i, x in enumerate(starts)]
    return Column(x0=x0, x1=x1, blocks=[Block(kind=BlockKind.PROSE, lines=lines)])


def _layout(width: float, cols: list[Column]) -> PageLayout:
    return PageLayout(
        page_no=1,
        width=width,
        height=842.0,
        grid_med_h=11.0,
        columns=cols,
        census=PageCensus(),
    )


def _roles(width: float, bands: list[tuple]) -> list[str]:
    cols = [_col(x0, x1, starts) for x0, x1, starts in bands]
    layout = _layout(width, cols)
    _finish_census(layout, [], [])
    assert layout.census is not None
    return list(layout.census.band_roles)


def test_body_is_most_ink_not_check_window() -> None:
    # Rail (54,132) holds 2 lines; band A starts at 140 (inside the old
    # 132-156 window) with 3 lines; band B starts at 60 (outside it)
    # with 8 lines. Document-based: most ink wins → B is body, at any
    # scale. The hardcoded window picks A at 1x.
    bands_1x = [
        (54.0, 132.0, [60.0, 60.0]),
        (140.0, 230.0, [145.0, 145.0, 145.0]),
        (60.0, 200.0, [65.0] * 8),
    ]
    roles = _roles(595.0, bands_1x)
    assert roles[0] == "rail"
    assert roles[2] == "body"
    assert roles[1] != "body"


def test_body_same_at_double_scale() -> None:
    # Identical layout at 2x on a 2x-wide page: the old window (140*2 =
    # 280, outside 132-156) silently changes its answer to B while 1x
    # says A. Document-based says B at both.
    bands_2x = [
        (108.0, 264.0, [120.0, 120.0]),
        (280.0, 460.0, [290.0, 290.0, 290.0]),
        (120.0, 400.0, [130.0] * 8),
    ]
    roles = _roles(1190.0, bands_2x)
    assert roles[0] == "rail"
    assert roles[2] == "body"
    assert roles[1] != "body"


def test_mixed_spans_detected_rail_edge() -> None:
    # Rail band (40,100); a glued band carries starts on both sides of
    # the rail's right edge (50 and 120). Document-based: mixed. The
    # hardcoded 130 splits them as unexplained at 1x.
    bands_1x = [
        (40.0, 100.0, [45.0, 45.0]),
        (40.0, 190.0, [50.0, 50.0, 120.0, 120.0]),
    ]
    roles = _roles(595.0, bands_1x)
    assert roles[0] == "rail"
    assert roles[1] == "mixed"


def test_mixed_same_at_double_scale() -> None:
    # Same glue at 2x: starts at 100 and 240 around rail edge 200.
    # Old code calls this mixed (240 >= 130) while calling 1x
    # unexplained — scale-inconsistent. Document-based: mixed at both.
    bands_2x = [
        (80.0, 200.0, [90.0, 90.0]),
        (80.0, 380.0, [100.0, 100.0, 240.0, 240.0]),
    ]
    roles = _roles(1190.0, bands_2x)
    assert roles[0] == "rail"
    assert roles[1] == "mixed"
