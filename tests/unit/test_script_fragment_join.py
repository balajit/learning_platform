"""Script-fragment join + pi-slot decode: new-behavior pins only.

Extraction can split a raised/lowered script span into its own native
line (S2O3 vs 2-, NO2 vs -) while siblings stay whole (Ba2+) — same
chemistry, two atom shapes. The join re-unites fragments with their
base inside the fenced cell (shared band, x-touch, role asymmetry);
the pi decoder remaps MathematicalPi C0 charge slots (raster-verified
+ and -). Existing tests/fixtures untouched.
"""

import re
import sys

import pytest

sys.path.insert(0, "src")
sys.path.insert(0, "tests/unit")

pytestmark = pytest.mark.slow

from a2_helpers import _layout  # noqa: E402

from learning_platform.pipeline.document.inferred_grid import (  # noqa: E402
    slot_index,
)
from learning_platform.pipeline.document.models import (  # noqa: E402
    BlockKind,
    Line,
    Span,
)
from learning_platform.pipeline.document.tables import (  # noqa: E402
    join_script_fragments,
)

C0 = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _mg_cells_by_slot(lay):
    """(block, per-cell line lists) via emit-style homing, for DD-class groups."""
    for b in lay.blocks_in_order():
        if b.kind != BlockKind.MATRIXED_GROUP:
            continue
        mg = b.matrixed_group
        slots = [tuple(x) for x in (mg.x_bands or [])]
        rows = list(mg.grid_rows or [])
        rpos = {g: i for i, g in enumerate(rows)}
        per = {}
        for ln in b.lines or []:
            try:
                ri = rpos.get(int(ln.grid_row))
            except (TypeError, ValueError):
                continue
            if ri is None:
                continue
            try:
                ci = slot_index(float(ln.bbox[0]), slots)
            except (TypeError, ValueError, IndexError):
                continue
            if ci is None:
                continue
            per.setdefault((ri, ci), []).append(ln)
        return b, per
    raise AssertionError("no matrixed group")


def _line(text, x0, y0, x1, y1, roles):
    spans = [Span(text=t, bbox=(x0, y0, x1, y1), size=6.0, script_role=r) for t, r in roles]
    return Line(spans=spans, bbox=(x0, y0, x1, y1))


def test_dd_notation_fragments_join():
    lay, _ = _layout("a2_p16")
    _, per = _mg_cells_by_slot(lay)
    # The preserved notation row remains in the canonical matrix, so the
    # chemistry rows retain their source-relative positions one row earlier.
    got = join_script_fragments(per[(1, 1)])
    assert len(got) == 1
    assert got[0].text == "42He or 42α "
    got3 = join_script_fragments(per[(2, 1)])
    assert len(got3) == 1
    assert got3[0].text == "0\u22121e or 0\u22121\u03b2"
    got7 = join_script_fragments(per[(6, 1)])
    assert len(got7) == 1
    assert got7[0].text == "0+1e or 0+1\u03b2"


def test_ee_tall_cells_untouched_by_join():
    lay, _ = _layout("a2_p16")
    for b in lay.blocks_in_order():
        if b.kind == BlockKind.TABLE and abs(b.bbox[0] - 344.6) < 3.0:
            for row in b.table_cell_lines or []:
                for cell in row:
                    before = list(cell or [])
                    assert join_script_fragments(before) == before
                    assert [id(l) for l in join_script_fragments(before)] == [
                        id(l) for l in before
                    ]
            return
    raise AssertionError("EE block missing")


def test_join_trigger_geometry():
    base = _line(
        "S2O3",
        204.5,
        253.1,
        223.0,
        263.8,
        [("S", "none"), ("2", "sub"), ("O", "none"), ("3", "sub")],
    )
    frag = _line("2-", 223.0, 252.2, 231.7, 258.6, [("2", "sub"), ("-", "sub")])
    assert [ln.text for ln in join_script_fragments([frag, base])] == ["S2O32-"]
    # True second visual row (y-disjoint) never fires.
    lower = _line("x", 204.5, 270.0, 223.0, 280.0, [("x", "sub")])
    assert len(join_script_fragments([lower, base])) == 2
    # Both sides carry base: never fires.
    other = _line("ab", 223.0, 253.1, 240.0, 263.8, [("ab", "none")])
    assert len(join_script_fragments([other, base])) == 2
    # Same row, far away in x: never fires.
    far = _line("2-", 300.0, 252.2, 308.0, 258.6, [("2", "sub"), ("-", "sub")])
    assert len(join_script_fragments([far, base])) == 2
    # Empty-text (bar/rule) lines qualify for neither side.
    bar = _line("", 204.5, 253.1, 223.0, 253.5, [])
    assert len(join_script_fragments([bar, base])) == 2


def test_pi_slots_decoded_without_table():
    """Pi-slot decode is span text, not table geometry: same control
    bytes decode identically outside any grid."""
    from learning_platform.pipeline.document.markers import decode_pi_slots

    pi = "EBADJG+MathematicalPi-One"
    assert decode_pi_slots("Ba2\x01", pi) == ("Ba2+", True)
    assert decode_pi_slots("2\x02", pi) == ("2\u2212", True)
    assert decode_pi_slots("1.413 \x06 10\x0218 J", pi) == ("1.413 \u00d7 10\u221218 J", True)
    assert decode_pi_slots("a\x03b", pi) == ("ab", True)  # unmapped: dropped
    assert decode_pi_slots("Ba2\x01", "Calibri") == ("Ba2\x01", False)


def test_page_level_flow_keeps_split_order():
    """Same S2O3 fragments at page level: the two orders diverge.
    _line_sort_key bubbles the base ahead (x-overlap rule), but block
    storage -- which fencing follows -- is bare-y0, so the raised
    charge still precedes its base in the fenced cell. The join
    deliberately does not run here (flow frozen); this documents
    the page behavior the cell join repairs downstream. Decode
    still applies: no control bytes are servable in any path."""
    from learning_platform.pipeline.document.markers import decode_pi_slots
    from learning_platform.pipeline.document.segment import _line_sort_key

    pi = "EBADJG+MathematicalPi-One"
    base = _line(
        "S2O3",
        204.5,
        253.1,
        223.0,
        263.8,
        [("S", "none"), ("2", "sub"), ("O", "none"), ("3", "sub")],
    )
    frag = _line("2\x02", 223.0, 252.2, 231.7, 258.6, [("2", "sub"), ("\x02", "sub")])
    for ln in (base, frag):
        for sp in ln.spans:
            sp.font = pi
    # Reading-index order: base bubbled ahead.
    assert [ln.text for ln in _line_sort_key([base, frag])] == ["S2O3", "2\x02"]
    # Stored (fence-following) order: bare y0, charge first.
    stored = sorted([base, frag], key=lambda ln: (ln.bbox[1], ln.bbox[0]))
    assert [ln.text for ln in stored] == ["2\x02", "S2O3"]
    for ln in stored:
        for sp in ln.spans:
            sp.text, _ = decode_pi_slots(sp.text, sp.font)
    assert [ln.text for ln in stored] == ["2\u2212", "S2O3"]
    assert not any(C0.search(ln.text) for ln in stored)


def test_no_control_chars_in_table_fixtures():
    for name in ("a2_p02", "a2_p03", "a2_p16", "t_quantities"):
        _, nodes = _layout(name)
        bad = []

        def walk(o):
            if isinstance(o, dict):
                for k, v in o.items():
                    if k == "text" and isinstance(v, str) and C0.search(v):
                        bad.append(v)
                    else:
                        walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)

        for n in nodes:
            if n.get("content", {}).get("type") == "table":
                walk(n["content"])
        assert not bad, (name, bad)
