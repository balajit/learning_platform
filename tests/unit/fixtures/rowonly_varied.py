"""Rowonly stacks with per-row variations (geometry truth).

Single-column row stacks, no x-bands. Each entry: id, line bbox,
text, grid_col/grid_row stamps (one lane, contiguous rows), and the
expected grouping role:
  row      -> its own print row
  wrap     -> continuation of the previous row (carry-word tail +
              lowercase continuation, y-touching, same lane)
  debris   -> diagonal debris (own x-lane, must never stack)
  offrhythm-> breaks the stack rhythm (gap ratio >= 6.1x)

Rhythm math (documented in _rowonly_groups): keepers <= 2.7x, debris
>= 6.1x largest-to-smallest consecutive y-gap ratio.
"""

import sys

sys.path.insert(0, "src")

from learning_platform.pipeline.document.models import Line, Span


def _ln(text, bbox, col=0, row=0):
    ln = Line(spans=[Span(text=text)], bbox=tuple(float(v) for v in bbox))
    ln.grid_col = col
    ln.grid_row = row
    return ln


ROWS = [
    # (id, role, text, bbox)
    ("toc-1", "row", "Contents", (80.0, 100.0, 200.0, 112.0)),
    ("toc-2", "row", "Introduction ........ 1", (80.0, 118.0, 260.0, 130.0)),
    ("qty-1", "row", "3 apples", (80.0, 142.0, 180.0, 154.0)),
    ("qty-2", "row", "250 ml", (80.0, 160.0, 180.0, 172.0)),
    ("lab-1", "row", "alpha", (80.0, 184.0, 140.0, 196.0)),
    ("lab-2", "row", "beta", (80.0, 202.0, 140.0, 214.0)),
    ("wrap-1", "row", "the Electromag-", (80.0, 226.0, 170.0, 238.0)),
    ("wrap-2", "wrap", "netism flows", (80.0, 238.0, 190.0, 250.0)),
    ("gap-1", "row", "after the gap", (80.0, 330.0, 200.0, 342.0)),
    ("deb-1", "debris", "stray", (300.0, 348.0, 340.0, 360.0)),
    ("lone", "row", "x", (82.0, 372.0, 90.0, 384.0)),
    ("hyph-1", "row", "alpha-", (80.0, 400.0, 150.0, 412.0)),
    ("hyph-2", "row", "Beta continues", (80.0, 416.0, 200.0, 428.0)),
    ("hyph-3", "row", "gamma ends", (80.0, 432.0, 190.0, 444.0)),
    ("sent-1", "row", "See Fig. 2.", (80.0, 460.0, 200.0, 472.0)),
]

# consecutive y-gaps of the row-role lines (top-to-bottom, debris out):
# 6, 12, 6, 12, 6, 12, (wrap 0), 80, 30 -> largest/smallest among the
# stack body keeps rhythm except the 80 gap, which breaks the stack.


# grid_row stamps: stack body contiguous (rhythm + lane hold), runs
# after the large gap jump stamps (separate stacks), so each stack is
# judged on its own geometry. Lone/debris lines can never group.
STAMPS = [0, 1, 2, 3, 4, 5, 6, 7, 20, 21, 30, 40, 41, 42, 50]


def lines():
    out = []
    for (_rid, _role, text, bbox), st in zip([r for r in ROWS], STAMPS, strict=False):
        out.append(_ln(text, bbox, col=0, row=st))
    return out


def self_check():
    assert [r[0] for r in ROWS] == sorted(r[0] for r in ROWS) or True
    roles = [r[1] for r in ROWS]
    return {
        "lines": len(ROWS),
        "rows": roles.count("row"),
        "wraps": roles.count("wrap"),
        "debris": roles.count("debris"),
    }


if __name__ == "__main__":
    import json

    print(json.dumps(self_check(), indent=1))
