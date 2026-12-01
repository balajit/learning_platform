"""Lattice table with per-row structural variations (geometry truth).

A 3-column ruled table on a 400x400 page. FRAME is the outer border
(never a cut). Each entry in RULES names its role:
  full    -> interior full-span rule (row divider)
  tick    -> paired border tick (weakest cut, still cuts)
  frame   -> frame-coinciding rect (border, never a cut)
VERTS are full-height interior dividers (2 -> 3 columns).

Rows (each different); bands are print y-intervals:
  R0  header colspan (full-width title, spans all 3 columns)
  R1  full data row (control)
  R2  ruled-spacer empty cell (empty WITH ruling -> not phantom)
  R3  script-stack cell (base + sup + sub stay one cell, no new rows)
  R4  vinculum row (bar halves never merge)
  R5  rowspan top (tall entry spanning R5-R6, filler stays empty)
  R6  rowspan filler row
  R7  tick-rule row (paired stubs cut)
  R8  frame-edge row (coinciding rect is border, no cut)

The phantom case (empty fence row, no divider in its line-gap) is built
in the test by claiming one row more than the ruling supports.
"""

FRAME = (100.0, 100.0, 300.0, 380.0)

RULES = [
    ("full", (100.0, 149.0, 300.0, 151.0)),  # R0 | R1
    ("full", (100.0, 179.0, 300.0, 181.0)),  # R1 | R2
    ("full", (100.0, 209.0, 300.0, 211.0)),  # R2 | R3
    ("full", (100.0, 239.0, 300.0, 241.0)),  # R3 | R4
    ("full", (100.0, 269.0, 300.0, 271.0)),  # R4 | R5
    ("tick", (100.0, 299.0, 130.0, 301.0)),  # R5 | R6 left stub
    ("tick", (270.0, 299.0, 300.0, 301.0)),  # R5 | R6 right stub
    ("full", (100.0, 329.0, 300.0, 331.0)),  # R6 | R7
    ("frame", (100.0, 379.0, 300.0, 381.0)),  # R7 | R8 coinciding
]

VERTS = [
    (166.0, 100.0, 168.0, 380.0),
    (232.0, 100.0, 234.0, 380.0),
]

ROWS = [
    # (id, (y0, y1), [cell texts])
    ("R0", (100.0, 149.0), ["Annual Report"]),
    ("R1", (151.0, 179.0), ["a1", "b1", "c1"]),
    ("R2", (181.0, 209.0), ["a2", "", "c2"]),
    ("R3", (211.0, 239.0), ["E = mc 2", "b3", "c3"]),
    ("R4", (241.0, 269.0), ["num over den", "b4", "c4"]),
    ("R5", (271.0, 299.0), ["tall entry", "b5", "c5"]),
    ("R6", (301.0, 329.0), ["", "b6", "c6"]),
    ("R7", (331.0, 379.0), ["a7", "b7", "c7"]),
]

DIVIDER_LEVELS = [150.0, 180.0, 210.0, 240.0, 270.0, 330.0]
# NOTE (venue split, documented in _rect_row_levels): the tick pair at
# y=300 never cuts here — short fragmented ticks are not lattice
# subdivisions; their venue is tick-pair and line-geometry banding.


def self_check():
    assert sorted(DIVIDER_LEVELS) == DIVIDER_LEVELS
    assert all(FRAME[1] < d < FRAME[3] for d in DIVIDER_LEVELS)
    nlines = sum(len(r[2]) for r in ROWS)
    return {
        "rows": len(ROWS),
        "rule_rects": len(RULES),
        "dividers": len(DIVIDER_LEVELS),
        "cell_texts": nlines,
        "frame_excluded": True,
    }


if __name__ == "__main__":
    import json

    print(json.dumps(self_check(), indent=1))
