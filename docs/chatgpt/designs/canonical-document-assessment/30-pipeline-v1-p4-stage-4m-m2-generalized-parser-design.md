# M2 Parser Architecture and Implementation Design

**Current implementation status (reconciled 2026-12-18):** Public `parse_notation_tokens()` is migrated to the bounded Earley/SPPF path. Focused M2 Parser CI run [#1811](https://github.com/balajit/learning_platform/actions/runs/50233339871), against code/test commit `6e8a2a53754acf5485a21bac8f9cfa04e48c045f`, completed successfully with **121 passed** across the seven parser/grammar/chemistry/composition test modules. This supersedes the historical 86-passed/3-failed snapshot for those tested modules. The run does not execute the source-oracle/P1-P2 corpus integration or six-page imported-LaTeX capture. Earley/SPPF remains selected; M2-03 semantic adjudication, current-head source correspondence, canonical owner paths, held-out coverage and joint M2/M3 end-to-end qualification remain open. M2 is not corpus-qualified.  
**Scope:** Stage 4_M M2 parsing only. This design is subordinate to SD-05 through SD-09 and does not redefine their ownership boundaries.

## 1. Decision summary

Replace the bounded Pratt-profile parser as the authoritative M2 parser with a **bounded Earley parser over a lexical-token lattice, backed by a shared packed parse forest (SPPF)**.

The existing Pratt implementation was a premature implementation choice. It captured familiar precedence and associativity conventions quickly, and its packed DAG retained some alternatives after parsing. However, it still chose one precedence-driven derivation per profile, required repeated profiles to approximate ambiguity, and could not naturally retain independent lexical and syntactic alternatives across one grammar. A DAG created after those choices cannot recover derivations that the parser never explored.

SD-05 is explicit: use a bounded generalized approach; prototype Earley or GLR; Pratt may assist only where lexical identity and precedence are already settled; Pratt is insufficient as the sole parser. The current implementation did not satisfy that requirement. This design corrects it.

### Why Earley rather than GLR

| Criterion | Earley | GLR |
|---|---|---|
| Grammar shape | Handles general context-free grammars, including left recursion and nullable productions | Most straightforward with LR-compatible grammars; grammar conflicts require deliberate treatment |
| Lexical alternatives | Naturally accepts a token lattice / multiple terminal identities at one source interval | Possible, but lexical ambiguity and LR conflict handling add machinery |
| Ambiguous parses | Chart items and SPPF preserve competing derivations | Graph-structured stack and SPPF preserve competing derivations |
| Grammar evolution | Productions can be added without regenerating an LR automaton | Grammar changes can alter LR conflicts/table generation |
| Worst-case complexity | Cubic in input length for general CFGs; often substantially better for practical grammars | Typically efficient for deterministic regions, but ambiguity can expand the graph |
| Fit for M2 | Direct fit for an evolving, ambiguity-preserving, evidence-gated grammar | Viable future optimization if measured Earley cost becomes unacceptable |

Earley is selected because M2's hard problem is preserving uncertainty and composing an evolving grammar over lexical alternatives—not maximizing deterministic parsing throughput. M2 already bounds region size and work. GLR remains a benchmark/optimization alternative if production measurements show Earley is too expensive. We will not select GLR on theoretical speed alone.

## 2. Goals and non-goals

### Goals

1. One compositional grammar for mathematical, physics-style, calculus, vector, set/logic, quantity/unit, chemistry, function, array/system and structured notation families.
2. Parse over lexical alternatives without arbitrarily splitting identifiers or normalizing source spelling.
3. Preserve all supported competing parses and share common substructures in a packed forest.
4. Keep token/source identity, source order, interval boundaries, script evidence references and structural prerequisites attached to parse nodes.
5. Make grammar productions inspectable, versioned and independently testable.
6. Apply explicit bounds to region length, lexical alternatives, nesting, chart/production work, packed alternatives and returned root alternatives. A bound hit is an explicit incomplete result, never silent truncation.
7. Emit exact source-token coverage and unconsumed-token accounting.
8. Preserve the existing public result shape while changing the parser engine, unless tests identify a contract that must be corrected atomically.

### Non-goals

- Mathematical evaluation, simplification, theorem proving, dimensional validation or scientific truth.
- Inferring meaning from prose, variable names, font style or domain plausibility.
- Reconstructing fractions, radicals, matrices, vector accents or other two-dimensional geometry from flattened text. Earley owns ordered text parsing; the Part 24 joint solver owns geometry-seeded operand groups and spatial composition with grammar roots.
- Inferring raised/lowered position or base attachment. SD-06 owns neutral observations; M2 may consume, but not manufacture, those facts.
- Deciding inline-vs-display placement, equation grouping, equation labels, alignment or derivation relationships. SD-08 and SD-09 own those concerns.
- Claiming corpus qualification from unit tests or self-adjudicated examples.

## 3. Current-state assessment

The current `notation_grammar.py` identifies itself as `bounded-pratt-profiles-packed-dag-2.0`. It uses a hand-written Pratt parser, several convention profiles, specialized parser branches, and a packed DAG built after parse alternatives have already been generated.

Strengths worth retaining:
- Stable source token IDs and lexical alternatives enter the parser.
- Explicit convention profiles preserve selected documented cases.
- Source-aware token intervals and SD-06 script evidence IDs are represented.
- Bounded region, nesting, lexical-alternative and production-step controls exist.
- Domain-family productions are intended to compose recursively.
- Existing tests cover many important positive, negative, ambiguous and resource-bound cases.

Architectural weaknesses:
- The parser commits to a precedence path within each profile; profile enumeration is not generalized parsing.
- Lexical alternatives are not first-class derivations in a token lattice.
- Grammar behavior is spread across parser branches and profile flags, making composition and conflict analysis difficult.
- A post-hoc packed DAG cannot recover parses excluded by the Pratt control flow.
- The global root-alternative cap and profile multiplication make resource behavior difficult to reason about.
- Several productions encode evidence requirements as ad-hoc branches instead of declarative production metadata.
- A successful subparse can be mistaken for complete interval coverage unless the caller checks exact source coverage.

The design error was choosing Pratt because it was convenient for the first precedence-sensitive slice, then allowing that prototype to become the grammar architecture without completing SD-05's required parser comparison. The right correction is a parser-engine replacement behind the existing contract, not another layer of profile flags.

## 4. Target architecture

```text
Source-addressed notation tokens
  ├─ original token identity / source order / source interval
  ├─ lexical identity alternatives
  ├─ explicit separators and hard boundaries
  └─ neutral SD-06 / SD-07 evidence references
             |
             v
Bounded token lattice
  ├─ each edge = one lexical interpretation over one source interval
  └─ no invented split unless a lexical rule explicitly emits it
             |
             v
Shared compositional CFG
  ├─ common expression / relation / grouping productions
  ├─ family extensions (calculus, functions, units, chemistry, sets, ...)
  ├─ convention profile is explicit grammar configuration
  └─ structural prerequisites are typed production guards
             |
             v
Earley chart + SPPF
  ├─ chart state: production, dot, origin, current boundary
  ├─ packed node: symbol, source interval
  ├─ packed alternative: production + child node references + evidence
  └─ ambiguity retained; no confidence-weighted winner
             |
             v
Source/evidence adjudication
  ├─ hard-boundary and required-evidence checks
  ├─ exact token coverage and smallest supported interval
  ├─ explicit limit / partial / unsupported states
  └─ root alternatives + packed forest + unconsumed token IDs
```

### 4.1 Token lattice

The input is not a plain string. It is a bounded sequence of source-addressed token observations. A lattice edge records:
- stable token/source IDs;
- original spelling and source order;
- source interval (token boundary indices plus source-order tuple);
- one lexical interpretation (identifier, number, unit, function-name, chemical element, differential, delimiter, operator, prose, etc.);
- explicit/inferred status and relevant evidence references.

Multiple interpretations over the same source interval are parallel edges. A token such as `In` may be both an identifier and a chemical-element candidate. The parser must retain both if both are licensed. It must not split `xy` into `x` and `y` merely because multiplication is plausible. If a configured lexical rule emits a segmentation, each segment must retain the same original source lineage and a distinct sub-interval.

### 4.2 Grammar

The grammar is one shared CFG. Families add productions; they do not run as sequential classifiers. Core nonterminals include:

- `Content`, `Expression`, `Relation`, `RelationChain`, `Definition`, `Constraint`;
- `Primary`, `GroupedExpression`, `UnaryExpression`, `BinaryExpression`, `NaryExpression`;
- `FunctionApplication`, `OperatorApplication`, `IndexedExpression`, `DecoratedExpression`;
- `Quantity`, `UnitExpression`, `SetExpression`, `LogicalExpression`;
- `ChemicalSpecies`, `ChemicalFormula`, `FormulaSequence`, `FormulaUnit`, `FormulaGroup`, `ReactionSide`, `ChemicalReaction`;
- `ArrayCandidate`, `SystemCandidate`, `BoundedOperatorCandidate`.

Precedence and associativity are grammar configuration, not hidden parser implementation order. Profiles may represent genuinely distinct notation conventions. The parser returns competing roots when more than one configured interpretation is licensed. Profiles must not be multiplied indiscriminately to manufacture alternatives.

### 4.3 Evidence-gated productions

A production may be syntactically recognizable but not structurally established. Each production declares:
- required child roles and delimiter pattern;
- lexical classes accepted at each terminal;
- whether it is complete or permits an explicitly open/incomplete form;
- required neutral evidence (for example, SD-06 script attachment or SD-07 geometry observation);
- evidence owner and producer/version references;
- output family label and production ID.

A missing prerequisite yields a pattern/partial candidate with the missing evidence identified; it must not be silently promoted to structurally recognized. SD-05 must not fabricate geometry or script-position evidence. Chemistry atom counts, group multipliers and isotope/charge attachments declare the exact base/scope. Scripted atom/group/isotope/charge attachments require SD-06 evidence; a baseline species coefficient requires explicit species-boundary and source-order evidence rather than a fabricated script attachment.

### 4.4 Earley chart and packed forest

Use Earley prediction, scanning and completion over lattice edges. A chart state is keyed by production ID, dot position, origin boundary and current boundary. The chart deduplicates equivalent states while retaining packed derivation references. The SPPF is keyed by grammar symbol and complete source interval; a packed alternative records production ID, child-node IDs, terminal token IDs and evidence attributes.

The forest is the primary parse representation. Materialized ParseNode trees are bounded projections for consumers/tests, not the authoritative ambiguity store. Distinct derivations that share the same symbol and interval share a forest node. Distinct lexical interpretations remain distinct packed alternatives. Root references are emitted from the forest without expanding child-derivation Cartesian products.

The parser must preserve:
- full source start/end boundaries and token coverage in every forest-node/root reference;
- deterministic source-order token IDs;
- the complete start-symbol root and all partial root-node references independently of AST materialization;
- script-position evidence IDs and measurement status;
- production IDs as derivation provenance, plus family/profile/version and meaning-bearing evidence metadata;
- all limit information and unconsumed/unresolved source tokens;
- a separate outcome for grammar/forest completion and bounded AST-projection completion.

### 4.5 Recognition outcomes

Parsing and evidence adjudication remain separate. A successful grammar derivation alone does not prove that a visual construct has the necessary geometric/script evidence. The caller must preserve SD-05's explicit outcomes: EXPLICITLY_IDENTIFIED, STRUCTURALLY_RECOGNIZED, PATTERN_ONLY, PARTIALLY_RECOGNIZED, AMBIGUOUS, UNSUPPORTED and INSUFFICIENT_EVIDENCE. No opaque weighted confidence score is introduced.

## 5. Resource and correctness invariants

- Maximum region tokens, lexical edges per interval, nesting depth, chart states/steps, packed alternatives per interval, forest nodes, root references, AST-projection work and returned AST projections are explicit configuration.
- Root indexing must not require expansion of child Cartesian products.
- Every bound is checked before unbounded allocation/expansion.
- If a bound is hit, return the exact limit name/value and affected source interval; preserve all roots already present in the forest and all unprocessed source references.
- Chart/forest limits, AST materialization-work limits and public AST-projection limits are distinct. Do not map per-state/per-node Earley limits to the public parse-alternative limit.
- No silent alternative truncation followed by a complete status.
- No parse crosses an established page, column, block, paragraph/table-cell or other hard owner boundary.
- Every input token is either covered by exactly one top-level emitted segment or listed as unconsumed/unresolved. Nested parse nodes may share child token references through the tree.
- Parse roots must cover their full claimed interval. Partial matches remain partial; do not promote a subset match to complete coverage.
- No candidate may assign a mathematical role to a graphic or script based only on proximity.
- Parse output is deterministic for identical tokens, grammar version and bounds.

## 6. SD-05 to SD-09 ownership

| Design | Parser-facing contract |
|---|---|
| SD-05 | Supplies lexical alternatives and the shared grammar; parser returns competing parses, exact intervals, evidence and accounting. |
| SD-06 | Supplies neutral raised/lowered and base-attachment observations. Grammar productions may consume those references; they do not infer the observations. |
| SD-07 / joint solver | Supplies neutral geometry primitives/relations and structural candidates. The Part 24 solver binds Earley SPPF roots to source-addressed geometric components; neither grammar nor geometry alone finalizes a spatial structure. |
| SD-08 | Consumes source-ordered inline candidates and inserts them into mixed prose without reordering or absorbing adjacent prose. It does not change parser boundaries. |
| SD-09 | Consumes equation candidates and layout evidence; separately decides display placement, line grouping, alignment, labels, continuation and derivation relationships. It must not merge expressions because they share a display region. |

## 7. Migration plan

No production V1 data or persisted parser artifacts exist. Follow the repository's clean-design rule: update the in-development contract and all dependents together; do not add compatibility aliases or legacy parser fallbacks.

1. Add this design and record the explicit Earley decision.
2. Implement the token-lattice and bounded Earley/SPPF engine behind `parse_notation_tokens`.
3. Retain the source-addressed SPPF/root references as the authoritative result; keep fully expanded AST alternatives as a bounded derived projection. Update the in-development result/candidate schema together so root references and forest coverage survive projection limits; remove Pratt profiles as the authoritative engine.
4. Convert existing grammar tests to assert derivations/forest semantics, then add ambiguity, evidence, accounting, boundary and limit adversarial tests.
5. Update notation grammar version, parser version and M2 progress documents.
6. Add a parser-only CI path for this task; keep unrelated pipeline jobs out of the focused push run. PR-wide validation can remain separately available.

## 8. Test strategy

### Unit tests
- Earley prediction/scanning/completion, left recursion, nullable productions, ambiguous productions and deterministic replay.
- Multiple lexical interpretations over the same source interval; no unlicensed identifier splitting.
- Relation chains, unary/power precedence, additive/multiplicative operations, constrained juxtaposition, function application/power, groups and separators.
- Calculus, integrals/differentials, large operators, vectors, sets/logic, quantities/units, chemistry formula/reaction, arrays and systems as compositional productions.
- SD-06 evidence references retained; unavailable/unqualified evidence never promoted.
- SD-07 structural prerequisites remain explicit; no geometry inferred by the parser.
- Exact token coverage, smallest candidate interval, source order, unconsumed-token reasons and hard-boundary behavior.
- Resource bounds for region length, lexical edges, nesting, chart steps, packed alternatives and returned roots.
- Regression cases from existing `test_notation_grammar.py` and `test_notation_composition_contract.py`.

### CI
The focused branch-push workflow runs only the parser tests changed/created by this task. The parser test command must name explicit test modules; no broad `pytest tests` invocation. CI logs and status are the evidence for pass/fail. If GitHub CI cannot run or is still pending, report that accurately.

### Qualification boundary
Passing unit tests demonstrates implementation behavior for the tested grammar and token fixtures. It does not close M2 corpus qualification, independent oracle review, held-out coverage, source-addressed PDF evidence, all owner-context coverage, or SD-06/SD-07 evidence qualification.

## 9. Risks and decision gates

- **Grammar incompleteness:** a generalized parser does not make an incomplete grammar complete. Every production needs positive, negative, ambiguous and incomplete tests.
- **Ambiguity explosion:** SPPF sharing and explicit caps are mandatory. A cap hit is observable and not treated as success.
- **Semantic overreach:** family labels describe grammar productions only, not physical/chemical meaning or correctness.
- **Lexical lattice correctness:** source interval mapping must be verified independently; the parser must not invent token boundaries.
- **Performance:** measure chart states, packed nodes and elapsed time on the bounded corpus. If Earley exceeds limits, optimize grammar/token lattice first; consider GLR only with evidence.
- **Downstream assumptions:** existing callers may assume one root per profile. Inspect and update them atomically; no silent loss of alternatives.
- **Qualification:** implementation completion and M2 qualification are distinct milestones.

## 10. Verified implementation checkpoint (2026-12-17)

**Historical checkpoint:** the following records the integration milestone and earlier failing run. Its test status is superseded by the current checkpoint in §12.7.

Historical checkpoint (superseded by P4 integration): the branch contains `notation_earley.py`, a bounded Earley chart/SPPF engine, the SD-05 production catalogue and token-lattice adapter. Lark Earley with explicit ambiguity is used as a development reference; production does not delegate parsing to Lark. Run `50076780318` passed 78 tests on its earlier revision.

**Integration resolution:** commit `044798442270ffee57206725f8c86f84a2de0964` changed the public `parse_notation_tokens()` entry point to construct `GrammarToken` values, preserve whitespace through `gap_before`, call `parse_notation_tokens_earley()`, and return `materialize_sd05_earley_result()`. The earlier finding that ordinary callers still used the Pratt profile loop is resolved for this branch revision.

**Current blocking finding:** the later focused run `50085694737` on commit `0447984` fails 13 tests (69 pass). See §12 for the per-test tracker. Parser implementation remains open until those public-path behavioral regressions and calculus resource exhaustion are resolved. Corpus qualification remains a separate gate.

## 11. Implementation exit criteria

M2 parser implementation is complete only when:
1. The authoritative engine is generalized Earley over lexical alternatives, not a Pratt profile loop.
2. The shared grammar covers every family in SD-05 §4 to the level explicitly supported by the available source evidence.
3. The packed forest retains competing lexical and syntactic derivations.
4. Source intervals, evidence references, hard boundaries, accounting and all explicit resource bounds are enforced.
5. Existing focused parser tests and newly added adversarial tests pass in CI.
6. The design and M2 progress docs accurately state implementation status and remaining corpus qualification gates.

**This exit criterion does not authorize claims that M2 is independently qualified or that SD-06/SD-07 graphical reconstruction is complete.**


## 12. P4 issue tracker — public-path behavioral qualification

**Historical baseline:** branch `feat/dev_canonical_model_impl_p4`, commit
`044798442270ffee57206725f8c86f84a2de0964` (2026-12-17). Current branch evidence is recorded in §12.7.

**Verification:** GitHub Actions run `50085694737`, job
`154418073301`, workflow `M2 Parser Focused CI`. The public entry-point
migration is present, but the focused run reports **13 failed, 69 passed**.
This is an implementation/behavioral failure, not a reason to relax resource
limits. The previous checkpoint's statement that the focused suite passed is
superseded by this run.

### 12.1 Tracked issues

| ID | Failing evidence | Root-cause hypothesis to verify | Required solution | Status |
|---|---|---|---|---|
| P4-M2-01 | `test_documented_associativity_profiles_retain_competing_parses` | Convention/profile metadata is not surviving all SPPF-to-AST paths, or profile alternatives are removed during bounded expansion/projection. | Preserve profile identity on every packed derivation and through transparent-node collapse; assert raw SPPF alternatives and public materialized alternatives for each documented profile. | RESOLVED — CI run `50106539683` |
| P4-M2-02 | `test_function_power_parentheses_preserve_function_and_product_parses` | Competing function-power and product derivations are not both visible in the public result. | Add a focused forest-to-result regression; fix derivation enumeration/metadata propagation without manufacturing alternatives. | RESOLVED — CI run `50106941696` |
| P4-M2-03 | `test_script_postfix_preserves_unary_precedence_and_function_power_candidates` | Script/unary precedence alternatives are lost or normalized together during materialization. | Retain distinct production trees and profile identity through materialization; assert both tree shapes. | RESOLVED — CI run `50108725149` |
| P4-M2-04 | `test_implicit_multiplication_division_conventions_retain_both_parses` | The standard profile is absent while specialized profiles survive, indicating profile propagation/filtering or bounded enumeration bias. | Ensure the standard derivation is not starved by earlier packed alternatives; verify deterministic ordering and explicit cap behavior. | RESOLVED — CI run `50106941696` |
| P4-M2-05 | `test_differential_lexical_alternatives_require_calculus_context` | Differential-token interpretation was not materialized as the expected calculus derivation in the initial baseline. | Trace differential lexical edges through the full derivation; retain differential-term production and profile in public alternatives. | RESOLVED — CI run `50156490687` |
| P4-M2-06 | `test_sd05_mixed_family_reference_expressions_compose_without_semantic_claims` | A valid mixed-family composition is not represented in the materialized root set. | Add raw-forest versus public-result assertions for the exact fixture; correct grammar composition or projection based on the first missing stage. | RESOLVED — CI run `50109517260` |
| P4-M2-07 | `test_integral_application_composes_bounds_body_and_differential` | The complete `root_node_id` exists, but the materializer loops all `root_node_ids`, including shorter partial Content roots ordered before the full-span root. The cap is per token-ID span but the limit flag is global; a partial span can set it, and generic full-span alternatives can consume the shared full-span cap before a later calculus-specific root. The current assertion does not report which root span/production reached the cap. The integral reaches `max_parse_alternatives=64` after 3,053 derivation combinations; no Earley chart-step limit is reached. | Partition root_node_ids by exact interval; process all complete-span roots before partial roots; preserve partial roots separately with separate limit status; prioritize domain-specific roots without discarding generic alternatives; apply the public cap after root selection and structural deduplication; report the exact root/production that reaches the cap; keep parser and projection limits independent. | OPEN — still fails focused CI run `50166184548` |
| P4-M2-08 | `test_max_operator_and_function_interpretations_are_preserved` | The operator/function ambiguity is not fully represented after materialization. | Preserve both licensed production alternatives; verify they survive root filtering and AST projection. | RESOLVED — CI run `50109517260` |
| P4-M2-09 | `test_physics_style_pattern_is_only_a_configured_syntax_alternative` | Physics-style composition is absent or its prerequisite family derivation is lost. | Verify prerequisite quantity/unit derivations and composition guard independently; preserve the standard non-physics alternative too. | RESOLVED — CI run `50106941696` |
| P4-M2-10 | `test_chemical_reaction_composes_coefficients_atom_counts_and_phase_markers` | Full reaction composition was absent from the public root in the initial baseline; the latest run again omits the expected phase-marker composition under the materialization budget. | Preserve the packed reaction root independently of AST projection; verify phase-marker and participant derivations at the raw-forest and candidate boundaries. | REOPENED — failed focused CI run `50166184548` |
| P4-M2-11 | `test_unpositioned_formula_digits_require_sd06_atom_count_evidence` | Evidence-gated formula composition was absent from the public result in the initial baseline. | Keep the candidate evidence-gated and preserve the evidence annotation through packed and AST representations. | RESOLVED — CI run `50156490687` |
| P4-M2-12 | `test_reaction_arrow_composes_chemical_species_candidates` | Reactant/product candidates previously composed, but the latest run again omits the expected reaction-side public alternative under the materialization budget. | Preserve the packed reaction root and trace participant composition through root selection, structural deduplication and bounded projection. | REOPENED — failed focused CI run `50166184548` |
| P4-M2-13 | `test_earley_integral_context_accepts_composed_function_differential_body` | The earlier calculus grammar produced excessive recursive/overlapping derivations and exhausted the 20,000-step budget. | Reduce ambiguity in calculus productions and add chart-state/step-count regression assertions; keep the configured limit unchanged. | RESOLVED — CI runs `50110827964` and `50166184548` |

### 12.2 Cross-cutting implementation risks

1. **Materialization is a lossy projection today.** `materialize_sd05_earley_result()`
   expands packed alternatives into AST combinations, bounds expansion at each
   node, and then removes alternatives whose token-ID sets are strict subsets
   of other alternatives. The SPPF can therefore contain a derivation that the
   public `GrammarResult.alternatives` does not expose. The cap and projection
   must be treated as explicit output limits, not as proof that omitted
   derivations are invalid.
2. **Profile preservation must be tested end to end.** Existing tests that
   inspect only a raw forest production do not prove that the corresponding
   profile/family alternative survives AST materialization. Every fix for
   P4-M2-01 through P4-M2-06 and P4-M2-08 through P4-M2-12 must assert both
   representations.
3. **The current integral failure is a root-selection/public-projection accounting defect, not an Earley chart-step failure.** In run 50166184548, the integral case examined 3,053 materialization combinations, emitted 64 AST alternatives and recorded 588 truncation witnesses; earley_limit_name was absent. The first reported alternative is a differential_term_candidate; the current assertion does not print its exact root interval. EarleyParseResult.root_node_id identifies one complete root, while root_node_ids contains all complete and partial Content roots sorted by start/end. materialize_sd05_earley_result() iterates root_node_ids without partitioning by interval or prioritizing calculus-specific roots. A partial span can set the global limit flag, and generic full-span alternatives can consume the shared full-span cap before a later calculus-specific root; strict-subset filtering happens afterward. Do not describe this run as max_steps exhaustion. Process all complete roots before partial roots and report the exact root/production that reaches the cap.
4. **Multi-start parsing shares one global work budget.** The adapter starts
   at every lexical edge start while the Earley parser charges all candidate
   starts against one `max_steps` budget. This may amplify work on mixed
   calculus input. Measure the per-start contribution before considering a
   bounded candidate-region strategy; do not weaken the global bound without
   evidence.
5. **The latest commit changed maximal-span filtering globally.** The change
   removes the previous same-profile condition. Verify that maximal-span
   selection does not discard legitimate competing profiles or family
   interpretations, and that partial candidates remain correctly accounted.

### 12.3 Required fix-and-verify loop

For each issue, in order:

1. Reproduce the failing fixture and record its raw forest roots, packed
   production IDs, profile/family metadata, materialized alternatives and
   unconsumed token IDs.
2. Identify the first stage at which the expected derivation disappears:
   grammar recognition, packed-forest construction, AST expansion,
   transparent-node collapse, structural filtering, maximal-span filtering,
   or output-cap enforcement.
3. Add a regression that fails at that exact boundary and asserts both raw
   forest and public `GrammarResult` behavior.
4. Make the smallest grammar/materializer correction. Do not increase the
   20,000-step default or silently drop alternatives.
5. Run the explicit focused modules:
   `test_notation_grammar.py`, `test_notation_earley.py`, and
   `test_notation_composition_contract.py`.
6. Inspect the CI log, update this table to RESOLVED only when the associated
   public-path regression passes, and rerun the complete focused set after
   each cross-cutting change.

### 12.4 Exit condition

This tracker is complete only when all 13 original parser/materialization issues are resolved, P4-M2-14 through P4-M2-18 are implemented and qualified or explicitly deferred with owner approval, the three focused modules pass in CI with the existing resource limits, the public result exposes the required profiles/families, and the forest-to-AST projection has explicit tests for bounded output. A green focused run still does not constitute independent M2 corpus qualification.


## 12.5 Execution continuation — CI failure reproduction and checkout blocker

**Latest repository state at continuation:** branch `feat/dev_canonical_model_impl_p4`,
documentation commit `9e802079fd97c7a8e0f1e5de971b671868626062`.
The source files inspected are the branch versions of
`notation_grammar.py` (blob `4a8d4867b0797d8a2aaab6490a686e071e5e86c2`)
and `notation_earley.py` (blob
`88e52780484ed59f0b5296e7f472d3c17d97606b`).

### Observed failure details from the CI log

The log for run `50085694737`, job `154418073301`, confirms these exact
failures:

| Issue | Exact failing test | Observed assertion/result |
|---|---|---|
| P4-M2-01 | `test_documented_associativity_profiles_retain_competing_parses` | Public alternatives do not contain the `standard` profile. |
| P4-M2-02 | `test_function_power_parentheses_preserve_function_and_product_parses` | Public alternatives do not contain the `standard` profile. |
| P4-M2-03 | `test_script_postfix_preserves_unary_precedence_and_function_power_candidates` | `unary_tighter_than_power` alternative is absent. |
| P4-M2-04 | `test_implicit_multiplication_division_conventions_retain_both_parses` | Required `standard` profile is absent; the observed profile set includes other profiles. |
| P4-M2-05 | `test_differential_lexical_alternatives_require_calculus_context` | Expected calculus-context differential alternative is absent. |
| P4-M2-06 | `test_sd05_mixed_family_reference_expressions_compose_without_semantic_claims` | Expected configured physics-style production is absent from the public alternatives. |
| P4-M2-07 | `test_integral_application_composes_bounds_body_and_differential` | Expected integral-application production is absent from public alternatives; the assertion's raw-forest diagnostic shows incomplete-body and partial-span productions instead. |
| P4-M2-08 | `test_max_operator_and_function_interpretations_are_preserved` | Expected max/operator interpretation is absent. |
| P4-M2-09 | `test_physics_style_pattern_is_only_a_configured_syntax_alternative` | Expected physics-style alternative is absent. |
| P4-M2-10 | `test_chemical_reaction_composes_coefficients_atom_counts_and_phase_markers` | Expected composed chemical-reaction alternative is absent. |
| P4-M2-11 | `test_unpositioned_formula_digits_require_sd06_atom_count_evidence` | Expected evidence-gated formula composition is absent. |
| P4-M2-12 | `test_reaction_arrow_composes_chemical_species_candidates` | Expected reaction-side composition across the arrow is absent. |
| P4-M2-13 | `test_earley_integral_context_accepts_composed_function_differential_body` | Earley result reports `limit_exceeded=True`, `limit_name="max_steps"`, `limit_value=20000`. |

The run ends with **13 failed, 69 passed**. These are observed symptoms,
not yet proven root causes. In particular, an absent public alternative does
not by itself prove whether the derivation was never recognized, was not
packed, was truncated during materialization, or was removed by the final
projection.

### Source inspection findings (not yet experimentally validated)

The current materializer's `expand()` function enumerates child Cartesian
products and enforces `max_alternatives` while iterating packed alternatives.
It memoizes the bounded per-node result. It then constructs public alternatives,
applies a per-span cap, and finally removes every alternative whose token-ID
set is a strict subset of another alternative, without considering profile or
family identity in that final comparison.

This confirms that bounded expansion and maximal-span projection are real
places where alternatives can be lost. It does **not** yet establish that
either is the cause of each of the 12 public-result failures. The packed forest
is retained on `GrammarResult`, so the next reproduction must compare the
expected production/profile at the raw forest, expanded-node, and public
alternative boundaries.

The public Earley adapter also passes every distinct lexical edge start as a
`start_positions` collection into one parser invocation and one `max_steps`
budget. This confirms the shared-budget arrangement. The calculus test
demonstrates exhaustion at the configured limit, but a per-start cost profile
is still needed before attributing the exhaustion primarily to multi-start
parsing rather than grammar ambiguity.

### Environment blocker and required continuation

A local checkout was attempted with:

```bash
git clone --branch feat/dev_canonical_model_impl_p4 --single-branch \
  https://github.com/balajit/learning_platform.git /mnt/data/learning_platform
```

It failed before checkout because this execution environment could not resolve
`github.com` (`Could not resolve host: github.com`). The GitHub integration
available here supports repository-file and CI inspection/updates, but does
not provide a local repository clone or a command-execution endpoint. The
uploaded `archives.zip` is a document/evidence archive, not a Git repository
snapshot, so it cannot serve as the parser checkout.

At the time this initial continuation note was written, no source/test
edits had been made and no local test command had been run. That execution
blocker was superseded by §12.6: source changes and commits are now made
through the GitHub integration, and validation is performed by the branch's
repository CI. The local checkout limitation remains; no local pytest run is
claimed.

**Current disposition:** see §12.6 for the verified incremental status.


## 12.6 Incremental implementation and CI evidence

**Historical progression:** the incremental results below record intermediate CI states. The latest state and remaining failure supersede earlier 'latest run' statements and are recorded in §12.7.

Implementation resumed on `feat/dev_canonical_model_impl_p4` using the
repository's `M2 Parser Focused CI` workflow. Each source/test change was
committed separately; the next change was held until the preceding CI result
was inspected. The bounded parser work limit remains 20,000 steps.

Verified corrections:

- **P4-M2-01 — RESOLVED.** Packed alternatives are materialized round-robin
  rather than allowing the first packed production to consume the whole
  per-node budget. The unary/power grammar now separates standard precedence
  from the configured tighter-unary alternative. CI run `50106539683`
  completed with 12 failures and 70 passes; the associativity-profile test
  passed.
- **P4-M2-02 and P4-M2-04 — RESOLVED.** Added an explicit standard
  implicit-product production alongside the configured
  `implicit_product_tighter_than_division` alternative. CI run
  `50106941696` completed with 9 failures and 73 passes; both function-power
  parenthesis/product and implicit multiplication/division tests passed.
- **P4-M2-03 — RESOLVED.** Unary-prefix operator token IDs are retained as
  attributes while the normalized unary AST exposes its operand as the child;
  script attachment to unary expressions is preserved. The function-power
  script assertion now checks the actual script-specific production
  `sd05.expression.function_power.script.v1` rather than the distinct
  parenthesized-function production ID. CI run `50108725149` completed with
  8 failures and 74 passes; the complete script/unary/function-power test
  passed.
- **P4-M2-09 — RESOLVED.** The standard implicit-product alternative restores
  the prerequisite quantity composition and the configured physics-style
  candidate without suppressing the standard alternative. CI run
  `50106941696` confirms the focused physics-style test passed.

The initial focused result was 13 failures and 69 passes (run
`50085694737`). The latest completed run, `50110827964`, has 5 failures and
77 passes. The direct integral-context Earley test now completes under the
unchanged 20,000-step limit; public-adapter integral composition remains open.
The remaining open issues are:

| Issue | Current CI observation |
|---|---|
| P4-M2-05 | Integral-context differential-term alternative is still absent from public alternatives. |
| P4-M2-07 | Integral bounds/body/differential production is still absent from public alternatives. |
| P4-M2-10 | Full chemical reaction composition is still absent. |
| P4-M2-11 | Unpositioned formula-digit composition/evidence is still absent. |
| P4-M2-12 | Reaction-side candidates still do not compose across the reaction arrow. |

The next bounded investigation is the calculus unit-production cycle and
chemical composition joins. Chemistry issues remain open until their
raw-forest and public-result boundaries are isolated. No issue is considered
resolved solely because its production exists in the grammar; the associated
focused CI test must pass.


Additional verified corrections:

- **P4-M2-06 — RESOLVED.** Added an adjacent-factor production for known
  function-name plus identifier application, allowing forms such as
  `m g sin θ` to compose without requiring parentheses. CI run
  `50109517260` passed the mixed-family composition test.
- **P4-M2-08 — RESOLVED.** Known function-name applications now carry the
  standard profile while the `max` large-operator interpretation retains
  `large_operator_as_function`. CI run `50109517260` passed the competing
  max/function interpretation test.


- **P4-M2-13 — RESOLVED.** Removed the zero-width
  `CalculusExpression -> DifferentialTerm` cycle by making a differential
  term a direct `Content` candidate, and removed redundant direct calculus
  entry paths from `Content` and `Expression`. CI run `50110827964` passed
  `test_earley_integral_context_accepts_composed_function_differential_body`
  without raising the 20,000-step limit. The public adapter still needs a
  separate multi-start scheduling correction for P4-M2-05 and P4-M2-07.


## 12.7 Current implementation and regression checkpoint — 2026-12-17

**Branch:** `feat/dev_canonical_model_impl_p4`  
**Implementation/test baseline commit:** `4bc0d35fff7ceebc7f4d46ecbc1cb13473c997c8`  
**Focused CI:** [run `50156490687`](https://github.com/balajit/learning_platform/actions/runs/50156490687), job `154667683794`, workflow `M2 Parser Focused CI`  
**Previous result:** **82 passed, 1 failed** (83 tests collected; 1 warning). The failing test was `tests/unit/pipeline/v1/specialists/test_notation_grammar.py::test_integral_application_composes_bounds_body_and_differential`.

The run confirms that the previously open public-path tests for differential context (P4-M2-05), chemical reaction composition (P4-M2-10), evidence-gated formula composition (P4-M2-11), and reaction-arrow composition (P4-M2-12) now pass. Their tracker rows above are updated to RESOLVED against this run. This is focused parser-suite evidence only; it does not close M2 corpus qualification.

### 12.7.1 Integral failure: keep three correctness questions separate

The failing test's diagnostic reports the following forest facts for the complete integral input:

1. **Grammar reachability:** the failure diagnostic showed a full-span `CalculusExpression` with `sd05.calculus.integral_application.v1`.
2. **Entry-point composition:** the diagnostic showed no corresponding full-span `Content -> CalculusExpression` packed edge. However, the test did not report `limit_exceeded`, `limit_name` or `steps`; therefore the earlier conclusion that this was a grammar-production defect was premature. The engine source revealed an avoidable work cost: every completed nonterminal scanned every chart state at its origin and charged irrelevant waiters against the production-step limit. If the bound is reached, the returned forest is intentionally partial and cannot establish that an unobserved wrapper was unreachable.
3. **Public materialization:** this remains a separate contract. The regression now inspects the packed forest before checking the public AST, and explicitly fails if the parser reports a resource limit.

Do not collapse these into one assertion or infer a materializer defect from a missing public alternative alone.

### 12.7.2 Required regression assertions

The integral regression must independently assert:

- **Forest recognition:** a `CalculusExpression` spanning the complete integral input is present and includes `sd05.calculus.integral_application.v1`.
- **Entry-point composition:** a full-span `Content` packed alternative references that `CalculusExpression` child through the intended wrapper production. A direct `Content` differential-term candidate is not a substitute.
- **Public result:** the materialized public result retains the corresponding `Content` root, calculus child, source span, production identity and child relationships.
- **Bound behavior:** the result remains deterministic and within the existing 20,000-step budget; do not increase the limit to mask the defect.

Keep separate tests or clearly separate assertions for these layers so a failure identifies whether the grammar never recognized the calculus span, failed to compose it under `Content`, or lost an already-packed relationship during materialization.

### 12.7.3 Current disposition and next validation

- Earley is the selected production parser architecture and the public `parse_notation_tokens()` path is migrated.
- Historical status at the time of CI run 50156490687: P4-M2-01 through P4-M2-06 and P4-M2-08 through P4-M2-13 were recorded as resolved, with P4-M2-07 open. This historical summary is superseded by the current tracker in §12.1; P4-M2-10 and P4-M2-12 were reopened after failures in run 50166184548.
- The implementation change replaces completion-time scans of all chart states with an insertion-ordered index of states waiting for each nonterminal. It does not increase the 20,000-step bound. CI must verify that this removes the premature partial result and retains the full-span wrapper edge.
- After that correction, rerun all three explicit focused modules: `test_notation_grammar.py`, `test_notation_earley.py`, and `test_notation_composition_contract.py`. Inspect the raw SPPF and public materialized result independently.
- Review every bounded SPPF-to-public-result projection path. Every omitted alternative must be either represented in the result or explicitly accounted for as omitted because of a named bound; absence from the public result must not be treated as proof that the grammar did not recognize it.
- M2-03 independent oracle review, held-out cases, four owner-context coverage, P1/P2 provenance reconciliation, page/facet accounting, P3 stage orchestration, V1 integration/reload, and SD-06/SD-07 evidence qualification remain distinct open qualification gates.

**Disposition:** PARTIAL. Focused parser CI is not green; M2 parser implementation is not closed while P4-M2-07 remains open; M2 corpus qualification remains open regardless of the focused CI result.


### 12.8 Earley completion scheduling correction — validation pending

The bounded Earley engine now maintains an insertion-ordered waiter index keyed by `(chart boundary, expected nonterminal)`. When a nonterminal completes, the parser advances only states waiting for that symbol instead of scanning every state at the origin. This removes work proportional to unrelated chart-state count from each completion while preserving deterministic scheduling and the configured 20,000-step ceiling.

The grammar test now asserts, independently:

- no resource limit was reached;
- a full-span `CalculusExpression` contains the integral-application production;
- the full-span `Content` node contains the `sd05.calculus.integral_application.content.v1` packed alternative referencing that calculus node;
- the public materialized alternative retains the integral production and full token span.

An engine-level regression adds many unrelated `Content` waiters and verifies that they do not consume the completion budget. The wrapper production is also treated as a transparent Content wrapper during AST materialization, consistent with the other Content entry productions.

**Validation status:** implementation and regression assertions are committed together; focused CI is pending. Do not mark P4-M2-07 resolved until the full three-module workflow passes.

### 12.9 Parser and materialization diagnostics

The bounded parser now returns immutable diagnostic counters alongside the packed forest, including on parser work-limit exits. The existing `steps` field and all resource-limit values retain their prior meanings.

The Earley counters are:

- `predicted_states`: newly created chart states introduced by prediction.
- `scanned_lexical_edges`: lexical edge-kind candidates examined by scanner states, including candidates whose kind does not match the expected terminal.
- `new_state_paths`: unique paths accepted into chart states.
- `completion_attempts`: completed chart-state paths processed.
- `completion_waiters_processed`: relevant waiting chart states visited for a completed nonterminal.
- `duplicate_states_reused`: attempts that found an existing chart-state key.
- `duplicate_paths_rejected`: attempts to add a path already present in that state.
- `packed_forest_nodes_created`: newly created terminal and nonterminal forest nodes.
- `packed_forest_alternatives_added`: newly added unique production/child alternatives.

Every counter is also attributed to a grammar production in deterministic production-ID order. Prediction is attributed to the predicted production; scanning and accepted/duplicate state paths to the state being advanced; completion attempts and packed alternatives to the completed production; completion waiter visits to the waiting production. Terminal forest-node creation is attributed to the scanning production.

The AST materializer reports a separate immutable diagnostic record: packed nodes expanded, derivation combinations examined, AST alternatives emitted, and observed alternatives truncated by a configured cap. Per-production materialization work attributes derivation combinations and truncation witnesses to the packed production being expanded, and emitted AST alternatives to their root production. `alternatives_truncated` counts observed omitted witnesses, not the unknowable total number of derivations beyond a cap: the materializer deliberately probes only enough to establish that truncation occurred.

This separation is important: Earley chart/forest work and SPPF-to-AST projection are different cost centers. In particular, a `max_parse_alternatives` result must not be misreported as a `max_steps` failure. These counters are observational diagnostics; they do not change grammar behavior, scheduling, `steps`, parser bounds, the 64-alternative public cap, or qualification status.

Focused tests assert exact small-grammar operation counts, duplicate-state/path accounting, production attribution, and separate materialization truncation evidence. CI validation is pending for the diagnostics change; P4-M2-07 and M2 qualification remain open.

### 12.10 First diagnostics CI result and follow-up

Focused CI run [50161343664](https://github.com/balajit/learning_platform/actions/runs/50161343664) collected the three focused parser modules and reported **86 passed, 1 failed**. The existing integral-composition regression still exits with `max_parse_alternatives=64` after 2,197 Earley steps; it is not a `max_steps` failure. The failure is not resolved by adding counters.

The integral regression assertion now includes a compact aggregate Earley/materialization summary and the high-work or cap-truncated production entries, so the next run can identify whether the mapped public limit originates in chart-state/forest alternative bounds or in SPPF-to-AST materialization. A separate engine test verifies that counters are present on a `max_steps` exit and that a path rejected before acceptance is not counted as a new state path.

One counter-ordering correction was made: `new_state_paths` increments only after the per-state alternative bound has admitted the path. This preserves the stated accepted-path semantics on limited parses. The 20,000-step and 64-alternative bounds remain unchanged. P4-M2-07 and M2 qualification remain open pending the next focused CI result.

### 12.11 Preserve the underlying parser-limit source

The public `GrammarResult` now retains the raw Earley `limit_name` and `limit_value` separately from its compatibility-facing `limit_name` mapping. This makes a parser-side `max_alternatives_per_state` or `max_alternatives_per_node` distinguishable from AST materialization truncation, while preserving the existing public limit labels and values.

Focused CI run [50161692951](https://github.com/balajit/learning_platform/actions/runs/50161692951) reported **87 passed, 1 failed**. The integral regression still reports `max_parse_alternatives=64` after 2,197 parser steps. Its diagnostic summary records 151 packed nodes expanded, 1,517 derivation combinations examined, 64 AST alternatives emitted and 8 observed truncation witnesses. This proves the materializer encountered the configured cap; the raw Earley limit source is now exposed so the next run can determine whether the chart parser also independently hit an alternative bound.

The 64-alternative cap remains unchanged. This work adds observability only; it does not accept the omitted alternatives, alter grammar behavior or close P4-M2-07.

### 12.12 Integral regression limit source — confirmed

Focused CI run [50162046084](https://github.com/balajit/learning_platform/actions/runs/50162046084) reports **88 passed, 1 failed**. The integral regression still maps to public `max_parse_alternatives=64` at 2,197 parser steps, but its raw `earley_limit_name` and `earley_limit_value` are both `None`. The Earley engine did not hit a parser-side resource limit.

The preceding diagnostic run [50161692951](https://github.com/balajit/learning_platform/actions/runs/50161692951) measured 151 packed nodes expanded, 1,517 derivation combinations examined, 64 AST alternatives emitted and 8 truncation witnesses. Together, these results establish the failure source as the SPPF-to-AST materialization cap, not Earley chart work. Per-production materialization counters are available to identify which packed productions contribute to the truncation.

Do not increase the cap as a diagnostic shortcut. The next decision is whether the bounded public projection should preserve a deterministic subset, expose a richer bounded representation, or reject this case explicitly; that decision requires inspecting the per-production truncation evidence and the public API's completeness contract. P4-M2-07 remains open.


### 12.13 Separate intermediate expansion from the public result cap

**Observed baseline:** focused CI run [50162412255](https://github.com/balajit/learning_platform/actions/runs/50162412255) reported **88 passed, 1 failed**. The integral failure has no underlying Earley limit (`earley_limit_name=None`, `earley_limit_value=None`). The existing materializer uses `max_alternatives` both as a per-intermediate-node expansion cap and as the public per-span alternative cap. That couples two different quantities and can discard derivations before root-level filtering/deduplication.

**Correction:** intermediate packed-node expansion is now bounded by a separate global `MAX_MATERIALIZATION_COMBINATIONS = 20_000` budget. The existing `MAX_PARSE_ALTERNATIVES = 64` remains exclusively the completed public-result cap. A genuine intermediate-work exhaustion is reported as `max_materialization_combinations`; a public-result overflow remains `max_parse_alternatives`. Round-robin derivation scheduling is retained. Nesting depth and the 20,000-step Earley chart bound are unchanged.

The integral regression asserts that more than 64 intermediate derivation combinations are examined without incorrectly reporting a public-result limit. The one-alternative regression verifies that the public cap still truncates completed results independently of intermediate expansion.

**Validation status:** focused CI run [50165690088](https://github.com/balajit/learning_platform/actions/runs/50165690088) reported 86 passed, 3 failed. The first separated-budget implementation is not accepted: the integral case still hits the public cap and two chemistry alternatives are lost. P4-M2-07 remains open; M2 corpus qualification remains separate and open.

### 12.14 First separated-budget CI result and diagnostic next step

Focused CI run [50165690088](https://github.com/balajit/learning_platform/actions/runs/50165690088) reported **86 passed, 3 failed**. The integral case still reports `max_parse_alternatives=64` after intermediate expansion was separated from the public cap. This indicates that completed public alternatives also exceed the current cap in this execution, or that root projection is admitting redundant alternatives. The same run failed the chemistry phase-marker and full reaction-span assertions, so the global intermediate-combination budget/order also prevented expected chemistry alternatives from reaching the public result.

The next diagnostic change adds concise per-production summaries (combinations examined, AST alternatives emitted and truncation witnesses) to these three failing assertions. Use those measurements to identify the first production/root where required candidates are lost. Do not:
- increase the public 64-alternative cap;
- suppress a genuine public-result truncation flag;
- report the integral or chemistry behavior as fixed;
- mark P4-M2-07 resolved.

**Disposition:** corrective implementation remains open. The focused parser suite is not green; M2 qualification remains open.

### 12.15 Grammar terminal-role overlap and production-inventory correction — 2026-12-17

**Current source finding:** the token projection admits configured reaction-arrow glyphs as both generic `relation` and `reaction_arrow` terminal kinds. The grammar contains generic relation productions and a dedicated chemical-reaction production. This creates competing derivation routes from the same observed token. The grammar catalogue also contains overlapping/repeated production shapes whose equivalence and distinct evidence behavior have not been reconciled.

**Latest focused evidence:** run [50166184548](https://github.com/balajit/learning_platform/actions/runs/50166184548) reports **86 passed, 3 failed**. The integral test reaches the public `max_parse_alternatives=64` cap after 3,053 materialization combinations and 588 observed truncation witnesses. The two chemistry tests reach `max_materialization_combinations=20000`; generic `sd05.relation.binary.v1` accounts for 11,400 and 7,400 examined combinations, and the expected chemistry phase-marker/reaction-side alternatives are absent from the public result.

These diagnostics confirm that generic relation derivations consume substantial work during chemistry parses. They do not establish that this is the only cause of missing chemistry alternatives. Do not conflate the integral public-result cap with the chemistry intermediate-work cap.

**Required correction:**

1. Keep the exact observed glyph and source token identity separate from its candidate terminal roles.
2. Require a reaction-arrow candidate and complete, source-supported chemical species on both sides for a chemical-reaction production.
3. Keep generic mapping/relation alternatives when independently licensed. Preserve both interpretations when the source genuinely supports both.
4. Do not create generic relation derivations solely from the arrow glyph when the surrounding structure does not independently license a mathematical relation. If both reaction and relation parses are independently supported, preserve both.
5. Inventory productions by left/right structure, lexical roles, family/profile, evidence prerequisites, source/owner scope, completeness behavior and observable structural effect. Reconcile equivalent productions without erasing real convention or evidence differences.
6. Trace each required candidate through lexical projection, Earley chart/forest, root selection, materialization, structural filtering, deduplication and public result.
7. Assert the behavior at raw-forest and public-result boundaries for chemical reactions, mappings, genuinely ambiguous arrows, reversible arrows, graphic accents and malformed/incomplete sides.

The Earley/SPPF architecture remains selected. This correction does not authorize replacing the parser or increasing resource limits. P4-M2-07 and the chemistry materialization failures remain open; M2 implementation and corpus qualification remain separate gates.


### 12.16 SPPF-first root preservation and bounded AST projection — 2026-12-17

#### Verified current behavior

The current materialize_sd05_earley_result() recursively calls expand() for each child and enumerates product(*child_options), without deduplicating intermediate ParseNode options. It stores expanded combinations at each intermediate node. It then loops over EarleyParseResult.root_node_ids rather than projecting root_node_id first, computes a tree signature containing production_id but omitting attributes, applies the public cap per token span, and only afterward removes strict token-ID subsets. The root_node_ids include partial Content spans and are ordered by start/end, so shorter spans precede the full-span root. Thus:
- child Cartesian products are enumerated before root filtering and structural deduplication;
- production-distinct but structurally equivalent trees can remain separate;
- a partial root span can hit its 64-alternative cap and set the global limit_exceeded flag even though that partial candidate is later removed by maximal-span filtering;
- a global strict-subset token-ID filter can remove a valid partial root without proving semantic redundancy;
- PackedParseNode projection drops the forest node's explicit start/end boundaries;
- GrammarResult does not retain EarleyParseResult.root_node_ids independently of materialized ParseAlternative.root_node_id;
- NotationCandidate derives grammar production IDs, family labels, ambiguity, completeness and grammar-evidence token IDs from materialized alternatives, while its validation requires every serialized forest node's token IDs to be covered by those evidence IDs. Its recognized outcome also currently requires a non-empty materialized AST alternative. These conditions make AST projection an unintended prerequisite for preserving/recognizing a packed root.

The last condition creates a source-level contract risk when the forest contains nodes/tokens that are not represented in the bounded AST projection. In addition, the current candidate builder derives its grammar evidence, ambiguity and complete-coverage outcome from materialized alternatives; the target must derive those facts from packed root references. A regression must exercise forest-only and root-only coverage rather than assuming the current invariant cannot be violated.

#### Target result contract

The in-development result must preserve the SPPF, exact forest-node boundaries, the complete start-symbol root and all partial root references independently of AST projection. A root reference contains the root node ID, exact start/end source boundaries, ordered token coverage and complete/partial status. Packed root alternatives carry production provenance, family/profile and evidence prerequisites.

The V1 candidate artifact persists these root references and the packed forest. Candidate grammar production IDs, family/profile inventory, ambiguity, completeness, evidence-token IDs and source-token accounting are derived from root references/forest coverage. A complete root reference is sufficient recognition evidence even when no expanded AST is requested or available. A fully expanded ParseAlternative is an optional bounded projection. A projection limit cannot erase the root or make its source tokens disappear from the recognition record.

Recognition and projection have separate outcomes. Recognition is determined from chart/forest completion, complete/partial root coverage and required evidence. Projection is not-requested, complete, limited or unavailable. A complete root may remain recognized when its optional AST projection is limited; any downstream consumer that requires the expanded tree must honor the projection limit. The aggregate limit flag may remain for convenience, but it cannot replace the separate parser/forest and projection limit names/values.

The candidate contract must stop requiring a non-empty materialized ParseAlternative for outcome=recognized. A complete root reference and its exact source coverage are the recognition evidence; ParseAlternative is only a bounded projection. Validate packed forest token IDs against the candidate's source token set, then validate complete-root, partial-root and forest-only coverage separately. Do not require every forest node's tokens to appear in a projected AST.

#### Target algorithm

1. Run bounded Earley and retain the SPPF, root_node_id and root_node_ids.
2. Convert forest nodes without dropping exact start/end boundaries.
3. Partition root_node_ids by exact source interval. Process all roots covering the exact requested interval first; retain root_node_id as the complete-root anchor but do not discard other full-span roots. Process partial roots separately and mark them partial. Do not use the default ascending-span order for public selection. Within full-span roots, preserve domain-specific calculus/reaction roots alongside generic alternatives and report which root/production reaches the cap. If no complete root exists, process partial roots by descending coverage and mark them partial.
4. Read family/profile/prerequisite alternatives from packed root and descendant metadata.
5. Deduplicate packed structures by a canonical signature of node kind, exact interval, ordered token IDs, child structure, family/profile and meaning-bearing evidence attributes. Keep production IDs as provenance. Merge only equivalent structures with identical prerequisites and output behavior.
6. Retain distinct profiles, families, evidence prerequisites and source coverage. Do not globally discard strict token-ID subsets; represent nested expressions through parent-child edges and preserve independent partial roots.
7. Materialize an AST only when requested by a consumer, and only for the selected root/structural alternatives under a separate deterministic work budget.
8. Apply the public AST projection cap after complete/partial root selection and root-level structural deduplication. A partial-root cap is reported separately and cannot set the complete-root limit status. Preserve all packed roots when the AST projection is limited.
9. Report chart steps, chart states, packed alternatives per state/node, forest nodes, root counts, structural deduplication, AST combinations, ASTs emitted and omitted projections separately. Configure chart/state/node/forest limits independently from the AST projection cap; do not derive one from another. Preserve the exact parser and projection limit names/values. Do not normalize max_alternatives_per_state or max_alternatives_per_node into the public max_parse_alternatives limit.

No scheduling heuristic may silently discard a family/profile. If the projection budget cannot produce the requested tree, return the packed root and an explicit projection-limit outcome.

#### Required tests

- Full-span integral and reaction roots exist independently of AST projection.
- More than 64 alternatives on a partial Content root do not set limit_exceeded for the complete root.
- More than 64 generic full-span alternatives do not silently starve a later calculus-specific full-span root; the diagnostic identifies the exact root/production that reaches the cap.
- All root_node_ids whose intervals equal the requested input are selected before partial roots; root_node_id remains the complete-root anchor, and root enumeration order cannot change the complete result.
- More than 64 child combinations do not by themselves trigger the public AST alternative cap.
- More than 64 distinct public AST interpretations trigger the public projection limit while preserving the packed roots.
- Structurally equivalent trees with different production IDs deduplicate and retain all derivation provenance.
- Different profiles/families/evidence prerequisites remain separate.
- Partial/nested roots with overlapping token coverage survive exact interval selection.
- Forest-only source tokens remain serializable and valid in NotationCandidate when no AST projection covers them.
- A complete packed root with a limited AST projection retains recognition outcome = recognized and projection outcome = limited; a consumer requiring the AST does not treat it as projection-complete.
- Earley per-state/per-node alternative limits, chart/forest limits, materialization-work limits and public AST-projection limits have distinct outcomes.
- Deterministic replay yields identical root references, packed forest and bounded AST ordering.

#### Current disposition

Focused CI run [50166184548](https://github.com/balajit/learning_platform/actions/runs/50166184548) remains **3 failed, 86 passed**. The integral failure is confirmed to be a root-selection/public-projection defect: the complete-root anchor is available but the materializer processes all root IDs together; the first candidate is differential-term, but the assertion does not report its exact span. The cap may be reached by a partial span or by generic full-span alternatives before a later calculus-specific root. The two chemistry projection failures separately hit the 20,000-combination budget and still require their own raw-forest trace. The current Cartesian-product policy is not accepted as the final materialization algorithm. P4-M2-07 and the chemistry projection failures remain open; M2 corpus qualification is separate and open.


#### Candidate accounting and limit-name correction

The current V1 candidate builder derives grammar production IDs, family labels, parse ambiguity, complete grammar coverage and grammar-evidence token IDs from the materialized alternatives. Its model validator requires every serialized forest node's token IDs to be a subset of grammar-evidence token IDs, and a recognized candidate must contain a materialized alternative. These constraints couple recognition to AST projection.

The target candidate derives recognition metadata from complete/partial root references and packed alternatives. Preserve four distinct source-token dispositions: covered by a complete root; covered only by a partial root; present only in packed substructure; and not covered by any grammar/forest node. Validate forest token references against the candidate's source tokens, not against the subset covered by projected ASTs.

The current materializer also maps Earley max_alternatives_per_state and max_alternatives_per_node failures to max_parse_alternatives. This is incorrect because packed-forest storage limits and public AST projection limits have different units. Preserve their exact limit names/values. The public projection cap is not a substitute for chart/forest bounds. The same max_alternatives argument currently controls the public AST cap and is used to derive Earley state/node caps (max(32, max_alternatives) and max(64, max_alternatives * 2)); these must become independently named configuration values rather than coupled limits.


### 4.2.1 Chemistry formula and reaction productions

Chemistry is a family extension of the shared grammar, not a separate parser. The V1 chemistry grammar must consume source-addressed element-symbol candidates from one neutral, versioned periodic-table registry and preserve the original whole-token interpretation alongside any element-symbol subspan segmentation.

The target formula productions are:

FormulaSequence concatenation requires contiguous source intervals or an explicitly qualified chemistry-formatting adjacency. Do not bridge ordinary prose whitespace or join separated identifiers merely because each token is an element symbol.

- FormulaSequence := FormulaUnit | FormulaSequence FormulaUnit
- FormulaUnit := ElementUnit | FormulaGroup
- ElementUnit := ElementSymbol [AtomCount]
- FormulaGroup := OpenParen FormulaSequence CloseParen [GroupMultiplier] | OpenBracket FormulaSequence CloseBracket [GroupMultiplier]
- ChemicalFormula := FormulaSequence [Isotope/Charge attachments]
- ChemicalSpecies := [StoichiometricCoefficient] ChemicalFormula [PhaseMarker]
- ReactionSide := ChemicalSpecies | ReactionSide ParticipantSeparator ChemicalSpecies
- ChemicalReaction := ReactionSide ReactionArrow ReactionSide

These are design-level shapes; each terminal/attachment must retain its exact source interval, token identity and evidence prerequisite. The exact production inventory must avoid duplicate coefficient/phase rules and preserve only rules with distinct syntax, evidence or structural effect.

The number roles are not interchangeable:
- AtomCount attaches to an element.
- GroupMultiplier attaches to a closing group.
- StoichiometricCoefficient attaches before a complete species.

A script-like count or charge requires SD-06 base-attachment evidence or an explicitly qualified textual convention. Isotope mass/atomic-number roles retain their own attachment scope. Empty or unmatched groups, invalid symbols, zero/out-of-range multipliers and incomplete formula components remain unresolved.

A plus sign between species is a participant-separator role only when complete species compose on both sides; preserve generic addition and supported superscript-charge alternatives where independently licensed. A reaction-arrow registry entry is a candidate role, not a reaction assertion. Reaction conditions/catalysts attach only with SD-07 geometry/ownership evidence.

The primary formula representation is an ordered source-backed tree. Aggregate element counts are derived for optional balance validation; no bonds, valence, molecular identity or reaction mechanism are inferred. Atom/charge balance is a separate validation result and never changes the source formula/reaction.

### 12.17 Chemistry domain vocabulary and formula composition — 2026-12-17

The current V1 grammar has no nested ChemicalFormula group productions. The legacy chemistry_profile.py can parse nested groups and hydrates, but it is called by the legacy emitter after generic reconstruction, returns aggregated element counts rather than a source-addressed formula tree, and is not the V1 recognizer. Do not import it into V1 or create chemistry_helper.py. Hydrate-component parsing and baseline ASCII charge forms are deliberately deferred because they are not required by the current M2-02 family matrix.

The current element-symbol vocabulary is duplicated: chemistry_profile.py has _ELEMENTS and notation_grammar.py has _ELEMENT_SYMBOLS. The legacy math helper's symbol registry marks a broader set of reaction-arrow candidates than the hardcoded V1 Earley terminal set. The private precedence-parser branch in notation_grammar.py has a third, different hardcoded set, including <-> and =>, which are not in the legacy reaction-arrow registry. Replace these copies with one neutral, versioned data-only registry for the 118 element records and reaction-arrow candidate glyphs. V1 must not depend on the legacy parser module to access this data.

V1 tokenization can split a source token such as NaCl into Na and Cl subspan edges. Both edges share the original token ID and carry lexical_subspan/source-order attributes. The current PackedParseNode projection omits terminal-node attributes, so the packed candidate does not preserve the exact per-element subspans when the AST projection is absent. Preserve terminal text, lexical_subspan, source-order and exact start/end boundaries in the packed forest/candidate representation.

The current V1 grammar supports element/sequence candidates, formula concatenation, atom-count, isotope, script-charge, phase, coefficient, reaction-side and reaction-arrow productions. It lacks nested formula groups, group multipliers and geometry-attached reaction conditions/catalysts. ReactionSide currently reuses the generic additive terminal; the target design uses a distinct participant-separator role while preserving mathematical addition and supported superscript-charge alternatives. Hydrate components and baseline ASCII charge handling are deferred because they are not required by the current M2-02 family matrix.

The legacy reaction participant splitter requires whitespace around plus. V1 must compose from explicit token roles and neighboring complete species. The current V1 ReactionSide production reuses the generic additive terminal, so the participant-separator role must be made explicit without suppressing ordinary mathematical addition. Add compact and spaced reaction regressions. The current V1 reaction-arrow set must match the authoritative registry while retaining the separate generic relation/mapping interpretation specified in EQB-01.

Required tests include Co versus CO, NaCl subspan lineage, In/As prose collisions, H2O, Ca(OH)2, nested groups and group multipliers, NH₄⁺/SO₄²⁻, isotope scope, all configured arrow candidates, compact/spaced reaction sides, phases, incomplete/malformed groups, and geometry-supported conditions. Hydrate components and baseline ASCII charge forms remain deferred until an approved source example or parity requirement triggers separate work. Test the packed forest and candidate serialization when no AST projection is materialized.


#### Chemistry deferrals

Hydrate-component parsing and baseline ASCII charge forms are legacy capabilities, but they are not required by the current M2-02 CHEM-01/02 matrix. They are deliberately deferred from V1. The legacy chemistry_profile.py and its tests remain unchanged. Reconsider only when a production V1 consumer, owner-approved legacy-parity requirement or independently adjudicated V1 source example demonstrates the need. Until then, preserve such input as unsupported/ambiguous rather than introducing speculative productions or fields.


### 4.2.2 Quantity and physics-style pattern productions

The target quantity grammar is:

- MeasuredValue := Number | Number PlusMinus Number
- Quantity := MeasuredValue UnitExpression
- UnitExpression := Unit | UnitExpression UnitProduct Unit | UnitExpression UnitQuotient UnitExpression | UnitExpression UnitPower Number | UnitExpression UnitAdjacency Unit

These productions preserve the generic arithmetic parse of plus-minus and all variable/unit alternatives. The unit attaches to the complete MeasuredValue, not only the central number. Superscript unit powers require SD-06/M3 attachment evidence; explicit caret powers may be parsed linearly.

The unit vocabulary is one neutral, versioned, data-only registry with explicit legacy and V1 support profiles. It preserves the legacy 21-symbol set and the current finite V1 44-symbol set without broadening legacy behavior. The V1 lexical rule ID already carries the unit vocabulary version; keep it. Add °C as a V1 compound unit symbol required by QTY-01. The lexicalizer must recognize °C as a single token and as contiguous degree-sign/C observations, preserving exact source intervals and separate symbol/identifier alternatives. Do not add a complete SI registry, arbitrary prefix expansion, dimensions or conversions.

Physics-style patterns are syntax-only alternatives. Do not create a PhysicsEquation model. Define explicit pattern rules over complete Quantity candidates, explicit vector/tensor notation, configured differential/operator structures and attached uncertainty. A calculus family label alone is not sufficient. Always retain generic algebra/relation candidates.

The M2-02 PHY-01 matrix permits a generic and physics-style alternative for F=ma, while the current test chooses generic-only. Treat this as an acceptance ambiguity until the exact syntax template and negative controls are approved. Do not infer variable meanings or physical laws to force the pattern.

### 12.18 Quantity/unit and physics-style qualification — 2026-12-17

The current implementation has three inconsistent unit vocabularies: the legacy MathSymbolSpec registry has 21 unit symbols; math_reconstruction._PHYSICS_UNITS duplicates those 21; V1 notation_candidates.py has 44 symbols under version 1.2. The V1 set omits °C, despite QTY-01's 20 °C example. Its lexicalizer emits unit candidates only from the all-letter branch, so degree-sign tokens are not recognized as a compound unit.

V1 Quantity productions accept a number plus UnitExpression. UnitExpression supports unit atoms, products, quotients, powers and juxtaposition. There is no measured-value uncertainty/tolerance production for 1.2 ± 0.1 m. Superscript unit powers remain subject to SD-06/M3.

The current physics_style.composition production wraps Relation and is retained if any descendant has quantities_units, vector_calculus or calculus family evidence. Replace this broad gate with explicit syntax patterns; calculus-only relations must not automatically receive a physics-style label. The generic relation always remains.

The legacy PhysicsExpressionProfile is descriptive hints only: unit_bearing checks a prior digit token against a small unit set; uncertainty detects any plus-minus glyph; equation_group means any relation; vector/tensor are notation hints. MathReconstructionResult.domain_classification remains unknown_scientific_expression. Do not turn these hints into a physics semantic model.

Add tests for registry reconciliation, °C one-token/split-token recognition, quantity uncertainty, unit alternatives, generic calculus controls, explicit vector/tensor and derivative patterns, prose controls, and preservation of generic algebra. Resolve the F=ma matrix/test acceptance ambiguity and v²=u²+2as expectation before implementation.

### 12.19 Additional open qualification items

| ID | Evidence | Required correction | Status |
|---|---|---|---|
| P4-M2-14 | QTY-01 includes 20 °C; V1 unit set omits °C and lexicalization only admits all-letter unit tokens. | Add compound °C unit candidate, including contiguous split-token source spans; preserve alternatives and increment unit vocabulary version. | OPEN — M2 scope gap |
| P4-M2-15 | QTY-01 includes 1.2 ± 0.1 m; V1 Quantity only accepts Number + UnitExpression. | Add MeasuredValue uncertainty/tolerance composition and preserve generic plus-minus arithmetic. | OPEN — M2 scope gap |
| P4-M2-16 | PHY-01 permits F=ma as generic plus physics-style pattern; current test expects generic-only. | Adjudicate exact syntax template and negative controls before changing matrix/test/code. | OPEN — acceptance ambiguity |
| P4-M2-17 | Legacy 21-symbol unit set is duplicated in MathSymbolSpec and _PHYSICS_UNITS; V1 uses a separate 44-symbol set. | Establish one versioned data registry with explicit legacy/V1 support profiles. | OPEN — vocabulary consolidation |
| P4-M2-18 | Physics-style candidate is Relation plus any quantities_units/vector_calculus/calculus family. | Replace broad family gate with explicit pattern catalog; calculus-only relation is not sufficient. | OPEN — pattern precision |



### 4.2.3 Calculus and integral productions

The target grammar must make the integral's structural roles explicit:

- IntegralOperator: exact integral operator token.
- IntegralBounds: optional lower and upper bound components, each with its own source interval and attachment evidence.
- IntegralBody: integrand expression.
- DifferentialAttachment: differential symbol and variable/variable expression.
- IntegralApplication: parent linking operator, bounds, body and differential attachment.

Definite integrals carry the supported lower and upper bounds. Indefinite integrals omit bounds. The body is not folded into a generic DifferentialTerm node; the differential remains a separate attachment. A standalone DifferentialTerm is a complete Content candidate only when it covers the requested source interval. Within a full integral it is a partial substructure, not a competing complete root.

Keep function-name/identifier ambiguity and genuine precedence alternatives. Do not evaluate or simplify integrals. Higher-order and mixed derivative productions preserve d/partial identity and order. Exact duplicate derivative production pairs must be consolidated only after equality of LHS, RHS, node kind, family, profile, attributes and prerequisites is verified; retain all historical production IDs as provenance.



### 12.20 Calculus root and integral structure — 2026-12-17

The current integral grammar has a bounded form whose children are the integral terminal, lower marker/bound, upper marker/bound and DifferentialTerm. DifferentialTerm contains an Expression plus DifferentialAtom. It also has an unbounded form and a standalone Content -> DifferentialTerm route. The standalone route is valid when the requested source region is exactly a differential term; inside a full integral it is a partial root/substructure.

The target IntegralApplication links distinct components:
- IntegralOperator: exact operator token and identity.
- IntegralBounds: optional lower and upper bounds with exact attachment evidence and source intervals.
- IntegralBody: the integrand expression.
- DifferentialAttachment: differential symbol and variable/variable expression.
- IntegralApplication: parent linking operator, optional bounds, body and differential attachment.

The root-selection defect is verified. The Earley call passes stop_after_full_span=True, but the result still contains partial Content roots in root_node_ids. root_node_id identifies one complete root; root_node_ids contains all complete and partial roots. The materializer ignores the anchor and iterates root_node_ids in ascending span order. It applies the 64-alternative cap per token span and sets one global limit flag when any span reaches the cap; strict-subset filtering occurs later. The integral failure's first candidate is a differential_term_candidate; the current assertion does not print its exact root interval. Partition all root_node_ids by exact interval, process every complete root before partial roots, and give partial roots separate status/limit accounting.

The materializer also enumerates child Cartesian products without intermediate deduplication. Its tree signature includes production_id but omits attributes. Exact duplicate derivative productions exist: derivative_ratio.identifier.v1/v2 and derivative_ratio.expanded.v1/v3. Consolidate only these verified identical definitions, retaining all production IDs as provenance. Structural identity includes node kind, exact source interval, ordered token IDs, child structure, family/profile assignments and meaning-bearing attributes. Preserve genuinely distinct function/identifier and convention alternatives.

The latest focused CI run 50166184548 remains 3 failed / 86 passed. The integral case reaches max_parse_alternatives after 3,053 derivation combinations; the Earley chart limit is not reached. The two chemistry failures separately reach the 20,000 materialization-combination budget and require their own trace. Do not increase either limit or replace Earley/SPPF.

## 13. Joint notation graph interface — EQB-07 (2026-12-18)

The Earley/SPPF architecture remains selected for ordered text-token parsing. It is not expanded into a general two-dimensional graph parser. The spatial composition responsibility belongs to the bounded joint solver specified in Part 24 §4.4.

**Input contract:** the parser receives an ordered token stream/interval with exact source references and returns complete/partial SPPF roots, exact boundaries, derivation provenance and independent chart/forest limit outcomes. A geometry-seeded operand group is converted to an ordered source-token interval/sequence and submitted as a bounded parse request. Arbitrary path/image components are never fabricated as text terminals.

**Joint binding contract:** the solver binds parse roots to source-addressed geometry candidates through typed grammar role slots and constraints. Examples: numerator/denominator roots bind to a separator candidate; a base/script pair binds to a measured attachment candidate; matrix-cell roots bind to row/column geometry. Parse-root boundaries constrain geometric scope, while geometric candidates seed parse intervals and may reveal structures absent from a flattened owner-line parse.

**Non-goals of Earley:** it does not compute spatial relationships, classify a bar as fraction/minus/underline, infer script attachment, build matrices from visual alignment, or assign semantic roles from geometry. The graph solver handles those relationships and asks Earley for operand parses as needed.

**Correctness/qualification:** parser correctness (token interval, grammar root, SPPF and resource limits) and joint structure correctness (component membership, geometry constraints, global resolution and ambiguity) are separate test dimensions. Required ablations demonstrate geometry-seeded parsing and grammar-constrained geometry. A text parse alone cannot upgrade a spatial candidate to accepted structure; geometry alone cannot assign a notation role.

## 14. Semantic oracle and parser qualification boundary — EQB-09

Parser unit tests must not derive expected parses from parser output or source-oracle heuristic candidates. Maintain separate fixtures for token-lattice/grammar mechanics with hand-authored unit expectations; source/P1/P2 correspondence with exact source observation expectations; human-adjudicated semantic notation alternatives and dispositions; geometry/grammar joint-structure expectations; and optional projection/rendering expectations.

The current 44-case source-oracle suite has no approved semantic parse. Its generated candidates and parse_status=not_produced are source inventory evidence only. The current tests do not qualify grammar correctness or the joint resolver. Do not call them semantic parser tests.

For a semantic parser case, record the fixture revision, source PDF hash, ordered source atoms/tokens, exact P2 locators, canonical owner path, production IDs/grammar version, expected complete/partial SPPF roots or accepted/ambiguous/unsupported disposition, competing alternatives, rationale and independent human reviewer. Keep AI self-adjudication in a separate non-authoritative field. A case without human approval remains pending, even when a unit test or source-accounting test passes.

The 44-case corpus is a starting seed, not full family qualification. Require matched positive/negative/ambiguous/malformed cases and held-out evaluation by source document/template. The end-to-end qualification path must include PDF capture, source binding, geometry-seeded parse intervals, Earley/SPPF, joint graph resolution, canonical owner composition and serialize/reload. A parser-only CI pass cannot close M2-03.

## 15. Current parser verification and qualification boundary — 2026-12-18

### Focused CI result

Run [M2 Parser Focused CI #1811](https://github.com/balajit/learning_platform/actions/runs/50233339871) completed successfully against commit `6e8a2a53754acf5485a21bac8f9cfa04e48c045f`. The workflow job executed seven test modules and the log reports **121 passed, 1 warning**: notation grammar; Earley parser; notation composition contract; notation candidate contract; notation reconstruction; scientific symbol registry; and chemistry profile.

This is the current focused parser/grammar/chemistry/composition regression result. It supersedes the historical three-failure snapshot in §§12.15–12.16 for the tested modules. Keep the historical traces because they explain the defect and the fix sequence; do not present them as the latest CI state.

### What this run does not establish

The workflow command did not run `tests/unit/test_notation_source_oracle.py` or `tests/integration/test_notation_pdf_generator_e2e.py`. It did not rebuild the 44-case source oracle at current HEAD, run P1/P2 capture for the six imported-LaTeX pages, establish canonical owner paths, or exercise the complete joint graph → canonical owner → serialize/reload path.

The authoritative 2026-12-18 owner decision record classifies five original v1 fixtures as invalid for their declared purposes and leaves `mixed_math_table_layout` and `footnote_ambiguous` open. No fixture or recognizer changes were authorized by that record. Preserve v1 and create separately versioned v2 cases only from explicit correction specifications. The 44-case F-01 adjudication CSV remains unfilled; AI recommendations are not human approval.

### Current disposition

- **Parser architecture:** selected (bounded Earley/SPPF).
- **Focused parser/grammar/chemistry/composition regression:** green (121 passed).
- **M2-03 semantic oracle:** open.
- **Current-head P1/P2 source correspondence:** not requalified by run #1811.
- **Six imported-LaTeX pages:** blocked pending the missing `equation_corpus.pdf` and capture.
- **Canonical owner-path and held-out matrix:** open.
- **Joint M2/M3 and full Stage 4_M end-to-end qualification:** open.

Do not raise resource limits or reopen the parser architecture based on the historical failures alone. Reopen implementation only if a new reproducible regression or current evidence demonstrates a correctness, determinism, performance or bound-accounting defect. A focused parser CI pass is not a semantic corpus qualification.
## 16. P0-2 source-corpus boundary — run #1822 (2026-12-18)

Run [#1822](https://github.com/balajit/learning_platform/actions/runs/50236411196) reconfirmed the parser-focused job at 121 passed. The separate M2-03 job built the six-page TeX corpus and ran current-head P1/P2 source-capture tests. Its imported-LaTeX locator test passed; the six imported pages are linked at page scope only, with no source-to-character mapping inferred. The equation suite reports 12 supported and 10 partial source-binding cases.

The M0 source-evidence test failed at the evidence-ledger uniqueness assertion (79 rows, 75 unique observation IDs), before expected-source-evidence and archive/index identity comparisons. This is a P1/P2 evidence-ledger qualification issue, not evidence that Earley/SPPF recognition failed. The next run exports the full evidence ledger so shared selector matches can be distinguished from duplicate P2 locators.

The five invalid v1 fixtures and two open owner dispositions remain as specified by the 2026-12-18 owner decision record. Semantic adjudication, canonical owner paths, held-out coverage and joint M2/M3 qualification remain open. Do not reopen the selected parser architecture on the basis of this source-binding failure.

## 17. Source-evidence selector sharing is not a parser regression

Run #1823's raw M0 evidence ledger shows 79 evidence rows and 75 unique observation IDs because multiple distinct selectors in the owner-invalidated `chemistry_formula` v1 case match the same P2 text spans. The 17 non-invalidated cases match the source-evidence and archive/index baselines exactly (52/52). The M2-03 test now scopes strict identity qualification to those 17 cases while preserving the five invalid v1 cases as diagnostics. This changes qualification scope according to recorded owner decisions; it does not change the Earley/SPPF parser, grammar, forest or AST projection architecture.

## 18. Current P0-2 evidence and v2 candidate boundary

Runs [#1824](https://github.com/balajit/learning_platform/actions/runs/50239433929) and [#1825](https://github.com/balajit/learning_platform/actions/runs/50240340562) passed the parser-focused job (121 passed) and the M2-03 source-corpus job (12 passed). Run #1825 also generated the three visual-only v2 candidate PDFs in [artifact 17202051370](https://github.com/balajit/learning_platform/actions/runs/50240340562/artifacts/17202051370). Strict M0 source correspondence is qualified for 17 cases; five owner-invalidated v1 cases remain diagnostic-only. The six imported-LaTeX pages are linked at page scope, not character scope. The v2 candidate suite contains only visual/source-addressing proposals for fraction bars, vector-arrow primitives and chemistry charge glyphs; it is generated for review and is not admitted as semantic gold or production input. No parser architecture decision changes.

## 19. Current-head M2 implementation reconciliation — 2026-12-18

The current source contains several behaviors previously listed as open implementation gaps in §§12.17–12.20: the shared scientific-symbol registry (118 elements, reaction arrows, 21 legacy units and 45 V1 units including `°C`), compound Celsius lexicalization, measured-value uncertainty composition, explicit optional physics-pattern productions, chemistry-context reaction-arrow role separation, and bounded Earley/SPPF root/forest handling. Their source-level presence is not a substitute for running the focused tests.

Recent contract work also makes the M2 boundary stricter:
- exact lexical subspans retain only their matching P2 character locators and half-open source ranges;
- packed forest nodes/derivations are immutable typed records with terminal and derivation attributes preserved in JSON;
- the P3 notation stage is available through the existing V1 specialist registry, and its versioned result validates source-token and page/facet accounting before serialization/reload.

See Part 28 §19.21 for the commit ledger and exact focused test commands. Keep M2-03 semantic-oracle adjudication and the joint M2/M3 end-to-end qualification open. In particular, F=ma and v² pattern candidates remain non-semantic syntax alternatives; do not promote them to physical-law acceptance.

