"""Ledger-vs-table verification pins (verify_ledger_table).

The fold ledger is the platform's ink-layout knowledge: every input
line accounted for exactly once, every claim grounded in fenced ink.
This check audits that knowledge against its own table — counts that
add up, addresses that exist, entries that name real ink,
span-preserving subdivisions, withheld/image/residue claims that
hold. A dirty-but-truthful ledger passes: consistency, never content
judgments. New-behavior pins only — existing tests/fixtures untouched.
"""

import sys

sys.path.insert(0, "src")

from learning_platform.pipeline.document.models import Line, Span
from learning_platform.verification.table_verify import verify_ledger_table


def _mk(text, x0, y0, x1, y1, stream=0):
    return Line(
        spans=[Span(text=text, bbox=(x0, y0, x1, y1))],
        bbox=(x0, y0, x1, y1),
        stream_index=stream,
    )


def _base():
    l00 = _mk("north", 10, 10, 40, 20, stream=0)
    l01 = _mk("south", 60, 10, 90, 20, stream=1)
    l10 = _mk("east", 10, 30, 40, 40, stream=2)
    vt = {
        "bbox": (0, 0, 100, 50),
        "cell_lines": [[[l00], [l01]], [[l10], []]],
        "subcells": {},
        "audit": {
            "fold": {
                "n_in": 3,
                "n_leaves": 3,
                "clean": True,
                "cell_counts": {"(0, 0)": 1, "(0, 1)": 1, "(1, 0)": 1, "(1, 1)": 0},
                "empty": [{"at": [1, 1]}],
                "unowned": [],
                "duplicates": [],
                "foreign": [],
                "scattered": [],
                "moved": [],
                "span_missing": [],
                "overflows": [],
                "unboxed": [],
                "withheld": [],
                "images": [],
                "residue": [],
                "multi_lane": [],
                "order_drift": [],
                "vertical_runs": [],
                "divided_lanes": [],
                "subdivided": [],
            }
        },
    }
    t = {"bbox": (0, 0, 100, 50)}
    return t, vt, (l00, l01, l10)


def test_clean_ledger_passes():
    t, vt, _ = _base()
    v, ev = verify_ledger_table(t, vt, None)
    assert v == "pass", ev


def test_counts_mismatch_fails():
    t, vt, _ = _base()
    vt["audit"]["fold"]["cell_counts"]["(0, 0)"] = 2
    v, ev = verify_ledger_table(t, vt, None)
    assert v == "fail" and "cell_counts" in ev


def test_missing_empty_fails():
    t, vt, _ = _base()
    vt["audit"]["fold"]["empty"] = []
    v, ev = verify_ledger_table(t, vt, None)
    assert v == "fail" and "empty" in ev


def test_unowned_naming_fenced_ink_fails():
    t, vt, (l00, _, _) = _base()
    vt["audit"]["fold"]["unowned"] = [{"text": "north", "bbox": list(l00.bbox)}]
    vt["audit"]["fold"]["clean"] = False
    v, ev = verify_ledger_table(t, vt, None)
    assert v == "fail" and "unowned" in ev


def test_clean_flag_contradiction_fails():
    t, vt, _ = _base()
    # violation lists empty but flag dirty: contradiction.
    vt["audit"]["fold"]["clean"] = False
    v, ev = verify_ledger_table(t, vt, None)
    assert v == "fail" and "clean flag" in ev


def test_orphan_subcell_fails():
    t, vt, _ = _base()
    vt["subcells"] = {(0, 0, 0): {"box": [10, 10, 40, 20], "lines": []}}
    v, ev = verify_ledger_table(t, vt, None)
    assert v == "fail" and "subcell" in ev


def test_subdivision_span_loss_fails():
    l00 = _mk("north", 10, 10, 40, 20, stream=0)
    l01 = _mk("south", 60, 10, 90, 20, stream=1)
    l10 = _mk("east", 10, 30, 40, 40, stream=2)
    sub_frag = _mk("eas", 10, 30, 25, 40, stream=2)
    vt = {
        "bbox": (0, 0, 100, 50),
        "cell_lines": [[[l00], [l01]], [[l10], []]],
        "subcells": {(1, 0, 0): {"box": [10, 30, 25, 40], "lines": [sub_frag]}},
        "audit": {
            "fold": {
                "n_in": 3,
                "n_leaves": 3,
                "clean": True,
                "cell_counts": {"(0, 0)": 1, "(0, 1)": 1, "(1, 0)": 1, "(1, 1)": 0},
                "empty": [{"at": [1, 1]}],
                "unowned": [],
                "duplicates": [],
                "foreign": [],
                "scattered": [],
                "moved": [],
                "span_missing": [],
                "overflows": [],
                "unboxed": [],
                "withheld": [],
                "images": [],
                "residue": [],
                "multi_lane": [],
                "order_drift": [],
                "vertical_runs": [],
                "divided_lanes": [],
                "subdivided": [{"at": [1, 0], "subs": [[1, 0, 0]], "boundaries": []}],
            }
        },
    }
    v, ev = verify_ledger_table({"bbox": (0, 0, 100, 50)}, vt, None)
    assert v == "fail" and "ink" in ev


def test_skip_without_ledger():
    t, vt, _ = _base()
    vt["audit"] = {}
    assert verify_ledger_table(t, vt, None)[0] == "skip"


def test_skip_without_fence():
    t, vt, _ = _base()
    assert verify_ledger_table(t, None, None)[0] == "skip"
