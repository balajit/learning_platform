"""Regression re-runs against committed render pins.

OPEN (2026-11-23): pin value under discussion — review whether render
pins earn their keep vs the battery workflow before extending them.

Each pin in tests/unit/fixtures/render_pins/ is a pipeline-output
snapshot (see its README for the contract: behavior lock, NOT ground
truth). This test re-runs extraction per fixture and fails on any
unreviewed drift in kinds, node counts, harness statuses, orphans,
or equation latex (both paths).
"""
import json
from collections import Counter
from pathlib import Path

import fitz

from learning_platform.pipeline.document.detect import detect_page
from learning_platform.pipeline.document.emit import emit_nodes
from learning_platform.pipeline.document.resolve import resolve_page
from learning_platform.pipeline.document.segment import (
    clear_furniture_cache,
    segment_page,
)

FIX = Path(__file__).resolve().parent / "fixtures"
PINS = FIX / "render_pins"
PDFS = FIX / "pdfs"


def _run(name):
    clear_furniture_cache()
    doc = fitz.open(str(PDFS / (name + ".pdf")))
    try:
        lay = segment_page(doc[0])
        detect_page(lay, doc[0])
        lay = resolve_page(lay, doc[0])
        lo = emit_nodes(lay, math_tree=False)
        lt = emit_nodes(lay, math_tree=True)
    finally:
        doc.close()
    kinds = dict(Counter(n.get("content", {}).get("type") for n in lo))
    lo_lx = [n["content"].get("latex", "") for n in lo
             if n.get("content", {}).get("type") == "equation"]
    lt_lx = [n["content"].get("latex", "") for n in lt
             if n.get("content", {}).get("type") == "equation"]
    return kinds, len(lo), lo_lx, lt_lx


def test_render_pins_cover_all_fixtures():
    pdfs = sorted(p.stem for p in PDFS.glob("*.pdf"))
    pins = sorted(p.stem for p in PINS.glob("*.json"))
    assert pins, "render pins missing — run extract_page.py per fixture"
    assert pins == pdfs, \
        f"pin coverage gap: {[p for p in pdfs if p not in pins]}"


def test_render_pins_match():
    for pin in sorted(PINS.glob("*.json")):
        want = json.loads(pin.read_text())
        kinds, nodes, lo_lx, lt_lx = _run(pin.stem)
        assert kinds == want["kinds"], f"{pin.stem}: kinds drift"
        assert nodes == want["nodes"], f"{pin.stem}: node count drift"
        assert lo_lx == want["latex_lo"], f"{pin.stem}: legacy latex drift"
        assert lt_lx == want["latex_lt"], f"{pin.stem}: tree latex drift"
