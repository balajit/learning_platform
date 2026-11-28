"""Synth PDFs re-rendered from fixture geometry (descriptive names only).

Sources (measurement, never judgment):
  - tests/unit/fixtures/lattice_varied.py  (FRAME/RULES/VERTS/ROWS)
  - tests/unit/fixtures/matrixed_cell_battery.py (pair_split lines)
  - tests/unit/fixtures/real_drawn/*.json (frac_msquared spans+bar,
    chem_banner rects+title)

Drawn with PyMuPDF on 400x400 (lattice/cells) or source page-size
pages (real regions, same coordinates). Text uses helv 10-11pt at the
span/line origin; bars/rects drawn as given. After drawing, render
pins are generated with the same logic as pdfs/scripts/extract_page.py
so tests/unit/test_render_pins.py stays covered (pins == pdfs).

Usage: .venv/bin/python3 pdfs/scripts/make_synth_pdfs.py [--pins-only]
"""

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, "src")
sys.path.insert(0, "tests/unit")
sys.path.insert(0, "tests/unit/fixtures")
sys.path.insert(0, "pdfs/scripts")

import fitz

import lattice_varied as L
import matrixed_cell_battery as B
from textutil import node_full_text
from learning_platform.pipeline.document.detect import detect_page
from learning_platform.pipeline.document.emit import emit_nodes
from learning_platform.pipeline.document.resolve import resolve_page
from learning_platform.pipeline.document.segment import (
    clear_furniture_cache,
    segment_page,
)
from learning_platform.verification.checks import (
    DEFAULT_THRESHOLDS,
    _box,
    check_fusion,
    check_shatter,
)
from learning_platform.verification.ground_truth import extract_page_view

FIX = Path("tests/unit/fixtures")
PDFS = FIX / "pdfs"
PINS = FIX / "render_pins"

SPECS = [
    "synth_lattice_three_col",
    "synth_split_pair_columns",
    "synth_stacked_fraction_vinculum",
    "synth_shaded_banner_no_table",
    "synth_two_lane_cell_order",
    "synth_separator_column",
    "synth_picture_cell",
    "synth_radical_cell",
    "synth_wide_box_cell",
    "synth_dense_cell",
]


def _draw_lattice(page):
    page.draw_rect(fitz.Rect(*L.FRAME))
    for _kind, r in L.RULES:
        page.draw_rect(fitz.Rect(*r))
    for v in L.VERTS:
        page.draw_rect(fitz.Rect(*v))
    for rid, (y0, y1), cells in L.ROWS:
        if len(cells) == 1:
            page.insert_text((110, (y0 + y1) / 2), cells[0], fontsize=10)
        else:
            for t, x in zip(cells, (110, 175, 240)):
                if t:
                    page.insert_text((x, (y0 + y1) / 2), t, fontsize=10)


def _draw_pair(page):
    c = B.CELLS["pair_split"]
    for ln in c["lines"]:
        x0, y0, x1, y1 = (float(v) for v in ln.bbox)
        page.insert_text((x0, y0 + 10), ln.text, fontsize=11)


def _draw_fraction(page):
    d = json.loads((FIX / "real_drawn/frac_msquared.json").read_text())
    for ln in d["lines"]:
        for s in ln["spans"]:
            bb = s["bbox"]
            page.insert_text((bb[0], bb[1] + 9),
                             s["text"] or "", fontsize=10)
    for r in d["h_runs"]:
        page.draw_line(fitz.Point(r[0], r[1]),
                       fitz.Point(r[2], r[3]))


def _draw_banner(page):
    d = json.loads((FIX / "real_drawn/chem_banner.json").read_text())
    for r in d["rects"]:
        page.draw_rect(fitz.Rect(r[0], r[1], r[2], r[3]))
    for ln in d["lines"]:
        for s in ln["spans"]:
            bb = s["bbox"]
            page.insert_text((bb[0], bb[1] + 9),
                             s["text"] or "", fontsize=11)


def _draw_two_lane_cell(page):
    # One row band, two columns; left cell holds two narrow text
    # lanes with interleaved baselines (arrangement-truth shape:
    # stream order vs fenced order). Invented tokens only. Compact
    # frame (span_h < 0.5) to stay clear of the frame-scale veto.
    page.draw_rect(fitz.Rect(80, 100, 320, 210))
    page.draw_rect(fitz.Rect(199, 100, 201, 210))
    for i, t in enumerate(["amber", "brass", "copper"]):
        page.insert_text((90, 120 + i * 30), t, fontsize=10)
    for i, t in enumerate(["anna", "bera", "cora"]):
        page.insert_text((140, 132 + i * 30), t, fontsize=10)
    page.insert_text((220, 150), "note", fontsize=10)


def _draw_separator_column(page):
    # One cell holding formulas, a full-height single-token '=' run,
    # and legend words (separator-alignment shape). Interior vertical
    # keeps the lattice detectable; the run lives wholly in c0.
    page.draw_rect(fitz.Rect(80, 80, 320, 260))
    page.draw_rect(fitz.Rect(239, 80, 241, 260))
    for i, t in enumerate(["mass 3", "len 5", "time 7", "vol 9", "gap 2"]):
        page.insert_text((90, 110 + i * 30), t, fontsize=10)
    for i in range(5):
        page.insert_text((170, 110 + i * 30), "=", fontsize=10)
    for i, t in enumerate(["key a", "key b", "key c", "key d", "key e"]):
        page.insert_text((190, 110 + i * 30), t, fontsize=10)
    for i, t in enumerate(["tag one", "tag two"]):
        page.insert_text((250, 110 + i * 30), t, fontsize=10)


def _draw_picture_cell(page):
    # 2x2 lattice; bottom-left cell holds a real raster image plus a
    # caption line (image-in-cell shape). Compact (span_h < 0.5).
    page.draw_rect(fitz.Rect(90, 90, 310, 250))
    page.draw_rect(fitz.Rect(199, 90, 201, 250))
    page.draw_rect(fitz.Rect(90, 169, 310, 171))
    page.insert_text((100, 110), "top left entry", fontsize=10)
    page.insert_text((220, 110), "top right entry", fontsize=10)
    page.insert_text((220, 190), "bottom right notes", fontsize=10)
    page.insert_text((100, 182), "fig leaf", fontsize=10)
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 50, 50))
    try:
        pix.set_rect(pix.irect, (210, 220, 255))
    except Exception:  # noqa: BLE001 — uninitialized pixels still valid
        pass
    page.insert_image(fitz.Rect(100, 192, 150, 242),
                      stream=pix.tobytes("png"))


def _draw_radical_cell(page):
    # Compact 2x2 lattice; top-left cell holds text fragments plus
    # vector check-and-bar strokes hugging the baseline (residue shape).
    page.draw_rect(fitz.Rect(80, 100, 300, 220))
    page.draw_rect(fitz.Rect(189, 100, 191, 220))
    page.draw_rect(fitz.Rect(80, 159, 300, 161))
    page.insert_text((100, 120), "2", fontsize=9)
    page.insert_text((110, 120), "/", fontsize=9)
    page.insert_text((118, 120), "2", fontsize=9)
    page.draw_line(fitz.Point(100, 128), fitz.Point(102, 127))
    page.draw_line(fitz.Point(102, 127), fitz.Point(104, 132))
    page.draw_line(fitz.Point(104, 122), fitz.Point(112, 122))
    page.insert_text((220, 120), "ok one", fontsize=10)
    page.insert_text((100, 175), "ok two", fontsize=10)
    page.insert_text((210, 175), "ok three", fontsize=10)


def _draw_wide_box_cell(page):
    # Narrow c0, wide c1; wide cells hold two narrow ink lanes each
    # (oversized-box shape). Compact (span_h < 0.5).
    page.draw_rect(fitz.Rect(80, 90, 320, 250))
    page.draw_rect(fitz.Rect(139, 90, 141, 250))
    page.draw_rect(fitz.Rect(80, 169, 320, 171))
    page.insert_text((90, 110), "narrow", fontsize=10)
    page.insert_text((90, 190), "thin", fontsize=10)
    for y, pair in ((110, ("alpha", "beta")), (190, ("gamma", "delta"))):
        page.insert_text((150, y), pair[0], fontsize=10)
        page.insert_text((240, y), pair[1], fontsize=10)


def _draw_dense_cell(page):
    # Five ruled rows (past the frame-scale row gate); the tall top
    # row's left cell holds twelve stacked lines, neighbors one or two
    # (density shape). Single x-lane so no multi-lane noise.
    page.draw_rect(fitz.Rect(80, 50, 320, 350))
    page.draw_rect(fitz.Rect(199, 50, 201, 350))
    for y in (190, 230, 270, 310):
        page.draw_rect(fitz.Rect(80, y - 1, 320, y + 1))
    for i in range(12):
        page.insert_text((90, 62 + i * 10), "n%d" % (i + 1), fontsize=10)
    page.insert_text((220, 100), "solo", fontsize=10)
    page.insert_text((90, 210), "low a", fontsize=10)
    page.insert_text((220, 210), "low b", fontsize=10)


def build():
    PDFS.mkdir(parents=True, exist_ok=True)
    jobs = [
        ("synth_lattice_three_col", (400, 400), _draw_lattice),
        ("synth_split_pair_columns", (400, 400), _draw_pair),
        ("synth_stacked_fraction_vinculum", (595.32, 841.92),
         _draw_fraction),
        ("synth_shaded_banner_no_table", (612.0, 783.0), _draw_banner),
        ("synth_two_lane_cell_order", (400, 400), _draw_two_lane_cell),
        ("synth_separator_column", (400, 400), _draw_separator_column),
        ("synth_picture_cell", (400, 400), _draw_picture_cell),
        ("synth_radical_cell", (400, 400), _draw_radical_cell),
        ("synth_wide_box_cell", (400, 400), _draw_wide_box_cell),
        ("synth_dense_cell", (400, 400), _draw_dense_cell),
    ]
    for name, size, fn in jobs:
        doc = fitz.open()
        page = doc.new_page(width=size[0], height=size[1])
        fn(page)
        doc.save(str(PDFS / (name + ".pdf")))
        doc.close()
        print(f"wrote {name}.pdf")


def make_pin(name):
    clear_furniture_cache()
    pdf = str(PDFS / (name + ".pdf"))
    doc = fitz.open(pdf)
    try:
        page = doc[0]
        lay = segment_page(page)
        detect_page(lay, page)
        lay = resolve_page(lay, page)
        nodes = emit_nodes(lay)
    finally:
        doc.close()
    kinds = Counter(n.get("content", {}).get("type") for n in nodes)
    nd = [dict(n, page=1) for n in nodes]
    try:
        view = extract_page_view(pdf, 1)
    except Exception:  # noqa: BLE001 — harness view best effort
        view = None
    th = dict(DEFAULT_THRESHOLDS)
    statuses = {}
    if view is not None:
        for key, fn in (("fusion", check_fusion),
                        ("shatter", check_shatter)):
            try:
                r = fn(nd, 1, view, th)
                statuses[key] = {"status": str(r.status),
                                 "evidence": list(r.evidence[:3])}
            except Exception as exc:  # noqa: BLE001
                statuses[key] = {"status": "ERROR",
                                 "evidence": [str(exc)[:100]]}
    else:
        statuses = {"view": "UNAVAILABLE"}
    boxes = [(n, _box(n)) for n in nd]
    orphans_native = 0
    native = []
    doc2 = fitz.open(pdf)
    try:
        for _b in doc2[0].get_text("dict").get("blocks", []):
            for _ln in _b.get("lines", []):
                _t = "".join(_s.get("text", "")
                             for _s in _ln.get("spans", []))
                _bb = _ln.get("bbox", [0, 0, 0, 0])
                native.append({"text": " ".join(_t.split())[:80],
                               "cx": (_bb[0] + _bb[2]) / 2,
                               "cy": (_bb[1] + _bb[3]) / 2})
    finally:
        doc2.close()
    homing = {}
    for _ni, _nl in enumerate(native):
        _best, _best_area = None, None
        for _idx, (_n, _nb) in enumerate(boxes):
            if (_nb is not None and _nb[0] - 2 <= _nl["cx"] <= _nb[2] + 2
                    and _nb[1] - 2 <= _nl["cy"] <= _nb[3] + 2):
                _area = max(_nb[2] - _nb[0], 0) * max(_nb[3] - _nb[1], 0)
                if _best_area is None or _area < _best_area:
                    _best, _best_area = _idx, _area
        _nl["home"] = _best
        if _best is None:
            orphans_native += 1
        else:
            homing.setdefault(str(_best), []).append(_ni)
    orphans_layout = 0
    latex = [str(n.get("content", {}).get("latex", ""))
             for n in nodes
             if n.get("content", {}).get("type") == "equation"]
    art = {"page": pdf, "nodes": len(nd), "kinds": dict(kinds),
           "statuses": statuses,
           "orphans": orphans_native + orphans_layout,
           "orphans_native": orphans_native,
           "orphans_layout": orphans_layout,
           "flags": {}, "texts": {},
           "node_kinds": [n.get("content", {}).get("type")
                          for n in nodes],
           "homing": homing,
           "native": [{"text": n["text"], "home": n["home"]}
                      for n in native],
           "equations": len(latex), "latex": latex}
    for n in nodes:
        c = n.get("content", {})
        art["texts"].setdefault(c.get("type"), []).append(
            " ".join(node_full_text(n).split()))
    (PINS / (name + ".json")).write_text(json.dumps(art))
    print(f"wrote {name}.json nodes={len(nd)} kinds={dict(kinds)}")


def main():
    only_pins = "--pins-only" in sys.argv
    if not only_pins:
        build()
    for name in SPECS:
        make_pin(name)


if __name__ == "__main__":
    main()
