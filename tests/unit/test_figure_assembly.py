"""Figure assembly: shards compose into coherent figures; furniture stays out.

Exact vendored pages through the shared path
(segment -> detect -> resolve -> emit). ap_p0001 is the OpenStax
cover (print-verified by render 2026-11-26): the OpenStax logo
(y<110, x>470), giant outlined 'College' (row B) and 'Physics'
(halves) title glyphs, 'For AP Courses' subtitle, and trademark
footer text (y>735) — all vector-outlined, zero native text.
"""
from pathlib import Path

import fitz
import pytest

FIX = Path(__file__).parent / "fixtures" / "pdfs"
ROOT = Path(__file__).parent.parent.parent
import sys

sys.path.insert(0, str(ROOT / "src"))

pytestmark = pytest.mark.slow


def _run(name):
    from learning_platform.pipeline.document import segment as segment_mod
    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.emit import emit_nodes
    from learning_platform.pipeline.document.resolve import resolve_page

    segment_mod.clear_furniture_cache()
    doc = fitz.open(str(FIX / (name + ".pdf")))
    try:
        lay = segment_mod.segment_page(doc[0])
        detect_page(lay, doc[0])
        lay = resolve_page(lay, doc[0])
        return lay, emit_nodes(lay)
    finally:
        doc.close()


def _fig_boxes(lay):
    return [tuple(float(v) for v in b.bbox)
            for b in lay.blocks_in_order()
            if b.kind.name == "FIGURE"]


def _footer_floor():
    from learning_platform.pipeline.document.profile import margin_band
    doc = fitz.open(str(FIX / "ap_p0001.pdf"))
    try:
        h = float(doc[0].rect.height)
    finally:
        doc.close()
    return h - margin_band(h)


def test_footer_vector_shards_go_to_chrome():
    """RED: ap_p0001's trademark footer (outlined glyphs, y>735) is
    furniture — text footers stash to chrome, vector ones must too.
    Currently ~38 shards emit as figures."""
    lay, _ = _run("ap_p0001")
    floor = _footer_floor()
    bad = [b for b in _fig_boxes(lay) if b[1] >= floor]
    assert not bad, f"{len(bad)} footer shards emit as figures"


def test_logo_shards_assemble():
    """RED: the OpenStax logo (books mark + wordmark, y<110 x>470)
    is one visual — its 6 shards must emit as one figure."""
    lay, _ = _run("ap_p0001")
    logo = [b for b in _fig_boxes(lay)
            if b[3] < 110 and b[0] > 470]
    assert len(logo) == 1, f"logo shattered into {len(logo)} figures"


def test_title_glyph_rows_assemble():
    """RED: outlined 'College' row (4 shards, y269-301) and the split
    'Physics' halves (5.6pt gutter, y327-499) each read as one visual —
    the row/stack assembly merges them automatically (no special
    logic per user verdict 2026-11-26)."""
    lay, _ = _run("ap_p0001")
    row = [b for b in _fig_boxes(lay)
           if 260 < b[1] < 310 and b[3] < 315]
    assert len(row) == 1, f"'College' row is {len(row)} figures"
    halves = [b for b in _fig_boxes(lay)
              if b[1] < 330 and 490 < b[3] < 510 and b[0] < 270]
    assert len(halves) == 1, f"'Physics' halves are {len(halves)} figures"


def test_cancel_slash_not_a_figure():
    """RED: e_equations' eq7 cancel slash (singleton stroke striking
    the v0 glyphs) is text markup, never art. Currently kept as an
    empty singleton figure (and it used to zone out its own cancel)."""
    lay, _ = _run("e_equations")
    want = (296.4, 412.5, 304.1, 429.0)
    bad = [b for b in _fig_boxes(lay)
           if abs(b[0] - want[0]) < 2 and abs(b[1] - want[1]) < 2
           and abs(b[2] - want[2]) < 2 and abs(b[3] - want[3]) < 2]
    assert not bad, "cancel slash emits as a figure"


def test_stroke_shards_absorbed_by_images():
    """RED: chem_p12's imageless bond/arrow shards touching molecule
    raster are annotations on that image's figure — never orphans."""
    from learning_platform.pipeline.document.segment import _collect_art_boxes
    from learning_platform.pipeline.document.tables import find_table_regions
    doc = fitz.open(str(FIX / "chem_p12.pdf"))
    try:
        page = doc[0]
        kept, _, _ = _collect_art_boxes(
            page, page.rect.width, page.rect.height,
            find_table_regions(page))
    finally:
        doc.close()
    imgs = [e[0] for e in kept if e[3]]
    strokes = [e[0] for e in kept if not e[3]]

    def _touches(a, b, tol=1.0):
        return (a[0] <= b[2] + tol and a[2] >= b[0] - tol
                and a[1] <= b[3] + tol and a[3] >= b[1] - tol)

    lay, _ = _run("chem_p12")
    # Imageless figures only: image-backed figures trivially touch
    # their own image box. Orphans are strokes standing alone while
    # touching an image — those absorb.
    boxes = [tuple(float(v) for v in b.bbox)
             for b in lay.blocks_in_order()
             if b.kind.name == "FIGURE" and not getattr(b, "art_image", False)]
    orphans = [b for b in boxes
               if any(_touches(b, im) for im in imgs)]
    # Imageless figures may still exist (untouched shards), but none
    # may touch an image box — those absorb.
    assert not orphans, f"{len(orphans)} shards touch images yet stand alone"


def test_fullbleed_footer_banner_chromed():
    """RED: chem_p12's full-bleed footer banner image is furniture
    (chrome), while the same-zone molecule image stays a figure."""
    lay, _ = _run("chem_p12")
    boxes = _fig_boxes(lay)
    banner = [b for b in boxes
              if b[0] <= 1 and b[2] >= 611 and b[1] >= 760]
    assert not banner, "footer banner image emits as a figure"
    mol = [b for b in boxes
           if abs(b[0] - 69.7) < 3 and abs(b[1] - 732.6) < 3]
    assert mol, "same-zone molecule image lost"
