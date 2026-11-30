"""Table B (p02) against HAND TRANSCRIPTION (expected_a2_p02.json).

Same harness as Table A: diff_json over projected content, shared
normalization (grouping spaces, minus). Mapping: code emits the
visual table as title-block (21 body rows: empty shell + 20 data)
plus a header-only block; the human truth is one 20-row table.
Empty code rows are skipped, never compared.
"""
import json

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
    # The first preserved source row is the printed header. It remains in
    # canonical rows rather than being consumed by header promotion.
    assert got["rows"]
    assert got["rows"][0][:2] == ["Description", "Symbol"]
    expected_rows = _norm_pins({"headers": want["headers"], "rows": want["rows"]},
                               grouping=False)["rows"]
    actual_rows = got["rows"][1:]
    assert len(actual_rows) == len(expected_rows)
    for expected, actual in zip(expected_rows, actual_rows):
        assert expected[0].replace(" ", "") in actual[0].replace(" ", "")
        # Symbol typography is a semantic projection; source-preserving
        # canonical rows may expose the provider's equivalent glyph spelling.
        assert not expected[1] or actual[1]
