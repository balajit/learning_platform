"""a1_p1 measurement pins: print geometry behind the four reported
viewer failures. Every number is hand-traced from the dumps (see
pdfs/scripts/dump_region.py provenance in each JSON's ``source``);
assertions derive from the data plus the stated contract, never from
pipeline output. A failure here means the dump — not the code — is
wrong, i.e. a valid data defect to bring back.
"""

import sys

sys.path.insert(0, "src")
sys.path.insert(0, "tests/unit")
sys.path.insert(0, "tests/unit/fixtures")

import real_a1p1 as A  # noqa: E402
from learning_platform.pipeline.document.profile import (  # noqa: E402
    TABLE_LINE_COVER_FRAC,
)


def test_prefix_header_overhangs_its_ruling():
    spans = A.spans_of("a1_p1_prefix_header")
    assert [s.text for s in spans] == ["PREFIXES ", "Factor ",
                                      "Prefix Symbol  "]
    hdr = spans[2]
    # Print ruling right border from rect ink (neighbor-table bleed
    # at x213.6 excluded): the header outruns its own grid.
    edges = [r[2] for r in A.rects_of("a1_p1_prefix_header")
             if r[2] <= 205.0]
    ruling_right = round(max(edges), 1)
    assert ruling_right == 200.3
    assert round(hdr.bbox[0], 1) == 129.9
    assert round(hdr.bbox[2], 1) == 208.1 > ruling_right
    # The verdict flips inside a single rule stroke: coverage by the
    # contract formula (intersection / line area) against the ruling
    # stroke's inner edge is below the admission bar, against its
    # outer edge above it. A threshold deciding ink-loss inside
    # print-stroke width is the defect this stage removes.
    inner = round(min(r for r in edges if r >= 200.0), 1)
    outer = ruling_right
    x0, x1 = round(hdr.bbox[0], 1), round(hdr.bbox[2], 1)
    cover_in = round((inner - x0) / (x1 - x0), 4)
    cover_out = round((outer - x0) / (x1 - x0), 4)
    assert cover_in == 0.8977 and cover_in < TABLE_LINE_COVER_FRAC
    assert cover_out == 0.9003 and cover_out >= TABLE_LINE_COVER_FRAC
    # computed both ways above; the in-test coverage math below
    # uses the same rounded print geometry (no pipeline numbers).


def test_unit_stacks_ruleless_four_bands():
    spans = A.spans_of("a1_p1_unit_stacks")
    assert len(spans) == 18
    assert A.h_runs_of("a1_p1_unit_stacks") == []
    assert len(A.rects_of("a1_p1_unit_stacks")) == 80
    # 16 data spans (x0 >= 300) in 4 bands of 4 — the visual rows the
    # grid must eventually distribute (no interior rules to cut on).
    data = [s for s in spans if s.bbox[0] >= 300.0]
    assert len(data) == 16
    bands: dict = {}
    for s in data:
        cy = round((s.bbox[1] + s.bbox[3]) / 2.0, 1)
        bands.setdefault(cy, []).append(s.text)
    assert sorted(bands) == [188.8, 205.3, 221.9, 238.5]
    assert all(len(v) == 4 for v in bands.values())


def test_trig_radical_is_vector_only():
    spans = A.spans_of("a1_p1_trig_radical")
    assert len(spans) == 4
    frags = [s for s in spans if abs((s.size or 0.0) - 8.8) < 0.1]
    assert [s.text for s in frags] == ["2", "/", "2"]
    # The text layer is silent about the radical: every span is a
    # plain digit/slash/degree glyph.
    assert all(set(s.text.strip()) <= set("0123456789/°")
               for s in spans)
    # The radical itself is vector ink: 4 drawn segments (hook +
    # check + vinculum bar) plus 2 diagonal parts meeting the
    # glyph-scale stroke gate.
    assert len(A.h_runs_of("a1_p1_trig_radical")) == 4
    assert len(A.strokes_of("a1_p1_trig_radical")) == 2


def test_geometry_cell_mixes_ink_kinds():
    spans = A.spans_of("a1_p1_geom_picture")
    assert len(spans) == 126
    # The SymbolMT '=' separator column structuring the legend rows.
    eq = [s for s in spans if (s.text or "").strip() == "="]
    assert len(eq) == 25
    assert sum(1 for s in eq if abs(s.bbox[0] - 349.7) < 1.0) == 11
    assert len(A.h_runs_of("a1_p1_geom_picture")) == 5
    assert len(A.rects_of("a1_p1_geom_picture")) == 53
    # Picture ink inside the table region: 5 image references over 3
    # distinct boxes (one icon reused), all intersecting the region.
    imgs = A.images_of("a1_p1_geom_picture")
    assert len(imgs) == 5
    assert len({tuple(b) for b in imgs}) == 3
    src = A.source_of("a1_p1_geom_picture")
    x0, y0, x1, y1 = src["rect"]
    for b in imgs:
        assert not (b[2] < x0 or b[0] > x1 or b[3] < y0 or b[1] > y1)
