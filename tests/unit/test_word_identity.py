"""Word-identity attachment pins (native word first, geometry fallback).

Same native word ⇒ same placement vote (extractor ground truth — a
wall through one word is wall through ink, never a column boundary).
The triple (provenance block/line + word_id) is placement-only: base
and affix share a word but not a role, so roles still come from
geometry alone. word_id -1 (unknown) votes exactly as before.
New-behavior pins only — existing tests/fixtures untouched.
"""
import sys

sys.path.insert(0, "src")
sys.path.insert(0, "tests/unit")

from learning_platform.pipeline.document.models import (  # noqa: E402
    Line,
    Span,
    SpanProvenance,
)
from learning_platform.pipeline.document.segment import (  # noqa: E402
    _assign_word_ids,
)
from learning_platform.pipeline.document.tables import (  # noqa: E402
    _split_at_walls,
)


def _span(text, x0, x1, wid=-1, bi=0, li=0):
    return Span(text=text, bbox=(x0, 0.0, x1, 10.0),
                word_id=wid,
                provenance=SpanProvenance(block_index=bi,
                                          line_index=li,
                                          span_index=0))


def test_containment_assigns_word_index():
    # '10' and '−2' both strictly inside native word "10−2".
    ids = _assign_word_ids(
        ["10", "−2", " "],
        [["10−2", 100.0, 0.0, 130.0, 10.0]],
        [(100.0, 0.0, 110.0, 10.0), (110.0, 0.0, 120.0, 10.0),
         (120.0, 0.0, 130.0, 10.0)])
    assert ids == [0, 0, 0]


def test_span_across_two_words_stays_unknown():
    ids = _assign_word_ids(
        ["ab"],
        [["a", 0.0, 0.0, 10.0, 10.0], ["b", 10.0, 0.0, 20.0, 10.0]],
        [(0.0, 0.0, 20.0, 10.0)])
    assert ids == [-1]


def test_text_mismatch_assigns_nothing():
    ids = _assign_word_ids(
        ["zz"],
        [["ab", 0.0, 0.0, 20.0, 10.0]],
        [(0.0, 0.0, 20.0, 10.0)])
    assert ids == [-1]


def test_same_triple_votes_once():
    # Same word, centers on opposite sides of the wall: one vote by
    # the union center (here c0), never a split through the word.
    bounds = [[0.0, 0.0, 10.0, 10.0], [10.0, 0.0, 20.0, 10.0]]
    ln = Line(spans=[_span("ab", 0.0, 9.0, wid=3),
                     _span("cd", 11.0, 20.0, wid=3)],
              bbox=(0.0, 0.0, 20.0, 10.0))
    out = _split_at_walls(ln, bounds, 2)
    assert len(out) == 1
    assert [s.text for s in out[0].spans] == ["ab", "cd"]


def test_unknown_ids_vote_alone_as_before():
    bounds = [[0.0, 0.0, 10.0, 10.0], [10.0, 0.0, 20.0, 10.0]]
    ln = Line(spans=[_span("ab", 0.0, 9.0), _span("cd", 11.0, 20.0)],
              bbox=(0.0, 0.0, 20.0, 10.0))
    out = _split_at_walls(ln, bounds, 2)
    assert len(out) == 2
    assert [f.text for f in out] == ["ab", "cd"]


def test_same_line_different_words_vote_separately():
    bounds = [[0.0, 0.0, 10.0, 10.0], [10.0, 0.0, 20.0, 10.0]]
    ln = Line(spans=[_span("ab", 0.0, 9.0, wid=0),
                     _span("cd", 11.0, 20.0, wid=1)],
              bbox=(0.0, 0.0, 20.0, 10.0))
    out = _split_at_walls(ln, bounds, 2)
    assert len(out) == 2


def test_triple_needs_same_provenance():
    # Same word index on different lines is coincidence, not kinship.
    bounds = [[0.0, 0.0, 10.0, 10.0], [10.0, 0.0, 20.0, 10.0]]
    ln = Line(spans=[_span("ab", 0.0, 9.0, wid=3, li=0),
                     _span("cd", 11.0, 20.0, wid=3, li=1)],
              bbox=(0.0, 0.0, 20.0, 10.0))
    out = _split_at_walls(ln, bounds, 2)
    assert len(out) == 2
