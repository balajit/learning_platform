from __future__ import annotations

from types import SimpleNamespace

import pytest
from lark import Lark

from learning_platform.pipeline.v1.specialists.notation_earley import (
    SD05_GRAMMAR_PRODUCTIONS,
    BoundedEarleyParser,
    EarleyParseResult,
    GrammarProduction,
    PackedAlternative,
    PackedForestNode,
    TokenLatticeEdge,
)
from learning_platform.pipeline.v1.specialists.notation_grammar import (
    GrammarToken,
    build_sd05_token_lattice,
    materialize_sd05_earley_result,
)
from learning_platform.pipeline.v1.specialists.notation_grammar import (
    parse_notation_tokens as _parse_notation_tokens,
)
from learning_platform.pipeline.v1.specialists.notation_grammar import (
    parse_notation_tokens_earley as _parse_notation_tokens_earley,
)


def parse_notation_tokens(source_tokens, **kwargs):
    kwargs.setdefault("admission_context", "document_root")
    return _parse_notation_tokens(source_tokens, **kwargs)


def parse_notation_tokens_earley(tokens, **kwargs):
    kwargs.setdefault("admission_context", "document_root")
    return _parse_notation_tokens_earley(tokens, **kwargs)


def _parser(*productions: tuple[str, str, tuple[str, ...]], **limits: int) -> BoundedEarleyParser:
    return BoundedEarleyParser(
        tuple(GrammarProduction(*production) for production in productions),
        **limits,
    )


def _node(result, symbol: str, start: int, end: int):
    return next(
        item for item in result.forest_nodes
        if (item.symbol, item.start, item.end) == (symbol, start, end)
    )


def test_earley_recognizes_left_recursive_expression_and_packs_ambiguity() -> None:
    parser = _parser(
        ("expr.add", "Expr", ("Expr", "@plus", "Expr")),
        ("expr.atom", "Expr", ("@identifier",)),
        ("content", "Content", ("Expr",)),
    )
    edges = (
        TokenLatticeEdge("a", 0, 1, ("identifier",)),
        TokenLatticeEdge("plus-1", 1, 2, ("plus",)),
        TokenLatticeEdge("b", 2, 3, ("identifier",)),
        TokenLatticeEdge("plus-2", 3, 4, ("plus",)),
        TokenLatticeEdge("c", 4, 5, ("identifier",)),
    )

    result = parser.parse(edges, input_size=5, start_symbol="Content")

    assert result.root_node_id == "symbol:Content:0:5"
    expression = _node(result, "Expr", 0, 5)
    assert len(expression.alternatives) == 2
    assert all(item.production_id == "expr.add" for item in expression.alternatives)


def test_earley_completion_indexes_only_states_waiting_for_the_symbol() -> None:
    productions = [
        ("content.expression", "Content", ("Expression",)),
        ("expression.identifier", "Expression", ("@identifier",)),
    ]
    # These unrelated root alternatives all create chart states at origin 0.
    # A completion for Expression must not scan them or charge them against
    # the bounded parser-work budget.
    productions.extend(
        (
            f"content.unrelated.{index}",
            "Content",
            (f"Unrelated{index}",),
        )
        for index in range(64)
    )
    parser = _parser(*productions, max_steps=100)

    result = parser.parse(
        (TokenLatticeEdge("x", 0, 1, ("identifier",)),),
        input_size=1,
        start_symbol="Content",
    )

    assert result.root_node_id == "symbol:Content:0:1"
    assert not result.limit_exceeded, (result.limit_name, result.steps)
    assert result.steps <= 100


def test_earley_preserves_lexical_alternatives_on_one_source_interval() -> None:
    parser = _parser(
        ("atom.identifier", "Atom", ("@identifier",)),
        ("atom.element", "Atom", ("@element",)),
        ("content", "Content", ("Atom",)),
    )
    result = parser.parse(
        (TokenLatticeEdge("in", 0, 1, ("identifier", "element")),),
        input_size=1,
        start_symbol="Content",
    )

    atom = _node(result, "Atom", 0, 1)
    assert {item.production_id for item in atom.alternatives} == {
        "atom.identifier",
        "atom.element",
    }


def test_earley_accepts_explicit_token_lattice_segmentations() -> None:
    parser = _parser(
        ("expr.juxtaposition", "Expr", ("Expr", "Expr")),
        ("expr.identifier", "Expr", ("@identifier",)),
        ("content", "Content", ("Expr",)),
    )
    edges = (
        TokenLatticeEdge("whole-xy", 0, 2, ("identifier",)),
        TokenLatticeEdge("x", 0, 1, ("identifier",)),
        TokenLatticeEdge("y", 1, 2, ("identifier",)),
    )

    result = parser.parse(edges, input_size=2, start_symbol="Content")

    expression = _node(result, "Expr", 0, 2)
    assert set(expression.token_ids) == {"whole-xy", "x", "y"}
    assert len(expression.alternatives) == 2
    assert {item.production_id for item in expression.alternatives} == {
        "expr.identifier",
        "expr.juxtaposition",
    }


def test_earley_reports_work_limit_without_claiming_a_complete_parse() -> None:
    parser = _parser(
        ("expr.add", "Expr", ("Expr", "@plus", "Expr")),
        ("expr.atom", "Expr", ("@identifier",)),
        ("content", "Content", ("Expr",)),
        max_steps=1,
    )
    result = parser.parse(
        (
            TokenLatticeEdge("a", 0, 1, ("identifier",)),
            TokenLatticeEdge("plus", 1, 2, ("plus",)),
            TokenLatticeEdge("b", 2, 3, ("identifier",)),
        ),
        input_size=3,
        start_symbol="Content",
    )

    assert result.limit_exceeded
    assert result.limit_name == "max_steps"
    assert result.limit_value == 1


def test_earley_reports_packed_alternative_limit() -> None:
    parser = _parser(
        ("atom.identifier", "Atom", ("@identifier",)),
        ("atom.element", "Atom", ("@element",)),
        ("content", "Content", ("Atom",)),
        max_alternatives_per_node=1,
    )
    result = parser.parse(
        (TokenLatticeEdge("in", 0, 1, ("identifier", "element")),),
        input_size=1,
        start_symbol="Content",
    )

    assert result.limit_exceeded
    assert result.limit_name == "max_alternatives_per_node"
    assert result.limit_value == 1


def test_earley_rejects_invalid_edges_and_epsilon_rules() -> None:
    with pytest.raises(ValueError, match="epsilon"):
        GrammarProduction("empty", "Expr", ())

    parser = _parser(("content", "Content", ("@identifier",)))
    with pytest.raises(ValueError, match="non-empty forward span"):
        TokenLatticeEdge("bad", 1, 1, ("identifier",))

    with pytest.raises(ValueError, match="exceeds input boundary"):
        parser.parse(
            (TokenLatticeEdge("too-long", 0, 2, ("identifier",)),),
            input_size=1,
            start_symbol="Content",
        )


def test_earley_is_deterministic_for_identical_source_lattice() -> None:
    parser = _parser(
        ("expr.add", "Expr", ("Expr", "@plus", "Expr")),
        ("expr.atom", "Expr", ("@identifier",)),
        ("content", "Content", ("Expr",)),
    )
    edges = (
        TokenLatticeEdge("a", 0, 1, ("identifier",)),
        TokenLatticeEdge("plus", 1, 2, ("plus",)),
        TokenLatticeEdge("b", 2, 3, ("identifier",)),
    )

    first = parser.parse(edges, input_size=3, start_symbol="Content")
    second = parser.parse(edges, input_size=3, start_symbol="Content")

    assert first == second



def test_earley_bounds_chart_states_and_forest_nodes() -> None:
    parser = _parser(
        ("content", "Content", ("Expr",)),
        ("expr.atom", "Expr", ("@identifier",)),
        max_chart_states=1,
    )
    chart_limited = parser.parse(
        (TokenLatticeEdge("x", 0, 1, ("identifier",)),),
        input_size=1,
        start_symbol="Content",
    )
    assert chart_limited.limit_exceeded
    assert chart_limited.limit_name == "max_chart_states"
    assert chart_limited.root_node_id is None

    forest_parser = _parser(
        ("content", "Content", ("@identifier",)),
        max_forest_nodes=1,
    )
    forest_limited = forest_parser.parse(
        (TokenLatticeEdge("x", 0, 1, ("identifier",)),),
        input_size=1,
        start_symbol="Content",
    )
    assert forest_limited.limit_exceeded
    assert forest_limited.limit_name == "max_forest_nodes"
    assert forest_limited.root_node_id is None


def test_earley_bounds_input_size_and_token_edge_count() -> None:
    parser = _parser(
        ("content", "Content", ("@identifier",)),
        max_input_size=1,
        max_token_edges=1,
    )
    input_limited = parser.parse(
        (TokenLatticeEdge("x", 0, 1, ("identifier",)),),
        input_size=2,
        start_symbol="Content",
    )
    assert input_limited.limit_name == "max_input_size"

    edges_limited = parser.parse(
        (
            TokenLatticeEdge("x", 0, 1, ("identifier",)),
            TokenLatticeEdge("x-alt", 0, 1, ("identifier",)),
        ),
        input_size=1,
        start_symbol="Content",
    )
    assert edges_limited.limit_name == "max_token_edges"


def test_earley_retains_token_text_and_source_order_on_terminal_nodes() -> None:
    parser = _parser(("content", "Content", ("@identifier",)))
    result = parser.parse(
        (
            TokenLatticeEdge(
                "x", 0, 1, ("identifier",), source_order=(4, 2),
                text="x", attributes=(("evidence_id", "e1"),),
            ),
        ),
        input_size=1,
        start_symbol="Content",
    )
    terminal = next(node for node in result.forest_nodes if node.terminal_kind == "identifier")
    assert dict(terminal.attributes) == {
        "evidence_id": "e1",
        "source_order": "4,2",
        "text": "x",
    }
    assert terminal.token_ids == ("x",)
    root = _node(result, "Content", 0, 1)
    assert root.token_ids == ("x",)



def test_lark_reference_prototype_and_bounded_earley_agree_on_ambiguity() -> None:
    reference = Lark(
        r"""
        ?start: expr
        ?expr: expr PLUS expr -> add
             | IDENT -> atom
        PLUS: "+"
        IDENT: /[a-z]/
        """,
        parser="earley",
        ambiguity="explicit",
    )
    reference_tree = reference.parse("a+b+c")
    assert reference_tree.data == "_ambig"
    assert len(reference_tree.children) == 2

    bounded = _parser(
        ("expr.add", "Expr", ("Expr", "@plus", "Expr")),
        ("expr.atom", "Expr", ("@identifier",)),
        ("content", "Content", ("Expr",)),
    )
    result = bounded.parse(
        (
            TokenLatticeEdge("a", 0, 1, ("identifier",)),
            TokenLatticeEdge("plus-1", 1, 2, ("plus",)),
            TokenLatticeEdge("b", 2, 3, ("identifier",)),
            TokenLatticeEdge("plus-2", 3, 4, ("plus",)),
            TokenLatticeEdge("c", 4, 5, ("identifier",)),
        ),
        input_size=5,
        start_symbol="Content",
    )
    expression = _node(result, "Expr", 0, 5)
    assert len(expression.alternatives) == len(reference_tree.children)



def _sd05_parser() -> BoundedEarleyParser:
    return BoundedEarleyParser(
        SD05_GRAMMAR_PRODUCTIONS,
        max_steps=50_000,
        max_chart_states=20_000,
        max_forest_nodes=20_000,
    )


def test_sd05_grammar_composes_relation_additive_and_power_expressions() -> None:
    result = _sd05_parser().parse(
        (
            TokenLatticeEdge("x", 0, 1, ("identifier", "identifier_adjacent"), text="x"),
            TokenLatticeEdge("eq", 1, 2, ("relation",), text="="),
            TokenLatticeEdge("y", 2, 3, ("identifier", "identifier_adjacent"), text="y"),
            TokenLatticeEdge("plus", 3, 4, ("additive",), text="+"),
            TokenLatticeEdge("two", 4, 5, ("number",), text="2"),
        ),
        input_size=5,
        start_symbol="Content",
    )

    assert result.root_node_id == "symbol:Content:0:5"
    assert any(
        alternative.production_id == "sd05.relation.binary.v1"
        for node in result.forest_nodes
        for alternative in node.alternatives
    )
    assert any(
        alternative.production_id == "sd05.expression.additive.binary.v1"
        for node in result.forest_nodes
        for alternative in node.alternatives
    )


def test_sd05_grammar_retains_function_name_identifier_ambiguity() -> None:
    result = _sd05_parser().parse(
        (
            TokenLatticeEdge("sin", 0, 1, ("function_name", "identifier"), text="sin"),
            TokenLatticeEdge("open", 1, 2, ("open_paren",), text="("),
            TokenLatticeEdge("x", 2, 3, ("identifier",), text="x"),
            TokenLatticeEdge("close", 3, 4, ("close_paren",), text=")"),
        ),
        input_size=4,
        start_symbol="Content",
    )

    primary = _node(result, "Primary", 0, 4)
    assert {
        alternative.production_id for alternative in primary.alternatives
    } == {
        "sd05.function.application.v1",
        "sd05.function.application.ambiguous.v1",
        "notation.function.application.prime.v1",
    }


def test_sd05_grammar_composes_quantity_and_chemistry_reaction_families() -> None:
    quantity = _sd05_parser().parse(
        (
            TokenLatticeEdge("twelve", 0, 1, ("number",), text="12"),
            TokenLatticeEdge("kg", 1, 2, ("unit",), text="kg"),
        ),
        input_size=2,
        start_symbol="Content",
    )
    assert quantity.root_node_id == "symbol:Content:0:2"
    assert any(
        alternative.production_id == "sd05.quantity.numeric_unit.v1"
        for node in quantity.forest_nodes
        for alternative in node.alternatives
    )

    reaction = _sd05_parser().parse(
        (
            TokenLatticeEdge("hydrogen", 0, 1, ("chemical_element_adjacent",), text="H"),
            TokenLatticeEdge("plus", 1, 2, ("additive", "participant_separator"), text="+"),
            TokenLatticeEdge("oxygen", 2, 3, ("chemical_element_adjacent",), text="O"),
            TokenLatticeEdge("arrow", 3, 4, ("reaction_arrow",), text="->"),
            TokenLatticeEdge("water_h", 4, 5, ("chemical_element_adjacent",), text="H"),
            TokenLatticeEdge("water_o", 5, 6, ("chemical_element_adjacent",), text="O"),
        ),
        input_size=6,
        start_symbol="Content",
    )
    assert reaction.root_node_id == "symbol:Content:0:6"
    assert any(
        alternative.production_id == "sd05.chemistry.reaction_arrow.v1"
        for node in reaction.forest_nodes
        for alternative in node.alternatives
    )


def test_sd05_grammar_composes_integral_bounds_body_and_differential() -> None:
    result = _sd05_parser().parse(
        (
            TokenLatticeEdge("integral", 0, 1, ("integral",), text="∫"),
            TokenLatticeEdge("lower", 1, 2, ("lower_marker",), text="_"),
            TokenLatticeEdge("zero", 2, 3, ("number",), text="0"),
            TokenLatticeEdge("upper", 3, 4, ("upper_marker",), text="^"),
            TokenLatticeEdge("t", 4, 5, ("identifier",), text="t"),
            TokenLatticeEdge("body", 5, 6, ("identifier",), text="f"),
            TokenLatticeEdge("dt", 6, 7, ("differential",), text="dt"),
        ),
        input_size=7,
        start_symbol="Content",
    )
    assert result.root_node_id == "symbol:Content:0:7"
    content_node = next(
        node for node in result.forest_nodes
        if node.symbol == "Content" and node.start == 0 and node.end == 7
    )
    calculus_node = next(
        node for node in result.forest_nodes
        if node.symbol == "CalculusExpression" and node.start == 0 and node.end == 7
    )
    assert any(
        alternative.child_node_ids == (calculus_node.node_id,)
        for alternative in content_node.alternatives
    )
    assert any(
        alternative.production_id == "sd05.calculus.integral_application.v1"
        for node in result.forest_nodes
        for alternative in node.alternatives
    )



def test_earley_can_stop_after_a_complete_full_span_for_maximal_adapters() -> None:
    parser = _parser(("content", "Content", ("@identifier",)))
    edges = (
        TokenLatticeEdge("whole", 0, 2, ("identifier",)),
        TokenLatticeEdge("tail", 1, 2, ("identifier",)),
    )

    all_intervals = parser.parse(
        edges,
        input_size=2,
        start_symbol="Content",
        start_positions=(0, 1),
    )
    maximal_only = parser.parse(
        edges,
        input_size=2,
        start_symbol="Content",
        start_positions=(0, 1),
        stop_after_full_span=True,
    )

    assert all_intervals.root_node_ids == (
        "symbol:Content:0:2",
        "symbol:Content:1:2",
    )
    assert maximal_only.root_node_ids == ("symbol:Content:0:2",)


def test_earley_returns_all_complete_candidate_intervals_in_source_order() -> None:
    parser = _parser(
        ("content", "Content", ("@identifier",)),
    )
    result = parser.parse(
        (
            TokenLatticeEdge("x", 0, 1, ("identifier",)),
            TokenLatticeEdge("prose", 1, 2, ("prose",)),
            TokenLatticeEdge("y", 2, 3, ("identifier",)),
        ),
        input_size=3,
        start_symbol="Content",
        start_positions=(0, 2),
    )

    assert result.root_node_id is None
    assert result.root_node_ids == (
        "symbol:Content:0:1",
        "symbol:Content:2:3",
    )



def test_sd05_adapter_preserves_lexical_alternatives_and_script_evidence() -> None:
    token = GrammarToken(
        token_id="In",
        text="In",
        kinds=("identifier_candidate", "chemical_element_candidate"),
        source_order=(7, 2),
        script_position_evidence_ids=("script-evidence-1",),
        script_position_measurement_status="unqualified",
    )
    edges = build_sd05_token_lattice((token,))

    assert len(edges) == 1
    assert set(edges[0].kinds) == {"identifier", "identifier_adjacent", "chemical_element_adjacent"}
    assert edges[0].source_order == (7, 2)
    assert dict(edges[0].attributes)["script_position_evidence_ids"] == "script-evidence-1"
    assert dict(edges[0].attributes)["script_position_measurement_status"] == "unqualified"


def test_sd05_adapter_parses_relation_with_compositional_arithmetic() -> None:
    tokens = (
        GrammarToken("x", "x", ("identifier_candidate",), source_order=(0,)),
        GrammarToken("eq", "=", ("operator_candidate",), source_order=(1,), gap_before=True),
        GrammarToken("y", "y", ("identifier_candidate",), source_order=(2,), gap_before=True),
        GrammarToken("plus", "+", ("operator_candidate",), source_order=(3,), gap_before=True),
        GrammarToken("two", "2", ("number_candidate",), source_order=(4,), gap_before=True),
    )

    result = parse_notation_tokens_earley(tokens)

    assert result.root_node_id == "symbol:Content:0:5"
    assert "symbol:Content:0:5" in result.root_node_ids
    assert any(
        alternative.production_id == "sd05.equation.equality.v1"
        for node in result.forest_nodes
        for alternative in node.alternatives
    )


def test_sd05_adapter_does_not_juxtapose_across_prose_whitespace() -> None:
    tokens = (
        GrammarToken("x", "x", ("identifier_candidate",), source_order=(0,)),
        GrammarToken("y", "y", ("identifier_candidate",), source_order=(1,), gap_before=True),
    )

    result = parse_notation_tokens_earley(tokens)

    assert "symbol:Content:0:2" not in result.root_node_ids
    assert "symbol:Content:0:1" in result.root_node_ids
    assert "symbol:Content:1:2" in result.root_node_ids


def test_sd05_adapter_reports_lexical_alternative_overflow() -> None:
    token = GrammarToken(
        "ambiguous",
        "x",
        (
            "number_candidate",
            "identifier_candidate",
            "single_symbol_candidate",
            "unit_candidate",
            "function_name_candidate",
            "chemical_element_candidate",
            "chemical_symbol_sequence_candidate",
            "differential_candidate",
            "script_character_candidate",
        ),
    )

    result = parse_notation_tokens_earley((token,))

    assert result.limit_exceeded
    assert result.limit_name == "max_lexical_alternatives"



def test_sd05_materializer_emits_grammar_result_and_packed_forest() -> None:
    tokens = (
        GrammarToken("x", "x", ("identifier_candidate",), source_order=(0,)),
        GrammarToken("eq", "=", ("operator_candidate",), source_order=(1,), gap_before=True),
        GrammarToken("y", "y", ("identifier_candidate",), source_order=(2,), gap_before=True),
        GrammarToken("plus", "+", ("operator_candidate",), source_order=(3,), gap_before=True),
        GrammarToken("two", "2", ("number_candidate",), source_order=(4,), gap_before=True),
    )
    earley = parse_notation_tokens_earley(tokens)
    result = materialize_sd05_earley_result(
        earley, tokens, admission_context="document_root"
    )

    assert not result.limit_exceeded
    assert result.unconsumed_token_ids == ()
    assert result.alternatives
    assert any(
        "sd05.equation.equality.v1" in item.production_ids
        and "sd05.expression.additive.binary.v1" in item.production_ids
        for item in result.alternatives
    )
    assert all(item.root_node_id.startswith("symbol:Content:") for item in result.alternatives)
    assert result.forest_nodes


def test_sd05_materializer_preserves_ambiguous_function_application_trees() -> None:
    tokens = (
        GrammarToken("sin", "sin", ("function_name_candidate", "identifier_candidate"), source_order=(0,)),
        GrammarToken("open", "(", ("delimiter_candidate",), source_order=(1,)),
        GrammarToken("x", "x", ("identifier_candidate",), source_order=(2,)),
        GrammarToken("close", ")", ("delimiter_candidate",), source_order=(3,)),
    )
    result = materialize_sd05_earley_result(
        parse_notation_tokens_earley(tokens),
        tokens,
        admission_context="document_root",
    )

    applications = [
        item for item in result.alternatives
        if item.token_ids == ("sin", "open", "x", "close")
        and any(pid.startswith("sd05.function.application") for pid in item.production_ids)
    ]
    assert len(applications) == 2
    assert len({item.production_ids for item in applications}) == 2


def test_sd05_materializer_filters_unstructured_identifier_asts_but_keeps_partial_roots() -> None:
    tokens = (
        GrammarToken(
            "word-a", "alpha", ("identifier_candidate",), source_order=(0,),
            source_observation_ids=("a" * 64,),
        ),
        GrammarToken(
            "word-b", "beta", ("identifier_candidate",), source_order=(1,),
            gap_before=True, source_observation_ids=("b" * 64,),
        ),
    )
    result = materialize_sd05_earley_result(
        parse_notation_tokens_earley(tokens),
        tokens,
        admission_context="document_root",
    )

    assert result.alternatives == ()
    assert result.unconsumed_token_ids == ()
    assert len(result.partial_root_node_ids) == 2
    assert set(result.partial_root_token_ids) == {"word-a", "word-b"}
    assert result.forest_only_token_ids == ()


def test_missing_sppf_child_is_explicit_incomplete_source_coverage() -> None:
    token = GrammarToken(
        "a" * 64, "3", ("number_candidate",), source_order=(0,),
        source_observation_ids=("b" * 64,),
    )
    root = PackedForestNode(
        node_id="root",
        symbol="Content",
        start=0,
        end=1,
        token_ids=(token.token_id,),
        alternatives=(PackedAlternative(
            "sd05.content.expression.v1", ("missing-expression",),
        ),),
    )
    earley = EarleyParseResult(
        root_node_id="root",
        root_node_ids=("root",),
        forest_nodes=(root,),
        steps=0,
        admission_context="document_root",
    )

    result = materialize_sd05_earley_result(
        earley, (token,), admission_context="document_root"
    )

    assert result.alternatives == ()
    assert result.root_node_id is None
    assert result.partial_root_node_ids == ("root",)
    assert result.materialization_diagnostics.invalid_forest_references > 0
    assert "root" in result.materialization_diagnostics.incomplete_node_ids
    assert result.forest_nodes


def test_active_sppf_cycle_keeps_an_independent_valid_derivation() -> None:
    first = GrammarToken(
        "a" * 64, "1", ("number_candidate",), source_order=(0,),
        source_observation_ids=("b" * 64,),
    )
    plus = GrammarToken(
        "c" * 64, "+", ("operator_candidate",), source_order=(1,),
        source_observation_ids=("d" * 64,),
    )
    second = GrammarToken(
        "e" * 64, "2", ("number_candidate",), source_order=(2,),
        source_observation_ids=("f" * 64,),
    )

    def number_branch(prefix: str, token: GrammarToken, start: int) -> tuple[PackedForestNode, ...]:
        terminal_id = f"{prefix}-terminal"
        primary_id = f"{prefix}-primary"
        postfix_id = f"{prefix}-postfix"
        unary_id = f"{prefix}-unary"
        power_id = f"{prefix}-power"
        multiplicative_id = f"{prefix}-multiplicative"
        additive_id = f"{prefix}-additive"
        end = start + 1
        return (
            PackedForestNode(terminal_id, "@number", start, end, (token.token_id,), (), "number"),
            PackedForestNode(primary_id, "Primary", start, end, (token.token_id,), (
                PackedAlternative("sd05.primary.number.v1", (terminal_id,)),
            )),
            PackedForestNode(postfix_id, "Postfix", start, end, (token.token_id,), (
                PackedAlternative("sd05.expression.postfix.primary.v1", (primary_id,)),
            )),
            PackedForestNode(unary_id, "Unary", start, end, (token.token_id,), (
                PackedAlternative("sd05.expression.unary.postfix.v1", (postfix_id,)),
            )),
            PackedForestNode(power_id, "Power", start, end, (token.token_id,), (
                PackedAlternative("sd05.expression.power.unary.v1", (unary_id,)),
            )),
            PackedForestNode(multiplicative_id, "Multiplicative", start, end, (token.token_id,), (
                PackedAlternative("sd05.expression.multiplicative.power.v1", (power_id,)),
            )),
            PackedForestNode(additive_id, "Additive", start, end, (token.token_id,), (
                PackedAlternative("sd05.expression.additive.term.v1", (multiplicative_id,)),
            )),
        )

    left_branch = number_branch("left", first, 0)
    right_branch = number_branch("right", second, 2)
    plus_node = PackedForestNode(
        "plus-terminal", "@additive", 1, 2, (plus.token_id,), (), "additive"
    )
    additive_root = PackedForestNode(
        "recursive-additive",
        "Additive",
        0,
        3,
        (first.token_id, plus.token_id, second.token_id),
        (
            PackedAlternative(
                "sd05.expression.additive.binary.v1",
                ("recursive-additive", "plus-terminal", "right-multiplicative"),
            ),
            PackedAlternative(
                "sd05.expression.additive.binary.v1",
                ("left-additive", "plus-terminal", "right-multiplicative"),
            ),
        ),
    )
    expression = PackedForestNode(
        "expression", "Expression", 0, 3,
        (first.token_id, plus.token_id, second.token_id),
        (PackedAlternative("sd05.expression.additive.v1", ("recursive-additive",)),),
    )
    root = PackedForestNode(
        "root", "Content", 0, 3,
        (first.token_id, plus.token_id, second.token_id),
        (PackedAlternative("sd05.content.expression.v1", ("expression",)),),
    )
    forest = (
        root, expression, additive_root, *left_branch, *right_branch, plus_node,
    )
    tokens = (first, plus, second)
    earley = EarleyParseResult(
        root_node_id="root",
        root_node_ids=("root",),
        forest_nodes=forest,
        steps=0,
        admission_context="document_root",
    )

    result = materialize_sd05_earley_result(
        earley, tokens, admission_context="document_root"
    )

    assert result.alternatives
    assert all(not alternative.complete for alternative in result.alternatives)
    assert result.root_node_id is None
    assert result.materialization_diagnostics.active_cycle_encounters > 0
    assert result.materialization_diagnostics.invalid_forest_references == 0
    assert set(result.partial_root_token_ids) == {
        first.token_id, plus.token_id, second.token_id,
    }



def test_sd05_grammar_production_ids_are_unique_and_metadata_is_explicit() -> None:
    production_ids = [item.production_id for item in SD05_GRAMMAR_PRODUCTIONS]
    assert len(production_ids) == len(set(production_ids))
    assert all(item.node_kind and item.family and item.profile_id for item in SD05_GRAMMAR_PRODUCTIONS)

    structural_signatures = [
        (
            item.lhs,
            item.rhs,
            item.node_kind,
            item.family,
            item.profile_id,
            tuple(
                (key, value) for key, value in item.attributes
                if key != "production_aliases"
            ),
        )
        for item in SD05_GRAMMAR_PRODUCTIONS
    ]
    assert len(structural_signatures) == len(set(structural_signatures))
    aliases = {
        alias
        for item in SD05_GRAMMAR_PRODUCTIONS
        for key, value in item.attributes
        if key == "production_aliases"
        for alias in value.split(",")
        if alias
    }
    assert {
        "sd05.calculus.derivative_ratio.identifier.v2",
        "sd05.calculus.derivative_ratio.identifier.v1",
        "sd05.calculus.derivative_ratio.expanded.v3",
        "sd05.chemistry.reaction_side.coefficient.v1",
        "sd05.chemistry.reaction_side.phase.v1",
        "sd05.array.separated_entries.evidence.contract.v1",
        "sd05.array.separated_entries.bracket.evidence.contract.v1",
        "sd05.expression.indexed_radical.evidence.v1",
        "sd05.sets_logic.quantifier.application.v1",
        "sd05.system.comma_separated_relations.unbraced.evidence.contract.v1",
        "sd05.expression.unary.power_precedence.v1",
    }.issubset(aliases)


def test_public_parser_uses_earley_forest_and_preserves_ambiguity() -> None:
    tokens = (
        GrammarToken("sin", "sin", ("identifier_candidate",), (0,)),
        GrammarToken("open", "(", ("delimiter_candidate",), (1,)),
        GrammarToken("x", "x", ("identifier_candidate",), (2,)),
        GrammarToken("close", ")", ("delimiter_candidate",), (3,)),
    )
    source = tuple(
        SimpleNamespace(
            token_id=token.token_id,
            text=token.text,
            alternatives=tuple(
                SimpleNamespace(kind=kind) for kind in token.kinds
            ),
            source_order_start=token.source_order,
            source_observation_ids=(f"{token.source_order[0] + 1:064x}",),
            script_vertical_role=None,
            script_position_evidence_ids=(),
            script_position_measurement_status="unavailable",
        )
        for token in tokens
    )
    result = parse_notation_tokens(source)

    assert result.forest_nodes
    assert result.alternatives
    assert any(
        item.production_id.startswith("sd05.function.application")
        for node in result.forest_nodes
        for item in node.alternatives
    )
    assert any(item.token_ids == ("sin", "open", "x", "close") for item in result.alternatives)
    assert not result.limit_exceeded


def test_earley_integral_waits_for_differential_term_after_body() -> None:
    tokens = (
        GrammarToken("integral", "∫", ("operator_candidate",), (0,)),
        GrammarToken("lower", "_", ("operator_candidate",), (1,)),
        GrammarToken("zero", "0", ("number_candidate",), (2,)),
        GrammarToken("upper", "^", ("operator_candidate",), (3,)),
        GrammarToken("one", "1", ("number_candidate",), (4,)),
        GrammarToken("body", "x", ("identifier_candidate",), (5,)),
        GrammarToken("differential", "dx", ("differential_candidate",), (6,)),
    )
    result = parse_notation_tokens_earley(tokens)
    symbols = {
        (node.symbol, node.start, node.end)
        for node in result.forest_nodes
    }

    assert ("IntegralOperator", 0, 1) in symbols
    assert ("IntegralBounds", 1, 5) in symbols
    assert ("IntegralBody", 5, 6) in symbols
    assert ("DifferentialAtom", 6, 8) in symbols
    assert ("DifferentialAttachment", 6, 8) in symbols
    assert ("CalculusExpression", 0, 8) in symbols
    assert ("DifferentialTerm", 5, 8) not in symbols
    assert not result.limit_exceeded


def test_earley_differential_term_accepts_composed_function_body() -> None:
    tokens = (
        GrammarToken("sin", "sin", ("identifier_candidate",), (0,)),
        GrammarToken("open", "(", ("delimiter_candidate",), (1,)),
        GrammarToken("x", "x", ("identifier_candidate",), (2,)),
        GrammarToken("power", "^", ("operator_candidate",), (3,)),
        GrammarToken("two", "2", ("number_candidate",), (4,)),
        GrammarToken("close", ")", ("delimiter_candidate",), (5,)),
        GrammarToken("dx", "dx", ("differential_candidate",), (6,)),
    )
    result = parse_notation_tokens_earley(tokens)
    symbols = {
        (node.symbol, node.start, node.end)
        for node in result.forest_nodes
    }

    assert ("DifferentialAtom", 8, 10) in symbols
    assert ("DifferentialTerm", 0, 10) in symbols
    assert not result.limit_exceeded


def test_earley_integral_context_accepts_composed_function_differential_body() -> None:
    tokens = (
        GrammarToken("integral", "∫", ("operator_candidate",), (0,)),
        GrammarToken("lower", "_", ("operator_candidate",), (1,)),
        GrammarToken("zero", "0", ("number_candidate",), (2,)),
        GrammarToken("upper", "^", ("operator_candidate",), (3,)),
        GrammarToken("one", "1", ("number_candidate",), (4,)),
        GrammarToken("sin", "sin", ("identifier_candidate",), (5,)),
        GrammarToken("open", "(", ("delimiter_candidate",), (6,)),
        GrammarToken("x", "x", ("identifier_candidate",), (7,)),
        GrammarToken("power", "^", ("operator_candidate",), (8,)),
        GrammarToken("two", "2", ("number_candidate",), (9,)),
        GrammarToken("close", ")", ("delimiter_candidate",), (10,)),
        GrammarToken("dx", "dx", ("differential_candidate",), (11,)),
    )
    edges = build_sd05_token_lattice(tokens)
    input_size = sum(len(token.text) for token in tokens)
    parser = BoundedEarleyParser(SD05_GRAMMAR_PRODUCTIONS)
    result = parser.parse(
        edges,
        input_size=input_size,
        start_symbol="CalculusExpression",
        start_positions=(0,),
    )

    assert result.root_node_id == f"symbol:CalculusExpression:0:{input_size}"
    assert any(
        node.symbol == "IntegralBody" and node.start == 5 and node.end == input_size - 2
        for node in result.forest_nodes
    )
    assert any(
        node.symbol == "DifferentialAttachment"
        and node.start == input_size - 2 and node.end == input_size
        for node in result.forest_nodes
    )
    assert not result.limit_exceeded

def test_earley_reports_work_counters_and_production_attribution() -> None:
    parser = _parser(
        ("content.expression", "Content", ("Expression",)),
        ("expression.identifier", "Expression", ("@identifier",)),
    )
    result = parser.parse(
        (
            TokenLatticeEdge("identifier", 0, 1, ("identifier",)),
            TokenLatticeEdge("unmatched-number", 0, 1, ("number",)),
        ),
        input_size=1,
        start_symbol="Content",
    )

    diagnostics = result.diagnostics
    assert diagnostics.predicted_states == 1
    assert diagnostics.scanned_lexical_edges == 2
    assert diagnostics.new_state_paths == 4
    assert diagnostics.completion_attempts == 2
    assert diagnostics.completion_waiters_processed == 1
    assert diagnostics.duplicate_states_reused == 0
    assert diagnostics.duplicate_paths_rejected == 0
    assert diagnostics.packed_forest_nodes_created == 3
    assert diagnostics.packed_forest_alternatives_added == 2

    by_production = {
        item.production_id: item for item in diagnostics.production_work
    }
    expression = by_production["expression.identifier"]
    assert expression.predicted_states == 1
    assert expression.scanned_lexical_edges == 2
    assert expression.new_state_paths == 2
    assert expression.completion_attempts == 1
    assert expression.packed_forest_nodes_created == 2
    assert expression.packed_forest_alternatives_added == 1

    content = by_production["content.expression"]
    assert content.new_state_paths == 2
    assert content.completion_attempts == 1
    assert content.completion_waiters_processed == 1
    assert content.packed_forest_nodes_created == 1
    assert content.packed_forest_alternatives_added == 1


def test_earley_diagnostics_count_reused_states_and_rejected_paths() -> None:
    parser = _parser(
        ("content.expression.first", "Content", ("Expression",)),
        ("content.expression.second", "Content", ("Expression",)),
        ("expression.identifier", "Expression", ("@identifier",)),
    )
    result = parser.parse(
        (TokenLatticeEdge("x", 0, 1, ("identifier",)),),
        input_size=1,
        start_symbol="Content",
    )

    assert result.diagnostics.duplicate_states_reused >= 1
    assert result.diagnostics.duplicate_paths_rejected >= 1

def test_earley_limit_result_retains_diagnostics_without_counting_rejected_paths() -> None:
    parser = _parser(
        ("content.identifier", "Content", ("@identifier",)),
        max_steps=1,
    )
    result = parser.parse(
        (TokenLatticeEdge("x", 0, 1, ("identifier",)),),
        input_size=1,
        start_symbol="Content",
    )

    assert result.limit_exceeded
    assert result.limit_name == "max_steps"
    assert result.diagnostics.scanned_lexical_edges == 1
    assert result.diagnostics.packed_forest_nodes_created == 1
    # The scanner's next path is rejected by max_steps before it is accepted.
    assert result.diagnostics.new_state_paths == 1
