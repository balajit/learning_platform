"""Unit tests for inferred grid columns (pure geometry, no pipeline)."""
from learning_platform.pipeline.document import inferred_grid as ig


def _row(n, xs, jitter=0.0, tag="b"):
    return [(x + jitter, x + 8.0 + jitter, f"{tag}{i}") for i, x in enumerate(xs)]


XS5 = [0.0, 50.0, 100.0, 160.0, 230.0]


def test_consensus_finds_five_columns():
    rows = [_row(5, [x + (i % 3 - 1) * 1.5 for x in XS5], tag=f"r{i}")
            for i in range(9)]
    out = ig.infer_slots(rows, -5.0, 245.0, tol=6.0)
    assert len(out["slots"]) == 5, out["slots"]
    # Every payload lands exactly once (ink conservation).
    flat = [p for row in out["assign"] for slot in row for p in slot]
    want = [p for row in rows for _, _, p in row]
    assert sorted(flat) == sorted(want)
    assert out["spans"] == []


def test_no_recurring_gutter_gives_one_slot():
    rows = [[(0.0, 10.0, "a"), (30.0 + i * 10.0, 40.0 + i * 10.0, f"b{i}")]
            for i in range(5)]
    out = ig.infer_slots(rows, -5.0, 90.0, tol=4.0)
    assert len(out["slots"]) == 1
    assert out["spans"] == []


def test_touching_boxes_never_split():
    # Adjacent glyphs (no daylight) merge: spaces never split cells.
    rows = [[(0.0, 10.0, "a"), (10.0, 20.0, "b"), (60.0, 70.0, "c")]
            for _ in range(5)]
    out = ig.infer_slots(rows, -5.0, 80.0, tol=4.0)
    assert len(out["slots"]) == 2
    assert out["assign"][0][0] == ["a", "b"]


def test_boundary_crossing_box_is_colspan():
    rows = [_row(5, XS5, tag=f"r{i}") for i in range(5)]
    rows[2] = [(0.0, 8.0, "h0"), (0.0, 240.0, "wide"), (230.0, 238.0, "h4")]
    out = ig.infer_slots(rows, -5.0, 245.0, tol=6.0)
    assert len(out["slots"]) == 5
    assert (2, 0, 5) in out["spans"]
    flat = [p for row in out["assign"] for slot in row for p in slot]
    assert "wide" in flat and flat.count("wide") == 1


def test_recurring_interior_edge_splits_sub_column():
    rows = []
    for i in range(5):
        if i < 3:
            rows.append([(0.0, 8.0, f"a{i}"), (12.0, 20.0, f"b{i}"),
                         (60.0, 68.0, f"c{i}")])
        else:
            rows.append([(0.0, 20.0, f"w{i}"), (60.0, 68.0, f"c{i}")])
    out = ig.infer_slots(rows, -5.0, 75.0, tol=4.0)
    assert len(out["slots"]) == 3, out["slots"]
    # The wide boxes now span the two sub-slots.
    assert (3, 0, 2) in out["spans"] and (4, 0, 2) in out["spans"]
    flat = [p for row in out["assign"] for slot in row for p in slot]
    want = [p for row in rows for _, _, p in row]
    assert sorted(flat) == sorted(want)


def test_lone_splitter_does_not_split():
    # One row subdividing against four whole rows: no consensus, no split.
    rows = [[(0.0, 8.0, f"a{i}"), (12.0, 20.0, f"b{i}"),
             (60.0, 68.0, f"c{i}")] if i == 0
            else [(0.0, 20.0, f"w{i}"), (60.0, 68.0, f"c{i}")]
            for i in range(5)]
    out = ig.infer_slots(rows, -5.0, 75.0, tol=4.0)
    assert len(out["slots"]) == 2, out["slots"]


def test_rule_edges_anchor_polluted_gutters():
    # Empty cells make wide content gaps whose midpoints drift; h-rule
    # tile edges recur every row and anchor the true boundaries.
    rows = [
        [(0.0, 8.0, "a0"), (50.0, 58.0, "b0"), (100.0, 108.0, "c0")],
        [(0.0, 20.0, "wide1")],  # col2 empty: gap spans two columns
        [(0.0, 8.0, "a2"), (50.0, 58.0, "b2"), (100.0, 108.0, "c2")],
        [(0.0, 8.0, "a3"), (60.0, 68.0, "wide3")],  # col2+3 spanned
        [(0.0, 8.0, "a4"), (50.0, 58.0, "b4"), (100.0, 108.0, "c4")],
    ]
    rules = [[0.0, 50.0, 100.0]] * 5  # tile edges recur every row
    out = ig.infer_slots(rows, 0.0, 108.0, tol=4.0, row_rule_xs=rules)
    assert out["slots"] == [(0.0, 50.0), (50.0, 100.0), (100.0, 108.0)], \
        out["slots"]
    assert out["spans"] == [], out["spans"]
    flat = [p for row in out["assign"] for slot in row for p in slot]
    assert sorted(flat) == sorted(p for row in rows for _, _, p in row)


def test_table_limits_refuse_excess_rows_before_reconstruction():
    rows = [_row(2, [0.0, 40.0], tag=f"r{i}") for i in range(4)]

    out = ig.infer_slots(
        rows,
        -5.0,
        60.0,
        tol=4.0,
        limits={"max_rows": 3},
    )

    assert out["slots"] == []
    assert out["resource_failure"]["limit"] == "max_rows"
    assert out["resource_failure"]["observed"] == 4


def test_table_limits_refuse_column_and_occupancy_explosion():
    rows = [_row(5, [0.0, 20.0, 40.0, 60.0, 80.0]) for _ in range(4)]

    columns = ig.infer_slots(
        rows,
        -5.0,
        100.0,
        tol=2.0,
        limits={"max_columns": 2},
    )
    occupancy = ig.infer_slots(
        rows,
        -5.0,
        100.0,
        tol=2.0,
        limits={"max_occupancy_cells": 3},
    )

    assert columns["resource_failure"]["limit"] == "max_columns"
    assert occupancy["resource_failure"]["limit"] == "max_occupancy_cells"


def test_table_limits_reject_non_finite_geometry():
    out = ig.infer_slots(
        [[(float("nan"), 10.0, "bad")]],
        0.0,
        20.0,
        tol=2.0,
    )

    assert out["resource_failure"]["code"] == "TABLE_GEOMETRY_INVALID"


def test_gap_filter_optimized_output_matches_reference() -> None:
    runs = [
        ig.merge_runs(row)
        for row in [
            [(0.0, 8.0, "a"), (30.0, 38.0, "b"), (60.0, 68.0, "c")],
            [(0.0, 8.0, "d"), (45.0, 53.0, "e")],
            [(0.0, 8.0, "f"), (30.0, 38.0, "g"), (60.0, 68.0, "h")],
        ]
    ]
    boxes = [
        [(x0, x1, payload) for x0, x1, payload in row]
        for row in [
            [(0.0, 8.0, "a"), (30.0, 38.0, "b"), (60.0, 68.0, "c")],
            [(0.0, 8.0, "d"), (45.0, 53.0, "e")],
            [(0.0, 8.0, "f"), (30.0, 38.0, "g"), (60.0, 68.0, "h")],
        ]
    ]

    expected = []
    for row_index, row_gaps in enumerate([ig.row_gaps(row) for row in runs]):
        kept = []
        for gap_x0, gap_x1 in row_gaps:
            excluded = False
            for other_index, items in enumerate(boxes):
                if other_index == row_index:
                    continue
                for x0, x1, _payload in items:
                    center = (x0 + x1) / 2.0
                    if gap_x0 < center < gap_x1 and not (x0 <= gap_x0 and x1 >= gap_x1):
                        excluded = True
                        break
                if excluded:
                    break
            if not excluded:
                kept.append((gap_x0 + gap_x1) / 2.0)
        expected.append(kept)

    assert ig.gap_mids_filtered(runs, boxes) == expected
