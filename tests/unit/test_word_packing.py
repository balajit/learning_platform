"""Word-box packing: subdivision stays inside native word boxes.

A native word box is unbreakable — relation/paren splits pack pieces
inside it (proportional only within the word) and never cross it.
Mismatched or missing words fall back to legacy span-box slicing.
"""

from learning_platform.pipeline.document.math_helper import (
    _pack_words,
    _slice_token,
    tokenize,
)


def _wb(text, x0, y0=2.0, x1=90.0, y1=8.0):
    return [text, x0, y0, x1, y1]


def test_glued_word_packed_inside_box() -> None:
    toks = _slice_token("x=2", (0, 0, 300, 10), 10.0, "none", False,
                        "Calibri", words=[_wb("x=2", 0.0)])
    assert [t["text"] for t in toks] == ["x", "=", "2"]
    for t in toks:
        x0, y0, x1, y1 = t["bbox"]
        assert 0.0 <= x0 <= x1 <= 90.0
        assert (y0, y1) == (2.0, 8.0)
    xs = [t["bbox"][0] for t in toks] + [toks[-1]["bbox"][2]]
    assert xs[0] == 0.0 and xs[-1] == 90.0
    assert all(b > a for a, b in zip(xs, xs[1:]))


def test_multiword_span_chunks_get_word_boxes() -> None:
    toks = _slice_token("a (Motion)", (0, 0, 300, 10), 12.0, "none", False,
                        "Calibri",
                        words=[_wb("a", 0.0, x1=10.0),
                               _wb("(Motion)", 20.0, x1=120.0)])
    assert [t["text"] for t in toks] == ["a", "(Motion)"]
    assert tuple(toks[0]["bbox"]) == (0.0, 2.0, 10.0, 8.0)
    assert tuple(toks[1]["bbox"]) == (20.0, 2.0, 120.0, 8.0)


def test_word_mismatch_falls_back_to_span_box() -> None:
    spanbox = (0, 0, 300, 10)
    words = [_wb("zzz", 0.0)]
    assert _slice_token("x=2", spanbox, 10.0, "none", False, "Calibri",
                        words=words) == _slice_token(
                            "x=2", spanbox, 10.0, "none", False, "Calibri")


def test_no_words_keeps_legacy_slicing() -> None:
    toks = _slice_token("K=(mv)", (0, 100, 80, 112), 10.0, "none", False,
                        "Calibri")
    assert [t["text"] for t in toks] == ["K", "=", "(", "mv", ")"]
    assert toks[0]["bbox"][0] == 0.0
    assert toks[-1]["bbox"][2] == 80.0


def test_pack_words_gate_rejects_partial_coverage() -> None:
    assert _pack_words("x=2", [_wb("x=2", 0.0), _wb("extra", 95.0)]) is None
    assert _pack_words("x=2", []) is None
    assert _pack_words("", [_wb("x=2", 0.0)]) is None


def test_tokenize_end_to_end_packs_and_merges() -> None:
    spans = [{"text": "x=2", "bbox": (0, 0, 300, 10), "size": 10.0,
              "word_boxes": [_wb("x=2", 5.0, x1=95.0)]}]
    toks = tokenize(spans)
    texts = [t.text for t in toks]
    assert texts == ["x", "=", "2"]
    for t in toks:
        assert 5.0 <= t.bbox[0] <= t.bbox[2] <= 95.0
