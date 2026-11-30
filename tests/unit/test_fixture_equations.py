"""Equation-heavy fixtures: vector/fraction/display math survives end to end.

Fixtures in fixtures/pdfs (vendored single pages, see README).
No test in this file may reach outside the repo.
"""
from pathlib import Path

import fitz

from learning_platform.pipeline.document import segment as segment_mod
from learning_platform.pipeline.document.detect import detect_page
from learning_platform.pipeline.document.emit import emit_nodes
from learning_platform.pipeline.document.resolve import resolve_page

FIX = Path(__file__).parent / "fixtures" / "pdfs"


def _run(name):
    segment_mod.clear_furniture_cache()
    doc = fitz.open(str(FIX / name))
    try:
        lay = segment_mod.segment_page(doc[0])
        detect_page(lay, doc[0])
        lay = resolve_page(lay, doc[0])
        return emit_nodes(lay)
    finally:
        doc.close()


def test_equation_page_vec_and_frac_latex() -> None:
    # 04d p2: motion equations with vectors + fractions. Exact latex
    # pinned per render on the single tree path.
    # Print-verified by zoom (stacked vincula, no slash ink): eq2 is
    # three stacked fracs (v-v0)/t = dv/t = dv/dt; eq6 stacks (v0+v)/2;
    # eq7 stacks (cancelled v0+v)/2 = (0+v)/2 = v/2 = half-v. Fixed
    # 2026-11-25: splitter law admits the tall vinculum (short rule,
    # outside every ruled box); tree stacks +v inside the numerator.
    # Order re-pinned 2026-11-26 per user print verdict (new order
    # correct: ave-a first, displacement pair last).
    want = [
        r"\vec{a}_{ave.} = \frac{v-v_{0}}{t} = \frac{Δv}{t} = \frac{Δv}{Δt}",
        r"Δ = v v - v_{0} = \vec{a} t",
        r"d = (v_{ave.}) (t)",
        r"v = at",
        r"v_{ave.} = \frac{v_{0}+v}{2}",
        (r"v_{ave.} = \frac{\cancel{v_{0}}+v}{2} = "
         r"\frac{0+v}{2} = \frac{v}{2} = \frac{1}{2} v"),
        (r"d = v_{ave.} t = \frac{1}{2} vt \to \vec{d} = \frac{1}{2} vt = "
         r"\frac{1}{2} (at) t = \frac{1}{2} at^{2}"),
        r"\vec{d} = \vec{v}_{o} t + \frac{1}{2} \vec{a} t^{2}",
    ]
    nodes = _run("e_equations.pdf")
    got = [n["content"]["latex"]
           for n in nodes if n.get("content", {}).get("type") == "equation"]
    assert got == want


def test_equation_count_stable() -> None:
    # 8 display equations on the page; count is the routing invariant.
    nodes = _run("e_equations.pdf")
    eqs = [n for n in nodes if n.get("content", {}).get("type") == "equation"]
    assert len(eqs) == 8


def test_native_equation_geometry_and_source_lineage() -> None:
    from learning_platform.pipeline.document.extraction import capture_page

    segment_mod.clear_furniture_cache()
    with fitz.open(str(FIX / "e_equations.pdf")) as doc:
        page = doc[0]
        extraction = capture_page(page, "native-geometry-fixture", 1)
        layout = segment_mod.segment_page(
            page,
            doc_id="e_equations.pdf",
            extraction_context=extraction,
        )
        detect_page(layout, page)
        layout = resolve_page(layout, page, extraction_context=extraction)
        nodes = emit_nodes(layout)

    equations = [
        node for node in nodes
        if node.get("content", {}).get("type") == "equation"
    ]
    trees = [
        node.get("metadata", {}).get("math_reconstruction", {}).get("node")
        for node in equations
    ]
    references = {
        reference
        for tree in trees
        for reference in tree.get("source_references", ())
    }

    assert len(equations) == 8
    assert all(tree and tree.get("bbox") for tree in trees)
    assert len(references) >= 8
    assert all(reference.startswith("native-geometry-fixture/page/1/")
               for reference in references)


def test_math_depth_limit_reaches_production_emission() -> None:
    from learning_platform.pipeline.document.extraction import ExtractionLimits, capture_page

    segment_mod.clear_furniture_cache()
    with fitz.open(str(FIX / "e_equations.pdf")) as doc:
        page = doc[0]
        extraction = capture_page(
            page,
            "math-depth-fixture",
            1,
            limits=ExtractionLimits(max_math_depth=0),
        )
        layout = segment_mod.segment_page(
            page,
            doc_id="e_equations.pdf",
            extraction_context=extraction,
        )
        detect_page(layout, page)
        layout = resolve_page(layout, page, extraction_context=extraction)
        nodes = emit_nodes(layout)

    equations = [
        node for node in nodes
        if node.get("content", {}).get("type") == "equation"
    ]
    assert equations
    reconstructions = [
        node.get("metadata", {}).get("math_reconstruction", {})
        for node in equations
    ]
    assert all(item.get("status") == "preserved_unresolved" for item in reconstructions)
    assert all(
        "math_depth_limit_exceeded" in item.get("diagnostics", [])
        for item in reconstructions
    )


def test_worksheet_equation_stubs_stay_equations() -> None:
    # 01d p2 worksheet: 18 equation stubs (F=ma steps). None may be
    # retyped as prose or folded into a table.
    nodes = _run("n_worksheet.pdf")
    eqs = [n for n in nodes if n.get("content", {}).get("type") == "equation"]
    assert len(eqs) == 18
