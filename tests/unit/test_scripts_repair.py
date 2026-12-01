"""Synthetic geometry tests for Pass-0 repair rules (1.2, 1.4).

The fixture bank covers real pages; these pin the exact repair
boundaries with minimal geometry: towers keep super/super, bare
fractions demote, footnote marks never take a role.
"""

from learning_platform.pipeline.document.models import Line, Span
from learning_platform.pipeline.document.scripts import (
    mark_line_scripts,
    mark_row_scripts,
)


def _line(texts, row=1):
    """One Line per (text, size, oy, x0, x1) tuple; single grid row."""
    spans = [
        Span(
            text=t, bbox=(x0, oy - sz * 0.7, x1, oy + sz * 0.3), size=sz, font="Times", origin_y=oy
        )
        for t, sz, oy, x0, x1 in texts
    ]
    return Line(spans=spans, bbox=(0, 0, 612, 50), grid_row=row)


def _roles(lines):
    mark_row_scripts(lines)
    return {(s.text, s.script_role) for ln in lines for s in ln.spans}


def test_tower_pair_over_base_keeps_super():
    """x^y^z: stacked smalls wholly above their wide base stay super."""
    lines = [
        _line([("x", 11.0, 206.0, 100.0, 130.0)]),
        _line([("y", 6.3, 192.0, 112.0, 117.0)]),
        _line([("z", 6.3, 185.0, 112.0, 117.0)]),
    ]
    roles = dict(_roles(lines))
    assert roles["y"] == "super" and roles["z"] == "super"


def test_tower_pair_without_base_keeps_super():
    """Baseless stacked pair above the writing line: tower, not proof."""
    lines = [
        _line([("x", 11.0, 206.0, 100.0, 110.0)]),
        _line([("y", 6.3, 192.0, 200.0, 205.0)]),
        _line([("z", 6.3, 185.0, 200.0, 205.0)]),
    ]
    roles = dict(_roles(lines))
    assert roles["y"] == "super" and roles["z"] == "super"


def test_bare_fraction_pair_demotes():
    """Stacked halves threading the neighbor writing line: fraction."""
    lines = [
        _line([("=", 11.0, 206.0, 100.0, 110.0)]),
        _line([("1", 8.7, 202.4, 355.4, 359.9)]),
        _line([("2", 8.7, 210.5, 355.3, 359.9)]),
    ]
    roles = dict(_roles(lines))
    assert roles["1"] == "super" and roles["2"] == "sub"


def test_footnote_star_never_marks():
    """Raised small '*'/'†' is legend ink, never a script role."""
    lines = [
        _line(
            [
                ("C", 9.0, 206.0, 100.0, 108.0),
                ("*", 5.2, 200.0, 108.5, 112.0),
                ("†", 5.2, 200.0, 113.0, 116.0),
            ]
        )
    ]
    roles = dict(_roles(lines))
    assert roles["*"] == "none" and roles["†"] == "none"
    assert mark_line_scripts(lines[0]) in (True, False)
    after = {s.text: s.script_role for s in lines[0].spans}
    assert after["*"] == "none" and after["†"] == "none"
