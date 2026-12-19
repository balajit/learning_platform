<!-- GENERATED NAVIGATION METADATA: original source blocks follow with reversible markers. -->
# G11 part 1 — grammar audit and current admission

[Master index](../README.md)

Source content below is preserved as original blocks. Cross-reference links are mechanical and reversible; see `traceability/decomposition-manifest.json`.

## Included original sections

- §6.3 — 6.3 Grammar production audit — initial verified inventory
- §6.4 — 6.4 Grammar materialization correctness (G11/G12)
- §6.4.1 — 6.4.1 Exact materializer result and diagnostic changes
- §6.5 — 6.5 Production admission, semantic preservation and coverage (G11/G12)
- §6.5.2 — 6.5.2 Structural prerequisite validators — exact current inventory
- §6.5.3 — 6.5.3 Terminal vocabulary and geometry-only composite coverage

## Original source blocks

<a id="src-b0089"></a>
<!-- SOURCE_BLOCK_START id="B0089" sha256="03690fca4e029b7221c06ab3a73a4bc7bee377ad9c38f03298a711eae195d27a" -->
### 6.3 Grammar production audit — initial verified inventory

notation_grammar.py declares grammar sd05-compositional-1.18, conventions sd05-conventions-1.13 and parser bounded-earley-sppf-1.6. Existing grammar is source-agnostic; do not encode page geometry as lexical certainty. The exact 150-production source manifest (IDs, LHS/RHS, node kind/family, profile IDs and source attributes) is reconciled in [§6.5.1](G11-part-02-target-grammar-manifest.md#src-b0093). This audit is not a regex-only ID count; it uses balanced `GrammarProduction(...)` call boundaries and compares every declaration field recorded there. The 150 source IDs are all unique; the remaining semantic-admission, alias/prerequisite, context and component-role decisions are specified in [§§6.5.2–6.5.6](../traceability/section-mapping.md#xref-229bba27acb5e433):

- `sd05.content.relation.v1`
- `sd05.content.expression.v1`
- `sd05.content.differential_term.v1`
- `sd05.calculus.integral_application.content.v1`
- `sd05.content.chemical_reaction.v1`
- `sd05.content.set_builder.v1`
- `sd05.content.vector.v1`
- `sd05.content.array.v1`
- `sd05.content.system.v1`
- `sd05.content.sequence.v1`
- `sd05.expression.additive.v1`
- `sd05.expression.quantity.v1`
- `sd05.expression.chemical.v1`
- `sd05.expression.set.v1`
- `sd05.expression.vector.v1`
- `sd05.expression.array.v1`
- `sd05.expression.radical_expression.v1`
- `sd05.expression.function_composition.v1`
- `sd05.relation.binary.v1`
- `sd05.relation.chain.left.v1`
- `sd05.relation.chain.right.v1`
- `sd05.expression.additive.binary.v1`
- `sd05.expression.additive.binary.right.v1`
- `sd05.expression.additive.term.v1`
- `sd05.expression.multiplicative.v1`
- `sd05.expression.multiplicative.division.right.v1`
- `sd05.expression.juxtaposition.standard.v1`
- `sd05.expression.juxtaposition.v1`
- `sd05.expression.multiplicative.power.v1`
- `sd05.expression.power.v1`
- `sd05.expression.power.unary.v1`
- `sd05.expression.power.unary_tighter.v1`
- `sd05.expression.unary.v1`
- `sd05.expression.unary.postfix.v1`
- `sd05.expression.unary.tight_prefix.v1`
- `sd05.expression.script_attachment.v1`
- `sd05.expression.script_attachment.unary.v1`
- `sd05.expression.postfix.primary.v1`
- `sd05.primary.number.v1`
- `sd05.lexical.identifier_alternative.v1`
- `sd05.primary.unit.v1`
- `sd05.function.application.v1`
- `sd05.function.application.ambiguous.v1`
- `sd05.expression.grouped.v1`
- `sd05.expression.grouped.bracket.v1`
- `sd05.expression.primary.quantity.v1`
- `sd05.expression.primary.chemistry.v1`
- `sd05.expression.primary.calculus.v1`
- `sd05.expression.primary.vector.v1`
- `sd05.expression.primary.set.v1`
- `sd05.expression.primary.array.v1`
- `sd05.expression.primary.radical.v1`
- `sd05.expression.primary.composition.v1`
- `sd05.expression.adjacent.identifier.v1`
- `sd05.expression.adjacent.number.v1`
- `sd05.expression.adjacent.unit.v1`
- `sd05.expression.adjacent.element.v1`
- `sd05.function.application.adjacent_factor.v1`
- `sd05.quantity.numeric_unit.v1`
- `sd05.quantity.numeric_unit_expression.v1`
- `sd05.quantity.measured_value_uncertainty.v1`
- `sd05.quantity.unit_atom.v1`
- `sd05.quantity.unit_product.v1`
- `sd05.quantity.unit_power.v1`
- `sd05.chemistry.element.v1`
- `sd05.chemistry.element_sequence.v1`
- `sd05.chemistry.formula.group.v1`
- `sd05.chemistry.formula_group.composition.v1`
- `sd05.chemistry.formula_group.parenthesis.v1`
- `sd05.chemistry.formula_group.bracket.v1`
- `sd05.chemistry.formula_group.multiplier.v1`
- `sd05.chemistry.formula_composition.v1`
- `sd05.chemistry.atom_count_subscript.v1`
- `sd05.chemistry.reaction_side.species.v1`
- `sd05.chemistry.reaction_side.composition.v1`
- `sd05.chemistry.reaction_arrow.v1`
- `sd05.sets_logic.binary.v1`
- `sd05.sets_logic.set_builder.v1`
- `sd05.calculus.integral_application.v1`
- `sd05.calculus.integral_operator.v1`
- `sd05.calculus.integral_bounds.v1`
- `sd05.calculus.integral_body.v1`
- `sd05.calculus.differential_attachment.v1`
- `sd05.calculus.integral_application.indefinite.v1`
- `sd05.calculus.integral_application.open.v1`
- `sd05.operator.incomplete_body.v1`
- `sd05.calculus.derivative_ratio.v1`
- `sd05.vector_calculus.operator_application.v1`
- `sd05.array.separated_entries.v1`
- `sd05.array.separated_entries.bracket.v1`
- `sd05.system.comma_separated_relations.v1`
- `sd05.function.composition.v1`
- `sd05.sequence.ellipsis.v1`
- `sd05.expression.radical.v1`
- `sd05.expression.indexed_radical.v1`
- `sd05.function.power_application.v1`
- `sd05.content.physics_style_pattern.v1`
- `sd05.physics_style.quantity_relation.v1`
- `sd05.physics_style.F_ma.v1`
- `sd05.physics_style.v_squared_relation.v1`
- `sd05.content.equation.v1`
- `sd05.content.definition.v1`
- `sd05.content.constraint.v1`
- `sd05.content.large_operator.v1`
- `sd05.content.nary.v1`
- `sd05.expression.large_operator.v1`
- `sd05.expression.nary.v1`
- `sd05.equation.equality.v1`
- `sd05.definition.assignment.v1`
- `sd05.constraint.relation.v1`
- `sd05.sets_logic.relation.v1`
- `sd05.content.set_relation.v1`
- `sd05.sets_logic.quantifier.v1`
- `sd05.content.quantifier.v1`
- `sd05.geometry.angle_prefix.v1`
- `sd05.expression.subscript_candidate.v1`
- `sd05.expression.nary.sequence.v1`
- `sd05.expression.nary.pair.v1`
- `sd05.system.comma_separated_relations.unbraced.v1`
- `sd05.operator.large.v1`
- `sd05.operator.application.v1`
- `sd05.operator.application.simple.v1`
- `sd05.quantity.unit_operation.v1`
- `sd05.chemistry.charge_candidate.v1`
- `sd05.chemistry.isotope_prefix.v1`
- `sd05.chemistry.phase_marker.v1`
- `sd05.chemistry.stoichiometric_coefficient.v1`
- `sd05.chemistry.formula_composition.unpositioned.v1`
- `sd05.chemistry.formula_composition.unpositioned_suffix.v1`
- `sd05.calculus.differential_atom.v1`
- `sd05.calculus.differential_term.v1`
- `sd05.calculus.derivative_ratio.expanded.v1`
- `sd05.expression.function_power.script.v1`
- `sd05.expression.function_power.spaced.v1`
- `sd05.function.large_operator.application.v1`
- `sd05.function.argument_list.single.v1`
- `sd05.function.argument_list.pair.v1`
- `sd05.function.argument_list.nary.v1`
- `sd05.chemistry.reaction_side.species_coefficient.v1`
- `sd05.expression.function_power.script_argument.v1`
- `sd05.sequence.parenthesized_ellipsis.v1`
- `sd05.quantity.unit_juxtaposition.v1`
- `sd05.quantity.unit_juxtaposition.spaced.v1`
- `sd05.calculus.derivative_ratio.differentials.v1`
- `sd05.operator.large.postfix.v1`
- `sd05.expression.adjacent.grouped.v1`
- `sd05.function.application.adjacent.v1`
- `sd05.primary.integral_operator.v1`
- `sd05.primary.large_operator.v1`
- `sd05.expression.multiplicative.division.single_letter_product.v1`

Verified examples and required changes:

| Existing production | Limitation of this production | Proposed extension |
|---|---|---|
| sd05.expression.script_attachment.v1 | Primary followed by one script terminal | Recursive role-labelled attachment from geometry hypotheses; preserve original lexical production |
| sd05.expression.indexed_radical.v1 | Script, radical, expression; structural prerequisite exists | Bind index and radicand to independently enumerated child hypotheses, not entire remaining line |
| sd05.array.separated_entries.v1 and bracket.v1 | Exactly two comma-separated expressions | Preserve tuple alternative; add recursive row/cell list productions for arbitrary bounded dimensions |
| sd05.system.comma_separated_relations.v1 | Exactly two relations | Add recursive relation list and geometry-backed row membership |
| sd05.calculus.integral_bounds.v1 | Explicit lower then upper markers | Accept independent optional geometry-backed upper/lower roles without fabricating marker observations |
| sd05.chemistry.atom_count_subscript.v1 | Script terminal requires structural prerequisite | Keep chemistry versus algebra alternatives; require matching child attachment, not just any script in region |

Proposed geometry-backed grammar interface: add an optional structural lattice input to the existing parse entry point, carrying immutable hypothesis ID, role-labelled child parse-root IDs, leaf token IDs and source scope. Never synthesize a source-addressed glyph for a missing delimiter or marker. For a nested fraction, parse each numerator/denominator child independently and reference its packed root; do not flatten child alternatives into an arbitrary provider-line sequence. A structure with no complete child parse remains unresolved, not discarded. Preserve ordinary lexical parsing for the same region. Exact lattice edge and materializer modifications remain gated on inspecting their validators and production-specific materialization; this inventory alone does not prove end-to-end grammar coverage.

Adversarial cases: 3×2 matrix versus two independent triples; radical followed by unrelated additive term; x raised 2 versus degree/prime annotation; integral with only lower limit; chemistry H₂ versus indexed variable; nested fraction with unresolved denominator. Require packed alternatives, exact source leaf accounting and explicit budget exhaustion. Existing grammar limits include 64 parse alternatives, 20,000 materialization combinations, 64 nesting depth, 20,000 production steps, 256 region tokens, 8 lexical alternatives, 64 token-text length, 32 alternatives/state, 64 alternatives/node, 100,000 chart states and 100,000 forest nodes. These are resource limits, not mathematical impossibility rules.

<!-- SOURCE_BLOCK_END id="B0089" -->

<a id="src-b0090"></a>
<!-- SOURCE_BLOCK_START id="B0090" sha256="4742a8170f2b4d0a419c61f61160685a7b380c4c1fbea8be93ddd64b5afa934f" -->
### 6.4 Grammar materialization correctness (G11/G12)

Verified in specialists/notation_grammar.py, materialize_sd05_earley_result, lines 662–850: expand checks depth > max_nesting_depth before consulting memo[node_id]; child expansion increments depth; active cycles and missing nodes return empty. Consequently cache results depend on remaining depth and active ancestors. An empty result is not necessarily proof of no derivation.

**Required implementation:** retain the existing SPPF and ParseNode contracts. Replace the local memo key with (node_id, max_nesting_depth - depth). Cache only completed expansions independent of active-ancestor exclusions. Internally return an expansion record containing alternatives, complete flag and reason set (DEPTH_LIMIT, WORK_LIMIT, ACTIVE_CYCLE, INVALID_FOREST_REFERENCE). Propagate child incompleteness even when another child or packed alternative succeeds. Do not cache incomplete expansions. Keep active keyed by node ID, not depth. Remove active entries in finally. Missing child references are invalid forest evidence, not a grammatical rejection. A cycle is not silently treated as absence of a derivation; preserve the forest and report incomplete projection. Existing global combination budget remains global across cache keys; count every examined combination once per actual examination, not cache hit. Add `MAX_MATERIALIZATION_EXPANSION_ATTEMPTS=100,000` per parse result (engineering resource cap, not an empirical threshold); count each uncached node expansion attempt before lookup/validation, including missing references and cycle encounters. Expose limit and actual count in diagnostics. The existing `MAX_MATERIALIZATION_COMBINATIONS=20,000` remains a separate global derivation-combination cap. Exhaustion stops expansion, retains already emitted alternatives and marks projection incomplete.

**Worked regression:** max depth 3, root depth 0; shared node S has child T with child terminal U. At S depth 2, U depth 4 is inadmissible; at S depth 1, U depth 3 is admissible. Run both visitation orders; the shallow path must retain its AST and the deep path must never emit an AST beyond depth 3. Test an active cycle S→T→S with an independent terminal alternative at S; retain the terminal alternative and report cycle incompleteness. Test a missing child ID, work exhaustion, and a repeated completed expansion at equal remaining depth. Assert diagnostics and unchanged SPPF identity, not just AST count.

**Grammar contract:** GrammarProduction rejects empty RHS. Implement nonempty recursive list productions with a singleton base and recursive extension; optional roles use distinct nonempty productions, not epsilon. Every recursive structural extension must consume additional source leaves or be a finite acyclic wrapper. Do not introduce synthetic source tokens for structural markers. **Version identities:** keep `PARSER_VERSION="bounded-earley-sppf-1.6"` because the Earley chart/SPPF algorithm is unchanged; bump `specialists/notation_grammar.py::GRAMMAR_VERSION` to `sd05-compositional-1.19` for production/admission changes; add `MATERIALIZER_VERSION="sd05-materializer-2.0"` for depth-aware expansion, admission and diagnostic semantics. Include all three versions in `GrammarResult`, candidate-set identity, enumeration report and producer-version provenance. No compatibility adapter.

**Adversarial acceptance:** depth-aware memoization alone is insufficient when active cycles or global work exhaustion affect results. Incomplete expansion must never establish unique semantics. Existing production-prefix and family filters in materialize_sd05_earley_result require explicit admission tests for each new structural production and its transparent wrappers; a recognized packed derivation that is not publicly projected must remain distinguishable from grammar rejection. Keep public projection bounds separate from forest completeness. Exact production admission matrix remains the next audit item.

<!-- SOURCE_BLOCK_END id="B0090" -->

<a id="src-b0091"></a>
<!-- SOURCE_BLOCK_START id="B0091" sha256="77abc15907c96e7e32376cc50eb5114d36bd086ca042dafc55e826a12129c6d4" -->
#### 6.4.1 Exact materializer result and diagnostic changes

Current `MaterializationDiagnostics` has `packed_nodes_expanded`, `derivation_combinations_examined`, `ast_alternatives_emitted`, `alternatives_truncated` and per-production counts. Current `GrammarResult` exposes one `limit_name/limit_value`, plus separate Earley and partial-projection limit fields. This loses simultaneous limit causes and does not expose depth-dependent expansion incompleteness.

Add:
- Internal frozen `ExpansionResult(alternatives, complete, reason_codes, omitted_packed_alternative_ids)`.
- Internal memo key `(node_id, remaining_depth)`; cache only `complete=True` results. A cache hit is valid only for the same remaining depth and complete result.
- `MaterializationDiagnostics.expansion_attempts`, `expansion_cache_hits`, `frontier_probes`, `active_cycle_encounters`, `invalid_forest_references`, `depth_truncated_expansions`, `work_truncated_expansions`, and stable sorted `incomplete_node_ids`. Keep existing counters and per-production metrics.
- `GrammarResult.limit_events`: ordered immutable entries `(stage, limit_name, limit_value, attempted_count, scope/root ID, last_examined_key, reason)`. Replace the single `limit_name/limit_value` fields; bump the grammar result schema and update every consumer/test atomically. No compatibility summary or legacy adapter.
- `ParseAlternative` root admission diagnostics: exact production IDs, admission context, disposition, failed condition IDs and prerequisite evidence IDs. A parse alternative that is in the SPPF but rejected from public projection must have a diagnosable reason; do not silently omit it.

**Budget accounting detail:** `derivation_combinations_examined` counts combinations actually evaluated. The existing post-budget iterator probe consumes one look-ahead combination only to determine whether pending work exists; count it separately as `frontier_probes` and record its stable packed-production/root key. It must not be reported as an evaluated combination. If the probe finds no next item, no work-limit event is emitted. If it finds one, record the unprocessed frontier and mark incomplete. No further iterator advancement is allowed after that probe.

**Memo lookup ordering — required correction from the current source:** the current expand() checks the global materialization_work_limit flag before consulting memo[node_id]. That means a previously completed shared subtree is returned as empty after an unrelated branch exhausts the global budget, even though reusing the cached subtree performs no new expansion. The replacement algorithm must use this exact order:

1. Validate depth first. If depth exceeds max_nesting_depth, return an incomplete DEPTH_LIMIT result for this invocation; do not consult a cache entry produced with a different remaining depth.
2. Compute remaining_depth = max_nesting_depth - depth and look up (node_id, remaining_depth). Return a cached result only when it is complete and independent of active-ancestor exclusions. A complete cache hit is allowed even after a global work/combination budget has been exhausted because it performs no new expansion or combination evaluation.
3. For an uncached invocation, increment expansion_attempts exactly once before active-cycle or forest-reference validation. If the expansion-attempt budget is exceeded, return an incomplete WORK_LIMIT result; do not cache it. This charges missing references and active-cycle encounters as attempts, while cache hits do not increment the counter.
4. If node_id is already active, increment active_cycle_encounters and return an incomplete ACTIVE_CYCLE result. Do not cache it.
5. Add node_id to active, validate the forest node, and expand its packed alternatives. The derivation-combination budget is checked only immediately before evaluating each packed-child tuple; if exhausted, stop evaluating new tuples, retain alternatives already produced for this invocation, mark the ExpansionResult incomplete with WORK_LIMIT and the exact frontier, and remove node_id in a finally block. A combination-budget exhaustion does not prevent entering a node or reusing a completed child cache when no new tuple evaluation is needed.
6. Cache only a complete ExpansionResult under (node_id, remaining_depth). An incomplete result may contain successful alternatives for the current caller, but it is never reusable as a complete subtree.

The derivation-combination budget is separate from the expansion-attempt budget. A cached child hit does not increment either counter. A combination is charged immediately before its packed-child tuple is evaluated; the one-item frontier probe is charged only to frontier_probes. If the global combination budget is exhausted while expanding a parent, previously completed child alternatives remain available to that invocation, but the parent returns complete=false and cannot be emitted as a complete root. This rule prevents both cache-dependent loss of evidence and a false complete parse. Add a regression with two roots sharing S: the first expands S completely, another branch exhausts the global combination budget, and the second root reuses S but is still marked incomplete if it requires a new parent combination. Also assert that the cached S expansion is not discarded or re-expanded.

**Exception safety:** wrap every `active.add(node_id)` with `try/finally: active.remove(node_id)`. Missing node IDs and active cycles create explicit incomplete reasons; neither is converted to a clean empty parse. Preserve all alternatives from successful sibling packed derivations while marking the containing expansion incomplete if any admissible derivation was truncated. This is required so an independently valid alternative survives a separate cyclic/depth-limited alternative without a false completeness claim.

**Regression assertion:** a root with (1) one complete terminal alternative and (2) one cyclic child alternative returns the terminal AST, reports `ACTIVE_CYCLE`, has `complete=false`, and is not memoized as complete. A later shallower root that reaches the shared subtree may still materialize it. Repeat for depth truncation and work truncation. Validate all diagnostics are stable under permutation of packed alternatives after deterministic ordering.

<!-- SOURCE_BLOCK_END id="B0091" -->

<a id="src-b0092"></a>
<!-- SOURCE_BLOCK_START id="B0092" sha256="b9771ffaa18b4daf198cf31ef75c666d80c2ba3744bc2c65bbcdefa56c7609b6" -->
### 6.5 Production admission, semantic preservation and coverage (G11/G12)

**Verified inventory:** `notation_earley.py` declares 150 distinct `GrammarProduction.production_id` values (150 unique in the current branch). The grammar engine is CFG-only, rejects epsilon RHS, and carries `node_kind`, `family`, `profile_id`, attributes and production IDs into packed alternatives. `notation_grammar.py` then projects SPPF nodes into AST alternatives and applies a second admission gate.

**Current admission gate (verified):** `_SD05_STRUCTURAL_PRODUCTION_PREFIXES` is a tuple of string prefixes. A materialized root is dropped unless at least one production ID in its tree starts with an admitted prefix. `allow_single_atom_operands` conditionally admits three additional prefixes. Further special cases reject a one-token identifier unless chemical terminal evidence exists, and reject `sd05.physics_style.quantity_relation.v1` unless the tree families contain `quantities_units` or `vector_calculus`. Root alternatives are then deduplicated by profile plus structural tree signature and capped per (start,end,ordered token IDs). This is not a complete semantic admission contract: an unrecognized new production can parse successfully and disappear during projection without a production-specific rejection reason.

**Required replacement:** introduce a declarative, immutable `SD05ProductionAdmission` registry adjacent to the current prefix tuple in `notation_grammar.py`. Each entry is keyed by exact production ID and declares:
- disposition: `STRUCTURAL_ROOT`, `STRUCTURAL_COMPONENT`, `TRANSPARENT_WRAPPER`, `LEXICAL_ONLY`, `CONDITIONAL_ROOT`, or `CONDITIONAL_COMPONENT`;
- expected `node_kind` and family labels;
- optional named condition (for example `chemical_single_atom`, `physics_quantity_bearing`);
- whether it may independently establish a public root or only contribute provenance beneath another root;
- grammar version introduced and test fixture ID.

Build the effective root evidence from all production IDs on the materialized tree, not from a prefix string. A tree is projectable only if it contains at least one registered `STRUCTURAL_ROOT` or a satisfied `CONDITIONAL_ROOT`; wrappers preserve the root and provenance but never establish a root by themselves; lexical-only productions never establish a semantic root. If a tree contains an unknown production ID, retain it in SPPF diagnostics and report `UNREGISTERED_PRODUCTION`; do not silently convert it to “no parse”. A conditional rejection reports its condition and evidence IDs. Existing one-token chemistry and physics conditions become named, tested conditions, not scattered inline branches. Keep profile and family compatibility checks separate from root admission.

**Initial classification of the existing 150 IDs (implementation task):**
- Structural grammar/root families: `sd05.relation.*`, `sd05.equation.*`, `sd05.definition.*`, `sd05.constraint.*`, `sd05.sets_logic.*`, `sd05.geometry.angle_prefix.v1`, `sd05.operator.*`, `sd05.calculus.*`, `sd05.vector_calculus.*`, `sd05.array.*`, `sd05.system.*`, `sd05.sequence.*`, `sd05.function.composition.v1`, `sd05.function.application*.v1`, `sd05.function.power_application.v1`, `sd05.expression.function_power.*`, `sd05.expression.radical*.v1`, `sd05.expression.script_attachment*.v1`, `sd05.expression.subscript_candidate.v1`, `sd05.expression.nary.*`, `sd05.physics_style.*`, and the chemistry composition/reaction productions. These are not all equivalent: e.g. lexical chemistry elements are lexical evidence, while formula composition and reaction productions are structural roots. The exact registry must classify each ID individually.
- Transparent wrappers currently declared by `_EARLEY_TRANSPARENT_PRODUCTIONS`: Content wrappers and precedence/pass-through wrappers such as `sd05.content.relation.v1`, `sd05.content.expression.v1`, `sd05.expression.additive.v1`, `sd05.expression.multiplicative.power.v1`, `sd05.expression.power.unary.v1`, `sd05.expression.unary.postfix.v1`, `sd05.expression.postfix.primary.v1`, and the `sd05.expression.primary.*` wrappers. Preserve this existing explicit set and require every new wrapper to be registered here or explicitly materialized as a semantic node. Do not classify wrappers as root-producing merely because their prefix matches a structural family.
- Lexical-only / operand productions include `sd05.primary.number.v1`, `sd05.primary.unit.v1`, `sd05.expression.adjacent.*`, `sd05.expression.adjacent.grouped.v1`, and `sd05.chemistry.element.v1` when used as a leaf. Their presence supports a parent interpretation but does not by itself prove a complete mathematical structure. The current `allow_single_atom_operands` flag is removed as part of the admission-context migration; replace it with explicit `operand_component` plus an exact parent role.

**Coverage gaps verified from the current production list:**
1. Fractions have no dedicated fraction production ID. Division is represented by generic multiplicative productions (`sd05.expression.multiplicative.v1`, `sd05.expression.multiplicative.division.right.v1`, and aliases/precedence variants); fraction interpretation is therefore currently supplied by geometry relationship resolution, not a fraction-specific grammar production. Do not create a competing fraction parser. Keep division syntax alternatives and geometry fraction hypotheses together in the joint reconstruction graph; semantic fraction selection must retain unresolved division alternatives.
2. Arrays have only two-entry parenthesis and bracket productions (`sd05.array.separated_entries.v1`, `.bracket.v1`). Add bounded recursive entry/row productions only after the lexical layer proves the row/column separators and source tokens. Use nonempty base production for one entry and recursive extension that consumes a separator plus another expression/row; no epsilon. Keep the current two-entry productions as explicit two-entry cases; recursive productions cover three or more. Normalize both forms through the same ordered role map before merging structural hypotheses, while retaining distinct production provenance.
3. Systems have only a two-relation braced production and an unbraced two-relation production with structural prerequisite `sd07.system_membership`. Add a bounded recursive relation-list production with a two-relation minimum, preserving braces/unbraced context and requiring the existing system-membership qualification. Do not interpret arbitrary comma-separated relations as a system without that evidence.
4. `ArgumentList` already has single, pair and recursive n-ary productions. Reuse this established pattern for array rows and system relations; do not create a generic universal list nonterminal that erases family-specific separators and membership semantics.
5. Scripts currently have one-run postfix `@script` and one lower-marker production, with no general pre-script or multi-run list. Replace the three single-run productions with the 16 `ScriptOperand`/`ScriptOperandList`/Postfix productions in 6.5.3.4. Geometry/policy assigns upper/lower/pre/post roles; generic `@script` alone never proves superscript/subscript semantics or prescript ordering.
6. Radical grammar has `sd05.expression.radical.v1` and indexed radical, whose RHS changes to `ScriptOperand @radical Expression`; the latter carries `sd06.script_attachment+sd07.radical_scope` prerequisite. Do not relax this prerequisite. Index and radicand must be independently addressable child parses with explicit role labels and evidence.
7. Integral bounds have `@lower_marker Expression @upper_marker Expression` and the large-operator family; keep both bounds and body as separate children. Incomplete-body production is not proof that the integral body was recognized.
8. Accent/vector notation has no dedicated accent production in the inspected 150-ID inventory. Add a grammar production only when an accent token/shape has a typed lexical edge and a geometry candidate with an explicit accent role; otherwise retain the vector/accent hypothesis as unresolved geometry evidence.

**Required migration tests:** enumerate all current `SD05_GRAMMAR_PRODUCTIONS` and assert exactly one admission-registry entry per ID, no duplicate IDs, no unregistered IDs, valid node_kind/family expectations, and wrapper classification consistent with `_EARLEY_TRANSPARENT_PRODUCTIONS`. For every new production, test (a) parser recognizes it, (b) materializer retains it, (c) public admission returns the intended status, (d) production IDs and aliases survive provenance merging, (e) semantic alternatives remain distinct when meaning-bearing attributes differ, and (f) an unsupported or condition-failing tree is diagnosable. Golden tests must compare old and new alternatives for all existing fixtures before removing the three replaced productions; then update grammar/result versions and all callers/tests atomically. Do not retain the replaced productions as compatibility paths.

**Adversarial issue:** prefix matching is both over-inclusive and under-specified. It can admit a leaf/operand production as if it were a semantic root, and a new valid production outside the tuple is silently discarded. Exact per-ID classification closes both paths. Do not remove the prefix tuple until the registry has 150/150 coverage and fixture parity is demonstrated. The registry migration is a parser-projection change and must bump `GRAMMAR_VERSION` and the artifact/reconstruction version wherever those versions participate in persisted identity.

<!-- SOURCE_BLOCK_END id="B0092" -->

<a id="src-b0094"></a>
<!-- SOURCE_BLOCK_START id="B0094" sha256="f1159b442420e85f9a3a5b618fb60a0522312698d8bbc202d5fd023fab9cb6a3" -->
#### 6.5.2 Structural prerequisite validators — exact current inventory

A source audit found that the 150 current grammar productions carry only a subset of the structural prerequisite metadata needed by generalized math handling; `notation_candidates.py` copies present strings from the SPPF into `NotationCandidate.structural_prerequisites`. `notation_resolver.py`, `notation_relationships.py`, `notation_reconstruction.py` and `notation_claims.py` do not currently implement validators for these prerequisite IDs; claims code only propagates the strings. Therefore current prerequisite fields are declarative metadata, not proof that SD-06/SD-07 geometry has been satisfied. The table below is the **target prerequisite manifest**: add the specified missing attributes to existing productions and the 24 new structural productions (eight recursive array/system and sixteen script operand/list productions). Register production-declared prerequisites in `SD05ProductionAdmission`; register role-level validators in the same structural-prerequisite registry keyed by `(structure_kind, component_role)` rather than pretending they are grammar productions. Owner-adjudication gates such as `m2.phy01.pattern_adjudication` are conditional admission requirements, not geometric validators.

**Required metadata additions to existing grammar declarations (same production IDs; grammar version increments to 1.19):**
- Remove `sd05.expression.script_attachment.v1`, `.unary.v1` and `sd05.expression.subscript_candidate.v1`; the eight replacement postfix/prescript/both-list productions in 6.5.3.4 (including the two anchored prescript roots) each declare `("structural_prerequisite", "sd06.script_attachment")`. The five `ScriptOperand` productions and two `ScriptOperandList` productions are component-only and carry no attachment prerequisite themselves.
- Add `("structural_prerequisite", "sd07.radical_scope")` to `sd05.expression.radical.v1`. Keep the indexed-radical production's composite prerequisite and evaluate its two constituent validators independently.
- Change `sd05.chemistry.atom_count_subscript.v1` prerequisite to `sd06.script_attachment+sd06.chemical_atom_count_attachment`; both validators must pass independently, and the script policy must assign the operand to `subscript`.
- Add `("structural_prerequisite", "sd07.system_membership")` to the existing braced `sd05.system.comma_separated_relations.v1`; the unbraced production already declares it.
- Keep existing `sd06.script_attachment`, `sd06.chemical_*`, `sd06.sd07.operator_limits`, `sd07.array_membership` and `sd07.sequence_structure` metadata. Add `m2.phy01.pattern_adjudication` only to `sd05.physics_style.F_ma.v1` and `sd05.physics_style.v_squared_relation.v1`; the Content and broad quantity-relation wrappers inherit the exact rule's admission_state and must not override it. The registry is authoritative and must match the production attributes exactly after the version bump; duplicate or contradictory declarations fail grammar startup validation.

Implement the validators as pure functions in the existing `specialists/notation_resolver.py` and call them from the existing `resolve_notation_candidates` flow. Do not add separate SD06/SD07 pipeline stages or a second resolver.

| Prerequisite ID | Exact productions declaring it | Validator contract and required evidence |
|---|---|---|
| `sd06.chemical_group_multiplier_attachment` | `sd05.chemistry.formula_group.multiplier.v1` | FormulaGroup has a complete child formula and exact following numeric token; token belongs to same owner/formula scope; source order and bracket/group closure are valid. Return unknown if chemical family evidence is missing; never interpret arbitrary parenthesized math followed by a number as a chemical multiplier. |
| `sd06.script_attachment` | `sd05.expression.script_attachment.postfix_list.v1`, `.prescript_list.v1`, `.both_lists.v1`, `.unary_postfix_list.v1`, `.unary_prescript_list.v1`, `.unary_both_lists.v1`, `sd05.expression.script_attachment.prescript_anchor.v1`, `sd05.expression.script_attachment.prescript_anchor_both.v1`, `sd05.chemistry.atom_count_subscript.v1`, `sd05.expression.indexed_radical.v1` | One direct base reference and 1–64 source-addressed script operands (the 64 limit is the explicit resource cap in [§6.5.3.4](G06-part-01-script-grammar-and-geometry.md#src-b0099)). The base reference is selected only by the production's exact role map: Primary/Unary child for script_cluster; ChemicalFormula child for atom_count_subscript; radical_sign marker for indexed_radical. Each operand is either a Unicode `@script` run or an explicit upper/lower marker plus a complete Postfix child when unbraced, or a complete Expression child enclosed by explicit brace markers when braced. The empty PrescriptAnchor is two delimiter-marker references, not an operand. Preserve exact token lineage and same canonical owner. The containing Postfix RHS list supplies `script_side` (`pre` or `post`) and the exact ordered RHS/source-token sequence supplies the base/list relation: post means base precedes the operand list; pre means operand list precedes base; both means the base is between the two lists. Require exact owner equality and a complete source-order relation in that direction; do not use provider index equality across RAWDICT/texttrace streams. Explicit `@upper_marker`/`@lower_marker` establishes `vertical_role` from the source token, recorded as marker role `script_upper_marker`/`script_lower_marker`; a UnicodeScriptDirectionEvidence record with direction=upper/lower establishes it under [§6.5.3.7](G06-part-01-script-grammar-and-geometry.md#src-b0102). These two cases need no numeric geometry threshold to establish vertical role. Generic `@script` alone has `vertical_role=unknown`; only a separately qualified geometry policy may classify it, and M1-B is currently deferred, so it remains unresolved in M2. For `script_cluster` roots only, map `(post, upper)` to `superscript`, `(post, lower)` to `subscript`, `(pre, upper)` to `prescript_superscript`, and `(pre, lower)` to `prescript_subscript`. Unknown or conflicting axes remain unresolved. Family-specific parent productions override those generic script-cluster labels: for `sd05.expression.indexed_radical.v1`, the ScriptOperand must be `upper` and precede the radical_sign marker, and its component role is `radical_index` (not `prescript_superscript`); otherwise the radical-index role is unknown. For `sd05.chemistry.atom_count_subscript.v1`, the ScriptOperand must be `lower` and follow the ChemicalFormula child, and its component role is `atom_count_script` (not generic `subscript`); otherwise atom-count attachment is unknown. Geometry may add measurements/evidence but cannot override explicit marker direction or Unicode role. A generic `@script`, raw nonzero offset or nearest-base result is insufficient. |
| `sd06.sd07.operator_limits` | `sd05.calculus.integral_bounds.v1`, `sd05.operator.large.v1`, `sd05.operator.application.v1`, `sd05.operator.large.postfix.v1` | Validate exactly the limit roles declared by the production's RHS role map; do not synthesize a missing lower/upper role. `integral_bounds` and `operator.large` are bounds components (lower+upper, no body); `operator.large.postfix` is an upper-only component; `operator.application` must bind its declared lower limit, body relation, upper limit and operator body. A complete integral application additionally requires the existing operator/body/differential child roles. Check operator-relative alignment, owner and scope; display/inline mode is unknown unless source evidence exists. A bounds-only/incomplete-body production remains a component hypothesis, not a complete integral. |
| `sd07.array_membership` | `sd05.array.separated_entries.v1`, `sd05.array.separated_entries.bracket.v1`, `sd05.array.separated_entries.recursive.v1`, `sd05.array.separated_entries.bracket_recursive.v1` | Exact opening/closing delimiters, separators, at least two complete entry parses, row/column membership hypotheses and common owner. For a matrix require at least two rows and two columns with equal cell count; preserve ragged arrays separately. Distinguish tuple from array/matrix; a two-item comma group alone is not matrix proof. |
| `sd07.radical_scope` | `sd05.expression.radical.v1`, `sd05.expression.indexed_radical.v1` | Radical sign, hook/vinculum and radicand are source-addressed components; the radicand is the complete scoped expression under the radical overbar/hook. Preserve alternatives when the vinculum does not uniquely identify the radicand extent; missing path geometry is unknown, not rejection. |
| `sd06.script_attachment+sd07.radical_scope` | `sd05.expression.indexed_radical.v1` | Both validators must return satisfied: index is a direct child of radical sign with the correct leading role, and radicand is the scoped expression under the radical vinculum/hook. Preserve unknown index or incomplete radicand; do not accept the concatenated prerequisite string as one opaque flag. |
| `sd07.sequence_structure` | `sd05.expression.nary.sequence.v1`, `sd05.expression.nary.pair.v1`, `sd05.sequence.parenthesized_ellipsis.v1` | Ordered term children with exact comma/ellipsis source markers, consistent owner/scope and complete term parses. Distinguish a mathematical sequence from prose/list punctuation; ellipsis role must be explicit. |
| `sd07.system_membership` | `sd05.system.comma_separated_relations.v1`, `sd05.system.comma_separated_relations.unbraced.v1`, `sd05.system.comma_separated_relations.recursive.v1`, `sd05.system.comma_separated_relations.unbraced_recursive.v1` | At least two complete relation children, common system scope and exact comma separators. Braced variants require exact matching brace markers; unbraced variants additionally require explicit system-scope evidence. A comma-separated pair of relations alone is not system membership. |
| `sd07.chemical_participant_separator` | `sd05.chemistry.reaction_side.composition.v1` | The `@participant_separator` terminal is a nonexclusive lexical alternative emitted for `+` alongside the generic `@additive` terminal; it becomes a semantic `participant_separator` only when it lies between two complete source-backed `ChemicalSpecies` children in the same `ReactionSide`, under a complete `ChemicalReaction` with one configured arrow and two sides. Require exact source order and disjoint species/charge leaves. Whitespace is not required. If either neighboring species is incomplete, if the plus token is also claimed by a charge attachment, or if the parent reaction scope is absent, return `unknown` and preserve generic addition/charge alternatives. The same glyph must never be assigned simultaneously as charge and separator. |
| `sd07.reaction_condition_attachment` | Geometry-seeded `reaction_condition` and `reaction_catalyst` component hypotheses attached to a `ChemicalReaction` parent; no linear grammar production is added because conditions/catalysts may be positioned above/below the arrow rather than in the source token sequence. | Require one exact source-backed `reaction_arrow` marker, one complete `ChemicalReaction` with exactly two source-backed `ReactionSide` children, same canonical owner and reaction scope, complete P2/P3 lineage for text components, non-overlap with reaction-side/coefficient/phase token leaves, and an arrow-relative region/coordinate frame. The candidate must be a complete existing `Expression`, `Quantity` or `ChemicalFormula` root or a source-addressed unresolved token group. Geometry/ownership evidence must identify the arrow scope without nearest-neighbor selection. If multiple arrows/conditions compete, the owner path is missing, or arrow-relative geometry is unqualified, return `unknown` and preserve all alternatives. This validator establishes component attachment only; it does not infer catalyst chemistry, temperature or reaction semantics from text alone. |
| `m2.phy01.pattern_adjudication` (owner gate, not an SD-06/SD-07 validator) | `sd05.physics_style.F_ma.v1`, `sd05.physics_style.v_squared_relation.v1` | Requires an explicit owner decision resolving the F=ma generic-only versus physics-style acceptance-matrix mismatch, exact pattern-rule definitions, source-bound human labels, negative controls and held-out qualification. Until then status is `unknown/deferred_owner_adjudication`; preserve generic equation roots and conditional PhysicsPattern candidates, but do not emit an accepted physics-style semantic label. This gate is independent of M1-B and must not consume its deferred 0.5 measurement.
| `sd06.chemical_charge_attachment` | `sd05.chemistry.charge_candidate.v1` | Charge token is a direct charge child of a chemically established formula/species, with source position/role evidence and no competing arithmetic operator interpretation silently removed. |
| `sd06.chemical_isotope_attachment` | `sd05.chemistry.isotope_prefix.v1` | Isotope prefix token is source-adjacent and role-bound to an element/formula child; preserve mass-number and element-symbol alternatives, validate chemical context. |
| `sd06.chemical_atom_count_attachment` | `sd05.chemistry.atom_count_subscript.v1`, `sd05.chemistry.formula_composition.unpositioned.v1`, `sd05.chemistry.formula_composition.unpositioned_suffix.v1` | A `ScriptOperand` child may attach to the preceding element/group as atom count only when its child parse is numeric, the family policy assigns lower-script, and chemical formula context plus explicit atom-count evidence is present. Preserve charge, isotope and stoichiometric-coefficient alternatives; unpositioned digits remain ambiguous between formula count and ordinary arithmetic. |

Each validator returns immutable `PrerequisiteEvaluation(prerequisite_id, status, evidence_ids, source_token_ids, reason_codes, policy_adjudication_ids)`, where status is `satisfied`, `unknown` or `violated`. `unknown` is not false and must preserve the candidate. A `CONDITIONAL_ROOT` is eligible for semantic resolution only when all its prerequisites are satisfied; if any are unknown, keep it as an unresolved/ambiguous candidate; if any are violated, record a rejected hypothesis with the contradictory evidence. A production with no prerequisite may still require ordinary family policy qualification before acceptance.

**Validator tests:** one positive, one hard negative and one missing-evidence/unknown case per prerequisite ID; source-address and owner tampering; mixed math/chemistry; nested radical and operator components; unbraced relation sequences; parser-only metadata with no corresponding geometry must remain unknown. Verify the candidate's prerequisite strings are preserved exactly from the SPPF and are never rewritten into satisfied status by the grammar materializer.

<!-- SOURCE_BLOCK_END id="B0094" -->

<a id="src-b0095"></a>
<!-- SOURCE_BLOCK_START id="B0095" sha256="d7c699c82573722e280e85171f891fcb0741dd07158aac8e0cd8100c138276d4" -->
#### 6.5.3 Terminal vocabulary and geometry-only composite coverage

Verified in `notation_grammar.py::_sd05_terminal_kinds`: current terminal mapping includes number, identifier, unit, function name, chemical element/sequence, differential, Unicode script, charge script, isotope prefix, relation/equality/definition/constraint/set relation, angle, additive/multiplicative/division/power, upper/lower marker, prefix, parentheses/brackets/braces, comma, bar, phase marker, integral/large operator, radical, reaction arrow, set operator, nabla/vector operator, composition, ellipsis and quantifier.

The inspected mapper does **not** currently emit terminals for semicolon/matrix row separator, accent mark, overline/arrow accent, transpose, prescript, or an explicit matrix column/row boundary. The existing token builder groups RAWDICT characters by owner and provider line and calls `parse_notation_tokens(line_tokens)` for each line. Therefore a multi-line matrix/system cannot be made complete merely by adding a recursive comma production.

**Required implementation, without synthetic glyphs or a second parser:**
1. Extend same-line `ArrayCandidate` grammar with a nonempty recursive entry list using the existing `@comma` terminal. Keep parenthesis/bracket delimiters and existing two-entry productions as golden-equivalence aliases. This recognizes tuples/one-row arrays only; `sd07.array_membership` remains required before array semantics.
2. Build multi-row `matrix` hypotheses in the existing `NotationJointGraph`/ `NotationStructureHypothesis` from independently parsed row-member child roots and existing `RowHypothesis` evidence. Each row is an exact ordered list of child parse roots/tokens; require at least two rows and a consistent column count for rectangular matrices. Preserve ragged arrays as a separate array hypothesis, not a matrix. Row boundaries are geometry/layout hypotheses with P2 source lineage, not fake `@semicolon` tokens.
3. Keep `SystemCandidate` relation parsing family-specific. Extend the comma relation list recursively for braced same-line systems; for multi-line systems, parse each relation independently and create a system hypothesis from exact brace/scope/row-membership evidence. Unbraced comma-separated relations remain conditional on `sd07.system_membership`.
4. Fractions remain a joint geometry + lexical/grammar structure: generic division grammar stays intact, horizontal native vector rules produce geometry hypotheses. No dedicated fraction production is required for candidate generation; do not make a resolved fraction prerequisite for parsing numerator/denominator.
5. Radicals reuse `@radical` and `Radical` productions. Index and vinculum roles come from geometry/lexical evidence and the existing `sd06.script_attachment+sd07.radical_scope` validator. A missing vinculum does not erase the radical glyph or radicand hypothesis; it yields an unresolved/alternate assembly.
6. Accents remain geometry hypotheses until a source token has an explicit typed lexical edge. Add no generic `@accent` terminal merely because a stroke overlaps a glyph. If a native Unicode combining mark is present, preserve its lexical token and add an explicit accent role; vector-drawn hats/arrows/bars are native shape hypotheses with P2 drawing provenance.
7. Keep bars as ambiguous delimiter evidence: `|`, `∣` and `:` currently map to `bar`; they may participate in set-builder, absolute-value, determinant, bra-ket, conditional or other notation. The parser must preserve all matching grammar alternatives; geometry alone does not choose the semantic bar role.
8. Superscript caret `^` currently maps to both `power` and `upper_marker`; underscore maps to `lower_marker`; Unicode super/subscript characters map to generic `script`. Preserve these as distinct lexical/grammar alternatives. Do not infer a generic script role from the presence of `^ ` or `_` without the relevant grammar and geometric child relationship.

**Concrete composite acceptance fixtures:**
- One-row tuple `(a,b,c)`: one recursive ArrayCandidate with three ordered entry roots.
- 2×3 matrix: two row hypotheses, each with three entry roots, one matrix hypothesis. 
- Two independent triples on adjacent prose lines: no matrix hypothesis unless a common delimiter/scope and row membership evidence exists.
- Ragged 2×3/2×2 array: array hypothesis retained; matrix disposition unsupported/ambiguous, not padded.
- Two relation lines in a braced system: two relation child roots and one system hypothesis with brace source IDs.
- Two aligned equations without braces: remain separate relations unless `sd07.system_membership` evidence supports a system.
- `|x|`, `{x | x>0}`, `<u|v>`, determinant bars: preserve bar-role alternatives and require balanced scope/grammar.
- `\hat{x}` represented by a native vector path: accent-mark hypothesis with shape source IDs and base alternatives; no invented accent token.
- `x^T`: power/script and transpose alternatives remain unresolved unless domain/context evidence qualifies transpose.

<!-- SOURCE_BLOCK_END id="B0095" -->
