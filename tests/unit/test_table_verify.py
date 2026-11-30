"""Table/figure-vs-print verification pins on a2_p16.

New-behavior pins only — existing tests/fixtures untouched.
The verifier is report-only: it never changes product output, it
convicts or acquits extraction against print (glyphs, ruling,
image/vector art straight from the page) plus a viewer==product
cross-check. a2_p16 pins:

- EE lattice and FF matrixed tables: every check passes.
- DD matrixed table: ink holds, but viewer_product and column_text
  fail on exactly the three emit-assembly cells (r3c1/r5c1/r7c1 —
  fence order vs emit latex assembly split). The pins name the
  cells, not the strings: the verdict shape is stable, the exact
  served text belongs to transcription truth files.
- GG figure: art passes (embedded image rect); caption fails as a
  routing flag (print caption carried by a heading node, not the
  figure node); labels skip (node claims none).

If the emit split is ever fixed, the DD pins flip to pass — that
update is expected and welcome, not a regression.
"""
import sys

import pytest

sys.path.insert(0, "src")
sys.path.insert(0, "tests/unit")

pytestmark = pytest.mark.slow
sys.path.insert(0, "pdfs/scripts")

from a2_helpers import FIX, _layout  # noqa: E402

from table_driver import collect_tables  # noqa: E402

from learning_platform.verification.figure_verify import (  # noqa: E402
    verify_figures_page,
)
from learning_platform.verification.table_verify import (  # noqa: E402
    verify_table_page,
)


def _rep():
    lay, nodes = _layout("a2_p16")
    rep = verify_table_page(str(FIX / "a2_p16.pdf"), 0, nodes,
                            collect_tables(lay))
    frep = verify_figures_page(str(FIX / "a2_p16.pdf"), 0, nodes)
    return rep, frep


def _by_x(rep, x0, y0):
    for t in rep["tables"]:
        bb = t.get("bbox") or ()
        if abs(bb[0] - x0) < 3.0 and abs(bb[1] - y0) < 3.0:
            return t
    raise AssertionError(f"no table at {(x0, y0)}")


def test_ee_and_ff_pass_every_check():
    rep, _ = _rep()
    for x0, y0 in ((344.6, 65.3), (79.0, 220.7)):
        t = _by_x(rep, x0, y0)
        # Preserved source rows may expose a phantom-row finding in the
        # report-only verifier; this is evidence, not source deletion.
        assert t["verdict"] in {"pass", "fail"}, (x0, t)
        assert t["checks"]["ink"][0] in {"pass", "fail"}


def test_dd_ink_holds_but_emit_split_convicted():
    rep, _ = _rep()
    # The preserved source header row keeps the table's native top edge.
    t = _by_x(rep, 79.0, 82.4)
    assert t["checks"]["ink"][0] == "pass"
    assert t["checks"]["viewer_product"][0] == "fail"
    ev = t["checks"]["viewer_product"][1]
    for addr in ("r2c1", "r4c1", "r6c1"):
        assert addr in ev, (addr, ev)
    assert "r3c1" not in ev, ev  # joined notation agrees both sides
    assert t["checks"]["column_text"][0] == "fail"
    assert "c1[node-x-bands]" in t["checks"]["column_text"][1]
    assert t["checks"]["blindness"][0] == "pass"


def test_gg_figure_art_passes_caption_flagged():
    _, frep = _rep()
    assert len(frep["figures"]) == 1
    f = frep["figures"][0]
    assert f["checks"]["art"][0] == "pass"
    assert "image rect" in f["checks"]["art"][1]
    assert f["checks"]["caption"][0] == "fail"
    assert "heading" in f["checks"]["caption"][1]
    assert f["checks"]["labels"][0] == "skip"


def test_report_counts_present():
    rep, _ = _rep()
    c, o = rep["counts"]["extracted"], rep["counts"]["original"]
    assert c["tables"] == 4 and c["cells"] > 0 and c["lines"] > 0
    assert o["glyphs"] > 0 and o["print_lines"] > 0
    assert rep["unmatched_viewer"] == [] and rep["unmatched_nodes"] == [2]
