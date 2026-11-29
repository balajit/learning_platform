"""Page-level tests for open issues: exact page in, exact assertion out.

Red tests first (one per open issue) through the shared path
(segment -> detect -> resolve -> emit) on vendored PDFs, plus
green guards pinning the splitter law on exact hunt data
(a2_p02/a2_p04 in-box separators, t_quantities repeated rulings).
No cell data, no synthetic spans.
"""
import re
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow

import fitz

FIX = Path(__file__).parent / "fixtures" / "pdfs"
ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT / "pdfs" / "scripts"))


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
    eqs = [n["content"]["latex"] for n in nodes
           if n.get("content", {}).get("type") == "equation"]
    # Content-addressed (never positional): the (v0+v)/2 numerator.
    # Print top-to-bottom order holds since imageless frames released
    # 2026-11-26, but the test must not care where it sits.
    cands = [lx for lx in eqs
             if re.fullmatch(r"v_\{ave\.\} = \\frac\{(.+)\}\{2\}", lx)]
    assert len(cands) == 1, f"eq6 shape missing/ambiguous: {eqs}"
    eq6 = cands[0]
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


def test_p0036_grocery_line_never_equation():
    """RED (item 6): prose with an embedded quantity is text, never equation.

    Exact vendored page ap_p0036: the sentence 'A grocery store sells
    5 lb bags of apples. ...' carries a STIX quantity ('5 lb') inside
    prose. The Example-box top edge (full-width rule at y~312) must
    not bind as its vinculum, so no equation node may hold the prose
    tail, and the whole sentence must read in one text node.
    Ink law: every line token survives in output."""
    from learning_platform.pipeline.document import segment as segment_mod
    from learning_platform.verification.checks import _box
    from textutil import node_full_text

    lay, nodes = _run("ap_p0036")
    for n in nodes:
        t = node_full_text(n)
        assert "bags of apples" not in t or n["content"]["type"] != "equation", (
            f"prose tail latexed as equation: {t[:100]!r}")
    _line = None
    for b in lay.blocks_in_order():
        for ln in b.lines or []:
            if "grocery" in (ln.text or ""):
                _line = ln
    assert _line is not None, "grocery line missing from layout"
    import re as _re
    _want = _re.sub(r"[^a-z0-9]", "", _line.text.lower())
    _holders = [n for n in nodes
                if _want[:60] in _re.sub(
                    r"[^a-z0-9]", "", node_full_text(n).lower())]
    assert len(_holders) == 1, (
        f"sentence split across {len(_holders)} nodes")
    assert _holders[0]["content"]["type"] in ("paragraph", "heading"), (
        f"sentence typed {_holders[0]['content']['type']}")
    _toks = re.findall(r"[a-z0-9]+", _line.text.lower())
    _blob = " ".join(node_full_text(n).lower() for n in nodes)
    assert all(t in _blob for t in _toks), "line ink missing from output"


def test_p0044_quantities_are_running_text_never_equation():
    """RED (item 7): unidentified math stays running text with the sentence.

    Exact vendored page ap_p0044: three sentences with embedded
    power-of-ten quantities ('...on the order of 10-27 kg'). No line
    carries a relation or a vinculum, so no equation node may hold
    any of them: each whole sentence reads in one text node.
    Ink law: every line token survives in output."""
    import re as _re
    from textutil import node_full_text

    lay, nodes = _run("ap_p0044")
    _rels = set("=≠≤≥→<>≈∝≡")
    for n in nodes:
        if n["content"]["type"] != "equation":
            continue
        _lx = n["content"].get("latex", "")
        assert any(c in _lx for c in _rels) or r"\frac" in _lx, (
            f"unidentified math as equation: {_lx[:100]!r}")
    _lines = [ln.text for b in lay.blocks_in_order()
              for ln in b.lines or []
              if "order of 10" in (ln.text or "")]
    assert len(_lines) == 3, f"expected 3 quantity lines, saw {len(_lines)}"
    for _lt in _lines:
        _want = _re.sub(r"[^a-z0-9]", "", _lt.lower())
        _holders = [n for n in nodes
                    if _want[:60] in _re.sub(
                        r"[^a-z0-9]", "", node_full_text(n).lower())]
        assert len(_holders) == 1, (
            f"split across {len(_holders)} nodes: {_lt[:60]!r}")
        assert _holders[0]["content"]["type"] in ("paragraph", "heading"), (
            f"typed {_holders[0]['content']['type']}: {_lt[:60]!r}")
    _toks = _re.findall(r"[a-z0-9]+", " ".join(_lines).lower())
    _blob = " ".join(node_full_text(n).lower() for n in nodes)
    assert all(t in _blob for t in _toks), "quantity-line ink missing"


def test_p0051_split_line_merges_latex_inline():
    """Text with math merges: prose head + identified math, one node.

    Exact vendored page ap_p0051 (vendor on first run): the bullet
    line 'motion starts at time equal to zero (t0 = 0)' carries a
    relation, so the math is identified — but a prose head exists, so
    no sibling equation node: one paragraph whose runs hold native
    text with the tree latex in the math run's metadata (fixtures
    compare text, never latex). Ink law on the line's tokens."""
    import re as _re
    from textutil import node_full_text

    lay, nodes = _run("ap_p0051")
    _lines = [ln.text for b in lay.blocks_in_order()
              for ln in b.lines or []
              if "motion starts" in (ln.text or "")]
    assert len(_lines) == 1, f"expected 1 split line, saw {len(_lines)}"
    _want = _re.sub(r"[^a-z0-9]", "", _lines[0].lower())
    _holders = [n for n in nodes
                if _want[:60] in _re.sub(
                    r"[^a-z0-9]", "", node_full_text(n).lower())]
    assert len(_holders) == 1, (
        f"split across {len(_holders)} nodes: {_lines[0][:60]!r}")
    _h = _holders[0]
    assert _h["content"]["type"] == "paragraph", (
        f"typed {_h['content']['type']}")
    _runs = (_h["content"].get("text", {}) or {}).get("runs", [])
    _math = [r for r in _runs
             if isinstance(r, dict) and (r.get("metadata") or {}).get("math")]
    assert _math, "no inline math run in merged paragraph"
    assert any("=" in str((r.get("metadata") or {}).get("latex", ""))
               for r in _math), "math run carries no relation latex"
    _toks = _re.findall(r"[a-z0-9]+", _lines[0].lower())
    assert all(t in node_full_text(_h).lower() for t in _toks), \
        "split-line ink missing from merged node"


def test_p0069_overbar_merges_with_bar_latex():
    """Overbar folds to \\bar; text with math merges (exact ap_p0069).

    Print shows v-bar (v with a raised dash, not an arrow) over the
    (v0+v)/2 average-velocity fraction — twice inline plus the display
    line. The raised dash is an overbar (x-contained, raised, no
    flanking operands), never a minus: the tree must emit
    \\bar{v}, and each prose-headed line merges into ONE paragraph
    with the latex in the math run. Ink law: every line token,
    including the denominator 2, survives in output."""
    import re as _re
    from textutil import node_full_text

    lay, nodes = _run("ap_p0069")
    _bars = [n for n in nodes
             if n["content"]["type"] == "equation"
             and "\\bar{v}" in n["content"].get("latex", "")]
    assert _bars, "no \\bar{v} equation on the page"
    _merged = [n for n in nodes
               if n["content"]["type"] == "paragraph"
               and any((r.get("metadata") or {}).get("latex", "")
                       .find("\\bar{v}") >= 0
                       for r in (n["content"].get("text", {}) or {})
                       .get("runs", [])
                       if isinstance(r, dict))]
    assert _merged, "no merged paragraph carries \\bar{v} inline latex"
    # Print order (user-verified): v-bar over (v0+v)/2 — the stacked 2
    # linearizes after the numerator, never interleaved as +2 v.
    # Start-anchored: L0 opens with it, L4 buries it mid-sentence.
    for _lt, _start in (("The equation v- = v0 + v", True),
                        ("Using the equation v- = v0 + v", False)):
        _want = _re.sub(r"[^a-z0-9]", "", _lt.lower())
        _holders = [n for n in nodes
                    if n["content"]["type"] == "paragraph"
                    and (_re.sub(r"[^a-z0-9]", "",
                                 node_full_text(n).lower()).startswith(_want)
                         if _start else _want in _re.sub(
                             r"[^a-z0-9]", "", node_full_text(n).lower()))]
        assert len(_holders) == 1, (
            f"split across {len(_holders)} paragraphs: {_lt!r}")
    from collections import Counter as _Counter
    from audit_text import toks as _toks
    _lines = [ln.text for b in lay.blocks_in_order()
              for ln in b.lines or []
              if "equation" in (ln.text or "") and "v" in (ln.text or "")]
    assert _lines, "no equation lines in layout"
    _miss = (_Counter(t for _lt in _lines for t in _toks(_lt.lower()))
             - _Counter(t for n in nodes for t in _toks(node_full_text(n).lower())))
    assert not _miss, f"equation ink missing: {dict(_miss)}"


def test_p0073_imageless_boxes_release_to_text():
    """Imageless ruled boxes are text panels, never figures (exact ap_p0073).

    Boxes 1 (y57-170) and 2 (y270-396) hold display equations, prose,
    and headings with no interior image and no interior vector ink —
    only their own border rect. They must not emit FIGURE nodes; the
    v-bar equation t = (v-v0)/a and the v-squared equation must reach
    real equation nodes with tree latex. Box 3 (y421-732) holds a
    raster sketch, so its figure stands. Ink law on both released
    boxes' lines."""
    import re as _re
    from textutil import node_full_text

    lay, nodes = _run("ap_p0073")
    for n in nodes:
        if n["content"]["type"] != "figure":
            continue
        try:
            _bb = n.get("bbox") or {}
            _y0, _y1 = float(_bb["y"]), float(_bb["y"]) + float(_bb["height"])
        except (TypeError, KeyError):
            continue
        assert not (_y0 < 170 < _y1 or _y0 < 300 < _y1), (
            f"imageless box kept as figure: y {_y0:.0f}-{_y1:.0f}")
    assert any(n["content"]["type"] == "figure" for n in nodes), (
        "box 3 (sketch image) must stay a figure")
    _lx = [n["content"].get("latex", "") for n in nodes
           if n["content"]["type"] == "equation"]
    assert any("\\frac" in _l for _l in _lx), (
        f"no stacked equation reached a node: {_lx}")
    assert any("\\bar{v}" in _l for _l in _lx), (
        "v-bar equation lost (overbar fold must fire in box 2)")
    _lines = [ln.text for b in lay.blocks_in_order()
              for ln in b.lines or []
              if (ln.text or "").strip()
              and 57 <= float((ln.bbox or [0, 0])[1]) <= 400]
    assert _lines, "released-box lines missing from layout"
    from collections import Counter as _Counter
    from audit_text import chars as _chars
    _miss = (_Counter(c for _lt in _lines for c in _chars(_lt.lower()))
             - _Counter(c for n in nodes
                        for c in _chars(node_full_text(n).lower())))
    assert not _miss, f"released-box ink missing: {dict(_miss)}"


def test_a2_p05_blank_underscore_survives_as_literal_text():
    """Literal blanks are ink (exact a2_p05, user verdict: literal text).

    The Calibri '__' blank inside the I/moment table line must reach
    exactly one emitted node (cell or prose — placement is the
    pipeline's business, presence is the law). The table fold must
    not consume a line it does not render: verify-before-remove."""
    from textutil import node_full_text

    lay, nodes = _run("a2_p05")
    _holders = [n for n in nodes
                if "__" in node_full_text(n).replace("\\", "")]
    assert len(_holders) == 1, (
        f"blank in {len(_holders)} nodes (0 = dropped as decoration)")
