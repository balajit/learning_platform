"""M4 source-backed solved-problem graph tests."""

from __future__ import annotations

from learning_platform.pipeline.document.problem_graph import (
    ProblemRelationship,
    ProblemSolution,
    ProblemStep,
    build_problem_solution,
)


def test_problem_steps_preserve_order_and_observed_bindings() -> None:
    solution = build_problem_solution(
        [
            ProblemStep(
                "answer",
                2,
                "final_answer",
                source_references=("line/3",),
                equation_references=("eq/2",),
                variable_bindings=(("v", "10"),),
                unit_bindings=(("v", "m/s"),),
            ),
            ProblemStep("prompt", 0, "prompt", source_references=("line/1",)),
            ProblemStep(
                "work", 1, "equation", source_references=("line/2",), equation_references=("eq/1",)
            ),
        ],
        [ProblemRelationship("work", "answer", "derives", source_references=("line/3",))],
    )

    assert [step.step_id for step in solution.steps] == ["prompt", "work", "answer"]
    assert solution.steps[2].unit_bindings == (("v", "m/s"),)
    assert solution.status == "observed"


def test_partial_and_multiple_paths_remain_explicit() -> None:
    solution = build_problem_solution(
        [
            ProblemStep("s1", 0, "equation", source_references=("line/1",)),
            ProblemStep(
                "s2",
                1,
                "unresolved",
                status="unresolved",
                diagnostics=("missing-intermediate-step",),
            ),
            ProblemStep("s3", 1, "equation", source_references=("line/3",)),
        ],
        [
            ProblemRelationship("s1", "s2", "path-a"),
            ProblemRelationship("s1", "s3", "path-b"),
        ],
    )

    assert len(solution.relationships) == 2
    assert solution.steps[1].status == "unresolved"
    assert [item.kind for item in solution.relationships] == ["path-a", "path-b"]


def test_missing_relationship_reference_is_unresolved_without_invention() -> None:
    solution = build_problem_solution(
        [ProblemStep("s1", 0, "equation", source_references=("line/1",))],
        [ProblemRelationship("s1", "missing", "derives")],
    )

    assert solution.relationships[0].status == "unresolved"
    assert "missing-step-reference" in solution.relationships[0].diagnostics
    assert solution.status == "partial"


def test_unresolved_step_prevents_observed_solution_status() -> None:
    solution = build_problem_solution(
        [
            ProblemStep("s1", 0, "unresolved", status="unresolved", source_references=("line/1",)),
        ]
    )

    assert solution.status == "partial"


def test_relationship_only_provenance_survives_graph_aggregation() -> None:
    solution = build_problem_solution(
        [
            ProblemStep("s1", 0, "equation", source_references=("line/1",)),
            ProblemStep("s2", 1, "answer", source_references=("line/2",)),
        ],
        [ProblemRelationship("s1", "s2", "derives", source_references=("link/1",))],
    )

    assert solution.source_references == ("line/1", "line/2", "link/1")


def test_problem_solution_archive_reload_is_deterministic() -> None:
    original = ProblemSolution(
        steps=(ProblemStep("s1", 0, "prompt", source_references=("line/1",)),),
        source_references=("line/1",),
    )
    reloaded = ProblemSolution.from_dict(original.to_dict())

    assert reloaded.to_dict() == original.to_dict()
    assert reloaded.to_json() == original.to_json()
