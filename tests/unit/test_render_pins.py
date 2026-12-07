"""Regression re-runs against committed render pins.

Single renderer: each pin is one deterministic tree run. See README
for the contract (behavior lock, NOT ground truth).
"""

import json
from collections import Counter
from pathlib import Path

import pymupdf as fitz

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
        nodes = emit_nodes(lay)
    finally:
        doc.close()
    kinds = dict(Counter(n.get("content", {}).get("type") for n in nodes))
    lx = [
        n["content"].get("latex", "")
        for n in nodes
        if n.get("content", {}).get("type") == "equation"
    ]
    return kinds, len(nodes), lx, list(lay.tree_misses)


def test_render_pins_cover_all_fixtures():
    pdfs = sorted(p.stem for p in PDFS.glob("*.pdf"))
    pins = sorted(p.stem for p in PINS.glob("*.json"))
    assert pins, "render pins missing — run extract_page.py per fixture"
    assert pins == pdfs, f"pin coverage gap: {[p for p in pdfs if p not in pins]}"


def test_render_pins_match():
    for pin in sorted(PINS.glob("*.json")):
        want = json.loads(pin.read_text())
        kinds, nodes, lx, misses = _run(pin.stem)
        assert kinds == want["kinds"], f"{pin.stem}: kinds drift"
        assert nodes == want["nodes"], f"{pin.stem}: node count drift"
        assert lx == want["latex"], f"{pin.stem}: equation latex drift"
        assert misses == [], f"{pin.stem}: tree misses {misses!r}"
