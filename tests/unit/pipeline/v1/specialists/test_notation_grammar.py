from __future__ import annotations

from types import SimpleNamespace

import pytest

from learning_platform.pipeline.v1.specialists.notation_candidates import _lexical_alternatives
from learning_platform.pipeline.v1.specialists.notation_grammar import (
    GRAMMAR_VERSION,
    SD05_PRODUCTION_ADMISSION,
    SD05_RHS_ROLE_MAPS,
    GrammarAdmissionConfigurationError,
    packed_parse_node_dict,
    parse_alternative_dict,
)
from learning_platform.pipeline.v1.specialists.notation_grammar import (
    parse_notation_tokens as _parse_notation_tokens,
)


def parse_notation_tokens(source_tokens, **kwargs):
    kwargs.setdefault("admission_context", "document_root")
    return _parse_notation_tokens(source_tokens, **kwargs)


def _walk_for_test(node):
    yield node
    for child in node.children:
        yield from _walk_for_test(child)


def _walk_rhs_for_test(node):
    yield node
    children = node.rhs_children if node.rhs_children else node.children
    for child in children:
        yield from _walk_rhs_for_test(child)


def _tokens(*items: tuple[str, str, str]) -> tuple[SimpleNamespace, ...]:
    """Build source-addressed token stand-ins: (id, text, lexical kind)."""
    tokens: list[SimpleNamespace] = []
    pending_space = False
    for index, (token_id, text, kind) in enumerate(items):
        if kind == "whitespace" or text.isspace():
            pending_space = True
        else:
            token_kinds = (
                (kind, "identifier_candidate")
                if kind in {
                    "unit_candidate", "differential_candidate",
                    "chemical_element_candidate", "chemical_symbol_sequence_candidate",
                }
                else (kind,)
            )
            tokens.append(SimpleNamespace(
                token_id=token_id,
                text=text,
                alternatives=tuple(SimpleNamespace(kind=item) for item in token_kinds),
                source_order_start=(0, 0, index),
                source_observation_ids=(f"{index + 1:064x}",),
                script_vertical_role=None,
                script_position_evidence_ids=(),
                script_position_measurement_status="unavailable",
                gap_before=pending_space,
            ))
            pending_space = False
            continue
        tokens.append(SimpleNamespace(
            token_id=token_id,
            text=text,
            alternatives=(SimpleNamespace(kind="whitespace"),),
            source_order_start=(0, 0, index),
            source_observation_ids=(f"{index + 1:064x}",),
            script_vertical_role=None,
            script_position_evidence_ids=(),
            script_position_measurement_status="unavailable",
            gap_before=False,
        ))
    return tuple(tokens)


def _identifier(token_id: str, text: str) -> tuple[str, str, str]:
    return token_id, text, "identifier_candidate"


def _number(token_id: str, text: str) -> tuple[str, str, str]:
    return token_id, text, "number_candidate"


def _operator(token_id: str, text: str) -> tuple[str, str, str]:
    return token_id, text, "operator_candidate"


def _delimiter(token_id: str, text: str) -> tuple[str, str, str]:
    return token_id, text, "delimiter_candidate"


def _materialization_summary(result: object) -> str:
    materialization = result.materialization_diagnostics
    truncated = tuple(
        (
            item.production_id,
            item.derivation_combinations_examined,
            item.ast_alternatives_emitted,
            item.alternatives_truncated,
        )
        for item in materialization.production_work
        if item.alternatives_truncated
    )
    return repr((
        result.limit_events,
        (
            materialization.packed_nodes_expanded,
            materialization.derivation_combinations_examined,
            materialization.ast_alternatives_emitted,
            materialization.alternatives_truncated,
        ),
        truncated,
    ))


def test_bounded_lexical_vocabulary_retains_unit_differential_and_element_alternatives() -> None:
    unit_kinds = {item.kind for item in _lexical_alternatives("kg")}
    assert {"unit_candidate", "identifier_candidate", "prose_candidate"}.issubset(unit_kinds)

    differential_kinds = {item.kind for item in _lexical_alternatives("dt")}
    assert {"differential_candidate", "identifier_candidate", "prose_candidate"}.issubset(differential_kinds)

    element_kinds = {item.kind for item in _lexical_alternatives("In")}
    assert {"chemical_element_candidate", "identifier_candidate", "prose_candidate"}.issubset(element_kinds)
    lowercase_kinds = {item.kind for item in _lexical_alternatives("in")}
    assert "chemical_element_candidate" not in lowercase_kinds



def _forest_productions(result: object) -> tuple[tuple[str, tuple[str, ...], tuple[str, ...]], ...]:
    return tuple(
        (node.kind, node.token_ids, tuple(
            alternative.production_id for alternative in node.alternatives
        ))
        for node in result.forest_nodes
        if node.alternatives
    )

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
    # A single '=' is an equality terminal, not a second generic relation
    # interpretation. The grammar must not emit both complete Content paths.
    assert all(
        "sd05.content.relation.v1" not in item.production_ids
        and "sd05.relation.binary.v1" not in item.production_ids
        for item in result.alternatives
    )
    assert any(
        "sd05.equation.equality.v1" in item.production_ids
        and any("sd05.expression.additive" in production for production in item.production_ids)
        for item in result.alternatives
    ), repr(_forest_productions(result))
    expected = {"x", "eq", "y", "plus", "two"}
    assert any(set(item.token_ids) == expected for item in result.alternatives)
    assert all(set(item.token_ids).issubset(expected) for item in result.alternatives)


def test_single_atom_operand_parsing_requires_an_exact_parent_rhs_request() -> None:
    identifier_tokens = _tokens(_identifier("operand", "x"))
    assert not parse_notation_tokens(identifier_tokens).alternatives

    number_result = parse_notation_tokens(
        _tokens(_number("numerator", "3")),
        admission_context="operand_component",
        parse_component_role="numeric_value",
        structure_component_role="numeric_value",
        parent_hypothesis_id="f" * 64,
        parent_production_id="sd05.function.power_application.v1",
        parent_rhs_index=2,
    )
    assert number_result.alternatives
    assert any(
        "sd05.primary.number.v1" in item.production_ids
        for item in number_result.alternatives
    )

    identifier_result = parse_notation_tokens(
        identifier_tokens,
        admission_context="operand_component",
        parse_component_role="identifier",
        structure_component_role="identifier",
        parent_hypothesis_id="e" * 64,
        parent_production_id="sd05.function.power_application.v1",
        parent_rhs_index=0,
    )
    assert identifier_result.alternatives
    assert any(
        "sd05.lexical.identifier_alternative.v1" in item.production_ids
        for item in identifier_result.alternatives
    )


def test_operand_request_cannot_claim_a_different_parent_rhs_role() -> None:
    with pytest.raises(GrammarAdmissionConfigurationError, match="does not authorize"):
        parse_notation_tokens(
            _tokens(_number("operand", "3")),
            admission_context="operand_component",
            parse_component_role="numeric_value",
            structure_component_role="numeric_value",
            parent_hypothesis_id="d" * 64,
            parent_production_id="sd05.function.power_application.v1",
            parent_rhs_index=1,
        )


def test_public_parser_requires_an_explicit_admission_context() -> None:
    with pytest.raises(TypeError, match="admission_context"):
        _parse_notation_tokens(_tokens(_number("operand", "3")))


def test_missing_identifier_source_evidence_remains_unknown() -> None:
    token = SimpleNamespace(
        token_id="x",
        text="x",
        alternatives=(SimpleNamespace(kind="identifier_candidate"),),
        source_order_start=(0, 0, 0),
        source_observation_ids=(),
        script_vertical_role=None,
        script_position_evidence_ids=(),
        script_position_measurement_status="unavailable",
    )
    result = parse_notation_tokens((token,))

    unresolved = [
        alternative for alternative in result.alternatives
        if alternative.admission_disposition == "unresolved"
    ]
    assert unresolved
    assert any(
        evaluation.status == "unknown"
        and evaluation.reason_codes == ("source_observation_unavailable",)
        for alternative in unresolved
        for evaluation in alternative.prerequisite_evaluations
    )


def test_rhs_role_registry_partitions_every_active_production_position() -> None:
    assert set(SD05_RHS_ROLE_MAPS) == set(SD05_PRODUCTION_ADMISSION)
    for production_id, admission in SD05_PRODUCTION_ADMISSION.items():
        assert tuple(
            item.rhs_index for item in admission.rhs_role_map.positions
        ) == tuple(range(len(admission.manifest_entry.rhs))), production_id


def test_function_argument_list_comma_has_exact_argument_separator_role() -> None:
    pair = SD05_RHS_ROLE_MAPS["sd05.function.argument_list.pair.v1"].positions
    nary = SD05_RHS_ROLE_MAPS["sd05.function.argument_list.nary.v1"].positions

    assert [
        (item.rhs_index, item.role, item.position_kind, item.ordinal)
        for item in pair
    ] == [
        (0, "function_argument", "child", 0),
        (1, "argument_separator", "marker", None),
        (2, "function_argument", "child", 1),
    ]
    assert [
        (item.rhs_index, item.role, item.position_kind, item.ordinal,
         item.ordinal_mode)
        for item in nary
    ] == [
        (0, "function_argument_list", "child", 0, "fixed"),
        (1, "argument_separator", "marker", None, "fixed"),
        (2, "function_argument", "child", None, "append"),
    ]
    assert all(
        SD05_PRODUCTION_ADMISSION[production_id].manifest_entry.rhs[
            marker.rhs_index
        ] == "@comma"
        for production_id, marker in (
            ("sd05.function.argument_list.pair.v1", pair[1]),
            ("sd05.function.argument_list.nary.v1", nary[1]),
        )
    )


def test_prime_postfix_preserves_exact_source_multiplicity_without_derivative_claims() -> None:
    result = parse_notation_tokens(_tokens(
        _identifier("base", "f"),
        ("prime-one", "′", "prime_candidate"),
        ("prime-two", "′", "prime_candidate"),
    ))

    assert result.alternatives
    full_span = [
        item for item in result.alternatives
        if item.root_node_id == result.root_node_id
    ]
    assert full_span
    assert all(
        "notation.prime.postfix.v1" in item.production_ids
        for item in full_span
    )
    prime_markers = [
        node for alternative in full_span
        for node in _walk_rhs_for_test(alternative.root)
        if node.kind == "prime_marker"
    ]
    assert {token_id for node in prime_markers for token_id in node.token_ids} == {
        "prime-one", "prime-two",
    }
    assert [
        dict(node.attributes).get("prime_multiplicity")
        for node in prime_markers
    ].count("1") == 2
    assert not any("derivative" in production for item in result.alternatives for production in item.production_ids)


def test_double_prime_glyph_retains_two_prime_marks_on_one_source_token() -> None:
    result = parse_notation_tokens(_tokens(
        _identifier("base", "f"),
        ("double-prime", "″", "prime_candidate"),
    ))

    assert result.alternatives
    full_span = [
        item for item in result.alternatives
        if item.root_node_id == result.root_node_id
    ]
    marker = next(
        node for alternative in full_span
        for node in _walk_rhs_for_test(alternative.root)
        if node.kind == "prime_marker"
    )
    assert marker.token_ids == ("double-prime",)
    assert dict(marker.attributes)["prime_multiplicity"] == "2"


def test_primed_function_application_is_admitted_without_derivative_semantics() -> None:
    result = parse_notation_tokens(_tokens(
        _identifier("function", "f"),
        ("prime", "′", "prime_candidate"),
        _delimiter("open", "("),
        _identifier("argument", "x"),
        _delimiter("close", ")"),
    ))
    applications = [
        item for item in result.alternatives
        if item.root_node_id == result.root_node_id
        and "notation.function.application.prime.v1" in item.production_ids
    ]

    assert applications
    assert all(item.admission_disposition == "eligible" for item in applications)
    assert all("derivative" not in item.root.kind for item in applications)
    assert not any(
        "derivative" in production
        for item in applications for production in item.production_ids
    )


def test_ascii_apostrophe_is_not_lexically_promoted_without_math_context() -> None:
    kinds = {item.kind for item in _lexical_alternatives("'")}

    assert "punctuation_candidate" in kinds
    assert "prime_candidate" not in kinds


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


def test_documented_associativity_profiles_retain_competing_parses() -> None:
    relation = parse_notation_tokens(_tokens(
        _identifier("a", "a"), _operator("rel1", "<"),
        _identifier("b", "b"), _operator("rel2", "<"), _identifier("c", "c"),
    ))
    assert any(item.profile_id == "standard" for item in relation.alternatives), repr({
        "alternatives": [
            (item.profile_id, item.token_ids, item.production_ids)
            for item in relation.alternatives
        ],
        "forest": _forest_productions(relation),
    })
    assert any(item.profile_id == "relation_right_associative" for item in relation.alternatives)
    complete_relation_alternatives = [
        item for item in relation.alternatives
        if item.root_node_id == relation.root_node_id
        and "sd05.content.relation.v1" in item.production_ids
    ]
    assert len({
        str(parse_alternative_dict(item)["root"])
        for item in complete_relation_alternatives
    }) == 2

    division = parse_notation_tokens(_tokens(
        _identifier("a", "a"), _operator("slash1", "/"),
        _identifier("b", "b"), _operator("slash2", "/"), _identifier("c", "c"),
    ))
    assert any(item.profile_id == "standard" for item in division.alternatives)
    assert any(item.profile_id == "division_right_associative" for item in division.alternatives)

    unary = parse_notation_tokens(_tokens(
        _operator("minus", "-"), _identifier("x", "x"),
        _operator("power", "^"), _number("two", "2"),
    ))
    assert any(item.profile_id == "standard" for item in unary.alternatives)
    assert any(item.profile_id == "unary_tighter_than_power" for item in unary.alternatives)


def test_a_over_bc_preserves_identifier_and_single_letter_product_parses() -> None:
    result = parse_notation_tokens(_tokens(
        _identifier("a", "a"), _operator("slash", "/"), _identifier("bc", "bc"),
    ))
    assert any(item.profile_id == "standard" for item in result.alternatives)
    assert any(item.profile_id == "single_letter_product_after_division" for item in result.alternatives)
    assert any(
        "sd05.expression.multiplicative.division.single_letter_product.v1" in item.production_ids
        for item in result.alternatives
        if item.profile_id == "single_letter_product_after_division"
    )

    unseeded = parse_notation_tokens(_tokens(_identifier("xy", "xy")))
    assert not unseeded.alternatives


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
    assert any(
        item.root.kind == "unary_expression"
        and any(
            child.kind == "binary_expression"
            and child.production_id == "sd05.expression.power.v1"
            for child in item.root.children
        )
        for item in unary_result.alternatives
    )


def test_function_power_parentheses_preserve_function_and_product_parses() -> None:
    result = parse_notation_tokens(_tokens(
        _identifier("f", "f"), _operator("power", "^"),
        _number("two", "2"), _delimiter("open", "("),
        _identifier("x", "x"), _delimiter("close", ")"),
    ))
    assert any(item.profile_id == "standard" for item in result.alternatives)
    assert any(item.profile_id == "function_power_parenthesis" for item in result.alternatives), repr(
        (result.limit_exceeded, result.limit_events, [
            (item.profile_id, item.token_ids, item.production_ids)
            for item in result.alternatives
        ])
    )
    assert any(
        "sd05.function.power_application.v1" in item.production_ids
        for item in result.alternatives
        if item.profile_id == "function_power_parenthesis"
    )


def test_script_candidates_retain_neutral_sd06_evidence_references() -> None:
    tokens = list(_tokens(
        _identifier("base", "x"),
        ("script", "²", "script_character_candidate"),
    ))
    tokens[1].script_position_evidence_ids = ("a" * 64,)
    tokens[1].script_position_measurement_status = "unqualified"
    result = parse_notation_tokens(tokens)
    matching = [
        item for item in result.alternatives
        if "sd05.expression.script_attachment.postfix_list.v1" in item.production_ids
    ]
    assert matching
    assert any(
        dict(node.attributes).get("script_position_evidence_ids") == "a" * 64
        and dict(node.attributes).get("script_position_measurement_status") == "unqualified"
        for alternative in matching for node in _walk_rhs_for_test(alternative.root)
    )


def test_subscript_operand_does_not_absorb_following_superscript() -> None:
    result = parse_notation_tokens(_tokens(
        _identifier("x", "x"), _operator("subscript", "_"),
        _identifier("i", "i"), _operator("power", "^"), _number("two", "2"),
    ))
    assert any(
        "sd05.script_operand.subscript.v1" in item.production_ids
        and "sd05.expression.script_attachment.postfix_list.v1" in item.production_ids
        for item in result.alternatives
    )
    assert any("sd05.expression.power.v1" in item.production_ids for item in result.alternatives)
    expected = {"x", "subscript", "i", "power", "two"}
    assert any(set(item.token_ids) == expected for item in result.alternatives)
    assert all(set(item.token_ids).issubset(expected) for item in result.alternatives)


def test_script_postfix_preserves_unary_precedence_and_function_power_candidates() -> None:
    unary = parse_notation_tokens(_tokens(
        _operator("minus", "-"), _identifier("x", "x"),
        ("superscript", "²", "script_character_candidate"),
    ))
    assert any(item.profile_id == "standard" for item in unary.alternatives)
    assert any(
        item.root.kind == "unary_expression"
        and item.root.children[0].kind == "scripted_expression_candidate"
        for item in unary.alternatives
    ), repr([
        (
            item.profile_id,
            item.root.kind,
            item.root.production_id,
            [
                (child.kind, child.production_id, child.token_ids)
                for child in item.root.children
            ],
        )
        for item in unary.alternatives
    ])
    assert any(
        item.root.kind == "scripted_expression_candidate"
        and item.root.children[0].kind == "unary_expression"
        for item in unary.alternatives
    )

    function = parse_notation_tokens(_tokens(
        _identifier("sin", "sin"),
        ("superscript", "²", "script_character_candidate"),
        _identifier("x", "x"),
    ))
    assert any(
        "sd05.expression.function_power.script.v1" in item.production_ids
        for item in function.alternatives
    ), repr([
        (item.profile_id, item.token_ids, item.production_ids)
        for item in function.alternatives
    ])


def test_implicit_multiplication_division_conventions_retain_both_parses() -> None:
    tokens = _tokens(
        _identifier("a", "a"),
        _operator("slash", "/"),
        _identifier("b", "b"),
        _identifier("c", "c"),
    )
    result = parse_notation_tokens(tokens)

    assert {"standard", "implicit_product_tighter_than_division"}.issubset(
        {item.profile_id for item in result.alternatives}
    )
    assert any("sd05.expression.multiplicative.v1" in item.production_ids for item in result.alternatives)
    assert all(item.token_ids for item in result.alternatives)


def test_chemical_symbol_segmentation_is_case_sensitive_and_ambiguous() -> None:
    tokens = _tokens(_identifier("nacl", "NaCl"))
    result = parse_notation_tokens(tokens)

    assert {("algebra",), ("chemical_formula",)}.issubset(
        {item.family_labels for item in result.alternatives}
    )
    assert any(
        "sd05.chemistry.element_sequence.v1" in item.production_ids
        for item in result.alternatives
    )
    assert any(
        "sd05.lexical.identifier_alternative.v1" in item.production_ids
        for item in result.alternatives
    )
    assert not result.unconsumed_token_ids
    assert all(item.family_labels for item in result.alternatives)
    element_terminals = [
        node for node in result.forest_nodes
        if node.terminal_kind == "chemical_element_adjacent"
    ]
    lexical_subspans = {
        dict(node.attributes).get("lexical_subspan")
        for node in element_terminals
    }
    assert {"0:2", "2:4"}.issubset(lexical_subspans)
    assert all(node.start is not None and node.end is not None for node in element_terminals)
    serialized = [packed_parse_node_dict(node) for node in element_terminals]
    assert {
        dict(item["attributes"]).get("lexical_subspan")
        for item in serialized
    } >= {"0:2", "2:4"}
    assert all(item["start"] is not None and item["end"] is not None for item in serialized)


def test_element_symbol_word_collision_is_not_forced_to_chemistry() -> None:
    result = parse_notation_tokens(_tokens(_identifier("in", "In")))
    assert {("algebra",), ("chemical_formula",)}.issubset(
        {item.family_labels for item in result.alternatives}
    )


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


def test_function_composition_and_sequence_ellipsis_productions() -> None:
    composition = parse_notation_tokens(_tokens(
        _identifier("f", "f"), _operator("compose", "∘"), _identifier("g", "g"),
    ))
    assert any("sd05.function.composition.v1" in item.production_ids for item in composition.alternatives), repr(_forest_productions(composition))

    sequence = parse_notation_tokens(_tokens(
        _delimiter("open", "("), _number("one", "1"),
        ("comma", ",", "punctuation_candidate"), _number("two", "2"),
        ("comma2", ",", "punctuation_candidate"), ("ellipsis", "…", "ellipsis_candidate"),
        _delimiter("close", ")"),
    ))
    assert any(
        production.startswith("sd05.sequence.")
        for item in sequence.alternatives for production in item.production_ids
    ), repr(_forest_productions(sequence))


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


def test_degree_celsius_is_a_compound_unit_lexical_candidate() -> None:
    alternatives = _lexical_alternatives("°C")
    assert any(item.kind == "unit_candidate" for item in alternatives)

    result = parse_notation_tokens(_tokens(
        _number("temperature", "20"),
        ("celsius", "°C", "unit_candidate"),
    ))
    assert any(
        "sd05.quantity.numeric_unit.v1" in item.production_ids
        or "sd05.quantity.numeric_unit_expression.v1" in item.production_ids
        for item in result.alternatives
    )


def test_malformed_grouping_does_not_become_a_complete_parse() -> None:
    tokens = _tokens(
        _delimiter("open", "("),
        _identifier("x", "x"),
        _operator("plus", "+"),
        _number("one", "1"),
    )
    result = parse_notation_tokens(tokens)

    assert result.alternatives
    assert not result.unconsumed_token_ids
    assert result.partial_root_node_ids
    assert set(result.partial_root_token_ids) == {"x", "plus", "one"}
    assert set(result.forest_only_token_ids) == {"open"}
    assert not result.complete_root_token_ids
    assert any(
        set(item.token_ids) == {"x", "plus", "one"}
        for item in result.alternatives
    )
    assert all(
        set(item.token_ids).issubset({"x", "plus", "one"})
        for item in result.alternatives
    )


def test_resource_limit_is_explicit_and_preserves_unconsumed_tokens() -> None:
    tokens = _tokens(
        _identifier("x", "x"),
        _operator("plus", "+"),
        _number("one", "1"),
    )
    result = parse_notation_tokens(tokens, max_production_steps=1)

    assert result.limit_exceeded
    assert any(
        event.stage == "earley" and event.limit_name == "max_steps"
        and event.limit_value == 1
        for event in result.limit_events
    )
    assert not result.alternatives
    assert not result.complete_root_token_ids
    assert set(
        result.partial_root_token_ids
        + result.forest_only_token_ids
        + result.unconsumed_token_ids
    ) == {"x", "plus", "one"}
    assert result.steps >= 1


def test_packed_parse_forest_node_keys_cover_full_source_spans() -> None:
    result = parse_notation_tokens(_tokens(
        _identifier("x", "x"), _operator("eq", "="),
        _identifier("y", "y"), _operator("plus", "+"), _number("one", "1"),
    ))
    assert result.alternatives
    by_id = {item.node_id: item for item in result.forest_nodes}
    for alternative in result.alternatives:
        assert alternative.root_node_id in by_id
        root = by_id[alternative.root_node_id]
        assert root.token_ids == alternative.token_ids
        assert root.start == alternative.root.start
        assert root.end == alternative.root.end
        serialized = parse_alternative_dict(alternative)
        assert serialized["root_node_id"] == alternative.root_node_id


def test_packed_parse_forest_shares_common_subexpressions() -> None:
    result = parse_notation_tokens(_tokens(
        _identifier("x", "x"), _operator("eq1", "="),
        _identifier("y", "y"), _operator("plus", "+"), _number("one", "1"),
        _operator("eq2", "="), _identifier("z", "z"),
    ))
    assert result.alternatives
    assert result.forest_nodes
    node_ids = {item.node_id for item in result.forest_nodes}
    assert all(item.root_node_id in node_ids for item in result.alternatives)
    child_reference_counts: dict[str, int] = {}
    for node in result.forest_nodes:
        for alternative in node.alternatives:
            for child_node_id in alternative.child_node_ids:
                child_reference_counts[child_node_id] = (
                    child_reference_counts.get(child_node_id, 0) + 1
                )
    assert any(count > 1 for count in child_reference_counts.values())


def test_parse_alternative_serialization_records_grammar_versions_and_provenance() -> None:
    tokens = _tokens(
        _identifier("x", "x"),
        _operator("eq", "="),
        _number("one", "1"),
    )
    result = parse_notation_tokens(tokens)
    assert result.alternatives

    serialized = parse_alternative_dict(result.alternatives[0])
    assert serialized["version_provenance"]["grammar"] == GRAMMAR_VERSION
    assert serialized["admission_context"] == "document_root"
    assert serialized["admission_diagnostic_ids"]
    assert serialized["root_node_id"]
    assert set(serialized["token_ids"]) == {"x", "eq", "one"}
    assert serialized["root"]["token_ids"]


def test_inline_expression_is_extracted_without_absorbing_prose_tokens() -> None:
    tokens = _tokens(
        _identifier("the", "The"), ("s1", " ", "whitespace"),
        _identifier("value", "value"), ("s2", " ", "whitespace"),
        _identifier("is", "is"), ("s3", " ", "whitespace"),
        _identifier("x", "x"), ("s4", " ", "whitespace"),
        _operator("eq", "="), ("s5", " ", "whitespace"),
        _identifier("y", "y"), ("s6", " ", "whitespace"),
        _operator("plus", "+"), ("s7", " ", "whitespace"),
        _number("two", "2"), ("s8", " ", "whitespace"),
        _identifier("for", "for"), ("s9", " ", "whitespace"),
        _identifier("all", "all"),
    )
    result = parse_notation_tokens(tokens)

    assert result.alternatives
    assert any(
        set(item.token_ids) == {"x", "eq", "y", "plus", "two"}
        for item in result.alternatives
    )
    accounted = set(
        result.partial_root_token_ids
        + result.forest_only_token_ids
        + result.unconsumed_token_ids
    )
    assert {"the", "value", "is", "for", "all"}.issubset(accounted), repr([
        (item.profile_id, item.token_ids, item.production_ids)
        for item in result.alternatives
    ])


def test_spaced_prose_words_are_not_implicitly_multiplied() -> None:
    tokens = _tokens(
        _identifier("the", "The"), ("space", " ", "whitespace"),
        _identifier("value", "value"), ("space2", " ", "whitespace"),
        _identifier("is", "is"),
    )
    result = parse_notation_tokens(tokens)
    assert not result.alternatives
    assert not result.complete_root_token_ids
    assert set(
        result.partial_root_token_ids
        + result.forest_only_token_ids
        + result.unconsumed_token_ids
    ) == {"the", "value", "is"}
    assert not any(
        alternative.production_id.startswith("sd05.expression.juxtaposition")
        for node in result.forest_nodes
        for alternative in node.alternatives
    )


def test_relation_systems_and_nary_sequences_are_structural_candidates() -> None:
    system = parse_notation_tokens(_tokens(
        _identifier("x", "x"), _operator("rel1", "<"), _number("one", "1"),
        ("comma", ",", "punctuation_candidate"),
        _identifier("y", "y"), _operator("rel2", "<"), _number("two", "2"),
    ))
    assert any(
        production.startswith("sd05.system.comma_separated_relations")
        for item in system.alternatives for production in item.production_ids
    ), repr(_forest_productions(system))

    sequence = parse_notation_tokens(_tokens(
        _number("one", "1"), ("comma1", ",", "punctuation_candidate"),
        _number("two", "2"), ("comma2", ",", "punctuation_candidate"),
        _number("three", "3"),
    ))
    assert any(
        production.startswith("sd05.expression.nary.")
        for item in sequence.alternatives for production in item.production_ids
    ), repr(_forest_productions(sequence))

    prose = parse_notation_tokens(_tokens(
        _identifier("a", "a"), ("comma", ",", "punctuation_candidate"),
        _identifier("b", "b"),
    ))
    assert not prose.alternatives


def test_definition_and_constraint_productions_are_distinct() -> None:
    definition = parse_notation_tokens(_tokens(
        _identifier("f", "f"), _operator("define", ":="), _identifier("x", "x"),
    ))
    assert any("sd05.definition.assignment.v1" in item.production_ids for item in definition.alternatives)

    constraint = parse_notation_tokens(_tokens(
        _identifier("x", "x"), _operator("less_equal", "≤"), _number("zero", "0"),
    ))
    assert any("sd05.constraint.relation.v1" in item.production_ids for item in constraint.alternatives)


def test_set_logic_quantifier_and_geometry_angle_productions() -> None:
    membership = parse_notation_tokens(_tokens(
        _identifier("x", "x"), _operator("in", "∈"), _identifier("A", "A"),
    ))
    assert any("sd05.sets_logic.relation.v1" in item.production_ids for item in membership.alternatives)

    quantifier = parse_notation_tokens(_tokens(
        _operator("forall", "∀"), _identifier("x", "x"),
        _operator("implies", "⇒"), _identifier("P", "P"),
    ))
    assert any("sd05.sets_logic.quantifier.v1" in item.production_ids for item in quantifier.alternatives)

    angle = parse_notation_tokens(_tokens(
        _operator("angle", "∠"), _identifier("abc", "ABC"),
    ))
    assert any("sd05.geometry.angle_prefix.v1" in item.production_ids for item in angle.alternatives)


def test_differential_lexical_alternatives_require_calculus_context() -> None:
    derivative = parse_notation_tokens(_tokens(
        _identifier("d", "d"), _operator("slash", "/"),
        ("dt", "dt", "differential_candidate"),
    ))
    assert any(
        production.startswith("sd05.calculus.derivative_ratio")
        for item in derivative.alternatives for production in item.production_ids
    ), repr(_forest_productions(derivative))
    assert any(item.profile_id == "differential_terms" for item in derivative.alternatives), repr([
        (item.profile_id, item.production_ids) for item in derivative.alternatives
    ])

    integral = parse_notation_tokens(_tokens(
        _operator("integral", "∫"), _operator("subscript", "_"),
        _number("zero", "0"), _operator("power", "^"), _identifier("t", "t"),
        _identifier("f", "f"), _delimiter("open", "("),
        _identifier("x", "x"), _delimiter("close", ")"),
        ("space", " ", "whitespace"),
        ("dt", "dt", "differential_candidate"),
    ))
    assert any(
        "sd05.calculus.differential_term.v1" in item.production_ids
        for item in integral.alternatives
    )

    isolated = parse_notation_tokens(_tokens(
        ("dt", "dt", "differential_candidate"),
    ))
    assert not isolated.alternatives


def test_chemical_atom_counts_charges_isotopes_and_phase_markers_are_evidence_gated() -> None:
    atom_count = parse_notation_tokens(_tokens(
        ("hydrogen", "H", "chemical_element_candidate"),
        ("subscript", "₂", "script_character_candidate"),
        ("oxygen", "O", "chemical_element_candidate"),
    ))
    assert any("sd05.chemistry.atom_count_subscript.v1" in item.production_ids for item in atom_count.alternatives), repr(_forest_productions(atom_count))
    assert any("sd05.chemistry.formula_composition.v1" in item.production_ids for item in atom_count.alternatives)
    assert any("sd06.script_attachment" in str(parse_alternative_dict(item)) for item in atom_count.alternatives)

    charge = parse_notation_tokens(_tokens(
        ("hydrogen", "H", "chemical_element_candidate"),
        ("charge", "⁺", "script_character_candidate"),
    ))
    assert any("sd05.chemistry.charge_candidate.v1" in item.production_ids for item in charge.alternatives)

    isotope = parse_notation_tokens(_tokens(
        ("isotope", "¹⁴", "script_character_candidate"),
        ("carbon", "C", "chemical_element_candidate"),
    ))
    assert any("sd05.chemistry.isotope_prefix.v1" in item.production_ids for item in isotope.alternatives)

    phase = parse_notation_tokens(_tokens(
        ("hydrogen", "H", "chemical_element_candidate"),
        ("subscript", "₂", "script_character_candidate"),
        ("oxygen", "O", "chemical_element_candidate"),
        _delimiter("open", "("), _identifier("gas", "g"), _delimiter("close", ")"),
    ))
    assert any("sd05.chemistry.phase_marker.v1" in item.production_ids for item in phase.alternatives), repr(_forest_productions(phase))


def test_large_operator_application_retains_body_and_structural_prerequisite() -> None:
    result = parse_notation_tokens(_tokens(
        _operator("sum", "∑"), _operator("subscript", "_"),
        _delimiter("open", "{"), _identifier("i", "i"),
        _operator("rel", "<"), _number("one", "1"), _delimiter("close", "}"),
        _operator("power", "^"), _identifier("n", "n"),
        _identifier("term", "i"), _operator("term_power", "^"), _number("two", "2"),
    ))
    assert any("sd05.operator.application.v1" in item.production_ids for item in result.alternatives), repr(_forest_productions(result))
    assert any("sd06.sd07.operator_limits" in str(parse_alternative_dict(item)) for item in result.alternatives)


def test_set_union_intersection_and_difference_use_set_logic_productions() -> None:
    union = parse_notation_tokens(_tokens(
        _identifier("A", "A"), _operator("union", "∪"), _identifier("B", "B"),
    ))
    intersection = parse_notation_tokens(_tokens(
        _identifier("A", "A"), _operator("intersection", "∩"), _identifier("B", "B"),
    ))
    difference = parse_notation_tokens(_tokens(
        _identifier("A", "A"), _operator("difference", "∖"), _identifier("B", "B"),
    ))
    assert any("sd05.sets_logic.binary.v1" in item.production_ids for item in union.alternatives)
    assert any("sd05.sets_logic.binary.v1" in item.production_ids for item in intersection.alternatives)
    assert any("sd05.sets_logic.binary.v1" in item.production_ids for item in difference.alternatives)


def test_indexed_radical_retains_script_and_scope_prerequisites() -> None:
    result = parse_notation_tokens(_tokens(
        ("root_index", "³", "script_character_candidate"),
        _operator("radical", "√"), _delimiter("open", "("),
        _identifier("x", "x"), _operator("plus", "+"), _number("one", "1"),
        _delimiter("close", ")"),
    ))
    assert any("sd05.expression.indexed_radical.v1" in item.production_ids for item in result.alternatives)
    assert any("sd06.script_attachment+sd07.radical_scope" in str(parse_alternative_dict(item)) for item in result.alternatives)


def test_set_builder_and_set_relation_productions_are_compositional() -> None:
    result = parse_notation_tokens(_tokens(
        _delimiter("open", "{"), _identifier("x", "x"),
        _operator("membership", "∈"), _identifier("A", "A"),
        _operator("such_that", ":"), _identifier("P", "P"),
        _delimiter("close", "}"),
    ))
    assert any("sd05.sets_logic.set_builder.v1" in item.production_ids for item in result.alternatives)
    assert any("sd05.sets_logic.relation.v1" in item.production_ids or "sd05.relation.binary.v1" in item.production_ids for item in result.alternatives)


def test_derivative_ratio_and_vector_calculus_productions() -> None:
    derivative = parse_notation_tokens(_tokens(
        _identifier("d1", "d"), _operator("slash", "/"),
        _identifier("d2", "d"), _identifier("t", "t"),
    ))
    assert any(
        "sd05.calculus.derivative_ratio.v1" in item.production_ids
        for item in derivative.alternatives
    )
    assert any(
        "sd05.calculus.derivative_ratio.identifier.v2" in item.production_ids
        for item in derivative.alternatives
    )
    assert any(
        "sd05.calculus.derivative_ratio.expanded.v3" in item.production_ids
        for item in derivative.alternatives
    )

    vector = parse_notation_tokens(_tokens(
        _operator("nabla", "∇"), _operator("dot", "·"),
        _identifier("field", "F"),
    ))
    assert any(
        "sd05.vector_calculus.operator_application.v1" in item.production_ids
        for item in vector.alternatives
    )


def test_sd05_mixed_family_reference_expressions_compose_without_semantic_claims() -> None:
    physics = parse_notation_tokens(_tokens(
        _identifier("F", "F"), _operator("eq", "="),
        _identifier("m", "m"), _identifier("g", "g"),
        _identifier("sin", "sin"), _identifier("theta", "θ"),
    ))
    assert any("sd05.equation.equality.v1" in item.production_ids for item in physics.alternatives)
    assert any(
        production.startswith("sd05.function.application")
        for item in physics.alternatives for production in item.production_ids
    )

    determinant = parse_notation_tokens(_tokens(
        _identifier("det", "det"), _delimiter("open", "("),
        _identifier("A", "A"), _operator("minus", "-"),
        _identifier("lambda", "λ"), _identifier("I", "I"),
        _delimiter("close", ")"), _operator("eq", "="), _number("zero", "0"),
    ))
    assert any("sd05.function.application.v1" in item.production_ids for item in determinant.alternatives)
    assert any("sd05.equation.equality.v1" in item.production_ids for item in determinant.alternatives)

    vector_calculus = parse_notation_tokens(_tokens(
        _operator("nabla", "∇"), _operator("dot", "·"),
        _delimiter("open", "("), _identifier("rho", "ρ"),
        _identifier("v", "v"), _delimiter("close", ")"),
        _operator("eq", "="), _number("zero", "0"),
    ))
    assert any("sd05.vector_calculus.operator_application.v1" in item.production_ids for item in vector_calculus.alternatives)
    assert any("sd05.equation.equality.v1" in item.production_ids for item in vector_calculus.alternatives)


def test_integral_application_composes_bounds_body_and_differential() -> None:
    tokens = _tokens(
        _operator("integral", "∫"), _operator("lower", "_"),
        _number("zero", "0"), _operator("upper", "^"), _number("one", "1"),
        _identifier("sin", "sin"), _delimiter("open", "("),
        _identifier("x", "x"), _operator("power", "^"), _number("two", "2"),
        _delimiter("close", ")"),
        ("dx", "dx", "differential_candidate"),
    )
    result = parse_notation_tokens(tokens)
    expected_token_ids = {
        "integral", "lower", "zero", "upper", "one", "sin",
        "open", "x", "power", "two", "close", "dx",
    }
    earley = result.earley_diagnostics
    materialization = result.materialization_diagnostics
    assert materialization.derivation_combinations_examined > 64
    assert materialization.expansion_cache_hits > 0
    assert result.limit_exceeded, _materialization_summary(result)
    assert any(
        event.stage == "public_projection"
        and event.limit_name == "max_parse_alternatives"
        for event in result.limit_events
    )

    # Assert grammar reachability and Content composition directly in the
    # packed forest, before testing the bounded public AST projection.
    full_span_calculus = [
        node for node in result.forest_nodes
        if node.kind == "CalculusExpression"
        and set(node.token_ids) == expected_token_ids
    ]
    assert any(
        "sd05.calculus.integral_application.v1" in {
            alternative.production_id
            for alternative in node.alternatives
        }
        for node in full_span_calculus
    ), repr(_forest_productions(result))

    full_span_content = next(
        node for node in result.forest_nodes
        if node.kind == "Content" and set(node.token_ids) == expected_token_ids
    )
    wrapper = next(
        alternative for alternative in full_span_content.alternatives
        if alternative.production_id == "sd05.calculus.integral_application.content.v1"
    )
    assert any(
        child.node_id in wrapper.child_node_ids
        and child.kind == "CalculusExpression"
        and set(child.token_ids) == expected_token_ids
        for child in result.forest_nodes
    ), repr(_forest_productions(result))

    # The public result must retain the calculus derivation after transparent
    # Content-wrapper materialization.
    integral_alternatives = [
        item for item in result.alternatives
        if item.root.production_id == "sd05.calculus.integral_application.v1"
        and set(item.token_ids) == expected_token_ids
    ]
    assert integral_alternatives, repr(_forest_productions(result))
    integral_root = integral_alternatives[0].root
    component_kinds = {child.kind for child in integral_root.children}
    assert {
        "integral_operator_candidate",
        "integral_bounds_candidate",
        "integral_body_candidate",
        "differential_attachment_candidate",
    }.issubset(component_kinds)
    assert any("sd05.calculus.differential_atom.v1" in item.production_ids for item in result.alternatives)
    assert any("sd06.sd07.operator_limits" in str(parse_alternative_dict(item)) for item in result.alternatives)

    capped = parse_notation_tokens(tokens, max_alternatives=1)
    assert capped.limit_exceeded or capped.partial_projection_limit_exceeded
    assert any(
        item.root.production_id == "sd05.calculus.integral_application.v1"
        and set(item.token_ids) == expected_token_ids
        for item in capped.alternatives
    )


def test_indefinite_integral_uses_explicit_operator_body_and_differential_components() -> None:
    result = parse_notation_tokens(_tokens(
        _operator("integral", "∫"),
        _identifier("body", "x"),
        ("differential", "dx", "differential_candidate"),
    ))

    indefinite = [
        item for item in result.alternatives
        if "sd05.calculus.integral_application.indefinite.v1" in item.production_ids
    ]
    assert indefinite, repr(_forest_productions(result))
    assert {
        "integral_operator_candidate",
        "integral_body_candidate",
        "differential_attachment_candidate",
    }.issubset({child.kind for child in indefinite[0].root.children})


def test_integral_bounds_are_pattern_only_until_neutral_script_evidence() -> None:
    tokens = _tokens(
        _operator("integral", "∫"), _operator("subscript", "_"),
        _number("zero", "0"), _operator("power", "^"), _identifier("t", "t"),
    )
    result = parse_notation_tokens(tokens)
    assert result.alternatives
    assert any(
        "sd05.operator.large.postfix.v1" in item.production_ids
        and "sd05.script_operand.subscript.v1" in item.production_ids
        for item in result.alternatives
    ), repr((result.limit_exceeded, result.limit_events, [
        (item.profile_id, item.token_ids, item.production_ids)
        for item in result.alternatives
    ]))
    assert any(
        "sd06.script_attachment" in str(parse_alternative_dict(item))
        for item in result.alternatives
    )


def test_max_operator_and_function_interpretations_are_preserved() -> None:
    result = parse_notation_tokens(_tokens(
        _identifier("max", "max"), _delimiter("open", "("),
        _identifier("x", "x"), ("comma", ",", "punctuation_candidate"),
        _identifier("y", "y"), _delimiter("close", ")"),
    ))
    assert any(item.profile_id == "standard" for item in result.alternatives)
    assert any(item.profile_id == "large_operator_as_function" for item in result.alternatives)
    assert any("sd05.function.application.v1" in item.production_ids for item in result.alternatives)


def test_large_operator_composes_with_bounded_body_candidate() -> None:
    tokens = _tokens(
        _operator("sum", "∑"), _operator("subscript", "_"),
        _delimiter("lower_open", "{"), _identifier("i", "i"),
        _operator("relation", "<"), _number("one", "1"),
        _delimiter("lower_close", "}"), _operator("power", "^"),
        _identifier("n", "n"), _identifier("body", "i"),
        _operator("power2", "^"), _number("two", "2"),
    )
    result = parse_notation_tokens(tokens)
    assert result.alternatives
    assert any("sd05.operator.application.v1" in item.production_ids for item in result.alternatives)
    assert any("sd06.sd07.operator_limits" in str(parse_alternative_dict(item)) for item in result.alternatives)


def test_physics_style_patterns_are_exact_optional_and_source_bounded() -> None:
    quantity_equation = parse_notation_tokens(
        _tokens(
            _identifier("v", "v"), _operator("rel", "<"),
            _number("twelve", "12"), ("meter", "m", "unit_candidate"),
            _operator("slash", "/"), ("second", "s", "unit_candidate"),
        ),
    )
    assert any(
        "sd05.physics_style.quantity_relation.v1" in item.production_ids
        for item in quantity_equation.alternatives
    )
    assert any(
        item.profile_id == "standard"
        and "sd05.physics_style.quantity_relation.v1" not in item.production_ids
        for item in quantity_equation.alternatives
    )

    calculus_only = parse_notation_tokens(
        _tokens(
            _identifier("d", "d"), _operator("slash", "/"),
            ("dx", "dx", "differential_candidate"),
            _operator("eq", "="), _identifier("y", "y"),
        ),
    )
    assert not any(
        "sd05.physics_style.quantity_relation.v1" in item.production_ids
        for item in calculus_only.alternatives
    )

    fma_tokens = _tokens(
        _identifier("F", "F"), _operator("eq", "="),
        _identifier("ma", "ma"),
    )
    fma = parse_notation_tokens(fma_tokens)
    fma_pattern = next(
        item for item in fma.alternatives
        if "sd05.physics_style.F_ma.v1" in item.production_ids
    )
    assert fma_pattern.profile_id == "mixed"
    assert set(fma_pattern.profile_ids) == {
        "physics_style_patterns", "physics_template_F_ma",
    }
    assert any(
        node.token_ids == ("ma",) for node in _walk_for_test(fma_pattern.root)
    )
    assert fma_pattern.admission_disposition == "unresolved"
    assert any(
        evaluation.prerequisite_id == "m2.phy01.pattern_adjudication"
        and evaluation.status == "unknown"
        for evaluation in fma_pattern.prerequisite_evaluations
    )
    assert any(
        "sd05.equation.equality.v1" in item.production_ids
        for item in fma.alternatives
    )

    def source_token(
        token_id: str,
        text: str,
        kind: str,
        source_order: int,
        status: str = "unavailable",
    ):
        return SimpleNamespace(
            token_id=token_id,
            text=text,
            alternatives=(SimpleNamespace(kind=kind),),
            source_order_start=(0, 0, source_order),
            source_observation_ids=(f"{source_order + 101:064x}",),
            script_vertical_role=(
                "upper" if kind == "script_character_candidate" and status == "qualified"
                else None
            ),
            script_position_evidence_ids=(
                (f"evidence-{token_id}",) if status in {"qualified", "unqualified"} else ()
            ),
            script_position_measurement_status=status,
        )

    qualified_v2 = (
        source_token("v", "v", "identifier_candidate", 0),
        source_token("v2", "²", "script_character_candidate", 1, "qualified"),
        source_token("eq", "=", "operator_candidate", 2),
        source_token("u", "u", "identifier_candidate", 3),
        source_token("u2", "²", "script_character_candidate", 4, "qualified"),
        source_token("plus", "+", "operator_candidate", 5),
        source_token("two", "2", "number_candidate", 6),
        source_token("as", "as", "identifier_candidate", 7),
    )
    v_squared = parse_notation_tokens(
        qualified_v2
    )
    assert any(
        "sd05.physics_style.v_squared_relation.v1" in item.production_ids
        for item in v_squared.alternatives
    )
    assert any(
        "sd05.equation.equality.v1" in item.production_ids
        for item in v_squared.alternatives
    )
    assert any(
        item.token_ids == ("as",)
        for alternative in v_squared.alternatives
        for item in _walk_for_test(alternative.root)
    )

    unqualified_v2 = tuple(
        source_token(
            token.token_id, token.text, "script_character_candidate", index, "unqualified"
        ) if token.text == "²" else token
        for index, token in enumerate(qualified_v2)
    )
    suppressed_v2 = parse_notation_tokens(
        unqualified_v2
    )
    assert not any(
        "sd05.physics_style.v_squared_relation.v1" in item.production_ids
        for item in suppressed_v2.alternatives
    )

def test_measured_value_uncertainty_attaches_unit_to_complete_value() -> None:
    measured = parse_notation_tokens(_tokens(
        _number("central_value", "1.2"),
        _operator("uncertainty", "±"),
        _number("tolerance", "0.1"),
        ("meter", "m", "unit_candidate"),
    ))
    assert any(
        "sd05.quantity.measured_value_uncertainty.v1" in item.production_ids
        for item in measured.alternatives
    )
    assert any(
        "sd05.expression.additive.binary.v1" in item.production_ids
        for item in measured.alternatives
    )

    arithmetic = parse_notation_tokens(_tokens(
        _number("left", "1.2"),
        _operator("uncertainty", "±"),
        _number("right", "0.1"),
    ))
    assert any(
        "sd05.expression.additive.binary.v1" in item.production_ids
        for item in arithmetic.alternatives
    )
    assert not any(
        "sd05.quantity.measured_value_uncertainty.v1" in item.production_ids
        for item in arithmetic.alternatives
    )


def test_unit_products_and_quotients_compose_without_dimensional_claims() -> None:
    tokens = _tokens(
        _number("twelve", "12"), ("kg", "kg", "unit_candidate"),
        ("meter", "m", "unit_candidate"), _operator("slash", "/"),
        ("second", "s", "unit_candidate"), _operator("power", "^"),
        _number("two", "2"),
    )
    result = parse_notation_tokens(tokens)
    assert result.alternatives
    assert any("sd05.quantity.numeric_unit.v1" in item.production_ids for item in result.alternatives)
    assert any("sd05.quantity.unit_product.v1" in item.production_ids for item in result.alternatives)
    assert any("sd05.quantity.unit_operation.v1" in item.production_ids for item in result.alternatives)
    assert any("sd05.quantity.unit_power.v1" in item.production_ids for item in result.alternatives)


def test_chemical_reaction_composes_coefficients_atom_counts_and_phase_markers() -> None:
    result = parse_notation_tokens(_tokens(
        _number("coefficient_left", "2"),
        ("hydrogen", "H", "chemical_element_candidate"),
        ("h_count", "₂", "script_character_candidate"),
        _operator("plus", "+"),
        ("oxygen", "O", "chemical_element_candidate"),
        ("o_count", "₂", "script_character_candidate"),
        _operator("arrow", "->"),
        _number("coefficient_right", "2"),
        ("water_hydrogen", "H", "chemical_element_candidate"),
        ("water_h_count", "₂", "script_character_candidate"),
        ("water_oxygen", "O", "chemical_element_candidate"),
        _delimiter("phase_open", "("), _identifier("liquid", "l"),
        _delimiter("phase_close", ")"),
    ))
    assert any("sd05.chemistry.stoichiometric_coefficient.v1" in item.production_ids for item in result.alternatives)
    assert any("sd05.chemistry.atom_count_subscript.v1" in item.production_ids for item in result.alternatives)
    assert any(
        "sd05.chemistry.phase_marker.v1" in item.production_ids
        for item in result.alternatives
    ), _materialization_summary(result)
    assert any("sd05.chemistry.reaction_arrow.v1" in item.production_ids for item in result.alternatives), repr(_forest_productions(result))
    assert any("sd06.script_attachment" in str(parse_alternative_dict(item)) for item in result.alternatives)


def test_unpositioned_formula_digits_require_sd06_atom_count_evidence() -> None:
    result = parse_notation_tokens(_tokens(
        ("hydrogen", "H", "chemical_element_candidate"),
        _number("count", "2"),
        ("oxygen", "O", "chemical_element_candidate"),
    ))
    unpositioned = [
        item for item in result.alternatives
        if "sd05.chemistry.formula_composition.unpositioned.v1" in item.production_ids
    ]
    assert unpositioned
    assert all(
        "sd06.chemical_atom_count_attachment" in str(parse_alternative_dict(item))
        for item in unpositioned
    )
    # Adjacency alone is only an unresolved syntax candidate; it must not be
    # promoted to a positioned/accepted atom-count attachment.
    assert not any(
        "sd05.chemistry.atom_count_subscript.v1" in item.production_ids
        for item in result.alternatives
    )


def test_nested_conditional_formula_productions_evaluate_each_occurrence() -> None:
    production_id = "sd05.chemistry.formula_composition.unpositioned.v1"
    prerequisite_id = "sd06.chemical_atom_count_attachment"
    result = parse_notation_tokens(_tokens(
        ("hydrogen", "H", "chemical_element_candidate"),
        _number("first_count", "2"),
        ("oxygen", "O", "chemical_element_candidate"),
        _number("second_count", "3"),
        ("nitrogen", "N", "chemical_element_candidate"),
    ))

    nested_alternatives = [
        alternative for alternative in result.alternatives
        if alternative.root.production_id == production_id
        and sum(
            node.production_id == production_id
            for node in _walk_rhs_for_test(alternative.root)
        ) > 1
    ]
    assert nested_alternatives
    for alternative in nested_alternatives:
        occurrence_spans = {
            frozenset(node.token_ids)
            for node in _walk_rhs_for_test(alternative.root)
            if node.production_id == production_id
        }
        evaluated_spans = {
            frozenset(evaluation.source_token_ids)
            for evaluation in alternative.prerequisite_evaluations
            if evaluation.prerequisite_id == prerequisite_id
        }
        assert occurrence_spans.issubset(evaluated_spans)


def test_reaction_arrow_composes_chemical_species_candidates() -> None:
    tokens = _tokens(
        _number("two1", "2"), _identifier("h1", "H"),
        _number("two2", "2"), _operator("plus", "+"),
        _identifier("o", "O"), _number("two3", "2"),
        _operator("arrow", "->"),
        _number("two4", "2"), _identifier("h2", "H"),
        _number("two5", "2"), _identifier("o2", "O"),
    )
    result = parse_notation_tokens(tokens)
    expected_token_ids = {token.token_id for token in tokens}
    reactions = [
        item for item in result.alternatives
        if "sd05.chemistry.reaction_arrow.v1" in item.production_ids
    ]
    assert reactions, repr(_forest_productions(result))
    assert any(
        set(item.token_ids) == expected_token_ids for item in reactions
    ), _materialization_summary(result)
    assert any(
        "sd05.chemistry.reaction_side.composition.v1" in item.production_ids
        for item in reactions
    )
    # The terminal digits are only unresolved atom-count candidates until
    # SD-06 adjudicates their attachment; reaction syntax must not accept them.
    assert any(
        "sd06.chemical_atom_count_attachment" in str(parse_alternative_dict(item))
        for item in reactions
    )
    assert not any(
        "sd05.chemistry.atom_count_subscript.v1" in item.production_ids
        for item in reactions
    )


def test_nested_chemistry_formula_groups_and_group_multiplier_are_compositional() -> None:
    result = parse_notation_tokens(_tokens(
        ("calcium", "Ca", "chemical_element_candidate"),
        _delimiter("open", "("),
        ("oxygen", "O", "chemical_element_candidate"),
        ("hydrogen", "H", "chemical_element_candidate"),
        _delimiter("close", ")"),
        _number("group_count", "2"),
    ))

    productions = {
        production
        for item in result.alternatives
        for production in item.production_ids
    }
    assert "sd05.chemistry.formula_group.parenthesis.v1" in productions
    assert "sd05.chemistry.formula_group.multiplier.v1" in productions
    assert "sd06.chemical_group_multiplier_attachment" in str([
        parse_alternative_dict(item) for item in result.alternatives
    ])


def test_chemical_reaction_arrow_uses_domain_role_without_generic_relation_expansion() -> None:
    result = parse_notation_tokens(_tokens(
        ("left_h", "H", "chemical_element_candidate"),
        _operator("arrow", "->"),
        ("right_h", "H", "chemical_element_candidate"),
    ))

    assert any(
        "sd05.chemistry.reaction_arrow.v1" in item.production_ids
        for item in result.alternatives
    )
    assert not any(
        "sd05.relation.binary.v1" in item.production_ids
        for item in result.alternatives
    )


def test_non_chemical_arrow_remains_a_generic_relation() -> None:
    result = parse_notation_tokens(_tokens(
        _identifier("source", "x"),
        _operator("arrow", "→"),
        _identifier("target", "y"),
    ))

    assert any(
        "sd05.relation.binary.v1" in item.production_ids
        for item in result.alternatives
    )


def test_parse_alternative_limit_is_explicit_not_silently_truncated() -> None:
    result = parse_notation_tokens(
        _tokens(_identifier("nacl", "NaCl")),
        max_alternatives=1,
    )
    assert result.limit_exceeded
    assert any(
        event.stage == "public_projection"
        and event.limit_name == "max_parse_alternatives"
        and event.limit_value == 1
        for event in result.limit_events
    )
    complete_alternatives = [
        item for item in result.alternatives
        if item.root_node_id == result.root_node_id
    ]
    assert len(complete_alternatives) == 1
    assert result.materialization_diagnostics.derivation_combinations_examined > 1
    assert result.unconsumed_token_ids == ()


def test_nesting_depth_limit_is_explicit() -> None:
    parts: list[tuple[str, str, str]] = []
    for index in range(5):
        parts.append(_delimiter(f"open-{index}", "("))
    parts.append(_identifier("x", "x"))
    for index in reversed(range(5)):
        parts.append(_delimiter(f"close-{index}", ")"))
    result = parse_notation_tokens(_tokens(*parts), max_nesting_depth=3)
    assert result.limit_exceeded
    assert any(
        event.limit_name == "max_nesting_depth" and event.limit_value == 3
        for event in result.limit_events
    )


def test_materializer_expansion_attempt_limit_preserves_incomplete_root_evidence() -> None:
    result = parse_notation_tokens(
        _tokens(
            _identifier("x", "x"), _operator("plus", "+"),
            _number("one", "1"),
        ),
        max_expansion_attempts=1,
    )

    event = next(
        item for item in result.limit_events
        if item.limit_name == "max_materialization_expansion_attempts"
    )
    assert event.stage == "materialization"
    assert event.limit_value == 1
    assert event.attempted_count > event.limit_value
    assert event.scope_id in result.partial_root_node_ids
    assert result.materialization_diagnostics.work_truncated_expansions > 0
    assert result.forest_nodes


def test_materializer_combination_frontier_is_probed_and_reported() -> None:
    result = parse_notation_tokens(
        _tokens(("chemical", "NaCl", "chemical_element_candidate")),
        max_derivation_combinations=1,
    )

    event = next(
        item for item in result.limit_events
        if item.limit_name == "max_materialization_combinations"
    )
    assert event.stage == "materialization"
    assert event.limit_value == 1
    assert event.attempted_count == 1
    assert event.last_examined_key
    assert result.materialization_diagnostics.frontier_probes >= 1
    assert result.partial_root_node_ids
    assert result.forest_nodes


def test_lexical_alternative_and_configured_region_limits_are_explicit() -> None:
    lexical = parse_notation_tokens(
        _tokens(("in", "In", "chemical_element_candidate")),
        max_lexical_alternatives=1,
    )
    assert lexical.limit_exceeded
    assert any(
        event.stage == "earley" and event.limit_name == "max_lexical_alternatives"
        and event.limit_value == 1
        for event in lexical.limit_events
    )
    assert not lexical.alternatives

    region = parse_notation_tokens(
        _tokens(_identifier("x", "x"), _operator("plus", "+"), _number("one", "1")),
        max_region_tokens=2,
    )
    assert region.limit_exceeded
    assert any(
        event.stage == "earley" and event.limit_name == "max_region_tokens"
        and event.limit_value == 2
        for event in region.limit_events
    )
    assert not region.alternatives


def test_parser_region_bound_is_explicit() -> None:
    tokens = _tokens(*(
        _identifier(f"word-{index}", "word") for index in range(257)
    ))
    result = parse_notation_tokens(tokens)
    assert result.limit_exceeded
    assert any(
        event.stage == "earley" and event.limit_name == "max_region_tokens"
        and event.limit_value == 256
        for event in result.limit_events
    )
    assert not result.alternatives
    assert len(result.unconsumed_token_ids) == 257

def test_complete_sppf_root_and_source_coverage_survive_limited_ast_projection() -> None:
    result = parse_notation_tokens(
        _tokens(_identifier("nacl", "NaCl")),
        max_alternatives=1,
    )

    assert result.root_node_id is not None
    assert result.root_node_id in result.root_node_ids
    assert set(result.partial_root_node_ids).issubset(result.root_node_ids)
    assert result.root_node_id not in result.partial_root_node_ids
    forest_by_id = {node.node_id: node for node in result.forest_nodes}
    complete_root = forest_by_id[result.root_node_id]
    assert complete_root.start == 0
    assert complete_root.end is not None and complete_root.end > complete_root.start
    assert any(
        alternative.root.start == complete_root.start
        and alternative.root.end == complete_root.end
        for alternative in result.alternatives
        if alternative.root_node_id == result.root_node_id
    )
    assert not result.unconsumed_token_ids
    assert result.complete_root_token_ids == ("nacl",)
    assert result.forest_nodes
    assert all(node.start is not None and node.end is not None for node in result.forest_nodes)
    assert result.limit_exceeded
    assert not any(event.stage == "earley" for event in result.limit_events)


def test_parse_diagnostics_separate_chart_work_from_materialization_truncation() -> None:
    result = parse_notation_tokens(
        _tokens(("nacl", "NaCl", "chemical_element_candidate")),
        max_alternatives=1,
    )

    assert not any(event.stage == "earley" for event in result.limit_events)
    assert result.earley_diagnostics.packed_forest_nodes_created > 0
    assert result.earley_diagnostics.packed_forest_alternatives_added > 0
    assert result.materialization_diagnostics.packed_nodes_expanded > 0
    assert result.materialization_diagnostics.derivation_combinations_examined > 0
    assert result.materialization_diagnostics.alternatives_truncated > 0
    assert (
        result.materialization_diagnostics.ast_alternatives_emitted
        == len(result.alternatives)
    )
    assert any(
        item.derivation_combinations_examined > 0
        for item in result.materialization_diagnostics.production_work
    )

def test_grammar_result_preserves_the_underlying_earley_limit() -> None:
    result = parse_notation_tokens(
        _tokens(_identifier("x", "x")),
        max_production_steps=1,
    )

    assert result.limit_exceeded
    assert any(
        event.stage == "earley" and event.limit_name == "max_steps"
        and event.limit_value == 1
        for event in result.limit_events
    )
