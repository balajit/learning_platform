"""Fixture tests against HAND TRANSCRIPTION (expected_a2_pNN.json).

Ground truth is typed by a human reading the PDF — never a snapshot
of code output. Convention (see fixtures/pdfs/README.md): KaTeX
(`A \\times 10^{n}`, `10^{30}`, `m/s^{2}`), digit-grouping spaces
stripped, unicode Greek/·/° kept.

Table A (p01): print rules the table in triple-row bands (verified:
10 long horizontal rules at triple-baseline pitch), so bands are
print truth — 11 bands: title, header-row shell, 9 data bands
(8 triples + the 10^0 single). The test asserts:

1. structure: per-band per-cell fenced line counts match print
   (a fence leak or dropped line breaks the counts and fails here);
2. data: each band cell's run text, normalized (whitespace
   collapsed, digit-grouping spaces stripped), equals the
   transcribed band cell character-for-character;
3. headers: the split-off header block reads Factor/Prefix/Symbol
   (Power is unlabeled in print).
"""
import json

from tests.unit.a2_helpers import FIX, _layout, _norm_cell, _norm_pins

BAND_COUNTS = [[1, 0, 0, 0], [0, 0, 0, 0],
               [3, 3, 3, 3], [3, 3, 3, 3], [3, 3, 3, 3], [3, 3, 3, 3],
               [1, 1, 1, 1],
               [3, 3, 3, 3], [3, 3, 3, 3], [3, 3, 3, 3], [3, 3, 3, 3]]



def test_table_a_headers_split_as_printed() -> None:
    _, nodes = _layout("a2_p01")
    tabs = [n for n in nodes if n.get("content", {}).get("type") == "table"]
    assert len(tabs) == 2
    # UI contract: table nodes must validate as DocumentNode/TableBlock
    # (structure drops unvalidatable nodes silently — a shape break
    # must fail here, loudly, not vanish downstream).
    from learning_platform.models.document import DocumentNode
    for t in tabs:
        DocumentNode.model_validate(t)
    header_block = tabs[1]["content"]
    assert header_block["headers"] == ["Factor", "Prefix", "Symbol"]
    assert header_block["rows"] == []


def test_table_a_band_line_counts_match_print() -> None:
    lay, _ = _layout("a2_p01")
    big = [b for b in lay.blocks_in_order()
           if b.kind.value == "table" and (b.table_rows or 0) > 5]
    assert len(big) == 1
    got = [[len(lns) for lns in row]
           for row in (big[0].table_cell_lines or [])]
    assert got == BAND_COUNTS, got


def test_table_a_band_data_matches_transcription() -> None:
    # JSON diff, not per-field asserts: the transcription is the want
    # side, the live projection the got side, diff_json reports every
    # mismatch with its path. Projection (headers + joined cell texts)
    # is deliberate: style floats are deterministic exhaust, not human
    # reading — words and structure are what's pinned. Normalization
    # (grouping spaces, minus) is print faithfulness, documented above.
    from learning_platform.models.document import diff_json
    _, nodes = _layout("a2_p01")
    tabs = [n for n in nodes if n.get("content", {}).get("type") == "table"]
    body = tabs[0]["content"]["rows"]
    assert len(body) == 10
    want = json.loads((FIX / "expected_a2_p01.json").read_text())[0]
    got_bands = []
    for band in body[1:]:
        got_bands.append([
            _norm_cell("".join(x.get("text", "") for x in cc.get("content", [])))
            for cc in band["cells"]])
    diffs = diff_json(_norm_pins({"title": want["title"],
                                   "bands": want["bands"]}),
                      {"title": _norm_cell(tabs[0]["content"]["headers"][0]),
                       "bands": got_bands})
    assert diffs == [], diffs[:12]
    header_block = tabs[1]["content"]
    diffs = diff_json({"headers": ["Factor", "Prefix", "Symbol"], "rows": []},
                      {"headers": header_block["headers"],
                       "rows": header_block["rows"]})
    assert diffs == [], diffs[:6]
