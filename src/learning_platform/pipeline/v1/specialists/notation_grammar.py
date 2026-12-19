"""Bounded compositional SD-05 notation grammar.

The parser is deliberately source-agnostic: callers supply immutable token
identities and lexical alternatives. It emits bounded precedence-profile parse
alternatives, never mathematical meaning or graphical structure decisions.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import product

from learning_platform.pipeline.scientific_symbol_registry import (
    ELEMENT_SYMBOLS,
    REACTION_ARROW_SYMBOLS,
)

from .notation_earley import (
    BoundedEarleyParser,
    EarleyDiagnostics,
    EarleyParseResult,
    SD05_GRAMMAR_PRODUCTIONS,
    TokenLatticeEdge,
)


GRAMMAR_VERSION = "sd05-compositional-1.19"
CONVENTION_PROFILE_VERSION = "sd05-conventions-1.14"
PARSER_VERSION = "bounded-earley-sppf-1.6"

MAX_PARSE_ALTERNATIVES = 64
MAX_MATERIALIZATION_COMBINATIONS = 20_000
MAX_NESTING_DEPTH = 64
MAX_PRODUCTION_STEPS = 20_000
MAX_REGION_TOKENS = 256
MAX_LEXICAL_ALTERNATIVES = 8
MAX_TOKEN_TEXT_LENGTH = 64
MAX_EARLEY_ALTERNATIVES_PER_STATE = 32
MAX_EARLEY_ALTERNATIVES_PER_NODE = 64
MAX_EARLEY_CHART_STATES = 100_000
MAX_EARLEY_FOREST_NODES = 100_000

_RELATIONS = frozenset({
    "=", "≡", "≈", "≠", "<", ">", "≤", "≥", "∈", "∉", "⊂", "⊆",
    "⊃", "⊇", "⊄", "⊈", "⊉", "⊊", "⊋", "∋", "∌", "∝", "∼", "≅",
    "≃", "≢", "≪", "≫", "∣", "∤", "→", "↔", "⇌", "⇒", "⇔", "∥",
    "⊥", "∠", "∣", "∤", ":", "->", "<->", "=>", "<=", ">=", "!=", "==", ":=", "<=>",
})
_ADDITIVE = frozenset({"+", "-", "−", "±", "∓", "∨", "∪"})
_SET_INTERSECTION = frozenset({"∩", "∖"})
_MULTIPLICATIVE = frozenset({"*", "×", "·", "⋅", "÷", "/", "∧", "⊗", "⊕", "∘", "∩"})
_PREFIX = frozenset({"+", "-", "−", "¬", "±", "∇", "∂", "∆", "∀", "∃", "∠"})
_OPEN_TO_CLOSE = {"(": ")", "[": "]", "{": "}"}
_CLOSE = frozenset(_OPEN_TO_CLOSE.values())
_ADJACENT_SINGLE_LETTER_RUNS = frozenset({
    "ab", "bc", "xy", "uv", "vw", "mn", "pq", "rs", "st",
})
_FUNCTIONS = frozenset({
    "sin", "cos", "tan", "sec", "csc", "cot", "sinh", "cosh", "tanh",
    "arcsin", "arccos", "arctan", "log", "ln", "exp", "det", "tr",
    "lim", "max", "min", "arg", "abs", "floor", "ceil",
})
_LARGE_OPERATORS = frozenset({"∑", "∏", "∫", "∮", "lim", "max", "min"})
_VECTOR_OPERATORS = frozenset({"∇", "∆", "∇·", "∇×"})
_SET_LOGIC = frozenset({
    "∀", "∃", "∈", "∉", "⊂", "⊆", "⊃", "⊇", "⊄", "⊈", "⊉",
    "⊊", "⊋", "∋", "∌", "∪", "∩", "∧", "∨", "¬", "⇒", "⇔", "∖",
})

_ELEMENT_SYMBOLS = ELEMENT_SYMBOLS


@dataclass(frozen=True)
class GrammarToken:
    token_id: str
    text: str
    kinds: tuple[str, ...]
    source_order: tuple[int, ...] = ()
    gap_before: bool = False
    script_position_evidence_ids: tuple[str, ...] = ()
    script_position_measurement_status: str = "unavailable"



def _sd05_terminal_kinds(token: GrammarToken) -> tuple[str, ...]:
    """Project lexical alternatives and source adjacency into CFG terminals."""
    kinds = set(token.kinds)
    text = token.text
    terminals: set[str] = set()

    if "number_candidate" in kinds:
        terminals.update({"number", "isotope_prefix", "stoichiometric_coefficient"})
        if not token.gap_before:
            terminals.add("number_adjacent")
    if "identifier_candidate" in kinds or "single_symbol_candidate" in kinds:
        terminals.add("identifier")
        if not token.gap_before:
            terminals.add("identifier_adjacent")
    if "unit_candidate" in kinds:
        terminals.add("unit")
        if not token.gap_before:
            terminals.add("unit_adjacent")
    if "function_name_candidate" in kinds or text in _FUNCTIONS:
        terminals.add("function_name")
    # The configured lexical vocabulary creates alternatives, not forced roles.
    if "identifier_candidate" in kinds:
        if text in _ELEMENT_SYMBOLS and not token.gap_before:
            terminals.add("chemical_element_adjacent")
        if _segment_element_symbols(text) is not None:
            terminals.add("chemical_sequence")
        if text in {"d", "∂"}:
            terminals.add("differential")
    if "chemical_element_candidate" in kinds and not token.gap_before:
        terminals.add("chemical_element_adjacent")
    if "chemical_symbol_sequence_candidate" in kinds:
        terminals.add("chemical_sequence")
    if "differential_candidate" in kinds:
        terminals.add("differential")
    if "script_character_candidate" in kinds:
        terminals.add("script")
        if text in {"⁺", "⁻", "²⁺", "³⁺", "²⁻", "³⁻"}:
            terminals.add("charge_script")
        if text and all(character in "⁰¹²³⁴⁵⁶⁷⁸⁹" for character in text):
            terminals.add("isotope_prefix")

    # Equality has its own grammar path (Content -> Equation). Do not also
    # expose the same glyph as a generic relation: doing so creates two
    # complete Content derivations for every ordinary equality expression.
    if text in _RELATIONS and text not in {"=", "≡", "≈"}:
        terminals.add("relation")
    if text in {"=", "≡", "≈"}:
        terminals.add("equality")
    if text in {":=", "≔"}:
        terminals.add("definition")
    if text in {"<", ">", "≤", "≥", "≠"}:
        terminals.add("constraint_relation")
    if text in {"∈", "∉", "⊂", "⊆", "⊃", "⊇", "∋"}:
        terminals.add("set_relation")
    if text == "∠":
        terminals.add("angle_prefix")
    if text in _ADDITIVE:
        terminals.add("additive")
    if text == "±":
        terminals.update({"additive", "plusminus"})
    if text == "+":
        terminals.add("participant_separator")
    if text in _MULTIPLICATIVE:
        terminals.add("multiplicative")
    if text in {"/", "÷"}:
        terminals.add("division")
    if text in {"^", "**"}:
        terminals.update({"power", "upper_marker"})
    if text == "_":
        terminals.add("lower_marker")
    if text in _PREFIX:
        terminals.add("prefix")
    if text in _OPEN_TO_CLOSE:
        terminals.add({
            "(": "open_paren",
            "[": "open_bracket",
            "{": "open_brace",
        }[text])
        if text == "(" and not token.gap_before:
            terminals.add("open_paren_adjacent")
    if text in _CLOSE:
        terminals.add({
            ")": "close_paren",
            "]": "close_bracket",
            "}": "close_brace",
        }[text])
    if text == ",":
        terminals.add("comma")
    if text in {"|", "∣", ":"}:
        terminals.add("bar")
    if text in {"s", "l", "g", "aq"}:
        terminals.add("phase_marker")
    if text in {"∫", "∮"}:
        terminals.add("integral")
    if text in _LARGE_OPERATORS:
        terminals.add("large_operator")
    if text in {"√", "∛", "∜"}:
        terminals.add("radical")
    if text in REACTION_ARROW_SYMBOLS:
        terminals.add("reaction_arrow")
    if text in _SET_INTERSECTION or text in {"∪", "∧", "∨", "¬", "⇒", "⇔"}:
        terminals.add("set_operator")
    if text in {"∇", "∆"}:
        terminals.add("nabla")
    if text in {"·", "×", "⋅"}:
        terminals.add("vector_operator")
    if text == "∘":
        terminals.add("composition")
    if text in {"…", "⋯", "..."}:
        terminals.add("ellipsis")
    if text in {"∀", "∃"}:
        terminals.add("quantifier")

    return tuple(sorted(terminals))


def _has_chemical_species_hint(token: GrammarToken) -> bool:
    kinds = set(token.kinds)
    return bool(
        kinds.intersection({"chemical_element_candidate", "chemical_symbol_sequence_candidate"})
        or (
            "identifier_candidate" in kinds
            and (
                token.text in _ELEMENT_SYMBOLS
                or _segment_element_symbols(token.text) is not None
            )
        )
    )


def _chemical_arrow_context(
    tokens: Sequence[GrammarToken],
    arrow_index: int,
) -> bool:
    """Require chemical-species lexical evidence on both sides of an arrow.

    This is a terminal-role disambiguation hint only. It does not assert a
    reaction; the complete ReactionSide grammar must still parse both sides.
    """
    def side_has_species(indices: Iterable[int]) -> bool:
        for index in indices:
            token = tokens[index]
            if token.text in REACTION_ARROW_SYMBOLS or token.text in {"=", "≡", "≈"}:
                break
            if token.text == "+":
                break
            if _has_chemical_species_hint(token):
                return True
        return False

    left = side_has_species(range(arrow_index - 1, max(-1, arrow_index - 12), -1))
    right = side_has_species(range(arrow_index + 1, min(len(tokens), arrow_index + 12)))
    return left and right


def build_sd05_token_lattice(
    tokens: Sequence[GrammarToken],
    *,
    allow_physics_patterns: bool = False,
) -> tuple[TokenLatticeEdge, ...]:
    """Build a bounded character-boundary lattice over source-preserving tokens.

    Whole-token edges retain lexical identity. Configured multi-letter runs and
    case-sensitive chemical element segmentations add competing subspan edges;
    every edge still points back to the original source token identity.
    """
    fma_template = (
        allow_physics_patterns
        and len(tokens) == 3
        and tokens[0].text == "F"
        and tokens[1].text == "="
        and tokens[2].text == "ma"
    )
    velocity_template = (
        allow_physics_patterns
        and len(tokens) == 8
        and tuple(token.text for token in tokens)
        == ("v", "²", "=", "u", "²", "+", "2", "as")
        and all(
            tokens[index].script_position_measurement_status == "qualified"
            and bool(tokens[index].script_position_evidence_ids)
            for index in (1, 4)
        )
    )
    edges: list[TokenLatticeEdge] = []
    position = 0
    for token_index, token in enumerate(tokens):
        if len(token.text) > MAX_TOKEN_TEXT_LENGTH:
            raise ValueError(
                f"token {token.token_id!r} exceeds the text-length limit"
            )
        width = max(1, len(token.text))
        end = position + width
        kinds = _sd05_terminal_kinds(token)

        # A unit symbol followed immediately by a numeral or script glyph is
        # not sufficient evidence to reinterpret the unit as a variable and
        # manufacture generic juxtaposition/script syntax (for example m2 or
        # m²). Keep the unit terminal; an explicit operator/context can still
        # license the identifier alternative in other expressions.
        if (
            "unit_candidate" in token.kinds
            and token_index + 1 < len(tokens)
            and not tokens[token_index + 1].gap_before
            and set(tokens[token_index + 1].kinds).intersection({
                "number_candidate", "script_character_candidate",
            })
        ):
            kinds = tuple(
                kind for kind in kinds
                if kind not in {"identifier", "identifier_adjacent"}
            )

        # A numeral immediately following a unit candidate is not a generic
        # implicit-product factor. An explicit multiplication/power operator
        # remains available and can express the corresponding unit operation.
        if (
            "number_candidate" in token.kinds
            and token_index > 0
            and "unit_candidate" in tokens[token_index - 1].kinds
            and not token.gap_before
        ):
            kinds = tuple(kind for kind in kinds if kind != "number_adjacent")

        # A superscript glyph immediately following a unit candidate is not
        # an SD-06 script-attachment seed. V1 has no qualified unit-script
        # semantics here; do not route it through generic script syntax.
        if (
            "script_character_candidate" in token.kinds
            and token_index > 0
            and "unit_candidate" in tokens[token_index - 1].kinds
            and not token.gap_before
        ):
            kinds = tuple(kind for kind in kinds if kind != "script")

        if fma_template and token_index == 0:
            kinds = tuple(sorted(set(kinds) | {"physics_force_symbol"}))
        if fma_template and token_index == 2:
            kinds = tuple(sorted(set(kinds) | {"physics_ma_identifier"}))
        if velocity_template and token_index == 0:
            kinds = tuple(sorted(set(kinds) | {"physics_velocity"}))
        if velocity_template and token_index == 3:
            kinds = tuple(sorted(set(kinds) | {"physics_initial_velocity"}))
        if velocity_template and token_index == 7:
            kinds = tuple(sorted(set(kinds) | {"physics_as_identifier"}))
        if (
            token.text in REACTION_ARROW_SYMBOLS
            and _chemical_arrow_context(tokens, token_index)
        ):
            # A source-supported chemical context licenses the dedicated
            # reaction-arrow role. Avoid manufacturing a generic Relation
            # derivation from the same glyph; non-chemical arrows retain it.
            kinds = tuple(kind for kind in kinds if kind != "relation")
        if kinds:
            if len(kinds) > MAX_LEXICAL_ALTERNATIVES:
                raise ValueError(
                    f"token {token.token_id!r} exceeds the lexical alternative limit"
                )
            attributes = (
                ("gap_before", str(token.gap_before).lower()),
                ("script_position_evidence_ids", ",".join(token.script_position_evidence_ids)),
                ("script_position_measurement_status", token.script_position_measurement_status),
                ("lexical_subspan", f"0:{len(token.text)}"),
            )
            edges.append(TokenLatticeEdge(
                token_id=token.token_id,
                start=position,
                end=end,
                kinds=kinds,
                source_order=token.source_order,
                attributes=attributes,
                text=token.text,
            ))

        # The configured run list is intentionally narrow. It is not a rule
        # to split arbitrary identifiers into single-letter variables.
        if (
            token.text in _ADJACENT_SINGLE_LETTER_RUNS
            and set(token.kinds).intersection({"identifier_candidate", "single_symbol_candidate"})
        ):
            for offset, character in enumerate(token.text):
                # The first sub-edge can be a Primary. The trailing
                # sub-edge is reserved for the explicit post-division rule;
                # it cannot create an unseeded x*y parse by itself.
                sub_kinds = {"identifier"} if offset == 0 else {"identifier_adjacent_split"}
                edges.append(TokenLatticeEdge(
                    token_id=token.token_id,
                    start=position + offset,
                    end=position + offset + 1,
                    kinds=tuple(sorted(sub_kinds)),
                    source_order=(*token.source_order, offset),
                    attributes=(
                        ("lexical_subspan", f"{offset}:{offset + 1}"),
                        ("segmentation", "configured_single_letter_run"),
                    ),
                    text=character,
                ))

        if (
            set(token.kinds).intersection({
                "identifier_candidate", "chemical_symbol_sequence_candidate",
            })
            and not token.gap_before
        ):
            segments = _segment_element_symbols(token.text)
            if segments is not None:
                offset = 0
                for segment in segments:
                    segment_end = offset + len(segment)
                    edges.append(TokenLatticeEdge(
                        token_id=token.token_id,
                        start=position + offset,
                        end=position + segment_end,
                        kinds=("chemical_element_adjacent", "identifier"),
                        source_order=(*token.source_order, offset),
                        attributes=(
                            ("lexical_subspan", f"{offset}:{segment_end}"),
                            ("segmentation", "case_sensitive_element_symbols"),
                        ),
                        text=segment,
                    ))
                    offset = segment_end
        position = end
    return tuple(edges)


def parse_notation_tokens_earley(
    tokens: Sequence[GrammarToken],
    *,
    allow_physics_patterns: bool = False,
    max_steps: int = MAX_PRODUCTION_STEPS,
    max_alternatives: int = MAX_PARSE_ALTERNATIVES,
    max_region_tokens: int = MAX_REGION_TOKENS,
    max_lexical_alternatives: int = MAX_LEXICAL_ALTERNATIVES,
) -> EarleyParseResult:
    """Run the bounded SD-05 generalized grammar over candidate source starts."""
    if min(max_steps, max_alternatives, max_region_tokens, max_lexical_alternatives) < 1:
        raise ValueError("notation grammar resource limits must be positive")
    if not tokens:
        return EarleyParseResult(root_node_id=None, forest_nodes=(), steps=0)
    if len(tokens) > max_region_tokens:
        return EarleyParseResult(
            root_node_id=None,
            forest_nodes=(),
            steps=0,
            limit_exceeded=True,
            limit_name="max_region_tokens",
            limit_value=max_region_tokens,
        )
    if any(len(token.text) > MAX_TOKEN_TEXT_LENGTH for token in tokens):
        return EarleyParseResult(
            root_node_id=None,
            forest_nodes=(),
            steps=0,
            limit_exceeded=True,
            limit_name="max_token_text_length",
            limit_value=MAX_TOKEN_TEXT_LENGTH,
        )
    input_size = sum(max(1, len(token.text)) for token in tokens)
    try:
        edges = build_sd05_token_lattice(
            tokens, allow_physics_patterns=allow_physics_patterns
        )
    except ValueError:
        return EarleyParseResult(
            root_node_id=None,
            forest_nodes=(),
            steps=0,
            limit_exceeded=True,
            limit_name="max_lexical_alternatives",
            limit_value=max_lexical_alternatives,
        )
    if any(len(edge.kinds) > max_lexical_alternatives for edge in edges):
        return EarleyParseResult(
            root_node_id=None,
            forest_nodes=(),
            steps=0,
            limit_exceeded=True,
            limit_name="max_lexical_alternatives",
            limit_value=max_lexical_alternatives,
        )
    grammar_productions = (
        SD05_GRAMMAR_PRODUCTIONS
        if allow_physics_patterns
        else tuple(
            production for production in SD05_GRAMMAR_PRODUCTIONS
            if production.family != "physics_style_pattern"
        )
    )
    # A right-associative alternative is meaningful only when there are at
    # least two operators at that precedence. With one '+' the left- and
    # right-recursive rules manufacture two trees for the same binary syntax.
    additive_operator_count = sum(
        "additive" in _sd05_terminal_kinds(token) for token in tokens
    )
    if additive_operator_count < 2:
        grammar_productions = tuple(
            production
            for production in grammar_productions
            if production.profile_id != "additive_right_associative"
        )
    parser = BoundedEarleyParser(
        grammar_productions,
        max_steps=max_steps,
        # Chart/SPPF storage bounds are independent from the public AST
        # projection budget. Each limit has its own unit and disposition.
        max_alternatives_per_state=MAX_EARLEY_ALTERNATIVES_PER_STATE,
        max_alternatives_per_node=MAX_EARLEY_ALTERNATIVES_PER_NODE,
        max_chart_states=MAX_EARLEY_CHART_STATES,
        max_forest_nodes=MAX_EARLEY_FOREST_NODES,
        max_token_edges=max_region_tokens * (max_lexical_alternatives + MAX_TOKEN_TEXT_LENGTH),
        max_input_size=max_region_tokens * MAX_TOKEN_TEXT_LENGTH,
    )
    return parser.parse(
        edges,
        input_size=input_size,
        start_symbol="Content",
        start_positions=tuple(sorted({edge.start for edge in edges})),
        stop_after_full_span=True,
    )

@dataclass(frozen=True)
class ParseNode:
    kind: str
    production_id: str
    token_ids: tuple[str, ...]
    children: tuple[ParseNode, ...] = ()
    attributes: tuple[tuple[str, str], ...] = ()
    start: int | None = None
    end: int | None = None


@dataclass(frozen=True)
class ParseAlternative:
    profile_id: str
    root: ParseNode
    production_ids: tuple[str, ...]
    token_ids: tuple[str, ...]
    family_labels: tuple[str, ...]
    root_node_id: str = ""
    profile_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class PackedParseAlternative:
    production_id: str
    child_node_ids: tuple[str, ...]
    attributes: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class PackedParseNode:
    node_id: str
    kind: str
    token_ids: tuple[str, ...]
    alternatives: tuple[PackedParseAlternative, ...]
    start: int | None = None
    end: int | None = None
    terminal_kind: str | None = None
    attributes: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class MaterializationProductionDiagnostics:
    production_id: str
    derivation_combinations_examined: int = 0
    ast_alternatives_emitted: int = 0
    alternatives_truncated: int = 0


@dataclass(frozen=True)
class MaterializationDiagnostics:
    packed_nodes_expanded: int = 0
    derivation_combinations_examined: int = 0
    ast_alternatives_emitted: int = 0
    alternatives_truncated: int = 0
    production_work: tuple[MaterializationProductionDiagnostics, ...] = ()


@dataclass(frozen=True)
class GrammarResult:
    alternatives: tuple[ParseAlternative, ...]
    unconsumed_token_ids: tuple[str, ...]
    limit_exceeded: bool
    steps: int
    limit_name: str | None = None
    limit_value: int | None = None
    forest_nodes: tuple[PackedParseNode, ...] = ()
    earley_diagnostics: EarleyDiagnostics = EarleyDiagnostics()
    materialization_diagnostics: MaterializationDiagnostics = MaterializationDiagnostics()
    earley_limit_name: str | None = None
    earley_limit_value: int | None = None
    root_node_id: str | None = None
    root_node_ids: tuple[str, ...] = ()
    partial_root_node_ids: tuple[str, ...] = ()
    partial_projection_limit_exceeded: bool = False
    partial_projection_limit_name: str | None = None
    partial_projection_limit_value: int | None = None
    complete_root_token_ids: tuple[str, ...] = ()
    partial_root_token_ids: tuple[str, ...] = ()
    forest_only_token_ids: tuple[str, ...] = ()



_SD05_STRUCTURAL_PRODUCTION_PREFIXES = (
    "sd05.relation.",
    "sd05.expression.additive.binary",
    "sd05.expression.multiplicative.",
    "sd05.expression.multiplicative.division",
    "sd05.expression.juxtaposition",
    "sd05.expression.power.",
    "sd05.expression.unary.",
    "sd05.expression.script_attachment",
    "sd05.expression.subscript_candidate",
    "sd05.expression.grouped",
    "sd05.expression.nary.",
    "sd05.geometry.angle_prefix",
    "sd05.equation.",
    "sd05.definition.",
    "sd05.constraint.",
    "sd05.lexical.identifier_alternative",
    "sd05.operator.large",
    "sd05.operator.application",
    "sd05.quantity.unit_operation",
    "sd05.function.application",
    "sd05.function.power_application",
    "sd05.expression.function_power.",
    "sd05.function.power_application",
    "sd05.quantity.numeric_unit",
    "sd05.quantity.measured_value_uncertainty",
    "sd05.quantity.unit_product",
    "sd05.quantity.unit_power",
    "sd05.chemistry.",
    "sd05.sets_logic.",
    "sd05.calculus.",
    "sd05.operator.incomplete_body",
    "sd05.vector_calculus.",
    "sd05.array.",
    "sd05.system.",
    "sd05.function.composition",
    "sd05.sequence.",
    "sd05.expression.radical",
    "sd05.expression.indexed_radical",
    "sd05.expression.indexed_radical",
    "sd05.physics_style.",
)

_EARLEY_TRANSPARENT_PRODUCTIONS = frozenset({
    "sd05.calculus.integral_application.content.v1",
    "sd05.content.relation.v1",
    "sd05.content.expression.v1",
    "sd05.content.differential_term.v1",
    "sd05.content.chemical_reaction.v1",
    "sd05.content.set_builder.v1",
    "sd05.content.vector.v1",
    "sd05.content.array.v1",
    "sd05.content.system.v1",
    "sd05.content.sequence.v1",
    "sd05.content.equation.v1",
    "sd05.content.definition.v1",
    "sd05.content.constraint.v1",
    "sd05.content.large_operator.v1",
    "sd05.content.nary.v1",
    "sd05.content.set_relation.v1",
    "sd05.content.quantifier.v1",
    "sd05.expression.additive.v1",
    "sd05.expression.additive.term.v1",
    "sd05.expression.multiplicative.power.v1",
    "sd05.expression.power.unary.v1",
    "sd05.expression.unary.postfix.v1",
    "sd05.expression.postfix.primary.v1",
    "sd05.expression.primary.quantity.v1",
    "sd05.expression.primary.chemistry.v1",
    "sd05.expression.primary.calculus.v1",
    "sd05.expression.primary.vector.v1",
    "sd05.expression.primary.set.v1",
    "sd05.expression.primary.array.v1",
    "sd05.expression.primary.radical.v1",
    "sd05.expression.primary.composition.v1",
})

_EARLEY_TERMINAL_NODE_KINDS = {
    "number": "number",
    "number_adjacent": "number",
    "identifier": "identifier",
    "identifier_adjacent": "identifier",
    "identifier_adjacent_split": "identifier",
    "unit": "unit",
    "unit_adjacent": "unit",
    "function_name": "function_operator",
    "chemical_element_adjacent": "chemical_element_candidate",
    "chemical_sequence": "chemical_formula_candidate",
    "differential": "differential_term_candidate",
    "script": "script_character_candidate",
    "relation": "operator",
    "additive": "operator",
    "plusminus": "operator",
    "participant_separator": "operator",
    "multiplicative": "operator",
    "division": "operator",
    "power": "operator",
    "prefix": "operator",
    "open_paren": "delimiter",
    "open_paren_adjacent": "delimiter",
    "close_paren": "delimiter",
    "open_bracket": "delimiter",
    "close_bracket": "delimiter",
    "open_brace": "delimiter",
    "close_brace": "delimiter",
    "comma": "separator",
    "bar": "operator",
    "integral": "large_operator_candidate",
    "large_operator": "large_operator_candidate",
    "radical": "radical_operator",
    "reaction_arrow": "reaction_arrow_candidate",
    "physics_force_symbol": "identifier",
    "physics_ma_identifier": "identifier",
    "physics_velocity": "identifier",
    "physics_initial_velocity": "identifier",
    "physics_as_identifier": "identifier",
    "set_operator": "set_operator_candidate",
    "nabla": "vector_operator",
    "vector_operator": "vector_operator",
    "composition": "composition_operator",
    "ellipsis": "ellipsis_operator",
    "quantifier": "quantifier_candidate",
    "lower_marker": "script_marker",
    "upper_marker": "script_marker",
}


def materialize_sd05_earley_result(
    result: EarleyParseResult,
    tokens: Sequence[GrammarToken],
    *,
    max_alternatives: int = MAX_PARSE_ALTERNATIVES,
    max_nesting_depth: int = MAX_NESTING_DEPTH,
    allow_single_atom_operands: bool = False,
) -> GrammarResult:
    """Materialize bounded AST alternatives while retaining the SPPF as source."""
    forest_by_id = {node.node_id: node for node in result.forest_nodes}
    token_order = {
        token.token_id: token.source_order or (index,)
        for index, token in enumerate(tokens)
    }
    token_by_id = {token.token_id: token for token in tokens}

    def ordered_ids(token_ids: Iterable[str]) -> tuple[str, ...]:
        return tuple(sorted(
            set(token_ids),
            key=lambda token_id: (token_order.get(token_id, (10**9,)), token_id),
        ))

    memo: dict[str, tuple[ParseNode, ...]] = {}
    active: set[str] = set()
    materialization_depth_limit = False
    materialization_work_limit = False
    public_alternative_limit = False
    partial_projection_limit = False
    materialization_totals = {
        "packed_nodes_expanded": 0,
        "derivation_combinations_examined": 0,
        "ast_alternatives_emitted": 0,
        "alternatives_truncated": 0,
    }
    materialization_by_production: dict[str, dict[str, int]] = {}

    def record_materialization(metric: str, production_id: str | None = None) -> None:
        materialization_totals[metric] += 1
        if production_id is not None:
            counts = materialization_by_production.setdefault(
                production_id,
                {
                    "derivation_combinations_examined": 0,
                    "ast_alternatives_emitted": 0,
                    "alternatives_truncated": 0,
                },
            )
            counts[metric] += 1

    def structural_signature(node: ParseNode) -> tuple[object, ...]:
        attributes = tuple(
            (key, value) for key, value in node.attributes
            if key not in {"production_aliases", "production_provenance_ids"}
        )
        return (
            node.kind,
            node.start,
            node.end,
            node.token_ids,
            attributes,
            tuple(structural_signature(child) for child in node.children),
        )

    def provenance_ids(node: ParseNode) -> set[str]:
        found = {node.production_id}
        attributes = dict(node.attributes)
        for key in ("production_aliases", "production_provenance_ids"):
            found.update(value for value in attributes.get(key, "").split(",") if value)
        return found

    def merge_provenance(existing: ParseNode, candidate: ParseNode) -> ParseNode:
        attributes = dict(existing.attributes)
        provenance = provenance_ids(existing) | provenance_ids(candidate)
        attributes["production_provenance_ids"] = ",".join(sorted(provenance))
        return ParseNode(
            kind=existing.kind,
            production_id=existing.production_id,
            token_ids=existing.token_ids,
            children=existing.children,
            attributes=tuple(sorted(attributes.items())),
            start=existing.start,
            end=existing.end,
        )

    def expand(node_id: str, depth: int) -> tuple[ParseNode, ...]:
        nonlocal materialization_depth_limit, materialization_work_limit
        if materialization_work_limit:
            return ()
        if depth > max_nesting_depth:
            materialization_depth_limit = True
            return ()
        if node_id in memo:
            return memo[node_id]
        if node_id in active:
            return ()
        node = forest_by_id.get(node_id)
        if node is None:
            return ()
        record_materialization("packed_nodes_expanded")
        active.add(node_id)
        if node.terminal_kind is not None:
            terminal_kind = node.terminal_kind
            family = (
                "chemical_formula" if terminal_kind.startswith("chemical_")
                else "quantities_units" if terminal_kind.startswith("unit")
                else "calculus" if terminal_kind == "differential"
                else "algebra"
            )
            terminal = ParseNode(
                kind=_EARLEY_TERMINAL_NODE_KINDS.get(terminal_kind, "lexical_token"),
                production_id=f"sd05.lexical.{terminal_kind}.v1",
                token_ids=ordered_ids(node.token_ids),
                attributes=tuple(sorted((
                    *node.attributes,
                    ("family", family),
                    ("terminal_kind", terminal_kind),
                ))),
                start=node.start,
                end=node.end,
            )
            active.remove(node_id)
            memo[node_id] = (terminal,)
            return (terminal,)

        materialized: list[ParseNode] = []
        # Expand intermediate forest nodes independently of the public
        # root-alternative limit. The total derivation-combination budget
        # bounds this projection globally, while the public limit is applied
        # only after complete root candidates have been filtered/deduplicated.
        # Round-robin advancement gives each packed derivation a fair chance.
        pending_combinations: list[tuple[object, object]] = []
        packed_alternatives = tuple(node.alternatives)
        if node.symbol == "Content":
            # Keep the intended domain-specific complete interpretation ahead
            # of broad generic wrappers, without discarding those alternatives.
            packed_alternatives = tuple(sorted(
                packed_alternatives,
                key=lambda item: (
                    0 if item.family in {"calculus", "chemical_reaction", "physics_style_pattern"} else 1,
                    item.production_id,
                    item.child_node_ids,
                ),
            ))
        for packed in packed_alternatives:
            child_options = [expand(child_id, depth + 1) for child_id in packed.child_node_ids]
            if any(not options for options in child_options):
                continue
            pending_combinations.append((packed, iter(product(*child_options))))

        while pending_combinations:
            next_round: list[tuple[object, object]] = []
            budget_reached = False
            for index, (packed, combinations) in enumerate(pending_combinations):
                if (
                    materialization_totals["derivation_combinations_examined"]
                    >= MAX_MATERIALIZATION_COMBINATIONS
                ):
                    next_round.extend(pending_combinations[index:])
                    budget_reached = True
                    break
                try:
                    children = next(combinations)
                except StopIteration:
                    continue
                record_materialization(
                    "derivation_combinations_examined", packed.production_id
                )

                attributes = dict(packed.attributes)
                if packed.family:
                    attributes["family"] = packed.family
                if packed.profile_id:
                    attributes["profile_id"] = packed.profile_id
                if packed.node_kind:
                    attributes["node_kind"] = packed.node_kind
                candidate_kind = packed.node_kind or node.symbol.lower()
                candidate_children = tuple(children)
                if candidate_kind == "unary_expression":
                    # Prefix operators are part of the source span, but the
                    # normalized AST exposes the operand as the unary node's
                    # child. Preserve the operator's token identity in attrs.
                    operator_token_ids = ordered_ids(
                        token_id
                        for child in children
                        if child.kind == "operator"
                        for token_id in child.token_ids
                    )
                    if operator_token_ids:
                        attributes["operator_token_ids"] = ",".join(operator_token_ids)
                        candidate_children = tuple(
                            child for child in children if child.kind != "operator"
                        )
                candidate = ParseNode(
                    kind=candidate_kind,
                    production_id=packed.production_id,
                    token_ids=ordered_ids(
                        token_id for child in children for token_id in child.token_ids
                    ),
                    children=candidate_children,
                    attributes=tuple(sorted(attributes.items())),
                    start=node.start,
                    end=node.end,
                )
                if packed.production_id in _EARLEY_TRANSPARENT_PRODUCTIONS and len(children) == 1:
                    child = children[0]
                    merged_attributes = dict(child.attributes)
                    child_profile = merged_attributes.get("profile_id")
                    wrapper_profile = attributes.get("profile_id")
                    child_family = merged_attributes.get("family")
                    wrapper_family = attributes.get("family")
                    merged_attributes.update(attributes)
                    if child_profile not in (None, "standard") and wrapper_profile == "standard":
                        merged_attributes["profile_id"] = child_profile
                    if child_family not in (None, "algebra", "expression") and wrapper_family in {"algebra", "expression"}:
                        merged_attributes["family"] = child_family
                    candidate = ParseNode(
                        kind=child.kind,
                        production_id=child.production_id,
                        token_ids=child.token_ids,
                        children=child.children,
                        attributes=tuple(sorted(merged_attributes.items())),
                        start=child.start,
                        end=child.end,
                    )
                materialized.append(candidate)
                next_round.append((packed, combinations))
            pending_combinations = next_round
            if budget_reached:
                # Probe pending derivations without retaining them. This avoids
                # reporting a work-limit hit when the final admitted combination
                # happened to exhaust every iterator exactly.
                for packed, combinations in pending_combinations:
                    try:
                        next(combinations)
                    except StopIteration:
                        continue
                    materialization_work_limit = True
                    record_materialization("alternatives_truncated", packed.production_id)
                    break
                break
        active.remove(node_id)
        # Deduplicate equivalent intermediate structures before their parent
        # expands a Cartesian product. Production IDs remain provenance rather
        # than structural identity; family/profile/meaning-bearing attributes
        # and ordered source-token membership remain identity-bearing.
        deduplicated: dict[tuple[object, ...], ParseNode] = {}
        for candidate in materialized:
            signature = structural_signature(candidate)
            existing = deduplicated.get(signature)
            deduplicated[signature] = (
                candidate if existing is None
                else merge_provenance(existing, candidate)
            )
        memo[node_id] = tuple(deduplicated.values())
        return memo[node_id]

    def tree_signature(node: ParseNode) -> tuple[object, ...]:
        return structural_signature(node)

    alternatives: list[ParseAlternative] = []
    alternatives_by_span: dict[tuple[int | None, int | None, tuple[str, ...]], int] = {}
    seen: set[tuple[str, tuple[object, ...]]] = set()
    complete_root_ids = (
        (result.root_node_id,)
        if result.root_node_id is not None and result.root_node_id in forest_by_id
        else ()
    )
    partial_root_ids = tuple(
        root_id for root_id in result.root_node_ids
        if root_id not in set(complete_root_ids)
    )
    # Full-span roots are projected first. Partial roots remain in the packed
    # forest/root inventory and cannot consume the complete-root AST cap.
    for root_node_id in (*complete_root_ids, *partial_root_ids):
        for root in expand(root_node_id, 0):
            production_ids = _productions(root)
            token_ids = ordered_ids(_flatten_tokens(root))
            if not token_ids:
                continue
            structural_prefixes = _SD05_STRUCTURAL_PRODUCTION_PREFIXES
            if allow_single_atom_operands:
                structural_prefixes = (
                    *structural_prefixes,
                    "sd05.primary.number.",
                    "sd05.primary.unit.",
                    "sd05.lexical.identifier_alternative.",
                )
            if not any(
                production_id.startswith(prefix)
                for production_id in production_ids
                for prefix in structural_prefixes
            ):
                continue
            if (
                "sd05.physics_style.quantity_relation.v1" in production_ids
                and not set(_families(root)).intersection({
                    "quantities_units", "vector_calculus",
                })
            ):
                continue
            if (
                not allow_single_atom_operands
                and "sd05.lexical.identifier_alternative.v1" in production_ids
                and len(token_ids) == 1
            ):
                lexical_token = token_by_id.get(token_ids[0])
                if lexical_token is None or not set(_sd05_terminal_kinds(lexical_token)).intersection({
                    "chemical_element_adjacent",
                    "chemical_sequence",
                }):
                    continue
            profile_ids = tuple(sorted({
                value
                for node in _walk(root)
                for key, value in node.attributes
                if key == "profile_id" and value != "standard"
            }))
            profile_id = profile_ids[0] if len(profile_ids) == 1 else "mixed" if profile_ids else "standard"
            key = (profile_id, tree_signature(root))
            if key in seen:
                continue
            seen.add(key)
            span_key = (root.start, root.end, token_ids)
            span_count = alternatives_by_span.get(span_key, 0)
            if span_count >= max_alternatives:
                record_materialization("alternatives_truncated", root.production_id)
                if root_node_id in complete_root_ids:
                    public_alternative_limit = True
                else:
                    partial_projection_limit = True
                continue
            alternatives_by_span[span_key] = span_count + 1
            alternatives.append(ParseAlternative(
                profile_id=profile_id,
                root=root,
                production_ids=production_ids,
                token_ids=token_ids,
                family_labels=_families(root),
                root_node_id=root_node_id,
                profile_ids=profile_ids,
            ))

    # Preserve every root-scoped alternative. Complete and partial roots are
    # accounted for independently; token-set inclusion is not a safe proxy
    # for semantic or source-interval equivalence.
    for item in alternatives:
        record_materialization("ast_alternatives_emitted", item.root.production_id)
    complete_forest_root = (
        forest_by_id.get(result.root_node_id)
        if result.root_node_id is not None else None
    )
    all_token_ids = ordered_ids(token.token_id for token in tokens)
    complete_root_token_ids = ordered_ids(
        complete_forest_root.token_ids if complete_forest_root is not None else ()
    )
    partial_root_token_ids = ordered_ids(
        token_id
        for root_id in partial_root_ids
        for token_id in forest_by_id[root_id].token_ids
        if token_id not in set(complete_root_token_ids)
    )
    all_forest_token_ids = {
        token_id for node in result.forest_nodes for token_id in node.token_ids
    }
    forest_only_token_ids = ordered_ids(
        token_id for token_id in all_forest_token_ids
        if token_id not in set(complete_root_token_ids)
        and token_id not in set(partial_root_token_ids)
    )
    accounted_token_ids = (
        set(complete_root_token_ids)
        | set(partial_root_token_ids)
        | set(forest_only_token_ids)
    )
    unconsumed_token_ids = tuple(
        token_id for token_id in all_token_ids if token_id not in accounted_token_ids
    )
    packed_nodes = tuple(
        PackedParseNode(
            node_id=node.node_id,
            kind=node.symbol,
            token_ids=ordered_ids(node.token_ids),
            alternatives=tuple(sorted((
                PackedParseAlternative(
                    production_id=alternative.production_id,
                    child_node_ids=alternative.child_node_ids,
                    attributes=tuple(sorted((
                        *alternative.attributes,
                        ("profile_id", alternative.profile_id),
                        ("node_kind", alternative.node_kind or ""),
                        ("family", alternative.family or ""),
                    ))),
                )
                for alternative in node.alternatives
            ), key=lambda item: (item.production_id, item.child_node_ids, item.attributes))),
            start=node.start,
            end=node.end,
            terminal_kind=node.terminal_kind,
            attributes=tuple(sorted(node.attributes)),
        )
        for node in result.forest_nodes
    )
    limit_exceeded = (
        result.limit_exceeded
        or materialization_depth_limit
        or materialization_work_limit
        or public_alternative_limit
    )
    return GrammarResult(
        alternatives=tuple(alternatives),
        unconsumed_token_ids=unconsumed_token_ids,
        limit_exceeded=limit_exceeded,
        steps=result.steps,
        limit_name=(
            (
                "max_production_steps" if result.limit_name == "max_steps"
                else result.limit_name
            )
            if result.limit_exceeded
            else "max_nesting_depth" if materialization_depth_limit
            else "max_materialization_combinations" if materialization_work_limit
            else "max_parse_alternatives" if public_alternative_limit
            else None
        ),
        limit_value=(
            result.limit_value
            if result.limit_exceeded
            else max_nesting_depth if materialization_depth_limit
            else MAX_MATERIALIZATION_COMBINATIONS if materialization_work_limit
            else max_alternatives if public_alternative_limit
            else None
        ),
        forest_nodes=packed_nodes,
        earley_diagnostics=result.diagnostics,
        materialization_diagnostics=MaterializationDiagnostics(
            **materialization_totals,
            production_work=tuple(
                MaterializationProductionDiagnostics(production_id, **counts)
                for production_id, counts in sorted(materialization_by_production.items())
            ),
        ),
        earley_limit_name=result.limit_name,
        earley_limit_value=result.limit_value,
        root_node_id=result.root_node_id,
        root_node_ids=result.root_node_ids,
        partial_root_node_ids=partial_root_ids,
        partial_projection_limit_exceeded=partial_projection_limit,
        partial_projection_limit_name=(
            "max_partial_parse_alternatives" if partial_projection_limit else None
        ),
        partial_projection_limit_value=(
            max_alternatives if partial_projection_limit else None
        ),
        complete_root_token_ids=complete_root_token_ids,
        partial_root_token_ids=partial_root_token_ids,
        forest_only_token_ids=forest_only_token_ids,
    )


def chemical_element_symbol(text: str) -> bool:
    """Return whether text is exactly one case-sensitive element symbol."""
    return text in _ELEMENT_SYMBOLS


def chemical_symbol_segments(text: str) -> tuple[str, ...] | None:
    """Public lexical helper for case-sensitive element-symbol alternatives."""
    return _segment_element_symbols(text)


def _segment_element_symbols(text: str) -> tuple[str, ...] | None:
    """Return a case-sensitive full element-symbol segmentation, if one exists."""
    parts: list[str] = []
    index = 0
    symbols = sorted(_ELEMENT_SYMBOLS, key=lambda item: (-len(item), item))
    while index < len(text):
        match = next((item for item in symbols if text.startswith(item, index)), None)
        if match is None:
            return None
        parts.append(match)
        index += len(match)
    return tuple(parts) if len(parts) > 1 else None


def _walk(node: ParseNode) -> Iterable[ParseNode]:
    yield node
    for child in node.children:
        yield from _walk(child)


def _flatten_tokens(node: ParseNode) -> tuple[str, ...]:
    found: set[str] = set()
    ordered: list[str] = []
    for item in _walk(node):
        for token_id in item.token_ids:
            if token_id not in found:
                found.add(token_id)
                ordered.append(token_id)
    return tuple(ordered)


def _productions(node: ParseNode) -> tuple[str, ...]:
    found: set[str] = set()
    for item in _walk(node):
        found.add(item.production_id)
        attributes = dict(item.attributes)
        for key in ("production_aliases", "production_provenance_ids"):
            found.update(
                value for value in attributes.get(key, "").split(",") if value
            )
    return tuple(sorted(found))


def _families(node: ParseNode) -> tuple[str, ...]:
    return tuple(sorted({
        value for item in _walk(node)
        for key, value in item.attributes if key == "family"
    }))


def _pack_parse_forest(
    alternatives: tuple[ParseAlternative, ...],
) -> tuple[tuple[ParseAlternative, ...], tuple[PackedParseNode, ...]]:
    """Intern same-span parse nodes and pack competing production/child choices."""
    packed: dict[tuple[str, tuple[str, ...]], set[PackedParseAlternative]] = {}
    node_ids: dict[tuple[str, tuple[str, ...]], str] = {}

    def intern(node: ParseNode, source_order_ids: tuple[str, ...]) -> str:
        node_token_ids = set(_flatten_tokens(node))
        span_token_ids = tuple(
            token_id for token_id in source_order_ids if token_id in node_token_ids
        )
        key = (node.kind, span_token_ids)
        node_id = node_ids.get(key)
        if node_id is None:
            digest = hashlib.sha256(json.dumps(
                [node.kind, list(node.token_ids)], separators=(",", ":"),
            ).encode("utf-8")).hexdigest()
            node_id = digest
            node_ids[key] = node_id
        child_ids = tuple(intern(child, span_token_ids) for child in node.children)
        packed.setdefault(key, set()).add(PackedParseAlternative(
            production_id=node.production_id,
            child_node_ids=child_ids,
            attributes=node.attributes,
        ))
        return node_id

    updated: list[ParseAlternative] = []
    for alternative in alternatives:
        root_node_id = intern(alternative.root, alternative.token_ids)
        updated.append(ParseAlternative(
            profile_id=alternative.profile_id,
            root=alternative.root,
            production_ids=alternative.production_ids,
            token_ids=alternative.token_ids,
            family_labels=alternative.family_labels,
            root_node_id=root_node_id,
        ))
    nodes = tuple(sorted((
        PackedParseNode(
            node_id=node_ids[key],
            kind=key[0],
            token_ids=key[1],
            alternatives=tuple(sorted(
                packed[key],
                key=lambda item: (item.production_id, item.child_node_ids, item.attributes),
            )),
        )
        for key in packed
    ), key=lambda item: item.node_id))
    return tuple(updated), nodes


def packed_parse_node_dict(node: PackedParseNode) -> dict[str, object]:
    return {
        "node_id": node.node_id,
        "kind": node.kind,
        "start": node.start,
        "end": node.end,
        "terminal_kind": node.terminal_kind,
        "attributes": dict(node.attributes),
        "token_ids": list(node.token_ids),
        "alternatives": [
            {
                "production_id": item.production_id,
                "child_node_ids": list(item.child_node_ids),
                "attributes": dict(item.attributes),
            }
            for item in node.alternatives
        ],
    }


def _node_dict(node: ParseNode) -> dict[str, object]:
    return {
        "kind": node.kind,
        "production_id": node.production_id,
        "start": node.start,
        "end": node.end,
        "token_ids": list(node.token_ids),
        "children": [_node_dict(child) for child in node.children],
        "attributes": dict(node.attributes),
    }



def parse_notation_tokens(
    source_tokens: Iterable[object],
    *,
    allow_physics_patterns: bool = False,
    allow_single_atom_operands: bool = False,
    max_alternatives: int = MAX_PARSE_ALTERNATIVES,
    max_nesting_depth: int = MAX_NESTING_DEPTH,
    max_production_steps: int = MAX_PRODUCTION_STEPS,
    max_region_tokens: int = MAX_REGION_TOKENS,
    max_lexical_alternatives: int = MAX_LEXICAL_ALTERNATIVES,
) -> GrammarResult:
    """Parse source-addressed tokens with the authoritative bounded Earley parser.

    Whitespace remains a source boundary observation, while non-whitespace
    tokens become edges in the SD-05 lexical lattice. The Earley chart and SPPF
    retain competing grammar and lexical derivations; AST materialization is a
    bounded compatibility view over that forest.
    """
    limits = (
        max_alternatives,
        max_nesting_depth,
        max_production_steps,
        max_region_tokens,
        max_lexical_alternatives,
    )
    if min(limits) < 1:
        raise ValueError("notation grammar resource limits must be positive")

    source_items = tuple(source_tokens)
    non_whitespace_items = tuple(
        item for item in source_items
        if not str(getattr(item, "text")).isspace()
    )
    if len(non_whitespace_items) > max_region_tokens:
        return GrammarResult(
            alternatives=(),
            unconsumed_token_ids=tuple(
                str(getattr(item, "token_id")) for item in non_whitespace_items
            ),
            limit_exceeded=True,
            steps=0,
            limit_name="max_region_tokens",
            limit_value=max_region_tokens,
        )

    tokens: list[GrammarToken] = []
    pending_space = False
    for item in source_items:
        token_text = str(getattr(item, "text"))
        if token_text.isspace():
            pending_space = True
            continue
        tokens.append(GrammarToken(
            token_id=str(getattr(item, "token_id")),
            text=token_text,
            kinds=tuple(
                str(getattr(alternative, "kind"))
                for alternative in getattr(item, "alternatives")
            ),
            source_order=tuple(getattr(item, "source_order_start", ())),
            gap_before=pending_space,
            script_position_evidence_ids=tuple(
                getattr(item, "script_position_evidence_ids", ())
            ),
            script_position_measurement_status=str(
                getattr(item, "script_position_measurement_status", "unavailable")
            ),
        ))
        pending_space = False

    token_tuple = tuple(tokens)
    if not token_tuple:
        return GrammarResult((), (), False, 0)

    earley_result = parse_notation_tokens_earley(
        token_tuple,
        allow_physics_patterns=allow_physics_patterns,
        max_steps=max_production_steps,
        max_alternatives=max_alternatives,
        max_region_tokens=max_region_tokens,
        max_lexical_alternatives=max_lexical_alternatives,
    )
    return materialize_sd05_earley_result(
        earley_result,
        token_tuple,
        max_alternatives=max_alternatives,
        max_nesting_depth=max_nesting_depth,
        allow_single_atom_operands=allow_single_atom_operands,
    )

def parse_alternative_dict(alternative: ParseAlternative) -> dict[str, object]:
    """Return the stable serialization shape used by the M2 artifact."""
    return {
        "profile_id": alternative.profile_id,
        "profile_ids": list(alternative.profile_ids),
        "root": _node_dict(alternative.root),
        "production_ids": list(alternative.production_ids),
        "token_ids": list(alternative.token_ids),
        "family_labels": list(alternative.family_labels),
        "root_node_id": alternative.root_node_id,
        "grammar_version": GRAMMAR_VERSION,
        "convention_profile_version": CONVENTION_PROFILE_VERSION,
        "parser_version": PARSER_VERSION,
    }
