"""M1 domain-neutral equation contract tests."""

from __future__ import annotations

from types import SimpleNamespace

from learning_platform.models.book import EquationItem
from learning_platform.models.document import Equation
from learning_platform.pipeline.document.markers import is_display_math_line
from learning_platform.pipeline.document.math_helper import (
    MathToken,
    match_symbol_sequence,
    symbol_registry,
    symbols_by_category,
    tokenize,
)
from learning_platform.pipeline.document.math_reconstruction import (
    MathReconstructionResult,
    MathReconstructionStatus,
    reconstruct_equation,
)


def test_symbol_registry_is_shared_by_category_and_defensively_copied() -> None:
    registry = symbol_registry()
    relations = symbols_by_category("relation")

    assert "=" in registry
    assert "=" in relations
    registry.pop("=")
    assert "=" in symbol_registry()
    assert match_symbol_sequence("x\u0304", 1)[0] == "\u0304"
    assert match_symbol_sequence("x->y", 1)[0] == "->"


def test_reconstruction_result_serializes_versioned_expression_metadata() -> None:
    result = reconstruct_equation((
        MathToken(text="x", bbox=(0.0, 0.0, 8.0, 10.0), source_references=("span/x",)),
        MathToken(text="=", bbox=(9.0, 0.0, 15.0, 10.0), source_references=("span/eq",)),
        MathToken(text="1", bbox=(16.0, 0.0, 22.0, 10.0), source_references=("span/one",)),
    ))

    payload = result.to_dict()
    assert result.status == MathReconstructionStatus.RECONSTRUCTED.value
    assert payload["expression_schema_version"] == "1"
    assert payload["domain_classification"] == "unknown_scientific_expression"
    assert payload["rendering_status"] == "rendered"
    assert payload["renderer_version"] == "math-helper-v1"
    assert payload["source_references"] == ["span/x", "span/eq", "span/one"]
    assert result.to_json() == result.to_json()
    dispositions = result.token_dispositions
    assert len(dispositions) == len(result.tokens) == 3
    assert {item["token_index"] for item in dispositions} == {0, 1, 2}
    assert all(item["disposition"] in {"represented", "excluded", "unresolved"}
               for item in dispositions)


def test_unresolved_reconstruction_never_reports_rendered_success() -> None:
    result = reconstruct_equation(
        (MathToken(text="∬", bbox=(0.0, 0.0, 8.0, 10.0)),),
    )

    assert result.status == MathReconstructionStatus.UNSUPPORTED.value
    assert result.rendering_status == "unavailable"
    assert result.latex == ""


def test_unknown_symbol_is_preserved_as_explicit_unsupported_evidence() -> None:
    result = reconstruct_equation((
        MathToken(text="x", bbox=(0.0, 0.0, 8.0, 10.0)),
        MathToken(text="⧖", bbox=(9.0, 0.0, 15.0, 10.0)),
    ), fallback_text="x⧖")

    assert result.status == MathReconstructionStatus.UNSUPPORTED.value
    assert result.rendering_status == "unavailable"
    assert "⧖" in result.unsupported_constructs
    assert "unknown-symbol" in result.diagnostics
    assert result.fallback_text == "x⧖"


def test_non_success_rendering_status_cannot_claim_rendered_output() -> None:
    try:
        MathReconstructionResult(
            status=MathReconstructionStatus.UNRESOLVED.value,
            rendering_status="rendered",
        )
        raise AssertionError("non-success result unexpectedly accepted rendered status")
    except ValueError:
        pass


def test_tokenizer_uses_registered_multicodepoint_boundary() -> None:
    tokens = tokenize([{
        "text": "x->y",
        "bbox": (0.0, 0.0, 30.0, 10.0),
        "size": 10.0,
    }])

    assert [token.text for token in tokens] == ["x", "->", "y"]


def test_marker_admission_uses_registered_multicodepoint_relation() -> None:
    spans = [SimpleNamespace(text="x->y", font="", size=10.0, baseline_shift=0.0,
                             script_role="none")]

    assert is_display_math_line(spans) is True


def test_expression_evidence_survives_layout_serialization_round_trip() -> None:
    from learning_platform.pipeline.document.models import Line

    result = reconstruct_equation((
        MathToken(text="x", bbox=(0.0, 0.0, 8.0, 10.0)),
        MathToken(text="=", bbox=(9.0, 0.0, 15.0, 10.0)),
        MathToken(text="1", bbox=(16.0, 0.0, 22.0, 10.0)),
    ))
    line = Line(math_reconstruction=result.to_dict())
    reloaded = Line.model_validate(line.model_dump(mode="json"))

    assert reloaded.math_reconstruction == line.math_reconstruction
    assert reloaded.math_reconstruction["expression_schema_version"] == "1"
    assert reloaded.math_reconstruction["rendering_status"] == "rendered"


def test_existing_equation_and_book_consumers_remain_compatible() -> None:
    equation = Equation(
        latex=r"x = 1",
        mathml="",
        label="eq. 1",
        is_block=True,
        metadata={"math_reconstruction": {"status": "reconstructed"}},
    )
    item = EquationItem.model_validate({
        "type": "equation",
        "latex": equation.latex,
        "label": equation.label,
        "metadata": equation.metadata,
    })

    assert item.latex == r"x = 1"
    assert item.label == "eq. 1"
    assert item.metadata["math_reconstruction"]["status"] == "reconstructed"
