"""Pixel-to-glyph: generic core tested on generated pixels, arrow
policy tested on real ink.

Core contract (``measure_glyph``): here are pixels + a hint, return
the glyph box or nothing. The pixel fixtures are generated in-test
(blank page + drawn rects), so every admit/abstain path is pinned
without depending on any document. The arrow policy (which windows
deserve the question) is tested on the t_dot_product fixture's
exact extracted ink, same as every other page test.
"""

import pymupdf as fitz

from learning_platform.pipeline.document.pixel_glyphs import (
    PixelGlyphRecovery,
)


def _draw_page(rects, *, size=200):
    """Blank white page with filled black rects; caller closes doc."""
    doc = fitz.open()
    pg = doc.new_page(width=size, height=size)
    for r in rects:
        pg.draw_rect(fitz.Rect(*r), color=(0, 0, 0), fill=(0, 0, 0), width=0.5)
    return doc, pg


def _anchor(x0=90.0, y0=70.0, x1=110.0, y1=90.0):
    return (x0, y0, x1, y1)


def test_measures_drawn_blob():
    """Generated pixels: one filled rect in-zone measures to its box
    (±0.6pt raster snap)."""
    doc, pg = _draw_page([(95, 55, 105, 65)])
    try:
        box = PixelGlyphRecovery(pg).measure_glyph(
            (70, 30, 130, 70), "arrow", anchor=_anchor(), above=70.0
        )
        assert box is not None
        for got, want in zip(box, (95, 55, 105, 65)):
            assert abs(got - want) <= 0.6, box
    finally:
        doc.close()


def test_two_blobs_abstain():
    """Generated pixels: two detached blobs = ambiguity, no glyph."""
    doc, pg = _draw_page([(80, 55, 86, 65), (104, 55, 110, 65)])
    try:
        assert (
            PixelGlyphRecovery(pg).measure_glyph(
                (70, 30, 130, 70), "arrow", anchor=_anchor(), above=70.0
            )
            is None
        )
    finally:
        doc.close()


def test_edge_clipped_ink_abstains():
    """Generated pixels: blob touching the window edge is clipped
    neighbor ink, not a glyph."""
    doc, pg = _draw_page([(70, 55, 80, 65)])
    try:
        assert (
            PixelGlyphRecovery(pg).measure_glyph(
                (70, 30, 130, 70), "arrow", anchor=_anchor(), above=70.0
            )
            is None
        )
    finally:
        doc.close()


def test_off_center_blob_abstains():
    """Generated pixels: blob outside the anchor's x-range is not
    this glyph."""
    doc, pg = _draw_page([(115, 55, 125, 65)])
    try:
        assert (
            PixelGlyphRecovery(pg).measure_glyph(
                (70, 30, 130, 70), "arrow", anchor=_anchor(), above=70.0
            )
            is None
        )
    finally:
        doc.close()


def test_unknown_hint_measures_nothing():
    """A hint without gates never invents a glyph, however clear
    the ink."""
    doc, pg = _draw_page([(95, 55, 105, 65)])
    try:
        rec = PixelGlyphRecovery(pg)
        assert rec.measure_glyph((70, 30, 130, 70), "middot", anchor=_anchor(), above=70.0) is None
        assert rec.measure_glyph((70, 30, 130, 70), "arrow", anchor=None, above=70.0) is None
    finally:
        doc.close()


def _equation_line_spans(*, pre_fold=False):
    from learning_platform.pipeline.document.models import BlockKind, Span
    from tests.unit.a2_helpers import _layout

    lay, _ = _layout("t_dot_product")
    for b in lay.blocks_in_order():
        if b.kind != BlockKind.EQUATION_SET:
            continue
        for ln in b.lines or []:
            t = "".join((s.text or "") for s in (ln.spans or []))
            if "AB" in t and "cos" in t:
                spans = list(ln.spans or [])
                if pre_fold:
                    # Extraction now folds B upstream (the hook works);
                    # restore the pre-fold ink for policy-level tests:
                    # bare B, A keeps its native arrow precedent.
                    out = []
                    for s in spans:
                        if (s.text or "") == "B⃗":
                            out.append(
                                Span(
                                    text="B",
                                    bbox=s.bbox,
                                    size=s.size,
                                    font=s.font,
                                    script_role="none",
                                    provenance=s.provenance,
                                )
                            )
                        elif not (s.text or "").strip():
                            continue
                        else:
                            out.append(s)
                    return out
                return spans
    raise AssertionError("dot-product equation line missing")


def _page_obj():
    import pathlib

    fix = pathlib.Path(__file__).parent / "fixtures" / "pdfs" / "t_dot_product.pdf"
    doc = fitz.open(str(fix))
    return doc, doc[0]


def test_policy_recovers_missing_b_arrow():
    """Arrow policy on real ink: the bare B beside native A⃗ gets
    one synthetic arrow span, box over B above its top."""
    from types import SimpleNamespace

    from learning_platform.pipeline.document.segment import (
        _recover_arrows_from_pixels,
    )

    doc, pg = _page_obj()
    try:
        spans = _equation_line_spans(pre_fold=True)
        line = SimpleNamespace(spans=list(spans))
        assert _recover_arrows_from_pixels(pg, [line]) == 1
        new = [s for s in line.spans if all(s is not o for o in spans)]
        assert len(new) == 1
        s = new[0]
        assert (s.text or "") == chr(0xF072), repr(s.text)
        x0, y0, x1, y1 = (float(v) for v in s.bbox)
        assert 312.0 <= x0 <= 316.5, s.bbox
        assert 319.5 <= x1 <= 324.0, s.bbox
        assert 433.0 <= y0 <= 434.2, s.bbox
        assert 434.2 <= y1 <= 435.4, s.bbox
    finally:
        doc.close()


def test_policy_leaves_arrowless_lines_alone():
    """No native arrow on the line: no pixel search, no spans."""
    from types import SimpleNamespace

    from learning_platform.pipeline.document.models import Span
    from learning_platform.pipeline.document.segment import (
        _recover_arrows_from_pixels,
    )

    doc, pg = _page_obj()
    try:
        spans = [
            Span(
                text="hello world",
                bbox=(0.0, 0.0, 60.0, 10.0),
                size=10.0,
                font="Calibri",
                script_role="none",
            )
        ]
        line = SimpleNamespace(spans=list(spans))
        assert _recover_arrows_from_pixels(pg, [line]) == 0
        assert len(line.spans) == 1
    finally:
        doc.close()


def test_policy_second_pass_finds_nothing_new():
    """Idempotent: once the arrow span exists (overlapping the
    candidate), a second pass recovers nothing."""
    from types import SimpleNamespace

    from learning_platform.pipeline.document.segment import (
        _recover_arrows_from_pixels,
    )

    doc, pg = _page_obj()
    try:
        spans = _equation_line_spans(pre_fold=True)
        line = SimpleNamespace(spans=list(spans))
        assert _recover_arrows_from_pixels(pg, [line]) == 1
        assert _recover_arrows_from_pixels(pg, [line]) == 0
    finally:
        doc.close()


def test_policy_prose_singles_recover_nothing():
    """Real-ink negative: the prose line carries folded arrows beside
    bare single letters A/B with no printed arrows above them
    (windows catch the line above). Precedent present, ink absent
    -> the policy abstains."""
    from types import SimpleNamespace

    from learning_platform.pipeline.document.segment import (
        _recover_arrows_from_pixels,
    )
    from tests.unit.a2_helpers import _layout

    lay, _ = _layout("t_dot_product")
    line = None
    for b in lay.blocks_in_order():
        for ln in b.lines or []:
            t = "".join((s.text or "") for s in (ln.spans or []))
            if t.startswith("where A is"):
                line = SimpleNamespace(spans=list(ln.spans or []))
    assert line is not None, "prose witness line missing"
    assert any((s.text or "").endswith("⃗") for s in line.spans)
    assert any((s.text or "") in ("A", "B") for s in line.spans)
    doc, pg = _page_obj()
    try:
        assert _recover_arrows_from_pixels(pg, [line]) == 0
        assert all(chr(0xF072) not in (s.text or "") for s in line.spans)
    finally:
        doc.close()
