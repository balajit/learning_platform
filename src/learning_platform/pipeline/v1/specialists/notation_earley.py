"""Bounded Earley chart parser and shared packed parse forest primitives.

This module is grammar-agnostic. SD-05 productions are supplied as a CFG and
lexical interpretations are supplied as token-lattice edges. It does not infer
mathematical meaning or manufacture source/geometry evidence.
"""
from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Iterable


@dataclass(frozen=True)
class GrammarProduction:
    """One context-free production; terminals are written as @kind."""

    production_id: str
    lhs: str
    rhs: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.production_id or not self.lhs:
            raise ValueError("production ID and left-hand side are required")
        if not self.rhs:
            raise ValueError("epsilon productions are not supported by this bounded engine")
        if any(not symbol for symbol in self.rhs):
            raise ValueError("grammar symbols must be non-empty")


@dataclass(frozen=True)
class TokenLatticeEdge:
    """A lexical interpretation over a half-open source-boundary interval."""

    token_id: str
    start: int
    end: int
    kinds: tuple[str, ...]
    source_order: tuple[int, ...] = ()
    attributes: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        if not self.token_id:
            raise ValueError("token ID is required")
        if self.start < 0 or self.end <= self.start:
            raise ValueError("token-lattice edges must have a non-empty forward span")
        if not self.kinds or any(not kind for kind in self.kinds):
            raise ValueError("each token-lattice edge needs at least one lexical kind")


@dataclass(frozen=True)
class PackedAlternative:
    production_id: str
    child_node_ids: tuple[str, ...]


@dataclass(frozen=True)
class PackedForestNode:
    node_id: str
    symbol: str
    start: int
    end: int
    token_ids: tuple[str, ...]
    alternatives: tuple[PackedAlternative, ...]
    terminal_kind: str | None = None
    attributes: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class EarleyParseResult:
    root_node_id: str | None
    forest_nodes: tuple[PackedForestNode, ...]
    steps: int
    limit_exceeded: bool = False
    limit_name: str | None = None
    limit_value: int | None = None


@dataclass
class _MutableForestNode:
    node_id: str
    symbol: str
    start: int
    end: int
    token_ids: tuple[str, ...] = ()
    terminal_kind: str | None = None
    attributes: tuple[tuple[str, str], ...] = ()
    alternatives: list[PackedAlternative] = field(default_factory=list)
    alternative_keys: set[tuple[str, tuple[str, ...]]] = field(default_factory=set)


@dataclass
class _ChartState:
    production_index: int
    dot: int
    origin: int
    paths: list[tuple[str, ...]] = field(default_factory=list)
    path_keys: set[tuple[str, ...]] = field(default_factory=set)


class _LimitReached(Exception):
    def __init__(self, name: str, value: int) -> None:
        super().__init__(name)
        self.name = name
        self.value = value


class BoundedEarleyParser:
    """Earley recognizer with a bounded shared packed parse forest.

    input_size is the number of source boundaries. A lexical edge may span
    multiple boundaries, allowing explicit alternate segmentations without
    rewriting the underlying source. Every chart state and packed alternative
    is bounded before it is added.
    """

    def __init__(
        self,
        productions: Iterable[GrammarProduction],
        *,
        max_steps: int = 20_000,
        max_alternatives_per_state: int = 16,
        max_alternatives_per_node: int = 32,
    ) -> None:
        self.productions = tuple(productions)
        if not self.productions:
            raise ValueError("at least one grammar production is required")
        if min(max_steps, max_alternatives_per_state, max_alternatives_per_node) < 1:
            raise ValueError("Earley parser resource limits must be positive")
        self.max_steps = max_steps
        self.max_alternatives_per_state = max_alternatives_per_state
        self.max_alternatives_per_node = max_alternatives_per_node
        by_lhs: dict[str, list[int]] = defaultdict(list)
        for index, production in enumerate(self.productions):
            by_lhs[production.lhs].append(index)
        self._by_lhs = {key: tuple(value) for key, value in by_lhs.items()}

    def parse(
        self,
        token_edges: Iterable[TokenLatticeEdge],
        *,
        input_size: int,
        start_symbol: str,
    ) -> EarleyParseResult:
        if input_size < 1:
            raise ValueError("input_size must be positive")
        if start_symbol not in self._by_lhs:
            raise ValueError(f"unknown grammar start symbol: {start_symbol}")

        edges = tuple(token_edges)
        by_start: dict[int, list[tuple[int, TokenLatticeEdge, str]]] = defaultdict(list)
        for edge_index, edge in enumerate(edges):
            if edge.end > input_size:
                raise ValueError("token-lattice edge exceeds input boundary")
            for kind in edge.kinds:
                by_start[edge.start].append((edge_index, edge, kind))

        charts: list[dict[tuple[int, int, int], _ChartState]] = [
            {} for _ in range(input_size + 1)
        ]
        queues: list[deque[tuple[tuple[int, int, int], tuple[str, ...]]]] = [
            deque() for _ in range(input_size + 1)
        ]
        forest: dict[str, _MutableForestNode] = {}
        steps = 0

        def add_state(
            position: int,
            production_index: int,
            dot: int,
            origin: int,
            path: tuple[str, ...],
        ) -> None:
            key = (production_index, dot, origin)
            state = charts[position].get(key)
            if state is None:
                state = _ChartState(production_index, dot, origin)
                charts[position][key] = state
            if path in state.path_keys:
                return
            if len(state.paths) >= self.max_alternatives_per_state:
                raise _LimitReached(
                    "max_alternatives_per_state",
                    self.max_alternatives_per_state,
                )
            state.path_keys.add(path)
            state.paths.append(path)
            queues[position].append((key, path))

        def terminal_node(
            edge_index: int,
            edge: TokenLatticeEdge,
            kind: str,
        ) -> str:
            node_id = f"terminal:{kind}:{edge.start}:{edge.end}:{edge_index}"
            if node_id not in forest:
                forest[node_id] = _MutableForestNode(
                    node_id=node_id,
                    symbol=f"@{kind}",
                    start=edge.start,
                    end=edge.end,
                    token_ids=(edge.token_id,),
                    terminal_kind=kind,
                    attributes=edge.attributes,
                )
            return node_id

        def completed_node(
            production: GrammarProduction,
            origin: int,
            position: int,
            children: tuple[str, ...],
        ) -> tuple[str, bool]:
            node_id = f"symbol:{production.lhs}:{origin}:{position}"
            node = forest.get(node_id)
            is_new = node is None
            if node is None:
                node = _MutableForestNode(
                    node_id=node_id,
                    symbol=production.lhs,
                    start=origin,
                    end=position,
                )
                forest[node_id] = node
            key = (production.production_id, children)
            if key not in node.alternative_keys:
                if len(node.alternatives) >= self.max_alternatives_per_node:
                    raise _LimitReached(
                        "max_alternatives_per_node",
                        self.max_alternatives_per_node,
                    )
                node.alternative_keys.add(key)
                node.alternatives.append(
                    PackedAlternative(production.production_id, children)
                )
            return node_id, is_new

        for production_index in self._by_lhs[start_symbol]:
            add_state(0, production_index, 0, 0, ())

        try:
            for position in range(input_size + 1):
                queue = queues[position]
                while queue:
                    state_key, path = queue.popleft()
                    steps += 1
                    if steps > self.max_steps:
                        raise _LimitReached("max_steps", self.max_steps)
                    production_index, dot, origin = state_key
                    production = self.productions[production_index]

                    if dot == len(production.rhs):
                        node_id, is_new = completed_node(
                            production, origin, position, path
                        )
                        if not is_new:
                            continue
                        for waiting_key, waiting_state in tuple(charts[origin].items()):
                            waiting_production = self.productions[waiting_key[0]]
                            waiting_dot = waiting_key[1]
                            if (
                                waiting_dot < len(waiting_production.rhs)
                                and waiting_production.rhs[waiting_dot] == production.lhs
                            ):
                                for waiting_path in tuple(waiting_state.paths):
                                    add_state(
                                        position,
                                        waiting_key[0],
                                        waiting_dot + 1,
                                        waiting_key[2],
                                        waiting_path + (node_id,),
                                    )
                        continue

                    next_symbol = production.rhs[dot]
                    if next_symbol.startswith("@"):
                        if position >= input_size:
                            continue
                        expected_kind = next_symbol[1:]
                        for edge_index, edge, kind in by_start.get(position, ()):
                            if kind != expected_kind:
                                continue
                            child_id = terminal_node(edge_index, edge, kind)
                            add_state(
                                edge.end,
                                production_index,
                                dot + 1,
                                origin,
                                path + (child_id,),
                            )
                        continue

                    for predicted_index in self._by_lhs.get(next_symbol, ()):
                        add_state(position, predicted_index, 0, position, ())

        except _LimitReached as error:
            return self._result(
                forest,
                f"symbol:{start_symbol}:0:{input_size}",
                steps,
                True,
                error.name,
                error.value,
            )

        root_id = f"symbol:{start_symbol}:0:{input_size}"
        if root_id not in forest:
            root_id = None
        return self._result(forest, root_id, steps)

    @staticmethod
    def _result(
        forest: dict[str, _MutableForestNode],
        root_node_id: str | None,
        steps: int,
        limit_exceeded: bool = False,
        limit_name: str | None = None,
        limit_value: int | None = None,
    ) -> EarleyParseResult:
        nodes = tuple(
            PackedForestNode(
                node_id=node.node_id,
                symbol=node.symbol,
                start=node.start,
                end=node.end,
                token_ids=node.token_ids,
                alternatives=tuple(node.alternatives),
                terminal_kind=node.terminal_kind,
                attributes=node.attributes,
            )
            for node in sorted(
                forest.values(),
                key=lambda item: (item.start, item.end, item.symbol, item.node_id),
            )
        )
        return EarleyParseResult(
            root_node_id=root_node_id,
            forest_nodes=nodes,
            steps=steps,
            limit_exceeded=limit_exceeded,
            limit_name=limit_name,
            limit_value=limit_value,
        )
