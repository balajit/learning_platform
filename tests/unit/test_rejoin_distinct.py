"""Rejoin distinct-line veto: short/centered/font-mismatched lines never fuse.

A prev line that never filled its band measure is complete, not
wrapping (fill < 0.7 of column width, band-relative). Directional
exemption only for proven tails (just-merged blocks). Fonts must match
(dominant size within 15%, same bold flag); centered short lines are
titles/captions. Prose joins only.
"""

from learning_platform.pipeline.document.models import (
    Block,
    BlockKind,
    Column,
    Line,
    PageLayout,
    Span,
)
from learning_platform.pipeline.document.resolve import _rejoin_continuations


def _ln(text, x0, y0, x1, y1, size=12.0, bold=False, font="Calibri"):
    return Line(
        spans=[Span(text=text, bbox=(x0, y0, x1, y1), size=size, is_bold=bold, font=font)],
        bbox=(x0, y0, x1, y1),
    )


def _layout(col_w, groups):
    blocks = []
    for g in groups:
        x0 = min(ln.bbox[0] for ln in g)
        y0 = min(ln.bbox[1] for ln in g)
        x1 = max(ln.bbox[2] for ln in g)
        y1 = max(ln.bbox[3] for ln in g)
        blocks.append(Block(kind=BlockKind.PROSE, lines=list(g), bbox=(x0, y0, x1, y1)))
    col = Column(x0=0.0, x1=col_w, blocks=blocks)
    return PageLayout(page_no=1, width=col_w, height=792.0, columns=[col])


def _prose_blocks(layout):
    return [b for b in layout.columns[0].blocks if b.kind == BlockKind.PROSE]


def test_short_prev_never_extends() -> None:
    # Short complete prev + lowercase tail: distinct thoughts, retain both.
    layout = _layout(
        400.0,
        [
            [_ln("Section summary", 0.0, 100.0, 120.0, 112.0)],
            [_ln("and more details here", 0.0, 114.0, 160.0, 126.0)],
        ],
    )
    _rejoin_continuations(layout)
    assert len(_prose_blocks(layout)) == 2


def test_full_prev_wrap_tail_still_joins() -> None:
    # Full-measure prev + short lowercase tail: the classic wrap, merges.
    layout = _layout(
        400.0,
        [
            [
                _ln(
                    "recall, chemistry is the study of the composition of",
                    0.0,
                    100.0,
                    380.0,
                    112.0,
                )
            ],
            [_ln("matter", 0.0, 114.0, 50.0, 126.0)],
        ],
    )
    _rejoin_continuations(layout)
    assert len(_prose_blocks(layout)) == 1
    assert _prose_blocks(layout)[0].lines[0].text.startswith("recall")


def test_font_size_mismatch_vetoes() -> None:
    # Same geometry as a wrap, but the tail is set larger: role change.
    layout = _layout(
        400.0,
        [
            [
                _ln(
                    "recall, chemistry is the study of the composition of",
                    0.0,
                    100.0,
                    380.0,
                    112.0,
                    size=12.0,
                )
            ],
            [_ln("matter", 0.0, 114.0, 50.0, 126.0, size=16.0)],
        ],
    )
    _rejoin_continuations(layout)
    assert len(_prose_blocks(layout)) == 2


def test_bold_flip_vetoes() -> None:
    layout = _layout(
        400.0,
        [
            [
                _ln(
                    "recall, chemistry is the study of the composition of",
                    0.0,
                    100.0,
                    380.0,
                    112.0,
                )
            ],
            [_ln("matter", 0.0, 114.0, 50.0, 126.0, bold=True, font="Calibri-Bold")],
        ],
    )
    _rejoin_continuations(layout)
    assert len(_prose_blocks(layout)) == 2


def test_centered_short_prev_vetoes() -> None:
    # Centered title line + lowercase tail: never a wrap.
    layout = _layout(
        400.0,
        [
            [_ln("Unit Overview", 140.0, 100.0, 260.0, 112.0)],
            [_ln("and goals", 140.0, 114.0, 230.0, 126.0)],
        ],
    )
    _rejoin_continuations(layout)
    assert len(_prose_blocks(layout)) == 2


def test_digit_tail_after_short_prev_vetoes() -> None:
    # Short prev + digit-led tail: a new step/item, not a continuation.
    layout = _layout(
        400.0,
        [
            [_ln("Given", 0.0, 100.0, 60.0, 112.0)],
            [_ln("3. find the velocity", 0.0, 114.0, 170.0, 126.0)],
        ],
    )
    _rejoin_continuations(layout)
    assert len(_prose_blocks(layout)) == 2


def test_proven_tail_chain_still_merges() -> None:
    # Para + tail merges, then a further continuation still joins: the
    # short last line is proven tail, not a distinct boundary.
    layout = _layout(
        400.0,
        [
            [
                _ln(
                    "recall, chemistry is the study of the composition of",
                    0.0,
                    100.0,
                    380.0,
                    112.0,
                )
            ],
            [_ln("matter", 0.0, 114.0, 50.0, 126.0)],
            [_ln("and how it changes", 0.0, 128.0, 150.0, 140.0)],
        ],
    )
    _rejoin_continuations(layout)
    assert len(_prose_blocks(layout)) == 1
    assert len(_prose_blocks(layout)[0].lines) == 3


def test_full_prev_abbreviation_period_joins() -> None:
    # Full-measure prev ending in an abbreviation period ("e.g.") with
    # a lowercase tail: the period is abbreviation ink, not a stop —
    # the author did not break (no space left). Joins.
    layout = _layout(
        400.0,
        [
            [_ln("flow measured for e.g.", 0.0, 100.0, 350.0, 112.0)],
            [_ln("the ratio stays constant", 0.0, 114.0, 170.0, 126.0)],
        ],
    )
    _rejoin_continuations(layout)
    assert len(_prose_blocks(layout)) == 1


def test_ragged_prev_period_never_joins() -> None:
    # Short prev ending in a period with space left: the author ended
    # the thought and the line deliberately. Never joins, even with a
    # lowercase tail.
    layout = _layout(
        400.0,
        [
            [_ln("He left.", 0.0, 100.0, 120.0, 112.0)],
            [_ln("and then returned", 0.0, 114.0, 150.0, 126.0)],
        ],
    )
    _rejoin_continuations(layout)
    assert len(_prose_blocks(layout)) == 2


def _stacked_pair_layout(col_w, pl_text, pl_x0, pl_x1, frag_text, frag_x0, frag_x1):
    # Sentence line + stacked fragment inside its span (suffix geometry).
    pl = _ln(pl_text, pl_x0, 100.0, pl_x1, 112.0)
    frag = _ln(frag_text, frag_x0, 105.0, frag_x1, 117.0)
    return _layout(col_w, [[pl], [frag]])


def test_stacked_full_prev_abbreviation_period_joins() -> None:
    # Full-measure sentence ending in an abbreviation period with a
    # stacked fragment inside its span: the period is abbreviation
    # ink, not a stop — the fragment belongs to the sentence.
    layout = _stacked_pair_layout(400.0, "flow measured for e.g.", 100.0, 400.0, "s", 150.0, 180.0)
    _rejoin_continuations(layout)
    assert len(_prose_blocks(layout)) == 1


def test_stacked_ragged_prev_period_never_joins() -> None:
    # Short sentence ending in a period with space left: deliberate
    # stop — a stacked fragment does not glue onto it.
    layout = _stacked_pair_layout(400.0, "He left.", 100.0, 200.0, "s", 120.0, 140.0)
    _rejoin_continuations(layout)
    assert len(_prose_blocks(layout)) == 2
