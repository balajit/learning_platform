"""Bounded Earley chart parser and shared packed parse forest primitives.

This module is grammar-agnostic. SD-05 productions are supplied as a CFG and
lexical interpretations are supplied as token-lattice edges. It does not infer
mathematical meaning or manufacture source/geometry evidence.
"""
from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Iterable
from dataclasses import dataclass, field


@dataclass(frozen=True)
class GrammarProduction:
    """One context-free production; terminals are written as @kind."""

    production_id: str
    lhs: str
    rhs: tuple[str, ...]
    node_kind: str | None = None
    family: str | None = None
    profile_id: str = "standard"
    attributes: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        if not self.production_id or not self.lhs:
            raise ValueError("production ID and left-hand side are required")
        if not self.rhs:
            raise ValueError("epsilon productions are not supported by this bounded engine")
        if any(not symbol for symbol in self.rhs):
            raise ValueError("grammar symbols must be non-empty")


SD05_GRAMMAR_PRODUCTIONS: tuple[GrammarProduction, ...] = (
    GrammarProduction("sd05.content.relation.v1", "Content", ("Relation",), "relation", "relation"),
    GrammarProduction("sd05.content.expression.v1", "Content", ("Expression",), "expression", "algebra"),
    GrammarProduction("sd05.content.differential_term.v1", "Content", ("DifferentialTerm",), "differential_term_candidate", "calculus", "differential_terms"),
    GrammarProduction("sd05.calculus.integral_application.content.v1", "Content", ("CalculusExpression",), "integral_application_candidate", "calculus", "differential_terms"),
    GrammarProduction("sd05.content.chemical_reaction.v1", "Content", ("ChemicalReaction",), "chemical_reaction_candidate", "chemical_reaction"),
    GrammarProduction("sd05.content.set_builder.v1", "Content", ("SetBuilder",), "set_builder_candidate", "sets_logic"),
    GrammarProduction("sd05.content.vector.v1", "Content", ("VectorExpression",), "vector_calculus_application", "vector_calculus"),
    GrammarProduction("sd05.content.array.v1", "Content", ("ArrayCandidate",), "array_candidate", "matrices_arrays"),
    GrammarProduction("sd05.content.system.v1", "Content", ("SystemCandidate",), "system_candidate", "systems"),
    GrammarProduction("sd05.content.sequence.v1", "Content", ("SequenceCandidate",), "sequence_candidate", "sequences"),
    GrammarProduction("sd05.expression.additive.v1", "Expression", ("Additive",), "expression", "algebra"),
    GrammarProduction("sd05.expression.quantity.v1", "Expression", ("Quantity",), "quantity_candidate", "quantities_units", "unit_vocabulary"),
    GrammarProduction("sd05.expression.chemical.v1", "Expression", ("ChemicalFormula",), "chemical_formula_candidate", "chemical_formula", "chemical_symbols"),
    GrammarProduction("sd05.expression.set.v1", "Expression", ("SetExpression",), "set_expression_candidate", "sets_logic"),
    GrammarProduction("sd05.expression.vector.v1", "Expression", ("VectorExpression",), "vector_calculus_application", "vector_calculus"),
    GrammarProduction("sd05.expression.array.v1", "Expression", ("ArrayCandidate",), "array_candidate", "matrices_arrays"),
    GrammarProduction("sd05.expression.radical_expression.v1", "Expression", ("Radical",), "radical_candidate", "radicals"),
    GrammarProduction("sd05.expression.function_composition.v1", "Expression", ("FunctionComposition",), "function_composition_candidate", "functions"),
    GrammarProduction("sd05.relation.binary.v1", "Relation", ("Expression", "@relation", "Expression"), "binary_expression", "relation"),
    GrammarProduction("sd05.relation.chain.left.v1", "Relation", ("Relation", "@relation", "Expression"), "relation_chain_candidate", "relation"),
    GrammarProduction("sd05.relation.chain.right.v1", "Relation", ("Expression", "@relation", "Relation"), "relation_chain_candidate", "relation", "relation_right_associative"),
    GrammarProduction("sd05.expression.additive.binary.v1", "Additive", ("Additive", "@additive", "Multiplicative"), "binary_expression", "algebra"),
    GrammarProduction("sd05.expression.additive.binary.right.v1", "Additive", ("Multiplicative", "@additive", "Additive"), "binary_expression", "algebra", "additive_right_associative"),
    GrammarProduction("sd05.expression.additive.term.v1", "Additive", ("Multiplicative",), "expression", "algebra"),
    GrammarProduction("sd05.expression.multiplicative.v1", "Multiplicative", ("Multiplicative", "@multiplicative", "Power"), "binary_expression", "algebra"),
    GrammarProduction("sd05.expression.multiplicative.division.right.v1", "Multiplicative", ("Power", "@division", "Multiplicative"), "binary_expression", "algebra", "division_right_associative"),
    GrammarProduction("sd05.expression.juxtaposition.standard.v1", "Multiplicative", ("Multiplicative", "AdjacentPrimary"), "implicit_product", "algebra"),
    GrammarProduction("sd05.expression.juxtaposition.v1", "Multiplicative", ("Multiplicative", "AdjacentPrimary"), "implicit_product", "algebra", "implicit_product_tighter_than_division"),
    GrammarProduction("sd05.expression.multiplicative.power.v1", "Multiplicative", ("Power",), "expression", "algebra"),
    GrammarProduction("sd05.expression.power.v1", "Power", ("Postfix", "@power", "Power"), "binary_expression", "algebra"),
    GrammarProduction("sd05.expression.power.unary.v1", "Power", ("Unary",), "expression", "algebra"),
    GrammarProduction("sd05.expression.power.unary_tighter.v1", "Power", ("TightUnary", "@power", "Power"), "binary_expression", "algebra", "unary_tighter_than_power"),
    GrammarProduction("sd05.expression.unary.v1", "Unary", ("@prefix", "Power"), "unary_expression", "algebra", attributes=(("production_aliases", "sd05.expression.unary.power_precedence.v1"),)),
    GrammarProduction("sd05.expression.unary.postfix.v1", "Unary", ("Postfix",), "expression", "algebra"),
    GrammarProduction("sd05.expression.unary.tight_prefix.v1", "TightUnary", ("@prefix", "Postfix"), "unary_expression", "algebra", "unary_tighter_than_power"),
    GrammarProduction("sd05.expression.postfix.primary.v1", "Postfix", ("Primary",), "expression", "algebra"),
    GrammarProduction("sd05.primary.number.v1", "Primary", ("@number",), "number", "arithmetic"),
    GrammarProduction("sd05.lexical.identifier_alternative.v1", "Primary", ("@identifier",), "identifier", "algebra"),
    GrammarProduction("sd05.primary.unit.v1", "Primary", ("@unit",), "unit", "quantities_units"),
    GrammarProduction("sd05.function.application.v1", "Primary", ("@function_name", "@open_paren", "ArgumentList", "@close_paren"), "function_application", "functions"),
    GrammarProduction("sd05.function.application.ambiguous.v1", "Primary", ("@identifier", "@open_paren", "ArgumentList", "@close_paren"), "function_application", "functions", "identifier_parenthesis_as_function"),
    GrammarProduction("sd05.expression.grouped.v1", "Primary", ("@open_paren", "Expression", "@close_paren"), "grouped_expression", "grouping"),
    GrammarProduction("sd05.expression.grouped.bracket.v1", "Primary", ("@open_bracket", "Expression", "@close_bracket"), "grouped_expression", "grouping"),
    GrammarProduction("sd05.expression.primary.quantity.v1", "Primary", ("Quantity",), "quantity_candidate", "quantities_units", "unit_vocabulary"),
    GrammarProduction("sd05.expression.primary.chemistry.v1", "Primary", ("ChemicalFormula",), "chemical_formula_candidate", "chemical_formula", "chemical_symbols"),
    GrammarProduction("sd05.expression.primary.calculus.v1", "Primary", ("CalculusPrimary",), "calculus_candidate", "calculus"),
    GrammarProduction("sd05.expression.primary.vector.v1", "Primary", ("VectorExpression",), "vector_calculus_application", "vector_calculus"),
    GrammarProduction("sd05.expression.primary.set.v1", "Primary", ("SetExpression",), "set_expression_candidate", "sets_logic"),
    GrammarProduction("sd05.expression.primary.array.v1", "Primary", ("ArrayCandidate",), "array_candidate", "matrices_arrays"),
    GrammarProduction("sd05.expression.primary.radical.v1", "Primary", ("Radical",), "radical_candidate", "radicals"),
    GrammarProduction("sd05.expression.primary.composition.v1", "Primary", ("FunctionComposition",), "function_composition_candidate", "functions"),
    GrammarProduction("sd05.expression.adjacent.identifier.v1", "AdjacentPrimary", ("@identifier_adjacent",), "identifier", "algebra"),
    GrammarProduction("sd05.expression.adjacent.number.v1", "AdjacentPrimary", ("@number_adjacent",), "number", "arithmetic"),
    GrammarProduction("sd05.expression.adjacent.unit.v1", "AdjacentPrimary", ("@unit_adjacent",), "unit", "quantities_units"),
    GrammarProduction("sd05.expression.adjacent.element.v1", "AdjacentPrimary", ("@chemical_element_adjacent",), "chemical_element_candidate", "chemical_formula"),
    GrammarProduction("sd05.function.application.adjacent_factor.v1", "AdjacentPrimary", ("@function_name", "@identifier_adjacent"), "function_application", "functions"),
    GrammarProduction("sd05.quantity.numeric_unit.v1", "Quantity", ("@number", "@unit"), "quantity_candidate", "quantities_units", "unit_vocabulary"),
    GrammarProduction("sd05.quantity.numeric_unit_expression.v1", "Quantity", ("@number", "UnitExpression"), "quantity_candidate", "quantities_units", "unit_vocabulary"),
    GrammarProduction("sd05.quantity.measured_value_uncertainty.v1", "Quantity", ("@number", "@plusminus", "@number", "UnitExpression"), "measured_value_uncertainty_candidate", "quantities_units", "unit_vocabulary"),
    GrammarProduction("sd05.quantity.unit_atom.v1", "UnitExpression", ("@unit",), "unit", "quantities_units", "unit_vocabulary"),
    GrammarProduction("sd05.quantity.unit_product.v1", "UnitExpression", ("UnitExpression", "@multiplicative", "@unit"), "unit_product_candidate", "quantities_units", "unit_vocabulary"),
    GrammarProduction("sd05.quantity.unit_power.v1", "UnitExpression", ("UnitExpression", "@power", "@number"), "unit_power_candidate", "quantities_units", "unit_vocabulary"),
    GrammarProduction("sd05.chemistry.element.v1", "ChemicalFormula", ("@chemical_element_adjacent",), "chemical_element_candidate", "chemical_formula", "chemical_symbols"),
    GrammarProduction("sd05.chemistry.element_sequence.v1", "ChemicalFormula", ("@chemical_sequence",), "chemical_formula_candidate", "chemical_formula", "chemical_symbols"),
    GrammarProduction("sd05.chemistry.formula.group.v1", "ChemicalFormula", ("FormulaGroup",), "chemical_formula_group_candidate", "chemical_formula", "chemical_symbols"),
    GrammarProduction("sd05.chemistry.formula_group.composition.v1", "ChemicalFormula", ("ChemicalFormula", "FormulaGroup"), "chemical_formula_composition_candidate", "chemical_formula", "chemical_symbols"),
    GrammarProduction("sd05.chemistry.formula_group.parenthesis.v1", "FormulaGroup", ("@open_paren", "ChemicalFormula", "@close_paren"), "chemical_formula_group_candidate", "chemical_formula", "chemical_symbols"),
    GrammarProduction("sd05.chemistry.formula_group.bracket.v1", "FormulaGroup", ("@open_bracket", "ChemicalFormula", "@close_bracket"), "chemical_formula_group_candidate", "chemical_formula", "chemical_symbols"),
    GrammarProduction("sd05.chemistry.formula_group.multiplier.v1", "FormulaGroup", ("FormulaGroup", "@number"), "chemical_group_multiplier_candidate", "chemical_formula", "chemical_symbols", (("structural_prerequisite", "sd06.chemical_group_multiplier_attachment"),)),
    GrammarProduction("sd05.chemistry.formula_composition.v1", "ChemicalFormula", ("ChemicalFormula", "@chemical_element_adjacent"), "chemical_formula_composition_candidate", "chemical_formula", "chemical_symbols"),
    GrammarProduction("sd05.chemistry.atom_count_subscript.v1", "ChemicalFormula", ("ChemicalFormula", "ScriptOperand"), "chemical_atom_count_candidate", "chemical_formula", "chemical_symbols", (("structural_prerequisite", "sd06.script_attachment+sd06.chemical_atom_count_attachment"),)),
    GrammarProduction("sd05.chemistry.reaction_side.species.v1", "ReactionSide", ("ChemicalFormula",), "chemical_reaction_side_candidate", "chemical_reaction"),
    GrammarProduction("sd05.chemistry.reaction_side.composition.v1", "ReactionSide", ("ReactionSide", "@participant_separator", "ChemicalFormula"), "chemical_reaction_side_candidate", "chemical_reaction"),
    GrammarProduction("sd05.chemistry.reaction_arrow.v1", "ChemicalReaction", ("ReactionSide", "@reaction_arrow", "ReactionSide"), "chemical_reaction_candidate", "chemical_reaction", "chemical_symbols"),
    GrammarProduction("sd05.sets_logic.binary.v1", "SetExpression", ("Expression", "@set_operator", "Expression"), "set_expression_candidate", "sets_logic"),
    GrammarProduction("sd05.sets_logic.set_builder.v1", "SetBuilder", ("@open_brace", "Relation", "@bar", "Expression", "@close_brace"), "set_builder_candidate", "sets_logic"),
    GrammarProduction("sd05.calculus.integral_application.v1", "CalculusExpression", ("IntegralOperator", "IntegralBounds", "IntegralBody", "DifferentialAttachment"), "integral_application_candidate", "calculus", "differential_terms"),
    GrammarProduction("sd05.calculus.integral_operator.v1", "IntegralOperator", ("@integral",), "integral_operator_candidate", "calculus", "differential_terms"),
    GrammarProduction("sd05.calculus.integral_bounds.v1", "IntegralBounds", ("@lower_marker", "Expression", "@upper_marker", "Expression"), "integral_bounds_candidate", "calculus", "differential_terms", (("structural_prerequisite", "sd06.sd07.operator_limits"),)),
    GrammarProduction("sd05.calculus.integral_body.v1", "IntegralBody", ("Expression",), "integral_body_candidate", "calculus", "differential_terms"),
    GrammarProduction("sd05.calculus.differential_attachment.v1", "DifferentialAttachment", ("DifferentialAtom",), "differential_attachment_candidate", "calculus", "differential_terms"),
    GrammarProduction("sd05.calculus.integral_application.indefinite.v1", "CalculusExpression", ("IntegralOperator", "IntegralBody", "DifferentialAttachment"), "integral_application_candidate", "calculus", "differential_terms"),
    GrammarProduction("sd05.calculus.integral_application.open.v1", "CalculusExpression", ("IntegralOperator", "IntegralBody", "DifferentialAttachment"), "integral_application_candidate", "calculus", "large_operator_as_function"),
    GrammarProduction("sd05.operator.incomplete_body.v1", "CalculusExpression", ("@integral", "@lower_marker", "Expression", "@upper_marker", "Expression"), "integral_application_candidate", "calculus", "large_operator_as_function"),
    GrammarProduction("sd05.calculus.derivative_ratio.v1", "CalculusPrimary", ("@identifier", "@division", "@differential"), "derivative_operator_candidate", "calculus", "differential_terms", attributes=(("production_aliases", "sd05.calculus.derivative_ratio.identifier.v1,sd05.calculus.derivative_ratio.identifier.v2"),)),
    GrammarProduction("sd05.vector_calculus.operator_application.v1", "VectorExpression", ("@nabla", "@vector_operator", "Expression"), "vector_calculus_application", "vector_calculus"),
    GrammarProduction("sd05.array.separated_entries.v1", "ArrayCandidate", ("@open_paren", "Expression", "@comma", "Expression", "@close_paren"), "tuple_or_array_candidate", "matrices_arrays", "standard", (("structural_prerequisite", "sd07.array_membership"), ("production_aliases", "sd05.array.separated_entries.evidence.contract.v1"))),
    GrammarProduction("sd05.array.separated_entries.bracket.v1", "ArrayCandidate", ("@open_bracket", "Expression", "@comma", "Expression", "@close_bracket"), "tuple_or_array_candidate", "matrices_arrays", "standard", (("structural_prerequisite", "sd07.array_membership"), ("production_aliases", "sd05.array.separated_entries.bracket.evidence.contract.v1"))),
    GrammarProduction("sd05.system.comma_separated_relations.v1", "SystemCandidate", ("@open_brace", "Relation", "@comma", "Relation", "@close_brace"), "system_candidate", "systems", "standard", (("structural_prerequisite", "sd07.system_membership"),)),
    GrammarProduction("sd05.function.composition.v1", "FunctionComposition", ("Expression", "@composition", "Expression"), "function_composition_candidate", "functions"),
    GrammarProduction("sd05.sequence.ellipsis.v1", "SequenceCandidate", ("Expression", "@ellipsis", "Expression"), "sequence_candidate", "sequences"),
    GrammarProduction("sd05.expression.radical.v1", "Radical", ("@radical", "Expression"), "radical_candidate", "radicals", "standard", (("structural_prerequisite", "sd07.radical_scope"),)),
    GrammarProduction("sd05.expression.indexed_radical.v1", "Radical", ("ScriptOperand", "@radical", "Expression"), "indexed_radical_candidate", "radicals", "standard", (("structural_prerequisite", "sd06.script_attachment+sd07.radical_scope"), ("production_aliases", "sd05.expression.indexed_radical.evidence.v1"))),
    GrammarProduction("sd05.function.power_application.v1", "Primary", ("@identifier", "@power", "@number", "@open_paren", "Expression", "@close_paren"), "function_power_application_candidate", "functions", "function_power_parenthesis"),
    GrammarProduction("sd05.content.physics_style_pattern.v1", "Content", ("PhysicsPattern",), "physics_style_pattern_candidate", "physics_style_pattern", "physics_style_patterns"),
    GrammarProduction("sd05.physics_style.quantity_relation.v1", "PhysicsPattern", ("Relation",), "physics_quantity_relation_candidate", "physics_style_pattern", "quantity_bearing_relation"),
    GrammarProduction("sd05.physics_style.F_ma.v1", "PhysicsPattern", ("@physics_force_symbol", "@equality", "@physics_ma_identifier"), "physics_fma_template_candidate", "physics_style_pattern", "physics_template_F_ma", (("structural_prerequisite", "m2.phy01.pattern_adjudication"),)),
    GrammarProduction("sd05.physics_style.v_squared_relation.v1", "PhysicsPattern", ("@physics_velocity", "@script", "@equality", "@physics_initial_velocity", "@script", "@additive", "@number", "@physics_as_identifier"), "physics_v_squared_template_candidate", "physics_style_pattern", "physics_template_v2_u2_2as", (("structural_prerequisite", "m2.phy01.pattern_adjudication"),)),

    GrammarProduction("sd05.content.equation.v1", "Content", ("Equation",), "equation_candidate", "relation"),
    GrammarProduction("sd05.content.definition.v1", "Content", ("Definition",), "definition_candidate", "relation"),
    GrammarProduction("sd05.content.constraint.v1", "Content", ("Constraint",), "constraint_candidate", "relation"),
    GrammarProduction("sd05.content.large_operator.v1", "Content", ("LargeOperatorApplication",), "large_operator_candidate", "calculus"),
    GrammarProduction("sd05.content.nary.v1", "Content", ("NaryExpression",), "nary_expression_candidate", "sequences"),
    GrammarProduction("sd05.expression.large_operator.v1", "Expression", ("LargeOperatorApplication",), "large_operator_candidate", "calculus"),
    GrammarProduction("sd05.expression.nary.v1", "Expression", ("NaryExpression",), "nary_expression_candidate", "sequences"),
    GrammarProduction("sd05.equation.equality.v1", "Equation", ("Expression", "@equality", "Expression"), "binary_expression", "relation"),
    GrammarProduction("sd05.definition.assignment.v1", "Definition", ("Expression", "@definition", "Expression"), "definition_candidate", "relation"),
    GrammarProduction("sd05.constraint.relation.v1", "Constraint", ("Expression", "@constraint_relation", "Expression"), "constraint_candidate", "relation"),
    GrammarProduction("sd05.sets_logic.relation.v1", "SetRelation", ("Expression", "@set_relation", "Expression"), "set_relation_candidate", "sets_logic"),
    GrammarProduction("sd05.content.set_relation.v1", "Content", ("SetRelation",), "set_relation_candidate", "sets_logic"),
    GrammarProduction("sd05.sets_logic.quantifier.v1", "QuantifiedExpression", ("@quantifier", "Expression", "@relation", "Expression"), "quantifier_candidate", "sets_logic", attributes=(("production_aliases", "sd05.sets_logic.quantifier.application.v1"),)),
    GrammarProduction("sd05.content.quantifier.v1", "Content", ("QuantifiedExpression",), "quantifier_candidate", "sets_logic"),
    GrammarProduction("sd05.geometry.angle_prefix.v1", "Primary", ("@angle_prefix", "Expression"), "angle_prefix_candidate", "geometry"),
    GrammarProduction("sd05.expression.nary.sequence.v1", "NaryExpression", ("@number", "@comma", "@number", "@comma", "@number"), "nary_expression_candidate", "sequences", "standard", (("structural_prerequisite", "sd07.sequence_structure"),)),
    GrammarProduction("sd05.expression.nary.pair.v1", "NaryExpression", ("@number", "@comma", "@number"), "nary_expression_candidate", "sequences", "standard", (("structural_prerequisite", "sd07.sequence_structure"),)),
    GrammarProduction("sd05.system.comma_separated_relations.unbraced.v1", "SystemCandidate", ("Relation", "@comma", "Relation"), "system_candidate", "systems", "standard", (("structural_prerequisite", "sd07.system_membership"), ("production_aliases", "sd05.system.comma_separated_relations.unbraced.evidence.contract.v1"))),
    GrammarProduction("sd05.operator.large.v1", "LargeOperatorApplication", ("@integral", "@lower_marker", "Expression", "@upper_marker", "Expression"), "large_operator_candidate", "calculus", "large_operator_as_function", (("structural_prerequisite", "sd06.sd07.operator_limits"),)),
    GrammarProduction("sd05.operator.application.v1", "LargeOperatorApplication", ("@large_operator", "@lower_marker", "@open_brace", "Relation", "@close_brace", "@upper_marker", "Expression", "Expression"), "large_operator_application_candidate", "calculus", "large_operator_as_function", (("structural_prerequisite", "sd06.sd07.operator_limits"),)),
    GrammarProduction("sd05.operator.application.simple.v1", "LargeOperatorApplication", ("@large_operator", "Expression"), "large_operator_application_candidate", "calculus", "large_operator_as_function"),
    GrammarProduction("sd05.quantity.unit_operation.v1", "UnitExpression", ("UnitExpression", "@division", "UnitExpression"), "unit_quotient_candidate", "quantities_units", "unit_vocabulary"),
    GrammarProduction("sd05.chemistry.charge_candidate.v1", "ChemicalFormula", ("ChemicalFormula", "@charge_script"), "chemical_charge_candidate", "chemical_formula", "chemical_symbols", (("structural_prerequisite", "sd06.chemical_charge_attachment"),)),
    GrammarProduction("sd05.chemistry.isotope_prefix.v1", "ChemicalFormula", ("@isotope_prefix", "ChemicalFormula"), "chemical_isotope_candidate", "chemical_formula", "chemical_symbols", (("structural_prerequisite", "sd06.chemical_isotope_attachment"),)),
    GrammarProduction("sd05.chemistry.phase_marker.v1", "ChemicalFormula", ("ChemicalFormula", "@open_paren", "@phase_marker", "@close_paren"), "chemical_phase_candidate", "chemical_formula", "chemical_symbols", attributes=(("production_aliases", "sd05.chemistry.reaction_side.phase.v1"),)),
    GrammarProduction("sd05.chemistry.stoichiometric_coefficient.v1", "ChemicalFormula", ("@stoichiometric_coefficient", "ChemicalFormula"), "stoichiometric_coefficient_candidate", "chemical_formula", "chemical_symbols", attributes=(("production_aliases", "sd05.chemistry.reaction_side.coefficient.v1"),)),
    GrammarProduction("sd05.chemistry.formula_composition.unpositioned.v1", "ChemicalFormula", ("ChemicalFormula", "@number", "ChemicalFormula"), "chemical_formula_composition_candidate", "chemical_formula", "chemical_symbols", (("structural_prerequisite", "sd06.chemical_atom_count_attachment"),)),
    GrammarProduction("sd05.chemistry.formula_composition.unpositioned_suffix.v1", "ChemicalFormula", ("ChemicalFormula", "@number"), "chemical_formula_composition_candidate", "chemical_formula", "chemical_symbols", (("structural_prerequisite", "sd06.chemical_atom_count_attachment"),)),
    GrammarProduction("sd05.calculus.differential_atom.v1", "DifferentialAtom", ("@differential",), "differential_term_candidate", "calculus_differential", "differential_terms"),
    GrammarProduction("sd05.calculus.differential_term.v1", "DifferentialTerm", ("Expression", "DifferentialAtom"), "differential_term_candidate", "calculus", "differential_terms"),
    GrammarProduction("sd05.calculus.derivative_ratio.expanded.v1", "CalculusPrimary", ("@identifier", "@division", "@identifier", "@identifier"), "derivative_operator_candidate", "calculus", "differential_terms", (("production_aliases", "sd05.calculus.derivative_ratio.expanded.v3"),)),
    GrammarProduction("sd05.expression.function_power.script.v1", "Primary", ("@function_name", "@script", "@identifier_adjacent"), "function_power_application_candidate", "functions", "function_power_parenthesis"),
    GrammarProduction("sd05.expression.function_power.spaced.v1", "Primary", ("@function_name", "@script", "Primary"), "function_power_application_candidate", "functions", "function_power_parenthesis"),
    GrammarProduction("sd05.function.large_operator.application.v1", "LargeOperatorApplication", ("@large_operator", "@open_paren", "ArgumentList", "@close_paren"), "large_operator_candidate", "functions", "large_operator_as_function"),
    GrammarProduction("sd05.function.argument_list.single.v1", "ArgumentList", ("Expression",), "argument_list_candidate", "functions"),
    GrammarProduction("sd05.function.argument_list.pair.v1", "ArgumentList", ("Expression", "@comma", "Expression"), "argument_list_candidate", "functions"),
    GrammarProduction("sd05.function.argument_list.nary.v1", "ArgumentList", ("ArgumentList", "@comma", "Expression"), "argument_list_candidate", "functions"),
    GrammarProduction("sd05.chemistry.reaction_side.species_coefficient.v1", "ReactionSide", ("@stoichiometric_coefficient", "ChemicalFormula"), "chemical_reaction_side_candidate", "chemical_reaction", "chemical_symbols"),
    # Explicitly retain script/function, unit juxtaposition and sequence shapes.
    GrammarProduction("sd05.expression.function_power.script_argument.v1", "Primary", ("@function_name", "@script", "Expression"), "function_power_application_candidate", "functions", "function_power_parenthesis"),
    GrammarProduction("sd05.sequence.parenthesized_ellipsis.v1", "SequenceCandidate", ("@open_paren", "Expression", "@comma", "Expression", "@comma", "@ellipsis", "@close_paren"), "sequence_candidate", "sequences", "standard", (("structural_prerequisite", "sd07.sequence_structure"),)),
    GrammarProduction("sd05.quantity.unit_juxtaposition.v1", "UnitExpression", ("UnitExpression", "@unit_adjacent"), "unit_product_candidate", "quantities_units", "unit_vocabulary"),
    GrammarProduction("sd05.quantity.unit_juxtaposition.spaced.v1", "UnitExpression", ("UnitExpression", "@unit"), "unit_product_candidate", "quantities_units", "unit_vocabulary"),
    GrammarProduction("sd05.calculus.derivative_ratio.differentials.v1", "CalculusPrimary", ("@differential", "@division", "@differential"), "derivative_operator_candidate", "calculus", "differential_terms"),
    GrammarProduction("sd05.operator.large.postfix.v1", "LargeOperatorApplication", ("Postfix", "@upper_marker", "Expression"), "large_operator_candidate", "calculus", "large_operator_as_function", (("structural_prerequisite", "sd06.sd07.operator_limits"),)),
    GrammarProduction("sd05.expression.adjacent.grouped.v1", "AdjacentPrimary", ("@open_paren_adjacent", "Expression", "@close_paren"), "grouped_expression", "grouping"),
    GrammarProduction("sd05.function.application.adjacent.v1", "Primary", ("@function_name", "@identifier_adjacent"), "function_application", "functions"),
    GrammarProduction("sd05.primary.integral_operator.v1", "Primary", ("@integral",), "large_operator_candidate", "calculus", "large_operator_as_function"),
    GrammarProduction("sd05.primary.large_operator.v1", "Primary", ("@large_operator",), "large_operator_candidate", "calculus", "large_operator_as_function"),
    GrammarProduction("sd05.expression.multiplicative.division.single_letter_product.v1", "Multiplicative", ("Power", "@division", "Power", "@identifier_adjacent_split"), "binary_expression", "algebra", "single_letter_product_after_division"),
    GrammarProduction("sd05.array.entry_tail.single.v1", "ArrayEntryTail", ("Expression",), "array_entry_candidate", "matrices_arrays"),
    GrammarProduction("sd05.array.entry_tail.append.v1", "ArrayEntryTail", ("ArrayEntryTail", "@comma", "Expression"), "array_entry_candidate", "matrices_arrays"),
    GrammarProduction("sd05.array.separated_entries.recursive.v1", "ArrayCandidate", ("@open_paren", "Expression", "@comma", "ArrayEntryTail", "@close_paren"), "tuple_or_array_candidate", "matrices_arrays", "standard", (("structural_prerequisite", "sd07.array_membership"),)),
    GrammarProduction("sd05.array.separated_entries.bracket_recursive.v1", "ArrayCandidate", ("@open_bracket", "Expression", "@comma", "ArrayEntryTail", "@close_bracket"), "tuple_or_array_candidate", "matrices_arrays", "standard", (("structural_prerequisite", "sd07.array_membership"),)),
    GrammarProduction("sd05.system.relation_tail.single.v1", "SystemRelationTail", ("Relation",), "system_relation_candidate", "systems"),
    GrammarProduction("sd05.system.relation_tail.append.v1", "SystemRelationTail", ("SystemRelationTail", "@comma", "Relation"), "system_relation_candidate", "systems"),
    GrammarProduction("sd05.system.comma_separated_relations.recursive.v1", "SystemCandidate", ("@open_brace", "Relation", "@comma", "SystemRelationTail", "@close_brace"), "system_candidate", "systems", "standard", (("structural_prerequisite", "sd07.system_membership"),)),
    GrammarProduction("sd05.system.comma_separated_relations.unbraced_recursive.v1", "SystemCandidate", ("Relation", "@comma", "SystemRelationTail"), "system_candidate", "systems", "standard", (("structural_prerequisite", "sd07.system_membership"),)),
    GrammarProduction("sd05.script_operand.unicode.v1", "ScriptOperand", ("@script",), "script_operand_candidate", "scripts"),
    GrammarProduction("sd05.script_operand.superscript.v1", "ScriptOperand", ("@upper_marker", "Postfix"), "script_operand_candidate", "scripts"),
    GrammarProduction("sd05.script_operand.subscript.v1", "ScriptOperand", ("@lower_marker", "Postfix"), "script_operand_candidate", "scripts"),
    GrammarProduction("sd05.script_operand.superscript.braced.v1", "ScriptOperand", ("@upper_marker", "@open_brace", "Expression", "@close_brace"), "script_operand_candidate", "scripts"),
    GrammarProduction("sd05.script_operand.subscript.braced.v1", "ScriptOperand", ("@lower_marker", "@open_brace", "Expression", "@close_brace"), "script_operand_candidate", "scripts"),
    GrammarProduction("sd05.script_operand_list.single.v1", "ScriptOperandList", ("ScriptOperand",), "script_operand_list_candidate", "scripts"),
    GrammarProduction("sd05.script_operand_list.recursive.v1", "ScriptOperandList", ("ScriptOperandList", "ScriptOperand"), "script_operand_list_candidate", "scripts"),
    GrammarProduction("sd05.expression.script_attachment.postfix_list.v1", "Postfix", ("Primary", "ScriptOperandList"), "scripted_expression_candidate", "scripts", "standard", (("structural_prerequisite", "sd06.script_attachment"), ("script_side", "post"))),
    GrammarProduction("sd05.expression.script_attachment.prescript_list.v1", "Postfix", ("ScriptOperandList", "Primary"), "scripted_expression_candidate", "scripts", "standard", (("structural_prerequisite", "sd06.script_attachment"), ("script_side", "pre"))),
    GrammarProduction("sd05.expression.script_attachment.both_lists.v1", "Postfix", ("ScriptOperandList", "Primary", "ScriptOperandList"), "scripted_expression_candidate", "scripts", "standard", (("structural_prerequisite", "sd06.script_attachment"), ("script_side", "both"))),
    GrammarProduction("sd05.expression.script_attachment.unary_postfix_list.v1", "Postfix", ("Unary", "ScriptOperandList"), "scripted_expression_candidate", "scripts", "standard", (("structural_prerequisite", "sd06.script_attachment"), ("script_side", "post"))),
    GrammarProduction("sd05.expression.script_attachment.unary_prescript_list.v1", "Postfix", ("ScriptOperandList", "Unary"), "scripted_expression_candidate", "scripts", "standard", (("structural_prerequisite", "sd06.script_attachment"), ("script_side", "pre"))),
    GrammarProduction("sd05.expression.script_attachment.unary_both_lists.v1", "Postfix", ("ScriptOperandList", "Unary", "ScriptOperandList"), "scripted_expression_candidate", "scripts", "standard", (("structural_prerequisite", "sd06.script_attachment"), ("script_side", "both"))),
    GrammarProduction("sd05.prescript.anchor.empty_group.v1", "PrescriptAnchor", ("@open_brace", "@close_brace"), "prescript_anchor_candidate", "scripts"),
    GrammarProduction("sd05.expression.script_attachment.prescript_anchor.v1", "Postfix", ("PrescriptAnchor", "ScriptOperandList", "Primary"), "scripted_expression_candidate", "scripts", "standard", (("structural_prerequisite", "sd06.script_attachment"), ("script_side", "pre"))),
    GrammarProduction("sd05.expression.script_attachment.prescript_anchor_both.v1", "Postfix", ("PrescriptAnchor", "ScriptOperandList", "Primary", "ScriptOperandList"), "scripted_expression_candidate", "scripts", "standard", (("structural_prerequisite", "sd06.script_attachment"), ("script_side", "both"))),
    GrammarProduction("notation.prime.postfix.v1", "Postfix", ("Postfix", "@prime"), "prime_qualified_candidate", "prime_notation"),
    GrammarProduction("notation.expression.script_attachment.after_prime.v1", "Postfix", ("Postfix", "ScriptOperandList"), "scripted_expression_candidate", "scripts", "standard", (("structural_prerequisite", "sd06.script_attachment+notation.prime_postfix_base"), ("script_side", "post"))),
    GrammarProduction("notation.function.application.prime.v1", "Primary", ("Postfix", "@open_paren", "ArgumentList", "@close_paren"), "function_application", "functions", "standard", (("structural_prerequisite", "notation.prime_function_application"),))
)

@dataclass(frozen=True)
class TokenLatticeEdge:
    """A lexical interpretation over a half-open source-boundary interval."""

    token_id: str
    start: int
    end: int
    kinds: tuple[str, ...]
    source_order: tuple[int, ...] = ()
    attributes: tuple[tuple[str, str], ...] = ()
    text: str = ""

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
    profile_id: str = "standard"
    node_kind: str | None = None
    family: str | None = None
    attributes: tuple[tuple[str, str], ...] = ()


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
class EarleyProductionDiagnostics:
    production_id: str
    predicted_states: int = 0
    scanned_lexical_edges: int = 0
    new_state_paths: int = 0
    completion_attempts: int = 0
    completion_waiters_processed: int = 0
    duplicate_states_reused: int = 0
    duplicate_paths_rejected: int = 0
    packed_forest_nodes_created: int = 0
    packed_forest_alternatives_added: int = 0


@dataclass(frozen=True)
class EarleyDiagnostics:
    predicted_states: int = 0
    scanned_lexical_edges: int = 0
    new_state_paths: int = 0
    completion_attempts: int = 0
    completion_waiters_processed: int = 0
    duplicate_states_reused: int = 0
    duplicate_paths_rejected: int = 0
    packed_forest_nodes_created: int = 0
    packed_forest_alternatives_added: int = 0
    production_work: tuple[EarleyProductionDiagnostics, ...] = ()


@dataclass(frozen=True)
class EarleyParseResult:
    root_node_id: str | None
    forest_nodes: tuple[PackedForestNode, ...]
    steps: int
    root_node_ids: tuple[str, ...] = ()
    limit_exceeded: bool = False
    limit_name: str | None = None
    limit_value: int | None = None
    diagnostics: EarleyDiagnostics = EarleyDiagnostics()
    admission_context: str | None = None
    parse_component_role: str | None = None
    structure_component_role: str | None = None
    parent_hypothesis_id: str | None = None
    parent_production_id: str | None = None
    parent_rhs_index: int | None = None


@dataclass
class _MutableForestNode:
    node_id: str
    symbol: str
    start: int
    end: int
    token_ids: set[str] = field(default_factory=set)
    terminal_kind: str | None = None
    attributes: tuple[tuple[str, str], ...] = ()
    alternatives: list[PackedAlternative] = field(default_factory=list)
    alternative_keys: set[tuple[str, str, tuple[str, ...]]] = field(default_factory=set)


@dataclass
class _ChartState:
    production_index: int
    dot: int
    origin: int
    paths: list[tuple[str, ...]] = field(default_factory=list)
    path_keys: set[tuple[str, ...]] = field(default_factory=set)


class _LimitReachedError(Exception):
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
        max_chart_states: int = 100_000,
        max_forest_nodes: int = 100_000,
        max_token_edges: int = 2_048,
        max_input_size: int = 256,
    ) -> None:
        self.productions = tuple(productions)
        if not self.productions:
            raise ValueError("at least one grammar production is required")
        production_ids = [production.production_id for production in self.productions]
        if len(production_ids) != len(set(production_ids)):
            raise ValueError("grammar production IDs must be unique")
        if min(
            max_steps, max_alternatives_per_state, max_alternatives_per_node,
            max_chart_states, max_forest_nodes, max_token_edges, max_input_size,
        ) < 1:
            raise ValueError("Earley parser resource limits must be positive")
        self.max_steps = max_steps
        self.max_alternatives_per_state = max_alternatives_per_state
        self.max_alternatives_per_node = max_alternatives_per_node
        self.max_chart_states = max_chart_states
        self.max_forest_nodes = max_forest_nodes
        self.max_token_edges = max_token_edges
        self.max_input_size = max_input_size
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
        start_positions: Iterable[int] | None = None,
        stop_after_full_span: bool = False,
    ) -> EarleyParseResult:
        if input_size < 1:
            raise ValueError("input_size must be positive")
        if input_size > self.max_input_size:
            return EarleyParseResult(
                root_node_id=None, forest_nodes=(), steps=0,
                limit_exceeded=True, limit_name="max_input_size",
                limit_value=self.max_input_size,
            )
        if start_symbol not in self._by_lhs:
            raise ValueError(f"unknown grammar start symbol: {start_symbol}")
        starts = tuple(sorted(set((0,) if start_positions is None else start_positions)))
        if any(position < 0 or position >= input_size for position in starts):
            raise ValueError("start positions must be inside the input boundary")

        edges = tuple(token_edges)
        if len(edges) > self.max_token_edges:
            return EarleyParseResult(
                root_node_id=None, forest_nodes=(), steps=0,
                limit_exceeded=True, limit_name="max_token_edges",
                limit_value=self.max_token_edges,
            )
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
        parents_by_child: dict[str, set[str]] = defaultdict(set)
        # Preserve insertion order while indexing only states waiting for a
        # particular nonterminal at a chart boundary. Completion must not scan
        # unrelated chart states: that turns ordinary grammar growth into
        # quadratic, budget-consuming work.
        completed_by_start: dict[tuple[int, str], dict[str, None]] = defaultdict(dict)
        waiting_by_symbol: dict[
            tuple[int, str], dict[tuple[int, int, int], None]
        ] = defaultdict(dict)
        state_count = 0
        steps = 0
        diagnostic_names = (
            "predicted_states",
            "scanned_lexical_edges",
            "new_state_paths",
            "completion_attempts",
            "completion_waiters_processed",
            "duplicate_states_reused",
            "duplicate_paths_rejected",
            "packed_forest_nodes_created",
            "packed_forest_alternatives_added",
        )
        diagnostic_totals = dict.fromkeys(diagnostic_names, 0)
        production_work: dict[str, dict[str, int]] = {}

        def record(metric: str, production_id: str | None = None) -> None:
            diagnostic_totals[metric] += 1
            if production_id is not None:
                counts = production_work.setdefault(
                    production_id, dict.fromkeys(diagnostic_names, 0)
                )
                counts[metric] += 1

        def diagnostic_snapshot() -> EarleyDiagnostics:
            return EarleyDiagnostics(
                **diagnostic_totals,
                production_work=tuple(
                    EarleyProductionDiagnostics(production_id, **counts)
                    for production_id, counts in sorted(production_work.items())
                ),
            )

        def tick() -> None:
            nonlocal steps
            steps += 1
            if steps > self.max_steps:
                raise _LimitReachedError("max_steps", self.max_steps)

        def add_state(
            position: int,
            production_index: int,
            dot: int,
            origin: int,
            path: tuple[str, ...],
            source: str = "other",
        ) -> None:
            nonlocal state_count
            production_id = self.productions[production_index].production_id
            key = (production_index, dot, origin)
            state = charts[position].get(key)
            if state is None:
                if state_count >= self.max_chart_states:
                    raise _LimitReachedError("max_chart_states", self.max_chart_states)
                state = _ChartState(production_index, dot, origin)
                charts[position][key] = state
                state_count += 1
                if source == "prediction":
                    record("predicted_states", production_id)
            else:
                record("duplicate_states_reused", production_id)
            if path in state.path_keys:
                record("duplicate_paths_rejected", production_id)
                return
            tick()
            if len(state.paths) >= self.max_alternatives_per_state:
                raise _LimitReachedError(
                    "max_alternatives_per_state",
                    self.max_alternatives_per_state,
                )
            record("new_state_paths", production_id)
            state.path_keys.add(path)
            state.paths.append(path)
            queues[position].append((key, path))

            # A completed nonterminal may have been recognized before this
            # waiter was predicted. Advance against the shared completed node
            # immediately; otherwise Earley ordering can drop valid parses.
            if dot < len(self.productions[production_index].rhs):
                next_symbol = self.productions[production_index].rhs[dot]
                if not next_symbol.startswith("@"):
                    # A dict is used as an insertion-ordered set so parser
                    # scheduling and bounded results remain deterministic.
                    waiting_by_symbol[(position, next_symbol)][key] = None
                    for child_node_id in tuple(
                        completed_by_start.get((position, next_symbol), {}).keys()
                    ):
                        child = forest[child_node_id]
                        add_state(
                            child.end,
                            production_index,
                            dot + 1,
                            origin,
                            path + (child_node_id,),
                            source="completion_backfill",
                        )

        def terminal_node(
            edge_index: int,
            edge: TokenLatticeEdge,
            kind: str,
            production_id: str,
        ) -> str:
            node_id = f"terminal:{kind}:{edge.start}:{edge.end}:{edge_index}"
            if node_id not in forest:
                if len(forest) >= self.max_forest_nodes:
                    raise _LimitReachedError("max_forest_nodes", self.max_forest_nodes)
                forest[node_id] = _MutableForestNode(
                    node_id=node_id,
                    symbol=f"@{kind}",
                    start=edge.start,
                    end=edge.end,
                    token_ids={edge.token_id},
                    terminal_kind=kind,
                    attributes=(
                        *edge.attributes,
                        ("source_order", ",".join(str(item) for item in edge.source_order)),
                        *((("text", edge.text),) if edge.text else ()),
                    ),
                )
                record("packed_forest_nodes_created", production_id)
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
                if len(forest) >= self.max_forest_nodes:
                    raise _LimitReachedError("max_forest_nodes", self.max_forest_nodes)
                node = _MutableForestNode(
                    node_id=node_id,
                    symbol=production.lhs,
                    start=origin,
                    end=position,
                )
                forest[node_id] = node
                record("packed_forest_nodes_created", production.production_id)
            key = (production.production_id, production.profile_id, children)
            if key not in node.alternative_keys:
                if len(node.alternatives) >= self.max_alternatives_per_node:
                    raise _LimitReachedError(
                        "max_alternatives_per_node",
                        self.max_alternatives_per_node,
                    )
                node.alternative_keys.add(key)
                node.alternatives.append(
                    PackedAlternative(
                        production.production_id,
                        children,
                        profile_id=production.profile_id,
                        node_kind=production.node_kind,
                        family=production.family,
                        attributes=production.attributes,
                    )
                )
                record("packed_forest_alternatives_added", production.production_id)
                for child_node_id in children:
                    parents_by_child[child_node_id].add(node_id)
            completed_by_start[(origin, production.lhs)][node_id] = None
            return node_id, is_new

        try:
            for start_position in starts:
                for production_index in self._by_lhs[start_symbol]:
                    add_state(start_position, production_index, 0, start_position, (), source="seed")

                for position in range(input_size + 1):
                    queue = queues[position]
                    while queue:
                        state_key, path = queue.popleft()
                        production_index, dot, origin = state_key
                        production = self.productions[production_index]
    
                        if dot == len(production.rhs):
                            record("completion_attempts", production.production_id)
                            node_id, is_new = completed_node(
                                production, origin, position, path
                            )
                            if not is_new:
                                continue
                            for waiting_key in tuple(
                                waiting_by_symbol.get((origin, production.lhs), {})
                            ):
                                waiting_state = charts[origin][waiting_key]
                                tick()
                                record(
                                    "completion_waiters_processed",
                                    self.productions[waiting_key[0]].production_id,
                                )
                                for waiting_path in tuple(waiting_state.paths):
                                    add_state(
                                        position,
                                        waiting_key[0],
                                        waiting_key[1] + 1,
                                        waiting_key[2],
                                        waiting_path + (node_id,),
                                        source="completion",
                                    )
                            continue
    
                        next_symbol = production.rhs[dot]
                        if next_symbol.startswith("@"):
                            if position >= input_size:
                                continue
                            expected_kind = next_symbol[1:]
                            for edge_index, edge, kind in by_start.get(position, ()):
                                record("scanned_lexical_edges", production.production_id)
                                if kind != expected_kind:
                                    continue
                                child_id = terminal_node(
                                    edge_index, edge, kind, production.production_id
                                )
                                add_state(
                                    edge.end,
                                    production_index,
                                    dot + 1,
                                    origin,
                                    path + (child_id,),
                                    source="scan",
                                )
                            continue
    
                        for predicted_index in self._by_lhs.get(next_symbol, ()):
                            add_state(
                                position, predicted_index, 0, position, (),
                                source="prediction",
                            )
    
                # The public adapter only needs maximal source-span parses.
                # Once this start yields a complete root to input_size, later
                # starts can only produce strict subspans and would spend the
                # shared work budget without changing its public alternatives.
                if stop_after_full_span and f"symbol:{start_symbol}:{start_position}:{input_size}" in forest:
                    break
        except _LimitReachedError as error:
            self._propagate_token_ids(forest, parents_by_child)
            root_id = f"symbol:{start_symbol}:0:{input_size}"
            return self._result(
                forest,
                root_id if root_id in forest else None,
                start_symbol,
                steps,
                True,
                error.name,
                error.value,
                diagnostic_snapshot(),
            )

        self._propagate_token_ids(forest, parents_by_child)
        root_id = f"symbol:{start_symbol}:0:{input_size}"
        if root_id not in forest:
            root_id = None
        return self._result(
            forest, root_id, start_symbol, steps,
            diagnostics=diagnostic_snapshot(),
        )

    @staticmethod
    def _propagate_token_ids(
        forest: dict[str, _MutableForestNode],
        parents_by_child: dict[str, set[str]],
    ) -> None:
        pending = deque(
            node_id for node_id, node in forest.items()
            if node.terminal_kind is not None
        )
        while pending:
            child_id = pending.popleft()
            child = forest[child_id]
            for parent_id in parents_by_child.get(child_id, ()):
                parent = forest[parent_id]
                before = len(parent.token_ids)
                parent.token_ids.update(child.token_ids)
                if len(parent.token_ids) != before:
                    pending.append(parent_id)

    @staticmethod
    def _result(
        forest: dict[str, _MutableForestNode],
        root_node_id: str | None,
        root_symbol: str,
        steps: int,
        limit_exceeded: bool = False,
        limit_name: str | None = None,
        limit_value: int | None = None,
        diagnostics: EarleyDiagnostics | None = None,
    ) -> EarleyParseResult:
        nodes = tuple(
            PackedForestNode(
                node_id=node.node_id,
                symbol=node.symbol,
                start=node.start,
                end=node.end,
                token_ids=tuple(sorted(node.token_ids)),
                alternatives=tuple(node.alternatives),
                terminal_kind=node.terminal_kind,
                attributes=node.attributes,
            )
            for node in sorted(
                forest.values(),
                key=lambda item: (item.start, item.end, item.symbol, item.node_id),
            )
        )
        root_node_ids = tuple(
            node.node_id for node in nodes if node.symbol == root_symbol
        )
        return EarleyParseResult(
            root_node_id=root_node_id,
            forest_nodes=nodes,
            steps=steps,
            root_node_ids=root_node_ids,
            limit_exceeded=limit_exceeded,
            limit_name=limit_name,
            limit_value=limit_value,
            diagnostics=diagnostics or EarleyDiagnostics(),
        )
