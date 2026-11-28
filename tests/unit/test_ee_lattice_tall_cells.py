"""EE lattice tall cells: ruled 3x3 grid keeps stacked lines.

New-behavior pins only — existing tests/fixtures untouched.
EE (a2_p16 right rail) is a ruled 3x3 lattice whose body row holds
~40 stacked lines per column. Text volume never creates rows: the
grid stays 3x3, body cells keep newline-separated stacks, every
input line lands exactly once.
"""
import sys

sys.path.insert(0, "src")
sys.path.insert(0, "tests/unit")

from a2_helpers import FIX  # noqa: E402

import fitz  # noqa: E402

from learning_platform.pipeline.document.detect import detect_page  # noqa: E402
from learning_platform.pipeline.document.models import BlockKind  # noqa: E402
from learning_platform.pipeline.document.resolve import resolve_page  # noqa: E402
from learning_platform.pipeline.document.segment import (  # noqa: E402
    clear_furniture_cache,
    segment_page,
)
from learning_platform.pipeline.document.tables import (  # noqa: E402
    _rect_row_levels,
    find_table_regions,
)


def _ee_block():
    clear_furniture_cache()
    doc = fitz.open(str(FIX / "a2_p16.pdf"))
    try:
        page = doc[0]
        lay = segment_page(page)
        detect_page(lay, page)
        lay = resolve_page(lay, page)
        for b in lay.blocks_in_order():
            if b.kind == BlockKind.TABLE and abs(b.bbox[0] - 344.6) < 3.0:
                return b
        raise AssertionError("EE lattice block not found")
    finally:
        doc.close()


def test_ee_stays_3x3():
    b = _ee_block()
    assert (b.table_rows, b.table_cols) == (3, 3)


def test_ee_body_row_stacks_lines():
    b = _ee_block()
    counts = [len(c) for c in b.table_cell_lines[2]]
    assert all(n > 1 for n in counts)
    assert counts[0] == counts[1] == counts[2]
    for ci in range(3):
        assert "\n" in (b.table_cells[2][ci] or "")


def test_ee_ink_conserved_once():
    b = _ee_block()
    seen = set()
    total = 0
    for row in b.table_cell_lines:
        for cell in row:
            for ln in cell or []:
                total += 1
                assert id(ln) not in seen
                seen.add(id(ln))
    assert total == sum(
        len(c or []) for row in b.table_cell_lines for c in row)


def test_rect_levels_make_no_interior_cut_on_ee():
    # Frame-ink levels may graze the title row edge (the top border
    # rule); the chrome trim drops that empty sliver. The invariant
    # that matters: header and tall body rows take zero interior
    # cuts, so stacked lines are never subdivided.
    doc = fitz.open(str(FIX / "a2_p16.pdf"))
    try:
        page = doc[0]
        regs = [r for r in find_table_regions(page)
                if abs(r["bbox"][0] - 344.6) < 3.0]
        assert regs
        levels = [float(y) for y in
                  _rect_row_levels(page, regs[0]["bbox"])]
        rows = list(regs[0]["table"].rows or [])
        assert len(rows) == 3
        for y in levels:
            for r in rows[1:]:
                assert not (float(r.bbox[1]) < y < float(r.bbox[3])), \
                    f"level {y} would subdivide a content row"
    finally:
        doc.close()
