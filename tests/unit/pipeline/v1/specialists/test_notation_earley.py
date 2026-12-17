from __future__ import annotations

import pytest

from learning_platform.pipeline.v1.specialists.notation_earley import (
    BoundedEarleyParser,
    GrammarProduction,
    TokenLatticeEdge,
)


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
