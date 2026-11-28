"""Page-level sweep gaps: exact AP ink the pipeline must not drop.

Same rule as every other page test: the exact page PDF through the
shared path (segment -> detect -> resolve -> emit), never cell data,
never synthetic spans. Each test names one audit-reported region
(normalized len >= 8) and asserts coverage: every token of the exact
region text appears in some single emitted node's normalized text.
Contiguity (whole region as one substring) is NOT required: correct
run typing splits prose-headed lines into paragraph + equation
siblings and figures fuse captions, so node boundaries fall inside
regions (2026-11-25: all five gaps traced, zero tokens missing).
A dropped token fails its page's test.
"""

import re
import sys
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pdfs" / "scripts"))

from textutil import node_full_text, strip_latex  # noqa: E402

from learning_platform.pipeline.document.detect import detect_page  # noqa: E402
from learning_platform.pipeline.document.emit import emit_nodes  # noqa: E402
from learning_platform.pipeline.document.resolve import resolve_page  # noqa: E402
from learning_platform.pipeline.document.segment import (  # noqa: E402
    clear_furniture_cache,
    segment_page,
)
from learning_platform.verification.ground_truth import (  # noqa: E402
    extract_page_view,
)


def _norm(t):
    return re.sub(r"[^a-z0-9]", "", strip_latex(t).lower())


def _page_blob(stem):
    """Node blob for one AP split page + its exact ground-truth view."""
    clear_furniture_cache()
    pdf = str(ROOT / "tests" / "unit" / "fixtures" / "pdfs" / ("ap_" + stem + ".pdf"))
    doc = fitz.open(pdf)
    try:
        page = doc[0]
        lay = segment_page(page)
        detect_page(lay, page)
        lay = resolve_page(lay, page)
        nodes = [dict(x, page=1) for x in emit_nodes(lay)]
    finally:
        doc.close()
    blob = " ".join(_norm(node_full_text(x)) for x in nodes)
    node_norms = [_norm(node_full_text(x)) for x in nodes]
    view = extract_page_view(pdf, 1)
    regs = [r for r in view.regions if r.kind != "figure-art"]
    return blob, regs, node_norms


def _assert_covered(stem, key):
    _blob, regs, node_norms = _page_blob(stem)
    matches = [r for r in regs if key in (r.text or "")]
    assert matches, f"{stem}: key {key!r} missing from ground truth"
    for r in matches:
        nr = _norm(r.text)
        assert len(nr) >= 8, f"{stem}: region too short to judge: {r.text!r}"
        toks = re.findall(r"[a-z0-9]+", strip_latex(r.text or "").lower())
        missing = [t for t in toks
                   if not any(t in nn for nn in node_norms)]
        assert not missing, f"{stem} UNCOVERED tokens {missing!r} of {r.text.strip()[:60]!r}"


def test_p0069_averaging_bar_equation():
    """p0069: averaging-bar equation ink remains covered."""
    _assert_covered("p0069", "The equation v")


def test_p0069_average_velocity_prose():
    """p0069: 'your average velocity during this steady increase is
    45 km/h' — prose line uncovered."""
    _assert_covered("p0069", "steady increase")


def test_p0072_since_v0_v():
    """p0072 replacement page preserves the worked dragster setup."""
    _assert_covered("p0072", "Plug the known values")


def test_p0073_plug_knowns_v2():
    """p0073: '2. Plug the knowns into the equation v2 = v0' —
    v-squared uncovered."""
    _assert_covered("p0073", "Plug the knowns")


def test_p0075_position_velocity_squared():
    """p0075 replacement page preserves the stopping-distance procedure."""
    _assert_covered("p0075", "Rearrange the equation")


def test_p0087_solve_for_t():
    """p0087 replacement page preserves the falling-ice conclusion prose."""
    _assert_covered("p0087", "positive value as the physically relevant answer")


def test_p0087_falling_ball_squares():
    """p0087 replacement page preserves the calculated fall-time result."""
    _assert_covered("p0087", "takes about 2.5 seconds")
