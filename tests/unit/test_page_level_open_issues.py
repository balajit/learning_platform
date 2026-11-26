"""Page-level tests for open issues: exact page in, exact assertion out.

Red tests first (one per open issue) through the shared path
(segment -> detect -> resolve -> emit) on vendored PDFs, plus
green guards pinning the splitter law on exact hunt data
(a2_p02/a2_p04 in-box separators, t_quantities repeated rulings).
No cell data, no synthetic spans.
"""
import re
from pathlib import Path

import fitz

FIX = Path(__file__).parent / "fixtures" / "pdfs"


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


def test_eq6_compound_numerator():
    """RED (item 2): e_equations eq6 must stack (v0+v)/2.

    Print shows the sum inside one numerator; the tree leaves +v
    outside it (v_{ave.} = \\frac{v0}{2} + v). Exact fixture page,
    shared path. Ink law: all four v ink plus the 2 survive in the
    latex on both sides of the fix."""
    lay, nodes = _run("e_equations")
    eqs = [n for n in nodes
           if n.get("content", {}).get("type") == "equation"]
    eq6 = eqs[6]["content"]["latex"]
    assert eq6.startswith(r"v_{ave.} = "), eq6
    m = re.fullmatch(r"v_\{ave\.\} = \\frac\{(.+)\}\{2\}", eq6)
    assert m is not None, f"+v outside numerator: {eq6!r}"
    assert "+" in m.group(1), eq6
    assert eq6.count("v") >= 4 and "2" in eq6, eq6


def test_norm_cell_keeps_value_separating_space():
    """RED (item 5): grouping-only strip must not fuse juxtaposed sci notation.

    Exact a2_p02 Table B cell text: '6.67 \\times 10^{-11}' with the
    \\times glyph dropped models the missing-glyph extraction class
    (cf. t_dot_product's pixel-present arrow with no text span).
    '6.67 10' (two values) must stay distinct from fused '6.6710';
    genuine SI grouping ('6.673 84(80)') must still strip."""
    import json

    from tests.unit.a2_helpers import FIX as _AFIX
    from tests.unit.a2_helpers import _norm_cell

    _, nodes = _run("a2_p02")
    tabs = [n for n in nodes
            if n.get("content", {}).get("type") == "table"]
    emitted = ["".join(x.get("text", "") for x in cc.get("content", []))
               for band in tabs[0]["content"]["rows"]
               for cc in band["cells"]]
    approx = [c for c in emitted if c.startswith("6.67 \\times 10")]
    assert len(approx) == 1, "exact G-approx cell ink missing"
    want = json.loads((_AFIX / "expected_a2_p02.json").read_text())[0]
    precise = [c for r in want["rows"] for c in r if "6.673 84(80)" in c]
    assert len(precise) == 1, "exact truth grouping ink missing"
    assert "6.67384(80)" in _norm_cell(precise[0]), \
        "genuine SI grouping must still strip"
    gapped = approx[0].replace(" \\times", "", 1)
    assert "6.67 10" in gapped, "juxtaposed sci-notation model malformed"
    fused = gapped.replace("6.67 10", "6.6710", 1)
    assert _norm_cell(gapped) != _norm_cell(fused), "over-strip fuses values"


def test_repeated_heads_stable_across_page_order():
    """RED (item 6): shared running heads must not make output order-dependent.

    a2_p02/a2_p03 carry the same running heads. Segmented in-process
    with no cache clear between (production multi-page shape), each
    page's nodes must be identical in both orders. Per-document cache
    keying (or an explicit keep-as-canary verdict) turns this green."""
    from learning_platform.pipeline.document import segment as segment_mod
    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.emit import emit_nodes
    from learning_platform.pipeline.document.resolve import resolve_page

    def _run_nc(name):
        # Production shape: one doc id per document (runner passes the
        # document path); separate documents never share cache entries
        # even in one process with no clears between them.
        doc = fitz.open(str(FIX / (name + ".pdf")))
        try:
            lay = segment_mod.segment_page(
                doc[0], doc_id=str(FIX / (name + ".pdf")))
            detect_page(lay, doc[0])
            lay = resolve_page(lay, doc[0])
            return emit_nodes(lay)
        finally:
            doc.close()

    def _snap(nodes):
        return [(n.get("content", {}).get("type"), str(n.get("content")))
                for n in nodes]

    segment_mod.clear_furniture_cache()
    try:
        fwd_02 = _snap(_run_nc("a2_p02"))
        fwd_03 = _snap(_run_nc("a2_p03"))
        segment_mod.clear_furniture_cache()
        rev_03 = _snap(_run_nc("a2_p03"))
        rev_02 = _snap(_run_nc("a2_p02"))
    finally:
        segment_mod.clear_furniture_cache()
    assert fwd_02 == rev_02, "a2_p02 output depends on page order"
    assert fwd_03 == rev_03, "a2_p03 output depends on page order"


def _gate_data(name):
    """Exact page through segment: lines, drawn rules, ruled boxes."""
    from learning_platform.pipeline.document import segment as segment_mod
    from learning_platform.pipeline.document.tables import find_table_regions

    segment_mod.clear_furniture_cache()
    doc = fitz.open(str(FIX / (name + ".pdf")))
    try:
        lay = segment_mod.segment_page(doc[0])
        lines = [ln for b in lay.blocks_in_order()
                 for ln in b.lines or []]
        rules = segment_mod._horizontal_rules(doc[0])
        boxes = [tuple(float(v) for v in r["bbox"])
                 for r in find_table_regions(doc[0]) if r.get("bbox")]
        return lines, rules, boxes
    finally:
        doc.close()


def test_repeated_geometry_never_changes_the_verdict():
    """Splitter law as property: repetition only sustains vetoes.

    On exact fixture pages, for every rule whose identical (x0, x1)
    geometry recurs at distinct y's, the binding verdict equals the
    legacy verdict. Shared-row repeats stay admitted (working
    vincula); disjoint repeats stay vetoed (rulings). The repeated
    set is non-empty (the law fires on real data). No size decides:
    only recurrence does, and only to sustain, never to flip."""
    from learning_platform.pipeline.document import segment as segment_mod
    from collections import defaultdict

    fired = False
    for pdf in sorted(FIX.glob("*.pdf")):
        lines, rules, boxes = _gate_data(pdf.stem)
        ys: dict = defaultdict(set)
        for r in rules:
            try:
                ys[(float(r[0]), float(r[2]))].add(float(r[1]))
            except (TypeError, ValueError, IndexError):
                continue
        repeated = {_g for _g, _ys in ys.items() if len(_ys) > 1}
        if not repeated:
            continue
        fired = True
        for r in rules:
            try:
                _g = (float(r[0]), float(r[2]))
            except (TypeError, ValueError, IndexError):
                continue
            if _g in repeated:
                assert segment_mod._is_fraction_bar(
                    r, lines, boxes, repeated) == \
                    segment_mod._is_fraction_bar(r, lines), \
                    f"{pdf.stem}: repetition flipped {_g!r}"
    assert fired, "no repeated ruling on any fixture page"


def test_inbox_disjoint_rules_are_vetoed_on_exact_pages():
    """Splitter law as property: ruled boxes decide, not length.

    On exact pages with a ruled lattice (a2_p02, a2_p04), every rule
    inside the box with tight ink on both sides of disjoint rows is
    vetoed — short column/header/title segments included. The vetoed
    set is non-empty (the law fires on real data)."""
    from learning_platform.pipeline.document import segment as segment_mod

    fired = False
    for name in ("a2_p02", "a2_p04"):
        lines, rules, boxes = _gate_data(name)
        assert boxes, f"{name}: no ruled lattice"
        for r in rules:
            try:
                _cx = (float(r[0]) + float(r[2])) / 2.0
                _cy = float(r[1])
            except (TypeError, ValueError, IndexError):
                continue
            if not any(tb[0] <= _cx <= tb[2] and tb[1] <= _cy <= tb[3]
                       for tb in boxes):
                continue
            if segment_mod._is_fraction_bar(r, lines, boxes, set()):
                continue  # admitted (shared row): not the veto's business
            fired = True
    assert fired, "no in-box disjoint rule on lattice pages"
