"""Rect-aware lattice structure: frame exclusion + ruling cross-check.

New-behavior pins only — existing tests/fixtures untouched. No
fixture PDFs: synthetic pages are built in-memory (fitz) or stubbed;
hand-built node + fence dicts isolate the judge from the pipeline.

Product pin: _rect_row_levels never treats the region's own frame
as an interior row cut (chap08 phantom-row class: the frame's
midpoint split a ruling gap into an empty fenced row).

Judge pins (verify_table_page on synthetic pages): an empty
non-spanning fence row with no divider in its line-gap fails as
phantom; the corrected fence passes; a divider slicing through a
fenced row span fails; row count != dividers+1 fails.
"""
import sys
from types import SimpleNamespace

sys.path.insert(0, "src")

import fitz  # noqa: E402
import pytest  # noqa: E402

from learning_platform.pipeline.document.models import (  # noqa: E402
    Line,
    Span,
)
from learning_platform.pipeline.document.tables import (  # noqa: E402
    _rect_row_levels,
)
from learning_platform.verification.table_verify import (  # noqa: E402
    _dividers,
    verify_table_page,
)

FRAME = (100.0, 100.0, 200.0, 300.0)


def _stub_page(rects):
    return SimpleNamespace(get_drawings=lambda: [
        {"items": [("re", SimpleNamespace(
            x0=r[0], y0=r[1], x1=r[2], y1=r[3])) for r in rects]}])


def test_frame_rect_is_never_a_row_level():
    assert _rect_row_levels(_stub_page([FRAME]), FRAME) == []
    assert _rect_row_levels(
        _stub_page([FRAME, (100.0, 199.0, 200.0, 201.0)]), FRAME) == [200.0]


def _synthetic_pdf(path, texts, rules=()):
    """Single-column table page: frame + optional interior rules + lines."""
    doc = fitz.open()
    page = doc.new_page(width=400, height=400)
    page.draw_rect(fitz.Rect(*FRAME))
    for r in rules:
        page.draw_rect(fitz.Rect(*r))
    for text, (_x, y) in texts:
        page.insert_text((_x, y), text, fontsize=12)
    doc.save(str(path))
    doc.close()


def _node(rows):
    return {"id": "t0",
            "bbox": {"x": 100, "y": 100, "width": 100, "height": 200},
            "content": {
                "type": "table", "metadata": {},
                "rows": [{"cells": [
                    {"content": [{"text": t}], "metadata": {}} for t in row]}
                    for row in rows]}}


def _viewer(boxes, texts):
    """Fence rows: boxes[i] is the line box (or None for empty)."""
    cell_lines = []
    for b, t in zip(boxes, texts):
        if b is None:
            cell_lines.append([[]])
        else:
            cell_lines.append([[
                Line(spans=[Span(text=t)], bbox=tuple(b))]])
    return {"bbox": FRAME,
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
def plain_page(tmp_path):
    pdf = tmp_path / "plain.pdf"
    _synthetic_pdf(pdf, [("R1", (110, 130)), ("R3", (110, 260))])
    return pdf


def test_phantom_empty_row_fails_structure(plain_page):
    t = _rep(plain_page, [["R1"], [""], ["R3"]],
             [((100, 110, 200, 140), "R1"), (None, ""),
              ((100, 240, 200, 275), "R3")])
    assert t["checks"]["structure"][0] == "fail"
    assert "phantom" in t["checks"]["structure"][1]
    # everything else holds: the failure is structural, not ink
    assert t["checks"]["ink"][0] == "pass"
    assert t["checks"]["viewer_product"][0] == "pass"


def test_corrected_fence_passes(plain_page):
    t = _rep(plain_page, [["R1"], ["R3"]],
             [((100, 110, 200, 140), "R1"),
              ((100, 240, 200, 275), "R3")])
    assert t["verdict"] == "pass", t["checks"]


@pytest.fixture()
def ruled_page(tmp_path):
    pdf = tmp_path / "ruled.pdf"
    _synthetic_pdf(pdf, [("R1", (110, 130)), ("R2", (110, 260))],
                   rules=[(100.0, 199.0, 200.0, 201.0)])
    assert _dividers(fitz.open(str(pdf))[0], FRAME, "h") == [200.0]
    return pdf


def test_ruled_dims_agree_passes(ruled_page):
    t = _rep(ruled_page, [["R1"], ["R2"]],
             [((100, 110, 200, 140), "R1"),
              ((100, 240, 200, 275), "R2")])
    assert t["checks"]["structure"][0] == "pass", t["checks"]
    assert "dividers agree" in t["checks"]["structure"][1]


def test_divider_through_row_span_fails(ruled_page):
    t = _rep(ruled_page, [["R1"], ["R2"]],
             [((100, 110, 200, 220), "R1"),
              ((100, 240, 200, 275), "R2")])
    assert t["checks"]["structure"][0] == "fail"
    assert "cuts fenced row" in t["checks"]["structure"][1]


def test_row_count_mismatch_fails(tmp_path):
    pdf = tmp_path / "three.pdf"
    _synthetic_pdf(pdf, [("R1", (110, 130)), ("R2", (110, 165)),
                         ("R3", (110, 260))],
                   rules=[(100.0, 199.0, 200.0, 201.0)])
    t = _rep(pdf, [["R1"], ["R2"], ["R3"]],
             [((100, 110, 200, 140), "R1"),
              ((100, 150, 200, 180), "R2"),
              ((100, 240, 200, 275), "R3")])
    assert t["checks"]["structure"][0] == "fail"
    assert "h-dividers 1+1" in t["checks"]["structure"][1]
