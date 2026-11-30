"""E2E pins for synth PDFs re-rendered from fixture geometry.

Sources: lattice_varied (FRAME/RULES/VERTS/ROWS), matrixed_cell_battery
pair_split, real_drawn frac_msquared + chem_banner. PDFs built by
pdfs/scripts/make_synth_pdfs.py; pins in render_pins/ lock behavior.

Assertions derive from data + contract, never code output:
- Conservation: every native text lands in exactly one node (homed,
  orphans 0). Ink-conservation: never dropped, duplicated, or moved.
- Lattice (full-span interior rules, multi-column ink): exactly one
  table node; header + data texts present; fusion/shatter pass.
- Split pair (two x-distant columns, 12-space gap): two nodes, one
  text each, order-free.
- Fraction (stacked ink + hairline bar between): single node holds
  all span texts (pool — bar veto, same as battery h_vinculum_pool).
- Banner (single title line, shading only, no stacked content both
  sides of any level): zero table nodes, title in one paragraph
  (no-phantom-table).
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, "src")
sys.path.insert(0, "tests/unit")
sys.path.insert(0, "tests/unit/fixtures")
sys.path.insert(0, "pdfs/scripts")

import fitz  # noqa: E402
import pytest  # noqa: E402

import lattice_varied as L  # noqa: E402
import matrixed_cell_battery as B  # noqa: E402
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

pytestmark = pytest.mark.e2e
from textutil import node_full_text  # noqa: E402

FIX = Path("tests/unit/fixtures")
PDFS = FIX / "pdfs"

NAMES = [
    "synth_lattice_three_col",
    "synth_split_pair_columns",
    "synth_stacked_fraction_vinculum",
    "synth_shaded_banner_no_table",
]


def _run(name):
    clear_furniture_cache()
    doc = fitz.open(str(PDFS / (name + ".pdf")))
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
    kinds = [n.get("content", {}).get("type") for n in nodes]
    return nodes, texts, kinds, native


def _conserves(name, texts, native):
    joined = "\n".join(texts)
    for t in native:
        assert t in joined, (name, t, texts)
    pin = json.loads((FIX / "render_pins" / (name + ".json")).read_text())
    assert pin["orphans"] == 0, (name, pin["orphans"])
    assert pin["statuses"]["fusion"]["status"] == "pass", name
    assert pin["statuses"]["shatter"]["status"] == "pass", name


def test_synth_pdfs_exist_with_pins():
    for n in NAMES:
        assert (PDFS / (n + ".pdf")).exists(), n
        assert (FIX / "render_pins" / (n + ".json")).exists(), n


def test_lattice_e2e_single_table_conserves():
    _nodes, texts, kinds, native = _run("synth_lattice_three_col")
    assert kinds == ["table"], kinds  # ruled lattice -> one table
    _conserves("synth_lattice_three_col", texts, native)
    table_text = texts[0]
    assert "Annual Report" in table_text
    for probe in ("a1", "b1", "c1", "a7", "b7", "c7",
                  "tall entry", "E = mc 2"):
        assert probe in table_text, probe


def test_split_pair_e2e_columns_stay_separate():
    _nodes, texts, kinds, native = _run("synth_split_pair_columns")
    _conserves("synth_split_pair_columns", texts, native)
    assert sorted(texts) == ["alpha beta", "gamma delta"], texts


def test_fraction_e2e_pools_single_node():
    _nodes, texts, kinds, native = _run("synth_stacked_fraction_vinculum")
    _conserves("synth_stacked_fraction_vinculum", texts, native)
    assert len(texts) == 1, texts  # bar veto: never split
    for probe in ("m", "s", "1", "2"):
        assert probe in texts[0], (probe, texts)


def test_banner_e2e_no_phantom_table():
    _nodes, texts, kinds, native = _run("synth_shaded_banner_no_table")
    _conserves("synth_shaded_banner_no_table", texts, native)
    assert "table" not in kinds, kinds  # shading is not ruling
    assert len(texts) == 1 and "Ionic Compounds" in texts[0], texts


@pytest.mark.parametrize("name", NAMES)
def test_synth_render_pin_kinds_match(name):
    _nodes, texts, kinds, _native = _run(name)
    pin = json.loads((FIX / "render_pins" / (name + ".json")).read_text())
    assert dict(__import__("collections").Counter(kinds)) == pin["kinds"]
    assert len(texts) == pin["nodes"]
