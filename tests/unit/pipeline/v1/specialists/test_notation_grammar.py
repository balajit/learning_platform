from __future__ import annotations

from types import SimpleNamespace

from learning_platform.pipeline.v1.specialists.notation_grammar import (
    GRAMMAR_VERSION,
    parse_alternative_dict,
    parse_notation_tokens,
)


def _tokens(*items: tuple[str, str, str]) -> tuple[SimpleNamespace, ...]:
    """Build source-addressed token stand-ins: (id, text, lexical kind)."""
    return tuple(
        SimpleNamespace(
            token_id=token_id,
            text=text,
            alternatives=(SimpleNamespace(kind=kind),),
            source_order_start=(0, 0, index),
        )
        for index, (token_id, text, kind) in enumerate(items)
    )


def _identifier(token_id: str, text: str) -> tuple[str, str, str]:
    return token_id, text, "identifier_candidate"


def _number(token_id: str, text: str) -> tuple[str, str, str]:
    return token_id, text, "number_candidate"


def _operator(token_id: str, text: str) -> tuple[str, str, str]:
    return token_id, text, "operator_candidate"


def _delimiter(token_id: str, text: str) -> tuple[str, str, str]:
    return token_id, text, "delimiter_candidate"


def test_compositional_grammar_recognizes_relation_with_nested_arithmetic() -> None:
    tokens = _tokens(
        _identifier("x", "x"),
        _operator("eq", "="),
        _identifier("y", "y"),
        _operator("plus", "+"),
        _number("two", "2"),
    )
    result = parse_notation_tokens(tokens)

    assert result.alternatives
    assert not result.unconsumed_token_ids
    assert any(
        "sd05.relation.binary.v1" in item.production_ids
        and "sd05.expression.additive.v1" in item.production_ids
        for item in result.alternatives
    )
    assert all(set(item.token_ids) == {"x", "eq", "y", "plus", "two"} for item in result.alternatives)


def test_compositional_grammar_handles_nested_groups_and_power_precedence() -> None:
    tokens = _tokens(
        _delimiter("open", "("),
        _identifier("a", "a"),
        _operator("plus", "+"),
        _identifier("b", "b"),
        _delimiter("close", ")"),
        _operator("times", "*"),
        _delimiter("open2", "("),
        _identifier("c", "c"),
        _operator("minus", "-"),
        _identifier("d", "d"),
        _delimiter("close2", ")"),
    )
    result = parse_notation_tokens(tokens)

    assert result.alternatives
    assert not result.unconsumed_token_ids
    assert any("sd05.expression.grouped.v1" in item.production_ids for item in result.alternatives)


def test_function_application_and_unary_power_are_compositional() -> None:
    function_tokens = _tokens(
        _identifier("sin", "sin"),
        _delimiter("open", "("),
        _identifier("x", "x"),
        _operator("power", "^"),
        _number("two", "2"),
        _delimiter("close", ")"),
    )
    function_result = parse_notation_tokens(function_tokens)
    assert function_result.alternatives
    assert any("sd05.function.application.v1" in item.production_ids for item in function_result.alternatives)
    assert any("sd05.expression.power.v1" in item.production_ids for item in function_result.alternatives)

    unary_tokens = _tokens(
        _operator("minus", "-"),
        _identifier("x", "x"),
        _operator("power", "^"),
        _number("two", "2"),
    )
    unary_result = parse_notation_tokens(unary_tokens)
    assert unary_result.alternatives
    root = unary_result.alternatives[0].root
    assert root.kind == "unary_expression"
    assert root.children[0].kind == "binary_expression"
    assert root.children[0].production_id == "sd05.expression.power.v1"


def test_implicit_multiplication_division_conventions_retain_both_parses() -> None:
    tokens = _tokens(
        _identifier("a", "a"),
        _operator("slash", "/"),
        _identifier("b", "b"),
        _identifier("c", "c"),
    )
    result = parse_notation_tokens(tokens)

    assert len(result.alternatives) == 2
    assert {item.profile_id for item in result.alternatives} == {
        "standard", "implicit_product_tighter_than_division",
    }
    assert all("sd05.expression.multiplicative.v1" in item.production_ids for item in result.alternatives)
    assert all(not item.token_ids == () for item in result.alternatives)


def test_chemical_symbol_segmentation_is_case_sensitive_and_ambiguous() -> None:
    tokens = _tokens(_identifier("nacl", "NaCl"))
    result = parse_notation_tokens(tokens)

    assert len(result.alternatives) == 2
    assert any(
        "sd05.chemistry.element_sequence.v1" in item.production_ids
        for item in result.alternatives
    )
    assert any(
        "sd05.primary.identifier.v1" in item.production_ids
        for item in result.alternatives
    )
    assert not result.unconsumed_token_ids
    assert all(item.family_labels for item in result.alternatives)


def test_element_symbol_word_collision_is_not_forced_to_chemistry() -> None:
    result = parse_notation_tokens(_tokens(_identifier("in", "In")))
    assert len(result.alternatives) == 2
    assert {item.family_labels for item in result.alternatives} == {
        ("algebra",), ("chemical_formula",),
    }


def test_function_name_and_identifier_call_ambiguity_is_preserved() -> None:
    tokens = _tokens(
        _identifier("f", "f"), _delimiter("open", "("),
        _identifier("x", "x"), _delimiter("close", ")"),
    )
    result = parse_notation_tokens(tokens)
    assert any("sd05.function.application.ambiguous.v1" in item.production_ids for item in result.alternatives)
    assert any("sd05.expression.juxtaposition.v1" in item.production_ids for item in result.alternatives)


def test_comma_group_is_candidate_only_until_sd07_array_membership() -> None:
    tokens = _tokens(
        _delimiter("open", "("), _identifier("x", "x"),
        ("comma", ",", "punctuation_candidate"), _identifier("y", "y"),
        _delimiter("close", ")"),
    )
    result = parse_notation_tokens(tokens)
    assert result.alternatives
    assert any("sd05.array.separated_entries.v1" in item.production_ids for item in result.alternatives)
    assert any(
        "sd07.array_membership" in str(parse_alternative_dict(item))
        for item in result.alternatives
    )


def test_unit_vocabulary_remains_an_alternative_not_a_forced_identity() -> None:
    tokens = _tokens(
        _number("twelve", "12"),
        ("meter", "m", "unit_candidate"),
        _operator("slash", "/"),
        ("second", "s", "unit_candidate"),
    )
    result = parse_notation_tokens(tokens)

    assert result.alternatives
    assert any("sd05.quantity.numeric_unit.v1" in item.production_ids for item in result.alternatives)
    assert any("sd05.expression.juxtaposition.v1" in item.production_ids for item in result.alternatives)


def test_malformed_grouping_does_not_become_a_complete_parse() -> None:
    tokens = _tokens(
        _delimiter("open", "("),
        _identifier("x", "x"),
        _operator("plus", "+"),
        _number("one", "1"),
    )
    result = parse_notation_tokens(tokens)

    assert not result.alternatives
    assert set(result.unconsumed_token_ids) == {"open", "x", "plus", "one"}


def test_resource_limit_is_explicit_and_preserves_unconsumed_tokens() -> None:
    tokens = _tokens(
        _identifier("x", "x"),
        _operator("plus", "+"),
        _number("one", "1"),
    )
    result = parse_notation_tokens(tokens, max_production_steps=1)

    assert result.limit_exceeded
    assert not result.alternatives
    assert result.unconsumed_token_ids
    assert result.steps >= 1


def test_parse_alternative_serialization_records_grammar_versions_and_provenance() -> None:
    tokens = _tokens(
        _identifier("x", "x"),
        _operator("eq", "="),
        _number("one", "1"),
    )
    result = parse_notation_tokens(tokens)
    assert result.alternatives

    serialized = parse_alternative_dict(result.alternatives[0])
    assert serialized["grammar_version"] == GRAMMAR_VERSION
    assert set(serialized["token_ids"]) == {"x", "eq", "one"}
    assert serialized["root"]["token_ids"]
