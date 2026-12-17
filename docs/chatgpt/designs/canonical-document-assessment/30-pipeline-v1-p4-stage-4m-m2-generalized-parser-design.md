# M2 Parser Architecture and Implementation Design

**Status:** Earley engine and SPPF prototype implemented; focused engine/adapter tests pass in CI. Public parser-entry-point migration and end-to-end qualification remain open.  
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
- Reconstructing fractions, radicals, matrices, vector accents or other two-dimensional geometry from flattened text. SD-07 owns geometry evidence and reconstruction.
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
- `ChemicalSpecies`, `ChemicalFormula`, `ChemicalReaction`;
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

A missing prerequisite yields a pattern/partial candidate with the missing evidence identified; it must not be silently promoted to structurally recognized. SD-05 must not fabricate geometry or script-position evidence.

### 4.4 Earley chart and packed forest

Use Earley prediction, scanning and completion over lattice edges. A chart state is keyed by production ID, dot position, origin boundary and current boundary. The chart deduplicates equivalent states while retaining packed derivation references. The SPPF is keyed by grammar symbol and complete source interval; a packed alternative records production ID, child-node IDs, terminal token IDs and evidence attributes.

The forest is the primary parse representation. Materialized `ParseNode` trees are bounded projections for existing consumers/tests, not the authoritative ambiguity store. Distinct derivations that share the same symbol and interval share a forest node. Distinct lexical interpretations remain distinct packed alternatives.

The parser must preserve:
- full source span in every forest-node key;
- deterministic source-order token IDs;
- root-node IDs in root alternatives;
- script-position evidence IDs and measurement status;
- production IDs, family labels, profile/version metadata;
- all limit information and unconsumed source tokens.

### 4.5 Recognition outcomes

Parsing and evidence adjudication remain separate. A successful grammar derivation alone does not prove that a visual construct has the necessary geometric/script evidence. The caller must preserve SD-05's explicit outcomes: EXPLICITLY_IDENTIFIED, STRUCTURALLY_RECOGNIZED, PATTERN_ONLY, PARTIALLY_RECOGNIZED, AMBIGUOUS, UNSUPPORTED and INSUFFICIENT_EVIDENCE. No opaque weighted confidence score is introduced.

## 5. Resource and correctness invariants

- Maximum region tokens, lexical edges per interval, nesting depth, chart states/steps, packed alternatives per interval and returned roots are explicit configuration.
- Every bound is checked before unbounded allocation/expansion.
- If a bound is hit, return `limit_exceeded=true`, the exact limit name/value and affected source interval; preserve the unconsumed tokens.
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
| SD-07 | Supplies neutral geometry primitives/relations and later expression-structure results. SD-05 does not reconstruct bars, radicals, matrices or vector accents from flattened text. |
| SD-08 | Consumes source-ordered inline candidates and inserts them into mixed prose without reordering or absorbing adjacent prose. It does not change parser boundaries. |
| SD-09 | Consumes equation candidates and layout evidence; separately decides display placement, line grouping, alignment, labels, continuation and derivation relationships. It must not merge expressions because they share a display region. |

## 7. Migration plan

No production V1 data or persisted parser artifacts exist. Follow the repository's clean-design rule: update the in-development contract and all dependents together; do not add compatibility aliases or legacy parser fallbacks.

1. Add this design and record the explicit Earley decision.
2. Implement the token-lattice and bounded Earley/SPPF engine behind `parse_notation_tokens`.
3. Retain the public dataclasses/result serialization where sound; remove Pratt profiles as the authoritative engine.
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

The branch contains `notation_earley.py`, a bounded Earley chart/SPPF engine, the SD-05 production catalogue and token-lattice adapter, plus `test_notation_earley.py`. Lark Earley with explicit ambiguity is used as a development reference; production does not delegate parsing to Lark. Focused CI run `50076780318` passed **78 tests** across `test_notation_grammar.py`, `test_notation_earley.py`, and `test_notation_composition_contract.py`.

**Blocking integration finding:** `parse_notation_tokens_earley()` and `materialize_sd05_earley_result()` exist, but the public `parse_notation_tokens()` implementation below still executes the legacy `_Parser` profile loop. Therefore the Earley engine is not yet authoritative for ordinary callers. The successful focused run proves the new engine and its dedicated adapter tests, not replacement of the production entry point. The old Pratt path must be removed or made unreachable, callers migrated, and the focused tests expanded to assert that the public entry point produces the Earley result/forest.

The current grammar catalogue also needs a production-by-production coverage review against SD-05 §4, with positive, negative, ambiguous and incomplete fixtures. Parser implementation remains open until public-path migration and those contract checks pass. Corpus qualification remains a separate gate.

## 11. Implementation exit criteria

M2 parser implementation is complete only when:
1. The authoritative engine is generalized Earley over lexical alternatives, not a Pratt profile loop.
2. The shared grammar covers every family in SD-05 §4 to the level explicitly supported by the available source evidence.
3. The packed forest retains competing lexical and syntactic derivations.
4. Source intervals, evidence references, hard boundaries, accounting and all explicit resource bounds are enforced.
5. Existing focused parser tests and newly added adversarial tests pass in CI.
6. The design and M2 progress docs accurately state implementation status and remaining corpus qualification gates.

**This exit criterion does not authorize claims that M2 is independently qualified or that SD-06/SD-07 graphical reconstruction is complete.**
