"""Deterministic Phase 4 adversarial coverage for table reconstruction."""

import pytest

from learning_platform.pipeline.document import inferred_grid as ig
from learning_platform.pipeline.document.table_topology import (
    TableOutcome,
    TableTopology,
    table_outcome,
    validate_table_topology,
)


def _payloads(rows):
    return [payload for row in rows for _x0, _x1, payload in row]


def _assigned(result):
    return [payload for row in result.get("assign", []) for slot in row for payload in slot]


@pytest.mark.parametrize(
    ("name", "rows", "expected_columns"),
    [
        (
            "borderless",
            [[(0, 8, f"a{row}"), (40, 48, f"b{row}"), (80, 88, f"c{row}")] for row in range(4)],
            3,
        ),
        (
            "horizontal-rules-only",
            [[(0, 8, f"a{row}"), (40, 48, f"b{row}"), (80, 88, f"c{row}")] for row in range(4)],
            3,
        ),
        (
            "empty-middle-cell",
            [
                [(0, 8, "a0"), (80, 88, "c0")],
                [(0, 8, "a1"), (40, 48, "b1"), (80, 88, "c1")],
                [(0, 8, "a2"), (40, 48, "b2"), (80, 88, "c2")],
                [(0, 8, "a3"), (40, 48, "b3"), (80, 88, "c3")],
            ],
            3,
        ),
        (
            "wrapped-description",
            [
                [(0, 30, "description line one"), (60, 68, "10"), (90, 98, "25")],
                [(0, 30, "description line two"), (60, 68, ""), (90, 98, "")],
                [(0, 30, "description line three"), (60, 68, ""), (90, 98, "")],
            ],
            3,
        ),
    ],
)
def test_adversarial_table_shapes_preserve_assignment(
    name: str,
    rows: list[list[tuple[float, float, str]]],
    expected_columns: int,
) -> None:
    rules = None
    if name == "horizontal-rules-only":
        rules = [[0.0, 40.0, 80.0]] * len(rows)
    result = ig.infer_slots(
        rows,
        0.0,
        100.0,
        tol=4.0,
        row_rule_xs=rules,
    )

    assert not result.get("resource_failure"), result
    assert len(result["slots"]) == expected_columns
    assert sorted(_assigned(result)) == sorted(_payloads(rows))


def test_aligned_prose_stays_one_flow_slot() -> None:
    rows = [[(0, 90, f"prose paragraph {row} with aligned text")] for row in range(4)]

    result = ig.infer_slots(rows, 0.0, 100.0, tol=4.0)

    assert len(result["slots"]) == 1
    assert sorted(_assigned(result)) == sorted(_payloads(rows))


def test_subdivision_and_pairwise_budgets_terminate_deterministically() -> None:
    rows = [[(0, 8, f"a{row}"), (12, 20, f"b{row}"), (40, 48, f"c{row}")] for row in range(8)]
    first = ig.infer_slots(
        rows,
        0.0,
        60.0,
        tol=2.0,
        limits={"max_iterations": 0},
    )
    second = ig.infer_slots(
        rows,
        0.0,
        60.0,
        tol=2.0,
        limits={"max_pairwise_comparisons": 1},
    )

    assert first == ig.infer_slots(
        rows,
        0.0,
        60.0,
        tol=2.0,
        limits={"max_iterations": 0},
    )
    assert first["resource_failure"]["limit"] == "max_iterations"
    assert second["resource_failure"]["limit"] == "max_pairwise_comparisons"


@pytest.mark.parametrize("outcome", list(TableOutcome))
def test_table_outcome_vocabulary_is_total(outcome: TableOutcome) -> None:
    topology = TableTopology(
        rows=1,
        columns=1,
        status=("valid" if outcome is TableOutcome.ACCEPTED else outcome.value),
        outcome=outcome,
    )

    validation = validate_table_topology(topology)

    assert table_outcome(topology, validation) is outcome
