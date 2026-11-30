"""R4 production-path integration checks for domain metadata."""

from __future__ import annotations

from learning_platform.pipeline.document.emit import (
    _attach_problem_solution_metadata,
    _math_reconstruction_result,
    emit_nodes,
)
from learning_platform.pipeline.document.models import (
    Block,
    BlockKind,
    Column,
    Line,
    PageLayout,
    Span,
)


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


def test_public_emit_path_attaches_chemistry_metadata() -> None:
    line = _line("2H2 + O2 → 2H2O")
    line.is_display_math = True
    layout = PageLayout(
        page_no=1,
        width=200.0,
        height=100.0,
        columns=[Column(blocks=[Block(
            kind=BlockKind.EQUATION_SET,
            bbox=(0.0, 0.0, 200.0, 100.0),
            lines=[line],
        )])],
    )

    nodes = emit_nodes(layout)

    equations = [node for node in nodes
                 if node.get("content", {}).get("type") == "equation"]
    assert equations
    profile = equations[0]["metadata"]["math_reconstruction"]["chemistry_profile"]
    assert profile["kind"] == "reaction"


def test_ordinary_equation_does_not_create_problem_graph() -> None:
    nodes = [{
        "id": "equation-1",
        "content": {"type": "equation", "latex": "x = 1"},
        "metadata": {"source_references": ["line/1"]},
    }]

    _attach_problem_solution_metadata(nodes)

    assert "problem_solution" not in nodes[0]["metadata"]


def test_worked_example_gets_observed_problem_graph() -> None:
    nodes = [{
        "id": "equation-1",
        "content": {"type": "paragraph", "text": "Example: find the result."},
        "metadata": {"source_references": ["line/1"], "block_group": "example-1"},
    }, {
        "id": "equation-2",
        "content": {"type": "equation", "latex": "x = 1"},
        "metadata": {"source_references": ["line/2"], "block_group": "example-1"},
    }]

    _attach_problem_solution_metadata(nodes)

    graph = nodes[0]["metadata"]["problem_solution"]
    assert graph["status"] == "observed"
    assert graph["steps"][1]["equation_references"] == ["equation-2"]
    assert graph["steps"][0]["source_references"] == ["line/1"]
    assert graph["relationships"] == []
