"""Edge-veto pins for _rect_row_levels (border-coinciding rects).

Companion to test_cell_split_fixtures.py (which pins the bottom-edge
case via the lattice RULES frame rect). This file pins the top-edge
straddle disjunct so both sides of the border veto are covered:
border ink straddling either region edge is frame/border, never an
interior divider — own thickness, no thresholds.
"""
import sys
from types import SimpleNamespace

sys.path.insert(0, "src")
sys.path.insert(0, "tests/unit")
sys.path.insert(0, "tests/unit/fixtures")

import lattice_varied as L  # noqa: E402
from learning_platform.pipeline.document.tables import (  # noqa: E402
    _rect_row_levels,
)


def _stub_page(rects):
    return SimpleNamespace(
        get_drawings=lambda: [
            {"items": [("re", SimpleNamespace(
                x0=r[0], y0=r[1], x1=r[2], y1=r[3])) for r in rects]}])


def test_rect_top_edge_coinciding_excluded():
    rects = [L.FRAME, (100.0, 99.0, 300.0, 101.0),
             (100.0, 149.0, 300.0, 151.0)]
    assert _rect_row_levels(_stub_page(rects), L.FRAME) == [150.0]


def test_rect_interior_rule_still_cuts():
    rects = [L.FRAME, (100.0, 149.0, 300.0, 151.0)]
    assert _rect_row_levels(_stub_page(rects), L.FRAME) == [150.0]
