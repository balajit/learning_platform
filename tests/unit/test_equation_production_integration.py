"""R4 production-path integration checks for domain metadata."""

from __future__ import annotations

from learning_platform.pipeline.document.emit import (
    _attach_problem_solution_metadata,
    _math_reconstruction_result,
)
from learning_platform.pipeline.document.models import Line, Span


def _line(text: str) -> Line:
    return Line(
        spans=[Span(text=text, bbox=(0.0, 0.0, 180.0, 12.0), size=12.0)],
        bbox=(0.0, 0.0, 180.0, 12.0),
        is_display_math=True,
    )


def test_native_reconstruction_path_attaches_chemistry_profile() -> None:
    result = _math_reconstruction_result(_line("2H2 + O2 → 2H2O"))

    assert result is not None
    assert result.domain_classification == "chemistry_reaction"
    assert result.chemistry_profile["kind"] == "reaction"
    assert result.chemistry_profile["reaction"]["status"] == "parsed"
    assert result.chemistry_profile["validation"]["status"] == "valid"


def test_canonical_emit_metadata_contains_observed_problem_graph() -> None:
    nodes = [{
        "id": "equation-1",
        "content": {"type": "equation", "latex": "x = 1"},
        "metadata": {"source_references": ["line/1"]},
    }]

    _attach_problem_solution_metadata(nodes)

    graph = nodes[0]["metadata"]["problem_solution"]
    assert graph["status"] == "observed"
    assert graph["steps"][0]["equation_references"] == ["equation-1"]
    assert graph["steps"][0]["source_references"] == ["line/1"]
    assert graph["relationships"] == []
