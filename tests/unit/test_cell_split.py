"""Cell-split helper pins (T-V, T-P, T-H): pure function, no mutation.

Targets `_split_cell(cell_lines, cell_bbox, v_runs, h_runs, width,
axis)` — the common splitter for columns and cells (axis = "x" for
vertical sub-columns, "y" for horizontal sub-stacks). Written
test-first: every test fails until the implementation lands. Split
tests assert conservation (items partition the input lines exactly,
order deterministic); pool tests assert None.

Truth lives in matrixed_cell_battery.EXPECTED (single source).
Axis: h_* cells split on "y", the rest on "x" (nested second levels
are explicit composition tests below).
"""

import sys

sys.path.insert(0, "src")
sys.path.insert(0, "tests/unit")
sys.path.insert(0, "tests/unit/fixtures")

import matrixed_cell_battery as B  # noqa: E402
import pytest  # noqa: E402

try:
    from learning_platform.pipeline.document.table_builder import (  # noqa: E402
        _split_cell as _impl,
    )
except ImportError:
    _impl = None


def _split(cid, axis=None, **kw):
    if _impl is None:
        raise NotImplementedError("cell splitter not implemented (TDD: spec first)")
    c = B.CELLS[cid]
    ax = axis if axis is not None else ("y" if cid.startswith("h_") else "x")
    _kw = {"v_runs": c["v_runs"], "h_runs": c["h_runs"], "width": 600.0, "axis": ax}
    _kw.update(kw)
    return _impl(c["lines"], c["bbox"], **_kw)


def _texts(items):
    assert items is not None
    return [[ln.text for ln in it] for it in items]


def _conserves(cid, items):
    want = sorted(ln.text for ln in B.CELLS[cid]["lines"])
    got = sorted(t for it in items for t in [ln.text for ln in it])
    assert got == want, (cid, got, want)


def _need_impl():
    try:
        from learning_platform.pipeline.document.table_builder import (  # noqa: E402
            _split_cell as _f,
        )

        return _f
    except ImportError:
        raise NotImplementedError("cell splitter not implemented (TDD: spec first)")


SPLITS = [cid for cid, (k, _) in B.EXPECTED.items() if k == "split"]
POOLS = [cid for cid, (k, _) in B.EXPECTED.items() if k == "pool"]


@pytest.mark.parametrize("cid", SPLITS)
def test_cells_split(cid):
    if cid in ("h_nested_VH", "h_nested_HV"):
        pytest.skip("nested composition asserted explicitly below")
    assert _texts(_split(cid)) == B.EXPECTED[cid][1]
    _conserves(cid, _split(cid))


@pytest.mark.parametrize("cid", POOLS)
def test_cells_pool(cid):
    assert _split(cid) is None


def test_nested_outer_then_inner():
    items = _split("nested_outer")
    assert _texts(items) == [["A a"], ["B b1", "B b2"]]
    _conserves("nested_outer", items)
    # Step 2 of the nesting: the B sub-cell alone pools (10pt < 12).
    assert _split("nested_inner_pool") is None


def test_h_nested_VH_levels():
    items = _split("h_nested_VH", axis="x")
    assert _texts(items) == [["L l"], ["R one", "R two"]]
    _conserves("h_nested_VH", items)
    r_lines = [ln for it in items for ln in it if ln.text != "L l"]
    r2 = _need_impl()(r_lines, (190.0, 90.0, 300.0, 190.0), width=600.0, axis="y")
    assert [[ln.text for ln in it] for it in r2] == [["R one"], ["R two"]]
    got = sorted(ln.text for it in r2 for ln in it)
    assert got == ["R one", "R two"]


def test_h_nested_HV_levels():
    items = _split("h_nested_HV")
    assert _texts(items) == [["T one", "T two"], ["B bot"]]
    t2 = _need_impl()(items[0], (70.0, 90.0, 300.0, 124.0), width=600.0, axis="x")
    assert [[ln.text for ln in it] for it in t2] == [["T one"], ["T two"]]


# --- Group 1: branch/exception coverage ---


def test_width_independence():
    a = _split("pair_split", width=400.0)
    b = _split("pair_split", width=600.0)
    c = _split("pair_split", width=1200.0)
    assert _texts(a) == _texts(b) == _texts(c) == [["alpha beta"], ["gamma delta"]]


def test_width_fallback():
    assert _texts(_split("pair_split", width=0)) == [["alpha beta"], ["gamma delta"]]
    assert _texts(_split("pair_split", width=None)) == [["alpha beta"], ["gamma delta"]]


def test_invalid_axis_pools():
    assert _split("pair_split", axis="z") is None


def test_malformed_runs_skipped():
    items = _split(
        "coinciding_run_split",
        v_runs=[(1, 2), ("a", "b", "c", "d"), None, (180.0, 100.0, 180.5, 150.0)],
    )
    assert _texts(items) == [["alpha beta"], ["gamma delta"]]


def test_empty_and_none_runs_equivalent():
    assert _texts(_split("pair_split", v_runs=[])) == _texts(_split("pair_split", v_runs=None))


def test_no_mutation_of_inputs():
    import json

    c = B.CELLS["multistack"]
    before = json.dumps(
        [
            [ln.text, list(ln.bbox), [(s.text, list(s.bbox), s.script_role) for s in ln.spans]]
            for ln in c["lines"]
        ],
        sort_keys=True,
    )
    try:
        _split("multistack")
    except NotImplementedError:
        pass
    after = json.dumps(
        [
            [ln.text, list(ln.bbox), [(s.text, list(s.bbox), s.script_role) for s in ln.spans]]
            for ln in c["lines"]
        ],
        sort_keys=True,
    )
    assert before == after


def test_span_order_preserved():
    try:
        items = _split("span_gap_fallback_split")
    except NotImplementedError:
        raise
    assert _texts(items) == [["alpha"], ["beta"]]
    first = items[0][0]
    assert [s.text for s in first.spans] == ["al", "pha"]


def test_idempotence_items_pool_as_cells():
    items = _split("pair_split")
    assert _texts(items) == [["alpha beta"], ["gamma delta"]]
    for it in items:
        c = B.CELLS["pair_split"]
        assert _need_impl()(it, c["bbox"], width=600.0, axis="x") is None


def test_large_cell_terminates_and_conserves():
    from learning_platform.pipeline.document.models import Line as _L
    from learning_platform.pipeline.document.models import Span as _S

    lines = []
    for i in range(200):
        x0 = 80.0 if i % 2 == 0 else 220.0
        y0 = 100.0 + (i // 2) * 14.0
        lines.append(
            _L(
                spans=[
                    _S(
                        text="w%d" % i,
                        bbox=(x0, y0, x0 + 60.0, y0 + 12.0),
                        word_boxes=[
                            ["w%d" % i, x0, y0, x0 + 28.0, y0 + 12.0],
                            ["x", x0 + 32.0, y0, x0 + 60.0, y0 + 12.0],
                        ],
                    )
                ],
                bbox=(x0, y0, x0 + 60.0, y0 + 12.0),
            )
        )
    items = _need_impl()(lines, (70.0, 90.0, 300.0, 1600.0), width=600.0, axis="x")
    assert items is not None and len(items) == 2
    got = sorted(ln.text for it in items for ln in it)
    assert got == sorted(ln.text for ln in lines)


def test_stubbed_verdict_empty_band_pools(monkeypatch):
    import learning_platform.pipeline.document.grid as _gridmod

    def _stub(boxes, width, gap=None):
        ns = __import__("types").SimpleNamespace
        return ns(col_id=[0, 0], col_bands=[[80.0], []], rows=[[0, 1]], med_h=12.0)

    monkeypatch.setattr(_gridmod, "build_page_grid", _stub)
    assert _split("pair_split") is None


def test_stubbed_verdict_col_id_mismatch_pools(monkeypatch):
    import learning_platform.pipeline.document.grid as _gridmod

    def _stub(boxes, width, gap=None):
        ns = __import__("types").SimpleNamespace
        return ns(col_id=[0], col_bands=[[80.0], [200.0]], rows=[[0], [1]], med_h=12.0)

    monkeypatch.setattr(_gridmod, "build_page_grid", _stub)
    assert _split("pair_split") is None


def test_stubbed_verdict_unavailable_pools(monkeypatch):
    import learning_platform.pipeline.document.grid as _gridmod

    monkeypatch.delattr(_gridmod, "build_page_grid")
    assert _split("pair_split") is None


def test_verdict_y_straddle_vetoes_split(monkeypatch):
    import learning_platform.pipeline.document.grid as _gridmod

    # One row group for both lines despite the validated y-gap:
    # the verdict straddles the boundary -> pool.
    monkeypatch.setattr(_gridmod, "row_bands", lambda boxes: [[0, 1]])
    assert _split("h_rule_split") is None


def test_verdict_y_bad_index_pools(monkeypatch):
    import learning_platform.pipeline.document.grid as _gridmod

    monkeypatch.setattr(_gridmod, "row_bands", lambda boxes: [[0, 9]])
    assert _split("h_rule_split") is None


def test_degenerate_inputs_pool():
    from types import SimpleNamespace

    from learning_platform.pipeline.document.table_builder import (
        _split_cell as _impl,
    )

    good = B.CELLS["pair_split"]["lines"][0]
    bbox = (70.0, 100.0, 300.0, 150.0)
    # Non-iterable lines.
    assert _impl(5, bbox, axis="x") is None
    # Line without readable bbox.
    assert _impl([good, SimpleNamespace(text="ghost")], bbox, axis="x") is None
    # Zero-area and wrong-arity boxes.
    assert (
        _impl(
            [good, SimpleNamespace(text="flat", bbox=(80.0, 118.0, 80.0, 132.0), spans=[])],
            bbox,
            axis="x",
        )
        is None
    )
    assert (
        _impl(
            [good, SimpleNamespace(text="short", bbox=(80.0, 118.0, 150.0), spans=[])],
            bbox,
            axis="x",
        )
        is None
    )
    # Bad container bbox.
    assert _impl([good, good], (70.0, 100.0, 300.0), axis="x") is None
    # Non-list spans are skipped, not fatal (pool follows: roles unreadable).
    nos = SimpleNamespace(text="alpha beta", bbox=(80.0, 118.0, 160.0, 132.0), spans=5, bars=None)
    assert _impl([good, nos], bbox, axis="x") is None


def test_malformed_word_entry_skipped():
    from learning_platform.pipeline.document.models import Line, Span

    w1 = Line(
        spans=[
            Span(
                text="alpha beta",
                bbox=(80.0, 118.0, 160.0, 132.0),
                word_boxes=[
                    ["alpha", 80.0, 118.0, 112.0, 132.0],
                    "BAD",
                    ("beta", 116.0, 118.0, 160.0, 132.0),
                ],
            )
        ],
        bbox=(80.0, 118.0, 160.0, 132.0),
    )
    w2 = B.CELLS["pair_split"]["lines"][1]
    items = _need_impl()([w1, w2], (70.0, 100.0, 300.0, 150.0), width=600.0, axis="x")
    assert items is not None and len(items) == 2


def test_bad_span_bbox_skipped():
    import copy

    from learning_platform.pipeline.document.models import Span

    w1 = copy.deepcopy(B.CELLS["pair_split"]["lines"][0])
    w1.spans.append(Span(text="ghost", bbox=(80.0, 118.0, 150.0, 132.0)))
    object.__setattr__(w1.spans[1], "bbox", None)
    w2 = B.CELLS["pair_split"]["lines"][1]
    items = _need_impl()([w1, w2], (70.0, 100.0, 300.0, 150.0), width=600.0, axis="x")
    assert items is not None and len(items) == 2


def test_roles_unavailable_pools(monkeypatch):
    import learning_platform.pipeline.document.tables as _tables

    def _boom(ln):
        raise TypeError("no roles")

    monkeypatch.setattr(_tables, "_line_roles", _boom)
    assert _split("pair_split") is None


def test_trigger_geometry_unavailable_pools(monkeypatch):
    import learning_platform.pipeline.document.tables as _tables

    def _boom(a, b):
        raise TypeError("no trigger")

    monkeypatch.setattr(_tables, "_shared_band", _boom)
    assert _split("base_scripts_pool") is None


def test_import_failure_pools(monkeypatch):
    import learning_platform.pipeline.document.tables as _tables

    monkeypatch.delattr(_tables, "_line_roles")
    assert _split("pair_split") is None


def test_verdict_raising_pools(monkeypatch):
    import learning_platform.pipeline.document.grid as _gridmod

    def _boom(boxes, width, gap=None):
        raise TypeError("no vector layer")

    monkeypatch.setattr(_gridmod, "build_page_grid", _boom)
    assert _split("pair_split") is None


def test_verdict_straddle_vetoes_split(monkeypatch):
    from types import SimpleNamespace

    import learning_platform.pipeline.document.grid as _gridmod

    def _stub(boxes, width, gap=None):
        return SimpleNamespace(
            col_id=[0 for _ in boxes], col_bands=[[80.0], [200.0]], rows=[[0], [1]], med_h=14.0
        )

    monkeypatch.setattr(_gridmod, "build_page_grid", _stub)
    assert _split("pair_split") is None


def test_verdict_y_unclaimed_pools(monkeypatch):
    import learning_platform.pipeline.document.grid as _gridmod

    monkeypatch.setattr(_gridmod, "row_bands", lambda boxes: [[0]])
    assert _split("h_rule_split") is None


def test_span_identity_preserved_all_splits():
    for cid, (kind, _exp) in B.EXPECTED.items():
        if kind != "split":
            continue
        c = B.CELLS[cid]
        ax = "y" if cid.startswith("h_") else "x"
        if cid in ("h_nested_VH", "h_nested_HV"):
            continue  # composition covered explicitly elsewhere
        before = {id(ln): [id(s) for s in ln.spans] for ln in c["lines"]}
        items = _split(cid, axis=ax)
        assert items is not None
        for it in items:
            for ln in it:
                assert [id(s) for s in ln.spans] == before[id(ln)]


def test_no_mutation_all_cells():
    import json

    def _snap_lines(lines):
        return json.dumps(
            [
                [
                    ln.text,
                    list(ln.bbox),
                    [
                        [
                            s.text,
                            list(s.bbox),
                            s.script_role,
                            [
                                list(w) if not isinstance(w, str) else w
                                for w in (s.word_boxes or [])
                            ],
                        ]
                        for s in ln.spans
                    ],
                    [list(b) for b in (ln.bars or [])],
                ]
                for ln in lines
            ],
            sort_keys=True,
        )

    for cid, c in B.CELLS.items():
        before = _snap_lines(c["lines"])
        try:
            ax = "y" if cid.startswith("h_") else "x"
            _split(cid, axis=ax)
        except NotImplementedError:
            pass
        assert _snap_lines(c["lines"]) == before, cid
