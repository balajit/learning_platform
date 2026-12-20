"""Independent static target grammar manifest and runtime parity checks.

The declaration table below is transcribed from the normative G11 target table;
it is not derived from the runtime grammar production registry.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Protocol

BASELINE_MANIFEST_VERSION = "sd05-production-manifest-1.19"
MANIFEST_VERSION = "sd05-production-manifest-1.20"


@dataclass(frozen=True)
class GrammarManifestEntry:
    """One declaration and its target semantic/admission mapping."""

    production_id: str
    lhs: str
    rhs: tuple[str, ...]
    node_kind: str
    family: str
    profile_id: str
    source_attributes: str | None
    structure_kind: str | None
    component_list_kind: str | None
    completeness: str
    admission_disposition: str
    admission_condition: str | None = None

    @property
    def runtime_attributes(self) -> tuple[tuple[str, str], ...]:
        """Return source attributes in the runtime grammar's tuple representation."""
        if self.source_attributes is None:
            return ()
        attributes: list[tuple[str, str]] = []
        for item in self.source_attributes.split("; "):
            if item == "m2.phy01.pattern_adjudication":
                attributes.append(("structural_prerequisite", item))
                continue
            key, separator, value = item.partition("=")
            attributes.append((key, value if separator else ""))
        return tuple(attributes)


class GrammarDeclaration(Protocol):
    """Runtime declaration fields consumed by parity validation."""

    production_id: str
    lhs: str
    rhs: tuple[str, ...]
    node_kind: str | None
    family: str | None
    profile_id: str
    attributes: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class ManifestFieldMismatch:
    production_id: str
    field: str
    expected: object
    actual: object


@dataclass(frozen=True)
class ManifestValidationResult:
    duplicate_manifest_ids: tuple[str, ...]
    duplicate_runtime_ids: tuple[str, ...]
    missing_ids: tuple[str, ...]
    extra_ids: tuple[str, ...]
    field_mismatches: tuple[ManifestFieldMismatch, ...]

    @property
    def is_valid(self) -> bool:
        return not any(
            (
                self.duplicate_manifest_ids,
                self.duplicate_runtime_ids,
                self.missing_ids,
                self.extra_ids,
                self.field_mismatches,
            )
        )


# Columns: ID, LHS, ordered RHS, node kind, family, profile, source attributes,
# structure kind, component-list kind, completeness, disposition, condition.
_TARGET_ROWS = """
sd05.content.relation.v1|Content|Relation|relation|relation|standard||||complete|TRANSPARENT_WRAPPER|
sd05.content.expression.v1|Content|Expression|expression|algebra|standard||||complete|TRANSPARENT_WRAPPER|
sd05.content.differential_term.v1|Content|DifferentialTerm|differential_term_candidate|calculus|differential_terms||||complete|TRANSPARENT_WRAPPER|
sd05.calculus.integral_application.content.v1|Content|CalculusExpression|integral_application_candidate|calculus|differential_terms||||complete|TRANSPARENT_WRAPPER|
sd05.content.chemical_reaction.v1|Content|ChemicalReaction|chemical_reaction_candidate|chemical_reaction|standard||||complete|TRANSPARENT_WRAPPER|
sd05.content.set_builder.v1|Content|SetBuilder|set_builder_candidate|sets_logic|standard||||complete|TRANSPARENT_WRAPPER|
sd05.content.vector.v1|Content|VectorExpression|vector_calculus_application|vector_calculus|standard||||complete|TRANSPARENT_WRAPPER|
sd05.content.array.v1|Content|ArrayCandidate|array_candidate|matrices_arrays|standard||||complete|TRANSPARENT_WRAPPER|
sd05.content.system.v1|Content|SystemCandidate|system_candidate|systems|standard||||complete|TRANSPARENT_WRAPPER|
sd05.content.sequence.v1|Content|SequenceCandidate|sequence_candidate|sequences|standard||||complete|TRANSPARENT_WRAPPER|
sd05.expression.additive.v1|Expression|Additive|expression|algebra|standard||||complete|TRANSPARENT_WRAPPER|
sd05.expression.quantity.v1|Expression|Quantity|quantity_candidate|quantities_units|unit_vocabulary||quantity||complete|STRUCTURAL_ROOT|
sd05.expression.chemical.v1|Expression|ChemicalFormula|chemical_formula_candidate|chemical_formula|chemical_symbols||chemical_formula||complete|STRUCTURAL_ROOT|
sd05.expression.set.v1|Expression|SetExpression|set_expression_candidate|sets_logic|standard||set_expression||complete|STRUCTURAL_ROOT|
sd05.expression.vector.v1|Expression|VectorExpression|vector_calculus_application|vector_calculus|standard||vector_expression||complete|STRUCTURAL_ROOT|
sd05.expression.array.v1|Expression|ArrayCandidate|array_candidate|matrices_arrays|standard||array||complete|STRUCTURAL_ROOT|
sd05.expression.radical_expression.v1|Expression|Radical|radical_candidate|radicals|standard||radical||complete|STRUCTURAL_ROOT|
sd05.expression.function_composition.v1|Expression|FunctionComposition|function_composition_candidate|functions|standard||function_composition||complete|STRUCTURAL_ROOT|
sd05.relation.binary.v1|Relation|Expression @relation Expression|binary_expression|relation|standard||relation||complete|STRUCTURAL_ROOT|
sd05.relation.chain.left.v1|Relation|Relation @relation Expression|relation_chain_candidate|relation|standard||relation||complete|STRUCTURAL_ROOT|
sd05.relation.chain.right.v1|Relation|Expression @relation Relation|relation_chain_candidate|relation|relation_right_associative||relation||complete|STRUCTURAL_ROOT|
sd05.expression.additive.binary.v1|Additive|Additive @additive Multiplicative|binary_expression|algebra|standard||nary_expression||complete|STRUCTURAL_ROOT|
sd05.expression.additive.binary.right.v1|Additive|Multiplicative @additive Additive|binary_expression|algebra|additive_right_associative||nary_expression||complete|STRUCTURAL_ROOT|
sd05.expression.additive.term.v1|Additive|Multiplicative|expression|algebra|standard||||complete|TRANSPARENT_WRAPPER|
sd05.expression.multiplicative.v1|Multiplicative|Multiplicative @multiplicative Power|binary_expression|algebra|standard||nary_expression||complete|STRUCTURAL_ROOT|
sd05.expression.multiplicative.division.right.v1|Multiplicative|Power @division Multiplicative|binary_expression|algebra|division_right_associative||nary_expression||complete|STRUCTURAL_ROOT|
sd05.expression.juxtaposition.standard.v1|Multiplicative|Multiplicative AdjacentPrimary|implicit_product|algebra|standard||nary_expression||complete|STRUCTURAL_ROOT|
sd05.expression.juxtaposition.v1|Multiplicative|Multiplicative AdjacentPrimary|implicit_product|algebra|implicit_product_tighter_than_division||nary_expression||complete|STRUCTURAL_ROOT|
sd05.expression.multiplicative.power.v1|Multiplicative|Power|expression|algebra|standard||||complete|TRANSPARENT_WRAPPER|
sd05.expression.power.v1|Power|Postfix @power Power|binary_expression|algebra|standard||power||complete|STRUCTURAL_ROOT|
sd05.expression.power.unary.v1|Power|Unary|expression|algebra|standard||||complete|TRANSPARENT_WRAPPER|
sd05.expression.power.unary_tighter.v1|Power|TightUnary @power Power|binary_expression|algebra|unary_tighter_than_power||power||complete|STRUCTURAL_ROOT|
sd05.expression.unary.v1|Unary|@prefix Power|unary_expression|algebra|standard|production_aliases=sd05.expression.unary.power_precedence.v1|expression||complete|STRUCTURAL_ROOT|
sd05.expression.unary.postfix.v1|Unary|Postfix|expression|algebra|standard||||complete|TRANSPARENT_WRAPPER|
sd05.expression.unary.tight_prefix.v1|TightUnary|@prefix Postfix|unary_expression|algebra|unary_tighter_than_power||expression||complete|STRUCTURAL_ROOT|
sd05.expression.postfix.primary.v1|Postfix|Primary|expression|algebra|standard||||complete|TRANSPARENT_WRAPPER|
sd05.primary.number.v1|Primary|@number|number|arithmetic|standard||||complete|LEXICAL_ONLY|
sd05.lexical.identifier_alternative.v1|Primary|@identifier|identifier|algebra|standard||expression||complete|CONDITIONAL_ROOT|
sd05.primary.unit.v1|Primary|@unit|unit|quantities_units|standard||||complete|LEXICAL_ONLY|
sd05.function.application.v1|Primary|@function_name @open_paren ArgumentList @close_paren|function_application|functions|standard||function_application||complete|STRUCTURAL_ROOT|
sd05.function.application.ambiguous.v1|Primary|@identifier @open_paren ArgumentList @close_paren|function_application|functions|identifier_parenthesis_as_function||function_application||complete|STRUCTURAL_ROOT|
sd05.expression.grouped.v1|Primary|@open_paren Expression @close_paren|grouped_expression|grouping|standard||fence||complete|STRUCTURAL_ROOT|
sd05.expression.grouped.bracket.v1|Primary|@open_bracket Expression @close_bracket|grouped_expression|grouping|standard||fence||complete|STRUCTURAL_ROOT|
sd05.expression.primary.quantity.v1|Primary|Quantity|quantity_candidate|quantities_units|unit_vocabulary||||complete|TRANSPARENT_WRAPPER|
sd05.expression.primary.chemistry.v1|Primary|ChemicalFormula|chemical_formula_candidate|chemical_formula|chemical_symbols||||complete|TRANSPARENT_WRAPPER|
sd05.expression.primary.calculus.v1|Primary|CalculusPrimary|calculus_candidate|calculus|standard||||complete|TRANSPARENT_WRAPPER|
sd05.expression.primary.vector.v1|Primary|VectorExpression|vector_calculus_application|vector_calculus|standard||||complete|TRANSPARENT_WRAPPER|
sd05.expression.primary.set.v1|Primary|SetExpression|set_expression_candidate|sets_logic|standard||||complete|TRANSPARENT_WRAPPER|
sd05.expression.primary.array.v1|Primary|ArrayCandidate|array_candidate|matrices_arrays|standard||||complete|TRANSPARENT_WRAPPER|
sd05.expression.primary.radical.v1|Primary|Radical|radical_candidate|radicals|standard||||complete|TRANSPARENT_WRAPPER|
sd05.expression.primary.composition.v1|Primary|FunctionComposition|function_composition_candidate|functions|standard||||complete|TRANSPARENT_WRAPPER|
sd05.expression.adjacent.identifier.v1|AdjacentPrimary|@identifier_adjacent|identifier|algebra|standard||||complete|LEXICAL_ONLY|
sd05.expression.adjacent.number.v1|AdjacentPrimary|@number_adjacent|number|arithmetic|standard||||complete|LEXICAL_ONLY|
sd05.expression.adjacent.unit.v1|AdjacentPrimary|@unit_adjacent|unit|quantities_units|standard||||complete|LEXICAL_ONLY|
sd05.expression.adjacent.element.v1|AdjacentPrimary|@chemical_element_adjacent|chemical_element_candidate|chemical_formula|standard||||complete|LEXICAL_ONLY|
sd05.function.application.adjacent_factor.v1|AdjacentPrimary|@function_name @identifier_adjacent|function_application|functions|standard||function_application||complete|STRUCTURAL_ROOT|
sd05.quantity.numeric_unit.v1|Quantity|@number @unit|quantity_candidate|quantities_units|unit_vocabulary||quantity||complete|STRUCTURAL_ROOT|
sd05.quantity.numeric_unit_expression.v1|Quantity|@number UnitExpression|quantity_candidate|quantities_units|unit_vocabulary||quantity||complete|STRUCTURAL_ROOT|
sd05.quantity.measured_value_uncertainty.v1|Quantity|@number @plusminus @number UnitExpression|measured_value_uncertainty_candidate|quantities_units|unit_vocabulary||quantity||complete|STRUCTURAL_ROOT|
sd05.quantity.unit_atom.v1|UnitExpression|@unit|unit|quantities_units|unit_vocabulary||||complete|STRUCTURAL_COMPONENT|
sd05.quantity.unit_product.v1|UnitExpression|UnitExpression @multiplicative @unit|unit_product_candidate|quantities_units|unit_vocabulary||unit_expression||complete|STRUCTURAL_COMPONENT|
sd05.quantity.unit_power.v1|UnitExpression|UnitExpression @power @number|unit_power_candidate|quantities_units|unit_vocabulary||unit_expression||complete|STRUCTURAL_COMPONENT|
sd05.chemistry.element.v1|ChemicalFormula|@chemical_element_adjacent|chemical_element_candidate|chemical_formula|chemical_symbols||chemical_formula||complete|CONDITIONAL_ROOT|
sd05.chemistry.element_sequence.v1|ChemicalFormula|@chemical_sequence|chemical_formula_candidate|chemical_formula|chemical_symbols||chemical_formula||complete|STRUCTURAL_ROOT|
sd05.chemistry.formula.group.v1|ChemicalFormula|FormulaGroup|chemical_formula_group_candidate|chemical_formula|chemical_symbols||formula_group||complete|STRUCTURAL_COMPONENT|
sd05.chemistry.formula_group.composition.v1|ChemicalFormula|ChemicalFormula FormulaGroup|chemical_formula_composition_candidate|chemical_formula|chemical_symbols||chemical_formula||complete|STRUCTURAL_ROOT|
sd05.chemistry.formula_group.parenthesis.v1|FormulaGroup|@open_paren ChemicalFormula @close_paren|chemical_formula_group_candidate|chemical_formula|chemical_symbols||formula_group||complete|STRUCTURAL_COMPONENT|
sd05.chemistry.formula_group.bracket.v1|FormulaGroup|@open_bracket ChemicalFormula @close_bracket|chemical_formula_group_candidate|chemical_formula|chemical_symbols||formula_group||complete|STRUCTURAL_COMPONENT|
sd05.chemistry.formula_group.multiplier.v1|FormulaGroup|FormulaGroup @number|chemical_group_multiplier_candidate|chemical_formula|chemical_symbols|structural_prerequisite=sd06.chemical_group_multiplier_attachment|formula_group||complete|CONDITIONAL_COMPONENT|
sd05.chemistry.formula_composition.v1|ChemicalFormula|ChemicalFormula @chemical_element_adjacent|chemical_formula_composition_candidate|chemical_formula|chemical_symbols||chemical_formula||complete|STRUCTURAL_ROOT|
sd05.chemistry.atom_count_subscript.v1|ChemicalFormula|ChemicalFormula ScriptOperand|chemical_atom_count_candidate|chemical_formula|chemical_symbols|structural_prerequisite=sd06.script_attachment+sd06.chemical_atom_count_attachment|chemical_formula||complete|CONDITIONAL_ROOT|
sd05.chemistry.reaction_side.species.v1|ReactionSide|ChemicalFormula|chemical_reaction_side_candidate|chemical_reaction|standard||chemical_species||complete|STRUCTURAL_COMPONENT|
sd05.chemistry.reaction_side.composition.v1|ReactionSide|ReactionSide @participant_separator ChemicalFormula|chemical_reaction_side_candidate|chemical_reaction|standard||reaction_side||complete|STRUCTURAL_COMPONENT|
sd05.chemistry.reaction_arrow.v1|ChemicalReaction|ReactionSide @reaction_arrow ReactionSide|chemical_reaction_candidate|chemical_reaction|chemical_symbols||chemical_reaction||complete|STRUCTURAL_ROOT|
sd05.sets_logic.binary.v1|SetExpression|Expression @set_operator Expression|set_expression_candidate|sets_logic|standard||set_expression||complete|STRUCTURAL_ROOT|
sd05.sets_logic.set_builder.v1|SetBuilder|@open_brace Relation @bar Expression @close_brace|set_builder_candidate|sets_logic|standard||set_builder||complete|STRUCTURAL_ROOT|
sd05.calculus.integral_application.v1|CalculusExpression|IntegralOperator IntegralBounds IntegralBody DifferentialAttachment|integral_application_candidate|calculus|differential_terms||integral_application||complete|STRUCTURAL_ROOT|
sd05.calculus.integral_operator.v1|IntegralOperator|@integral|integral_operator_candidate|calculus|differential_terms||||complete|STRUCTURAL_COMPONENT|
sd05.calculus.integral_bounds.v1|IntegralBounds|@lower_marker Expression @upper_marker Expression|integral_bounds_candidate|calculus|differential_terms|structural_prerequisite=sd06.sd07.operator_limits|operator_bounds||complete|CONDITIONAL_COMPONENT|
sd05.calculus.integral_body.v1|IntegralBody|Expression|integral_body_candidate|calculus|differential_terms||expression||complete|STRUCTURAL_COMPONENT|
sd05.calculus.differential_attachment.v1|DifferentialAttachment|DifferentialAtom|differential_attachment_candidate|calculus|differential_terms||differential_term||complete|STRUCTURAL_COMPONENT|
sd05.calculus.integral_application.indefinite.v1|CalculusExpression|IntegralOperator IntegralBody DifferentialAttachment|integral_application_candidate|calculus|differential_terms||integral_application||complete|STRUCTURAL_ROOT|
sd05.calculus.integral_application.open.v1|CalculusExpression|IntegralOperator IntegralBody DifferentialAttachment|integral_application_candidate|calculus|large_operator_as_function||integral_application||complete|STRUCTURAL_ROOT|
sd05.operator.incomplete_body.v1|CalculusExpression|@integral @lower_marker Expression @upper_marker Expression|integral_application_candidate|calculus|large_operator_as_function||integral_application||partial_candidate|STRUCTURAL_COMPONENT|
sd05.calculus.derivative_ratio.v1|CalculusPrimary|@identifier @division @differential|derivative_operator_candidate|calculus|differential_terms|production_aliases=sd05.calculus.derivative_ratio.identifier.v1,sd05.calculus.derivative_ratio.identifier.v2|differential_term||complete|STRUCTURAL_ROOT|
sd05.vector_calculus.operator_application.v1|VectorExpression|@nabla @vector_operator Expression|vector_calculus_application|vector_calculus|standard||vector_expression||complete|STRUCTURAL_ROOT|
sd05.array.separated_entries.v1|ArrayCandidate|@open_paren Expression @comma Expression @close_paren|tuple_or_array_candidate|matrices_arrays|standard|structural_prerequisite=sd07.array_membership; production_aliases=sd05.array.separated_entries.evidence.contract.v1|array||complete|CONDITIONAL_ROOT|
sd05.array.separated_entries.bracket.v1|ArrayCandidate|@open_bracket Expression @comma Expression @close_bracket|tuple_or_array_candidate|matrices_arrays|standard|structural_prerequisite=sd07.array_membership; production_aliases=sd05.array.separated_entries.bracket.evidence.contract.v1|array||complete|CONDITIONAL_ROOT|
sd05.system.comma_separated_relations.v1|SystemCandidate|@open_brace Relation @comma Relation @close_brace|system_candidate|systems|standard|structural_prerequisite=sd07.system_membership|system||complete|CONDITIONAL_ROOT|
sd05.function.composition.v1|FunctionComposition|Expression @composition Expression|function_composition_candidate|functions|standard||function_composition||complete|STRUCTURAL_ROOT|
sd05.sequence.ellipsis.v1|SequenceCandidate|Expression @ellipsis Expression|sequence_candidate|sequences|standard||sequence||complete|STRUCTURAL_ROOT|
sd05.expression.radical.v1|Radical|@radical Expression|radical_candidate|radicals|standard|structural_prerequisite=sd07.radical_scope|radical||complete|CONDITIONAL_ROOT|
sd05.expression.indexed_radical.v1|Radical|ScriptOperand @radical Expression|indexed_radical_candidate|radicals|standard|structural_prerequisite=sd06.script_attachment+sd07.radical_scope; production_aliases=sd05.expression.indexed_radical.evidence.v1|radical||complete|CONDITIONAL_ROOT|
sd05.function.power_application.v1|Primary|@identifier @power @number @open_paren Expression @close_paren|function_power_application_candidate|functions|function_power_parenthesis||function_application||complete|STRUCTURAL_ROOT|
sd05.content.physics_style_pattern.v1|Content|PhysicsPattern|physics_style_pattern_candidate|physics_style_pattern|physics_style_patterns||physics_pattern||complete|CONDITIONAL_ROOT|requires an exact PhysicsPatternRule whose rule-specific admission_state is qualified
sd05.physics_style.quantity_relation.v1|PhysicsPattern|Relation|physics_quantity_relation_candidate|physics_style_pattern|quantity_bearing_relation||physics_pattern||complete|CONDITIONAL_ROOT|exact PhysicsPatternRule match and rule-specific admission_state required; family labels alone are insufficient
sd05.physics_style.F_ma.v1|PhysicsPattern|@physics_force_symbol @equality @physics_ma_identifier|physics_fma_template_candidate|physics_style_pattern|physics_template_F_ma|m2.phy01.pattern_adjudication|physics_pattern||complete|CONDITIONAL_ROOT|requires m2.phy01.pattern_adjudication
sd05.physics_style.v_squared_relation.v1|PhysicsPattern|@physics_velocity @script @equality @physics_initial_velocity @script @additive @number @physics_as_identifier|physics_v_squared_template_candidate|physics_style_pattern|physics_template_v2_u2_2as|m2.phy01.pattern_adjudication|physics_pattern||complete|CONDITIONAL_ROOT|exact Unicode superscript roles and m2.phy01.pattern_adjudication required; no M1-B geometry dependency
sd05.content.equation.v1|Content|Equation|equation_candidate|relation|standard||||complete|TRANSPARENT_WRAPPER|
sd05.content.definition.v1|Content|Definition|definition_candidate|relation|standard||||complete|TRANSPARENT_WRAPPER|
sd05.content.constraint.v1|Content|Constraint|constraint_candidate|relation|standard||||complete|TRANSPARENT_WRAPPER|
sd05.content.large_operator.v1|Content|LargeOperatorApplication|large_operator_candidate|calculus|standard||||complete|TRANSPARENT_WRAPPER|
sd05.content.nary.v1|Content|NaryExpression|nary_expression_candidate|sequences|standard||||complete|TRANSPARENT_WRAPPER|
sd05.expression.large_operator.v1|Expression|LargeOperatorApplication|large_operator_candidate|calculus|standard||large_operator_application||complete|STRUCTURAL_ROOT|
sd05.expression.nary.v1|Expression|NaryExpression|nary_expression_candidate|sequences|standard||nary_expression||complete|STRUCTURAL_ROOT|
sd05.equation.equality.v1|Equation|Expression @equality Expression|binary_expression|relation|standard||equation||complete|STRUCTURAL_ROOT|
sd05.definition.assignment.v1|Definition|Expression @definition Expression|definition_candidate|relation|standard||definition||complete|STRUCTURAL_ROOT|
sd05.constraint.relation.v1|Constraint|Expression @constraint_relation Expression|constraint_candidate|relation|standard||constraint||complete|STRUCTURAL_ROOT|
sd05.sets_logic.relation.v1|SetRelation|Expression @set_relation Expression|set_relation_candidate|sets_logic|standard||relation||complete|STRUCTURAL_ROOT|
sd05.content.set_relation.v1|Content|SetRelation|set_relation_candidate|sets_logic|standard||||complete|TRANSPARENT_WRAPPER|
sd05.sets_logic.quantifier.v1|QuantifiedExpression|@quantifier Expression @relation Expression|quantifier_candidate|sets_logic|standard|production_aliases=sd05.sets_logic.quantifier.application.v1|quantified_expression||complete|STRUCTURAL_ROOT|
sd05.content.quantifier.v1|Content|QuantifiedExpression|quantifier_candidate|sets_logic|standard||||complete|TRANSPARENT_WRAPPER|
sd05.geometry.angle_prefix.v1|Primary|@angle_prefix Expression|angle_prefix_candidate|geometry|standard||expression||complete|STRUCTURAL_ROOT|
sd05.expression.nary.sequence.v1|NaryExpression|@number @comma @number @comma @number|nary_expression_candidate|sequences|standard|structural_prerequisite=sd07.sequence_structure|nary_expression||complete|CONDITIONAL_ROOT|
sd05.expression.nary.pair.v1|NaryExpression|@number @comma @number|nary_expression_candidate|sequences|standard|structural_prerequisite=sd07.sequence_structure|nary_expression||complete|CONDITIONAL_ROOT|
sd05.system.comma_separated_relations.unbraced.v1|SystemCandidate|Relation @comma Relation|system_candidate|systems|standard|structural_prerequisite=sd07.system_membership; production_aliases=sd05.system.comma_separated_relations.unbraced.evidence.contract.v1|system||complete|CONDITIONAL_ROOT|
sd05.operator.large.v1|LargeOperatorApplication|@integral @lower_marker Expression @upper_marker Expression|large_operator_candidate|calculus|large_operator_as_function|structural_prerequisite=sd06.sd07.operator_limits|integral_application||partial_candidate|CONDITIONAL_COMPONENT|
sd05.operator.application.v1|LargeOperatorApplication|@large_operator @lower_marker @open_brace Relation @close_brace @upper_marker Expression Expression|large_operator_application_candidate|calculus|large_operator_as_function|structural_prerequisite=sd06.sd07.operator_limits|large_operator_application||complete|CONDITIONAL_ROOT|
sd05.operator.application.simple.v1|LargeOperatorApplication|@large_operator Expression|large_operator_application_candidate|calculus|large_operator_as_function||large_operator_application||complete|STRUCTURAL_ROOT|
sd05.quantity.unit_operation.v1|UnitExpression|UnitExpression @division UnitExpression|unit_quotient_candidate|quantities_units|unit_vocabulary||unit_expression||complete|STRUCTURAL_COMPONENT|
sd05.chemistry.charge_candidate.v1|ChemicalFormula|ChemicalFormula @charge_script|chemical_charge_candidate|chemical_formula|chemical_symbols|structural_prerequisite=sd06.chemical_charge_attachment|chemical_species||complete|CONDITIONAL_ROOT|
sd05.chemistry.isotope_prefix.v1|ChemicalFormula|@isotope_prefix ChemicalFormula|chemical_isotope_candidate|chemical_formula|chemical_symbols|structural_prerequisite=sd06.chemical_isotope_attachment|chemical_species||complete|CONDITIONAL_ROOT|
sd05.chemistry.phase_marker.v1|ChemicalFormula|ChemicalFormula @open_paren @phase_marker @close_paren|chemical_phase_candidate|chemical_formula|chemical_symbols|production_aliases=sd05.chemistry.reaction_side.phase.v1|chemical_species||complete|STRUCTURAL_ROOT|
sd05.chemistry.stoichiometric_coefficient.v1|ChemicalFormula|@stoichiometric_coefficient ChemicalFormula|stoichiometric_coefficient_candidate|chemical_formula|chemical_symbols|production_aliases=sd05.chemistry.reaction_side.coefficient.v1|chemical_species||complete|STRUCTURAL_ROOT|
sd05.chemistry.formula_composition.unpositioned.v1|ChemicalFormula|ChemicalFormula @number ChemicalFormula|chemical_formula_composition_candidate|chemical_formula|chemical_symbols|structural_prerequisite=sd06.chemical_atom_count_attachment|chemical_formula||complete|CONDITIONAL_ROOT|
sd05.chemistry.formula_composition.unpositioned_suffix.v1|ChemicalFormula|ChemicalFormula @number|chemical_formula_composition_candidate|chemical_formula|chemical_symbols|structural_prerequisite=sd06.chemical_atom_count_attachment|chemical_formula||complete|CONDITIONAL_ROOT|
sd05.calculus.differential_atom.v1|DifferentialAtom|@differential|differential_term_candidate|calculus_differential|differential_terms||||complete|STRUCTURAL_COMPONENT|
sd05.calculus.differential_term.v1|DifferentialTerm|Expression DifferentialAtom|differential_term_candidate|calculus|differential_terms||differential_term||complete|STRUCTURAL_ROOT|
sd05.calculus.derivative_ratio.expanded.v1|CalculusPrimary|@identifier @division @identifier @identifier|derivative_operator_candidate|calculus|differential_terms|production_aliases=sd05.calculus.derivative_ratio.expanded.v3|differential_term||complete|STRUCTURAL_ROOT|
sd05.expression.function_power.script.v1|Primary|@function_name @script @identifier_adjacent|function_power_application_candidate|functions|function_power_parenthesis||function_application||complete|STRUCTURAL_ROOT|
sd05.expression.function_power.spaced.v1|Primary|@function_name @script Primary|function_power_application_candidate|functions|function_power_parenthesis||function_application||complete|STRUCTURAL_ROOT|
sd05.function.large_operator.application.v1|LargeOperatorApplication|@large_operator @open_paren ArgumentList @close_paren|large_operator_candidate|functions|large_operator_as_function||large_operator_application||complete|STRUCTURAL_ROOT|
sd05.function.argument_list.single.v1|ArgumentList|Expression|argument_list_candidate|functions|standard||component_list|function_argument_list|complete|STRUCTURAL_COMPONENT|
sd05.function.argument_list.pair.v1|ArgumentList|Expression @comma Expression|argument_list_candidate|functions|standard||component_list|function_argument_list|complete|STRUCTURAL_COMPONENT|
sd05.function.argument_list.nary.v1|ArgumentList|ArgumentList @comma Expression|argument_list_candidate|functions|standard||component_list|function_argument_list|complete|STRUCTURAL_COMPONENT|
sd05.chemistry.reaction_side.species_coefficient.v1|ReactionSide|@stoichiometric_coefficient ChemicalFormula|chemical_reaction_side_candidate|chemical_reaction|chemical_symbols||chemical_species||complete|STRUCTURAL_ROOT|
sd05.expression.function_power.script_argument.v1|Primary|@function_name @script Expression|function_power_application_candidate|functions|function_power_parenthesis||function_application||complete|STRUCTURAL_ROOT|
sd05.sequence.parenthesized_ellipsis.v1|SequenceCandidate|@open_paren Expression @comma Expression @comma @ellipsis @close_paren|sequence_candidate|sequences|standard|structural_prerequisite=sd07.sequence_structure|sequence||complete|STRUCTURAL_ROOT|
sd05.quantity.unit_juxtaposition.v1|UnitExpression|UnitExpression @unit_adjacent|unit_product_candidate|quantities_units|unit_vocabulary||unit_expression||complete|STRUCTURAL_COMPONENT|
sd05.quantity.unit_juxtaposition.spaced.v1|UnitExpression|UnitExpression @unit|unit_product_candidate|quantities_units|unit_vocabulary||unit_expression||complete|STRUCTURAL_COMPONENT|
sd05.calculus.derivative_ratio.differentials.v1|CalculusPrimary|@differential @division @differential|derivative_operator_candidate|calculus|differential_terms||differential_term||complete|STRUCTURAL_ROOT|
sd05.operator.large.postfix.v1|LargeOperatorApplication|Postfix @upper_marker Expression|large_operator_candidate|calculus|large_operator_as_function|structural_prerequisite=sd06.sd07.operator_limits|large_operator_application||complete|STRUCTURAL_COMPONENT|
sd05.expression.adjacent.grouped.v1|AdjacentPrimary|@open_paren_adjacent Expression @close_paren|grouped_expression|grouping|standard||fence||complete|STRUCTURAL_COMPONENT|
sd05.function.application.adjacent.v1|Primary|@function_name @identifier_adjacent|function_application|functions|standard||function_application||complete|STRUCTURAL_ROOT|
sd05.primary.integral_operator.v1|Primary|@integral|large_operator_candidate|calculus|large_operator_as_function||||complete|STRUCTURAL_COMPONENT|
sd05.primary.large_operator.v1|Primary|@large_operator|large_operator_candidate|calculus|large_operator_as_function||||complete|STRUCTURAL_COMPONENT|
sd05.expression.multiplicative.division.single_letter_product.v1|Multiplicative|Power @division Power @identifier_adjacent_split|binary_expression|algebra|single_letter_product_after_division||nary_expression||complete|STRUCTURAL_ROOT|
sd05.array.entry_tail.single.v1|ArrayEntryTail|Expression|array_entry_candidate|matrices_arrays|standard||component_list|array_entry_list|complete|STRUCTURAL_COMPONENT|
sd05.array.entry_tail.append.v1|ArrayEntryTail|ArrayEntryTail @comma Expression|array_entry_candidate|matrices_arrays|standard||component_list|array_entry_list|complete|STRUCTURAL_COMPONENT|
sd05.array.separated_entries.recursive.v1|ArrayCandidate|@open_paren Expression @comma ArrayEntryTail @close_paren|tuple_or_array_candidate|matrices_arrays|standard|structural_prerequisite=sd07.array_membership|array||complete|CONDITIONAL_ROOT|
sd05.array.separated_entries.bracket_recursive.v1|ArrayCandidate|@open_bracket Expression @comma ArrayEntryTail @close_bracket|tuple_or_array_candidate|matrices_arrays|standard|structural_prerequisite=sd07.array_membership|array||complete|CONDITIONAL_ROOT|
sd05.system.relation_tail.single.v1|SystemRelationTail|Relation|system_relation_candidate|systems|standard||component_list|system_relation_list|complete|STRUCTURAL_COMPONENT|
sd05.system.relation_tail.append.v1|SystemRelationTail|SystemRelationTail @comma Relation|system_relation_candidate|systems|standard||component_list|system_relation_list|complete|STRUCTURAL_COMPONENT|
sd05.system.comma_separated_relations.recursive.v1|SystemCandidate|@open_brace Relation @comma SystemRelationTail @close_brace|system_candidate|systems|standard|structural_prerequisite=sd07.system_membership|system||complete|CONDITIONAL_ROOT|
sd05.system.comma_separated_relations.unbraced_recursive.v1|SystemCandidate|Relation @comma SystemRelationTail|system_candidate|systems|standard|structural_prerequisite=sd07.system_membership|system||complete|CONDITIONAL_ROOT|
sd05.script_operand.unicode.v1|ScriptOperand|@script|script_operand_candidate|scripts|standard||||complete|STRUCTURAL_COMPONENT|
sd05.script_operand.superscript.v1|ScriptOperand|@upper_marker Postfix|script_operand_candidate|scripts|standard||||complete|STRUCTURAL_COMPONENT|
sd05.script_operand.subscript.v1|ScriptOperand|@lower_marker Postfix|script_operand_candidate|scripts|standard||||complete|STRUCTURAL_COMPONENT|
sd05.script_operand.superscript.braced.v1|ScriptOperand|@upper_marker @open_brace Expression @close_brace|script_operand_candidate|scripts|standard||||complete|STRUCTURAL_COMPONENT|
sd05.script_operand.subscript.braced.v1|ScriptOperand|@lower_marker @open_brace Expression @close_brace|script_operand_candidate|scripts|standard||||complete|STRUCTURAL_COMPONENT|
sd05.script_operand_list.single.v1|ScriptOperandList|ScriptOperand|script_operand_list_candidate|scripts|standard||component_list|script_operand_list or prescript_operand_list|complete|STRUCTURAL_COMPONENT|
sd05.script_operand_list.recursive.v1|ScriptOperandList|ScriptOperandList ScriptOperand|script_operand_list_candidate|scripts|standard||component_list|script_operand_list or prescript_operand_list|complete|STRUCTURAL_COMPONENT|
sd05.expression.script_attachment.postfix_list.v1|Postfix|Primary ScriptOperandList|scripted_expression_candidate|scripts|standard|structural_prerequisite=sd06.script_attachment; script_side=post|script_cluster||complete|CONDITIONAL_ROOT|
sd05.expression.script_attachment.prescript_list.v1|Postfix|ScriptOperandList Primary|scripted_expression_candidate|scripts|standard|structural_prerequisite=sd06.script_attachment; script_side=pre|script_cluster||complete|CONDITIONAL_ROOT|
sd05.expression.script_attachment.both_lists.v1|Postfix|ScriptOperandList Primary ScriptOperandList|scripted_expression_candidate|scripts|standard|structural_prerequisite=sd06.script_attachment; script_side=both|script_cluster||complete|CONDITIONAL_ROOT|
sd05.expression.script_attachment.unary_postfix_list.v1|Postfix|Unary ScriptOperandList|scripted_expression_candidate|scripts|standard|structural_prerequisite=sd06.script_attachment; script_side=post|script_cluster||complete|CONDITIONAL_ROOT|
sd05.expression.script_attachment.unary_prescript_list.v1|Postfix|ScriptOperandList Unary|scripted_expression_candidate|scripts|standard|structural_prerequisite=sd06.script_attachment; script_side=pre|script_cluster||complete|CONDITIONAL_ROOT|
sd05.expression.script_attachment.unary_both_lists.v1|Postfix|ScriptOperandList Unary ScriptOperandList|scripted_expression_candidate|scripts|standard|structural_prerequisite=sd06.script_attachment; script_side=both|script_cluster||complete|CONDITIONAL_ROOT|
sd05.prescript.anchor.empty_group.v1|PrescriptAnchor|@open_brace @close_brace|prescript_anchor_candidate|scripts|standard||||complete|STRUCTURAL_COMPONENT|
sd05.expression.script_attachment.prescript_anchor.v1|Postfix|PrescriptAnchor ScriptOperandList Primary|scripted_expression_candidate|scripts|standard|structural_prerequisite=sd06.script_attachment; script_side=pre|script_cluster||complete|CONDITIONAL_ROOT|
sd05.expression.script_attachment.prescript_anchor_both.v1|Postfix|PrescriptAnchor ScriptOperandList Primary ScriptOperandList|scripted_expression_candidate|scripts|standard|structural_prerequisite=sd06.script_attachment; script_side=both|script_cluster||complete|CONDITIONAL_ROOT|
"""


def _entry_from_row(row: str) -> GrammarManifestEntry:
    columns = row.split("|")
    if len(columns) != 12:
        raise ValueError("Manifest row must contain exactly 12 fields")
    (
        production_id,
        lhs,
        rhs,
        node_kind,
        family,
        profile_id,
        source_attributes,
        structure_kind,
        component_list_kind,
        completeness,
        admission_disposition,
        admission_condition,
    ) = columns
    return GrammarManifestEntry(
        production_id=production_id,
        lhs=lhs,
        rhs=tuple(rhs.split()),
        node_kind=node_kind,
        family=family,
        profile_id=profile_id,
        source_attributes=source_attributes or None,
        structure_kind=structure_kind or None,
        component_list_kind=component_list_kind or None,
        completeness=completeness,
        admission_disposition=admission_disposition,
        admission_condition=admission_condition or None,
    )


BASELINE_GRAMMAR_MANIFEST: tuple[GrammarManifestEntry, ...] = tuple(
    _entry_from_row(row) for row in _TARGET_ROWS.splitlines() if row
)
_PRIME_EXTENSION_ROWS = """
notation.prime.postfix.v1|Postfix|Postfix @prime|prime_qualified_candidate|prime_notation|standard||prime_qualified_expression||complete|STRUCTURAL_ROOT|
notation.expression.script_attachment.after_prime.v1|Postfix|Postfix ScriptOperandList|scripted_expression_candidate|scripts|standard|structural_prerequisite=sd06.script_attachment+notation.prime_postfix_base; script_side=post|script_cluster||complete|CONDITIONAL_ROOT|requires both prerequisites
notation.function.application.prime.v1|Primary|Postfix @open_paren ArgumentList @close_paren|function_application|functions|standard|structural_prerequisite=notation.prime_function_application|function_application||complete|CONDITIONAL_ROOT|requires notation.prime_function_application
"""
PRIME_EXTENSION_MANIFEST: tuple[GrammarManifestEntry, ...] = tuple(
    _entry_from_row(row) for row in _PRIME_EXTENSION_ROWS.splitlines() if row
)
TARGET_GRAMMAR_MANIFEST: tuple[GrammarManifestEntry, ...] = (
    *BASELINE_GRAMMAR_MANIFEST,
    *PRIME_EXTENSION_MANIFEST,
)
MANIFEST_BY_ID: Mapping[str, GrammarManifestEntry] = MappingProxyType(
    {entry.production_id: entry for entry in TARGET_GRAMMAR_MANIFEST}
)

_RUNTIME_FIELDS = (
    ("lhs", "lhs"),
    ("rhs", "rhs"),
    ("node_kind", "node_kind"),
    ("family", "family"),
    ("profile_id", "profile_id"),
    ("attributes", "runtime_attributes"),
)
_SEMANTIC_FIELDS = (
    "structure_kind",
    "component_list_kind",
    "completeness",
    "admission_disposition",
    "admission_condition",
)


def validate_manifest(
    declarations: Iterable[GrammarDeclaration],
    manifest: Iterable[GrammarManifestEntry] = TARGET_GRAMMAR_MANIFEST,
) -> ManifestValidationResult:
    """Compare runtime declarations with target rows and report all differences.

    Semantic fields are compared when a runtime declaration exposes them; the
    current GrammarProduction contract does not carry those manifest mappings.
    """
    expected_entries = tuple(manifest)
    runtime_entries = tuple(declarations)
    expected_counts = Counter(entry.production_id for entry in expected_entries)
    runtime_counts = Counter(entry.production_id for entry in runtime_entries)
    expected_by_id = {entry.production_id: entry for entry in expected_entries}
    runtime_by_id = {entry.production_id: entry for entry in runtime_entries}

    mismatches: list[ManifestFieldMismatch] = []
    for production_id in sorted(expected_by_id.keys() & runtime_by_id.keys()):
        expected = expected_by_id[production_id]
        actual = runtime_by_id[production_id]
        for runtime_field, manifest_field in _RUNTIME_FIELDS:
            expected_value = getattr(expected, manifest_field)
            actual_value = getattr(actual, runtime_field)
            if actual_value != expected_value:
                mismatches.append(
                    ManifestFieldMismatch(
                        production_id, runtime_field, expected_value, actual_value
                    )
                )
        for field in _SEMANTIC_FIELDS:
            if hasattr(actual, field):
                expected_value = getattr(expected, field)
                actual_value = getattr(actual, field)
                if actual_value != expected_value:
                    mismatches.append(
                        ManifestFieldMismatch(production_id, field, expected_value, actual_value)
                    )

    return ManifestValidationResult(
        duplicate_manifest_ids=tuple(
            sorted(production_id for production_id, count in expected_counts.items() if count > 1)
        ),
        duplicate_runtime_ids=tuple(
            sorted(production_id for production_id, count in runtime_counts.items() if count > 1)
        ),
        missing_ids=tuple(sorted(expected_counts.keys() - runtime_counts.keys())),
        extra_ids=tuple(sorted(runtime_counts.keys() - expected_counts.keys())),
        field_mismatches=tuple(mismatches),
    )
