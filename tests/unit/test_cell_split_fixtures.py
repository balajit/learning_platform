"""Fixture pins: lattice variations (F1) + rowonly stacks (F4).

Existing-code characterization: these pin documented behavior of
_rect_row_levels, assign_cells, join_script_fragments,
_rowonly_groups, and the verifier on synthetic PDFs. They pass on the
current tree (no new behavior); they lock the venue so the cell-split
stage cannot regress it.
"""
import sys
from types import SimpleNamespace

sys.path.insert(0, "src")
sys.path.insert(0, "tests/unit")
sys.path.insert(0, "tests/unit/fixtures")

import fitz  # noqa: E402
import pytest  # noqa: E402

import lattice_varied as L  # noqa: E402
import rowonly_varied as R  # noqa: E402
from learning_platform.pipeline.document.models import (  # noqa: E402
    Line,
    Span,
)
from learning_platform.pipeline.document.segment import (  # noqa: E402
    _rowonly_groups,
)
from learning_platform.pipeline.document.tables import (  # noqa: E402
    _rect_row_levels,
    assign_cells,
    join_script_fragments,
)
from learning_platform.verification.table_verify import (  # noqa: E402
    verify_table_page,
)


def _stub_page(rects):
    return SimpleNamespace(
        get_drawings=lambda: [
            {"items": [("re", SimpleNamespace(
                x0=r[0], y0=r[1], x1=r[2], y1=r[3])) for r in rects]}])


def _frame_only_page():
    return _stub_page([L.FRAME])


def test_rect_levels_match_full_dividers():
    rects = [L.FRAME] + [r for _, r in L.RULES] + L.VERTS
    # Contract: frames are border, never interior cuts — levels are
    # strictly interior (FRAME[1] < d < FRAME[3]). The frame-coinciding
    # bottom rule (379-381 vs region y1=380) is border ink, not a
    # divider; assign_cells only splits strictly inside a row band.
    assert _rect_row_levels(_stub_page(rects), L.FRAME) == \
        L.DIVIDER_LEVELS


def test_rect_frame_only_has_no_levels():
    assert _rect_row_levels(_frame_only_page(), L.FRAME) == []


def test_rect_ticks_never_cut_lattice():
    rects = [L.FRAME] + [r for kind, r in L.RULES if kind == "tick"]
    assert _rect_row_levels(_stub_page(rects), L.FRAME) == []


def test_rect_verticals_never_cut_rows():
    assert _rect_row_levels(_stub_page([L.FRAME] + L.VERTS),
                            L.FRAME) == []


def _mk(text, bbox, role="none", bars=None, words=None):
    wb = []
    if words:
        for wt, wx0, wx1 in words:
            wb.append([wt, float(bbox[1]), float(bbox[1]),
                       float(wx1), float(bbox[3])])
            wb[-1][1] = float(wx0)
    sp = Span(text=text, bbox=tuple(float(v) for v in bbox),
              script_role=role, word_boxes=wb)
    ln = Line(spans=[sp], bbox=tuple(float(v) for v in bbox))
    if bars:
        ln.bars = [tuple(float(v) for v in b) for b in bars]
    return ln


def test_join_merges_script_stack():
    base = _mk("mx", (90, 200, 150, 214), role="none")
    sup = _mk("2", (152, 192, 162, 204), role="super")
    sub = _mk("i", (152, 210, 162, 224), role="sub")
    out = join_script_fragments([sup, base, sub])
    assert len(out) == 1
    assert out[0].bbox[0] <= 90.0 and out[0].bbox[2] >= 162.0


def test_join_vinculum_veto_holds():
    num = _mk("num", (100, 118, 180, 130), role="none")
    den = _mk("den", (100, 150, 180, 162), role="none",
              bars=[(95.0, 136.0, 185.0, 137.0)])
    out = join_script_fragments([num, den])
    assert len(out) == 2


def _stub_region():
    rows = []
    for _rid, (y0, y1), _cells in L.ROWS:
        xs = [(100.0, 166.0), (168.0, 232.0), (234.0, 300.0)]
        if len(_cells) == 1:
            boxes = [(100.0, y0, 300.0, y1)]
        else:
            boxes = [(x0, y0, x1, y1) for (x0, x1) in xs[:len(_cells)]]
        rows.append(SimpleNamespace(bbox=(100.0, y0, 300.0, y1),
                                    cells=boxes))
    return {"table": SimpleNamespace(rows=rows)}


def test_assign_cells_homes_by_center():
    region = _stub_region()
    lines = [_mk("Annual Report", (110, 110, 290, 140)),
             _mk("a1", (110, 155, 150, 175)),
             _mk("b1", (175, 155, 220, 175)),
             _mk("c1", (240, 155, 280, 175)),
             _mk("a2", (110, 185, 150, 205)),
             _mk("c2", (240, 185, 280, 205))]
    got = assign_cells(region, lines)
    assert got is not None
    grid, line_grid, done = got
    assert grid[0] == ["Annual Report", "", ""]
    assert grid[1][0] == "a1" and grid[1][2] == "c1"
    assert grid[2][1] == ""
    assert sorted(l.text for l in done) == sorted(l.text for l in lines)


def test_assign_cells_keeps_stacked_lines_separate():
    region = _stub_region()
    lines = [_mk("E = mc", (110, 215, 180, 228)),
             _mk("2", (150, 212, 160, 222)),
             _mk("b3", (200, 215, 240, 228))]
    _grid, line_grid, _done = assign_cells(region, lines)
    flat = [ln.text for row in line_grid for cell in row for ln in cell]
    assert sorted(flat) == ["2", "E = mc", "b3"]
    assert len(line_grid[3][0]) == 2  # stacked, not mashed
    assert len(line_grid[3][1]) == 1


def _synthetic_pdf(path, texts, rules=()):
    doc = fitz.open()
    page = doc.new_page(width=400, height=400)
    page.draw_rect(fitz.Rect(*L.FRAME))
    for r in rules:
        page.draw_rect(fitz.Rect(*r))
    for text, (x, y) in texts:
        page.insert_text((x, y), text, fontsize=12)
    doc.save(str(path))
    doc.close()


def _node(rows):
    return {"id": "t0",
            "bbox": {"x": 100, "y": 100, "width": 200, "height": 280},
            "content": {
                "type": "table", "metadata": {},
                "rows": [{"cells": [
                    {"content": [{"text": t}], "metadata": {}} for t in row]}
                    for row in rows]}}


def _viewer(boxes, texts):
    cell_lines = []
    for b, t in zip(boxes, texts):
        if b is None:
            cell_lines.append([[]])
        else:
            cell_lines.append([[Line(spans=[Span(text=t)], bbox=tuple(b))]])
    return {"bbox": L.FRAME,
            "cells": [[t] for t in texts],
            "cell_lines": cell_lines, "spans": []}


def _rep(pdf, node_rows, fence):
    boxes, texts = zip(*fence) if fence else ([], [])
    rep = verify_table_page(str(pdf), 0, [_node(node_rows)],
                            [_viewer(list(boxes), list(texts))])
    assert len(rep["tables"]) == 1, rep
    assert rep["unmatched_viewer"] == [] and rep["unmatched_nodes"] == []
    return rep["tables"][0]


@pytest.fixture()
def lattice_page(tmp_path):
    pdf = tmp_path / "lattice.pdf"
    _synthetic_pdf(pdf, [("R1", (110, 165)), ("R2", (110, 195))],
                   rules=[(100.0, 179.0, 300.0, 181.0)])
    return pdf


def test_lattice_fence_with_divider_passes(lattice_page):
    t = _rep(lattice_page, [["R1"], ["R2"]],
             [((100, 150, 300, 178), "R1"),
              ((100, 182, 300, 210), "R2")])
    assert t["checks"]["structure"][0] == "pass", t["checks"]
    assert t["verdict"] == "pass", t["checks"]


def test_lattice_phantom_row_fails(tmp_path):
    pdf = tmp_path / "plain.pdf"
    _synthetic_pdf(pdf, [("R1", (110, 165)), ("R2", (110, 195))])
    t = _rep(pdf, [["R1"], [""], ["R2"]],
             [((100, 150, 300, 178), "R1"), (None, ""),
              ((100, 182, 300, 210), "R2")])
    assert t["checks"]["structure"][0] == "fail"
    assert "phantom" in t["checks"]["structure"][1]


def test_rowonly_stack_groups_in_order():
    groups = _rowonly_groups(R.lines(), [], [], 12.0)
    assert len(groups) == 2, [(g.rows, len(l)) for g, l in groups]
    g, lns = groups[0]
    assert g.rows == ["Contents", "Introduction ........ 1", "3 apples",
                      "250 ml", "alpha", "beta", "the Electromag-"]
    assert [ln.text for ln in lns] == g.rows


def test_rowonly_wrap_tail_flows_not_groups():
    groups = _rowonly_groups(R.lines(), [], [], 12.0)
    claimed = [ln.text for _, lns in groups for ln in lns]
    assert "netism flows" not in claimed  # cut junction: flows on
    assert "the Electromag-" in claimed


def test_rowonly_hyphen_uppercase_is_stack_not_wrap():
    # Carry-word tail + UPPERCASE continuation: no cut junction, so a
    # genuine 3-line stack (lane + rhythm hold), never a wrap merge.
    groups = _rowonly_groups(R.lines(), [], [], 12.0)
    assert len(groups) == 2
    assert groups[1][0].rows == ["alpha-", "Beta continues", "gamma ends"]


def test_rowonly_sentence_stub_unclaimed():
    groups = _rowonly_groups(R.lines(), [], [], 12.0)
    claimed = [ln.text for _, lns in groups for ln in lns]
    assert "See Fig. 2." not in claimed  # sentence, not a stub


def test_rowonly_debris_and_lone_stay_unclaimed():
    groups = _rowonly_groups(R.lines(), [], [], 12.0)
    claimed = [ln.text for _, lns in groups for ln in lns]
    assert "stray" not in claimed  # own x-lane: debris veto
    assert "x" not in claimed  # below quorum: kept in flow
    assert "after the gap" not in claimed  # rhythm break: no stack
    assert "See Fig. 2." not in claimed  # sentence stub: not claimed
    all_texts = [ln.text for ln in R.lines()]
    assert sorted(claimed + ["netism flows", "after the gap",
                             "stray", "x", "See Fig. 2."]) == \
        sorted(all_texts)


def test_rowonly_conservation():
    groups = _rowonly_groups(R.lines(), [], [], 12.0)
    claimed = [ln.text for _, lns in groups for ln in lns]
    assert len(claimed) == len(set(claimed))  # each line at most once
    assert set(claimed) <= {ln.text for ln in R.lines()}


def test_spanning_full_width_row_recorded():
    from learning_platform.pipeline.document.tables import spanning_rows
    rows = [SimpleNamespace(bbox=(100.0, 100.0, 300.0, 149.0)),
            SimpleNamespace(bbox=(100.0, 151.0, 300.0, 179.0))]
    table = SimpleNamespace(rows=rows)
    grid = [[["Annual Report"], [""], [""]], [["a1"], ["b1"], ["c1"]]]
    line_grid = [[[ _mk("Annual Report", (110, 110, 290, 140))], [], []],
                 [[_mk("a1", (110, 155, 150, 175))],
                  [_mk("b1", (175, 155, 220, 175))],
                  [_mk("c1", (240, 155, 280, 175))]]]
    assert spanning_rows(table, grid, line_grid) == [(0, 0, 3)]


def test_spanning_mixed_row_not_spanning():
    from learning_platform.pipeline.document.tables import spanning_rows
    rows = [SimpleNamespace(bbox=(100.0, 151.0, 300.0, 179.0))]
    table = SimpleNamespace(rows=rows)
    grid = [[["a1"], ["b1"], ["c1"]]]
    line_grid = [[[ _mk("a1", (110, 155, 150, 175))],
                  [_mk("b1", (175, 155, 220, 175))],
                  [_mk("c1", (240, 155, 280, 175))]]]
    assert spanning_rows(table, grid, line_grid) == []


def test_assign_cells_tall_stack_kept_whole():
    region = _stub_region()
    lines = [_mk("stack line %d" % i, (110, 212 + i * 0.6, 180,
                                       212.5 + i * 0.6))
             for i in range(40)]
    _grid, line_grid, done = assign_cells(region, lines)
    assert len(done) == 40
    assert len(line_grid[3][0]) == 40  # EE shape: stacked, never mashed
