"""TOC heading promotion: outline titles promote missed prose headings.

Native outline (doc.get_toc) is the typesetter's assertion — a PROSE
block exactly matching a title promotes to HEADING at ROLE_CONF_HIGH.
Exact normalized equality only; nothing else moves.
"""

from learning_platform.pipeline.document.models import (
    Block,
    BlockKind,
    Column,
    Line,
    PageLayout,
    Span,
)
from learning_platform.pipeline.document.profile import ROLE_CONF_HIGH
from learning_platform.pipeline.document.resolve import _promote_toc_headings


def _ln(text, x0=0.0, y0=100.0, x1=200.0, y1=112.0):
    return Line(
        spans=[Span(text=text, bbox=(x0, y0, x1, y1), size=12.0)],
        bbox=(x0, y0, x1, y1))


def _layout(groups, kinds=None):
    blocks = []
    for i, g in enumerate(groups):
        x0 = min(ln.bbox[0] for ln in g)
        y0 = min(ln.bbox[1] for ln in g)
        x1 = max(ln.bbox[2] for ln in g)
        y1 = max(ln.bbox[3] for ln in g)
        kind = kinds[i] if kinds else BlockKind.PROSE
        blocks.append(Block(kind=kind, lines=list(g),
                            bbox=(x0, y0, x1, y1)))
    col = Column(x0=0.0, x1=400.0, blocks=blocks)
    return PageLayout(page_no=1, width=400.0, height=792.0, columns=[col])


def test_exact_match_promotes() -> None:
    layout = _layout([[ _ln("Vectors") ], [ _ln("body prose here") ]])
    n = _promote_toc_headings(layout, ["Vectors"])
    assert n == 1
    kinds = [b.kind for b in layout.blocks_in_order()]
    assert kinds == [BlockKind.HEADING, BlockKind.PROSE]
    assert layout.blocks_in_order()[0].role_confidence == ROLE_CONF_HIGH


def test_case_and_space_insensitive() -> None:
    layout = _layout([[ _ln("  Mastery   Objectives:  ") ]])
    n = _promote_toc_headings(layout, ["mastery objectives:"])
    assert n == 1
    assert layout.blocks_in_order()[0].kind == BlockKind.HEADING


def test_no_match_no_change() -> None:
    layout = _layout([[ _ln("Vectors") ]])
    assert _promote_toc_headings(layout, ["Kinematics"]) == 0
    assert layout.blocks_in_order()[0].kind == BlockKind.PROSE


def test_non_prose_never_overridden() -> None:
    layout = _layout([[ _ln("Vectors") ]], kinds=[BlockKind.TABLE])
    assert _promote_toc_headings(layout, ["Vectors"]) == 0
    assert layout.blocks_in_order()[0].kind == BlockKind.TABLE


def test_no_outline_is_noop() -> None:
    layout = _layout([[ _ln("Vectors") ]])
    assert _promote_toc_headings(layout, None) == 0
    assert _promote_toc_headings(layout, []) == 0
    assert layout.blocks_in_order()[0].kind == BlockKind.PROSE
