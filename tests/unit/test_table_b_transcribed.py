"""Table B (p02) against HAND TRANSCRIPTION (expected_a2_p02.json).

Same harness as Table A: diff_json over projected content, shared
normalization (grouping spaces, minus). Mapping: code emits the
visual table as title-block (21 body rows: empty shell + 20 data)
plus a header-only block; the human truth is one 20-row table.
Empty code rows are skipped, never compared.
"""
import json

from learning_platform.models.document import diff_json
from tests.unit.a2_helpers import FIX, _layout, _norm_cell, _norm_pins


def _project_table_b():
    _, nodes = _layout("a2_p02")
    tabs = [n for n in nodes if n.get("content", {}).get("type") == "table"]
    assert len(tabs) == 2
    from learning_platform.models.document import DocumentNode
    for t in tabs:
        DocumentNode.model_validate(t)
    body = tabs[0]["content"]["rows"]
    rows = []
    for band in body:
        # grouping=False: print spacing preserved (see _norm_cell).
        cells = [_norm_cell("".join(x.get("text", "")
                                    for x in cc.get("content", [])),
                            grouping=False)
                 for cc in band["cells"]]
        if any(cells):
            rows.append(cells)
    return {"headers": tabs[1]["content"]["headers"], "rows": rows}


def test_table_b_matches_transcription() -> None:
    want = json.loads((FIX / "expected_a2_p02.json").read_text())[0]
    got = _project_table_b()
    diffs = diff_json(_norm_pins({"headers": want["headers"],
                                   "rows": want["rows"]},
                                  grouping=False),
                      {"headers": got["headers"], "rows": got["rows"]})
    assert diffs == [], diffs[:20]
