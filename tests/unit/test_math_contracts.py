"""M1 domain-neutral equation contract tests."""

from __future__ import annotations

from types import SimpleNamespace

from learning_platform.models.book import BookContentBlock
from learning_platform.models.document import Equation
from learning_platform.pipeline.document.markers import is_display_math_line
import learning_platform.pipeline.document.math_reconstruction as math_reconstruction_module
from learning_platform.pipeline.document.math_helper import (
    MathNode,
    MathToken,
    match_symbol_sequence,
    symbol_registry,
    symbols_by_category,
    tokenize,
)
from learning_platform.pipeline.document.math_reconstruction import (
    MathReconstructionResult,
    MathReconstructionStatus,
    MathResourceLimits,
    project_mathml,
    reconstruct_equation,
    validate_latex_projection,
)


def test_symbol_registry_is_shared_by_category_and_defensively_copied() -> None:
    registry = symbol_registry()
    relations = symbols_by_category("relation")

    assert "=" in registry
    assert "=" in relations
    registry.pop("=")
    assert "=" in symbol_registry()
    assert symbol_registry()["Δ"].category == "greek"
    assert symbol_registry()["m"].category == "unit"
    assert match_symbol_sequence("x\u0304", 1)[0] == "\u0304"
    assert match_symbol_sequence("x->y", 1)[0] == "->"


def test_reconstruction_result_serializes_versioned_expression_metadata() -> None:
    result = reconstruct_equation(
        (
            MathToken(text="x", bbox=(0.0, 0.0, 8.0, 10.0), source_references=("span/x",)),
            MathToken(text="=", bbox=(9.0, 0.0, 15.0, 10.0), source_references=("span/eq",)),
            MathToken(text="1", bbox=(16.0, 0.0, 22.0, 10.0), source_references=("span/one",)),
        )
    )

    payload = result.to_dict()
    assert result.status == MathReconstructionStatus.RECONSTRUCTED.value
    assert payload["expression_schema_version"] == "1"
    assert payload["domain_classification"] == "unknown_scientific_expression"
    assert payload["rendering_status"] == "rendered"
    assert payload["renderer_version"] == "math-helper-v1"
    assert payload["source_references"] == ["span/x", "span/eq", "span/one"]
    assert result.to_json() == result.to_json()
    assert result.renderer_validation["status"] == "valid"
    assert result.mathml_projection.startswith("<mrow>")
    dispositions = result.token_dispositions
    assert len(dispositions) == len(result.tokens) == 3
    assert {item["token_index"] for item in dispositions} == {0, 1, 2}
    assert all(
        item["disposition"] in {"represented", "excluded", "unresolved"} for item in dispositions
    )


def test_unresolved_reconstruction_never_reports_rendered_success() -> None:
    result = reconstruct_equation(
        (MathToken(text="∬", bbox=(0.0, 0.0, 8.0, 10.0)),),
    )

    assert result.status == MathReconstructionStatus.UNSUPPORTED.value
    assert result.rendering_status == "unavailable"
    assert result.latex == ""


def test_unknown_symbol_is_preserved_as_explicit_unsupported_evidence() -> None:
    result = reconstruct_equation(
        (
            MathToken(text="x", bbox=(0.0, 0.0, 8.0, 10.0)),
            MathToken(text="⧖", bbox=(9.0, 0.0, 15.0, 10.0)),
        ),
        fallback_text="x⧖",
    )

    assert result.status == MathReconstructionStatus.UNSUPPORTED.value
    assert result.rendering_status == "unavailable"
    assert "⧖" in result.unsupported_constructs
    assert "unknown-symbol" in result.diagnostics
    assert result.fallback_text == "x⧖"


def test_reconstruction_and_rendering_statuses_are_independent() -> None:
    result = MathReconstructionResult(
        status=MathReconstructionStatus.UNRESOLVED.value,
        rendering_status="rendered",
        latex="x = 1",
    )

    assert result.status == MathReconstructionStatus.UNRESOLVED.value
    assert result.rendering_status == "rendered"


def test_tokenizer_uses_registered_multicodepoint_boundary() -> None:
    tokens = tokenize(
        [
            {
                "text": "x->y",
                "bbox": (0.0, 0.0, 30.0, 10.0),
                "size": 10.0,
            }
        ]
    )

    assert [token.text for token in tokens] == ["x", "->", "y"]


def test_marker_admission_uses_registered_multicodepoint_relation() -> None:
    spans = [
        SimpleNamespace(text="x->y", font="", size=10.0, baseline_shift=0.0, script_role="none")
    ]

    assert is_display_math_line(spans) is True


def test_expression_evidence_survives_layout_serialization_round_trip() -> None:
    from learning_platform.pipeline.document.models import Line

    result = reconstruct_equation(
        (
            MathToken(text="x", bbox=(0.0, 0.0, 8.0, 10.0)),
            MathToken(text="=", bbox=(9.0, 0.0, 15.0, 10.0)),
            MathToken(text="1", bbox=(16.0, 0.0, 22.0, 10.0)),
        )
    )
    line = Line(math_reconstruction=result.to_dict())
    reloaded = Line.model_validate(line.model_dump(mode="json"))

    assert reloaded.math_reconstruction == line.math_reconstruction
    assert reloaded.math_reconstruction["expression_schema_version"] == "1"
    assert reloaded.math_reconstruction["rendering_status"] == "rendered"


def test_equation_payload_remains_typed_in_semantic_book_content() -> None:
    from uuid import uuid4

    equation = Equation(
        latex=r"x = 1",
        mathml="",
        label="eq. 1",
        is_block=True,
        metadata={"math_reconstruction": {"status": "reconstructed"}},
    )
    block = BookContentBlock(
        stable_key="equation/1",
        payload=equation,
        source_node_ids=[uuid4()],
    )

    assert isinstance(block.payload, Equation)
    assert block.payload.latex == r"x = 1"
    assert block.payload.label == "eq. 1"
    assert block.payload.metadata["math_reconstruction"]["status"] == "reconstructed"


def test_physics_profile_is_additive_and_source_evidence_driven() -> None:
    tokens = (
        MathToken(text="5", bbox=(0.0, 0.0, 5.0, 10.0)),
        MathToken(text="m", bbox=(6.0, 0.0, 12.0, 10.0)),
        MathToken(text="±", bbox=(13.0, 0.0, 18.0, 10.0)),
        MathToken(text="0.1", bbox=(19.0, 0.0, 29.0, 10.0)),
    )
    result = reconstruct_equation(tokens)
    profile = result.physics_profile

    assert profile["unit_bearing"] is True
    assert profile["uncertainty"] is True
    assert "observed-unit-token" in profile["evidence"]
    assert result.domain_classification == "unknown_scientific_expression"


def test_math_resource_limits_fail_closed_without_changing_source_text() -> None:
    result = reconstruct_equation(
        (
            MathToken(text="x", bbox=(0.0, 0.0, 8.0, 10.0)),
            MathToken(text="=", bbox=(9.0, 0.0, 15.0, 10.0)),
            MathToken(text="1", bbox=(16.0, 0.0, 22.0, 10.0)),
        ),
        fallback_text="x = 1",
        resource_limits=MathResourceLimits(max_tokens=2),
    )

    assert result.status == MathReconstructionStatus.PRESERVED_UNRESOLVED.value
    assert result.rendering_status == "unavailable"
    assert result.node is None
    assert result.fallback_text == "x = 1"
    assert result.renderer_validation["status"] == "unavailable"
    assert result.rendering_status == "unavailable"
    assert "math_token_limit_exceeded" in result.diagnostics


def test_math_render_input_limit_rejects_projection_without_downgrading_reconstruction() -> None:
    result = reconstruct_equation(
        (
            MathToken(text="x", bbox=(0.0, 0.0, 8.0, 10.0)),
            MathToken(text="=", bbox=(9.0, 0.0, 15.0, 10.0)),
            MathToken(text="1", bbox=(16.0, 0.0, 22.0, 10.0)),
        ),
        resource_limits=MathResourceLimits(max_render_input=1),
    )

    assert result.status == MathReconstructionStatus.RECONSTRUCTED.value
    assert result.node is not None
    assert result.rendering_status == "invalid_output"
    assert "math_render_input_limit_exceeded" in result.diagnostics
    assert result.latex == ""
    assert result.mathml_projection is not None
    assert result.renderer_validation["status"] == "valid"


def test_invalid_latex_projection_does_not_downgrade_reconstruction(monkeypatch) -> None:
    monkeypatch.setattr(
        math_reconstruction_module,
        "validate_latex_projection",
        lambda _value: {"status": "invalid", "diagnostics": ["invalid-test-projection"]},
    )

    result = reconstruct_equation(
        (
            MathToken(text="x", bbox=(0.0, 0.0, 8.0, 10.0)),
            MathToken(text="=", bbox=(9.0, 0.0, 15.0, 10.0)),
            MathToken(text="1", bbox=(16.0, 0.0, 22.0, 10.0)),
        )
    )

    assert result.status == MathReconstructionStatus.RECONSTRUCTED.value
    assert result.node is not None
    assert result.latex == ""
    assert result.rendering_status == "invalid_output"
    assert result.renderer_validation == {
        "status": "invalid",
        "diagnostics": ["invalid-test-projection"],
    }
    assert result.mathml_projection is not None
    assert result.mathml_validation["status"] == "valid"
    assert "invalid-test-projection" in result.diagnostics


def test_renderer_allowlist_and_mathml_projection_fail_closed() -> None:
    assert validate_latex_projection(r"\input{secrets}")["status"] == "invalid"
    assert validate_latex_projection(r"x = \frac{1}{2}")["status"] == "valid"
    assert (
        project_mathml(
            MathNode(kind="frac", kids=[MathNode(kind="unknown"), MathNode(kind="atom", text="2")])
        )
        is None
    )


def test_latex_environment_syntax_is_validated_before_pairing() -> None:
    malformed = {
        r"\begin matrix": "malformed-environment:begin",
        r"\begin{matrix": "malformed-environment:begin",
        r"\end matrix": "malformed-environment:end",
        r"\begin{}": "malformed-environment-name",
        r"\begin{matrix}{extra}": "malformed-environment-extra-argument",
    }
    for source, diagnostic in malformed.items():
        result = validate_latex_projection(source)
        assert result["status"] == "invalid", source
        assert diagnostic in result["diagnostics"]


def test_latex_environment_pairing_and_nesting_are_ordered() -> None:
    assert (
        validate_latex_projection(r"\begin{aligned}\begin{matrix}x\end{matrix}\end{aligned}")[
            "status"
        ]
        == "valid"
    )
    for source in (
        r"\begin{matrix}x",
        r"\end{matrix}x",
        r"\begin{aligned}x\end{matrix}",
        r"\begin{aligned}\begin{matrix}x\end{aligned}\end{matrix}",
    ):
        result = validate_latex_projection(source)
        assert result["status"] == "invalid", source


def test_math_node_and_nesting_limits_are_reported_separately() -> None:
    result = reconstruct_equation(
        (
            MathToken(text="x", bbox=(0.0, 0.0, 8.0, 10.0)),
            MathToken(text="=", bbox=(9.0, 0.0, 15.0, 10.0)),
            MathToken(text="1", bbox=(16.0, 0.0, 22.0, 10.0)),
        ),
        resource_limits=MathResourceLimits(max_nodes=1, max_nesting=1),
    )

    assert result.status == MathReconstructionStatus.PRESERVED_UNRESOLVED.value
    assert "math_node_limit_exceeded" in result.diagnostics
    assert "math_nesting_limit_exceeded" in result.diagnostics
