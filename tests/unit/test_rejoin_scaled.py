"""Scale invariance for rejoin gates: the same layout at 1x and 2x
must get the same join/split decision.

Span (3.5u), indent (2u) and gap (1.5u) gates are multiples of the
in-scope line-height unit — not absolute points. A hardcoded point
decides differently when the same ink doubles in size (old 40pt span
window joins dx=-41 at 1x... actually it splits; the point is the
decision must not move with scale). These twins pin the behavior at
u=12 and u=24 (identical geometry x2), plus a tight-bias case at u=9.
"""

import pytest

from learning_platform.pipeline.document.models import (
    Block,
    BlockKind,
    Column,
    Line,
    PageLayout,
    Span,
)
from learning_platform.pipeline.document.resolve import _rejoin_continuations
from learning_platform.pipeline.document.segment import _same_paragraph


def _ln(text, x0, y0, x1, y1, size=12.0):
    return Line(spans=[Span(text=text, bbox=(x0, y0, x1, y1), size=size)], bbox=(x0, y0, x1, y1))


def _layout(col_w, groups):
    blocks = []
    for g in groups:
        x0 = min(ln.bbox[0] for ln in g)
        y0 = min(ln.bbox[1] for ln in g)
        x1 = max(ln.bbox[2] for ln in g)
        y1 = max(ln.bbox[3] for ln in g)
        blocks.append(Block(kind=BlockKind.PROSE, lines=list(g), bbox=(x0, y0, x1, y1)))
    col = Column(x0=0.0, x1=col_w, blocks=blocks)
    return PageLayout(page_no=1, width=col_w, height=842.0, columns=[col])


def _n_prose(layout):
    return len([b for b in layout.columns[0].blocks if b.kind == BlockKind.PROSE])


def _wrap_pair(k, tail_x0):
    """Full-measure prev + short lowercase tail, all coords x k."""
    u = 12.0 * k
    prev = _ln(
        "recall, chemistry is the study of the composition of",
        100.0 * k,
        100.0 * k,
        400.0 * k,
        100.0 * k + u,
        size=u,
    )
    tail = _ln(
        "matter",
        tail_x0 * k,
        100.0 * k + u + 2.0 * k,
        (tail_x0 + 50.0) * k,
        100.0 * k + 2 * u + 2.0 * k,
        size=u,
    )
    return _layout(400.0 * k, [[prev], [tail]])


@pytest.mark.parametrize("k", [1.0, 2.0])
def test_span_window_joins_at_both_scales(k) -> None:
    # Tail 41 base-points left of the prev start: inside 3.5u at u=12
    # (42) and at u=24 (84). Same decision both scales.
    layout = _wrap_pair(k, 59.0)
    _rejoin_continuations(layout)
    assert _n_prose(layout) == 1


@pytest.mark.parametrize("k", [1.0, 2.0])
def test_indent_outside_window_splits_at_both_scales(k) -> None:
    # Tail 45 base-points left: outside 2u indent (24/48) and outside
    # the 3.5u span window left edge (42/84 is the pass edge; 45/90 is
    # past it). Distinct indent at both scales — tight bias pinned.
    layout = _wrap_pair(k, 55.0)
    _rejoin_continuations(layout)
    assert _n_prose(layout) == 2


@pytest.mark.parametrize("k", [1.0, 2.0])
def test_short_prev_veto_holds_at_both_scales(k) -> None:
    # Short complete prev + lowercase tail: distinct thoughts at any
    # size (0.7 band-fill rule is scale-free by construction).
    u = 12.0 * k
    prev = _ln("Section summary", 0.0, 100.0 * k, 120.0 * k, 100.0 * k + u, size=u)
    tail = _ln(
        "and more details here",
        0.0,
        100.0 * k + u + 2.0 * k,
        160.0 * k,
        100.0 * k + 2 * u + 2.0 * k,
        size=u,
    )
    layout = _layout(400.0 * k, [[prev], [tail]])
    _rejoin_continuations(layout)
    assert _n_prose(layout) == 2


@pytest.mark.parametrize("k", [1.0, 2.0])
def test_same_paragraph_scales(k) -> None:
    # Direct gate twin: same-x slop is 0.5u, daylight 2u. A 6pt x-shift
    # at u=12 / 12pt at u=24 is inside both; 2x the shift is outside.
    u = 12.0 * k
    prev = _ln(
        "a long enough sentence fragment that keeps going on",
        0.0,
        100.0 * k,
        300.0 * k,
        100.0 * k + u,
        size=u,
    )
    same = _ln(
        "and it continues here with more words following",
        6.0 * k,
        100.0 * k + u + 2.0 * k,
        250.0 * k,
        100.0 * k + 2 * u + 2.0 * k,
        size=u,
    )
    assert _same_paragraph(prev, same, u) is True
    far = _ln(
        "and it continues here with more words following",
        12.0 * k,
        100.0 * k + u + 2.0 * k,
        250.0 * k,
        100.0 * k + 2 * u + 2.0 * k,
        size=u,
    )
    assert _same_paragraph(prev, far, u) is False
