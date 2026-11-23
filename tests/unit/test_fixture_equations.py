"""Equation-heavy fixtures: vector/fraction/display math survives end to end.

Fixtures in fixtures/pdfs (vendored single pages, see README).
No test in this file may reach outside the repo.
"""
import json
from pathlib import Path

import fitz

from learning_platform.pipeline.document.detect import detect_page
from learning_platform.pipeline.document.emit import emit_nodes
from learning_platform.pipeline.document.resolve import resolve_page
from learning_platform.pipeline.document import segment as segment_mod

FIX = Path(__file__).parent / "fixtures" / "pdfs"


def _run(name, tree=False):
    segment_mod.clear_furniture_cache()
    doc = fitz.open(str(FIX / name))
    try:
        lay = segment_mod.segment_page(doc[0])
        detect_page(lay, doc[0])
        lay = resolve_page(lay, doc[0])
        return emit_nodes(lay, math_tree=tree)
    finally:
        doc.close()


def test_equation_page_vec_and_frac_latex() -> None:
    # 04d p2: motion equations with vectors + fractions. Exact latex
    # pinned per render; legacy and tree differ only on eq7 where the
    # tree builds a real frac (v 0 / 2 -> \frac{v0}{2}). Both must keep
    # every equation's ink: no drops, no merges.
    legacy = [
        r"d = v_{ave.} t = \frac{1}{2} vt \to \vec{d} = \frac{1}{2} vt = \frac{1}{2} (at) t = \frac{1}{2} at^{2}",
        r"\vec{d} = \vec{v}_{o} t + \frac{1}{2} \vec{a} t^{2}",
        r"\vec{a}_{ave.} = v - t v_{0} = Δ t v = Δ Δ v t",
        r"Δ = v v - v_{0} = \vec{a} t",
        r"d = (v_{ave.}) (t)",
        r"v = at",
        r"v_{ave.} = v 0 / 2 + v",
        r"v_{ave.} = \cancel{v_{0}} + 2 v = 0 + 2 v = v 2 = 1 2 v",
    ]
    treed = list(legacy)
    treed[6] = r"v_{ave.} = \frac{v0}{2} + v"
    for tree, want in ((False, legacy), (True, treed)):
        nodes = _run("e_equations.pdf", tree=tree)
        got = [n["content"]["latex"]
               for n in nodes if n.get("content", {}).get("type") == "equation"]
        assert got == want


def test_equation_count_stable() -> None:
    # 8 display equations on the page; count is the routing invariant.
    nodes = _run("e_equations.pdf")
    eqs = [n for n in nodes if n.get("content", {}).get("type") == "equation"]
    assert len(eqs) == 8


def test_worksheet_equation_stubs_stay_equations() -> None:
    # 01d p2 worksheet: 18 equation stubs (F=ma steps). None may be
    # retyped as prose or folded into a table.
    nodes = _run("n_worksheet.pdf")
    eqs = [n for n in nodes if n.get("content", {}).get("type") == "equation"]
    assert len(eqs) == 18
