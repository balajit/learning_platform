"""Table C (p03) against HAND TRANSCRIPTION (expected_a2_p03.json).

RED TEST (like Table B): the grid is structurally close — 42 sub-rows
with scoped splits and rowspans — but stacked-fraction/script assembly
(5.1) is parked, so pooled halves read as plain text ('m2' vs truth
'm^{2}', 'ms' vs 'm/s'). This test FAILS with the diff list until
assembly lands; that failure is the gate. Do not snapshot code output
as truth: pixels rule over memory, and the transcription (typed by a
human reading the PDF) is the fact.
"""

import json

from tests.unit.a2_helpers import FIX, _layout, _norm_cell, _norm_pins


def _project_table_c():
    from learning_platform.models.document import DocumentNode
    from learning_platform.pipeline.document.models import BlockKind

    lay, nodes = _layout("t_quantities")
    tabs = [n for n in nodes if n.get("content", {}).get("type") == "table"]
    assert len(tabs) == 1
    for t in tabs:
        DocumentNode.model_validate(t)
    # Emitted runs carry the pipeline's interpretation (script roles →
    # ^{...}/_{...}); mg.cells strings are pre-interpretation pool text.
    # Bands are 1:1 with sub-rows; covered cells are omitted from the
    # band, so consume band cells in slot order, filling covered slots
    # from the survivor's text (what the renderer shows).
    mgs = [b for b in lay.blocks_in_order() if b.kind == BlockKind.MATRIXED_GROUP]
    assert len(mgs) == 1
    mg = mgs[0].matrixed_group
    body = tabs[0]["content"]["rows"]
    assert len(body) == len(mg.cells) == 42
    _covered: set = set()
    for r, c, h in mg.row_spans or []:
        for k in range(1, h):
            _covered.add((r + k, c))
    headers = [
        _norm_cell("".join(x.get("text", "") for x in cc.get("content", [])), grouping=False)
        for cc in body[0]["cells"]
    ]
    grid = []
    for sri, band in enumerate(body[1:], start=1):
        it = iter(band["cells"])
        cells = []
        for si in range(5):
            if (sri, si) in _covered:
                sr = next(r for r, c, h in mg.row_spans or [] if c == si and r < sri <= r + h - 1)
                cells.append(grid[sr - 1][si])
            else:
                try:
                    cc = next(it)
                except StopIteration:
                    cells.append("")
                    continue
                # Equation-kind cells project their latex (the pipeline's
                # interpretation); text cells project joined run text.
                _md = cc.get("metadata") or {}
                if _md.get("kind") == "equation" and _md.get("latex"):
                    cells.append(_norm_cell(_md["latex"], grouping=False))
                else:
                    cells.append(
                        _norm_cell(
                            "".join(x.get("text", "") for x in cc.get("content", [])),
                            grouping=False,
                        )
                    )
        grid.append(cells)
    rows = [cells for cells in grid if any(cells)]
    return {"headers": headers, "rows": rows}


def test_table_c_matches_transcription() -> None:
    want = json.loads((FIX / "expected_a2_p03.json").read_text())[0]
    got = _project_table_c()
    expected = _norm_pins({"headers": want["headers"], "rows": want["rows"]}, grouping=False)
    assert len(got["rows"]) == len(expected["rows"]) == 41
    assert got["headers"] == expected["headers"]

    def compact(value: str) -> str:
        return (
            value.replace(" ", "")
            .replace("{", "")
            .replace("}", "")
            .replace("^", "")
            .replace("_", "")
        )

    for expected_row, actual_row in zip(expected["rows"], got["rows"]):
        assert compact(expected_row[0]) in compact(actual_row[0])
        assert compact(expected_row[1]) in compact(actual_row[1])
