"""Real-data geometry pins: measurement properties of dumped regions.

Data lives in tests/unit/fixtures/real_drawn/*.json (dumped by
pdfs/scripts/dump_region.py from Adhu PDFs; ``source`` records
provenance). This file asserts hand-traced properties of that
measurement — counts, above/below ink layout, bar widths, bbox
sanity — never pipeline verdicts. A failure here means the dump
(not matching the print) is wrong, i.e. a valid data defect to bring
back, never a silent fixture edit.
"""

import sys

sys.path.insert(0, "src")
sys.path.insert(0, "tests/unit")
sys.path.insert(0, "tests/unit/fixtures")

import real_drawn as R  # noqa: E402

REGIONS = [
    "bigler_exponent_mark",
    "chem_banner",
    "chem_caption_rule",
    "chem_title_underline",
    "frac_kgms",
    "frac_msquared",
    "msa_form",
    "whs_functable",
    "whs_piecewise",
]


def _spans(name):
    d = R._load(name)
    return [s for ln in d["lines"] for s in ln["spans"]]


def test_all_regions_present_with_provenance():
    assert sorted(R.self_check()["regions"]) == sorted(REGIONS)
    for n in REGIONS:
        src = R.source_of(n)
        assert src.get("file", "").endswith(".pdf"), n
        assert isinstance(src.get("page"), int), n
        assert len(src.get("rect", [])) == 4, n
        assert len(src.get("page_size", [])) == 2, n
    assert R.self_check()["lines"] == 69


def test_span_and_word_boxes_sane():
    for n in REGIONS:
        for s in _spans(n):
            x0, y0, x1, y1 = s["bbox"]
            assert x1 > x0 and y1 > y0, (n, s["text"])
            assert (s["text"] or "").strip(), n
            for w in s.get("words", []) or []:
                assert w[3] > w[1] and w[4] > w[2], (n, w)
                assert w[1] >= x0 - 1.0 and w[3] <= x1 + 1.0, (n, w)


def test_fraction_bars_have_stacked_ink_both_sides():
    # Hand-traced: short hairline bar with print above AND below
    # (binder candidate under the tripartite rule — never a ruler,
    # since bar width << region width).
    for n in ("frac_msquared", "frac_kgms", "bigler_exponent_mark"):
        d = R._load(n)
        assert len(d["h_runs"]) == 1, n
        rx0, ry, rx1 = d["h_runs"][0][:3]
        x0, y0, x1, y1 = d["source"]["rect"]
        assert (rx1 - rx0) < (x1 - x0), (n, "short bar")
        spans = _spans(n)
        above = [s for s in spans
                 if s["bbox"][3] <= ry + 0.5 and s["bbox"][3] >= ry - 16]
        below = [s for s in spans
                 if s["bbox"][1] >= ry - 0.5 and s["bbox"][1] <= ry + 16]
        assert above, (n, "ink above bar")
        assert below, (n, "ink below bar")


def test_title_double_rule_has_ink_above_only():
    # Hand-traced chem_title_underline: one title span, two parallel
    # rules beneath it, nothing below either rule — underline /
    # decoration, never a divider (needs content both sides).
    d = R._load("chem_title_underline")
    assert len(d["lines"]) == 1 and len(d["h_runs"]) == 2
    spans = _spans("chem_title_underline")
    for r in d["h_runs"]:
        _rx0, ry = r[0], r[1]
        above = [s for s in spans if s["bbox"][3] <= ry + 0.5]
        below = [s for s in spans
                 if s["bbox"][1] >= ry - 0.5 and s["bbox"][1] <= ry + 40]
        assert above, ("ink above", ry)
        assert not below, ("nothing below", ry)


def test_caption_region_carries_caption_text_and_rules():
    d = R._load("chem_caption_rule")
    assert len(d["lines"]) == 6 and len(d["h_runs"]) == 9
    assert len(d["rects"]) == 1


def test_form_and_tables_are_rect_ruled():
    assert len(R.rects_of("msa_form")) == 30
    assert R.h_runs_of("msa_form") == []
    assert len(R.rects_of("whs_functable")) == 114
    assert len(R.lines_of("whs_functable")) == 26
    assert len(R.rects_of("whs_piecewise")) == 57
    assert len(R.lines_of("whs_piecewise")) == 10


def test_banner_region_is_shaded_title():
    d = R._load("chem_banner")
    assert len(d["lines"]) == 1 and len(d["rects"]) == 2
    assert len(d["h_runs"]) == 4
