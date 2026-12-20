"""Bounded compositional SD-05 notation grammar.

The parser is deliberately source-agnostic: callers supply immutable token
identities and lexical alternatives. It emits bounded precedence-profile parse
alternatives, never mathematical meaning or graphical structure decisions.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import product
from types import MappingProxyType
from typing import Literal, Protocol, cast, get_args

from learning_platform.models.v1.notation import NotationMarkerRole
from learning_platform.pipeline.scientific_symbol_registry import (
    ELEMENT_SYMBOLS,
    REACTION_ARROW_SYMBOLS,
)
from learning_platform.pipeline.v1.specialists.notation_earley import (
    SD05_GRAMMAR_PRODUCTIONS,
    BoundedEarleyParser,
    EarleyDiagnostics,
    EarleyParseResult,
    GrammarProduction,
    PackedAlternative,
    PackedForestNode,
    TokenLatticeEdge,
)
from learning_platform.pipeline.v1.specialists.notation_manifest import (
    MANIFEST_BY_ID,
    MANIFEST_VERSION,
    TARGET_GRAMMAR_MANIFEST,
    GrammarDeclaration,
    GrammarManifestEntry,
    validate_manifest,
)

GRAMMAR_VERSION = "sd05-compositional-1.20"
CONVENTION_PROFILE_VERSION = "sd05-conventions-1.14"
PARSER_VERSION = "bounded-earley-sppf-1.6"
MATERIALIZER_VERSION = "sd05-materializer-2.0"
PRODUCTION_ADMISSION_VERSION = "sd05-production-admission-1.1"
RHS_ROLE_MAP_VERSION = "sd05-rhs-role-map-1.2"

ParseAdmissionContext = Literal[
    "document_root", "geometry_component", "operand_component",
]
ParseComponentRole = Literal[
    "general_expression", "general_relation", "script_base", "script_operand", "prime_base",
    "script_operand_list", "prescript_operand_list", "prescript_anchor",
    "fraction_numerator", "fraction_denominator", "radical_index", "radicand",
    "accent_base", "operator_lower_limit", "operator_upper_limit", "operator_body",
    "differential", "array_entry", "system_relation", "function_argument",
    "function_argument_list", "sequence_term", "vector_operand", "set_predicate",
    "set_domain", "unit_expression", "chemical_formula", "formula_group",
    "reaction_side", "reaction_condition", "reaction_catalyst", "array_entry_list",
    "system_relation_list", "operator_bounds", "operator_glyph", "differential_marker",
    "numeric_value", "identifier", "chemical_element", "function_name",
    "stoichiometric_coefficient", "formula_group_multiplier", "quantity_value",
    "quantity_uncertainty", "unit_operand", "unit_exponent", "nary_term",
    "physics_symbol", "atom_count_script",
]
NotationStructureComponentRole = Literal[
    "script_base", "script_operand", "script_operand_list", "prescript_operand_list",
    "prime_base",
    "prescript_anchor", "power_base", "power_exponent", "superscript", "subscript",
    "prescript_superscript", "prescript_subscript", "fraction_numerator",
    "fraction_denominator", "radical_index", "radicand", "accent_base",
    "operator_lower_limit", "operator_upper_limit", "operator_body",
    "operator_body_relation", "operator_bounds", "differential", "array_entry",
    "array_entry_list", "matrix_row", "matrix_cell", "system_relation",
    "system_relation_list", "function_name", "function_argument",
    "function_argument_list", "function_left", "function_right", "sequence_term",
    "nary_term", "vector_operand", "set_predicate", "set_domain", "unit_expression",
    "unit_operand", "unit_exponent", "quantity_value", "quantity_uncertainty",
    "numeric_value", "identifier", "physics_symbol", "chemical_element", "stoichiometric_coefficient",
    "formula_group_multiplier", "chemical_formula", "formula_group", "reaction_side",
    "reaction_species", "atom_count_script", "charge_script", "isotope_formula",
    "reaction_condition", "reaction_catalyst", "general_expression", "general_relation",
    "set_left_operand", "set_right_operand", "relation_lhs", "relation_rhs",
    "additive_left_operand", "additive_right_operand", "multiplicative_left_operand",
    "multiplicative_right_operand", "unary_operand", "angle_operand",
    "quantified_expression",
]
NotationStructureKind = Literal[
    "expression", "component_list", "fraction", "script_cluster", "radical", "accent",
    "tuple_or_array", "array", "matrix", "system", "large_operator_application",
    "integral_application", "operator_bounds", "power", "fence", "nary_expression",
    "function_application", "function_composition", "prime_qualified_expression", "vector_expression", "chemical_formula",
    "formula_group", "chemical_species", "chemical_reaction", "reaction_side",
    "set_expression", "set_builder", "quantified_expression", "relation", "equation",
    "definition", "constraint", "quantity", "unit_expression", "sequence",
    "physics_pattern", "differential_term",
]
ComponentListKind = Literal[
    "script_operand_list", "prescript_operand_list", "array_entry_list",
    "system_relation_list", "function_argument_list", "matrix_row",
]

MAX_PARSE_ALTERNATIVES = 64
MAX_MATERIALIZATION_COMBINATIONS = 20_000
MAX_MATERIALIZATION_EXPANSION_ATTEMPTS = 100_000
MAX_NESTING_DEPTH = 64
MAX_PRODUCTION_STEPS = 20_000
MAX_REGION_TOKENS = 256
MAX_LEXICAL_ALTERNATIVES = 8
MAX_TOKEN_TEXT_LENGTH = 64
MAX_EARLEY_ALTERNATIVES_PER_STATE = 32
MAX_EARLEY_ALTERNATIVES_PER_NODE = 64
MAX_EARLEY_CHART_STATES = 100_000
MAX_EARLEY_FOREST_NODES = 100_000

AdmissionDisposition = Literal[
    "STRUCTURAL_ROOT", "STRUCTURAL_COMPONENT", "TRANSPARENT_WRAPPER",
    "LEXICAL_ONLY", "CONDITIONAL_ROOT", "CONDITIONAL_COMPONENT",
]
RhsPositionKind = Literal["child", "token", "marker"]
RhsOrdinalMode = Literal["fixed", "append"]
RhsChildComponentKind = Literal[
    "child_hypothesis", "role_only_projection", "marker_bundle",
]
PrerequisiteStatus = Literal["satisfied", "violated", "unknown"]
PhysicsPatternAdmissionState = Literal[
    "candidate_only", "deferred_m3", "deferred_owner_adjudication",
]


class GrammarAdmissionConfigurationError(ValueError):
    """The exact grammar, admission registry or role map is inconsistent."""


@dataclass(frozen=True, slots=True)
class GrammarVersionProvenance:
    grammar_version: str = GRAMMAR_VERSION
    convention_profile_version: str = CONVENTION_PROFILE_VERSION
    parser_version: str = PARSER_VERSION
    materializer_version: str = MATERIALIZER_VERSION
    manifest_version: str = MANIFEST_VERSION
    admission_registry_version: str = PRODUCTION_ADMISSION_VERSION
    rhs_role_map_version: str = RHS_ROLE_MAP_VERSION

    def as_dict(self) -> dict[str, str]:
        return {
            "grammar": self.grammar_version,
            "conventions": self.convention_profile_version,
            "parser": self.parser_version,
            "materializer": self.materializer_version,
            "manifest": self.manifest_version,
            "admission_registry": self.admission_registry_version,
            "rhs_role_map": self.rhs_role_map_version,
        }


@dataclass(frozen=True, slots=True)
class RhsRolePosition:
    rhs_index: int
    position_kind: RhsPositionKind
    role: str
    ordinal: int | None = None
    ordinal_mode: RhsOrdinalMode = "fixed"
    child_component_kind: RhsChildComponentKind | None = None
    parse_component_role: ParseComponentRole | None = None


@dataclass(frozen=True, slots=True)
class RhsRoleMap:
    production_id: str
    positions: tuple[RhsRolePosition, ...]


@dataclass(frozen=True, slots=True)
class SD05ProductionAdmission:
    production_id: str
    grammar_version: str
    manifest_entry: GrammarManifestEntry
    lhs_rhs_digest: str
    production_aliases: tuple[str, ...]
    disposition: AdmissionDisposition
    structure_kind: str | None
    component_list_kind_options: tuple[str, ...]
    completeness: str
    allowed_parse_contexts: tuple[ParseAdmissionContext, ...]
    allowed_parse_component_roles: tuple[ParseComponentRole, ...]
    rhs_role_map: RhsRoleMap
    authorized_component_requests: tuple[
        tuple[int, RhsPositionKind, NotationStructureComponentRole, ParseComponentRole], ...
    ]
    prerequisite_validator_ids: tuple[str, ...]
    condition_validator_id: str | None
    role_only_component: bool
    registry_record_id: str


@dataclass(frozen=True, slots=True)
class PrerequisiteEvaluation:
    prerequisite_id: str
    status: PrerequisiteStatus
    evidence_ids: tuple[str, ...] = ()
    source_token_ids: tuple[str, ...] = ()
    reason_codes: tuple[str, ...] = ()
    policy_adjudication_ids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class PhysicsPatternRule:
    rule_id: str
    production_id: str
    source_shape: str
    ordered_token_texts: tuple[str, ...]
    adjacency_policy: tuple[str, ...]
    negative_control_ids: tuple[str, ...]
    required_condition_ids: tuple[str, ...]
    admission_state: PhysicsPatternAdmissionState


PHYSICS_PATTERN_RULES_VERSION = "sd05-physics-pattern-rules-1.0"
PHYSICS_PATTERN_RULES: tuple[PhysicsPatternRule, ...] = (
    PhysicsPatternRule(
        "physics.quantity_relation.v1",
        "sd05.physics_style.quantity_relation.v1",
        "complete relation with one exact-interval quantity operand",
        (),
        ("relation_operand_interval_exact", "owner_scope_exact"),
        ("generic-variable-relation", "unit-descendant-outside-operand"),
        (),
        "candidate_only",
    ),
    PhysicsPatternRule(
        "physics.vector_relation.v1",
        "sd05.physics_style.quantity_relation.v1",
        "complete relation with an exact-interval decorated vector operand",
        (),
        ("relation_operand_interval_exact", "owner_scope_exact"),
        ("bold-font-only", "nearby-arrow-only"),
        ("m3.vector_decoration_attachment",),
        "deferred_m3",
    ),
    PhysicsPatternRule(
        "physics.differential_relation.v1",
        "sd05.physics_style.quantity_relation.v1",
        "complete relation with an exact-interval differential/operator operand",
        (),
        ("relation_operand_interval_exact", "owner_scope_exact"),
        ("variable-named-d", "unrelated-calculus-descendant"),
        ("sd06.sd07.operator_limits",),
        "candidate_only",
    ),
    PhysicsPatternRule(
        "physics.uncertainty_relation.v1",
        "sd05.physics_style.quantity_relation.v1",
        "complete measured value with attached plus-minus and unit",
        (),
        ("uncertainty_attached_to_value", "unit_covers_complete_value"),
        ("unrelated-plusminus", "unit-on-other-operand"),
        (),
        "candidate_only",
    ),
    PhysicsPatternRule(
        "physics.fma.v1",
        "sd05.physics_style.F_ma.v1",
        "exact source sequence F = ma",
        ("F", "=", "ma"),
        ("source_order_exact", "token_identity_exact"),
        ("prose-mention", "ordinary-variable-product"),
        ("m2.phy01.pattern_adjudication",),
        "deferred_owner_adjudication",
    ),
    PhysicsPatternRule(
        "physics.v2_u2_2as.v1",
        "sd05.physics_style.v_squared_relation.v1",
        "exact Unicode-superior velocity relation sequence",
        ("v", "²", "=", "u", "²", "+", "2", "as"),
        ("source_order_exact", "unicode_superscript_exact", "owner_scope_exact"),
        ("caret-power-syntax", "spaced-a-s", "ordinary-raised-ascii-2"),
        ("m2.phy01.pattern_adjudication",),
        "deferred_owner_adjudication",
    ),
)

_RELATIONS = frozenset({
    "=", "≡", "≈", "≠", "<", ">", "≤", "≥", "∈", "∉", "⊂", "⊆",
    "⊃", "⊇", "⊄", "⊈", "⊉", "⊊", "⊋", "∋", "∌", "∝", "∼", "≅",
    "≃", "≢", "≪", "≫", "∣", "∤", "→", "↔", "⇌", "⇒", "⇔", "∥",
    "⊥", "∠", ":", "->", "<->", "=>", "<=", ">=", "!=", "==", ":=", "<=>",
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


def _role_positions(
    production_id: str,
    *,
    children: tuple[tuple[int, str, int | None], ...] = (),
    tokens: tuple[tuple[int, str, int | None], ...] = (),
    markers: tuple[tuple[int, str], ...] = (),
    role_only_children: tuple[int, ...] = (),
    marker_bundle_children: tuple[int, ...] = (),
    appended_ordinals: tuple[int, ...] = (),
    parse_role_overrides: Mapping[int, ParseComponentRole] | None = None,
) -> tuple[RhsRolePosition, ...]:
    positions: dict[int, RhsRolePosition] = {}

    def parse_role(role: str) -> ParseComponentRole | None:
        return cast("ParseComponentRole", role) if role in get_args(ParseComponentRole) else None

    for index, role, ordinal in children:
        positions[index] = RhsRolePosition(
            rhs_index=index,
            position_kind="child",
            role=role,
            ordinal=ordinal,
            ordinal_mode="append" if index in appended_ordinals else "fixed",
            child_component_kind=(
                "marker_bundle" if index in marker_bundle_children
                else "role_only_projection" if index in role_only_children
                else "child_hypothesis"
            ),
            parse_component_role=(parse_role_overrides or {}).get(
                index,
                parse_role(role),
            ),
        )
    for index, role, ordinal in tokens:
        positions[index] = RhsRolePosition(
            rhs_index=index,
            position_kind="token",
            role=role,
            ordinal=ordinal,
            parse_component_role=(
                parse_role_overrides or {}
            ).get(index, parse_role(role)),
        )
    for index, role in markers:
        positions[index] = RhsRolePosition(
            rhs_index=index,
            position_kind="marker",
            role=role,
        )
    return tuple(positions[index] for index in sorted(positions))


_PARSE_COMPONENT_ROLES_BY_NONTERMINAL: Mapping[str, tuple[ParseComponentRole, ...]] = MappingProxyType({
    "Expression": (
        "general_expression", "script_base", "script_operand", "prime_base", "fraction_numerator",
        "fraction_denominator", "radical_index", "radicand", "accent_base",
        "operator_lower_limit", "operator_upper_limit", "operator_body", "array_entry",
        "function_argument", "sequence_term", "vector_operand", "set_domain",
    ),
    "Relation": ("general_relation", "system_relation", "set_predicate", "operator_body"),
    "Equation": (
        "general_expression", "general_relation", "script_base", "script_operand",
        "fraction_numerator", "fraction_denominator", "radical_index", "radicand",
        "accent_base", "operator_lower_limit", "operator_upper_limit", "operator_body",
        "array_entry", "function_argument", "sequence_term", "vector_operand", "set_domain",
        "system_relation", "set_predicate",
    ),
    "Definition": (
        "general_expression", "general_relation", "script_base", "script_operand",
        "fraction_numerator", "fraction_denominator", "radical_index", "radicand",
        "accent_base", "operator_lower_limit", "operator_upper_limit", "operator_body",
        "array_entry", "function_argument", "sequence_term", "vector_operand", "set_domain",
        "system_relation", "set_predicate",
    ),
    "Constraint": (
        "general_expression", "general_relation", "script_base", "script_operand",
        "fraction_numerator", "fraction_denominator", "radical_index", "radicand",
        "accent_base", "operator_lower_limit", "operator_upper_limit", "operator_body",
        "array_entry", "function_argument", "sequence_term", "vector_operand", "set_domain",
        "system_relation", "set_predicate",
    ),
    "SetRelation": (
        "general_expression", "general_relation", "script_base", "script_operand",
        "fraction_numerator", "fraction_denominator", "radical_index", "radicand",
        "accent_base", "operator_lower_limit", "operator_upper_limit", "operator_body",
        "array_entry", "function_argument", "sequence_term", "vector_operand", "set_domain",
        "system_relation", "set_predicate",
    ),
    "Postfix": (
        "general_expression", "script_base", "script_operand", "prime_base",
        "script_operand_list", "prescript_operand_list",
        "fraction_numerator", "fraction_denominator", "radical_index", "radicand",
        "function_argument", "operator_body", "operator_lower_limit",
        "operator_upper_limit",
    ),
    "Primary": (
        "general_expression", "script_base", "script_operand", "prime_base",
        "function_argument", "function_name", "radicand", "array_entry",
    ),
    "UnitExpression": ("unit_expression",),
    "ChemicalFormula": ("chemical_formula", "general_expression"),
    "FormulaGroup": ("formula_group",),
    "ReactionSide": ("reaction_side",),
    "ChemicalReaction": (
        "reaction_side", "reaction_condition", "reaction_catalyst", "general_expression",
    ),
    "DifferentialTerm": ("general_expression", "differential"),
    "DifferentialAttachment": ("differential",),
    "DifferentialAtom": ("differential_marker",),
    "ArgumentList": ("function_argument_list",),
    "ScriptOperand": ("script_operand",),
    "ScriptOperandList": ("script_operand_list", "prescript_operand_list"),
    "ArrayEntryTail": ("array_entry_list",),
    "SystemRelationTail": ("system_relation_list",),
    "IntegralBounds": ("operator_bounds",),
    "IntegralBody": ("operator_body",),
    "IntegralOperator": ("operator_glyph",),
})


_MARKER_TERMINALS = frozenset({
    "@additive", "@angle_prefix", "@bar", "@charge_script", "@close_brace",
    "@close_bracket", "@close_paren", "@composition", "@constraint_relation",
    "@comma", "@differential", "@division", "@ellipsis",
    "@equality", "@integral", "@large_operator", "@lower_marker", "@multiplicative",
    "@nabla", "@open_brace", "@open_bracket", "@open_paren", "@participant_separator",
    "@isotope_prefix", "@open_paren_adjacent", "@phase_marker", "@plusminus", "@power",
    "@prefix", "@prime", "@quantifier", "@radical",
    "@reaction_arrow", "@relation", "@set_operator", "@set_relation", "@upper_marker",
    "@vector_operator",
})

_CHILD_ROLE_ROWS: Mapping[
    str, tuple[tuple[int, str, int | None], ...]
] = MappingProxyType({
    "sd05.relation.binary.v1": ((0, "relation_lhs", 0), (2, "relation_rhs", 0)),
    "sd05.relation.chain.left.v1": ((0, "relation_lhs", 0), (2, "relation_rhs", 1)),
    "sd05.relation.chain.right.v1": ((0, "relation_lhs", 0), (2, "relation_rhs", 1)),
    "sd05.expression.additive.binary.v1": ((0, "additive_left_operand", 0), (2, "additive_right_operand", 0)),
    "sd05.expression.additive.binary.right.v1": ((0, "additive_left_operand", 0), (2, "additive_right_operand", 0)),
    "sd05.expression.multiplicative.v1": ((0, "multiplicative_left_operand", 0), (2, "multiplicative_right_operand", 0)),
    "sd05.expression.multiplicative.division.right.v1": ((0, "multiplicative_left_operand", 0), (2, "multiplicative_right_operand", 0)),
    "sd05.expression.juxtaposition.standard.v1": ((0, "multiplicative_left_operand", 0), (1, "multiplicative_right_operand", 0)),
    "sd05.expression.juxtaposition.v1": ((0, "multiplicative_left_operand", 0), (1, "multiplicative_right_operand", 0)),
    "sd05.expression.power.v1": ((0, "power_base", 0), (2, "power_exponent", 0)),
    "sd05.expression.power.unary_tighter.v1": ((0, "power_base", 0), (2, "power_exponent", 0)),
    "sd05.expression.unary.v1": ((1, "unary_operand", 0),),
    "sd05.expression.unary.tight_prefix.v1": ((1, "unary_operand", 0),),
    "sd05.expression.grouped.v1": ((1, "general_expression", 0),),
    "sd05.expression.grouped.bracket.v1": ((1, "general_expression", 0),),
    "sd05.expression.adjacent.grouped.v1": ((1, "general_expression", 0),),
    "sd05.function.application.v1": ((2, "function_argument_list", 0),),
    "sd05.function.application.ambiguous.v1": ((2, "function_argument_list", 0),),
    "sd05.function.composition.v1": ((0, "function_left", 0), (2, "function_right", 0)),
    "sd05.quantity.numeric_unit_expression.v1": ((1, "unit_expression", 0),),
    "sd05.quantity.measured_value_uncertainty.v1": ((3, "unit_expression", 0),),
    "sd05.quantity.unit_product.v1": ((0, "unit_operand", 0), (2, "unit_operand", 1)),
    "sd05.quantity.unit_power.v1": ((0, "unit_operand", 0),),
    "sd05.quantity.unit_operation.v1": ((0, "unit_operand", 0), (2, "unit_operand", 1)),
    "sd05.quantity.unit_juxtaposition.v1": ((0, "unit_operand", 0),),
    "sd05.quantity.unit_juxtaposition.spaced.v1": ((0, "unit_operand", 0),),
    "sd05.chemistry.formula.group.v1": ((0, "formula_group", 0),),
    "sd05.chemistry.formula_group.composition.v1": ((0, "chemical_formula", 0), (1, "formula_group", 0)),
    "sd05.chemistry.formula_group.parenthesis.v1": ((1, "chemical_formula", 0),),
    "sd05.chemistry.formula_group.bracket.v1": ((1, "chemical_formula", 0),),
    "sd05.chemistry.formula_composition.v1": ((0, "chemical_formula", 0),),
    "sd05.chemistry.atom_count_subscript.v1": ((0, "chemical_formula", 0), (1, "atom_count_script", 0)),
    "sd05.chemistry.reaction_side.species.v1": ((0, "chemical_formula", 0),),
    "sd05.chemistry.reaction_side.composition.v1": ((0, "reaction_species", 0), (2, "reaction_species", 1)),
    "sd05.chemistry.reaction_arrow.v1": ((0, "reaction_side", 0), (2, "reaction_side", 1)),
    "sd05.calculus.integral_application.v1": ((0, "integral_glyph", 0), (1, "operator_bounds", 0), (2, "operator_body", 0), (3, "differential", 0)),
    "sd05.calculus.integral_bounds.v1": ((1, "operator_lower_limit", 0), (3, "operator_upper_limit", 0)),
    "sd05.calculus.integral_body.v1": ((0, "operator_body", 0),),
    "sd05.calculus.differential_attachment.v1": ((0, "differential_mark", 0),),
    "sd05.calculus.integral_application.indefinite.v1": ((0, "integral_glyph", 0), (1, "operator_body", 0), (2, "differential_mark", 0)),
    "sd05.calculus.integral_application.open.v1": ((0, "integral_glyph", 0), (1, "operator_body", 0), (2, "differential_mark", 0)),
    "sd05.calculus.differential_term.v1": ((0, "general_expression", 0), (1, "differential_mark", 0)),
    "sd05.operator.incomplete_body.v1": ((2, "operator_lower_limit", 0), (4, "operator_upper_limit", 0)),
    "sd05.vector_calculus.operator_application.v1": ((2, "vector_operand", 0),),
    "sd05.array.separated_entries.v1": ((1, "array_entry", 0), (3, "array_entry", 1)),
    "sd05.array.separated_entries.bracket.v1": ((1, "array_entry", 0), (3, "array_entry", 1)),
    "sd05.array.entry_tail.single.v1": ((0, "array_entry", 1),),
    "sd05.array.entry_tail.append.v1": ((0, "array_entry_list", 0), (2, "array_entry", None)),
    "sd05.array.separated_entries.recursive.v1": ((1, "array_entry", 0), (3, "array_entry_list", 1)),
    "sd05.array.separated_entries.bracket_recursive.v1": ((1, "array_entry", 0), (3, "array_entry_list", 1)),
    "sd05.system.comma_separated_relations.v1": ((1, "system_relation", 0), (3, "system_relation", 1)),
    "sd05.system.comma_separated_relations.unbraced.v1": ((0, "system_relation", 0), (2, "system_relation", 1)),
    "sd05.system.relation_tail.single.v1": ((0, "system_relation", 1),),
    "sd05.system.relation_tail.append.v1": ((0, "system_relation_list", 0), (2, "system_relation", None)),
    "sd05.system.comma_separated_relations.recursive.v1": ((1, "system_relation", 0), (3, "system_relation_list", 1)),
    "sd05.system.comma_separated_relations.unbraced_recursive.v1": ((0, "system_relation", 0), (2, "system_relation_list", 1)),
    "sd05.function.argument_list.single.v1": ((0, "function_argument", 0),),
    "sd05.function.argument_list.pair.v1": ((0, "function_argument", 0), (2, "function_argument", 1)),
    "sd05.function.argument_list.nary.v1": ((0, "function_argument_list", 0), (2, "function_argument", None)),
    "sd05.function.large_operator.application.v1": ((2, "function_argument_list", 0),),
    "sd05.expression.nary.sequence.v1": (),
    "sd05.expression.nary.pair.v1": (),
    "sd05.sequence.parenthesized_ellipsis.v1": ((1, "sequence_term", 0), (3, "sequence_term", 1)),
    "sd05.expression.large_operator.v1": ((0, "operator_body", 0),),
    "sd05.expression.nary.v1": ((0, "nary_term", 0),),
    "sd05.equation.equality.v1": ((0, "relation_lhs", 0), (2, "relation_rhs", 0)),
    "sd05.definition.assignment.v1": ((0, "relation_lhs", 0), (2, "relation_rhs", 0)),
    "sd05.constraint.relation.v1": ((0, "relation_lhs", 0), (2, "relation_rhs", 0)),
    "sd05.sets_logic.relation.v1": ((0, "relation_lhs", 0), (2, "relation_rhs", 0)),
    "sd05.sets_logic.binary.v1": ((0, "set_left_operand", 0), (2, "set_right_operand", 0)),
    "sd05.sets_logic.set_builder.v1": ((1, "set_predicate", 0), (3, "set_domain", 0)),
    "sd05.sets_logic.quantifier.v1": ((1, "quantified_expression", 0), (3, "relation_rhs", 0)),
    "sd05.geometry.angle_prefix.v1": ((1, "angle_operand", 0),),
    "sd05.operator.application.v1": ((3, "operator_body_relation", 0), (6, "operator_upper_limit", 0), (7, "operator_body", 0)),
    "sd05.operator.application.simple.v1": ((1, "operator_body", 0),),
    "sd05.operator.large.postfix.v1": ((0, "operator_glyph", 0), (2, "operator_upper_limit", 0)),
    "sd05.expression.quantity.v1": ((0, "quantity_value", 0),),
    "sd05.expression.chemical.v1": ((0, "chemical_formula", 0),),
    "sd05.expression.set.v1": ((0, "general_expression", 0),),
    "sd05.expression.vector.v1": ((0, "vector_operand", 0),),
    "sd05.expression.array.v1": ((0, "array_entry_list", 0),),
    "sd05.expression.radical_expression.v1": ((0, "radicand", 0),),
    "sd05.expression.function_composition.v1": ((0, "function_left", 0),),
    "sd05.expression.radical.v1": ((1, "radicand", 0),),
    "sd05.sequence.ellipsis.v1": ((0, "sequence_term", 0), (2, "sequence_term", 1)),
    "sd05.chemistry.charge_candidate.v1": ((0, "chemical_formula", 0),),
    "sd05.chemistry.isotope_prefix.v1": ((1, "chemical_formula", 0),),
    "sd05.chemistry.phase_marker.v1": ((0, "chemical_formula", 0),),
    "sd05.chemistry.stoichiometric_coefficient.v1": ((1, "chemical_formula", 0),),
    "sd05.chemistry.formula_composition.unpositioned.v1": ((0, "chemical_formula", 0), (2, "chemical_formula", 1)),
    "sd05.chemistry.formula_composition.unpositioned_suffix.v1": ((0, "chemical_formula", 0),),
    "sd05.chemistry.reaction_side.species_coefficient.v1": ((1, "chemical_formula", 0),),
    "sd05.script_operand.superscript.v1": ((1, "script_operand", 0),),
    "sd05.script_operand.subscript.v1": ((1, "script_operand", 0),),
    "sd05.script_operand.superscript.braced.v1": ((2, "script_operand", 0),),
    "sd05.script_operand.subscript.braced.v1": ((2, "script_operand", 0),),
    "sd05.script_operand_list.single.v1": ((0, "script_operand", 0),),
    "sd05.script_operand_list.recursive.v1": ((0, "script_operand_list", 0), (1, "script_operand", None)),
    "sd05.expression.script_attachment.postfix_list.v1": ((0, "script_base", 0), (1, "script_operand_list", 0)),
    "sd05.expression.script_attachment.prescript_list.v1": ((0, "prescript_operand_list", 0), (1, "script_base", 0)),
    "sd05.expression.script_attachment.both_lists.v1": ((0, "prescript_operand_list", 0), (1, "script_base", 0), (2, "script_operand_list", 0)),
    "sd05.expression.script_attachment.unary_postfix_list.v1": ((0, "script_base", 0), (1, "script_operand_list", 0)),
    "sd05.expression.script_attachment.unary_prescript_list.v1": ((0, "prescript_operand_list", 0), (1, "script_base", 0)),
    "sd05.expression.script_attachment.unary_both_lists.v1": ((0, "prescript_operand_list", 0), (1, "script_base", 0), (2, "script_operand_list", 0)),
    "sd05.expression.script_attachment.prescript_anchor.v1": ((0, "prescript_anchor", 0), (1, "prescript_operand_list", 0), (2, "script_base", 0)),
    "sd05.expression.script_attachment.prescript_anchor_both.v1": ((0, "prescript_anchor", 0), (1, "prescript_operand_list", 0), (2, "script_base", 0), (3, "script_operand_list", 0)),
    "notation.prime.postfix.v1": ((0, "prime_base", 0),),
    "notation.expression.script_attachment.after_prime.v1": ((0, "script_base", 0), (1, "script_operand_list", 0)),
    "notation.function.application.prime.v1": ((0, "function_name", 0), (2, "function_argument_list", 0)),
})

_APPENDED_ORDINAL_POSITIONS: Mapping[str, tuple[int, ...]] = MappingProxyType({
    "sd05.array.entry_tail.append.v1": (2,),
    "sd05.system.relation_tail.append.v1": (2,),
    "sd05.function.argument_list.nary.v1": (2,),
    "sd05.script_operand_list.recursive.v1": (1,),
})

_ROLE_ONLY_CHILD_POSITIONS: Mapping[str, tuple[int, ...]] = MappingProxyType({
    "sd05.script_operand.superscript.v1": (1,),
    "sd05.script_operand.subscript.v1": (1,),
    "sd05.script_operand.superscript.braced.v1": (2,),
    "sd05.script_operand.subscript.braced.v1": (2,),
    "sd05.script_operand_list.single.v1": (0,),
    "sd05.script_operand_list.recursive.v1": (1,),
    "sd05.chemistry.atom_count_subscript.v1": (1,),
    "sd05.expression.indexed_radical.v1": (0,),
    "notation.prime.postfix.v1": (0,),
})

_MARKER_BUNDLE_CHILD_POSITIONS: Mapping[str, tuple[int, ...]] = MappingProxyType({
    "sd05.expression.script_attachment.prescript_anchor.v1": (0,),
    "sd05.expression.script_attachment.prescript_anchor_both.v1": (0,),
    "sd05.calculus.integral_application.v1": (0,),
    "sd05.calculus.integral_application.indefinite.v1": (0, 2),
    "sd05.calculus.integral_application.open.v1": (0, 2),
    "sd05.calculus.differential_attachment.v1": (0,),
    "sd05.calculus.differential_term.v1": (1,),
    "sd05.operator.large.postfix.v1": (0,),
})

_PARSE_ROLE_POSITION_OVERRIDES: Mapping[
    str, Mapping[int, ParseComponentRole]
] = MappingProxyType({
    "sd05.calculus.integral_application.v1": MappingProxyType({0: "operator_glyph"}),
    "sd05.calculus.integral_application.indefinite.v1": MappingProxyType({0: "operator_glyph", 2: "differential_marker"}),
    "sd05.calculus.integral_application.open.v1": MappingProxyType({0: "operator_glyph", 2: "differential_marker"}),
    "sd05.calculus.differential_attachment.v1": MappingProxyType({0: "differential_marker"}),
    "sd05.calculus.differential_term.v1": MappingProxyType({1: "differential_marker"}),
    "sd05.operator.large.postfix.v1": MappingProxyType({0: "operator_glyph"}),
})

_TOKEN_ROLE_ROWS: Mapping[
    str, tuple[tuple[int, str, int | None], ...]
] = MappingProxyType({
    "sd05.script_operand.unicode.v1": ((0, "script_operand", 0),),
    "sd05.primary.number.v1": ((0, "numeric_value", 0),),
    "sd05.expression.adjacent.number.v1": ((0, "numeric_value", 0),),
    "sd05.lexical.identifier_alternative.v1": ((0, "identifier", 0),),
    "sd05.expression.adjacent.identifier.v1": ((0, "identifier", 0),),
    "sd05.primary.unit.v1": ((0, "unit_expression", 0),),
    "sd05.expression.adjacent.unit.v1": ((0, "unit_expression", 0),),
    "sd05.quantity.unit_atom.v1": ((0, "unit_expression", 0),),
    "sd05.expression.adjacent.element.v1": ((0, "chemical_element", 0),),
    "sd05.chemistry.element.v1": ((0, "chemical_element", 0),),
    "sd05.chemistry.element_sequence.v1": ((0, "chemical_formula", 0),),
    "sd05.function.application.v1": ((0, "function_name", 0),),
    "sd05.function.application.ambiguous.v1": ((0, "identifier", 0),),
    "sd05.function.application.adjacent.v1": ((0, "function_name", 0), (1, "identifier", 0)),
    "sd05.function.application.adjacent_factor.v1": ((0, "function_name", 0), (1, "identifier", 0)),
    "sd05.function.power_application.v1": ((0, "identifier", 0), (2, "numeric_value", 0)),
    "sd05.expression.function_power.script.v1": ((0, "function_name", 0), (1, "script_operand", 0), (2, "identifier", 0)),
    "sd05.expression.function_power.spaced.v1": ((0, "function_name", 0), (1, "script_operand", 0)),
    "sd05.expression.function_power.script_argument.v1": ((0, "function_name", 0), (1, "script_operand", 0)),
    "sd05.quantity.numeric_unit.v1": ((0, "quantity_value", 0), (1, "unit_expression", 0)),
    "sd05.quantity.numeric_unit_expression.v1": ((0, "quantity_value", 0),),
    "sd05.quantity.measured_value_uncertainty.v1": ((0, "quantity_value", 0), (2, "quantity_uncertainty", 0)),
    "sd05.quantity.unit_product.v1": ((2, "unit_operand", 1),),
    "sd05.quantity.unit_power.v1": ((2, "unit_exponent", 0),),
    "sd05.quantity.unit_juxtaposition.v1": ((1, "unit_operand", 1),),
    "sd05.quantity.unit_juxtaposition.spaced.v1": ((1, "unit_operand", 1),),
    "sd05.chemistry.formula_group.multiplier.v1": ((1, "formula_group_multiplier", 0),),
    "sd05.chemistry.formula_composition.unpositioned.v1": ((1, "atom_count_script", 0),),
    "sd05.chemistry.formula_composition.unpositioned_suffix.v1": ((1, "atom_count_script", 0),),
    "sd05.chemistry.stoichiometric_coefficient.v1": ((0, "stoichiometric_coefficient", 0),),
    "sd05.chemistry.reaction_side.species_coefficient.v1": ((0, "stoichiometric_coefficient", 0),),
    "sd05.expression.nary.pair.v1": ((0, "nary_term", 0), (2, "nary_term", 1)),
    "sd05.expression.nary.sequence.v1": ((0, "nary_term", 0), (2, "nary_term", 1), (4, "nary_term", 2)),
    "sd05.physics_style.F_ma.v1": ((0, "physics_symbol", 0), (2, "identifier", 0)),
    "sd05.physics_style.v_squared_relation.v1": (
        (0, "physics_symbol", 0), (1, "script_operand", 0),
        (3, "physics_symbol", 1), (4, "script_operand", 1),
        (6, "numeric_value", 0), (7, "identifier", 0),
    ),
    "sd05.expression.multiplicative.division.single_letter_product.v1": ((3, "identifier", 0),),
    "sd05.calculus.derivative_ratio.v1": ((0, "identifier", 0),),
    "sd05.calculus.derivative_ratio.expanded.v1": ((0, "identifier", 0), (2, "identifier", 1), (3, "identifier", 2)),
})

_MARKER_ROLE_ROWS: Mapping[str, tuple[tuple[int, str], ...]] = MappingProxyType({
    "sd05.script_operand.superscript.v1": ((0, "script_upper_marker"),),
    "sd05.script_operand.superscript.braced.v1": ((0, "script_upper_marker"), (1, "delimiter_open"), (3, "delimiter_close")),
    "sd05.script_operand.subscript.v1": ((0, "script_lower_marker"),),
    "sd05.script_operand.subscript.braced.v1": ((0, "script_lower_marker"), (1, "delimiter_open"), (3, "delimiter_close")),
    "sd05.prescript.anchor.empty_group.v1": ((0, "delimiter_open"), (1, "delimiter_close")),
    "sd05.expression.radical.v1": ((0, "radical_sign"),),
    "sd05.expression.indexed_radical.v1": ((1, "radical_sign"),),
    "sd05.array.separated_entries.v1": ((0, "delimiter_open"), (2, "separator"), (4, "delimiter_close")),
    "sd05.array.separated_entries.bracket.v1": ((0, "delimiter_open"), (2, "separator"), (4, "delimiter_close")),
    "sd05.array.entry_tail.append.v1": ((1, "separator"),),
    "sd05.array.separated_entries.recursive.v1": ((0, "delimiter_open"), (2, "separator"), (4, "delimiter_close")),
    "sd05.array.separated_entries.bracket_recursive.v1": ((0, "delimiter_open"), (2, "separator"), (4, "delimiter_close")),
    "sd05.system.comma_separated_relations.v1": ((0, "delimiter_open"), (2, "separator"), (4, "delimiter_close")),
    "sd05.system.comma_separated_relations.unbraced.v1": ((1, "separator"),),
    "sd05.system.relation_tail.append.v1": ((1, "separator"),),
    "sd05.system.comma_separated_relations.recursive.v1": ((0, "delimiter_open"), (2, "separator"), (4, "delimiter_close")),
    "sd05.system.comma_separated_relations.unbraced_recursive.v1": ((1, "separator"),),
    "sd05.expression.nary.pair.v1": ((1, "separator"),),
    "sd05.expression.nary.sequence.v1": ((1, "separator"), (3, "separator")),
    "sd05.sequence.parenthesized_ellipsis.v1": ((0, "delimiter_open"), (2, "separator"), (4, "separator"), (5, "ellipsis_marker"), (6, "delimiter_close")),
    "sd05.calculus.integral_bounds.v1": ((0, "operator_lower_marker"), (2, "operator_upper_marker")),
    "sd05.calculus.integral_operator.v1": ((0, "integral_glyph"),),
    "sd05.primary.integral_operator.v1": ((0, "integral_glyph"),),
    "sd05.operator.large.v1": ((0, "integral_glyph"), (1, "operator_lower_marker"), (3, "operator_upper_marker")),
    "sd05.operator.incomplete_body.v1": ((0, "integral_glyph"), (1, "operator_lower_marker"), (3, "operator_upper_marker")),
    "sd05.calculus.differential_atom.v1": ((0, "differential_mark"),),
    "sd05.calculus.derivative_ratio.v1": ((1, "division_marker"), (2, "differential_mark")),
    "sd05.calculus.derivative_ratio.expanded.v1": ((1, "division_marker"),),
    "sd05.calculus.derivative_ratio.differentials.v1": ((0, "differential_mark"), (1, "division_marker"), (2, "differential_mark")),
    "sd05.operator.application.v1": ((0, "operator_glyph"), (1, "operator_lower_marker"), (2, "delimiter_open"), (4, "delimiter_close"), (5, "operator_upper_marker")),
    "sd05.operator.application.simple.v1": ((0, "operator_glyph"),),
    "sd05.primary.large_operator.v1": ((0, "operator_glyph"),),
    "sd05.operator.large.postfix.v1": ((1, "operator_upper_marker"),),
    "sd05.chemistry.charge_candidate.v1": ((1, "charge_marker"),),
    "sd05.chemistry.isotope_prefix.v1": ((0, "isotope_marker"),),
    "sd05.chemistry.phase_marker.v1": ((1, "delimiter_open"), (2, "phase_marker"), (3, "delimiter_close")),
    "sd05.chemistry.reaction_arrow.v1": ((1, "reaction_arrow"),),
    "sd05.chemistry.reaction_side.composition.v1": ((1, "participant_separator"),),
    "sd05.function.application.v1": ((1, "delimiter_open"), (3, "delimiter_close")),
    "sd05.function.application.ambiguous.v1": ((1, "delimiter_open"), (3, "delimiter_close")),
    "sd05.function.argument_list.pair.v1": ((1, "argument_separator"),),
    "sd05.function.argument_list.nary.v1": ((1, "argument_separator"),),
    "sd05.function.composition.v1": ((1, "composition_marker"),),
    "sd05.function.power_application.v1": ((1, "power_marker"), (3, "delimiter_open"), (5, "delimiter_close")),
    "sd05.relation.binary.v1": ((1, "relation_marker"),),
    "sd05.equation.equality.v1": ((1, "equality_marker"),),
    "sd05.physics_style.F_ma.v1": ((1, "equality_marker"),),
    "sd05.physics_style.v_squared_relation.v1": ((2, "equality_marker"), (5, "additive_operator")),
    "sd05.definition.assignment.v1": ((1, "definition_marker"),),
    "sd05.constraint.relation.v1": ((1, "constraint_marker"),),
    "sd05.expression.additive.binary.v1": ((1, "additive_operator"),),
    "sd05.expression.additive.binary.right.v1": ((1, "additive_operator"),),
    "sd05.expression.multiplicative.v1": ((1, "multiplicative_operator"),),
    "sd05.expression.multiplicative.division.right.v1": ((1, "division_marker"),),
    "sd05.expression.multiplicative.division.single_letter_product.v1": ((1, "division_marker"),),
    "sd05.expression.power.v1": ((1, "power_marker"),),
    "sd05.expression.power.unary_tighter.v1": ((1, "power_marker"),),
    "sd05.expression.unary.v1": ((0, "prefix_operator"),),
    "sd05.expression.unary.tight_prefix.v1": ((0, "prefix_operator"),),
    "sd05.geometry.angle_prefix.v1": ((0, "angle_prefix"),),
    "sd05.expression.grouped.v1": ((0, "delimiter_open"), (2, "delimiter_close")),
    "sd05.expression.grouped.bracket.v1": ((0, "delimiter_open"), (2, "delimiter_close")),
    "sd05.expression.adjacent.grouped.v1": ((0, "delimiter_open"), (2, "delimiter_close")),
    "sd05.chemistry.formula_group.parenthesis.v1": ((0, "delimiter_open"), (2, "delimiter_close")),
    "sd05.chemistry.formula_group.bracket.v1": ((0, "delimiter_open"), (2, "delimiter_close")),
    "sd05.sets_logic.set_builder.v1": ((0, "delimiter_open"), (2, "set_builder_bar"), (4, "delimiter_close")),
    "sd05.sets_logic.quantifier.v1": ((0, "quantifier_marker"), (2, "relation_marker")),
    "sd05.sets_logic.binary.v1": ((1, "set_operator_marker"),),
    "sd05.vector_calculus.operator_application.v1": ((0, "nabla_operator"), (1, "vector_operator_marker")),
    "sd05.quantity.measured_value_uncertainty.v1": ((1, "plusminus_marker"),),
    "sd05.quantity.unit_product.v1": ((1, "multiplicative_operator"),),
    "sd05.quantity.unit_power.v1": ((1, "power_marker"),),
    "sd05.quantity.unit_operation.v1": ((1, "division_marker"),),
    "notation.prime.postfix.v1": ((1, "prime_marker"),),
    "notation.function.application.prime.v1": ((1, "delimiter_open"), (3, "delimiter_close")),
})

_MARKER_TERMINALS = frozenset({
    *_MARKER_TERMINALS,
    *(
        production.rhs[index]
        for production in SD05_GRAMMAR_PRODUCTIONS
        for index, _role in _MARKER_ROLE_ROWS.get(production.production_id, ())
    ),
})


def _production_source_attributes(production: GrammarProduction) -> dict[str, str]:
    return dict(production.attributes)


def _build_rhs_role_map(production: GrammarProduction) -> RhsRoleMap:
    explicit = _role_positions(
        production.production_id,
        children=_CHILD_ROLE_ROWS.get(production.production_id, ()),
        tokens=_TOKEN_ROLE_ROWS.get(production.production_id, ()),
        markers=_MARKER_ROLE_ROWS.get(production.production_id, ()),
        role_only_children=_ROLE_ONLY_CHILD_POSITIONS.get(production.production_id, ()),
        marker_bundle_children=_MARKER_BUNDLE_CHILD_POSITIONS.get(
            production.production_id, ()
        ),
        appended_ordinals=_APPENDED_ORDINAL_POSITIONS.get(production.production_id, ()),
        parse_role_overrides=_PARSE_ROLE_POSITION_OVERRIDES.get(production.production_id),
    )
    explicit_by_index = {item.rhs_index: item for item in explicit}
    if len(explicit_by_index) != len(explicit):
        raise GrammarAdmissionConfigurationError(
            f"duplicate explicit RHS role index in {production.production_id}"
        )
    if any(index < 0 or index >= len(production.rhs) for index in explicit_by_index):
        raise GrammarAdmissionConfigurationError(
            f"out-of-range RHS role index in {production.production_id}"
        )

    positions: list[RhsRolePosition] = []
    for index, symbol in enumerate(production.rhs):
        position = explicit_by_index.get(index)
        is_terminal = symbol.startswith("@")
        if position is None:
            if not is_terminal:
                position = RhsRolePosition(
                    rhs_index=index,
                    position_kind="child",
                    role=f"untyped_child[{index}]",
                    child_component_kind="child_hypothesis",
                )
            elif symbol in _MARKER_TERMINALS:
                position = RhsRolePosition(
                    rhs_index=index,
                    position_kind="marker",
                    role=f"untyped_marker[{index}]",
                )
            else:
                position = RhsRolePosition(
                    rhs_index=index,
                    position_kind="token",
                    role=f"untyped_token[{index}]",
                )
        if (position.position_kind == "child") == is_terminal:
            raise GrammarAdmissionConfigurationError(
                f"RHS position {index} role kind disagrees with {symbol!r} in "
                f"{production.production_id}"
            )
        if is_terminal and (
            (position.position_kind == "marker") != (symbol in _MARKER_TERMINALS)
        ):
            raise GrammarAdmissionConfigurationError(
                f"RHS terminal classification disagrees with its exact role in {production.production_id}[{index}]"
            )
        if position.position_kind == "marker" and (
            position.role not in get_args(NotationMarkerRole)
            and not position.role.startswith("untyped_marker[")
        ):
            raise GrammarAdmissionConfigurationError(
                f"unknown marker role {position.role!r} in {production.production_id}"
            )
        if (
            position.position_kind == "child"
            and position.child_component_kind == "marker_bundle"
            and position.role not in get_args(NotationMarkerRole)
            and position.role not in get_args(NotationStructureComponentRole)
        ):
            raise GrammarAdmissionConfigurationError(
                f"unknown marker-bundle role {position.role!r} in {production.production_id}"
            )
        if position.position_kind in {"child", "token"} and not (
            position.role.startswith("untyped_")
            or position.role in get_args(NotationStructureComponentRole)
            or (
                position.position_kind == "child"
                and position.child_component_kind == "marker_bundle"
                and (
                    position.role in get_args(NotationMarkerRole)
                    or position.role in get_args(NotationStructureComponentRole)
                )
            )
        ):
            raise GrammarAdmissionConfigurationError(
                f"unknown component role {position.role!r} in {production.production_id}"
            )
        if position.position_kind == "child" and position.child_component_kind is None:
            raise GrammarAdmissionConfigurationError(
                f"child RHS position {index} has no component kind in {production.production_id}"
            )
        positions.append(position)
    return RhsRoleMap(production.production_id, tuple(positions))


def validate_rhs_role_map(
    production: GrammarProduction,
    role_map: RhsRoleMap,
) -> None:
    """Require a total, unique and symbol-kind-compatible RHS partition."""
    if role_map.production_id != production.production_id:
        raise GrammarAdmissionConfigurationError("RHS role map production ID mismatch")
    indices = tuple(item.rhs_index for item in role_map.positions)
    if indices != tuple(range(len(production.rhs))):
        raise GrammarAdmissionConfigurationError(
            f"RHS roles must partition every position exactly once for {production.production_id}"
        )
    for symbol, position in zip(production.rhs, role_map.positions, strict=True):
        is_terminal = symbol.startswith("@")
        if (position.position_kind == "child") == is_terminal:
            raise GrammarAdmissionConfigurationError(
                f"RHS role partition has a type mismatch for {production.production_id}[{position.rhs_index}]"
            )
        if is_terminal and (
            (position.position_kind == "marker") != (symbol in _MARKER_TERMINALS)
        ):
            raise GrammarAdmissionConfigurationError(
                f"RHS terminal role mismatch for {production.production_id}[{position.rhs_index}]"
            )
        if position.position_kind == "marker" and (
            position.role not in get_args(NotationMarkerRole)
            and not position.role.startswith("untyped_marker[")
        ):
            raise GrammarAdmissionConfigurationError("RHS marker role is not registered")
        if (
            position.position_kind == "child"
            and position.child_component_kind == "marker_bundle"
            and position.role not in get_args(NotationMarkerRole)
            and position.role not in get_args(NotationStructureComponentRole)
        ):
            raise GrammarAdmissionConfigurationError("RHS marker-bundle role is not registered")
        if position.position_kind in {"child", "token"} and not (
            position.role.startswith("untyped_")
            or position.role in get_args(NotationStructureComponentRole)
            or (
                position.position_kind == "child"
                and position.child_component_kind == "marker_bundle"
                and (
                    position.role in get_args(NotationMarkerRole)
                    or position.role in get_args(NotationStructureComponentRole)
                )
            )
        ):
            raise GrammarAdmissionConfigurationError("RHS component role is not registered")


def _condition_validator_id(entry: GrammarManifestEntry) -> str | None:
    exact_conditions = {
        "notation.expression.script_attachment.after_prime.v1":
            "notation.prime_postfix_base",
        "notation.function.application.prime.v1":
            "notation.prime_function_application",
    }
    if entry.production_id in exact_conditions:
        return exact_conditions[entry.production_id]
    if entry.admission_condition is not None:
        if "PhysicsPatternRule" in entry.admission_condition:
            return "physics_pattern_rule_admission"
        if "notation.prime_postfix_base" in entry.admission_condition:
            return "notation.prime_postfix_base"
        if "notation.prime_function_application" in entry.admission_condition:
            return "notation.prime_function_application"
        if "m2.phy01.pattern_adjudication" in entry.admission_condition:
            return "m2.phy01.pattern_adjudication"
        raise GrammarAdmissionConfigurationError(
            f"unregistered admission condition for {entry.production_id}"
        )
    if entry.production_id == "sd05.lexical.identifier_alternative.v1":
        return "sd05.lexical.identifier_alternative.v1"
    if entry.production_id == "sd05.chemistry.element.v1":
        return "sd05.chemistry.element.v1"
    return None


def _split_prerequisite_ids(attributes: tuple[tuple[str, str], ...]) -> tuple[str, ...]:
    return tuple(sorted({
        prerequisite
        for key, value in attributes
        if key == "structural_prerequisite"
        for prerequisite in value.split("+")
        if prerequisite
    }))


def _allowed_parse_contexts(
    disposition: str,
) -> tuple[ParseAdmissionContext, ...]:
    if disposition == "TRANSPARENT_WRAPPER":
        return ()
    if disposition == "LEXICAL_ONLY":
        return ("operand_component",)
    if disposition in {"STRUCTURAL_COMPONENT", "CONDITIONAL_COMPONENT"}:
        return ("geometry_component",)
    return ("document_root", "geometry_component")


def _record_digest(payload: object) -> str:
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _build_production_admission_registry(
    productions: Sequence[GrammarProduction] = SD05_GRAMMAR_PRODUCTIONS,
) -> Mapping[str, SD05ProductionAdmission]:
    production_by_id = {item.production_id: item for item in productions}
    if len(production_by_id) != len(productions):
        raise GrammarAdmissionConfigurationError("duplicate runtime production IDs")
    parity = validate_manifest(cast("Iterable[GrammarDeclaration]", productions))
    if not parity.is_valid:
        raise GrammarAdmissionConfigurationError(
            "runtime grammar does not match the independent target manifest: "
            f"missing={parity.missing_ids}, extra={parity.extra_ids}, "
            f"mismatches={parity.field_mismatches}"
        )
    registry: dict[str, SD05ProductionAdmission] = {}
    for entry in TARGET_GRAMMAR_MANIFEST:
        production = production_by_id[entry.production_id]
        role_map = _build_rhs_role_map(production)
        validate_rhs_role_map(production, role_map)
        allowed_roles = _PARSE_COMPONENT_ROLES_BY_NONTERMINAL.get(entry.lhs, ())
        attrs = _production_source_attributes(production)
        list_options = tuple(
            item.strip() for item in (entry.component_list_kind or "").split(" or ")
            if item.strip()
        )
        role_only = entry.production_id in {
            "sd05.script_operand.unicode.v1",
            "sd05.script_operand.superscript.v1",
            "sd05.script_operand.subscript.v1",
            "sd05.script_operand.superscript.braced.v1",
            "sd05.script_operand.subscript.braced.v1",
            "sd05.quantity.unit_atom.v1",
        }
        lhs_rhs_digest = _record_digest({"lhs": entry.lhs, "rhs": list(entry.rhs)})
        payload = {
            "production_id": entry.production_id,
            "grammar_version": GRAMMAR_VERSION,
            "lhs_rhs_digest": lhs_rhs_digest,
            "disposition": entry.admission_disposition,
            "structure_kind": entry.structure_kind,
            "component_list_kind_options": list_options,
            "completeness": entry.completeness,
            "allowed_parse_contexts": _allowed_parse_contexts(entry.admission_disposition),
            "allowed_parse_component_roles": allowed_roles,
            "rhs_role_map": [
                (
                    item.rhs_index, item.position_kind, item.role, item.ordinal,
                    item.ordinal_mode, item.child_component_kind, item.parse_component_role,
                )
                for item in role_map.positions
            ],
            "authorized_component_requests": tuple(sorted({
                (
                    item.rhs_index, item.position_kind, item.role,
                    item.parse_component_role,
                )
                for item in role_map.positions
                if item.position_kind in {"child", "token"}
                and item.child_component_kind != "marker_bundle"
                and item.parse_component_role is not None
            })),
            "prerequisite_validator_ids": _split_prerequisite_ids(production.attributes),
            "condition_validator_id": _condition_validator_id(entry),
            "role_only_component": role_only,
            "source_attributes": production.attributes,
        }
        registry[entry.production_id] = SD05ProductionAdmission(
            production_id=entry.production_id,
            grammar_version=GRAMMAR_VERSION,
            manifest_entry=entry,
            lhs_rhs_digest=lhs_rhs_digest,
            production_aliases=tuple(
                value for key, value in production.attributes
                if key == "production_aliases"
                for value in value.split(",") if value
            ),
            disposition=entry.admission_disposition,  # type: ignore[arg-type]
            structure_kind=entry.structure_kind,
            component_list_kind_options=list_options,
            completeness=entry.completeness,
            allowed_parse_contexts=_allowed_parse_contexts(entry.admission_disposition),
            allowed_parse_component_roles=allowed_roles,
            rhs_role_map=role_map,
            authorized_component_requests=payload[
                "authorized_component_requests"
            ],  # type: ignore[arg-type]
            prerequisite_validator_ids=_split_prerequisite_ids(production.attributes),
            condition_validator_id=_condition_validator_id(entry),
            role_only_component=role_only,
            registry_record_id=_record_digest(payload),
        )
    return MappingProxyType(registry)


def validate_production_registry(
    productions: Sequence[GrammarProduction] = SD05_GRAMMAR_PRODUCTIONS,
    registry: Mapping[str, SD05ProductionAdmission] | None = None,
) -> bool:
    """Validate the immutable exact-ID admission authority and every RHS map."""
    selected_registry = registry or _build_production_admission_registry(productions)
    by_id = {item.production_id: item for item in productions}
    if len(by_id) != len(productions):
        raise GrammarAdmissionConfigurationError("duplicate runtime production IDs")
    if set(selected_registry) != set(MANIFEST_BY_ID):
        raise GrammarAdmissionConfigurationError("admission registry IDs do not exactly match the target manifest")
    for production_id, entry in selected_registry.items():
        production = by_id.get(production_id)
        if production is None:
            raise GrammarAdmissionConfigurationError(f"missing runtime production {production_id}")
        validate_rhs_role_map(production, entry.rhs_role_map)
        target = MANIFEST_BY_ID[production_id]
        if (
            entry.manifest_entry != target
            or entry.disposition != target.admission_disposition
            or entry.structure_kind != target.structure_kind
            or entry.component_list_kind_options != tuple(
                item.strip() for item in (target.component_list_kind or "").split(" or ")
                if item.strip()
            )
            or entry.completeness != target.completeness
            or entry.grammar_version != GRAMMAR_VERSION
        ):
            raise GrammarAdmissionConfigurationError(
                f"admission registry declaration mismatch for {production_id}"
            )
        if entry.disposition in {"STRUCTURAL_ROOT", "CONDITIONAL_ROOT"} and not entry.structure_kind:
            raise GrammarAdmissionConfigurationError(
                f"root production {production_id} has no structure kind"
            )
        if (entry.structure_kind == "component_list") != bool(entry.component_list_kind_options):
            raise GrammarAdmissionConfigurationError(
                f"component-list kind mismatch for {production_id}"
            )
        if entry.disposition == "TRANSPARENT_WRAPPER" and len(production.rhs) != 1:
            raise GrammarAdmissionConfigurationError(
                f"transparent wrapper {production_id} must have exactly one RHS symbol"
            )
        if entry.structure_kind is None and entry.disposition not in {
            "TRANSPARENT_WRAPPER", "LEXICAL_ONLY",
        } and not entry.role_only_component and not any(
            item.position_kind == "marker" for item in entry.rhs_role_map.positions
        ):
            raise GrammarAdmissionConfigurationError(
                f"structure-free component {production_id} is neither role-only nor marker-only"
            )
    return True


SD05_PRODUCTION_ADMISSION = _build_production_admission_registry()
SD05_RHS_ROLE_MAPS: Mapping[str, RhsRoleMap] = MappingProxyType({
    production_id: entry.rhs_role_map
    for production_id, entry in SD05_PRODUCTION_ADMISSION.items()
})
validate_production_registry()


@dataclass(frozen=True, slots=True)
class ValidatedAdmissionRequest:
    admission_context: ParseAdmissionContext
    start_symbol: str
    parent_entry: SD05ProductionAdmission | None
    expected_root_nonterminal: str | None = None
    allowed_root_production_ids: tuple[str, ...] = ()


def _validate_admission_request(
    admission_context: ParseAdmissionContext,
    *,
    parse_component_role: ParseComponentRole | None,
    structure_component_role: NotationStructureComponentRole | None,
    parent_hypothesis_id: str | None,
    parent_production_id: str | None,
    parent_rhs_index: int | None,
) -> ValidatedAdmissionRequest:
    request_values = (
        parse_component_role, structure_component_role, parent_hypothesis_id,
        parent_production_id, parent_rhs_index,
    )
    if admission_context == "document_root":
        if any(value is not None for value in request_values):
            raise GrammarAdmissionConfigurationError(
                "document-root parsing cannot carry a parent or requested role"
            )
        return ValidatedAdmissionRequest("document_root", "Content", None)
    if any(value is None for value in request_values):
        raise GrammarAdmissionConfigurationError(
            f"{admission_context} parsing requires both roles, exact parent IDs and RHS index"
        )
    if (
        len(parent_hypothesis_id or "") != 64
        or any(character not in "0123456789abcdef" for character in parent_hypothesis_id or "")
    ):
        raise GrammarAdmissionConfigurationError("parent hypothesis ID must be lowercase SHA-256")
    parent = SD05_PRODUCTION_ADMISSION.get(parent_production_id or "")
    if parent is None:
        raise GrammarAdmissionConfigurationError("parent production ID is not in the exact manifest")
    expected_position_kind: RhsPositionKind = (
        "child" if admission_context == "geometry_component" else "token"
    )
    request = (
        parent_rhs_index,
        expected_position_kind,
        structure_component_role,
        parse_component_role,
    )
    if request not in parent.authorized_component_requests:
        raise GrammarAdmissionConfigurationError(
            "parent production RHS does not authorize the requested component role"
        )
    assert parent_rhs_index is not None
    parent_symbol = parent.manifest_entry.rhs[parent_rhs_index]
    if admission_context == "geometry_component":
        return ValidatedAdmissionRequest(
            admission_context,
            parent_symbol,
            parent,
            expected_root_nonterminal=parent_symbol,
        )

    lexical_roots = tuple(
        entry for entry in TARGET_GRAMMAR_MANIFEST
        if entry.rhs == (parent_symbol,)
        and entry.admission_disposition in {"LEXICAL_ONLY", "CONDITIONAL_ROOT"}
        and (
            role_position := next(
                (
                    item for item in SD05_PRODUCTION_ADMISSION[
                        entry.production_id
                    ].rhs_role_map.positions
                    if item.rhs_index == 0
                ),
                None,
            )
        ) is not None
        and role_position.position_kind == "token"
        and role_position.role == structure_component_role
    )
    if not lexical_roots:
        raise GrammarAdmissionConfigurationError(
            "operand parent RHS does not select a registered lexical production"
        )
    return ValidatedAdmissionRequest(
        admission_context,
        "Content",
        parent,
        allowed_root_production_ids=tuple(sorted(item.production_id for item in lexical_roots)),
    )


@dataclass(frozen=True)
class GrammarToken:
    token_id: str
    text: str
    kinds: tuple[str, ...]
    source_order: tuple[int, ...] = ()
    gap_before: bool = False
    source_observation_ids: tuple[str, ...] = ()
    script_vertical_role: Literal["upper", "lower"] | None = None
    script_position_evidence_ids: tuple[str, ...] = ()
    script_position_measurement_status: str = "unavailable"


class SourceLexicalAlternative(Protocol):
    @property
    def kind(self) -> str: ...


class SourceNotationToken(Protocol):
    @property
    def token_id(self) -> str: ...

    @property
    def text(self) -> str: ...

    @property
    def alternatives(self) -> Sequence[SourceLexicalAlternative]: ...

    @property
    def source_order_start(self) -> tuple[int, ...]: ...

    @property
    def source_observation_ids(self) -> tuple[str, ...]: ...

    @property
    def script_position_evidence_ids(self) -> tuple[str, ...]: ...

    @property
    def script_position_measurement_status(
        self,
    ) -> Literal["unavailable", "unqualified", "qualified"]: ...

    @property
    def script_vertical_role(self) -> Literal["upper", "lower"] | None: ...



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
    if "prime_candidate" in kinds:
        terminals.add("prime")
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
) -> tuple[TokenLatticeEdge, ...]:
    """Build a bounded character-boundary lattice over source-preserving tokens.

    Whole-token edges retain lexical identity. Configured multi-letter runs and
    case-sensitive chemical element segmentations add competing subspan edges;
    every edge still points back to the original source token identity.
    """
    fma_template = (
        len(tokens) == 3
        and tokens[0].text == "F"
        and tokens[1].text == "="
        and tokens[2].text == "ma"
    )
    velocity_template = (
        len(tokens) == 8
        and tuple(token.text for token in tokens)
        == ("v", "²", "=", "u", "²", "+", "2", "as")
        and all(tokens[index].script_vertical_role == "upper" for index in (1, 4))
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
    admission_context: ParseAdmissionContext,
    parse_component_role: ParseComponentRole | None = None,
    structure_component_role: NotationStructureComponentRole | None = None,
    parent_hypothesis_id: str | None = None,
    parent_production_id: str | None = None,
    parent_rhs_index: int | None = None,
    max_steps: int = MAX_PRODUCTION_STEPS,
    max_alternatives: int = MAX_PARSE_ALTERNATIVES,
    max_region_tokens: int = MAX_REGION_TOKENS,
    max_lexical_alternatives: int = MAX_LEXICAL_ALTERNATIVES,
) -> EarleyParseResult:
    """Run the bounded SD-05 generalized grammar over candidate source starts."""
    request = _validate_admission_request(
        admission_context,
        parse_component_role=parse_component_role,
        structure_component_role=structure_component_role,
        parent_hypothesis_id=parent_hypothesis_id,
        parent_production_id=parent_production_id,
        parent_rhs_index=parent_rhs_index,
    )

    def bind_request(result: EarleyParseResult) -> EarleyParseResult:
        return replace(
            result,
            admission_context=admission_context,
            parse_component_role=parse_component_role,
            structure_component_role=structure_component_role,
            parent_hypothesis_id=parent_hypothesis_id,
            parent_production_id=parent_production_id,
            parent_rhs_index=parent_rhs_index,
        )

    if min(max_steps, max_alternatives, max_region_tokens, max_lexical_alternatives) < 1:
        raise ValueError("notation grammar resource limits must be positive")
    if not tokens:
        return bind_request(EarleyParseResult(root_node_id=None, forest_nodes=(), steps=0))
    if len(tokens) > max_region_tokens:
        return bind_request(EarleyParseResult(
            root_node_id=None,
            forest_nodes=(),
            steps=0,
            limit_exceeded=True,
            limit_name="max_region_tokens",
            limit_value=max_region_tokens,
        ))
    if any(len(token.text) > MAX_TOKEN_TEXT_LENGTH for token in tokens):
        return bind_request(EarleyParseResult(
            root_node_id=None,
            forest_nodes=(),
            steps=0,
            limit_exceeded=True,
            limit_name="max_token_text_length",
            limit_value=MAX_TOKEN_TEXT_LENGTH,
        ))
    input_size = sum(max(1, len(token.text)) for token in tokens)
    try:
        edges = build_sd05_token_lattice(tokens)
    except ValueError:
        return bind_request(EarleyParseResult(
            root_node_id=None,
            forest_nodes=(),
            steps=0,
            limit_exceeded=True,
            limit_name="max_lexical_alternatives",
            limit_value=max_lexical_alternatives,
        ))
    if any(len(edge.kinds) > max_lexical_alternatives for edge in edges):
        return bind_request(EarleyParseResult(
            root_node_id=None,
            forest_nodes=(),
            steps=0,
            limit_exceeded=True,
            limit_name="max_lexical_alternatives",
            limit_value=max_lexical_alternatives,
        ))
    grammar_productions = SD05_GRAMMAR_PRODUCTIONS
    prime_productions = frozenset({
        "notation.prime.postfix.v1",
        "notation.expression.script_attachment.after_prime.v1",
        "notation.function.application.prime.v1",
    })
    if not any("prime" in _sd05_terminal_kinds(token) for token in tokens):
        grammar_productions = tuple(
            production for production in grammar_productions
            if production.production_id not in prime_productions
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
    return bind_request(parser.parse(
        edges,
        input_size=input_size,
        start_symbol=request.start_symbol,
        start_positions=tuple(sorted({edge.start for edge in edges})),
        stop_after_full_span=True,
    ))

@dataclass(frozen=True)
class ParseNode:
    kind: str
    production_id: str
    token_ids: tuple[str, ...]
    children: tuple[ParseNode, ...] = ()
    attributes: tuple[tuple[str, str], ...] = ()
    start: int | None = None
    end: int | None = None
    rhs_children: tuple[ParseNode, ...] = ()
    rhs_positions: tuple[int, ...] = ()
    rhs_provenance: tuple[tuple[str, tuple[int, ...]], ...] = ()


@dataclass(frozen=True)
class ParseAlternative:
    profile_id: str
    root: ParseNode
    production_ids: tuple[str, ...]
    token_ids: tuple[str, ...]
    family_labels: tuple[str, ...]
    root_node_id: str
    profile_ids: tuple[str, ...]
    admission_context: ParseAdmissionContext
    parse_component_role: ParseComponentRole | None
    structure_component_role: NotationStructureComponentRole | None
    parent_hypothesis_id: str | None
    parent_production_id: str | None
    parent_rhs_index: int | None
    admission_disposition: Literal[
        "eligible", "candidate", "unresolved", "rejected", "component_only", "lexical_only",
    ]
    prerequisite_evaluations: tuple[PrerequisiteEvaluation, ...]
    admission_diagnostic_ids: tuple[str, ...]
    complete: bool
    version_provenance: GrammarVersionProvenance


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
    expansion_attempts: int = 0
    expansion_cache_hits: int = 0
    frontier_probes: int = 0
    active_cycle_encounters: int = 0
    invalid_forest_references: int = 0
    depth_truncated_expansions: int = 0
    work_truncated_expansions: int = 0
    incomplete_node_ids: tuple[str, ...] = ()
    omitted_packed_alternative_ids: tuple[str, ...] = ()
    production_work: tuple[MaterializationProductionDiagnostics, ...] = ()


@dataclass(frozen=True, slots=True)
class ExpansionResult:
    alternatives: tuple[ParseNode, ...]
    complete: bool
    reason_codes: tuple[str, ...]
    omitted_packed_alternative_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class GrammarLimitEvent:
    stage: str
    limit_name: str
    limit_value: int
    attempted_count: int
    scope_id: str | None
    last_examined_key: tuple[str, ...] | None
    reason: str


@dataclass(frozen=True, slots=True)
class ProductionAdmissionDiagnostic:
    diagnostic_id: str
    root_node_id: str
    production_id: str
    admission_context: ParseAdmissionContext
    requested_parse_component_role: ParseComponentRole | None
    requested_structure_component_role: NotationStructureComponentRole | None
    parent_hypothesis_id: str | None
    parent_production_id: str | None
    parent_rhs_index: int | None
    disposition: str
    prerequisite_evaluations: tuple[PrerequisiteEvaluation, ...]
    failed_condition_ids: tuple[str, ...]
    source_token_ids: tuple[str, ...]
    reason_codes: tuple[str, ...]
    version_provenance: GrammarVersionProvenance


@dataclass(frozen=True)
class GrammarResult:
    alternatives: tuple[ParseAlternative, ...]
    unconsumed_token_ids: tuple[str, ...]
    limit_exceeded: bool
    steps: int
    admission_context: ParseAdmissionContext
    limit_events: tuple[GrammarLimitEvent, ...] = ()
    forest_nodes: tuple[PackedParseNode, ...] = ()
    earley_diagnostics: EarleyDiagnostics = EarleyDiagnostics()
    materialization_diagnostics: MaterializationDiagnostics = MaterializationDiagnostics()
    root_node_id: str | None = None
    root_node_ids: tuple[str, ...] = ()
    partial_root_node_ids: tuple[str, ...] = ()
    partial_projection_limit_exceeded: bool = False
    complete_root_token_ids: tuple[str, ...] = ()
    partial_root_token_ids: tuple[str, ...] = ()
    forest_only_token_ids: tuple[str, ...] = ()
    parse_component_role: ParseComponentRole | None = None
    structure_component_role: NotationStructureComponentRole | None = None
    parent_hypothesis_id: str | None = None
    parent_production_id: str | None = None
    parent_rhs_index: int | None = None
    admission_diagnostics: tuple[ProductionAdmissionDiagnostic, ...] = ()
    version_provenance: GrammarVersionProvenance = GrammarVersionProvenance()
    result_id: str = ""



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
    "prime": "prime_marker",
    "angle_prefix": "angle_marker",
    "charge_script": "script_marker",
    "constraint_relation": "operator",
    "definition": "definition_marker",
    "equality": "operator",
    "isotope_prefix": "script_marker",
    "phase_marker": "phase_marker",
    "set_relation": "operator",
    "stoichiometric_coefficient": "number",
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
_LEXICAL_PRODUCTION_IDS = frozenset(
    f"sd05.lexical.{terminal_kind}.v1"
    for terminal_kind in _EARLEY_TERMINAL_NODE_KINDS
)
_PRIME_MARK_MULTIPLICITIES = {"′": 1, "″": 2, "‴": 3, "⁗": 4, "'": 1}


def materialize_sd05_earley_result(
    result: EarleyParseResult,
    tokens: Sequence[GrammarToken],
    *,
    admission_context: ParseAdmissionContext,
    parse_component_role: ParseComponentRole | None = None,
    structure_component_role: NotationStructureComponentRole | None = None,
    parent_hypothesis_id: str | None = None,
    parent_production_id: str | None = None,
    parent_rhs_index: int | None = None,
    max_alternatives: int = MAX_PARSE_ALTERNATIVES,
    max_nesting_depth: int = MAX_NESTING_DEPTH,
    max_expansion_attempts: int = MAX_MATERIALIZATION_EXPANSION_ATTEMPTS,
    max_derivation_combinations: int = MAX_MATERIALIZATION_COMBINATIONS,
    prerequisite_evaluations: Sequence[PrerequisiteEvaluation] = (),
) -> GrammarResult:
    """Materialize the existing SPPF with exact admission and honest frontiers."""
    request = _validate_admission_request(
        admission_context,
        parse_component_role=parse_component_role,
        structure_component_role=structure_component_role,
        parent_hypothesis_id=parent_hypothesis_id,
        parent_production_id=parent_production_id,
        parent_rhs_index=parent_rhs_index,
    )
    if (
        result.admission_context != admission_context
        or result.parse_component_role != parse_component_role
        or result.structure_component_role != structure_component_role
        or result.parent_hypothesis_id != parent_hypothesis_id
        or result.parent_production_id != parent_production_id
        or result.parent_rhs_index != parent_rhs_index
    ):
        raise GrammarAdmissionConfigurationError(
            "Earley forest admission context differs from materializer request"
        )
    if min(
        max_alternatives, max_nesting_depth, max_expansion_attempts,
        max_derivation_combinations,
    ) < 1:
        raise ValueError("materializer resource limits must be positive")

    forest_by_id: dict[str, PackedForestNode] = {}
    for node in result.forest_nodes:
        if node.node_id in forest_by_id:
            raise GrammarAdmissionConfigurationError(
                f"duplicate SPPF node identity {node.node_id}"
            )
        forest_by_id[node.node_id] = node
    token_order = {
        token.token_id: token.source_order or (index,)
        for index, token in enumerate(tokens)
    }
    token_by_id = {token.token_id: token for token in tokens}
    if len(token_by_id) != len(tokens):
        raise GrammarAdmissionConfigurationError("duplicate source token IDs")
    external_prerequisites: dict[str, PrerequisiteEvaluation] = {}
    for evaluation in prerequisite_evaluations:
        if evaluation.prerequisite_id in external_prerequisites:
            raise GrammarAdmissionConfigurationError("duplicate prerequisite evaluation")
        external_prerequisites[evaluation.prerequisite_id] = evaluation

    def ordered_ids(values: Iterable[str]) -> tuple[str, ...]:
        return tuple(sorted(
            set(values),
            key=lambda value: (token_order.get(value, (10**9,)), value),
        ))

    versions = GrammarVersionProvenance()
    known_prerequisites = {
        prerequisite
        for entry in SD05_PRODUCTION_ADMISSION.values()
        for prerequisite in entry.prerequisite_validator_ids
    }
    known_conditions = {
        entry.condition_validator_id
        for entry in SD05_PRODUCTION_ADMISSION.values()
        if entry.condition_validator_id is not None
    }
    known_prerequisites.update(known_conditions)

    complete_cache: dict[tuple[str, int], ExpansionResult] = {}
    cache_node_dependencies: dict[tuple[str, int], frozenset[str]] = {}
    active: set[str] = set()
    combination_work_exhausted = False
    expansion_work_exhausted = False
    totals = {
        "packed_nodes_expanded": 0,
        "derivation_combinations_examined": 0,
        "ast_alternatives_emitted": 0,
        "alternatives_truncated": 0,
        "expansion_attempts": 0,
        "expansion_cache_hits": 0,
        "frontier_probes": 0,
        "active_cycle_encounters": 0,
        "invalid_forest_references": 0,
        "depth_truncated_expansions": 0,
        "work_truncated_expansions": 0,
    }
    production_work: dict[str, dict[str, int]] = {}
    incomplete_node_ids: set[str] = set()
    omitted_packed_ids: set[str] = set()
    events: dict[tuple[str, str, str | None], GrammarLimitEvent] = {}

    def record(metric: str, production_id: str | None = None, amount: int = 1) -> None:
        totals[metric] += amount
        if production_id is not None:
            per_production = production_work.setdefault(production_id, {
                "derivation_combinations_examined": 0,
                "ast_alternatives_emitted": 0,
                "alternatives_truncated": 0,
            })
            if metric in per_production:
                per_production[metric] += amount

    def add_limit_event(
        stage: str,
        name: str,
        value: int,
        attempted: int,
        scope: str | None,
        last_key: tuple[str, ...] | None,
        reason: str,
    ) -> None:
        event = GrammarLimitEvent(
            stage, name, value, attempted, scope, last_key, reason,
        )
        key = (stage, name, scope)
        prior = events.get(key)
        if prior is None or event.attempted_count > prior.attempted_count:
            events[key] = event

    def tree_children(node: ParseNode) -> tuple[ParseNode, ...]:
        return node.rhs_children if node.rhs_children else node.children

    def structural_signature(node: ParseNode) -> tuple[object, ...]:
        attrs = tuple(
            (key, value) for key, value in node.attributes
            if key not in {"production_aliases", "production_provenance_ids"}
        )
        return (
            node.kind, node.start, node.end, node.token_ids, attrs,
            node.rhs_positions,
            tuple(structural_signature(child) for child in tree_children(node)),
        )

    def provenance_ids(node: ParseNode) -> set[str]:
        values = {node.production_id}
        attributes = dict(node.attributes)
        for key in ("production_aliases", "production_provenance_ids"):
            values.update(value for value in attributes.get(key, "").split(",") if value)
        values.update(production_id for production_id, _positions in node.rhs_provenance)
        return values

    def merge_provenance(existing: ParseNode, candidate: ParseNode) -> ParseNode:
        attrs = dict(existing.attributes)
        aliases = provenance_ids(existing) | provenance_ids(candidate)
        attrs["production_provenance_ids"] = ",".join(sorted(aliases))
        lineage = tuple(dict.fromkeys((*existing.rhs_provenance, *candidate.rhs_provenance)))
        return ParseNode(
            kind=existing.kind,
            production_id=existing.production_id,
            token_ids=existing.token_ids,
            children=existing.children,
            attributes=tuple(sorted(attrs.items())),
            start=existing.start,
            end=existing.end,
            rhs_children=existing.rhs_children,
            rhs_positions=existing.rhs_positions,
            rhs_provenance=lineage,
        )

    def packed_id(node_id: str, alternative: PackedAlternative) -> str:
        return _record_digest({
            "node_id": node_id,
            "production_id": alternative.production_id,
            "child_node_ids": list(alternative.child_node_ids),
            "attributes": list(alternative.attributes),
        })

    class _CombinationAgenda:
        def __init__(
            self,
            pending: Sequence[
                tuple[str, str, Iterator[tuple[ParseNode, ...]]]
            ],
        ) -> None:
            self.pending = list(pending)
            self.cursor = 0

        def next(self) -> tuple[str, str, tuple[ParseNode, ...]] | None:
            while self.pending:
                if self.cursor >= len(self.pending):
                    self.cursor = 0
                node_id, derivation_id, iterator = self.pending[self.cursor]
                try:
                    values = next(iterator)
                except StopIteration:
                    self.pending.pop(self.cursor)
                    if self.cursor >= len(self.pending):
                        self.cursor = 0
                    continue
                self.cursor = (self.cursor + 1) % len(self.pending)
                return node_id, derivation_id, values
            return None

        def pending_ids(self) -> tuple[str, ...]:
            return tuple(sorted({item[1] for item in self.pending}))

    def expand(node_id: str, depth: int, root_scope_id: str) -> ExpansionResult:
        nonlocal combination_work_exhausted, expansion_work_exhausted
        if depth > max_nesting_depth:
            record("depth_truncated_expansions")
            incomplete_node_ids.add(node_id)
            add_limit_event(
                "materialization", "max_nesting_depth", max_nesting_depth,
                depth, root_scope_id, (node_id,), "DEPTH_LIMIT",
            )
            return ExpansionResult((), False, ("DEPTH_LIMIT",), ())

        cache_key = (node_id, max_nesting_depth - depth)
        cached = complete_cache.get(cache_key)
        if cached is not None and not cache_node_dependencies[cache_key].intersection(active):
            record("expansion_cache_hits")
            return cached

        totals["expansion_attempts"] += 1
        attempt = totals["expansion_attempts"]
        if attempt > max_expansion_attempts:
            expansion_work_exhausted = True
            record("work_truncated_expansions")
            incomplete_node_ids.add(node_id)
            add_limit_event(
                "materialization", "max_materialization_expansion_attempts",
                max_expansion_attempts, attempt, root_scope_id, (node_id,),
                "EXPANSION_WORK_LIMIT",
            )
            return ExpansionResult((), False, ("EXPANSION_WORK_LIMIT",), ())
        if node_id in active:
            record("active_cycle_encounters")
            incomplete_node_ids.add(node_id)
            return ExpansionResult((), False, ("ACTIVE_CYCLE",), ())
        node = forest_by_id.get(node_id)
        if node is None:
            record("invalid_forest_references")
            incomplete_node_ids.add(node_id)
            return ExpansionResult((), False, ("INVALID_FOREST_REFERENCE",), ())

        record("packed_nodes_expanded")
        active.add(node_id)
        complete = True
        reasons: set[str] = set()
        omitted: set[str] = set()
        dependencies: set[str] = {node_id}
        materialized: list[ParseNode] = []
        try:
            if node.terminal_kind is not None:
                if node.terminal_kind not in _EARLEY_TERMINAL_NODE_KINDS:
                    record("invalid_forest_references")
                    incomplete_node_ids.add(node_id)
                    return ExpansionResult((), False, ("INVALID_FOREST_REFERENCE",), ())
                if any(token_id not in token_by_id for token_id in node.token_ids):
                    record("invalid_forest_references")
                    incomplete_node_ids.add(node_id)
                    return ExpansionResult((), False, ("INVALID_FOREST_REFERENCE",), ())
                family = (
                    "chemical_formula" if node.terminal_kind.startswith("chemical_")
                    else "quantities_units" if node.terminal_kind.startswith("unit")
                    else "calculus" if node.terminal_kind == "differential"
                    else "prime_notation" if node.terminal_kind == "prime"
                    else "algebra"
                )
                terminal_attributes = dict(node.attributes)
                terminal_attributes_list = [
                    *node.attributes,
                    ("family", family),
                    ("terminal_kind", node.terminal_kind),
                ]
                if node.terminal_kind == "prime":
                    prime_text = terminal_attributes.get("text", "")
                    if all(character in _PRIME_MARK_MULTIPLICITIES for character in prime_text):
                        prime_multiplicity = sum(
                            _PRIME_MARK_MULTIPLICITIES[character]
                            for character in prime_text
                        )
                        if 1 <= prime_multiplicity <= 4:
                            terminal_attributes_list.append(("prime_multiplicity", str(prime_multiplicity)))
                terminal = ParseNode(
                    kind=_EARLEY_TERMINAL_NODE_KINDS[node.terminal_kind],
                    production_id=f"sd05.lexical.{node.terminal_kind}.v1",
                    token_ids=ordered_ids(node.token_ids),
                    attributes=tuple(sorted(terminal_attributes_list)),
                    start=node.start,
                    end=node.end,
                )
                expansion = ExpansionResult((terminal,), True, (), ())
                complete_cache[cache_key] = expansion
                cache_node_dependencies[cache_key] = frozenset(dependencies)
                return expansion

            def packed_order(alternative: PackedAlternative) -> tuple[object, ...]:
                entry = SD05_PRODUCTION_ADMISSION.get(alternative.production_id)
                if entry is None:
                    return (1, alternative.production_id, alternative.child_node_ids)
                generic_node_kinds = {
                    "expression", "identifier", "number", "unit", "operator",
                }
                is_generic_root = entry.manifest_entry.node_kind in generic_node_kinds
                semantic_priority = {
                    "sd05.calculus.integral_application.v1": 0,
                    "sd05.calculus.integral_application.indefinite.v1": 1,
                    "sd05.calculus.integral_application.open.v1": 2,
                }.get(alternative.production_id, 1)
                return (
                    is_generic_root,
                    semantic_priority,
                    alternative.production_id,
                    alternative.child_node_ids,
                    alternative.attributes,
                )

            packed_alternatives = tuple(sorted(node.alternatives, key=packed_order))
            pending: list[
                tuple[str, str, Iterator[tuple[ParseNode, ...]]]
            ] = []
            for packed in packed_alternatives:
                admission = SD05_PRODUCTION_ADMISSION.get(packed.production_id)
                if admission is None:
                    raise GrammarAdmissionConfigurationError(
                        f"unregistered SPPF production {packed.production_id}"
                    )
                rhs = admission.manifest_entry.rhs
                if len(packed.child_node_ids) != len(rhs):
                    record("invalid_forest_references")
                    incomplete_node_ids.add(node_id)
                    complete = False
                    reasons.add("INVALID_FOREST_REFERENCE")
                    omitted.add(packed_id(node_id, packed))
                    continue
                child_results: list[ExpansionResult] = []
                for child_index, child_node_id in enumerate(packed.child_node_ids):
                    child = forest_by_id.get(child_node_id)
                    expected_symbol = rhs[child_index]
                    if child is not None:
                        if expected_symbol.startswith("@"):
                            symbol_matches = child.terminal_kind == expected_symbol[1:]
                        else:
                            symbol_matches = child.symbol == expected_symbol
                        if not symbol_matches:
                            record("invalid_forest_references")
                            incomplete_node_ids.add(child_node_id)
                            child_results.append(ExpansionResult(
                                (), False, ("INVALID_FOREST_REFERENCE",), ()
                            ))
                            complete = False
                            reasons.add("INVALID_FOREST_REFERENCE")
                            continue
                    child_result = expand(child_node_id, depth + 1, root_scope_id)
                    child_results.append(child_result)
                    if child_result.complete:
                        child_key = (child_node_id, max_nesting_depth - (depth + 1))
                        dependencies.update(cache_node_dependencies.get(child_key, ()))
                    else:
                        complete = False
                        reasons.update(child_result.reason_codes)
                        omitted.update(child_result.omitted_packed_alternative_ids)
                if any(not child.alternatives for child in child_results):
                    continue
                pending.append((
                    node_id,
                    packed_id(node_id, packed),
                    iter(product(*(child.alternatives for child in child_results))),
                ))

            agenda = _CombinationAgenda(pending)
            last_examined_key: tuple[str, ...] | None = None
            while True:
                next_combination: tuple[str, str, tuple[ParseNode, ...]] | None
                if totals["derivation_combinations_examined"] >= max_derivation_combinations:
                    if combination_work_exhausted:
                        next_combination = None
                    else:
                        totals["frontier_probes"] += 1
                        next_combination = agenda.next()
                    if next_combination is None:
                        if agenda.pending and combination_work_exhausted:
                            complete = False
                            reasons.add("COMBINATION_WORK_LIMIT")
                            omitted.update(agenda.pending_ids())
                        break
                    _probe_node, probe_id, probe_children = next_combination
                    combination_work_exhausted = True
                    complete = False
                    reasons.add("COMBINATION_WORK_LIMIT")
                    omitted.update(agenda.pending_ids())
                    omitted.add(probe_id)
                    record("alternatives_truncated")
                    probe_key = (
                        node_id, probe_id,
                        *(_record_digest({
                            "production_id": child.production_id,
                            "token_ids": list(child.token_ids),
                            "start": child.start, "end": child.end,
                        }) for child in probe_children),
                    )
                    add_limit_event(
                        "materialization", "max_materialization_combinations",
                        max_derivation_combinations,
                        totals["derivation_combinations_examined"],
                        root_scope_id, last_examined_key or probe_key,
                        "COMBINATION_WORK_LIMIT",
                    )
                    break

                next_combination = agenda.next()
                if next_combination is None:
                    break
                _combination_node_id, derivation_id, children = next_combination
                packed = next(
                    alternative for alternative in packed_alternatives
                    if packed_id(node_id, alternative) == derivation_id
                )
                record("derivation_combinations_examined", packed.production_id)
                last_examined_key = (
                    node_id, derivation_id,
                    *(_record_digest({
                        "production_id": child.production_id,
                        "token_ids": list(child.token_ids),
                        "start": child.start, "end": child.end,
                    }) for child in children),
                )
                child_token_ids = ordered_ids(
                    token_id for child in children for token_id in child.token_ids
                )
                child_intervals = tuple(
                    (child.start, child.end)
                    for child in children
                    if child.start is not None and child.end is not None
                )
                intervals_complete = len(child_intervals) == len(children) and all(
                    end > start for start, end in child_intervals
                )
                intervals_ordered = intervals_complete and all(
                    child_intervals[index][1] <= child_intervals[index + 1][0]
                    for index in range(len(child_intervals) - 1)
                )
                root_span_matches = bool(child_intervals) and (
                    child_intervals[0][0] == node.start
                    and child_intervals[-1][1] == node.end
                )
                invalid_partition = (
                    set(child_token_ids) != set(node.token_ids)
                    or not intervals_complete
                    or not intervals_ordered
                    or not root_span_matches
                )
                if invalid_partition:
                    record("invalid_forest_references", packed.production_id)
                    incomplete_node_ids.add(node_id)
                    complete = False
                    reasons.add("INVALID_FOREST_REFERENCE")
                    omitted.add(derivation_id)
                    continue
                admission = SD05_PRODUCTION_ADMISSION[packed.production_id]
                attributes = dict(packed.attributes)
                attributes["profile_id"] = admission.manifest_entry.profile_id
                attributes["node_kind"] = admission.manifest_entry.node_kind
                attributes["family"] = admission.manifest_entry.family
                normalized_children = tuple(children)
                if admission.manifest_entry.node_kind == "unary_expression":
                    operator_ids = ordered_ids(
                        token_id for child in children if child.kind == "operator"
                        for token_id in child.token_ids
                    )
                    if operator_ids:
                        attributes["operator_token_ids"] = ",".join(operator_ids)
                        normalized_children = tuple(
                            child for child in children if child.kind != "operator"
                        )
                candidate = ParseNode(
                    kind=admission.manifest_entry.node_kind,
                    production_id=packed.production_id,
                    token_ids=child_token_ids,
                    children=normalized_children,
                    attributes=tuple(sorted(attributes.items())),
                    start=node.start,
                    end=node.end,
                    rhs_children=tuple(children),
                    rhs_positions=tuple(range(len(children))),
                    rhs_provenance=((packed.production_id, tuple(range(len(children)))),),
                )
                if admission.disposition == "TRANSPARENT_WRAPPER":
                    if len(children) != 1:
                        record("invalid_forest_references")
                        incomplete_node_ids.add(node_id)
                        complete = False
                        reasons.add("INVALID_FOREST_REFERENCE")
                        omitted.add(derivation_id)
                        continue
                    transparent_child = children[0]
                    child_attrs = dict(transparent_child.attributes)
                    child_profile = child_attrs.get("profile_id")
                    wrapper_profile = attributes.get("profile_id")
                    child_family = child_attrs.get("family")
                    wrapper_family = attributes.get("family")
                    child_attrs.update(attributes)
                    if child_profile not in (None, "standard") and wrapper_profile == "standard":
                        child_attrs["profile_id"] = child_profile
                    if child_family not in (None, "algebra", "expression") and wrapper_family in {"algebra", "expression"}:
                        child_attrs["family"] = child_family
                    provenance = set(
                        value for value in child_attrs.get("production_provenance_ids", "").split(",")
                        if value
                    )
                    provenance.add(packed.production_id)
                    provenance.update(admission.production_aliases)
                    child_attrs["production_provenance_ids"] = ",".join(sorted(provenance))
                    candidate = ParseNode(
                        kind=transparent_child.kind,
                        production_id=transparent_child.production_id,
                        token_ids=transparent_child.token_ids,
                        children=transparent_child.children,
                        attributes=tuple(sorted(child_attrs.items())),
                        start=transparent_child.start,
                        end=transparent_child.end,
                        rhs_children=transparent_child.rhs_children,
                        rhs_positions=transparent_child.rhs_positions,
                        rhs_provenance=(
                            (packed.production_id, (0,)),
                            *transparent_child.rhs_provenance,
                        ),
                    )
                materialized.append(candidate)

            deduplicated: dict[tuple[object, ...], ParseNode] = {}
            for candidate in materialized:
                signature = structural_signature(candidate)
                prior = deduplicated.get(signature)
                deduplicated[signature] = candidate if prior is None else merge_provenance(prior, candidate)
            if reasons:
                complete = False
            expansion = ExpansionResult(
                tuple(deduplicated.values()), complete,
                tuple(sorted(reasons)), tuple(sorted(omitted)),
            )
            if complete:
                complete_cache[cache_key] = expansion
                cache_node_dependencies[cache_key] = frozenset(dependencies)
            else:
                incomplete_node_ids.add(node_id)
            omitted_packed_ids.update(omitted)
            return expansion
        finally:
            active.remove(node_id)

    def walk_rhs(node: ParseNode) -> Iterable[ParseNode]:
        yield node
        for child in (node.rhs_children if node.rhs_children else node.children):
            yield from walk_rhs(child)

    def node_production_ids(node: ParseNode) -> tuple[str, ...]:
        return tuple(sorted({
            production_id
            for item in walk_rhs(node)
            for production_id in provenance_ids(item)
        }))

    def source_observations(token_ids: Sequence[str]) -> tuple[str, ...]:
        return tuple(sorted({
            observation_id for token_id in token_ids if token_id in token_by_id
            for observation_id in token_by_id[token_id].source_observation_ids
        }))

    def source_lhs_evidence(node: ParseNode) -> set[str]:
        identifiers = {node.production_id}
        identifiers.update(production_id for production_id, _ in node.rhs_provenance)
        return {
            SD05_PRODUCTION_ADMISSION[production_id].manifest_entry.lhs
            for production_id in identifiers if production_id in SD05_PRODUCTION_ADMISSION
        }

    def _child_at_rhs_role(node: ParseNode, role: str) -> ParseNode | None:
        """Return the child occupying the designated RHS role, or None."""
        admission = SD05_PRODUCTION_ADMISSION.get(node.production_id)
        if admission is None:
            return None
        for position in admission.rhs_role_map.positions:
            if position.position_kind == "child" and position.role == role:
                rhs_children = node.rhs_children if node.rhs_children else node.children
                if position.rhs_index < len(rhs_children):
                    return rhs_children[position.rhs_index]
                return None
        return None

    def _walks_through_prime_in_wrapper(child: ParseNode) -> bool:
        """Walk through explicitly authorized transparent wrappers to find
        notation.prime.postfix.v1 occupying the designated grammatical role."""
        current = child
        while True:
            if current.production_id == "notation.prime.postfix.v1":
                return True
            admission = SD05_PRODUCTION_ADMISSION.get(current.production_id)
            if admission is None:
                return False
            disposition = admission.manifest_entry.admission_disposition
            if (
                disposition != "TRANSPARENT_WRAPPER"
                and current.production_id
                not in {"sd05.expression.grouped.v1", "sd05.expression.grouped.bracket.v1"}
            ):
                return False
            child_positions = [
                p for p in admission.rhs_role_map.positions
                if p.position_kind == "child"
            ]
            if len(child_positions) != 1:
                return False
            rhs_children = current.rhs_children if current.rhs_children else current.children
            if child_positions[0].rhs_index >= len(rhs_children):
                return False
            current = rhs_children[child_positions[0].rhs_index]

    def lexical_prerequisite(prerequisite_id: str, node: ParseNode) -> PrerequisiteEvaluation:
        token_ids = _flatten_tokens(node)
        if len(token_ids) != 1 or token_ids[0] not in token_by_id:
            return PrerequisiteEvaluation(
                prerequisite_id, "unknown", reason_codes=("source_token_unavailable",)
            )
        token = token_by_id[token_ids[0]]
        if not token.source_observation_ids:
            return PrerequisiteEvaluation(
                prerequisite_id,
                "unknown",
                source_token_ids=(token.token_id,),
                reason_codes=("source_observation_unavailable",),
            )
        satisfied = bool(set(_sd05_terminal_kinds(token)).intersection({
            "chemical_element_adjacent", "chemical_sequence",
        }))
        return PrerequisiteEvaluation(
            prerequisite_id,
            "satisfied" if satisfied else "violated",
            evidence_ids=token.source_observation_ids,
            source_token_ids=(token.token_id,),
            reason_codes=() if satisfied else ("chemical_terminal_absent",),
        )

    def evaluate_prerequisite(prerequisite_id: str, node: ParseNode) -> PrerequisiteEvaluation:
        supplied = external_prerequisites.get(prerequisite_id)
        if supplied is not None:
            if supplied.status in {"satisfied", "violated"} and not supplied.evidence_ids:
                raise GrammarAdmissionConfigurationError(
                    f"{supplied.status} prerequisite requires evidence IDs: {prerequisite_id}"
                )
            return supplied
        if prerequisite_id not in known_prerequisites:
            raise GrammarAdmissionConfigurationError(
                f"unknown prerequisite validator ID {prerequisite_id}"
            )
        if prerequisite_id in {
            "sd05.lexical.identifier_alternative.v1", "sd05.chemistry.element.v1",
        }:
            return lexical_prerequisite(prerequisite_id, node)
        if prerequisite_id == "notation.prime_postfix_base":
            # Resolve the designated RHS role (script_base) through the
            # authoritative role map, then validate the exact production.
            base_node = _child_at_rhs_role(node, "script_base")
            if base_node is None:
                token_ids = _flatten_tokens(node)
                return PrerequisiteEvaluation(
                    prerequisite_id,
                    "violated",
                    evidence_ids=source_observations(token_ids),
                    source_token_ids=token_ids,
                    reason_codes=("prime_base_not_present",),
                )
            has_prime_base = _walks_through_prime_in_wrapper(base_node)
            token_ids = _flatten_tokens(base_node)
            return PrerequisiteEvaluation(
                prerequisite_id,
                "satisfied" if has_prime_base else "violated",
                evidence_ids=source_observations(token_ids),
                source_token_ids=token_ids,
                reason_codes=() if has_prime_base else ("prime_base_not_present",),
            )
        if prerequisite_id == "notation.prime_function_application":
            # Resolve the designated RHS role (function_name) instead of
            # selecting the first non-delimiter child.
            function_node = _child_at_rhs_role(node, "function_name")
            if function_node is None:
                token_ids = _flatten_tokens(node)
                return PrerequisiteEvaluation(
                    prerequisite_id,
                    "violated",
                    evidence_ids=source_observations(token_ids),
                    source_token_ids=token_ids,
                    reason_codes=("prime_function_name_not_present",),
                )
            is_prime_function = _walks_through_prime_in_wrapper(function_node)
            token_ids = _flatten_tokens(function_node)
            return PrerequisiteEvaluation(
                prerequisite_id,
                "satisfied" if is_prime_function else "violated",
                evidence_ids=source_observations(token_ids),
                source_token_ids=token_ids,
                reason_codes=() if is_prime_function else ("prime_function_name_not_present",),
            )
        return PrerequisiteEvaluation(
            prerequisite_id,
            "unknown",
            source_token_ids=_flatten_tokens(node),
            reason_codes=(
                "deferred_owner_adjudication" if prerequisite_id == "m2.phy01.pattern_adjudication"
                else "validated_upstream_evidence_unavailable",
            ),
        )

    def evaluate_condition(
        condition_id: str,
        node: ParseNode,
        complete: bool,
    ) -> PrerequisiteEvaluation:
        if condition_id != "physics_pattern_rule_admission":
            return evaluate_prerequisite(condition_id, node)
        production_ids = set(node_production_ids(node))
        rule = next((
            item for item in PHYSICS_PATTERN_RULES
            if item.production_id in production_ids
        ), None)
        token_ids = _flatten_tokens(node)
        if rule is None:
            return PrerequisiteEvaluation(
                condition_id,
                "unknown" if not complete else "violated",
                evidence_ids=source_observations(token_ids),
                source_token_ids=token_ids,
                reason_codes=(
                    "incomplete_physics_pattern" if not complete
                    else "no_qualified_physics_pattern_rule_match",
                ),
            )
        token_texts = tuple(
            token_by_id[token_id].text
            for token_id in token_ids if token_id in token_by_id
        )
        if rule.ordered_token_texts and token_texts != rule.ordered_token_texts:
            return PrerequisiteEvaluation(
                condition_id,
                "violated",
                evidence_ids=source_observations(token_ids),
                source_token_ids=token_ids,
                reason_codes=("ordered_source_shape_mismatch",),
            )
        return PrerequisiteEvaluation(
            condition_id,
            "unknown",
            evidence_ids=source_observations(token_ids),
            source_token_ids=token_ids,
            reason_codes=(
                "deferred_owner_adjudication"
                if rule.admission_state == "deferred_owner_adjudication"
                else "validated_role_evidence_unavailable",
            ),
        )

    def admission_for_root(
        node: ParseNode,
        root_node_id: str,
        complete: bool,
    ) -> tuple[bool, str, tuple[PrerequisiteEvaluation, ...], ProductionAdmissionDiagnostic]:
        production_id = node.production_id
        admission = SD05_PRODUCTION_ADMISSION.get(production_id)
        if admission is None:
            raise GrammarAdmissionConfigurationError(
                f"unregistered materialized root production {production_id}"
            )
        reasons: set[str] = set()
        if admission_context == "document_root":
            if admission.disposition == "STRUCTURAL_ROOT":
                disposition = "eligible"
            elif admission.disposition == "CONDITIONAL_ROOT":
                disposition = "candidate"
            elif admission.disposition in {"STRUCTURAL_COMPONENT", "CONDITIONAL_COMPONENT"}:
                disposition = "component_only"
                reasons.add("component_root_forbidden")
            elif admission.disposition == "LEXICAL_ONLY":
                disposition = "lexical_only"
                reasons.add("lexical_root_forbidden")
            else:
                disposition = "rejected"
                reasons.add("transparent_wrapper_not_flattened")
        elif admission_context == "geometry_component":
            expected_symbol = request.expected_root_nonterminal
            if expected_symbol not in source_lhs_evidence(node):
                disposition = "rejected"
                reasons.add("parent_rhs_nonterminal_mismatch")
            elif admission.disposition not in {
                "STRUCTURAL_ROOT", "CONDITIONAL_ROOT", "STRUCTURAL_COMPONENT",
                "CONDITIONAL_COMPONENT",
            }:
                disposition = "rejected"
                reasons.add("production_not_geometry_component")
            elif parse_component_role not in admission.allowed_parse_component_roles:
                disposition = "rejected"
                reasons.add("parse_component_role_forbidden")
            else:
                disposition = "candidate" if admission.disposition.startswith("CONDITIONAL") else "eligible"
        else:
            if production_id not in request.allowed_root_production_ids:
                disposition = "rejected"
                reasons.add("lexical_production_not_parent_authorized")
            elif admission.disposition not in {"LEXICAL_ONLY", "CONDITIONAL_ROOT"}:
                disposition = "rejected"
                reasons.add("operand_root_not_lexical")
            else:
                disposition = "lexical_only"

        prereq_ids = tuple(dict.fromkeys((
            *admission.prerequisite_validator_ids,
            *((admission.condition_validator_id,) if admission.condition_validator_id else ()),
        )))
        if (
            admission_context != "document_root"
            and production_id == "sd05.lexical.identifier_alternative.v1"
        ):
            prereq_ids = tuple(
                item for item in prereq_ids
                if item != admission.condition_validator_id
            )
        evaluations = list(
            evaluate_condition(item, node, complete) for item in prereq_ids
        )
        for descendant in walk_rhs(node):
            descendant_id = descendant.production_id
            descendant_entry = SD05_PRODUCTION_ADMISSION.get(descendant_id)
            if (
                descendant is node
                or descendant_id == "sd05.lexical.identifier_alternative.v1"
                or descendant_entry is None
                or descendant_entry.disposition not in {
                    "CONDITIONAL_ROOT", "CONDITIONAL_COMPONENT",
                }
            ):
                continue
            descendant_prerequisite_ids = tuple(dict.fromkeys((
                *descendant_entry.prerequisite_validator_ids,
                *((descendant_entry.condition_validator_id,)
                  if descendant_entry.condition_validator_id else ()),
            )))
            for descendant_prerequisite_id in descendant_prerequisite_ids:
                evaluation = (
                    evaluate_condition(descendant_prerequisite_id, descendant, complete)
                    if descendant_prerequisite_id in known_conditions
                    else evaluate_prerequisite(descendant_prerequisite_id, descendant)
                )
                evaluations.append(evaluation)
        evaluations = list(dict.fromkeys(evaluations))
        if any(item.status == "violated" for item in evaluations):
            disposition = "rejected"
            reasons.add("prerequisite_violated")
        elif any(item.status == "unknown" for item in evaluations):
            disposition = "unresolved"
            reasons.add("prerequisite_unknown")
        elif admission.disposition in {"CONDITIONAL_ROOT", "CONDITIONAL_COMPONENT"} and disposition not in {
            "rejected", "component_only", "lexical_only",
        }:
            disposition = "eligible"
        evaluation_tuple = tuple(evaluations)
        if not complete:
            reasons.add("materialization_incomplete")
        token_ids = _flatten_tokens(node)
        diagnostic_payload = {
            "root_node_id": root_node_id,
            "production_id": production_id,
            "context": admission_context,
            "parse_component_role": parse_component_role,
            "structure_component_role": structure_component_role,
            "parent_hypothesis_id": parent_hypothesis_id,
            "parent_production_id": parent_production_id,
            "parent_rhs_index": parent_rhs_index,
            "disposition": disposition,
            "prerequisites": [
                (item.prerequisite_id, item.status, item.evidence_ids,
                 item.source_token_ids, item.reason_codes)
                for item in evaluation_tuple
            ],
            "source_token_ids": token_ids,
            "reason_codes": tuple(sorted(reasons)),
            "versions": versions.as_dict(),
        }
        diagnostic = ProductionAdmissionDiagnostic(
            diagnostic_id=_record_digest(diagnostic_payload),
            root_node_id=root_node_id,
            production_id=production_id,
            admission_context=admission_context,
            requested_parse_component_role=parse_component_role,
            requested_structure_component_role=structure_component_role,
            parent_hypothesis_id=parent_hypothesis_id,
            parent_production_id=parent_production_id,
            parent_rhs_index=parent_rhs_index,
            disposition=disposition,
            prerequisite_evaluations=evaluation_tuple,
            failed_condition_ids=tuple(sorted(
                item.prerequisite_id for item in evaluation_tuple if item.status == "violated"
            )),
            source_token_ids=token_ids,
            reason_codes=tuple(sorted(reasons)),
            version_provenance=versions,
        )
        allowed = disposition not in {"rejected", "component_only"} and (
            disposition != "lexical_only" or admission_context == "operand_component"
        )
        return allowed, disposition, evaluation_tuple, diagnostic

    def verify_node(node: ParseNode) -> None:
        if node.production_id in _LEXICAL_PRODUCTION_IDS:
            return
        if node.production_id not in SD05_PRODUCTION_ADMISSION:
            raise GrammarAdmissionConfigurationError(
                f"unregistered materialized production {node.production_id}"
            )
        admission = SD05_PRODUCTION_ADMISSION[node.production_id]
        attributes = dict(node.attributes)
        actual_aliases = set(filter(None, attributes.get("production_aliases", "").split(",")))
        unknown_aliases = actual_aliases - set(admission.production_aliases)
        if unknown_aliases:
            raise GrammarAdmissionConfigurationError(
                f"unregistered production provenance IDs: {sorted(unknown_aliases)}"
            )
        provenance_ids = set(filter(
            None, attributes.get("production_provenance_ids", "").split(",")
        ))
        provenance_ids.update(
            production_id for production_id, _positions in node.rhs_provenance
        )
        unknown_provenance = provenance_ids - set(SD05_PRODUCTION_ADMISSION)
        if unknown_provenance:
            raise GrammarAdmissionConfigurationError(
                f"unregistered production provenance IDs: {sorted(unknown_provenance)}"
            )
        if node.rhs_children:
            if node.rhs_positions != tuple(range(len(node.rhs_children))):
                raise GrammarAdmissionConfigurationError(
                    f"materialized RHS positions changed for {node.production_id}"
                )
            if len(node.rhs_children) != len(admission.manifest_entry.rhs):
                raise GrammarAdmissionConfigurationError(
                    f"materialized RHS arity differs for {node.production_id}"
                )
            for child in node.rhs_children:
                verify_node(child)

    def production_ids_in(node: ParseNode) -> tuple[str, ...]:
        values: set[str] = set()
        for item in walk_rhs(node):
            values.update(provenance_ids(item))
        return tuple(sorted(values))

    for forest_node in result.forest_nodes:
        for alternative in forest_node.alternatives:
            if alternative.production_id not in SD05_PRODUCTION_ADMISSION:
                raise GrammarAdmissionConfigurationError(
                    f"unregistered SPPF production {alternative.production_id}"
                )

    raw_roots = tuple(dict.fromkeys((
        *((result.root_node_id,) if result.root_node_id is not None else ()),
        *result.root_node_ids,
    )))
    parse_alternatives: list[ParseAlternative] = []
    admission_diagnostics: dict[str, ProductionAdmissionDiagnostic] = {}
    complete_root_ids: set[str] = set()
    partial_root_ids: set[str] = set()
    root_token_sets: dict[str, set[str]] = {}
    alternative_count_by_span: dict[tuple[int | None, int | None, tuple[str, ...]], int] = {}
    seen_alternatives: set[tuple[object, ...]] = set()
    public_limit_roots: set[str] = set()

    for root_node_id in raw_roots:
        current_root_scope = root_node_id
        expansion = expand(root_node_id, 0, current_root_scope)
        if not expansion.complete and expansion.reason_codes:
            partial_root_ids.add(root_node_id)
        if not expansion.alternatives:
            if expansion.reason_codes:
                partial_root_ids.add(root_node_id)
            continue
        root_admitted_any = False
        for root in expansion.alternatives:
            verify_node(root)
            token_ids = ordered_ids(_flatten_tokens(root))
            root_token_sets.setdefault(root_node_id, set()).update(token_ids)
            allowed, disposition, prerequisites, diagnostic = admission_for_root(
                root, root_node_id, expansion.complete
            )
            admission_diagnostics[diagnostic.diagnostic_id] = diagnostic
            if not allowed:
                continue
            if not expansion.complete:
                partial_root_ids.add(root_node_id)
            else:
                root_admitted_any = True
            if not token_ids:
                continue
            profile_ids = tuple(sorted({
                value for item in walk_rhs(root)
                for key, value in item.attributes
                if key == "profile_id" and value != "standard"
            }))
            profile_id = profile_ids[0] if len(profile_ids) == 1 else (
                "mixed" if profile_ids else "standard"
            )
            identity_key = (
                profile_id, admission_context, parse_component_role,
                structure_component_role, parent_hypothesis_id,
                parent_production_id, parent_rhs_index, structural_signature(root),
            )
            if identity_key in seen_alternatives:
                continue
            seen_alternatives.add(identity_key)
            span_key = (root.start, root.end, token_ids)
            span_count = alternative_count_by_span.get(span_key, 0)
            if span_count >= max_alternatives:
                record("alternatives_truncated", root.production_id)
                public_limit_roots.add(root_node_id)
                partial_root_ids.add(root_node_id)
                add_limit_event(
                    "public_projection", "max_parse_alternatives",
                    max_alternatives, span_count + 1, root_node_id,
                    (root_node_id, *token_ids), "PUBLIC_ALTERNATIVE_LIMIT",
                )
                continue
            alternative_count_by_span[span_key] = span_count + 1
            parse_alternatives.append(ParseAlternative(
                profile_id=profile_id,
                root=root,
                production_ids=production_ids_in(root),
                token_ids=token_ids,
                family_labels=tuple(sorted({
                    value for item in walk_rhs(root)
                    for key, value in item.attributes if key == "family"
                })),
                root_node_id=root_node_id,
                profile_ids=profile_ids,
                admission_context=admission_context,
                parse_component_role=parse_component_role,
                structure_component_role=structure_component_role,
                parent_hypothesis_id=parent_hypothesis_id,
                parent_production_id=parent_production_id,
                parent_rhs_index=parent_rhs_index,
                admission_disposition=disposition,  # type: ignore[arg-type]
                prerequisite_evaluations=prerequisites,
                admission_diagnostic_ids=(diagnostic.diagnostic_id,),
                complete=expansion.complete,
                version_provenance=versions,
            ))
            record("ast_alternatives_emitted", root.production_id)
        if root_admitted_any and expansion.complete:
            complete_root_ids.add(root_node_id)
        elif root_node_id in raw_roots:
            partial_root_ids.add(root_node_id)

    if result.limit_exceeded:
        add_limit_event(
            "earley", result.limit_name or "earley_resource_limit",
            result.limit_value or 0, result.steps,
            result.root_node_id, None, result.limit_name or "EARLEY_LIMIT",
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
            ), key=lambda item: (
                item.production_id, item.child_node_ids, item.attributes
            ))),
            start=node.start,
            end=node.end,
            terminal_kind=node.terminal_kind,
            attributes=tuple(sorted(node.attributes)),
        )
        for node in result.forest_nodes
    )
    all_token_ids = ordered_ids(token.token_id for token in tokens)
    admitted_complete_root_node_id = (
        result.root_node_id
        if result.root_node_id in complete_root_ids else None
    )
    partial_root_ids = set(raw_roots) - (
        {admitted_complete_root_node_id}
        if admitted_complete_root_node_id is not None else set()
    )
    full_forest_root = forest_by_id.get(result.root_node_id) if result.root_node_id else None
    complete_root_token_ids = ordered_ids(
        full_forest_root.token_ids
        if full_forest_root is not None and result.root_node_id in complete_root_ids
        else ()
    )
    partial_root_token_ids = ordered_ids(
        token_id for root_id in partial_root_ids
        for token_id in root_token_sets.get(root_id, set())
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
    accounted = set(complete_root_token_ids) | set(partial_root_token_ids) | set(forest_only_token_ids)
    unconsumed = tuple(token_id for token_id in all_token_ids if token_id not in accounted)
    ordered_events = tuple(sorted(
        events.values(),
        key=lambda item: (
            {"earley": 0, "materialization": 1, "public_projection": 2}.get(item.stage, 3),
            item.limit_name, item.scope_id or "", item.last_examined_key or (),
        ),
    ))
    diagnostics = MaterializationDiagnostics(
        **totals,
        incomplete_node_ids=tuple(sorted(incomplete_node_ids)),
        omitted_packed_alternative_ids=tuple(sorted(omitted_packed_ids)),
        production_work=tuple(
            MaterializationProductionDiagnostics(production_id, **counts)
            for production_id, counts in sorted(production_work.items())
        ),
    )
    result_payload = {
        "versions": versions.as_dict(),
        "admission_context": admission_context,
        "parse_component_role": parse_component_role,
        "structure_component_role": structure_component_role,
        "parent_hypothesis_id": parent_hypothesis_id,
        "parent_production_id": parent_production_id,
        "parent_rhs_index": parent_rhs_index,
        "alternatives": [
            parse_alternative_dict(item) for item in parse_alternatives
        ],
        "limits": [
            (item.stage, item.limit_name, item.limit_value, item.attempted_count,
             item.scope_id, item.last_examined_key, item.reason)
            for item in ordered_events
        ],
        "forest_node_ids": [item.node_id for item in packed_nodes],
    }
    return GrammarResult(
        alternatives=tuple(parse_alternatives),
        unconsumed_token_ids=unconsumed,
        limit_exceeded=bool(ordered_events),
        steps=result.steps,
        admission_context=admission_context,
        limit_events=ordered_events,
        forest_nodes=packed_nodes,
        earley_diagnostics=result.diagnostics,
        materialization_diagnostics=diagnostics,
        root_node_id=admitted_complete_root_node_id,
        root_node_ids=raw_roots,
        partial_root_node_ids=tuple(
            root_id for root_id in raw_roots if root_id in partial_root_ids
        ),
        partial_projection_limit_exceeded=bool(public_limit_roots),
        complete_root_token_ids=complete_root_token_ids,
        partial_root_token_ids=partial_root_token_ids,
        forest_only_token_ids=forest_only_token_ids,
        parse_component_role=parse_component_role,
        structure_component_role=structure_component_role,
        parent_hypothesis_id=parent_hypothesis_id,
        parent_production_id=parent_production_id,
        parent_rhs_index=parent_rhs_index,
        admission_diagnostics=tuple(sorted(
            admission_diagnostics.values(), key=lambda item: item.diagnostic_id
        )),
        version_provenance=versions,
        result_id=_record_digest(result_payload),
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
        "rhs_children": [_node_dict(child) for child in node.rhs_children],
        "rhs_positions": list(node.rhs_positions),
        "rhs_provenance": [
            {"production_id": production_id, "rhs_positions": list(positions)}
            for production_id, positions in node.rhs_provenance
        ],
        "attributes": dict(node.attributes),
    }



def parse_notation_tokens(
    source_tokens: Iterable[SourceNotationToken],
    *,
    admission_context: ParseAdmissionContext,
    parse_component_role: ParseComponentRole | None = None,
    structure_component_role: NotationStructureComponentRole | None = None,
    parent_hypothesis_id: str | None = None,
    parent_production_id: str | None = None,
    parent_rhs_index: int | None = None,
    max_alternatives: int = MAX_PARSE_ALTERNATIVES,
    max_nesting_depth: int = MAX_NESTING_DEPTH,
    max_production_steps: int = MAX_PRODUCTION_STEPS,
    max_region_tokens: int = MAX_REGION_TOKENS,
    max_lexical_alternatives: int = MAX_LEXICAL_ALTERNATIVES,
    max_expansion_attempts: int = MAX_MATERIALIZATION_EXPANSION_ATTEMPTS,
    max_derivation_combinations: int = MAX_MATERIALIZATION_COMBINATIONS,
    prerequisite_evaluations: Sequence[PrerequisiteEvaluation] = (),
) -> GrammarResult:
    """Parse source-addressed tokens with the authoritative bounded Earley parser.

    Whitespace remains a source boundary observation, while non-whitespace
    tokens become edges in the SD-05 lexical lattice. The Earley chart and SPPF
    retain competing grammar and lexical derivations; AST materialization is a
    bounded compatibility view over that forest.
    """
    request = _validate_admission_request(
        admission_context,
        parse_component_role=parse_component_role,
        structure_component_role=structure_component_role,
        parent_hypothesis_id=parent_hypothesis_id,
        parent_production_id=parent_production_id,
        parent_rhs_index=parent_rhs_index,
    )
    limits = (
        max_alternatives,
        max_nesting_depth,
        max_production_steps,
        max_region_tokens,
        max_lexical_alternatives,
        max_expansion_attempts,
        max_derivation_combinations,
    )
    if min(limits) < 1:
        raise ValueError("notation grammar resource limits must be positive")

    source_items = tuple(source_tokens)
    tokens: list[GrammarToken] = []
    pending_space = False
    for item in source_items:
        token_text = item.text
        if token_text.isspace():
            pending_space = True
            continue
        tokens.append(GrammarToken(
            token_id=item.token_id,
            text=token_text,
            kinds=tuple(
                alternative.kind
                for alternative in item.alternatives
            ),
            source_order=item.source_order_start,
            gap_before=pending_space,
            source_observation_ids=item.source_observation_ids,
            script_vertical_role=item.script_vertical_role,
            script_position_evidence_ids=item.script_position_evidence_ids,
            script_position_measurement_status=item.script_position_measurement_status,
        ))
        pending_space = False

    token_tuple = tuple(tokens)
    if not token_tuple:
        return GrammarResult(
            alternatives=(),
            unconsumed_token_ids=(),
            limit_exceeded=False,
            steps=0,
            admission_context=admission_context,
            parse_component_role=parse_component_role,
            structure_component_role=structure_component_role,
            parent_hypothesis_id=parent_hypothesis_id,
            parent_production_id=parent_production_id,
            parent_rhs_index=parent_rhs_index,
        )

    earley_result = parse_notation_tokens_earley(
        token_tuple,
        admission_context=admission_context,
        parse_component_role=parse_component_role,
        structure_component_role=structure_component_role,
        parent_hypothesis_id=parent_hypothesis_id,
        parent_production_id=parent_production_id,
        parent_rhs_index=parent_rhs_index,
        max_steps=max_production_steps,
        max_alternatives=max_alternatives,
        max_region_tokens=max_region_tokens,
        max_lexical_alternatives=max_lexical_alternatives,
    )
    return materialize_sd05_earley_result(
        earley_result,
        token_tuple,
        admission_context=admission_context,
        parse_component_role=parse_component_role,
        structure_component_role=structure_component_role,
        parent_hypothesis_id=parent_hypothesis_id,
        parent_production_id=parent_production_id,
        parent_rhs_index=parent_rhs_index,
        max_alternatives=max_alternatives,
        max_nesting_depth=max_nesting_depth,
        max_expansion_attempts=max_expansion_attempts,
        max_derivation_combinations=max_derivation_combinations,
        prerequisite_evaluations=prerequisite_evaluations,
    )

def parse_alternative_dict(alternative: ParseAlternative) -> dict[str, object]:
    """Return the stable, source- and admission-aware parse serialization."""
    return {
        "profile_id": alternative.profile_id,
        "profile_ids": list(alternative.profile_ids),
        "root": _node_dict(alternative.root),
        "production_ids": list(alternative.production_ids),
        "token_ids": list(alternative.token_ids),
        "family_labels": list(alternative.family_labels),
        "root_node_id": alternative.root_node_id,
        "admission_context": alternative.admission_context,
        "parse_component_role": alternative.parse_component_role,
        "structure_component_role": alternative.structure_component_role,
        "parent_hypothesis_id": alternative.parent_hypothesis_id,
        "parent_production_id": alternative.parent_production_id,
        "parent_rhs_index": alternative.parent_rhs_index,
        "admission_disposition": alternative.admission_disposition,
        "prerequisite_evaluations": [
            {
                "prerequisite_id": item.prerequisite_id,
                "status": item.status,
                "evidence_ids": list(item.evidence_ids),
                "source_token_ids": list(item.source_token_ids),
                "reason_codes": list(item.reason_codes),
                "policy_adjudication_ids": list(item.policy_adjudication_ids),
            }
            for item in alternative.prerequisite_evaluations
        ],
        "admission_diagnostic_ids": list(alternative.admission_diagnostic_ids),
        "complete": alternative.complete,
        "version_provenance": alternative.version_provenance.as_dict(),
    }
