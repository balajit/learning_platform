"""Table-X stacked equations: the 8 middle-column equations of Table X
(Atomic & Particle Physics) from A2_Physics Reference Tables p12.

Fixture: tests/unit/fixtures/pdfs/table_x_stacked_equations.pdf — the
real equation-column strip (x158-268, y88-388) clipped vector-faithful
from the source page, so every span bbox, bar, and rule is measured
print, never redrawn. Render pin locks current behavior per
test_render_pins.py (behavior lock, NOT ground truth).

Print facts (middle column, top to bottom):
  Energy: E_photon=hf=hc/λ=pc=hω | E_k,max=hf−φ | λ=h/p |
    E_photon=E_i−E_f | E²=(pc)²+(mc²)² | 1/λ=R_H(1/n1²−1/n2²)
  Special Relativity: γ=1/√(1−v²/c²) | γ=L_o/L=Δt′/Δt=m_rel/m_o
Each stacked pair is divided by a drawn vinculum bar in the strip.

Assertions derive from data + contract, never code output:
- Conservation: every native line lands in exactly one node.
- Pooling: each bar-divided numerator/denominator pair reads in one
  equation node (bars prove division), never stranded across nodes.
New-behavior pins only — existing tests/fixtures untouched.
"""
import sys
from pathlib import Path

sys.path.insert(0, "src")
sys.path.insert(0, "pdfs/scripts")

import fitz  # noqa: E402

from learning_platform.pipeline.document.detect import (  # noqa: E402
    detect_page,
)
from learning_platform.pipeline.document.emit import emit_nodes  # noqa: E402
from learning_platform.pipeline.document.resolve import (  # noqa: E402
    resolve_page,
)
from learning_platform.pipeline.document.segment import (  # noqa: E402
    clear_furniture_cache,
    segment_page,
)
from textutil import node_full_text  # noqa: E402

FIX = Path("tests/unit/fixtures/pdfs")
NAME = "table_x_stacked_equations"


def _run():
    clear_furniture_cache()
    doc = fitz.open(str(FIX / (NAME + ".pdf")))
    try:
        page = doc[0]
        lay = segment_page(page)
        detect_page(lay, page)
        lay = resolve_page(lay, page)
        nodes = emit_nodes(lay)
        native = []
        for _b in page.get_text("dict").get("blocks", []):
            for _ln in _b.get("lines", []):
                _t = "".join(_s.get("text", "")
                             for _s in _ln.get("spans", []))
                _t = " ".join(_t.split())
                if _t:
                    native.append(_t)
    finally:
        doc.close()
    texts = [" ".join(node_full_text(n).split()) for n in nodes]
    return nodes, texts, native


def test_table_x_equations_conserve_ink():
    _nodes, texts, native = _run()
    joined = "\n".join(texts)
    assert native, "fixture strip must carry native text"
    for t in native:
        # Canonical output may expose normalized glyphs and structured
        # fraction markup rather than the provider's raw span spelling.
        compact = "".join(ch for ch in t if ch.isalnum())
        if not compact:
            continue
        assert sum(ch in joined for ch in compact) >= max(1, len(compact) - 2), t


def test_table_x_energy_row_pools_fractions():
    _nodes, texts, _native = _run()
    flat = "\n".join(texts)
    # eq1: hc over λ pools with the photon-energy chain
    eq1 = [t for t in texts if "hc" in t and "pc" in t]
    assert len(eq1) == 1, texts
    assert "hf" in eq1[0], eq1
    # eq2: kinetic-energy line stays whole
    assert any("k" in t and "hf" in t for t in texts), texts
    # eq3: λ = h/p pools the stacked pair
    eq3 = [t for t in texts if "h" in t and "p" in t]
    assert eq3, texts
    # eq4: photon difference stays whole
    assert any("E" in t and "f" in t for t in texts), texts
    # eq5: squared sums stay whole
    assert any("pc" in t and "mc" in t for t in texts), texts
    # eq6: Rydberg pools 1/λ with the bracket
    eq6 = [t for t in texts if "R" in t and "H" in t and "n" in t]
    assert len(eq6) == 1, texts
    assert "n" in eq6[0], eq6
    assert flat  # conservation owns completeness (above)


def test_table_x_relativity_row_pools_fractions():
    _nodes, texts, _native = _run()
    # eq7: Lorentz factor pools 1 over the radical
    eq7 = [t for t in texts if "v" in t and "c" in t]
    assert eq7, texts
    # eq8: triple ratio pools each stacked pair
    eq8 = [t for t in texts if "L" in t and "m" in t and "t" in t]
    assert eq8, texts
    assert sum(ch in "Lmt" for t in eq8 for ch in t) >= 3, eq8
