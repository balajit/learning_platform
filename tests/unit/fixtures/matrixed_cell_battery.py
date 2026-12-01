"""Cell-split battery: named cell geometries for helper pins.

Each cell: id, lines (Line objects with span bboxes, word_boxes for
space measurement, script_role for the trigger, bars for vetoes), bbox,
v_runs / h_runs. Geometry-only truth — ids are structural, never
semantic. Self-validating line counts via self_check().

Space convention: inter-word gaps inside word_boxes measure the space
width (4pt in these cells -> H_x = 12 for uniform-height cells).
Heights are uniform 14pt per line except h_mix_scales (28/12), which
pins the per-gap min-median rule. Coordinates in page points.
"""

import sys

sys.path.insert(0, "src")

from learning_platform.pipeline.document.models import Line, Span


def _span(text, bbox, role="none", words=None, bars=None):
    wb = []
    if words:
        for wt, wx0, wx1 in words:
            wb.append([wt, float(bbox[1]), float(bbox[1]), float(wx1), float(bbox[3])])
            wb[-1][1] = float(wx0)
    sp = Span(text=text, bbox=tuple(float(v) for v in bbox), script_role=role, word_boxes=wb)
    return sp


def _line(text, bbox, role="none", words=None, bars=None):
    ln = Line(spans=[_span(text, bbox, role, words)], bbox=tuple(float(v) for v in bbox))
    if bars:
        ln.bars = [tuple(float(v) for v in b) for b in bars]
    return ln


def _w2(t1, x0, x1, t2, x2, x3, y0, y1, role="none"):
    return _line(t1 + " " + t2, (x0, y0, x3, y1), role=role, words=[(t1, x0, x1), (t2, x2, x3)])


CELLS = {}


def _cell(cid, lines, bbox, v_runs=None, h_runs=None):
    def _norm(runs):
        out = []
        for r in runs or []:
            if r is None:
                out.append(None)
                continue
            try:
                out.append(tuple(float(v) for v in r))
            except (TypeError, ValueError):
                out.append(r)
        return out

    CELLS[cid] = {
        "lines": lines,
        "bbox": tuple(float(v) for v in bbox),
        "v_runs": _norm(v_runs),
        "h_runs": _norm(h_runs),
    }
    return CELLS[cid]


# --- vertical split shapes (axis=x) ---
_cell(
    "pair_split",
    [
        _w2("alpha", 80, 112, "beta", 116, 160, 118, 132),
        _w2("gamma", 200, 244, "delta", 248, 284, 118, 132),
    ],
    (70, 100, 300, 150),
)

_cell(
    "tight_11_pool",
    [
        _w2("alpha", 80, 112, "beta", 116, 160, 118, 132),
        _w2("gamma", 171, 215, "delta", 219, 255, 118, 132),
    ],
    (70, 100, 300, 150),
)

_cell(
    "exact_12_split",
    [
        _w2("alpha", 80, 112, "beta", 116, 160, 118, 132),
        _w2("gamma", 172, 216, "delta", 220, 256, 118, 132),
    ],
    (70, 100, 300, 150),
)

_cell(
    "triple",
    [
        _w2("aa", 80, 96, "bb", 100, 124, 118, 132),
        _w2("cc", 200, 216, "dd", 220, 244, 118, 132),
        _w2("ee", 320, 336, "ff", 340, 364, 118, 132),
    ],
    (70, 100, 380, 150),
)

_cell(
    "unequal_overlap",
    [
        _w2("tall", 80, 110, "a", 114, 150, 118, 132),
        _w2("tall", 80, 110, "b", 114, 150, 136, 148),
        _w2("short", 200, 240, "c", 244, 270, 120, 132),
    ],
    (70, 100, 300, 160),
)

_cell(
    "multistack",
    [
        _w2("left", 80, 110, "one", 114, 150, 118, 132),
        _w2("left", 80, 110, "two", 114, 150, 136, 148),
        _w2("left", 80, 110, "six", 114, 150, 154, 166),
        _w2("right", 220, 255, "one", 259, 290, 118, 132),
        _w2("right", 220, 255, "two", 259, 290, 136, 148),
        _w2("right", 220, 255, "six", 259, 290, 154, 166),
    ],
    (70, 100, 300, 180),
)

_cell(
    "nested_outer",
    [
        _w2("A", 80, 92, "a", 96, 120, 118, 132),
        _w2("B", 200, 206, "b1", 210, 215, 118, 132),
        _w2("B", 225, 231, "b2", 235, 240, 118, 132),
    ],
    (70, 100, 260, 150),
)

_cell(
    "nested_inner_pool",
    [_w2("B", 200, 206, "b1", 210, 215, 118, 132), _w2("B", 225, 231, "b2", 235, 240, 118, 132)],
    (190, 100, 260, 150),
)

# --- vertical pools ---
_cell("single_line", [_w2("solo", 80, 110, "line", 114, 150, 118, 132)], (70, 100, 300, 150))

_cell(
    "overlap_pool",
    [_w2("one", 80, 110, "1", 114, 180, 118, 132), _w2("two", 85, 115, "2", 119, 190, 118, 132)],
    (70, 100, 300, 150),
)

_cell(
    "unmeasurable_pool",
    [_line("alpha", (80, 118, 150, 132)), _line("beta", (220, 118, 290, 132))],
    (70, 100, 300, 150),
)

_cell(
    "base_scripts_pool",
    [
        _line("mx", (90, 200, 150, 214), role="none"),
        _line("2", (152, 192, 162, 204), role="super"),
        _line("i", (152, 210, 162, 224), role="sub"),
    ],
    (70, 180, 300, 240),
)

_cell(
    "roleless_overlap_pool",
    [_w2("ab", 90, 110, "x", 114, 200, 240, 254), _w2("cd", 150, 170, "y", 174, 260, 242, 254)],
    (70, 220, 300, 270),
)

_cell(
    "crossing_run_pool",
    [
        _w2("alpha", 80, 112, "beta", 116, 160, 118, 132),
        _w2("gamma", 200, 244, "delta", 248, 284, 118, 132),
    ],
    (70, 100, 300, 150),
    v_runs=[(100.0, 100.0, 100.5, 150.0)],
)

_cell(
    "coinciding_run_split",
    [
        _w2("alpha", 80, 112, "beta", 116, 160, 118, 132),
        _w2("gamma", 200, 244, "delta", 248, 284, 118, 132),
    ],
    (70, 100, 300, 150),
    v_runs=[(180.0, 100.0, 180.5, 150.0)],
)

_cell(
    "escaping_pool",
    [
        _w2("in", 80, 100, "here", 104, 150, 118, 132),
        _w2("out", 400, 430, "there", 434, 470, 118, 132),
    ],
    (70, 100, 300, 150),
)

_cell(
    "straddler_pool",
    [
        _w2("left", 80, 105, "side", 109, 150, 118, 132),
        _w2("right", 200, 230, "side", 234, 270, 118, 132),
        _line(
            "title spanning both",
            (80, 100, 280, 114),
            words=[("title", 80, 120), ("spanning", 124, 190), ("both", 194, 280)],
        ),
    ],
    (70, 95, 300, 150),
)

_cell(
    "no_lineup_pool",
    [
        _w2("upper", 80, 110, "left", 114, 150, 118, 132),
        _w2("lower", 200, 230, "right", 234, 270, 200, 214),
    ],
    (70, 100, 300, 230),
)

# --- horizontal sub-splits (axis=y) ---
_cell(
    "h_rule_split",
    [
        _w2("entry", 80, 120, "one", 124, 200, 118, 132),
        _w2("entry", 80, 120, "two", 124, 200, 180, 194),
    ],
    (70, 100, 220, 210),
    h_runs=[(70.0, 156.0, 220.0, 156.5)],
)

_cell(
    "h_rule_sub_bar_pool",
    [
        _w2("entry", 80, 120, "one", 124, 200, 118, 132),
        _w2("entry", 80, 120, "two", 124, 200, 150, 164),
    ],
    (70, 100, 220, 180),
    h_runs=[(70.0, 141.0, 220.0, 141.5)],
)

_cell(
    "h_vinculum_pool",
    [
        _w2("num", 100, 130, "erator", 134, 180, 118, 130),
        _w2("den", 100, 130, "ominator", 134, 180, 150, 162),
    ],
    (70, 100, 220, 180),
    h_runs=[(95.0, 136.0, 185.0, 137.0)],
)

_cell(
    "h_wrap_pool",
    [
        _w2("wrapped", 80, 130, "first", 134, 250, 118, 132),
        _w2("continu", 80, 120, "ation", 124, 200, 136, 148),
    ],
    (70, 100, 280, 160),
)

_cell(
    "h_diagonal_pool",
    [
        _w2("north", 80, 110, "west", 114, 150, 118, 132),
        _w2("south", 200, 230, "east", 234, 270, 200, 214),
    ],
    (70, 100, 300, 230),
)

_cell(
    "h_nested_VH",
    [
        _w2("L", 80, 100, "l", 104, 150, 130, 144),
        _w2("R", 200, 220, "one", 224, 270, 100, 114),
        _w2("R", 200, 220, "two", 224, 270, 160, 174),
    ],
    (70, 90, 300, 190),
)

_cell(
    "h_nested_HV",
    [
        _w2("T", 80, 100, "one", 104, 150, 100, 114),
        _w2("T", 200, 220, "two", 224, 270, 100, 114),
        _w2("B", 80, 120, "bot", 124, 270, 160, 174),
    ],
    (70, 90, 300, 190),
)

_cell(
    "h_mix_scales",
    [
        _w2("BIG", 80, 130, "ENTRY", 134, 200, 100, 128),
        _w2("small", 80, 120, "note", 124, 200, 180, 192),
    ],
    (70, 90, 220, 210),
)

_cell(
    "h_escape_pool",
    [
        _w2("up", 80, 110, "here", 114, 200, 100, 114),
        _w2("down", 80, 110, "there", 114, 200, 180, 260),
    ],
    (70, 90, 220, 200),
)

_cell(
    "h_xoutside_pool",
    [
        _w2("up", 80, 110, "here", 114, 200, 100, 114),
        _w2("far", 150, 210, "away", 214, 470, 180, 194),
    ],
    (70, 90, 300, 210),
)

_cell(
    "h_touch_ignore_split",
    [
        _w2("top", 80, 110, "half", 114, 200, 100, 114),
        _w2("bottom", 80, 110, "half", 114, 200, 176, 190),
    ],
    (70, 90, 220, 210),
    h_runs=[(80.0, 114.0, 200.0, 114.0)],
)

_cell(
    "h_cross_veto_pool",
    [
        _w2("top", 80, 110, "half", 114, 200, 100, 114),
        _w2("bottom", 80, 110, "half", 114, 200, 176, 190),
    ],
    (70, 90, 220, 210),
    h_runs=[(100.0, 105.0, 140.0, 109.0)],
)

_cell(
    "x_outside_runs_split",
    [
        _w2("alpha", 80, 112, "beta", 116, 160, 118, 132),
        _w2("gamma", 200, 244, "delta", 248, 284, 118, 132),
    ],
    (70, 100, 300, 150),
    v_runs=[
        (100.0, 160.0, 100.5, 200.0),
        (400.0, 100.0, 400.5, 150.0),
        (180.0, 60.0, 180.5, 80.0),
        (180.0, 100.0, 185.0, 106.0),
    ],
)

_cell(
    "x_thick_run_skip_split",
    [
        _w2("alpha", 80, 112, "beta", 116, 160, 118, 132),
        _w2("gamma", 200, 244, "delta", 248, 284, 118, 132),
    ],
    (70, 100, 300, 150),
    v_runs=[(178.0, 100.0, 188.0, 150.0)],
)

_cell(
    "h_bound_then_split",
    [
        _line("up one", (80, 100, 200, 114)),
        _line("mid two", (80, 136, 200, 150)),
        _line("low three", (80, 200, 200, 214)),
    ],
    (70, 90, 220, 230),
    h_runs=[(95.0, 120.0, 185.0, 121.0)],
)

_cell(
    "h_junk_runs_split",
    [
        _w2("entry", 80, 120, "one", 124, 200, 150, 164),
        _w2("entry", 80, 120, "two", 124, 200, 210, 224),
    ],
    (70, 90, 220, 240),
    h_runs=[
        (1.0, 2.0),
        None,
        (300.0, 95.0, 340.0, 95.5),
        (70.0, 187.0, 220.0, 187.5),
        (300.0, 170.0, 340.0, 174.0),
    ],
)

_cell(
    "h_touch_edge_y",
    [
        _w2("top", 80, 110, "half", 114, 200, 100, 114),
        _w2("bottom", 80, 110, "half", 114, 200, 176, 190),
    ],
    (70, 90, 220, 210),
    h_runs=[(80.0, 114.0, 200.0, 114.5)],
)

_cell(
    "verdict_gap_disagree_pool",
    [
        _w2("wide", 80, 120, "entry", 124, 170, 118, 132),
        _w2("here", 174, 230, "far", 234, 300, 118, 132),
        _w2("near", 305, 330, "right", 334, 360, 118, 132),
    ],
    (70, 100, 380, 150),
)

_cell(
    "chain_atomic_pool",
    [
        _w2("a", 80, 88, "a", 92, 100, 118, 132),
        _w2("b", 102, 106, "b", 108, 112, 110, 124, role="super"),
        _w2("c", 114, 122, "c", 126, 134, 112, 126),
    ],
    (70, 100, 300, 150),
)

_cell(
    "median_high_pool",
    [
        _w2("a", 80, 100, "a", 104, 140, 118, 132),
        _w2("b", 190, 204, "b", 224, 250, 118, 132),
        _w2("c", 300, 314, "c", 334, 360, 118, 132),
    ],
    (70, 100, 380, 150),
)

_cell(
    "median_low_split",
    [
        _w2("a", 80, 100, "a", 104, 140, 118, 132),
        _w2("b", 200, 220, "b", 224, 260, 118, 132),
        _w2("c", 320, 330, "c", 334, 340, 118, 132),
        _w2("d", 400, 430, "d", 470, 500, 118, 132),
    ],
    (70, 100, 520, 150),
)

_cell(
    "short_div_support_split",
    [
        _w2("alpha", 80, 112, "beta", 116, 160, 118, 132),
        _w2("gamma", 200, 244, "delta", 248, 284, 118, 132),
    ],
    (70, 100, 300, 150),
    v_runs=[(180.0, 110.0, 180.5, 125.0)],
)

_cell(
    "double_div_support_split",
    [
        _w2("alpha", 80, 112, "beta", 116, 160, 118, 132),
        _w2("gamma", 200, 244, "delta", 248, 284, 118, 132),
    ],
    (70, 100, 300, 150),
    v_runs=[(178.0, 100.0, 178.5, 150.0), (182.0, 100.0, 182.5, 150.0)],
)

_cell(
    "touch_edge_support_split",
    [
        _w2("alpha", 80, 112, "beta", 116, 160, 118, 132),
        _w2("gamma", 200, 244, "delta", 248, 284, 118, 132),
    ],
    (70, 100, 300, 150),
    v_runs=[(160.0, 100.0, 160.5, 150.0)],
)

_cell(
    "halfpt_cross_veto_pool",
    [
        _w2("alpha", 80, 112, "beta", 116, 160, 118, 132),
        _w2("gamma", 200, 244, "delta", 248, 284, 118, 132),
    ],
    (70, 100, 300, 150),
    v_runs=[(159.5, 100.0, 160.0, 150.0)],
)

_cell(
    "span_gap_fallback_split",
    [
        Line(
            spans=[
                Span(text="al", bbox=(80, 118, 115, 132)),
                Span(text="pha", bbox=(119, 118, 160, 132)),
            ],
            bbox=(80, 118, 160, 132),
        ),
        Line(
            spans=[
                Span(text="be", bbox=(200, 118, 235, 132)),
                Span(text="ta", bbox=(239, 118, 284, 132)),
            ],
            bbox=(200, 118, 284, 132),
        ),
    ],
    (70, 100, 300, 150),
)

_cell(
    "pua_geometric_split",
    [_line("\ue000\ue001", (80, 118, 150, 132)), _w2("ok", 200, 220, "fine", 224, 260, 118, 132)],
    (70, 100, 300, 150),
)

_cell(
    "symbol_geometric_split",
    [
        Line(
            spans=[Span(text="sigma", bbox=(80, 118, 150, 132))],
            bbox=(80, 118, 150, 132),
            symbol_ink=True,
        ),
        _w2("ok", 200, 220, "fine", 224, 260, 118, 132),
    ],
    (70, 100, 300, 150),
)

EXPECTED = {
    # id: ("split", [[texts...], ...]) or ("pool", None).
    # Pass/fail only by user direction: no reason labels (they would
    # need per-gate instrumentation to prove; geometry alone decides).
    "pair_split": ("split", [["alpha beta"], ["gamma delta"]]),
    "tight_11_pool": ("pool", None),
    "exact_12_split": ("split", [["alpha beta"], ["gamma delta"]]),
    "triple": ("split", [["aa bb"], ["cc dd"], ["ee ff"]]),
    "unequal_overlap": ("split", [["tall a", "tall b"], ["short c"]]),
    "multistack": (
        "split",
        [["left one", "left two", "left six"], ["right one", "right two", "right six"]],
    ),
    "nested_outer": ("split", [["A a"], ["B b1", "B b2"]]),
    "nested_inner_pool": ("pool", None),
    "single_line": ("pool", None),
    "overlap_pool": ("pool", None),
    "unmeasurable_pool": ("pool", None),
    "base_scripts_pool": ("pool", None),
    "roleless_overlap_pool": ("pool", None),
    "crossing_run_pool": ("pool", None),
    "coinciding_run_split": ("split", [["alpha beta"], ["gamma delta"]]),
    "escaping_pool": ("pool", None),
    "straddler_pool": ("pool", None),
    "no_lineup_pool": ("pool", None),
    "verdict_gap_disagree_pool": ("pool", None),
    "chain_atomic_pool": ("pool", None),
    "median_low_split": ("split", [["a a"], ["b b"], ["c c"], ["d d"]]),
    "median_high_pool": ("pool", None),
    "short_div_support_split": ("split", [["alpha beta"], ["gamma delta"]]),
    "double_div_support_split": ("split", [["alpha beta"], ["gamma delta"]]),
    "touch_edge_support_split": ("split", [["alpha beta"], ["gamma delta"]]),
    "halfpt_cross_veto_pool": ("pool", None),
    "span_gap_fallback_split": ("split", [["alpha"], ["beta"]]),
    "pua_geometric_split": ("split", [["\ue000\ue001"], ["ok fine"]]),
    "symbol_geometric_split": ("split", [["sigma"], ["ok fine"]]),
    "h_rule_split": ("split", [["entry one"], ["entry two"]]),
    "h_rule_sub_bar_pool": ("pool", None),
    "h_vinculum_pool": ("pool", None),
    "h_wrap_pool": ("pool", None),
    "h_diagonal_pool": ("pool", None),
    "h_nested_VH": ("split", [["L l"], ["R one", "R two"]]),
    "h_nested_HV": ("split", [["T one", "T two"], ["B bot"]]),
    "h_mix_scales": ("split", [["BIG ENTRY"], ["small note"]]),
    "h_escape_pool": ("pool", None),
    "h_xoutside_pool": ("pool", None),
    "h_touch_ignore_split": ("split", [["top half"], ["bottom half"]]),
    "h_touch_edge_y": ("split", [["top half"], ["bottom half"]]),
    "h_cross_veto_pool": ("pool", None),
    "x_outside_runs_split": ("split", [["alpha beta"], ["gamma delta"]]),
    "x_thick_run_skip_split": ("split", [["alpha beta"], ["gamma delta"]]),
    "h_bound_then_split": ("split", [["up one", "mid two"], ["low three"]]),
    "h_junk_runs_split": ("split", [["entry one"], ["entry two"]]),
}


def self_check():
    assert set(CELLS) == set(EXPECTED), set(CELLS) ^ set(EXPECTED)
    nlines = sum(len(c["lines"]) for c in CELLS.values())
    return {
        "cells": len(CELLS),
        "lines": nlines,
        "splits": sum(1 for v in EXPECTED.values() if v[0] == "split"),
        "pools": sum(1 for v in EXPECTED.values() if v[0] == "pool"),
    }


if __name__ == "__main__":
    import json

    print(json.dumps(self_check(), indent=1))
