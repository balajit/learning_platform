<!-- GENERATED NAVIGATION METADATA: original source blocks follow with reversible markers. -->
# G11 part 3 — recursive and domain coverage

[Master index](../README.md)

Source content below is preserved as original blocks. Cross-reference links are mechanical and reversible; see `traceability/decomposition-manifest.json`.

## Included original sections

- §6.5.3.1 — 6.5.3.1 Exact recursive grammar additions for same-line arrays and systems
- §6.5.3.2 — 6.5.3.2 Multi-row matrix construction without synthetic row terminals
- §6.5.3.3 — 6.5.3.3 Generalize existing RowHypothesis from page-y to writing-frame normal intervals
- §6.5.3.5 — 6.5.3.5 Chemistry reaction conditions, current symbol registries and physics-pattern gate

## Original source blocks

<a id="src-b0096"></a>
<!-- SOURCE_BLOCK_START id="B0096" sha256="75a0326ddbca73a39b80dc2441907d199bb01279ef87b3cbfea3be7a72110d38" -->
##### 6.5.3.1 Exact recursive grammar additions for same-line arrays and systems

Add the following eight nonempty productions to `notation_earley.py`. They reuse the existing `@comma`, `@open_paren`, `@close_paren`, `@open_bracket`, `@close_bracket`, `@open_brace`, `@close_brace` and existing `Expression`/`Relation` nonterminals. No new lexical terminal is introduced.

```python
GrammarProduction(
    "sd05.array.entry_tail.single.v1",
    "ArrayEntryTail",
    ("Expression",),
    "array_entry_candidate",
    "matrices_arrays",
),
GrammarProduction(
    "sd05.array.entry_tail.append.v1",
    "ArrayEntryTail",
    ("ArrayEntryTail", "@comma", "Expression"),
    "array_entry_candidate",
    "matrices_arrays",
),
GrammarProduction(
    "sd05.array.separated_entries.recursive.v1",
    "ArrayCandidate",
    ("@open_paren", "Expression", "@comma", "ArrayEntryTail", "@close_paren"),
    "tuple_or_array_candidate",
    "matrices_arrays",
    attributes=(("structural_prerequisite", "sd07.array_membership"),),
),
GrammarProduction(
    "sd05.array.separated_entries.bracket_recursive.v1",
    "ArrayCandidate",
    ("@open_bracket", "Expression", "@comma", "ArrayEntryTail", "@close_bracket"),
    "tuple_or_array_candidate",
    "matrices_arrays",
    attributes=(("structural_prerequisite", "sd07.array_membership"),),
),
GrammarProduction(
    "sd05.system.relation_tail.single.v1",
    "SystemRelationTail",
    ("Relation",),
    "system_relation_candidate",
    "systems",
),
GrammarProduction(
    "sd05.system.relation_tail.append.v1",
    "SystemRelationTail",
    ("SystemRelationTail", "@comma", "Relation"),
    "system_relation_candidate",
    "systems",
),
GrammarProduction(
    "sd05.system.comma_separated_relations.recursive.v1",
    "SystemCandidate",
    ("@open_brace", "Relation", "@comma", "SystemRelationTail", "@close_brace"),
    "system_candidate",
    "systems",
    attributes=(("structural_prerequisite", "sd07.system_membership"),),
),
GrammarProduction(
    "sd05.system.comma_separated_relations.unbraced_recursive.v1",
    "SystemCandidate",
    ("Relation", "@comma", "SystemRelationTail"),
    "system_candidate",
    "systems",
    attributes=(("structural_prerequisite", "sd07.system_membership"),),
)
```

The code block contains eight declarations (two base/append pairs plus two array and two system roots); register all eight IDs. The minimum cardinality is enforced by the root shape: one first Expression/Relation, one comma, and a nonempty tail. The recursive tail consumes a comma and another child, so it strictly grows the leaf set and cannot create a zero-progress cycle. The unbraced system still requires the `sd07.system_membership` validator. The braced system also declares `sd07.system_membership`; its validator checks exact brace tokens, relation children and owner scope.

**Migration:** retain the existing two-entry array and system production IDs during parity tests. For a two-entry expression, normalize both old and new parse trees through their RHS role maps into the same ordered direct `entry[0]`/`entry[1]` component list. Only after this role normalization, and only when exact source IDs/owner/scope match, merge them into one structural hypothesis while retaining both production IDs as provenance. Keep the distinct parse trees in internal reconstruction detail. For three or more entries, the new recursive production is the only complete grammar path. Add role maps: array root `entry[0]`, `entry_tail`; array tail base `entry[1]`, recursive tail `prior_entries`, `entry[i]`; system root `relation[0]`, `relation_tail`; system tail base `relation[1]`, recursive tail `prior_relations`, `relation[i]`. Marker terminals remain separate source references.

**Versioning and tests:** bump `specialists/notation_grammar.py::GRAMMAR_VERSION` from `sd05-compositional-1.18` to `sd05-compositional-1.19`; do not bump the Earley algorithm version unless parser implementation changes. Register all eight IDs in `SD05ProductionAdmission`; tail productions are `STRUCTURAL_COMPONENT`, array roots are `CONDITIONAL_ROOT`, braced and unbraced system roots are `CONDITIONAL_ROOT`. Add 2-, 3-, 20-entry arrays and systems, nested arrays, malformed separators, empty delimiters, ragged rows, and a 20,000-combination budget test. Ensure no epsilon RHS, deterministic parse alternatives, and no loss of old 2-entry production provenance.

**Normative structure-kind mapping for the eight added productions:** `sd05.array.entry_tail.single.v1` and `sd05.array.entry_tail.append.v1` map to `component_list/array_entry_list`; `sd05.array.separated_entries.recursive.v1` and `sd05.array.separated_entries.bracket_recursive.v1` map to `array`; `sd05.system.relation_tail.single.v1` and `sd05.system.relation_tail.append.v1` map to `component_list/system_relation_list`; `sd05.system.comma_separated_relations.recursive.v1` and `sd05.system.comma_separated_relations.unbraced_recursive.v1` map to `system`. Tail productions are component hypotheses; root productions are conditional roots. Their `SD05ProductionAdmission` entries declare the listed structure kind, component-list kind, exact RHS role map, and `completeness="complete"`.

<!-- SOURCE_BLOCK_END id="B0096" -->

<a id="src-b0097"></a>
<!-- SOURCE_BLOCK_START id="B0097" sha256="603b3f9ec23787a71f038c626fa4c0fd5d8e17c3c36ecc7563775d5cb0329fef" -->
##### 6.5.3.2 Multi-row matrix construction without synthetic row terminals

The current terminal inventory has no row separator or column separator. Do not add a synthetic `@row_separator` or treat whitespace/newline as a source glyph. Construct matrix candidates from existing `RowHypothesis`, `PageLayoutMap`, source-addressed `NotationToken` intervals and the fixed-point joint graph.

For each eligible `RowHypothesis`:
1. Require `owner_scope="single_owner"`, one canonical owner path for every member, one page and one coordinate space. Cross-owner rows remain page-layout context only.
2. Resolve member observations to exact ordered tokens through source-address IDs; sort by the line's writing direction and provider source order. Preserve all token IDs and exact gaps/bounds.
3. For a row with n ordered tokens, enumerate every contiguous partition into k≥2 candidate cells by choosing cut positions among the n−1 inter-token boundaries. Each cut is a candidate, not a semantic separator. Record the measured gap, source order, line/frame and region refs. Generate partitions lazily in lexicographic cut-index order; do not materialize the (2^{n-1}-1) partition set.
4. For each cell interval, issue a geometry-component parse request with role `array_entry`; use the exact token interval and existing Earley grammar. A cell with no complete parse remains an unresolved cell hypothesis, not an empty cell.
5. Group two or more ordered row hypotheses only when they share canonical owner/page/coordinate scope and are supported by existing region/row/column references. Preserve overlapping groupings as alternatives. Do not require identical page-region IDs.
6. Combine row partition alternatives only when every row has the same k cell slots. Create `matrix` hypotheses with direct row children; each row contains ordered `cell[r,c]` child hypotheses. Retain per-column x-interval overlap, center/edge displacement, row baseline spacing, enclosure evidence and LOS/blocked evidence as measurements, not hard numeric cutoffs.
7. The `sd07.array_membership` validator requires at least two rows, at least two cells per row, a consistent column count, complete source coverage of each cell, same owner and no duplicated direct token ownership. If row counts differ, retain a ragged `array` hypothesis and mark `matrix` unsupported/ambiguous; never pad missing cells.
8. A common enclosing delimiter is strong structural evidence but not mandatory for every native matrix. Without enclosure, a matrix remains a candidate until independent row/column membership evidence and a qualified policy establish the structure. Two aligned equations are not automatically a matrix.

**Bound:** count every cut-set partition, row-group combination and cell parse request before construction against the existing page-level geometry comparison, structural tuple and 128-request budgets. If a limit is reached, retain emitted matrix/array hypotheses, record the frontier, and prohibit unique acceptance. The worst-case partition count is exponential; no unbounded Cartesian product is allowed.

**Worked 2×3 example:** row 1 tokens `a b c`, row 2 tokens `d e f`. Enumerate row-1 cuts `{1}`, `{2}`, `{1,2}` and row-2 cuts the same way. Pair only equal cell counts:
- `{1,2}` + `{1,2}` yields 3 columns and six cell parse requests.
- `{1}` + `{1}` yields 2 columns and four cell parse requests.
- `{2}` + `{2}` yields 2 columns and four cell parse requests.
All three are retained until column alignment, delimiter, grammar and semantic evidence adjudicate them. If the request budget permits only five requests, the 2×3 candidate is incomplete and cannot be selected as unique.

<!-- SOURCE_BLOCK_END id="B0097" -->

<a id="src-b0098"></a>
<!-- SOURCE_BLOCK_START id="B0098" sha256="b88e712b2c307fe8b3a75ee028954f5fe0b9707af51f81826d82d746cf8151ab" -->
##### 6.5.3.3 Generalize existing RowHypothesis from page-y to writing-frame normal intervals

The current `RowIntervalGroup(top,bottom)`, `RowPairMeasurement(vertical_overlap,vertical_gap)` and `RowHypothesis` are explicitly page-y based. Reusing them unchanged would make matrix/row grouping incorrect for vertical, rotated, sheared or anisotropically scaled writing. Extend the existing models and `_row_hypotheses_for_group`; do not create a second row detector.

**Replace the page-y-only contracts:**
- `RowIntervalGroup`: `group_id`, `writing_frame_id`, `normal_min`, `normal_max`, sorted `member_observation_ids`.
- `RowPairMeasurement`: ordered interval-group IDs, `normal_overlap`, `normal_gap`; require overlap >0 and gap=0 for members of the same row clique.
- `RowHypothesis`: add `writing_frame_id`, `writing_mode`, normalized `line_direction`, `normal_direction`, `normal_interval`, `block_progression_direction` (known/unknown), and retain existing owner scope, members, interval groups, pairwise measurements and ambiguity status. Bump relationship rule version; no page-y compatibility fields.

**Frame construction:**
1. Require a finite nonzero RAWDICT line direction `d=(dx,dy)`; normalize it. For `wmode=0`, d is the horizontal/line progression axis; for `wmode=1`, d is the vertical/line progression axis. Do not hardcode page-y as the normal.
2. Derive a common local basis from all eligible ordinary-text glyph quads in the same owner/region/coordinate scope, not from one reference glyph or the largest-font cohort. For each quad, calculate along and normal edge vectors; sign-align the along vector to the RAWDICT line direction and the normal vector to the writing-mode normal. Compute componentwise robust medians for both vectors and record every source observation ID, per-quad residual, median/MAD and basis digest. Use the resulting matrix only when finite, nondegenerate and it has a useful propagated numeric-error interval under [§6.7.4](G03-part-01-affine-and-native-shape-evidence.md#src-b0117). If residuals are multimodal or inconsistent, mark the frame unavailable/ambiguous; do not select a convenient glyph. Transform every glyph-quad corner through the inverse common basis; the second local coordinate is the row-normal coordinate. The frame preserves a common nonsingular transform only when the recovered quads actually preserve it.
3. If no valid common quad basis exists, use `n=(-d_y,d_x)` only as a `frame_capability="direction_only"` fallback. Direction-only intervals may generate candidate row hypotheses, but they are not affine-qualified and cannot establish matrix membership under an unknown shear/anisotropic transform. Because v6 has no complete transform chain, do not infer that such transforms are absent.
4. Build `writing_frame_id` from page, coordinate space, writing mode, normalized d, selected reference observation/basis digest, frame capability and exact owner/region identity. Compare direction/basis vectors using only floating-point numerical tolerance from 5.5.8; do not merge visibly different line orientations using an empirical angle cutoff.
5. Project every glyph quad (or bounds fallback for direction-only evidence) into the selected frame and compute its normal interval. Group observations with positive normal-interval overlap into the existing maximal-clique row hypotheses. Preserve all maximal cliques; a glyph may participate in multiple competing row hypotheses. A missing line direction, invalid basis or degenerate interval is unavailable and cannot create a qualified row.
4. Compute each row's normal interval from the union of its member intervals. Sort members within a row along d and source order. Derive block progression from an explicit `PageLayoutMap` region/traversal relation when present. If it is absent, retain both possible row orders and mark progression unknown; do not assume top-to-bottom or left-to-right.
5. Group rows into matrix candidates only when writing-frame IDs, owner, page and coordinate space match. For horizontal writing the normal axis naturally corresponds to page vertical; for vertical writing it corresponds to page horizontal. Rotated writing uses the actual n vector.

**Regression tests:** retain every existing horizontal page-y row test with identical membership; add 90° rotation and vertical-writing metamorphic fixtures, arbitrary rotation/shear of the same source, mixed writing modes, missing line direction, overlapping alternative row cliques, reversed/unknown block progression and cross-owner rows. The same source transformed by a common nonsingular affine transform must produce the same row/cell membership when the derived quads preserve that common transform and the shared local basis remains numerically usable. If the provider-derived quads do not preserve it, or the basis/error interval is unavailable, mark the frame unavailable for affine qualification; direction-only/page-y fallback may retain candidates but must not claim affine invariance.

<!-- SOURCE_BLOCK_END id="B0098" -->

<a id="src-b0100"></a>
<!-- SOURCE_BLOCK_START id="B0100" sha256="95979c02826466872b6f4297f7bc6bb9bf10f8637a343b52c5656b4a06f9db08" -->
#### 6.5.3.5 Chemistry reaction conditions, current symbol registries and physics-pattern gate

**Reaction conditions/catalysts are geometry-attached components, not inline grammar terminals.** The current V1 grammar has ChemicalReaction/ReactionSide/reaction_arrow structure but no reaction-condition/catalyst attachment. Part 24 §27 requires those annotations to attach to the arrow only through SD-07 geometry/ownership evidence. Implement this by extending the existing NotationRelationshipGraph, GeometrySeededParseRequest, NotationStructureHypothesis and resolver:
- For each source-backed reaction-arrow marker, enumerate every same-owner candidate expression/quantity/formula in its upper/lower operator-relative region. Emit parser requests with component_role="reaction_condition" or "reaction_catalyst"; each request carries exact token IDs, P2 source-observation IDs, owner path, region ID, coordinate space, parent chemical-reaction hypothesis ID and policy digest.
- The parent chemical_reaction hypothesis has exactly two reaction_side child hypotheses and one reaction_arrow marker; zero or more condition/catalyst child hypotheses. Repeated roles use zero-based ordinals in source order. Each child has disjoint token leaves from the two reaction sides, coefficients and phase markers.
- Register sd07.reaction_condition_attachment as a role-level validator in the existing structural-prerequisite registry. It is not a prerequisite on every ChemicalReaction production because a reaction need not have a condition/catalyst. It is invoked only when either role is proposed. The validator requires exact arrow identity, same owner/reaction scope, source-bound text claims, arrow-relative region evidence, and no competing arrow/condition assignment. It returns unknown when owner/region/coordinate evidence is missing or multiple candidates compete. No nearest-arrow assignment.
- The participant-separator validator keeps the original plus token and its generic additive alternative; it does not require whitespace around the separator. The reaction-condition validator establishes only that a source component is attached to a reaction arrow. It does not infer the chemistry meaning of the text: Pt may be an element, variable or catalyst; heat may be prose or a condition. Preserve lexical/grammar alternatives and require the CHEM-01 source-bound human label before a semantic catalyst/condition label is emitted.
- The existing reaction-side composition production consumes the nonexclusive @participant_separator terminal alternative for +. The same token also retains its generic @additive alternative; only the role-level validator above admits the participant_separator marker. Compact and spaced forms are both supported when species/owner evidence is complete. A plus used as charge or mathematical addition remains an alternative.
- No new CFG production is added for an above/below annotation; the candidate condition itself is parsed by existing Expression, Quantity or ChemicalFormula roots. This preserves the source-token sequence and avoids synthetic terminals.

**The shared scientific-symbol and unit registries are already implemented in the current branch; do not create another registry.** pipeline/scientific_symbol_registry.py is data-only and currently declares SCIENTIFIC_SYMBOL_REGISTRY_VERSION="scientific-symbols-1.0", the exact 118 case-sensitive ELEMENT_SYMBOLS, the shared REACTION_ARROW_SYMBOLS tuple, UNIT_REGISTRY_VERSION="1.3", 21 LEGACY_UNIT_SYMBOLS, and 45 V1_UNIT_SYMBOLS including °C. Both notation_grammar.py and the existing legacy chemistry profile import the same element/arrow registry; V1 candidate generation imports the V1 unit set. The current notation_candidates.py::_character_class deliberately treats ° as letter-class so it stays with following C even when the PDF provider emits separate character observations; _lexical_alternatives("°C") emits a unit_candidate, and notation_grammar.py::_sd05_terminal_kinds maps it to @unit. The prior Part 24 missing-°C gap is therefore already addressed in this branch; no new production or registry version bump is needed.

Add/retain exact regression tests in the existing candidate/grammar tests:
- RAWDICT characters 2, 5, °, C become source-preserving tokens 25 and °C; the compound unit token references both original character observations and has unit_candidate.
- A provider that emits °C as one token yields the same unit interpretation and source coverage.
- C alone retains unit, identifier and chemical-element alternatives; it is not forced to a unit.
- 20 ° C with an actual whitespace observation is not merged into °C.
- °F remains unsupported/ambiguous; do not infer Fahrenheit or add unit conversion.
- Compact and spaced chemical participant separators (for example `NaCl+AgNO3` and `NaCl + AgNO3`) are both accepted only when complete species/arrow/reaction-side evidence exists; `a+b` remains generic addition, and the plus in `NH4+` remains a charge alternative, never a participant separator.
- Assert the registry version is 1.3, V1 unit count is 45, legacy unit count remains 21, element count is 118, and reaction-arrow vocabulary remains shared.

**Physics-style patterns are conditional candidate interpretations, not automatic domain labels.** Current source audit:
- notation_grammar.py::build_sd05_token_lattice accepts allow_physics_patterns=False; when enabled, it adds F=ma token roles for exact ("F","=","ma"), and a velocity template for ("v","²","=","u","²","+","2","as") only when script-position measurement status is qualified.
- notation_earley.py contains sd05.content.physics_style_pattern.v1, the broad sd05.physics_style.quantity_relation.v1: PhysicsPattern -> Relation wrapper, and the exact F_ma/v_squared_relation productions.
- Part 24 §28 records an unresolved PHY-01 mismatch: the current test expects F=ma to remain generic, while the family matrix proposes a physics-style interpretation. The owner must resolve this before a physics semantic label is accepted. M1-B also prohibits using its deferred 0.5 script measurement.

Required changes:
1. Remove `allow_physics_patterns` from `build_sd05_token_lattice`, `parse_notation_tokens_earley`, `parse_notation_tokens` and all callers. The lattice always emits conditional lexical alternatives for exact patterns; it does not decide the domain from owner element type or a caller boolean. These alternatives remain conditional through materialization and resolver admission.
2. Define a frozen, data-only `PhysicsPatternRule` tuple in the existing `notation_grammar.py` (no new module): `rule_id`, `production_id`, exact ordered token-text/lexical-role pattern, per-boundary source-adjacency policy, negative-control IDs, required condition IDs and `admission_state`. Initial entries are: `physics.quantity_relation.v1` (candidate_only pending source-bound human labels); `physics.vector_relation.v1` (deferred_m3 until vector decoration attachment is qualified); `physics.differential_relation.v1` (candidate_only pending independent labels); `physics.uncertainty_relation.v1` (candidate_only pending independent labels); `physics.fma.v1` and `physics.v2_u2_2as.v1` (deferred_owner_adjudication under PHY-01).

The rule table is exact and versioned; no other Relation is a physics-style candidate unless a new row is reviewed and tested:

| rule_id | production_id | Required complete source/grammar shape | Required evidence and exclusions | Initial admission_state |
|---|---|---|---|---|
| physics.quantity_relation.v1 | sd05.physics_style.quantity_relation.v1 | A complete Relation with one complete Quantity parse root whose source interval exactly equals one complete relation-operand interval. | Quantity must contain a source-backed MeasuredValue/Number and UnitExpression; preserve the other operand and generic Relation. A Quantity merely nested somewhere below an operand is insufficient. | candidate_only |
| physics.vector_relation.v1 | sd05.physics_style.quantity_relation.v1 | A complete Relation with one complete VectorExpression/VectorOperand root whose interval equals a complete relation-operand interval. | Require explicit vector/tensor source marker and M3-qualified decoration attachment. A bold font name, arrow-like nearby drawing or family label alone is insufficient. | deferred_m3 |
| physics.differential_relation.v1 | sd05.physics_style.quantity_relation.v1 | A complete Relation with a complete DerivativeRatio/DifferentialTerm root occupying a complete relation-operand interval and a complete Quantity or VectorExpression on the other operand. | Require exact differential marker/operator source refs and SD-06/SD-07 operator-role prerequisites. A variable named d or a descendant calculus family label alone is insufficient. | candidate_only |
| physics.uncertainty_relation.v1 | sd05.physics_style.quantity_relation.v1 | A complete Relation operand root is Quantity(MeasuredValue(Number, PlusMinus(Number)), UnitExpression). | PlusMinus must be attached to the measured value, unit to the complete measured value, and all leaves source-disjoint. An unrelated plus-minus glyph anywhere in the relation is insufficient. | candidate_only |
| physics.fma.v1 | sd05.physics_style.F_ma.v1 | Ordered lexical sequence F, =, ma with exact token source IDs; F and ma retain generic identifier alternatives. | Generic Equation/Relation remains complete. Do not infer ma=m×a or a physical law. Owner must resolve PHY-01 and approve matched negative controls. | deferred_owner_adjudication |
| physics.v2_u2_2as.v1 | sd05.physics_style.v_squared_relation.v1 | Ordered lexical sequence v, U+00B2 SUPERSCRIPT TWO, =, u, U+00B2 SUPERSCRIPT TWO, +, 2, as. | Both superscript roles derive from exact Unicode codepoints and source-order grammar, never M1-B geometry. Preserve as identifier versus a*s; ordinary raised ASCII 2 and caret syntax do not match. Owner must resolve PHY-01. | deferred_owner_adjudication |

A rule match creates a conditional candidate and provenance record; it does not assign physical meaning. The external `NotationArtifact` may expose an accepted `physics_style` label only after that rule's own admission state becomes `qualified`; until then it exposes only an unresolved/conditional alternative summary. The broad Relation wrapper must never promote an unrelated descendant family label into a PhysicsPattern.
3. F=ma matching may add nonexclusive physics_force_symbol/physics_ma_identifier lexical alternatives, but the complete generic Equation/Relation derivation must remain. The conditional PhysicsPattern candidate is unresolved until m2.phy01.pattern_adjudication is satisfied. Do not classify ma as mass×acceleration merely because it follows F.
4. The v² pattern may use exact Unicode superscript codepoint ² plus source-order grammar; remove the current script_position_measurement_status=="qualified" requirement. This does not close M1-B: the pattern remains a conditional candidate and cannot be semantically accepted until PHY-01 is adjudicated. Ordinary raised ASCII 2 does not satisfy the Unicode role. Preserve as as identifier versus a*s alternatives.
5. The broad sd05.physics_style.quantity_relation.v1 wrapper must not classify every Relation whose descendants carry quantities_units or vector_calculus. It may expose only a candidate matched by one of the exact PhysicsPatternRule records: a complete Quantity operand; explicit vector/tensor notation plus the M3 decoration prerequisite; a configured differential/operator relation with the required quantity/vector child; or a MeasuredValue with an attached plus-minus tolerance and unit. Family labels are evidence, not a classifier. F=ma and v²=u²+2as remain separately deferred under PHY-01.
6. The sd05.content.physics_style_pattern.v1, F_ma and v_squared_relation roots are CONDITIONAL_ROOT with m2.phy01.pattern_adjudication; the broad quantity-relation wrapper is conditional and cannot independently establish a document root.
7. Update the F=ma regression: preserve a complete generic equation; preserve a conditional physics-pattern alternative; assert no accepted physics semantic label. Update v² tests analogously. Negative controls include calculus-only relations containing units, ordinary variable products, v^2 caret syntax, prose containing F/ma, spaced a s, and unrelated plus-minus measurements.
8. Until owner adjudication and source-bound held-out labels exist, PhysicsPatternRule results remain candidate/unresolved; no physics-style label enters the external NotationArtifact as accepted semantics.

The target grammar count remains 171: this subsection adds no CFG productions. It adds two role-level chemistry/physics evidence paths and changes the admission status of existing physics productions.

<!-- SOURCE_BLOCK_END id="B0100" -->
