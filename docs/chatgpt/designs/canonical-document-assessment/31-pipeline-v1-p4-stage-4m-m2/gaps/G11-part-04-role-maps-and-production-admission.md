<!-- GENERATED NAVIGATION METADATA: original source blocks follow with reversible markers. -->
# G11 part 4 — role maps and production admission

[Master index](../README.md)

Source content below is preserved as original blocks. Cross-reference links are mechanical and reversible; see `traceability/decomposition-manifest.json`.

## Included original sections

- §6.5.4 — 6.5.4 RHS child-role map for semantic productions
- §6.5.4.1 — 6.5.4.1 Terminal operand-token role map
- §6.5.4.2 — 6.5.4.2 Terminal marker-role map
- §6.5.4.3 — 6.5.4.3 Deterministic nonterminal child-role index resolution
- §6.5.5 — 6.5.5 Exact production admission algorithm — replace prefix/family filters
- §6.5.6 — 6.5.6 Component-role admission matrix

## Original source blocks

<a id="src-b0106"></a>
<!-- SOURCE_BLOCK_START id="B0106" sha256="44104c350e84039a3012a42664387c134a62805b83d13b0ed7103040d4ec67c6" -->
#### 6.5.4 RHS child-role map for semantic productions

The `SD05ProductionAdmission` registry must contain explicit maps for productions that can satisfy a structural prerequisite. Do not infer roles from `node_kind` or family labels alone. `rhs_child_role_map: tuple[(rhs_index, NotationStructureComponentRole, ordinal)]` maps nonterminal children; `rhs_child_component_kind_map: tuple[(rhs_index, Literal["child_hypothesis","role_only_projection","marker_bundle"])]` declares whether that child creates a hypothesis, projects its underlying token/child into the parent role, or projects an ordered marker bundle; `rhs_token_role_map: tuple[(rhs_index, NotationStructureComponentRole, ordinal)]` maps terminal operand tokens; `rhs_marker_role_map: tuple[(rhs_index, NotationMarkerRole)]` maps terminal marker evidence. Every RHS position is classified exactly once according to whether it is a nonterminal child, operand token or marker. `allowed_parse_component_roles` is a separate parser `ParseComponentRole` allow-list; `NotationStructureComponentRole` is used only in the RHS structural role maps. The tables below show exact RHS positions; a terminal marker never becomes a parse-root child. Every marker token retains its P2 observation/source-token IDs and P3 claim-coverage refs.

| Production ID / family | Ordered RHS structural role summary (exact child/token/marker maps below) | Admission notes |
|---|---|---|
| `sd05.script_operand.unicode.v1` | one `script_operand` token | Component-only; exact Unicode script run. |
| `sd05.script_operand.superscript.v1`, `.subscript.v1` | upper/lower marker reference plus `script_operand` Postfix child | Component-only; unbraced marker consumes exactly one postfix atom. |
| `sd05.script_operand.superscript.braced.v1`, `.subscript.braced.v1` | upper/lower marker, delimiter-open, `script_operand` Expression, delimiter-close | Component-only; braced marker consumes a full Expression; braces remain P2 source evidence. |
| `sd05.script_operand_list.single.v1` | one `script_operand` child | Component-only; one nonempty operand. |
| `sd05.script_operand_list.recursive.v1` | `prior_operands`, `script_operand` | Component-only; recursive extension adds one operand. |
| `sd05.expression.script_attachment.postfix_list.v1`, `.prescript_list.v1`, `.both_lists.v1`, `.unary_postfix_list.v1`, `.unary_prescript_list.v1`, `.unary_both_lists.v1` | Postfix: `script_base`, `script_operand_list`; prescript: `prescript_operand_list`, `script_base`; both: `prescript_operand_list`, `script_base`, `script_operand_list` | Conditional root; all require `sd06.script_attachment`; role assignment is family-policy evidence, not inferred from production order alone. |
| `sd05.expression.script_attachment.prescript_anchor.v1` | `prescript_anchor`, `prescript_operand_list`, `script_base` | Conditional root; requires `sd06.script_attachment`; anchor is syntax evidence only. |
| `sd05.expression.script_attachment.prescript_anchor_both.v1` | `prescript_anchor`, `prescript_operand_list`, `script_base`, `script_operand_list` | Conditional root; requires `sd06.script_attachment`; preserves both pre- and post-script operands. |
| `sd05.prescript.anchor.empty_group.v1` | `delimiter_open`, `delimiter_close` marker references | Structural component; consumes two actual brace terminals and no operand. |
| `sd05.expression.indexed_radical.v1` | Target RHS index 0 `ScriptOperand` child → `radical_index`; RHS index 1 `@radical` → `radical_sign` marker; RHS index 2 `Expression` child → `radicand` | [§6.5.3.4](G06-part-01-script-grammar-and-geometry.md#src-b0099) changes the current `@script` terminal to `ScriptOperand` under grammar 1.19. The index is a real child hypothesis; a multi-token/bracketed index is admitted only through the registered ScriptOperand productions. |
| `sd05.expression.radical.v1` | `radicand` (with `@radical` marker) | Radical sign is a marker observation; do not consume it as radicand text. |
| `sd05.array.separated_entries.v1`, `.bracket.v1` | `array_entry` ordinals 0,1 | Delimiter/comma markers are source evidence. Extend recursive list with `entry[i]`; array membership remains conditional. |
| `sd05.array.entry_tail.single.v1` | `array_entry` ordinal 1 | Nonempty base tail; component only. |
| `sd05.array.entry_tail.append.v1` | `array_entry_list` ordinal 0; `array_entry` appended ordinal | Recursive tail; consumes comma + one new Expression. |
| `sd05.array.separated_entries.recursive.v1`, `.bracket_recursive.v1` | `array_entry` ordinal 0; `array_entry_list` ordinal 1 | Conditional root; requires `sd07.array_membership`. |

| `sd05.system.comma_separated_relations.v1`, `.unbraced.v1` | `system_relation` ordinals 0,1 | Braces/comma are marker evidence. Recursive extension appends `relation[i]`; unbraced form requires system membership. |
| `sd05.system.relation_tail.single.v1` | `system_relation` ordinal 1 | Nonempty base tail; component only. |
| `sd05.system.relation_tail.append.v1` | `system_relation_list` ordinal 0; `system_relation` appended ordinal | Recursive tail; consumes comma + one new Relation. |
| `sd05.system.comma_separated_relations.recursive.v1`, `.unbraced_recursive.v1` | `system_relation` ordinal 0; `system_relation_list` ordinal 1 | Conditional root; both require `sd07.system_membership`. |

| `sd05.expression.nary.pair.v1`, `.sequence.v1` | `nary_term` ordinals 0,1 (and 2 for sequence) | Commas are marker evidence; sequence membership remains conditional. |
| `sd05.sequence.parenthesized_ellipsis.v1` | `sequence_term` ordinals 0,1 | Parentheses/comma/ellipsis are marker evidence; ellipsis must be a sequence marker, not arbitrary punctuation. |
| `sd05.calculus.integral_bounds.v1` | `lower_limit`, `upper_limit` | `@lower_marker` and `@upper_marker` are separate marker IDs. Component only; requires operator-limit validator. |
| `sd05.calculus.integral_application.v1` | `operator_glyph`, `operator_bounds`, `operator_body`, `differential` | All four are direct components. Body must be independently parsed; a bounds-only parse is not complete. |
| `sd05.calculus.integral_application.indefinite.v1`, `.open.v1` | `operator_glyph`, `operator_body`, `differential` | No bounds child; preserve open/indefinite distinction from grammar family/profile. |
| `sd05.operator.large.v1` | `operator_lower_limit`, `operator_upper_limit` | Component only; no body child in this production. |
| `sd05.operator.application.v1` | `operator_body_relation`, `operator_upper_limit`, `operator_body` | Map RHS Expression children by exact positions after `@upper_marker`: first is upper limit, second is body. Validate against golden fixtures before admitting as a complete operator. |
| `sd05.operator.application.simple.v1` | `operator_body` | Operator and argument are separate; no limits. |
| `sd05.operator.large.postfix.v1` | `operator_glyph`, `operator_upper_limit` | Component only; no lower limit/body implied. |
| `sd05.chemistry.atom_count_subscript.v1` | `chemical_formula`, `atom_count_script` (`ScriptOperand`) | Conditional root; requires chemical context and lower-script attachment evidence. |
| `sd05.chemistry.charge_candidate.v1` | `chemical_formula`, `charge_script` | Conditional root; preserve arithmetic operator alternative. |
| `sd05.chemistry.isotope_prefix.v1` | `chemical_formula` (marker role isotope_prefix) | Conditional root; isotope mass-number role must remain distinct from stoichiometric coefficient. |
| `sd05.chemistry.formula_group.multiplier.v1` | `formula_group`, `formula_group_multiplier` | Conditional component; group must be closed and multiplier source-adjacent. |
| `sd05.chemistry.formula_composition.unpositioned.v1`, `.unpositioned_suffix.v1` | `chemical_formula` ordinals 0,1; `atom_count_script` between them | Conditional root; preserve arithmetic interpretation and require chemical formula context. |
| `sd05.chemistry.reaction_arrow.v1` | `reaction_side` ordinals 0,1 | Arrow is marker evidence; sides are separate ordered components. |
| `sd05.chemistry.reaction_side.composition.v1` | `reaction_side` ordinal 0; `reaction_species` ordinal 1 | Component only; participant separator is marker evidence. |
| `sd05.function.application.v1`, `.ambiguous.v1`, `.adjacent.v1`, `.adjacent_factor.v1` | `function_name`; `function_argument` ordinal 0 or `function_argument_list` | Preserve function-name-vs-identifier alternatives; arguments are child parses. |
| `sd05.function.composition.v1` | `function_left`, `function_right` | Composition marker is separate evidence. |
| `sd05.relation.binary.v1`, `sd05.equation.equality.v1`, `sd05.definition.assignment.v1`, `sd05.constraint.relation.v1` | `relation_lhs`, `relation_rhs` | Relation/equality/definition/constraint marker is separate evidence; do not merge operator into operand. |
| `sd05.expression.additive.binary.v1`, `.right.v1` | `additive_left_operand`, `additive_right_operand` | Additive marker is separate evidence; preserve associativity alternative. |
| `sd05.expression.multiplicative.v1`, `.division.right.v1`, `.multiplicative.division.single_letter_product.v1` | `multiplicative_left_operand`, `multiplicative_right_operand` (plus split identifier token) | Division/juxtaposition alternatives remain distinct; no fraction semantic assertion from division production alone. |
| `sd05.expression.power.v1`, `.power.unary_tighter.v1` | `power_base`, `power_exponent` | `@power` is a separate source marker; retain arithmetic exponentiation and script-cluster interpretations until geometry/semantics resolve them. |
| `sd05.expression.unary.v1`, `.tight_prefix.v1` | `unary_operand` | Prefix marker is separate evidence. |
| `sd05.geometry.angle_prefix.v1` | `angle_operand` | Angle marker is separate evidence. |
| `sd05.sets_logic.set_builder.v1` | `set_predicate`, `set_domain` | Brace/bar markers separate; preserve absolute-value/bar alternatives. |
| `sd05.sets_logic.quantifier.v1` | `quantified_expression`, `relation_rhs` | Quantifier/relation markers separate. |
| `sd05.vector_calculus.operator_application.v1` | `vector_operand` | Nabla/vector operator markers separate; no accent role implied. |
| `sd05.quantity.numeric_unit.v1`, `.numeric_unit_expression.v1`, `.measured_value_uncertainty.v1` | `quantity_value`, `unit_expression`, optionally `quantity_uncertainty` | Unit is a child component, not a standalone expression root. |
| `sd05.quantity.unit_product.v1`, `.unit_power.v1`, `.unit_operation.v1` | `unit_left`, `unit_right` or `unit_base`, `unit_exponent` | Component only; preserve dimensional syntax without treating it as a measured quantity. |

**Exact RHS child-role indices for script productions (zero-based):**

| Production ID | RHS index → NotationStructureComponentRole |
|---|---|
| sd05.script_operand.unicode.v1 | no nonterminal child; RHS terminal index 0 → token role script_operand |
| sd05.script_operand.superscript.v1, sd05.script_operand.subscript.v1 | index 1 → script_operand (Postfix child); marker index 0 is in the marker-role map |
| sd05.script_operand.superscript.braced.v1, sd05.script_operand.subscript.braced.v1 | index 2 → script_operand (Expression child); marker indices 0,1,3 are in the marker-role map |
| sd05.script_operand_list.single.v1 | index 0 → script_operand ordinal 0 |
| sd05.script_operand_list.recursive.v1 | index 0 → prior script_operand_list; index 1 → appended script_operand |
| sd05.expression.script_attachment.postfix_list.v1 | index 0 → script_base; index 1 → script_operand_list |
| sd05.expression.script_attachment.prescript_list.v1 | index 0 → prescript_operand_list; index 1 → script_base |
| sd05.expression.script_attachment.both_lists.v1 | index 0 → prescript_operand_list; index 1 → script_base; index 2 → script_operand_list |
| sd05.expression.script_attachment.unary_postfix_list.v1 | index 0 → script_base; index 1 → script_operand_list |
| sd05.expression.script_attachment.unary_prescript_list.v1 | index 0 → prescript_operand_list; index 1 → script_base |
| sd05.expression.script_attachment.unary_both_lists.v1 | index 0 → prescript_operand_list; index 1 → script_base; index 2 → script_operand_list |
| sd05.prescript.anchor.empty_group.v1 | no nonterminal child; both RHS terminals are marker roles |
| sd05.expression.script_attachment.prescript_anchor.v1 | index 0 → prescript_anchor; index 1 → prescript_operand_list; index 2 → script_base |
| sd05.expression.script_attachment.prescript_anchor_both.v1 | index 0 → prescript_anchor; index 1 → prescript_operand_list; index 2 → script_base; index 3 → script_operand_list |

For the unary productions, the Unary nonterminal is the script_base child at the stated index. Do not map the same RHS position as both a child and a marker/token. The explicit marker positions remain in rhs_marker_role_map; the Unicode @script terminal is in rhs_token_role_map. The parent list position—not the Unicode codepoint—sets pre/post side.

<!-- SOURCE_BLOCK_END id="B0106" -->

<a id="src-b0107"></a>
<!-- SOURCE_BLOCK_START id="B0107" sha256="2f38b846e9a7de29cb02b1bde01b8d10736d67e91d9a30e4f9818e392a7e52fb" -->
##### 6.5.4.1 Terminal operand-token role map

These are rhs_token_role_map entries. Indices are zero-based and refer to the exact RHS tuple. Each entry creates a source-addressed NotationDirectComponentReference(reference_kind="token"); it is never converted into a synthetic parse node.

| Production ID | RHS index → NotationStructureComponentRole |
|---|---|
| sd05.script_operand.unicode.v1 | 0 → script_operand |
| sd05.primary.number.v1, sd05.expression.adjacent.number.v1 | 0 → numeric_value |
| sd05.lexical.identifier_alternative.v1, sd05.expression.adjacent.identifier.v1 | 0 → identifier |
| sd05.primary.unit.v1, sd05.expression.adjacent.unit.v1, sd05.quantity.unit_atom.v1 | 0 → unit_expression |
| sd05.expression.adjacent.element.v1, sd05.chemistry.element.v1 | 0 → chemical_element |
| sd05.chemistry.element_sequence.v1 | 0 → chemical_formula |
| sd05.function.application.v1 | 0 → function_name |
| sd05.function.application.ambiguous.v1 | 0 → identifier (retain function-name interpretation as an alternative) |
| sd05.function.application.adjacent.v1, sd05.function.application.adjacent_factor.v1 | 0 → function_name; 1 → identifier |
| sd05.function.power_application.v1 | 0 → identifier; 2 → numeric_value |
| sd05.expression.function_power.script.v1 | 0 → function_name; 1 → script_operand; 2 → identifier |
| sd05.expression.function_power.spaced.v1 | 0 → function_name; 1 → script_operand |
| sd05.expression.function_power.script_argument.v1 | 0 → function_name; 1 → script_operand |
| sd05.quantity.numeric_unit.v1 | 0 → quantity_value; 1 → unit_expression |
| sd05.quantity.numeric_unit_expression.v1 | 0 → quantity_value |
| sd05.quantity.measured_value_uncertainty.v1 | 0 → quantity_value; 2 → quantity_uncertainty |
| sd05.quantity.unit_product.v1 | 2 → unit_expression |
| sd05.quantity.unit_juxtaposition.v1, sd05.quantity.unit_juxtaposition.spaced.v1 | 1 → unit_expression |
| sd05.quantity.unit_power.v1 | 2 → unit_exponent |
| sd05.chemistry.stoichiometric_coefficient.v1, sd05.chemistry.reaction_side.species_coefficient.v1 | 0 → stoichiometric_coefficient |
| sd05.chemistry.formula_group.multiplier.v1 | 1 → formula_group_multiplier |
| sd05.chemistry.formula_composition.unpositioned.v1, sd05.chemistry.formula_composition.unpositioned_suffix.v1 | 1 → atom_count_script |
| sd05.expression.nary.pair.v1 | 0,2 → nary_term ordinals 0,1 |
| sd05.expression.nary.sequence.v1 | 0,2,4 → nary_term ordinals 0,1,2 |
| sd05.physics_style.F_ma.v1 | 0 → physics_symbol; 2 → identifier |
| sd05.physics_style.v_squared_relation.v1 | 0,3 → physics_symbol ordinals 0,1; 1,4 → script_operand ordinals 0,1; 6 → numeric_value; 7 → identifier |
| sd05.expression.multiplicative.division.single_letter_product.v1 | 3 → identifier |
| sd05.calculus.derivative_ratio.v1 | 0 → identifier |
| sd05.calculus.derivative_ratio.expanded.v1 | 0,2,3 → identifier ordinals 0,1,2 |

The registry stores actual integer positions, not symbolic labels. Each listed position must match a terminal of the expected lexical kind in the exact GrammarProduction RHS. Unlisted terminals in a semantic production receive an explicit marker role or an untyped token role; no source token is silently dropped.

<!-- SOURCE_BLOCK_END id="B0107" -->

<a id="src-b0108"></a>
<!-- SOURCE_BLOCK_START id="B0108" sha256="c757131daf9c226ae189ec7e2a4dee56b47ffa805e4b0ad7a1f97cb25d36197a" -->
##### 6.5.4.2 Terminal marker-role map

These are rhs_marker_role_map entries. Indices are zero-based. A marker terminal is stored as a NotationMarkerRoleReference; if it is a text token, its source token and P3 claim-coverage slice are included. If it is a drawing/path observation, source_token_id=None.

| Production ID | RHS index → NotationMarkerRole |
|---|---|
| sd05.script_operand.superscript.v1, .superscript.braced.v1 | 0 → script_upper_marker |
| sd05.script_operand.subscript.v1, .subscript.braced.v1 | 0 → script_lower_marker |
| sd05.script_operand.superscript.braced.v1, .subscript.braced.v1 | 1 → delimiter_open; 3 → delimiter_close |
| sd05.prescript.anchor.empty_group.v1 | 0 → delimiter_open; 1 → delimiter_close |
| sd05.expression.radical.v1 | 0 → radical_sign |
| sd05.expression.indexed_radical.v1 | 1 → radical_sign |
| sd05.array.separated_entries.v1, .bracket.v1 | 0 → delimiter_open; 2 → separator; 4 → delimiter_close |
| sd05.array.entry_tail.append.v1 | 1 → separator |
| sd05.array.separated_entries.recursive.v1, .bracket_recursive.v1 | 0 → delimiter_open; 2 → separator; 4 → delimiter_close |
| sd05.system.comma_separated_relations.v1 | 0 → delimiter_open; 2 → separator; 4 → delimiter_close |
| sd05.system.comma_separated_relations.unbraced.v1 | 1 → separator |
| sd05.system.relation_tail.append.v1 | 1 → separator |
| sd05.system.comma_separated_relations.recursive.v1 | 0 → delimiter_open; 2 → separator; 4 → delimiter_close |
| sd05.system.comma_separated_relations.unbraced_recursive.v1 | 1 → separator |
| sd05.expression.nary.pair.v1 | 1 → separator |
| sd05.expression.nary.sequence.v1 | 1,3 → separator |
| sd05.sequence.parenthesized_ellipsis.v1 | 0 → delimiter_open; 2,4 → separator; 5 → ellipsis_marker; 6 → delimiter_close |
| sd05.calculus.integral_bounds.v1 | 0 → operator_lower_marker; 2 → operator_upper_marker |
| sd05.calculus.integral_operator.v1, sd05.primary.integral_operator.v1 | 0 → integral_glyph |
| sd05.operator.large.v1, sd05.operator.incomplete_body.v1 | 0 → integral_glyph; 1 → operator_lower_marker; 3 → operator_upper_marker |
| sd05.calculus.differential_atom.v1 | 0 → differential_mark |
| sd05.calculus.derivative_ratio.v1 | 1 → division_marker; 2 → differential_mark |
| sd05.calculus.derivative_ratio.expanded.v1 | 1 → division_marker |
| sd05.calculus.derivative_ratio.differentials.v1 | 0,2 → differential_mark; 1 → division_marker |
| sd05.operator.application.v1 | 0 → operator_glyph; 1 → operator_lower_marker; 2 → delimiter_open; 4 → delimiter_close; 5 → operator_upper_marker |
| sd05.operator.application.simple.v1, sd05.primary.large_operator.v1 | 0 → operator_glyph |
| sd05.operator.large.postfix.v1 | 1 → operator_upper_marker |
| sd05.chemistry.charge_candidate.v1 | 1 → charge_marker |
| sd05.chemistry.isotope_prefix.v1 | 0 → isotope_marker |
| sd05.chemistry.phase_marker.v1 | 1 → delimiter_open; 2 → phase_marker; 3 → delimiter_close |
| sd05.chemistry.reaction_arrow.v1 | 1 → reaction_arrow |
| sd05.chemistry.reaction_side.composition.v1 | 1 → participant_separator |
| sd05.function.application.v1, sd05.function.application.ambiguous.v1 | 1 → delimiter_open; 3 → delimiter_close |
| sd05.function.composition.v1 | 1 → composition_marker |
| sd05.function.power_application.v1 | 1 → power_marker; 3 → delimiter_open; 5 → delimiter_close |
| sd05.relation.binary.v1 | 1 → relation_marker |
| sd05.equation.equality.v1, sd05.physics_style.F_ma.v1 | 1 → equality_marker |
| sd05.physics_style.v_squared_relation.v1 | 2 → equality_marker |
| sd05.physics_style.v_squared_relation.v1 | 5 → additive_operator |
| sd05.definition.assignment.v1 | 1 → definition_marker |
| sd05.constraint.relation.v1 | 1 → constraint_marker |
| sd05.expression.additive.binary.v1, .right.v1 | 1 → additive_operator |
| sd05.expression.multiplicative.v1 | 1 → multiplicative_operator |
| sd05.expression.multiplicative.division.right.v1, .division.single_letter_product.v1 | 1 → division_marker |
| sd05.expression.power.v1, .power.unary_tighter.v1 | 1 → power_marker |
| sd05.expression.unary.v1, .unary.tight_prefix.v1 | 0 → prefix_operator |
| sd05.geometry.angle_prefix.v1 | 0 → angle_prefix |
| sd05.expression.grouped.v1 | 0 → delimiter_open; 2 → delimiter_close |
| sd05.expression.grouped.bracket.v1 | 0 → delimiter_open; 2 → delimiter_close |
| sd05.expression.adjacent.grouped.v1 | 0 → delimiter_open; 2 → delimiter_close |
| sd05.chemistry.formula_group.parenthesis.v1, .bracket.v1 | 0 → delimiter_open; 2 → delimiter_close |
| sd05.sets_logic.set_builder.v1 | 0 → delimiter_open; 2 → set_builder_bar; 4 → delimiter_close |
| sd05.sets_logic.quantifier.v1 | 0 → quantifier_marker; 2 → relation_marker |
| sd05.sets_logic.binary.v1 | 1 → set_operator_marker |
| sd05.vector_calculus.operator_application.v1 | 0 → nabla_operator; 1 → vector_operator_marker |
| sd05.quantity.measured_value_uncertainty.v1 | 1 → plusminus_marker |
| sd05.quantity.unit_product.v1 | 1 → multiplicative_operator |
| sd05.quantity.unit_power.v1 | 1 → power_marker |
| sd05.quantity.unit_operation.v1 | 1 → division_marker |

<!-- SOURCE_BLOCK_END id="B0108" -->

<a id="src-b0109"></a>
<!-- SOURCE_BLOCK_START id="B0109" sha256="6263edc99b0b06af407d1b18826be9fb573d5660a919ac7ce0f1acd53000e1cc" -->
##### 6.5.4.3 Deterministic nonterminal child-role index resolution

The first table in [§6.5.4](G11-part-04-role-maps-and-production-admission.md#src-b0106) gives each semantic production's **ordered child-role sequence**; [§§6.5.4.1–.2](../traceability/section-mapping.md#xref-8ef71d6e71aefd5e) give the exact terminal-token and terminal-marker RHS indices. To materialize the exact `rhs_child_role_map` without guesswork, apply this rule to the exact ordered `GrammarProduction.rhs` tuple from the pinned source grammar:

1. Apply the production's explicit `rhs_token_role_map` and `rhs_marker_role_map` entries first. These entries must point to terminal symbols (the RHS symbol begins with `@`). They are not child positions.
2. Enumerate the remaining RHS positions whose symbols are nonterminals (do not begin with `@`) in ascending RHS-index order.
3. Read the production's ordered child-role sequence from the first [§6.5.4](G11-part-04-role-maps-and-production-admission.md#src-b0106) table, excluding roles already explicitly mapped as terminal tokens or markers. Zip the remaining nonterminal RHS positions to the remaining child roles in order. The resulting tuples are the exact `rhs_child_role_map`; assign each listed ordinal exactly as written in that role summary. This is a deterministic positional rule, not inference from `node_kind` or family.
4. If the production has no semantic child-role sequence, map every remaining nonterminal to `untyped_child[i]`. If the number of remaining nonterminals and remaining child roles differs, the registry is invalid and startup must fail; do not guess, drop a child or silently mark a required role optional.
5. A transparent wrapper is handled by its explicit `TRANSPARENT_WRAPPER` disposition and one-child validation; it is not assigned a semantic role merely because it wraps a structural root.

**Role-only ScriptOperand materialization (no duplicate wrapper hypothesis):**

- A ScriptOperand parse root never creates a standalone NotationStructureHypothesis. It emits exactly one NotationComponentRoleAssignment for the parent-requested role, preserving its production ID, exact RHS indices, source token/observation IDs, P3 claim IDs and vertical-role evidence. Any explicit marker references are stored on the owning ScriptOperandList/parent hypothesis as NotationMarkerRoleReference records; they are not a second consuming component.
- sd05.script_operand.unicode.v1 emits component_kind=token with component_id equal to the exact RAWDICT token ID and role script_operand. It carries UnicodeScriptDirectionEvidence; unknown/mixed direction remains generic and unresolved.
- sd05.script_operand.superscript.v1 and sd05.script_operand.subscript.v1 emit component_kind=child_hypothesis referencing the exact nested Postfix child; the owning ScriptOperandList hypothesis stores the `@upper_marker`/`@lower_marker` terminal as an exact NotationMarkerRoleReference with role `script_upper_marker`/`script_lower_marker`. The assignment role remains script_operand; vertical_role is explicit upper/lower. The marker reference does not consume the child or create another component assignment.
- The braced superscript/subscript variants emit the exact nested Expression child as component_kind=child_hypothesis and store, on the owning ScriptOperandList hypothesis, four exact NotationMarkerRoleReference records in RHS order: `script_upper_marker`/`script_lower_marker`, `delimiter_open` and `delimiter_close`. No marker or brace token is silently consumed by the child expression.
- ScriptOperandList emits one component_list hypothesis. Its direct component assignments are role=script_operand with ordinals 0..N-1 in source order; N is 1..64. The parent Postfix production selects component_list_kind: post list → script_operand_list; pre list → prescript_operand_list; both lists → first prescript_operand_list and second script_operand_list. The list kind is not guessed from token geometry.
- PrescriptAnchor.empty_group emits a marker-bundle assignment with role=prescript_anchor and exactly two ordered references: delimiter_open then delimiter_close. It creates no child hypothesis and contributes no script operand.
- A Postfix script_cluster hypothesis has direct roles for its Primary/Unary base, each operand-list child and optional prescript_anchor marker bundle. The exact parent production's script_side attribute supplies pre/post/both; each list's direct ScriptOperand assignments retain individual vertical-role evidence.
- The indexed-radical parent maps the ScriptOperand assignment to radical_index, the @radical token to radical_sign, and the Expression child to radicand. The atom-count parent maps ChemicalFormula to chemical_formula and the ScriptOperand assignment to atom_count_script. These family roles override generic script_cluster roles as specified in [§6.5.2](G11-part-01-grammar-audit-and-current-admission.md#src-b0094).
- Source accounting is over the underlying direct token/child leaves exactly once. A role-only ScriptOperand wrapper and its parent list/cluster do not each claim/consume the same token; the wrapper contributes a typed assignment/provenance edge, while direct ownership is recorded at the nearest actual token/child component.

**Worked exact mappings against the target RHS after the grammar migrations in [§6.5.3](G11-part-01-grammar-audit-and-current-admission.md#src-b0095):**

| Production ID | Exact RHS | Resulting `rhs_child_role_map` |
|---|---|---|
| `sd05.expression.radical.v1` | `("@radical", "Expression")` | `((1, radicand, 0),)` |
| `sd05.expression.indexed_radical.v1` | `("ScriptOperand", "@radical", "Expression")` | `((0, radical_index, 0), (2, radicand, 0))`; RHS index 1 is `radical_sign` marker |
| `sd05.chemistry.atom_count_subscript.v1` | `("ChemicalFormula", "ScriptOperand")` | `((0, chemical_formula, 0), (1, atom_count_script, 0))`; family resolver must assign the script operand to subscript, never superscript |
| `sd05.calculus.integral_bounds.v1` | `("@lower_marker", "Expression", "@upper_marker", "Expression")` | `((1, lower_limit, 0), (3, upper_limit, 0))` |
| `sd05.array.separated_entries.v1` | `("@open_paren", "Expression", "@comma", "Expression", "@close_paren")` | `((1, array_entry, 0), (3, array_entry, 1))` |
| `sd05.array.entry_tail.append.v1` | `("ArrayEntryTail", "@comma", "Expression")` | `((0, array_entry_list, 0), (2, array_entry, 1))` |
| `sd05.operator.application.v1` | `("@large_operator", "@lower_marker", "@open_brace", "Relation", "@close_brace", "@upper_marker", "Expression", "Expression")` | `((3, operator_body_relation, 0), (6, operator_upper_limit, 0), (7, operator_body, 0))` |
| `sd05.function.argument_list.pair.v1` | `("Expression", "@comma", "Expression")` | `((0, function_argument, 0), (2, function_argument, 1))` |

The examples are normative. The same procedure is applied to every semantic production in the 171-entry target manifest; the complete generated registry is validated against the exact source RHS at startup and in a test that compares every RHS position. A role summary that cannot be reconciled with the pinned source grammar is a design defect requiring this document to be corrected before implementation; it is not permission for the coding agent to improvise.

**Registry validation:** for every production, every RHS index is assigned exactly once to one of rhs_child_role_map, rhs_token_role_map or rhs_marker_role_map. No index may be duplicated or omitted. The validator checks that child entries point to nonterminals, token/marker entries point to terminals, and the referenced NotationStructureComponentRole/NotationMarkerRole exists. Any mismatch is a grammar-startup error. For productions not listed in the semantic maps, assign untyped_child[i], untyped_token[i] or untyped_marker[i]; such positions remain provenance-bearing but cannot satisfy a structural prerequisite or accepted semantic role.

All remaining current productions must still have a registry entry and complete child/token/marker maps. If no semantic role is defined, map nonterminal children to `untyped_child[i]`, terminal operands to `untyped_token[i]` and terminal markers to `untyped_marker[i]`; such positions preserve provenance but cannot satisfy a family structural prerequisite. The role-map test reconstructs the exact ordered RHS and rejects missing, duplicate, type-incompatible or out-of-range positions. Aliases retain the canonical production's maps only when their RHS and semantic meaning are identical; otherwise they require their own explicit maps.

<!-- SOURCE_BLOCK_END id="B0109" -->

<a id="src-b0110"></a>
<!-- SOURCE_BLOCK_START id="B0110" sha256="df18044b7566de5327a373829c228cc82810de4e40f2f314e696522ea137eeda" -->
#### 6.5.5 Exact production admission algorithm — replace prefix/family filters

The current `materialize_sd05_earley_result` admits public roots when **any** production ID in the materialized tree starts with a member of `_SD05_STRUCTURAL_PRODUCTION_PREFIXES`. It separately hardcodes physics-family and single-identifier filters. This allows component productions under broad prefixes to be treated as roots and makes new production behavior depend on string naming. Replace both prefix/family filters with the exact `SD05ProductionAdmission` registry.

**Call contract:** define `ParseAdmissionContext = Literal["document_root","geometry_component","operand_component"]`. Add required keyword-only `admission_context`, `parse_component_role`, `structure_component_role`, `parent_hypothesis_id` and `parent_production_id` to `parse_notation_tokens`, `parse_notation_tokens_earley` and `materialize_sd05_earley_result`.
- `document_root`: used by `build_notation_candidate_set` for ordinary owner-line parsing; both role fields and both parent IDs are `None`.
- `geometry_component`: used by `GeometrySeededParseRequest`; both exact `parse_component_role: ParseComponentRole` and `structure_component_role: NotationStructureComponentRole` are mandatory, as are parent production and hypothesis IDs. The registry's explicit role map must prove the mapping.
- `operand_component`: used only when a registered parent production explicitly requests a single lexical operand; both roles and parent production/hypothesis IDs are mandatory. A caller cannot self-declare this context.
Invalid context/role/parent combinations are configuration errors. Add `admission_context`, `parse_component_role`, `structure_component_role`, `parent_hypothesis_id`, `parent_production_id` and `admission_diagnostic_ids` to each `ParseAlternative` and `GrammarResult`; include them in deterministic result/candidate IDs so a root admitted as a geometry component or operand cannot be reused as a document root. Define `ProductionAdmissionDiagnostic` in `notation_grammar.py` with production/root ID, context, both requested roles, parent hypothesis/production IDs, disposition, prerequisite statuses, failed condition IDs, source IDs and reason codes. Remove `allow_single_atom_operands` from all parser/materializer signatures and all callers after migration; do not keep a compatibility boolean.

**Admission procedure for every materialized root:**
1. Collect the exact root production ID, all provenance/alias IDs, and every descendant production ID. Every ID must have one registry entry for the active grammar version; an unknown ID raises `GrammarAdmissionConfigurationError` and prevents candidate-set publication. Never silently skip an unregistered production.
2. Apply transparent wrappers using registry disposition `TRANSPARENT_WRAPPER`, not a separate ID set. A transparent wrapper must have exactly one child; flatten it using the current attribute merge rules (preserve child nonstandard profile/family and wrapper provenance/aliases). A non-single-child transparent wrapper is a grammar configuration error.
3. Classify the resulting root production itself, not any arbitrary descendant:
   - `STRUCTURAL_ROOT`: eligible as a public `document_root`; also eligible in `geometry_component` when the requested parent role/context allow-list matches.
   - `CONDITIONAL_ROOT`: retain in the candidate forest and emit a conditional alternative; run every named prerequisite/condition validator. `satisfied` allows structural resolution, `unknown` preserves unresolved evidence, and `violated` records a rejected alternative. Missing evidence is `unknown`, not proof of violation.
   - `STRUCTURAL_COMPONENT`: never a public `document_root`; eligible as a separately requested root only in `geometry_component` when the requested component role and parent IDs match its registry role map.
   - `CONDITIONAL_COMPONENT`: same root restriction as `STRUCTURAL_COMPONENT`, plus declared prerequisites must be satisfied before it can fulfill the requested role; unknown remains unresolved.
   - `LEXICAL_ONLY`: eligible as a separately requested root only in `operand_component` when the registered parent production's exact role map requests that lexical terminal. It is never a complete expression root.
   - `TRANSPARENT_WRAPPER`: must already have been flattened; it cannot independently satisfy a root/component request.
   Descendant productions are validated separately under the exact parent production's RHS role map, not against the public root context: a STRUCTURAL_COMPONENT/CONDITIONAL_COMPONENT may occur as a nested child only when the parent RHS declares its exact child position and role; a LEXICAL_ONLY terminal may occur only when the parent's token-role map requests it; a STRUCTURAL_ROOT/CONDITIONAL_ROOT may be nested only when the parent map declares a child_hypothesis role and its own prerequisites are satisfied/unknown as above. Thus a document_root parse of a Postfix script_cluster may contain ScriptOperandList and ScriptOperand structural-component descendants, but neither can be published as an independent document root. A child with role `untyped_child[i]` cannot satisfy a named structural role.
4. Validate exact RHS child-position-to-role mapping, source-token coverage, ordered child intervals, owner/page/coordinate identity and required marker references.
5. Attach a `ProductionAdmissionDiagnostic` to every retained or rejected alternative: root production ID, registry disposition, context, requested role, prerequisite IDs/statuses, failed condition IDs, source IDs and reason codes.
6. Apply public per-span alternative limits only after admission and structural deduplication. A rejected root remains in the SPPF/forest accounting; a component root remains available in the geometry request; neither is counted as a complete expression root.

**Move current hardcoded conditions into registry validators:**
- `sd05.physics_style.quantity_relation.v1`: the current `Relation` wrapper is not sufficient evidence. Require a complete exact PhysicsPatternRule match over the entire relation and its declared child roles; descendant family labels such as `quantities_units` or `vector_calculus` are supporting context only, never a classifier. The `F=ma` and `v²=u²+2as` rule records are `deferred_owner_adjudication`; validator returns `unknown` until PHY-01 is resolved. Quantity, vector, differential and uncertainty rules remain candidate-only or M3-gated until their own source-bound labels/structural prerequisites qualify.
- `sd05.lexical.identifier_alternative.v1`: a single-identifier `CONDITIONAL_ROOT` is admitted as a complete root only when the exact source token has `chemical_element_adjacent` or `chemical_sequence` terminal evidence. Otherwise it is rejected as a document root; it may still be admitted as a component when an exact parent role requests it.
- `sd05.primary.number.v1` and `sd05.primary.unit.v1`: lexical-only operands; only an explicit parent role or `operand_component` may admit them.
- All aliases are provenance only unless the registry explicitly declares semantic equivalence and identical RHS role mapping.

**Acceptance:** every one of the 171 target productions (150 current minus three replaced script productions, plus eight recursive array/system and sixteen script operand/list productions) has exactly one registry entry; permuting production declaration order does not change admission; a component-only parse cannot become a document root; unknown prerequisites remain candidates; invalid registry ID fails before any public result; transparent wrapper flattening preserves provenance and profile; physics/single-identifier behavior matches current positive/negative fixtures without prefix checks. Delete `_SD05_STRUCTURAL_PRODUCTION_PREFIXES` and `_EARLEY_TRANSPARENT_PRODUCTIONS` only after parity tests pass.

<!-- SOURCE_BLOCK_END id="B0110" -->

<a id="src-b0111"></a>
<!-- SOURCE_BLOCK_START id="B0111" sha256="41df21bffb11897d861149148d5abdb4fdce43334159e7a6cc46e5a0cc4f9845" -->
#### 6.5.6 Component-role admission matrix

Use the frozen `ParseComponentRole` enum defined in 5.9.2. Every `SD05ProductionAdmission` entry stores an explicit expanded `allowed_parse_component_roles` tuple. It may reference a role group in source, but the registry's validated runtime entry must contain the complete role tuple. No wildcard role.

A production whose LHS belongs to more than one semantic group receives the union of those groups' roles (for example, `Equation` is both expression-valued and relation-valued; `ChemicalFormula` is expression-valued and chemical-formula-valued). The union is materialized in the immutable registry entry and validated at startup.

| Root node-kind/nonterminal group | Allowed component roles |
|---|---|
| Expression-valued roots: `Expression`, `Equation`, `Definition`, `Constraint`, `Quantity`, `ChemicalFormula`, `ChemicalReaction`, `SetExpression`, `SetBuilder`, `SetRelation`, `QuantifiedExpression`, `VectorExpression`, `ArrayCandidate`, `SystemCandidate`, `SequenceCandidate`, `NaryExpression`, `FunctionComposition`, function application roots, `Radical`, `CalculusExpression`, `CalculusPrimary`, `LargeOperatorApplication`, `PhysicsPattern` | `general_expression`, `script_base`, `script_operand`, `fraction_numerator`, `fraction_denominator`, `radical_index`, `radicand`, `accent_base`, `operator_lower_limit`, `operator_upper_limit`, `operator_body`, `array_entry`, `function_argument`, `sequence_term`, `vector_operand`, `set_domain` |
| Relation-valued roots: `Relation`, `Equation`, `Definition`, `Constraint`, `SetRelation` | `general_relation`, `system_relation`, `set_predicate`, `operator_body` |
| `UnitExpression` | `unit_expression` |
| `ChemicalFormula` | `chemical_formula`, `general_expression` |
| `FormulaGroup` | `formula_group` |
| `ReactionSide` | `reaction_side` |
| `ChemicalReaction` | `reaction_side`, `reaction_condition`, `reaction_catalyst`, `general_expression` |
| `DifferentialTerm` | `general_expression`, `differential` |
| `DifferentialAttachment` | `differential` |
| `DifferentialAtom` | `differential_marker` |
| `ArgumentList` | `function_argument_list` |
| `ScriptOperand` | `script_operand` |
| `ScriptOperandList` | `script_operand_list`, `prescript_operand_list` |
| `ArrayEntryTail` | `array_entry_list` |
| `SystemRelationTail` | `system_relation_list` |
| `IntegralBounds` | `operator_bounds` |
| `IntegralBody` | `operator_body` |
| `IntegralOperator` | `operator_glyph` |

The registry applies both the production's disposition and this role matrix:
- `STRUCTURAL_ROOT`/`CONDITIONAL_ROOT` may be document roots; as geometry components they may serve only roles in the expanded allow-list.
- `STRUCTURAL_COMPONENT`/`CONDITIONAL_COMPONENT` may never be document roots; they may serve only roles in the expanded allow-list, with all prerequisites satisfied for conditional components.
- `LEXICAL_ONLY` is operand-only and requires an exact parent production role map; it cannot satisfy `general_expression`.
- `TRANSPARENT_WRAPPER` is flattened and cannot independently satisfy a role.

A component request whose root nonterminal does not match the role's declared nonterminal family is a configuration/grammar admission rejection, not a candidate. A semantically incompatible but syntactically valid expression root remains a candidate with a failed/unknown structural validator. This distinction prevents a valid expression from being dropped merely because its semantic role is uncertain.

Geometry-only marker observations use `NotationMarkerRole` and `NotationMarkerRoleReference` from 5.9.2; they are attached directly to a structural hypothesis and never sent through the parser or synthesized as grammar tokens.

**Request identity** includes both role enums, `admission_context`, parent hypothesis/production IDs, source token IDs, owner path, grammar/parser/materializer versions and policy digest. A parse cached for `fraction_numerator` cannot be reused as `operator_upper_limit` without revalidation under the new role; the underlying SPPF may be shared only when token lattice and grammar version are identical.

<!-- SOURCE_BLOCK_END id="B0111" -->
