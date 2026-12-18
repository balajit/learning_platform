# 28 — Pipeline V1 P4 Stage 4_M.2: Bounded Notation Recognition Plan

**Status (reconciled 2026-12-18; branch HEAD `81815fbcc1a4a20c6d94a33eab4a24a1468b5ee7`):** M2-01 inventory and M2-02 family/evidence blueprint are complete. The public `parse_notation_tokens()` path uses bounded Earley/SPPF; integral completion waiters are indexed; the 20,000-step Earley bound and 64 public-alternative cap remain unchanged. Focused M2 Parser CI run [#1811](https://github.com/balajit/learning_platform/actions/runs/50233339871), against code/test commit `6e8a2a53754acf5485a21bac8f9cfa04e48c045f`, completed successfully: **121 passed** across the seven parser/grammar/chemistry/composition test modules. The run does not execute the source-oracle/P1-P2 corpus integration or the six-page imported-LaTeX corpus. M2-03 human semantic adjudication, corrected fixtures, current-HEAD source correspondence, canonical owner paths, matched/held-out coverage and joint end-to-end qualification remain open; M2 is not qualified. Detailed current disposition is in §19.17.  
**Decision date:** 2026-12-16  
**Repository baseline:** `feat/dev_canonical_model_impl_p4`  
**Scope:** Bounded, source-backed recognition of mathematical and scientific notation inside already established page and canonical-owner scopes  
**Governing design:** [Part 24 — Stage 4_M design](24-pipeline-v1-p4-stage-4m-mathematical-scientific-notation-design.md)  
**Predecessors:** [Part 25 — M.0 contract decisions](25-pipeline-v1-p4-stage-4m-m0-contract-decisions.md), [Part 26 — M.0 qualification progress](26-pipeline-v1-p4-stage-4m-m0-qualification-progress.md), [Part 27 — M.1 source-neutral evidence qualification](27-pipeline-v1-p4-stage-4m-m1-source-neutral-evidence-qualification-progress.md)  
**Primary solution contracts:** SD-05 lexical/grammar hypotheses, SD-06 neutral script measurements/candidates, SD-07 page-wide neutral geometry and structural hypotheses, resolved together in the Part 24 joint syntax–geometry solver

---

## 1. Executive decision

Stage 4_M is the complete mathematical/scientific notation handling capability for Pipeline V1 P4. It is governed by Part 24 and the coordinated solution contracts SD-05 through SD-09. It must not be reduced to a token scanner or to a small arithmetic-only feature set.

**M.2 owns bounded compositional notation recognition:** converting existing P1/P2-backed observations and M.1-qualified neutral evidence into deterministic, source-addressed notation regions, lexical alternatives, grammar productions, parse alternatives and explicit recognition outcomes. “Bounded” means explicit source/evidence boundaries, grammar/profile versions, ambiguity preservation, deterministic resource limits and complete accounting. It does not mean arbitrarily omitting the notation families already required by the governing design.

The Stage 4_M delivery sequence first qualifies neutral source evidence (M.1), then builds a joint grammar/geometry reconstruction vertical slice across M.2/M.3. M.2 establishes geometry-seeded operand-group parse requests and the shared solver; M.3 expands structural families and hardens global resolution in that same algorithm. M.4/M.5 compose the resulting artifact into paragraph/list/table owners, and M.6 handles display layout, rendering and corpus certification. M.2/M.3 are separate delivery gates, not separate inference systems.

Stage 4_M is not a symbolic algebra, equation-solving, correctness-validation, OCR/vision or chemical bond-line interpretation system. Those explicit non-goals in Part 24 remain. Within its intended syntax/handling remit, however, the notation families and source contexts in SD-05–SD-09 remain the target. The objective is faithful, evidence-backed handling with explicit ambiguity/unsupported outcomes—not a narrow green check for a few easy patterns.

**M.2 must reuse and qualify the current V1 notation foundation.** It must not create a parallel notation package, source-observation inventory, document tree or parser service merely to make the work appear greenfield.

## 2. Current-state assessment — verified branch baseline

The following repository facts were inspected on `feat/dev_canonical_model_impl_p4` for this plan.

### 2.1 Completed predecessor work

- **M.0 is closed.** The contract decisions, JSON-driven PDF generator, 22-case controlled corpus, independent expected-results file, P1/P2 source-evidence ledger, bounded parser-alternative experiment and complete-source-span composition tests are recorded in Parts 25–26. M.0 did not qualify notation recognition accuracy, select a production parser or implement partial-span replacement.
- **M.1 is closed for its bounded source/neutral-evidence scope.** Part 27 records the seven-fixture source-facet adjudication, source identity and provenance accounting, neutral geometry/paint contracts, accepted profile-v6 decision and their evidence boundaries.
- The current P1 archive and P2 source-observation index remain the only source-evidence authority. M.2 must not reopen the PDF or create a second extraction pass.
- M.1's deferred M1-B `0.5` measurement/baseline-reference qualification remains deferred and unqualified. M.2 must not silently calibrate, promote or depend on that measurement.

### 2.2 Existing V1 notation implementation

The current implementation is a set of specialist modules under `src/learning_platform/pipeline/v1/specialists/`, not a completed end-to-end notation specialist:

| Existing module | Verified responsibility | M.2 treatment |
|---|---|---|
| `notation_evidence.py` | Builds the archive-backed page spatial map and source-addressed observations from P1/P2. | Reuse as the evidence view; do not duplicate capture or identity. |
| `notation_relationships.py` | Builds owner attribution, neutral script-position measurements, provider-sequence/geometry relationship candidates and page/owner scope qualification. | Reuse M.1-qualified facts and candidates; preserve candidate-versus-decision separation. |
| `notation_candidates.py` | Produces source-addressed tokens and lexical alternatives; currently includes a deliberately narrow line-oriented grammar for equality, additive/multiplicative operators, scripts, radicals and juxtaposition. | Extend behind versioned rules and an explicit supported-family matrix. Do not treat current pattern detection as full parsing. |
| `notation_resolver.py` | Produces neutral script-base candidates and bounded typed decisions/structures; the current accepted structure kinds include fractions and script attachments. | Extend only where source evidence and grammar preconditions are met; retain ambiguous/unresolved hypotheses. |

The current candidate tokenizer preserves whole alphabetic runs as identifier/prose alternatives rather than guessing variables or splitting arbitrary words into chemical symbols. The unit vocabulary is deliberately finite. Current grammar evidence is line-oriented and limited; it does not yet provide the generalized compositional grammar, complete precedence model, domain productions or broad structural resolver described in Part 24.

The resolver's neutral script-base candidates explicitly report their measurement as unqualified. The current implementation must not turn those provisional candidates into accepted exponent/subscript/charge/isotope roles by assuming the deferred M1-B measurement is calibrated.

### 2.3 Existing tests and experiments

- `tests/unit/pipeline/v1/specialists/test_notation_relationships.py` exercises archive-backed evidence, owner scoping, candidate tokenization, neutral script hierarchy, ambiguity and resolver behavior.
- `tests/unit/test_notation_recognition_alternatives.py` evaluates an experimental SymPy/Lark LaTeX subset. Its own tests show that matrix and chemistry markup are unsupported and that its slash-chain grouping differs from the project's accepted left-to-right convention. It is an alternatives experiment, not a production recognizer.
- `tests/unit/pipeline/v1/specialists/test_notation_composition_contract.py` qualifies complete-source-span Equation composition across standalone, paragraph, list-item and table-cell contexts. It does not qualify partial-span splitting/replacement or recognition accuracy.
- The M.0 generated corpus has 22 PDFs and independent expected outcomes/evidence selectors. The expected notation outcomes are not yet assertions against a production recognizer. There are six multi-case control groups and six singleton exploratory groups; this is not yet a fully pair-matched benchmark for every family.
- The final M.1/notation worker regression was included in GitHub Actions Run #1085. That run is predecessor regression evidence, not an M.2 recognition-accuracy result.

**Conclusion:** there is meaningful reusable code and regression coverage, but no M.2 production-recognition qualification. M.2 is an extension and evidence-qualification task, not a claim that recognition is already complete.

## 3. M.2 objective and output contract

For each in-scope owner-bounded candidate, M.2 must be able to produce:

1. exact token/source-observation references and lexical alternatives;
2. one or more versioned grammar/production matches, or an explicit no-match outcome;
3. zero or more source-supported structural hypotheses and their required component membership;
4. a deterministic resolution result, retaining alternatives when constraints do not select one;
5. a recognition disposition and reason, distinct from geometric candidate status;
6. P3 material claims/evidence/alternatives/dependency scope where the interpretation is material;
7. producer, rule, vocabulary, grammar, convention-profile and resolver versions;
8. explicit resource/limit status and references to all unprocessed source units; and
9. exact provenance back to the P2 observation identity and nested archive locator.

M.2 must keep the following concepts separate:

- captured source observation vs derived spatial observation;
- lexical alternative vs grammar candidate;
- neutral geometric relationship candidate vs accepted notation relationship;
- expression structure vs canonical document owner hierarchy;
- syntactic recognition vs semantic interpretation;
- recognized/pattern-only/partial/ambiguous/unsupported/insufficient evidence/limit-exceeded outcomes; and
- recognition result vs downstream rendering success.

The external canonical boundary remains one complete Equation for one complete expression. Internal tokens, grammar nodes, parse forests, SLTs and intermediate fragments must not leak as separate canonical equations.

## 4. Proposed bounded recognition envelope

The precise family/version matrix is an M.2 entry decision, not something to infer from a handful of passing examples. The following is the recommended initial envelope to take through M.2-01 and M.2-02 and then freeze before expanding implementation.

| Family / construct | Initial M.2 treatment | Required restraint |
|---|---|---|
| Numbers, identifiers, single symbols, operators, delimiters, punctuation and whitespace | Recognize lexical alternatives from source characters and preserve exact source ranges. | Do not classify ordinary words as variable sequences without a grammar/context rule. |
| Basic arithmetic/algebra | Bounded productions for operands, unary signs, additive/multiplicative operators, equality/relations, grouping and explicitly versioned precedence/associativity. | No solving, simplification, equivalence checking or mathematical correctness claims. |
| Fractions | Accept only when the bar/path and complete numerator/denominator component membership are source-supported and unambiguous. | Competing bars, underlines, subtraction rules and incomplete operands must remain rejected/ambiguous/unresolved. |
| Radicals | Accept only a supported radical symbol/path with source-supported radicand scope. | A radical glyph alone does not establish the full radicand. |
| Raised/lowered scripts | Preserve script groups, neutral positions and base alternatives. Accept semantic attachment only when a separately qualified structural rule establishes it without depending on M1-B's deferred `0.5` measurement. | No automatic exponent, index, charge, isotope or atom-count assignment from position alone. |
| Quantities and units | Support a finite, versioned initial unit vocabulary and explicit quantity/unit productions where adjacency and ownership are supported. | Not a complete SI registry, dimensional analysis or unit conversion. Ambiguous letters remain alternatives. |
| Chemical formula/reaction notation | Decide a bounded initial subset from independently adjudicated cases: case-sensitive element-symbol candidates, simple formula grouping/counts, common charge forms and explicit text reaction arrows only where source syntax supports them. | Do not split arbitrary prose into element symbols; do not infer bonds from graphics; no balancing, reaction mechanism or chemical correctness. |
| Matrices/arrays, calculus, vector calculus, limits, sets/logic and specialist engineering/statistics notation | Preserve lexical/source evidence and explicit unsupported/partial outcomes unless an individual production is admitted by the frozen M.2 matrix with matched oracle cases. | Do not imply broad family support because a prototype or renderer accepts a string. |

M.2 may deliver a narrower family subset than this proposal if the independently adjudicated evidence does not support it. It must not broaden the matrix merely to consume all 22 generated cases. The accepted matrix must name supported productions, required evidence, negative controls, known ambiguities, and explicit unsupported cases.

## 5. Activities and work packages

The work packages below are the complete proposed M.2 activity set. They are ordered by dependency; later activities must not bypass an earlier unresolved contract or evidence gate.

### M2-01 — Baseline inventory and gap audit

- Freeze the exact branch head and inspect the four existing notation modules, P3 claim/evidence contracts, P2 resolver/index, page-layout inputs, processing limits and current tests.
- Map every existing token, lexical kind, grammar production, relationship kind, resolver structure, disposition and rule version to Part 24.
- Identify code paths that currently classify only patterns, return unqualified measurements, raise on limits, omit a terminal outcome, or do not preserve alternatives.
- Identify where current IDs are deterministic and where rule-version changes intentionally change identity.
- Produce a verified implemented/partial/missing matrix. Do not use proposed module names from historical blueprints as evidence that a package exists.

**Deliverable:** M.2 implementation gap matrix with source paths, current behavior, missing contract and owning work package.

**Exit:** every M.2 requirement maps to existing code to reuse, a bounded extension, or an explicitly deferred item.

### M2-02 — Freeze the supported-family and evidence matrix

- Select the exact initial notation families and grammar productions from §4 using the controlled corpus and real-PDF evidence.
- For each production, specify accepted lexical inputs, required token/component evidence, scope, exclusions, allowed alternatives and terminal outcomes.
- Specify which constructs can be recognized from text alone and which require M1-qualified drawing/geometry relationships.
- Define how unit and chemical-symbol vocabularies are versioned and reviewed; do not use an unbounded heuristic symbol registry.
- Explicitly mark unsupported or unqualified families. Preserve future extension points without claiming current support.

**Deliverable:** complete versioned family/construct × grammar × evidence × owner-context × oracle-requirement matrix, explicit convention-profile requirements, vocabulary governance and joint M2/M3 delivery-responsibility contract (see §§14.8–14.14).

**Exit:** every family and construct in Part 24/SD-05 is mapped to grammar responsibilities, required evidence, joint structural-resolution prerequisites, owner-context coverage, expected outcomes and independent oracle requirements. No production can be reported as recognized unless its production and evidence prerequisites are named. **M2-02 is complete as a blueprint; M2-03 remains a separate gate.**

### M2-03 — Author independent recognition oracles and adversarial controls

- Convert the M.0 expected-results file from capture/evidence selectors into independently adjudicated notation expectations for the admitted M.2 subset.
- Record source PDF hash, capture profile, page/region, exact P2 observation/nested locator, owner path, token/range expectations, expected productions/structure, accepted alternatives, expected disposition and adjudicator/version.
- Add matched positive/negative/ambiguous pairs for each admitted production. At minimum include prose lookalikes, ordinary underlines, minus signs, competing fraction bars, checkmarks, diagram arrows, footnotes, units-vs-identifiers, chemical-symbol-vs-word ambiguity, nested scripts, incomplete expressions and owner-boundary conflicts.
- Ensure expected results are authored/reviewed independently of recognizer output. The recognizer must never generate its own oracle.
- Add a held-out subset for final evaluation; do not tune rules against every final acceptance case.

**Deliverable:** versioned notation adjudication ledger, expanded controlled PDFs and independent expected-results oracle.

**Exit:** every admitted production has at least one positive, one negative and one ambiguous/incomplete case, plus a held-out case where feasible. Singleton exploratory cases are not reported as precision/recall evidence.

### M2-04 — Source-preserving tokenization and lexical alternatives

- Reuse the current P2-backed character observations and owner attribution. Validate archive ID, source-index digest, page identity and exact nested locator before tokenization.
- Define typed source ranges (half-open, with explicit offset unit/indexing convention) and exact mappings where provider/Unicode indexing differs.
- Preserve token boundaries, original text, whitespace, punctuation, source order, style/geometry facts and all source observation IDs. Never normalize away evidence.
- Expand lexical alternatives only for the frozen support matrix: numbers, identifiers, symbols, units, operators, delimiters, script characters, chemical-symbol candidates and unknowns.
- Keep alphabetic runs intact unless a declared production and independently qualified boundary rule justifies splitting them. Preserve all split/merge lineage through deterministic derived IDs.
- Keep text observations and non-text drawing/image components distinct; connect them only through explicit candidate relationships.
- Ensure unowned/unattributed observations remain visible and are not silently dropped.

**Deliverable:** versioned source-preserving token/lexical artifact and validators.

**Exit:** deterministic tokenization, exact source resolution, no source loss/duplication, stable replay for identical archive/profile/rule versions.

### M2-05 — Define and implement the compositional grammar and convention profile

- Define the grammar as composable productions shared by all owner contexts; do not create paragraph-, list-, table- or chemistry-specific parser forks.
- Make lexical vocabulary, notation productions, identifier/unit/chemical-symbol conventions, precedence/associativity and parser implementation independently versioned.
- Encode the accepted arithmetic conventions explicitly: grouping; exponent precedence/scope; unary signs; equal precedence and left-to-right treatment of multiplication/division and addition/subtraction; implicit multiplication; function application; relations; and delimiter nesting.
- Specify family-specific grammar behavior only where the M.2 support matrix admits it.
- Preserve parse alternatives and shared substructure when the same tokens support multiple parses. A parser's default precedence must never silently override the project convention.
- Define malformed, incomplete and open-boundary constructs as explicit partial/unresolved/unsupported results rather than exceptions or false complete parses.

**Deliverable:** versioned grammar and convention profile with executable productions and a conformance suite.

**Exit:** every admitted production has explicit syntax, precedence/associativity, malformed-input behavior and tests.

### M2-06 — Evaluate parser strategies and record the production decision

- Compare the existing deterministic V1 candidate/constraint baseline with at least one suitable ambiguity-preserving/generalized alternative on the same independent corpus.
- Evaluate a conventional parser, generalized parser or packed-alternative approach only as candidates; no algorithm is preselected by this plan.
- Use SymPy/Lark as a differential oracle only for its accepted subset. Its current matrix/chemistry failures and slash-chain convention mismatch are known constraints, not reasons to force it into production.
- Compare supported-family correctness, ambiguity preservation, false positives, source provenance, exact accounting, nested expressions, deterministic replay, complexity, maintainability and explicit limit behavior.
- Keep neutral geometry evidence production separate from the Earley text parser, but integrate both in one joint solver. Earley parses ordered text-token intervals; geometry may seed operand groups/parse requests, and grammar roots constrain geometric membership. Do not make a linear parser infer missing source components or force non-contiguous paths into character tokens.
- Record the chosen implementation and why rejected alternatives are not used. If the deterministic baseline remains best for the bounded scope, retain it and state the unsupported cases.

**Deliverable:** parser-strategy comparison report, decision record, dependency/license review if a new dependency is proposed.

**Exit:** a reproducible comparison exists and the production parser strategy is explicitly selected or explicitly deferred with a safe bounded baseline.

### M2-07 — Joint grammar/geometry structural recognition and global resolution

- Reuse the M1-qualified page spatial map, neutral script/geometry candidates and the existing bounded Earley/SPPF text parser.
- Generate geometric structural candidates independently of completed grammar parses. A possible fraction separator, radical path, script/base relation, vector accent or matrix grouping may seed ordered operand-group parse requests.
- Keep Earley responsible for ordered text-token streams/intervals. The joint solver binds returned SPPF roots to source-addressed geometric components; do not model arbitrary path/image edges as linear tokens.
- Expose grammar role slots and operand boundaries to the joint solver. Use them to constrain component membership, separator/radicand/script scope and source ranges.
- Resolve globally within hard page/owner/frame boundaries. Preserve nested structures and packed competing alternatives; do not apply blanket component exclusivity across separate interpretations.
- Use local normalized geometry and versioned structural predicates where useful, qualified on independent positive/negative/ambiguous cases. No proximity, LOS, paint order, font size, single ratio or score alone establishes membership.
- Preserve candidate graph edges separately from accepted/rejected/ambiguous/unresolved decisions.
- Keep SD-06 native flags, measured position, attachment candidates and semantic roles separate; do not use the unqualified M1-B 0.5 heuristic as an acceptance threshold.
- Record rule ID/version, required and observed components, parser roots, geometry edges, supporting/contradicting evidence, rejected alternatives and reasons for every material decision.
- Bound parser-interval requests, chart/forest work, geometric edges, constraint agenda, branching, iterations, time and memory independently; account for unprocessed work.

**Deliverable:** deterministic source-addressed joint grammar/geometry hypotheses and global-resolution decisions, including ambiguity/abstention and exact source accounting.

**Exit:** geometry can seed a candidate before a complete text parse; grammar can constrain geometric scope/membership; both directions are covered by tests; positive structures satisfy all declared prerequisites; ambiguous structures remain packed alternatives; no accepted structure depends on an unqualified geometric heuristic.

### M2-08 — Recognition dispositions, P3 evidence and terminal accounting

- Define the exact M.2 outcome vocabulary and map existing statuses without conflating pattern-only, partial, recognized, ambiguous, unsupported, insufficient evidence, unavailable, excluded by scope, failed and limit-exceeded.
- Record material recognition claims through P3 with evidence, alternatives, dependency scope, method/version and abstention reason.
- Keep candidate generation and claim assessment separate; a pattern label is not a recognized expression.
- Reconcile every declared notation terminal unit to exactly one internal terminal disposition. Alternatives/intermediate candidates do not each consume source atoms.
- Keep canonical P2 source-observation accounting separate from notation terminal-unit accounting.
- Retain all source references for unresolved, unsupported and unprocessed work. A resource limit must not discard the tail of the inventory or report a complete expression from a partial parse.
- Validate no duplicate ownership, dangling candidate/structure references, cross-owner links or contradictory terminal outcomes.

**Deliverable:** typed recognition result, P3 claim/evidence integration and exactly-one terminal-disposition validator.

**Exit:** all test cases reconcile without silent loss, duplicate source consumption or unqualified success labels.

### M2-09 — Determinism, bounded work and failure containment

- Define explicit limits for page observations, tokens, token length, candidate count, grammar depth, parse alternatives, graph nodes/edges, matrix dimensions where admitted, resolver work, time and memory.
- Ensure limit-exceeded outcomes preserve references to all unprocessed units and do not return a misleading partial-success status.
- Preserve complete/partial SPPF root references and exact source intervals independently of AST materialization. Candidate grammar evidence and source accounting must not depend only on materialized trees.
- Treat the SPPF as authoritative. AST trees are bounded projections; do not eagerly enumerate child Cartesian products to discover roots.
- Separate chart/forest limits, root discovery, AST materialization work and public projected-alternative limits. Apply the public projection cap only after root-level structural deduplication.
- Define structural equivalence independently of incidental production IDs while retaining production IDs as derivation provenance. Preserve family, profile, evidence and source-coverage differences.
- Make output identity depend on archive/source-index identity, exact owner/source references and producer/rule/profile versions. Document which changes intentionally alter IDs.
- Verify repeated runs against the same sealed archive and versions produce byte-equivalent normalized outputs and identical identities.
- Ensure malformed fonts/glyphs, unknown Unicode, malformed grammar, cyclic/nested constructs and parser exceptions fail closed per candidate without aborting unrelated valid page work.
- Add structured diagnostics suitable for corpus analysis without embedding unbounded source text or sensitive payloads in logs.

**Deliverable:** resource contract, deterministic replay checks and failure/limit tests.

**Exit:** bounded execution and deterministic replay are demonstrated for normal, adversarial and limit-triggering inputs.

### M2-10 — Owner-context and boundary qualification

- Run the same recognition grammar and source artifact through the four existing owner contexts: standalone notation, paragraph, list item/worked step and table cell.
- Confirm that owner adapters do not change lexical/grammar semantics and that no candidate or relationship crosses a hard owner boundary.
- Include nested paragraph-under-list-item ownership and equation/table-cell containment cases where the existing owner hierarchy permits them.
- Keep M.2 output as an internal recognition artifact. Do not mutate CanonicalDocument B or perform partial-span owner replacement as part of this work package.
- Verify the recognition result can be consumed by the later shared composition contract without exposing parser internals or creating four independent parser paths.

**Deliverable:** four-context recognition qualification matrix and boundary tests.

**Exit:** identical source notation in equivalent contexts yields equivalent recognition; context-specific ownership and source lineage remain correct.

### M2-11 — Controlled and real-PDF qualification

- Execute unit tests for tokenization, grammar, structural rules, alternatives, resolver, dispositions, limits and serialization.
- Execute property/invariant tests for source-reference uniqueness, exact ranges, deterministic IDs, no cross-owner relationships, exactly-one terminal accounting and stable round-trip.
- Execute generated-PDF end-to-end tests through admission, P1 capture, archive reload, P2 indexing, M1 evidence, M.2 recognition and artifact serialization.
- Execute negative and ambiguous controls; assert rejected alternatives and source component membership, not just a rendered string or object count.
- Select real-PDF pages from the existing physics, chemistry, quantities and mathematics fixtures. Independently adjudicate page/region/source atoms before using them as correctness oracles.
- Keep generated controlled cases as primary correctness evidence and real PDFs as independently adjudicated robustness evidence. Do not treat a merely plausible real-PDF parse as a golden result.
- Report precision/recall and false-positive/false-negative categories by notation family × owner context × evidence profile × expected outcome, together with ambiguity/abstention correctness, source resolution, terminal accounting, deterministic replay and resource behavior.
- Set numeric acceptance thresholds only after the adjudicated corpus is representative and the owner approves the thresholds. M.0 did not set numeric thresholds.

**Deliverable:** M.2 qualification report, test/CI evidence, adjudicated corpus and capability-specific metrics.

**Exit:** every claimed family/context/profile cell has sufficient independent evidence and approved thresholds; unsupported cells are explicitly not certified.

### M2-12 — Stage integration and hand-off contract

- Register the M.2 recognizer only at the existing V1 specialist boundary and use the current P1/P2/P3 contracts.
- Define the typed hand-off consumed by the later source-range-aware composition stage: complete-expression candidates, source ranges, alternatives, disposition, evidence and version metadata.
- Preserve immutable CanonicalDocument A and the one shared B construction model. M.2 must not create another CanonicalDocument or mutate A.
- Keep orchestration failure isolation and page-level execution limits consistent with the existing V1 stage graph.
- Do not change legacy `pipeline/document/`, public API, persistence schema, Book/StudyPlan behavior or downstream learning services under M.2.
- Add end-to-end stage invocation/reload tests so qualification does not stop at isolated functions.

**Deliverable:** V1 specialist integration and typed downstream hand-off, without canonical owner composition.

**Exit:** M.2 is invoked through the intended V1 flow, reloads deterministically and exposes no prototype-only or parser-internal contract.

### M2-13 — Documentation, decision and closure

- Record the exact supported-family matrix, grammar/profile/parser versions, implementation commit and test commands/results.
- Record all skipped/deselected jobs, warnings, unqualified corpus cells and unsupported constructs.
- Reconcile the M.2 plan against Parts 24–27 and update the canonical design index.
- Explicitly state which later Stage 4_M activities remain: partial-span owner composition, SD-08 prose interleaving, SD-09 display grouping/alignment/labels, canonical Equation projection, safe rendering/projection qualification, full four-owner certification and Stage 4_T dependency release.
- Define reopen criteria for reproducible defects against accepted M.2 productions; new family support requires a new oracle/evidence/threshold decision.

**Deliverable:** M.2 closure record and updated design index.

**Exit:** M.2 is closed only for its named families, contexts and evidence profiles; no general recognizer or Stage 4_M certification claim is implied.

## 6. Recommended execution order and gates

| Gate | Activities | Required decision/evidence before proceeding |
|---|---|---|
| **G0 — Baseline freeze** | M2-01 | Exact current code/test inventory and gaps. |
| **G1a — Scope/evidence blueprint freeze** | M2-02 | Complete family/construct, evidence, convention, owner-context and joint M2/M3 responsibility matrix in §§14.8–14.14. |
| **G1b — Independent oracle freeze** | M2-03 | Owner-approved adjudication ledger and independent positive/negative/ambiguous/malformed/adversarial oracle derived from the frozen matrix. |
| **G2 — Lexical contract** | M2-04 | Exact source ranges, lexical alternatives, provenance and replay. |
| **G3 — Grammar/parser** | M2-05, M2-06 | Explicit conventions and evidence-driven parser decision. |
| **G4 — Structural recognition** | M2-07 | Candidate/decision separation, global constraints, ambiguity and abstention. |
| **G5 — Integrity/operations** | M2-08, M2-09 | P3 evidence, exactly-one accounting, deterministic replay and resource limits. |
| **G6 — Context and end-to-end** | M2-10, M2-11, M2-12 | Four-owner recognition, generated/real-PDF qualification and V1 integration. |
| **G7 — Closure** | M2-13 | Exact evidence, scope, limitations and hand-off recorded. |

Do not start G3 by selecting a parser before G1 freezes the supported productions and oracle. Generate neutral geometry candidates alongside G2/G3 lexical and grammar work; geometry-seeded parse requests are an explicit path, not something postponed until grammar is complete. Do not accept a structure until the joint solver has both required evidence classes. Do not declare G6 passed from unit tests alone.

## 7. Testing and validation strategy

M.2 needs layered evidence; no single test level substitutes for the others.

1. **Pure unit tests:** lexical classification, token boundaries, grammar productions, precedence, parse alternatives, structural preconditions, resolver decisions and disposition mapping.
2. **Invariant/property tests:** stable identity, exact nested source locator, range boundaries, component exclusivity, acyclic/nested structure constraints, owner/page boundaries and exactly-one terminal disposition.
3. **Adversarial generated PDFs:** positive/negative/ambiguous pairs, malformed and incomplete expressions, source-order conflicts, misleading geometry and resource-limit cases.
4. **Archive/reload integration:** full P1 capture, immutable archive reload, P2 resolution, M1 spatial evidence and M.2 recognition with exact locator assertions.
5. **Real-PDF qualification:** independently adjudicated pages/regions; separate robustness evidence from correctness oracle evidence.
6. **Pipeline integration:** stage invocation, artifact serialization/reload, deterministic replay and isolation of failed/unsupported candidates.
7. **Metrics:** family × owner context × evidence profile, with false-positive/negative analysis and explicit abstention/resource outcomes.

Tests must assert the exact source components and accepted/rejected alternatives. A parser returning a plausible AST, a renderer producing a nice formula, or a canonical Equation count matching the fixture is not sufficient evidence.

## 8. Architecture boundaries and explicit non-goals

M.2 does **not**:

- reopen PDFs, recapture evidence, add OCR or introduce image-only equation recognition;
- add a P1 profile version or new capture facet without a named gap, owner approval and replay plan;
- recalibrate or promote M1-B's deferred `0.5` baseline measurement;
- infer semantic exponent/subscript/charge/isotope/chemical roles from neutral position alone;
- solve, simplify, balance, prove, validate or explain mathematics, physics or chemistry;
- infer chemical bonds or molecular structure from diagrams/strokes;
- perform cross-page equation continuation, document-wide equation numbering/reference resolution or page-layout reconstruction;
- implement partial-span splitting/replacement or mutate canonical owner child sequences;
- perform SD-08 inline prose interleaving or SD-09 display layout/alignment/label grouping;
- select a downstream renderer or promise arbitrary renderer parity/source-image fallback;
- certify all four owner contexts merely because the same parser is called in each;
- change public API, persistence, Book/StudyPlan, legacy pipeline or learning-intelligence boundaries; or
- release Stage 4_T textbook mixed-content table certification.

These exclusions are intentional. The later composition/layout/certification slices must consume a stable, bounded recognition result rather than being entangled with an unfinished recognizer.

## 9. Risks and mitigations

| Risk | Consequence | Mitigation |
|---|---|---|
| Scope expands to a universal math/science grammar | Long implementation with weakly qualified families and false positives | Freeze a family/production matrix; every extension requires matched oracles. |
| Parser defaults silently define mathematical conventions | Incorrect grouping despite successful parse | Version conventions independently and test precedence/associativity explicitly. |
| Geometry is promoted into semantic meaning | Footnotes, charges, indices and exponents are confused | Preserve neutral M1 evidence; require explicit structural/grammar evidence; do not use deferred `0.5`. |
| Chemical symbols are guessed from prose | Words become false formulae | Case-sensitive finite vocabulary, context productions and word-lookalike controls. |
| Candidate generation is mistaken for recognition | False confidence and misleading canonical output | Separate candidate, claim, resolution and terminal dispositions. |
| Alternative growth is unbounded | CPU/memory exhaustion or truncated output | Explicit alternative/graph/depth/time/memory bounds and limit-exceeded accounting. |
| Source ranges or split lineage are lossy | Text disappears, duplicates or moves between owners | P2-backed typed ranges, deterministic derived IDs and exactly-once reconciliation. |
| Prototype parser becomes production by convenience | Legacy assumptions and unsupported constructs leak into V1 | Treat prototype as differential experiment only; independently qualify V1 contracts. |
| Synthetic corpus is overfit | Good generated-fixture scores but poor real-PDF behavior | Held-out controls plus independently adjudicated real-PDF pages. |
| Owner adapters fork grammar semantics | Different recognition results in paragraphs/lists/tables | One grammar and recognition artifact; adapters provide scope only. |

## 10. M.2 entry criteria

M.2 may begin implementation after:

- [ ] The exact current branch head and relevant source/test inventory are recorded.
- [ ] M.0 and M.1 predecessor decisions remain accepted; no new P1 work is presumed.
- [ ] The deferred M1-B `0.5` qualification is explicitly excluded from M.2 acceptance.
- [ ] An owner-approved initial family/production/evidence matrix exists.
- [ ] Independent expected outcomes are authored for admitted productions.
- [ ] Positive, negative, ambiguous and incomplete controls exist for each admitted production.
- [ ] The parser comparison protocol and held-out evaluation split are agreed.
- [ ] M.2's output boundary is confirmed as an internal typed recognition artifact, not canonical owner composition.

## 11. M.2 exit criteria

M.2 may be declared complete only when:

- [ ] The supported family/production matrix and all version identifiers are frozen and documented.
- [ ] Tokenization and lexical alternatives preserve exact P2 source identity, ranges and lineage.
- [ ] Every admitted grammar production passes independent positive, negative, ambiguous and incomplete cases.
- [ ] Precedence/associativity and family-specific conventions are explicit and executable.
- [ ] Parser strategy is selected or a safe bounded baseline is explicitly retained with its limitations.
- [ ] Structural decisions are source-supported, globally consistent, owner-bounded and auditable.
- [ ] Ambiguity, unsupported and insufficient-evidence outcomes are preserved rather than forced into a parse.
- [ ] P3 claims/evidence and exactly-one terminal accounting validate.
- [ ] Deterministic replay, serialization/reload and resource-limit behavior pass.
- [ ] Standalone, paragraph, list-item and table-cell recognition contexts pass without grammar forks or owner leakage.
- [ ] Generated-PDF and independently adjudicated real-PDF end-to-end qualification passes at the recorded commit.
- [ ] Metrics and thresholds are approved for each claimed family/context/profile cell.
- [ ] The downstream hand-off and all remaining Stage 4_M work are explicitly recorded.

**Final acceptance statement:** M.2 qualifies only the notation families, productions, owner contexts and evidence profiles listed in its frozen matrix. It does not certify complete Stage 4_M, downstream canonical composition, display layout/rendering, textbook mixed-content tables or Stage 4_T.

## 12. Recommended next engineering action

> **Historical planning snapshot:** this section predates the generalized Earley/SPPF implementation and the 2026-12-18 owner/CI reconciliation. Its statements that parser selection and production implementation are pending are not current. Use §§14.6–14.7 and §19.17 for the selected parser, latest focused CI evidence and present P0 execution order. M2-03 remains the next qualification gate; parser selection is not pending.

**Historical recommendation:** M2-01 and M2-02 were complete in the original planning baseline. The next planned work was M2-03 independent recognition oracles and adversarial controls for the then-frozen text-line arithmetic scope.

---

**Historical disposition at the original planning baseline:** M.2 activity plan documented. No M.2 production implementation, parser selection, recognition accuracy or new CI result was claimed at that time.


---

## 13. M2-01 — Verified implementation gap audit

**Inspection baseline:** branch `feat/dev_canonical_model_impl_p4`, commit `1865721ae7ad6656c8796e4a92dc12c88dad05f5` (2026-12-16). The source files and tests below were fetched from that branch. This is a source inspection result; no tests were run as part of M2-01.

### 13.1 Existing implementation inventory

| Area | Verified implementation | Current limitation / gap | M2 disposition |
|---|---|---|---|
| P1/P2 evidence view | `specialists/notation_evidence.py` builds a deterministic page-scoped `PageSpatialMap` over reconciled archive/P2 entries. Nested observations retain parent P2 identity, evidence location and nested path. | It is an evidence view, not a recognition result. It does not reopen PDFs or create a second source stream. | Reuse unchanged unless M2-03/04 demonstrates a concrete missing evidence contract. |
| Canonical owner attribution | `notation_relationships.py` binds source addresses to existing paragraph, list-item, table-cell and equation owner paths; page/layout identity is validated. | It can only use owner boundaries already established upstream. It does not split a text owner into prose/equation ranges. | Reuse. M2 recognition remains owner-bounded and does not own composition. |
| Neutral relationships | Provider sequence, writing-direction adjacency, cross-line projection overlap and bounds-overlap candidates are versioned and source-addressed. | Relationship candidates are not semantic notation relationships. Geometry/proximity alone cannot initiate notation recognition. | Reuse as evidence only. |
| Script measurements | Signed local-axis measurements and source typography references are retained. Script evidence explicitly reports `measurement_uncertainty_status="unavailable"` and `position_classification_status="unqualified"`. | M1-B's `0.5` grouping band is provisional and unqualified; it cannot authorize exponent/subscript/charge/isotope attachment. | Preserve neutral candidates and abstain. No M1-B scope reopening. |
| Tokenization | `notation_candidates.py` groups RAWDICT characters by owner/provider line, character class, contiguous source order and source address. It emits deterministic tokens with P2 observation/address references and lexical alternatives. | Tokens carry source-order start/end tuples, not an explicit half-open text range with offset unit/index convention. Tokens do not yet define reversible split/merge lineage for partial-span composition. | Reuse token identity/provenance; specify and implement the exact range contract in M2-04. |
| Lexical alternatives | Current kinds: identifier, prose, single symbol, unit, number, operator, delimiter, punctuation, whitespace, script character and unknown. Whole alphabetic runs are preserved; finite unit vocabulary v1.0 is an alternative, not a semantic unit decision. | No chemical-symbol splitting; no decimal-number grammar; no semantic variable/unit/domain resolution. | Freeze lexical alternatives as source-faithful alternatives only. |
| Text grammar | Candidate rule v1.2 recognizes line-local equality-like markers `=`, `≡`, `≈`; additive operators `+`, `-`, `−`; multiplicative operators `×`, `*`, `·`, `÷`, `/`; and emits narrow script, radical and juxtaposition production labels. | The scanner is a forward/backward flat atom-chain matcher. It does not construct an AST/SLT or parse forest; does not implement grouping, unary signs, precedence/associativity, general implicit multiplication, function application or nested expression scope. | Admit only the existing flat text-line arithmetic productions listed in §14. Exclude the other pattern labels from accepted M2 scope. |
| Structural resolver | `notation_resolver.py` v1.5 defines fraction and script-attachment structures plus accepted/rejected/ambiguous/unresolved/unsupported decisions. Fraction candidates require one grammar candidate covering both sides of a drawing bar. | The current candidate builder emits grammar candidates per owner/provider line. The existing stacked-fraction test proves that separate numerator/denominator lines produce no grammar candidate, so neutral bar geometry is retained and no fraction structure is produced. Script decisions remain unresolved because the required measurement qualification is unavailable. No radical structure kind exists. | Do not claim accepted fraction, script or radical structures in the initial scope. Retain evidence and explicit abstention. |
| P3 claim integration | P3 `MaterialClaim` supports typed payloads, archive-observation evidence references, alternatives, dependencies, assessments and dispositions. | The four notation modules do not currently emit P3 material claims. Recognition candidate/decision artifacts are not yet connected to that contract. | M2-08 must define the narrow claim mapping for material grammar/structure assertions; lexical alternatives alone are not material claims. |
| Terminal accounting | Candidate sets expose `unconsumed_observation_ids`; candidates have recognized, pattern-only, insufficient-evidence and resource-limit outcome literals. | The builder currently raises on token/candidate limits rather than returning a complete limit-exceeded artifact with unprocessed references. The candidate set's unconsumed inventory is text-character-only, not an exactly-one terminal ledger over all declared analysis units. | M2-08/09 must add terminal accounting and explicit limit dispositions; do not mistake the current field for full accounting. |
| Determinism and bounds | IDs are SHA-256-derived from archive/index, page, owner, source IDs and rule versions. Relationship and candidate builders have explicit limits and fail without returning partial graphs/sets. | Rule-version changes intentionally change IDs. Limit failure is exception-based at some boundaries and does not yet yield the planned durable terminal artifact. | Preserve deterministic identity; specify versioning and fail-closed accounting before production integration. |
| Production parser experiment | `test_notation_recognition_alternatives.py` verifies a small SymPy/Lark LaTeX subset, matrix/chemistry failures and a slash-chain convention mismatch. | It parses LaTeX strings, not the P1/P2 source-observation stream; it is not a production recognizer or independent PDF-accuracy benchmark. | Differential experiment only. No parser selected by M2-01. |
| Owner composition | `test_notation_composition_contract.py` validates one complete Equation source span under standalone, paragraph, list-item and table-cell owners, including actual P2 lineage. | It does not qualify recognition accuracy, partial-span splitting/replacement or mixed prose/notation composition. | Keep downstream. M2 does not emit canonical Equation fragments or mutate owner sequences. |
| Independent recognition oracle | M.0's `expected_results.json` is separate from the generator and records expected notation outcomes plus P1/P2 evidence selectors for 22 cases. | M.0 qualification exercised capture/evidence preservation, not notation recognition. The oracle has six multi-case control groups and six singleton exploratory groups; it is not a matched benchmark for every family. | Reuse as source material, not as proof that the current recognizer passes. M2-03 must add matched cases for the frozen scope. |

### 13.2 Inspected source and test baseline

- `src/learning_platform/pipeline/v1/specialists/notation_evidence.py`
- `src/learning_platform/pipeline/v1/specialists/notation_relationships.py` — relationship rule v2.6; scope qualification v2.1
- `src/learning_platform/pipeline/v1/specialists/notation_candidates.py` — token rule v1.1; candidate rule v1.2; unit vocabulary v1.0
- `src/learning_platform/pipeline/v1/specialists/notation_resolver.py` — resolver rule v1.5
- `src/learning_platform/pipeline/v1/contracts/claim_contracts.py`
- `tests/unit/pipeline/v1/specialists/test_notation_relationships.py`
- `tests/unit/test_notation_recognition_alternatives.py`
- `tests/unit/pipeline/v1/specialists/test_notation_composition_contract.py`
- `scripts/generate_notation_test_pdfs.py`
- `tests/fixtures/notation_pdf_generator/controlled_suite.json`
- `tests/fixtures/notation_pdf_generator/expected_results.json`

### 13.3 M2-01 conclusion

The reusable production foundation is the archive-backed evidence view, existing owner attribution, neutral relationship graph, deterministic lexical tokenization and narrow line-local candidate matcher. The main missing capability is not another capture pass or another geometry graph: it is a qualified grammar/output contract, exact range/lineage contract, independent recognition oracle, structural abstention policy, P3 claim mapping and complete terminal accounting.

The existing resolver's fraction and script scaffolding must not be described as accepted structural recognition. The current tests explicitly demonstrate why: stacked fraction operands on separate lines do not share a text grammar candidate, and script decisions remain unresolved under the deferred M1 measurement qualification.

**M2-01 disposition: complete.** Every inspected capability is classified as reuse, bounded extension or excluded/deferred work.

---

## 14. M2-02 — Align recognition scope to SD-05–SD-09 (decision reopened)

### 14.1 Review correction

The initial M2-02 proposal in this document is withdrawn. It incorrectly treated the current flat matcher’s capabilities as the target product scope and declared arithmetic-only lexical/pattern matching to be the frozen Stage 4_M.2 scope. That is not supported by Part 24 or SD-05–SD-09 and is not an acceptable interpretation of “bounded notation recognition”.

The M2-01 implementation inventory in §13 remains a useful description of the current code and its gaps. The previous §14.2–§14.6 tables and their “M2-02 complete” conclusion are superseded. They must not be used as implementation acceptance criteria.

### 14.2 Governing scope — preserve the complete Stage 4_M remit

The scope authority is:

1. **Part 24** — Stage 4_M goals, architecture, processing order, target contract, delivery sequence, notation-family coverage, owner-context matrix, adversarial cases and certification criteria.
2. **SD-05** — compositional mathematical/scientific notation recognition.
3. **SD-06** — neutral subscript/superscript position and attachment evidence, consumed without circular semantic classification.
4. **SD-07** — page-wide neutral spatial/relationship evidence and structural hypotheses that participate with SD-05 grammar in joint global resolution.
5. **SD-08** — exact inline mathematical/prose interleaving within existing logical owners.
6. **SD-09** — display-equation placement, line grouping, alignment, labels, continuation and derivation relationships.

The full notation-family coverage in Part 24 §9.3 and SD-05 is retained. It includes arithmetic/algebra and relations; identifiers, Greek symbols and named functions; fractions, nested fractions, radicals and delimiter scope; scripts, accents, primes and multi-character bases; derivatives, integrals, limits, sums/products and multi-line operators; vectors and vector calculus; matrices, determinants, arrays and systems; quantities/units, powers and uncertainty; physics-style patterns; chemical formulae/reactions including counts, charges, isotopes, phases, coefficients, arrows and conditions; sets/logic and configured engineering/statistics notation; and explicit unsupported, malformed, image-only and unknown-glyph cases. The exact production/evidence contract for each family is taken from SD-05 and its dependencies, not invented by this plan.

The four canonical owner contexts remain required across Stage 4_M: standalone/equation, paragraph, list item and table cell. The same grammar and notation representation apply in each context; owner adapters preserve existing canonical boundaries. SD-08/SD-09 behavior is not optional merely because it is delivered in later work packages.

### 14.3 What “bounded” means

Boundedness is an engineering and evidence-integrity property, not a reduction of the product's notation remit. It requires:

- one versioned compositional grammar with explicit lexical vocabularies, aliases, identifier/unit conventions, notation-family productions and precedence/associativity profiles;
- source-backed candidate regions and exact P1/P2 observation, source-range, page and full-owner provenance;
- SD-06 neutral script facts consumed without assuming unqualified measurement or assigning semantic roles from position alone;
- SD-07 neutral geometry/relationship evidence and geometry-seeded structural hypotheses resolved jointly with SD-05 grammar; no proximity-only acceptance or independent nearest-neighbor decisions;
- bounded generalized parsing that retains competing valid parses/packed shared substructure rather than forcing one parse;
- explicit ambiguity, partial, unsupported, insufficient-evidence and resource-limit outcomes;
- complete source-atom and terminal-unit accounting, including every unprocessed unit after a resource limit;
- deterministic replay for the same source archive and versioned profiles;
- no semantic correctness, mathematical evaluation, dimensional validation, chemical balancing or physical interpretation claims.

The deferred M1-B `0.5` measurement remains unqualified. It cannot be used as a shortcut for script attachment. This does not remove scripts from the Stage 4_M target; it means the relevant SD-06/SD-07 rule must use qualified evidence or preserve the relationship as unresolved until its prerequisite is satisfied.

### 14.4 Work-package ownership across Stage 4_M

| Stage 4_M work package | Governing contract | Required capability | Boundary |
|---|---|---|---|
| M.2 — joint notation foundation | SD-05, SD-06, SD-07 and Part 24 §4.4 | Source-addressed lexical/grammar hypotheses, geometry-seeded operand-group parse requests, shared candidate graph, grammar role slots and the initial bounded joint solver | Earley remains the ordered-text parser; the graph solver performs spatial composition. No owner-sequence replacement or display grouping. |
| M.3 — structural-family expansion and global-resolution hardening | Same SD-05/06/07 joint solver | Extend fractions, scripts, radicals, delimiters, arrays/matrices, large-operator limits, vector accents, nested structures and configured chemistry/physics forms; qualify global consistency, alternatives and abstention | Not a downstream geometry pass. It extends and qualifies the same joint inference algorithm. |
| M.4 — paragraph/list composition | SD-08 | Inline math/prose/graphic interleaving, exact source interval replacement, punctuation/whitespace ownership, wrapped expressions and worked-example order | Reuse paragraph and list-item owners; no new sentence tree or owner invention. |
| M.5 — table-cell composition | SD-08 plus accepted Stage 4_T cell-owner contract | Same notation and interleaving model inside cells, including mixed prose, quantities, multi-line expressions and chemical species | No cross-cell/row/table leakage; this does not certify all table topology. |
| M.6 — display layout, rendering and certification | SD-09 plus Part 24 rendering/corpus contract | Inline/display distinction, display-region grouping, line continuation vs derivation vs independent equations, alignment, labels, rendering/source fallback and full corpus qualification | Display placement does not upgrade recognition; rendering does not upgrade recognition or reconstruction. |

M.2 and M.3 are separate delivery/acceptance gates within one joint inference system. The boundary is implementation maturity and family coverage, not a one-way data hand-off from completed grammar to later geometry.

### 14.5 M2-02 deliverable — complete recognition/evidence matrix

M2-02 is not complete until the recognition matrix maps **every** notation family and construct in Part 24 §9.3 / SD-05 to:

- the grammar production(s) and version;
- lexical alternatives and identifier/unit/symbol conventions;
- required P1/P2 observations and neutral SD-06/SD-07 evidence;
- joint grammar/geometry prerequisites and component-membership constraints, where applicable;
- precedence/associativity and writing-direction conventions;
- parse alternatives and ambiguity behavior;
- positive, negative, ambiguous, malformed/incomplete and adversarial oracle cases;
- expected recognition outcome and exact source/owner accounting;
- the responsible M2–M6 work package and its acceptance gate.

The matrix must include compositional examples combining multiple notation families; it must not treat each family as an isolated classifier. It must cover all four owner contexts and the Part 24 geometry/layout adversarial dimensions. Where a prerequisite evidence capability is not yet qualified, record the dependency and required abstention behavior; do not silently delete that family from the product scope.

M2-03's independent oracle work must therefore be planned against this complete matrix. It must not be limited to the previous flat arithmetic productions. The M.0 generated PDFs and expected-results manifest remain useful starting material, but M.0 qualification was capture/evidence qualification, not recognition accuracy. Add independent recognition truth for all admitted productions and the corresponding false-positive/ambiguous/incomplete controls before claiming family qualification.

### 14.6 Parser and resolver decisions

**Parser decision: SELECTED — bounded Earley over a lexical-token lattice with an SPPF.** The architecture decision and trade-offs are authoritative in [Part 30 — M2 generalized parser architecture and implementation](30-pipeline-v1-p4-stage-4m-m2-generalized-parser-design.md). Earley was selected over GLR for the initial production implementation because M2 requires general CFG composition, lexical ambiguity preservation and evidence-gated productions. GLR remains a measured optimization alternative, not an undecided selection. A Pratt helper may be used only inside a production whose lexical identity and precedence are already settled; it is not the grammar engine.

**Decision completion is not empirical qualification.** M2-06's architecture selection is complete. Implementation correctness remains open while the integral `Content` wrapper regression fails; performance/resource qualification, derivation preservation, bounded public materialization, independent parser-oracle comparison and corpus/owner-context qualification remain separate evidence gates.

The global structural resolver follows Part 24 §4.4: deterministic, evidence/constraint-driven resolution over the shared grammar/geometry candidate graph. It binds Earley SPPF roots for ordered operand groups to geometric component candidates; applies source/owner/frame, source-order, grammar-role, nesting/containment and structural predicates; and preserves globally consistent packed alternatives. Do not introduce a learned edge-scoring model as a shortcut; any later learned approach must beat a qualified deterministic baseline on independent held-out cases while preserving evidence and alternatives.

### 14.7 M2-02 and M2-06 decision status

**M2-02 — COMPLETE.** At the time of the scope correction, M2-02 was reopened because the arithmetic-only matrix had been withdrawn. The completed full family/evidence/oracle blueprint in §§14.8–14.14 closes the scope/evidence design work. This closes the blueprint decision, not the independent-oracle execution or M2 qualification.

**M2-06 — ARCHITECTURE DECISION COMPLETE; FOCUSED REGRESSION GREEN; CORPUS QUALIFICATION OPEN.** The bounded Earley/SPPF architecture is selected as recorded in §14.6 and Part 30. Focused M2 Parser CI run [#1811](https://github.com/balajit/learning_platform/actions/runs/50233339871) completed with 121 passed on commit `6e8a2a53754acf5485a21bac8f9cfa04e48c045f`. This supersedes the historical three-failure snapshot from run `50166184548` for the tested modules. It does not qualify the 44-case semantic oracle, source correspondence, four owner contexts, joint M2/M3 solver or full Stage 4_M flow. See §19.17.

### 14.8 Complete notation-family and construct matrix

This is the M2-02 scope baseline. It translates the complete family inventory in Part 24 §9.3 and SD-05 §§3–4, 8–11 into recognition responsibilities and explicit evidence dependencies. Rows are composable grammar contributions to one grammar, not independent recognizers or execution tiers.

Status vocabulary:
- **Grammar responsibility:** tokenize and parse ordered text intervals, retain lexical alternatives, expose SPPF roots, operand boundaries and typed role slots.
- **Joint structural resolution:** geometry may seed candidate operand groups and parse intervals; the joint solver binds their SPPF roots to geometric components and resolves membership/roles globally. This is not a later M3-only inference stage.
- **Evidence-gated:** the family remains in scope, but a source-dependent role cannot be accepted until its named grammar and geometric prerequisites are qualified. Until then emit the strongest justified pattern/partial/ambiguous/insufficient-evidence outcome.
- **Configured extension:** a versioned production is admitted only after its vocabulary, conventions, evidence contract and independent oracle are added. This is not a claim of arbitrary-notation support.

| ID / family | Text lexical/grammar productions | Geometry-seeded candidates and joint-resolution requirements | Required restraint | Oracle examples and controls |
|---|---|---|---|---|
| LEX-01 Numeric atoms | Integer, decimal, signed/scientific-notation lexical candidates; decimal separator and exponent-marker conventions; sign may remain a separate operator. | RAWDICT character identity/order/ranges and exact capture configuration; script exponent attachment is separate. | Do not normalize spelling, infer a missing decimal point or fold unary sign into a number outside the configured convention. | 12, 0.25, 3.2×10⁻⁴; controls: 1,000 locale ambiguity, 1. sentence punctuation, incomplete 1e, similar glyphs. |
| LEX-02 Identifiers and named symbols | Whole identifier runs; configured Latin/Greek identities and aliases; multi-character identifiers; split alternatives only under declared conventions. | Character Unicode/glyph identity, span/source order; typography is context only. | Never split xy merely because multiplication is plausible. Italic, Greek, digits or capitalization alone do not prove mathematical use. | x, θ, v₀; controls: prose in/As, italic prose, xy as identifier versus product. |
| LEX-03 Operators and relations | Unary/binary/n-ary operators; + − - × * · ÷ /; equality, approximation, inequality, equivalence, implication and configured relation chains. | Exact glyph identity/order; graphical operator candidates are resolved jointly with grammar roots and source relationships. | Distinguish hyphen, dash, minus, fraction stroke and table rule. Unknown glyphs remain ambiguous. | a+b, x≤y, a=b=c; controls: prose hyphen, underline, table rule, diagram arrow. |
| LEX-04 Delimiters and grouping | Parentheses, brackets, braces, bars, absolute-value/norm candidates, separators, punctuation and ellipsis; nested grouping productions. | Text delimiters parse in ordered streams; paired/enclosing geometry candidates are bound by the joint solver. | Do not pair unmatched delimiters by guess or absorb sentence punctuation automatically. | (a+b), [x,y], absolute-value bars around x; controls: prose punctuation, unmatched delimiters, vertical-bar ambiguity, table border. |
| ALG-01 Arithmetic and algebra | Primary, unary/binary/n-ary expressions; explicit multiplication/division; constrained implicit multiplication; addition/subtraction; powers; groups; relations/chains. | Source tokens and declared precedence profile; non-linear script/spatial composition is resolved by the joint solver using geometry-seeded operand groups and grammar roots. | No solving, simplification, equivalence or correctness validation. Preserve juxtaposition and precedence alternatives. | v²=u²+2as, a/b/c, a/bc, -x², xy, 3 sin x; prose lookalikes and incomplete operands. |
| FUN-01 Functions and trigonometry | Named function/operator vocabulary; application, composition, argument grouping, function powers and application-versus-product alternatives. | Function token candidates, delimiters and source adjacency; superscript scope needs qualified script evidence. | Preserve sin² x, sin(x²) and (sin x)² distinctions; no natural-language guess. | sin(x²), sin² x, f(x), a(x+1), 3 sin x; controls: function name in prose and application/product ambiguity. |
| FRAC-01 Fractions and quotients | Linear slash division; structural numerator/denominator productions; nested fractions and fraction expressions as operands. | A stacked bar and above/below operand groups may seed the candidate and parse-interval requests; the joint solver binds the resulting SPPF roots to separator/numerator/denominator roles. | No acceptance from stroke/proximity alone. Distinguish underlines, table rules, minus signs and diagram strokes. | a/b, a/(b+c), nested fraction; controls: table rule, underline, minus, competing bars and incomplete operands. |
| RAD-01 Radicals | Radical token, optional index, radicand expression and nested radical productions. | Radical glyph/path and radicand geometry seed ordered operand-group parse requests; grammar roots constrain radicand scope and index attachment in the joint solver. | Radical glyph alone is not a complete radical; no nearest-text inference. | √x, √(a+b), indexed/nested radical; controls: checkmark/decoration and incomplete radicand. |
| SCR-01 Scripts, accents and primes | Raised/lowered runs, primes, accents, multi-character bases, nested scripts and candidate base alternatives. | SD-06 supplies neutral position/base candidates; the joint solver binds parsed base/script intervals to geometry and grammar roles. M1-B 0.5 remains unqualified and is not an acceptance threshold. | Position does not identify exponent, index, footnote, ordinal, charge, isotope or atom count. Preserve unattached alternatives. | x², x_i, x_i², f′(x), NH₄⁺, isotope forms; controls: footnotes, ordinal suffixes, raised prose and ambiguous bases. |
| CAL-01 Derivatives | Ordinary/partial derivative operators, Leibniz forms/ratios, higher/mixed derivatives, differential terms and nested applications. | Earley parses ordered operand groups; stacked numerator/denominator and script geometry are composed with grammar roots by the joint solver. | Syntax only; no calculus evaluation or inferred variable meaning. Preserve d/∂ identity and order. | dy/dx, d²x/dt², ∂f/∂x, d/dt(mv); controls: prose d, missing differential and stacked-fraction ambiguity. |
| CAL-02 Integrals | IntegralApplication = operator + optional bounds + body + differential attachment; configured multiple/nested and contour/surface/volume forms. | Operator identity and linear scope parse as text; vertically placed limits/bounds are geometry-seeded candidates jointly bound to grammar roles. | Do not attach nearby limits/differentials by proximity; no integration/evaluation. A suffix DifferentialTerm is partial when contained in a full integral. | ∫a dx, ∫₀ᵗa(τ)dτ, nested integral; controls: detached limit, missing integrand/differential. |
| CAL-03 Limits, sums, products and sequences | Limit operator/approach expression; sum/product operators, bounds, index, body, separators and ellipsis. | Linear grammar plus geometry-seeded operator-limit/index groups resolved jointly with SPPF roots. | Do not infer a sequence from arbitrary values or attach unrelated nearby text as a bound. | lim x→0, Σᵢ₌₁ⁿi², ∏; controls: sigma as identifier and detached bounds. |
| VEC-01 Vectors/vector calculus | Vector-decorated identifiers; dot/cross products; gradient, divergence, curl, Laplacian and nested operator applications. | Textual operators parse normally; accent/arrow candidates are bound to operand roots by the joint solver. | Arrow path is not automatically a vector accent; no physical vector meaning inferred. | ∇·F, ∇×(∇×A), v×B; controls: diagram arrows and accent/base ambiguity. |
| MAT-01 Matrices, arrays and determinants | Array/matrix expression, row/column/cell separators, determinant notation, vector/matrix operands, indexed entries and nested cell expressions. | Geometry proposes enclosure/row/column/cell groups; the joint solver requests cell parses and binds roots to the supported matrix structure. | Preserve malformed/ragged/ambiguous arrays; do not infer dimensions from proximity or aligned prose. | A x=b, det(A−λI)=0, column vector; controls: aligned prose, table cells, missing separator/incomplete row. |
| SYS-01 Systems and constraints | System/group productions for multiple relations, piecewise/constraint forms and source-declared common grouping. | Grammar roots and geometric brace/enclosure/row grouping are resolved jointly; SD-09 later handles display grouping/alignment. | Do not group neighboring equations from alignment/proximity or infer mathematical dependency. | Explicit brace system, piecewise cases; controls: adjacent independent equations and repeated alignment. |
| QTY-01 Quantities and units | Quantity = measured value plus configured unit expression; unit products, quotients, prefixes, powers, uncertainty and tolerance. | Versioned unit vocabulary and exact source interval; scripts/powers use geometry-seeded groups and joint grammar/attachment resolution. Existing finite vocabulary is only a starting point. | No dimensional analysis/conversion. Retain unit-versus-identifier and quantity-versus-prose alternatives. | 9.8 m/s², 5 kg·m/s, 1.2±0.1 m, 20 °C; controls: m as variable/metre and unit-like prose. |
| PHY-01 Physics-style patterns | Explicit syntax-pattern alternatives over quantities/units, vectors, derivatives/operators, relations and attached uncertainty; labels coexist with generic algebra. | Depends on underlying productions and joint geometry/grammar prerequisites; vector/script/operator structures remain unresolved unless both evidence classes support them. | Pattern label only, not physical interpretation. Generic algebra is mandatory; the F=ma physics-pattern alternative remains unaccepted pending owner adjudication of the exact template and negative controls. The v²=u²+2as physics-pattern expectation is also pending. | F=ma, v²=u²+2as, vector force expression; controls: same strings in prose, calculus-only relations, unrelated plus-minus notation and absent vector evidence. |
| CHEM-01 Chemical formulae | Case-sensitive element-symbol candidates; formula groups; coefficients; atom-count scripts; isotope/charge forms; nested parentheses/brackets. | Versioned element-symbol vocabulary and exact case; script/base groups are resolved jointly with grammar roles and geometry. | Never case-fold or split arbitrary words to force element symbols. Vocabulary match is not proof of chemical use; no bond-line interpretation or chemistry validation. | H₂O, NaCl, NH₄⁺, isotope forms, Ca(OH)₂; controls: In, As, He in prose and malformed symbols. |
| CHEM-02 Chemical reactions | Formula/species sequence, coefficients, separators, reaction/equilibrium arrows, phases and conditions/catalysts linked to arrows where geometry supports attachment. | Text arrow may be lexical; graphical arrow and above/below conditions seed geometric candidates that are jointly bound to reaction grammar roles. | No balancing, mechanism, reaction correctness or molecular connectivity. Diagram arrows are not reaction arrows without evidence. | 2H₂+O₂→2H₂O, phase markers and arrow conditions; controls: diagram arrows, detached conditions, incomplete species. |
| SET-01 Sets and logic | Membership, subset/superset, set construction, quantifiers, logical connectives, implication/equivalence, predicates and relation chains. | Source glyph identity and recursive grammar; graphical delimiter scope and spatial grouping are resolved jointly. | No proof validation; do not infer logical meaning from ambiguous punctuation. | x∈A, {x∈R:x>0}, ∀x∃y; controls: prose braces, colon punctuation and malformed scope. |
| GEO-01 Geometry notation | Configured angle, segment, ray, parallel, perpendicular, congruence, similarity, measure and labeled-geometry notation. | Configured symbol vocabulary; diagram linkage remains separate and requires an explicit relationship contract. | Do not infer geometric facts from a diagram or treat labels as proven objects. | ∠ABC, AB∥CD, △ABC; controls: letter sequences in prose and unlinked diagram labels. |
| ENG-01 Engineering/statistics | Configured productions for explicitly admitted engineering/statistics symbols and patterns, estimators, distributions, uncertainty and domain relations. | Each addition requires named vocabulary, grammar, evidence contract, owner cases and independent oracle. | No catch-all or promise to parse every discipline; no statistical inference or engineering validation. | Cases selected/adjudicated in M2-03; controls: symbol reuse in prose and unconfigured domain tokens. |
| MAL-01 Malformed/unsupported | Open expressions, unmatched delimiters, missing operands, unknown glyphs/operators, malformed formulae, unsupported constructs and partial intervals. | Preserve every known atom and missing/unavailable evidence state; image-only content remains a graphic reference. | Failure to match is not proof of prose. Never repair into a plausible expression or silently discard. | Truncated fraction, unmatched (, unknown glyph, incomplete integral, image-only equation, unsupported array and malformed chemical token. |

This matrix distinguishes text parsing from joint structural acceptance without making them separate inference systems. A linear textual fraction can be parsed by grammar; a visually stacked fraction can be seeded by the bar and above/below operand groups, then its ordered operand groups are parsed and bound by the joint solver. A script group can be generated from geometry, parsed as an ordered text interval and attached only when grammar role and geometry support the same base. Missing or competing evidence remains explicit.

### 14.9 Lexical, grammar and convention-profile contract

**A. Lexical alternatives and source fidelity**

1. Preserve original source atoms, Unicode, glyph/source references, extraction order, parent hierarchy, exact capture options, direction/wmode, coordinate frame and relevant typography.
2. Token ranges are half-open and explicitly declare offset unit/indexing convention. Range-to-P2 mapping must be exact where Unicode code points, UTF-8 bytes, provider indices or ligature handling differ.
3. Whitespace and punctuation remain source atoms until a declared rule assigns them. Extraction normalization must not rewrite source.
4. Lexical candidates retain alternatives rather than prematurely deciding identifier, prose, symbol, unit, element symbol, operator or unknown.
5. Whole alphabetic runs remain intact by default. Splitting requires a named production and independently qualified boundary convention; preserve split/merge ancestry and original unsplit atom.
6. Unit and element-symbol vocabularies are separate, case-sensitive/versioned registries with explicit aliases, source/version, additions/removals and collision tests. A registry match creates a lexical candidate, not a semantic claim.
7. Drawing and image observations remain non-text source components and are never synthesized into text tokens.

**B. Recursive grammar contract**

The shared grammar covers the SD-05 model: MathematicalContent includes Expression, Relation, RelationChain, Quantity, Definition, Constraint, System and StructuredNotation. Expression includes Primary, Unary/Binary/N-ary, FunctionApplication, OperatorApplication, GroupedExpression, IndexedExpression and DecoratedExpression. Primary includes Identifier, Number, Symbol, GroupedExpression, ArrayExpression and BoundedOperator. Family productions in §14.8 compose recursively; no family-specific parser fork is permitted.

Each production declares its token/structure pattern, operand positions, required delimiters, permitted omissions, evidence prerequisites, owner/page scope, alternatives, malformed behavior and terminal outcomes. Candidate grammar matches are not accepted graphical structures. The joint solver binds grammar roots to geometry-backed structures; M2/M3 are delivery gates, not sequential inference stages.

**C. Convention cases that must be explicit**

| Case | Required decision contract |
|---|---|
| -x² | Explicit precedence between unary sign and power; retain alternatives if profile does not settle it. |
| sin² x | Distinguish function-power notation from squaring the argument and from (sin x)². |
| a/b/c | Declare associativity for repeated division. |
| a/bc | Declare whether juxtaposition binds with denominator; preserve alternatives if convention does not settle it. |
| a=b=c | Declare relation-chain behavior; do not silently nest equality. |
| xy | Preserve identifier versus product alternatives where configured rules permit both; no arbitrary split. |
| f(x), a(x+1) | Preserve function-application versus multiplication alternatives where both are licensed. |
| 3 sin x | Declare function application and implicit multiplication behavior. |
| 2m | Preserve quantity/unit versus implicit product/identifier alternatives; no dimensional interpretation. |
| H2O, CO, In, As | Apply case-sensitive lexical candidates and formula productions; preserve prose/chemical ambiguity where evidence does not discriminate. |

The profile also defines precedence/associativity for relations, addition/subtraction, explicit and implicit multiplication/division, unary operators, powers, function application, grouping, postfix scripts/accents and domain operators. Parser defaults are never the project convention.

**D. Independent versioning**

Lexical vocabulary, identifier conventions, grammar productions, precedence/associativity profile, parser implementation, structural resolver rules and output schema each carry independent version identities. Result identities include every version that affects the result.

### 14.10 Evidence dependency and recognition-disposition matrix

| Evidence/input | Permitted M2 use | Prohibited inference / fallback |
|---|---|---|
| P1 sealed archive + P2 index | Sole source authority, original observations, exact nested locators and reverse resolution. | No PDF reopen, recapture or second extraction stream. |
| RAWDICT character hierarchy | Primary lexical sequence, Unicode, origin/bbox and parent block/line/span lineage. | Do not assume all visible content is captured or normalize characters. |
| Dict/span/line metadata | Grouping, typography, direction/wmode, font/size/flags and source context. | Italic, font, size, color or superscript flag alone does not establish notation or role. |
| PD-02/03 reading sequence | Logical ordering within established owner. | sort=True, coordinate order or paint order is not authoritative reading order. |
| Text trace / bbox-log | Targeted glyph, overpaint, visibility and extraction discrepancy diagnostics. | Not one-to-one with RAWDICT; never join by array index; paint order is not reading order. |
| SD-06 neutral script facts | Exact P2 script/base locators; span-scoped native TextPage flag; raw origins/bboxes; coordinate frame/transform; local writing-direction basis; baseline/reference hypothesis and provenance; raw/derived displacement; available provider precision; all candidate base groups and attachment alternatives. | No semantic role from a native flag or position alone. Do not use unqualified M1-B 0.5 or nearest-neighbor ranking as acceptance oracles. Direct coordinate relations remain candidate evidence even without a statistical uncertainty bound; precision-sensitive comparisons remain unresolved. Final attachment/role is joint with grammar. |
| SD-07 Phase 1 map/graph | Candidate-agnostic, P2-resolvable text/path/image nodes and neutral relations with exact endpoints, raw measurements, compatible coordinate frame/transform, precision/uncertainty, producer/method version, LOS and non-LOS/intervening-observation evidence, and explicit inventory accounting. | No fraction/radical/vector/matrix/chemical labels; no proximity/LOS/envelope-only acceptance; no incompatible-frame comparison; no silent omission of observations. |
| SD-07 structural candidates + SD-05 grammar roots | Source-addressed geometric component/group candidates, geometry-seeded ordered operand-group parse requests, Earley SPPF roots, grammar role slots, constraints, global decisions and packed alternatives. | Joint solver only: geometry may seed parsing; grammar roots constrain geometric membership; neither evidence class alone forces a semantic role. Preserve the neutral graph/source inventory and every rejected/unresolved candidate. |
| Owner/page/layout context | Exact page and hard owner bounds; region/column remain spatial context. | Do not invent owners or make region/column hypotheses hard owners. |
| Explicit framework marker | May support EXPLICITLY_IDENTIFIED only if producer, semantics and provenance are verified. | Do not imply PyMuPDF supplies a general math AST/recognizer. |
| Image/unknown glyph | Preserve graphic/glyph identity and emit unresolved/unsupported/insufficient evidence. | No OCR/vision or text synthesis from captions or geometry. |

Outcome semantics:
- **EXPLICITLY_IDENTIFIED:** traceable source/framework marker explicitly identifies mathematical content.
- **STRUCTURALLY_RECOGNIZED:** supported grammar parse and all required geometric/source component relationships are jointly established for the production; a renderer or text-only parse cannot upgrade an unresolved structure.
- **PATTERN_ONLY:** lexical/grammar pattern exists but required structural evidence or membership is not established.
- **PARTIALLY_RECOGNIZED:** only part of interval is supported or a limit prevented completion; retain recognized and unresolved intervals.
- **AMBIGUOUS:** multiple supported lexical identities, parses, region boundaries or structural hypotheses remain.
- **UNSUPPORTED:** notation is outside configured grammar; source remains represented.
- **INSUFFICIENT_EVIDENCE:** observations do not justify positive or negative classification.
- **LIMIT_EXCEEDED:** a declared bound was reached; record bound, affected interval, completed work and every unprocessed unit. It is not success.
- **UNAVAILABLE:** required observation/facet was not captured or resolved under the declared profile.
- **EXCLUDED_BY_SCOPE:** explicitly outside M2 (for example image-only OCR); still accounted for.
- **FAILED:** isolated processing failure; retain diagnostic and unprocessed references without aborting unrelated candidates.

No grammar match is not proof of prose. Lexical alternatives and source atoms remain visible.

### 14.11 Four-owner-context qualification matrix

The same lexical and grammar contracts apply in all four contexts. The owner adapter contributes source bounds and lineage only; it must not fork the grammar or change production meaning.

| Owner context | M2 input/boundary | Required recognition cases | Isolation assertions | Downstream boundary |
|---|---|---|---|---|
| Standalone/equation | Complete source-backed notation owner, page identity and P2 locators. | Linear, nested and mixed-family expressions; display candidate may exist but placement is not decided by M2. | No external prose/neighboring equation atoms; full owner accounted. | M3 structures; M6 display layout; later canonical Equation projection. |
| Paragraph | Existing paragraph owner and PD-02/03 sequence; notation may be inline, wrapped or adjacent to prose. | Text–notation–text, punctuation/whitespace alternatives, inline functions/quantities/chemistry and wrapped expressions. | No swallowing words/punctuation, no cross-paragraph candidate, no partial-span replacement. | M4/SD-08 exact mixed-content replacement. |
| List item/worked step | Existing list-item identity, nested paragraph ownership and step order. | Same families plus question, explanatory prose, formula, units and answer within a worked step. | No leakage to sibling items/steps; preserve nested owner path and reading order. | M4/SD-08 list composition; no new step hierarchy. |
| Table cell | Existing Stage 4_T cell identity and cell-local sequence. | Formula/quantity/chemistry mixed with prose; multi-line cell expression; same grammar as other owners. | No cross-cell/row/header leakage; M2 does not reconstruct table topology. | M5/SD-08 only after accepted Stage 4_T cell-owner contract. |

M2-03 must provide context coverage for each family or record why a family/context cell is not represented in the current corpus. Lack of a fixture does not remove a family from product scope. A family not independently qualified in one context is not certified there merely because another context passes.

### 14.12 Independent oracle and adversarial coverage blueprint

This defines M2-03 requirements. It does not claim the oracle has been authored or that M.0 expected results qualify recognition.

**A. Required oracle record**

Each case records stable case ID; source PDF SHA-256 and fixture; capture profile/version; page, coordinate frame and region; exact P2 observation IDs/nested locators; canonical owner path/type; source atom sequence and half-open ranges/offset unit; expected lexical alternatives and token boundaries; grammar production IDs and parse roots/packed alternatives; required SD-06/SD-07 evidence including absent/unqualified facts; for scripts, the native span flag, raw geometry, baseline hypothesis/provenance, measurement-uncertainty contract, geometric-position outcome, exact base/script locators, competing attachments and abstention reason as separate fields; for geometry, exact relation endpoints, frame/transform, raw measurements, source precision, detector predicate, intervening observations and unresolved alternatives; expected disposition/reason and unresolved atoms; positive/negative/ambiguous/malformed/adversarial role and matched-pair ID; independent adjudicator/date/schema version/review status; and training/validation/held-out partition. Held-out labels are not used for rule tuning.

Expected results are authored from the original PDF/source evidence independently of recognizer output. A recognizer-generated parse may be inspected only after the oracle is frozen and cannot rewrite expected truth without a separately recorded adjudication.

**Human/AI authority:** AI recommendations and self-adjudication are stored separately from human review. They do not satisfy the independent adjudicator/date/review-status fields. A qualified human reviewer must inspect the rendered PDF/page crop and relevant P1/P2 evidence; ambiguous or owner-disputed cases require a second independent review. Owner-reported working status is not semantic approval. Each adjudication also records reviewer qualification, fixture revision, source PDF hash, generation/source hash, capture profile, P1 archive/P2 index identity and canonical owner path. Use explicit statuses: pending_human_review, approved, ambiguous, insufficient_visual_evidence, fixture_defect, unsupported_by_profile, pending_second_review or rejected.

Expected results are authored from the original PDF/source evidence independently of recognizer output. A recognizer-generated parse may be inspected only after the oracle is frozen and cannot rewrite expected truth without a separately recorded adjudication.

**B. Required matched controls**

| Control group | Positive target | Negative control | Ambiguous/incomplete control |
|---|---|---|---|
| Identifier/symbol | Variable/Greek identifier in expression | Italic/Greek-looking prose | xy identifier versus product |
| Operators/relations | Explicit arithmetic/relation | Hyphen, underline, table rule, diagram arrow | Glyph/relation identity unresolved |
| Grouping | Nested balanced delimiters | Prose punctuation/brackets | Unmatched or ambiguous bars |
| Functions | Configured named function and argument | Same name in prose | f(x), a(x+1) application/product |
| Precedence | Convention cases with adjudicated parse | Same tokens in prose | -x², sin²x, a/bc, a=b=c |
| Fractions | Linear slash and supported stacked fraction | Table border/underline/minus | Competing bars/incomplete operand |
| Radicals | Radical with supported radicand | Checkmark/decoration | Radicand scope unresolved |
| Scripts | Supported script/base structure | Footnote/ordinal/raised prose | Multi-character base or role unresolved |
| Calculus | Derivative/integral/limit | Similar marks in prose | Missing differential/detached bounds |
| Sums/products | Operator with supported bounds/body | Sigma/product as identifier | Bound/body attachment unresolved |
| Vectors | Supported vector accent and operation | Diagram arrow/annotation | Arrow/accent base ambiguity |
| Matrices/arrays | Supported row/column/cell structure | Aligned prose/neighboring table cells | Ragged/missing cell or delimiter ambiguity |
| Quantities/units | Configured number+unit | Unit-like letters in prose | Unit/identifier collision |
| Physics pattern | Mixed configured vector/quantity/operator expression | Generic prose/unrelated symbols | Generic algebra versus physics pattern |
| Chemical formula | Case-sensitive formula/group | Element-like ordinary words | In, As, CO and capitalization ambiguity |
| Chemical reaction | Species, coefficients, arrow, phase | Diagram arrow/prose arrow | Detached condition/incomplete species |
| Sets/logic/geometry | Configured membership/quantifier/relation | Ordinary braces/angle prose | Delimiter/symbol role ambiguity |
| Engineering/statistics | Explicitly configured production | Same symbol in prose/another domain | Unconfigured domain token |
| Malformed/unknown | Explicitly represented unsupported source | Must not silently become prose | Unknown glyph, image-only, truncation, parser failure |

**C. Required compositional benchmark expressions**

At minimum, independently adjudicate examples corresponding to SD-05 §9/§11:

- v² = u² + 2as — powers, implicit multiplication, relation and additive composition.
- F = mg sin θ — identifiers, implicit multiplication and function application.
- s = ut + ½at² — coefficients, implicit multiplication and powers.
- ∫₀ᵗ a(τ) dτ — integral, bounds, function and differential.
- Vector force relation q(E + v × B) — vector decoration, operations, grouping and relation.
- ∇ × (∇ × A) and ∇ · (ρv) = 0 — nested vector calculus.
- d/dt(mv) — derivative, fraction-like structure, grouping and vector notation.
- A x = b and det(A − λI) = 0 — matrix/vector and determinant productions.
- ∫₀¹ sin(x²) dx and Σᵢ₌₁ⁿ i² — nested function/calculus and bounded operators.
- r(t) = (x(t), y(t), z(t))ᵀ — function application and array/column structure.
- H₂O, NaCl, NH₄⁺, isotope forms and 2H₂ + O₂ → 2H₂O — chemical tokens, counts, charge, coefficients, arrows and phases.
- F=ma — generic algebra is required; a physics-style pattern alternative remains pending the explicit syntax-template and negative-control decision. No physical interpretation is inferred.

These are oracle targets, not claims that production code currently recognizes them. Exact source rendering and evidence must be adjudicated; LaTeX strings alone are not PDF oracles.

**D. Layout/capture adversaries preserved for downstream hand-off**

Retain rotated/vertical writing, line direction/wmode, multi-column extraction order, sort=False versus sort=True, ligature/whitespace/clip-option differences, RAWDICT/text-trace cardinality mismatch, clipped/overpainted glyphs, image-only notation, display formula without equals sign, centered heading/short variable, inline formula on prose line, and notation in caption, worked step and table cell. M2 does not decide SD-09 display grouping from these facts.

### 14.13 Acceptance measures and evidence sufficiency

M2-02 freezes measurement dimensions; M2-03/M2-11 establish data and approved thresholds. Do not invent numeric pass thresholds before the adjudicated corpus is representative.

Report by family × production × owner context × evidence profile × expected disposition:
- candidate-region precision/recall where independently annotated;
- token/lexical identity and boundary accuracy, including split/merge errors;
- production precision/recall and false-positive/false-negative examples;
- parse-alternative completeness and ambiguity correctness, including false forced-resolution rate;
- exact source mapping/provenance and unassigned-atom rates;
- structural-prerequisite compliance and unsupported-evidence promotion count (must be zero);
- exactly-one terminal accounting and cross-owner/page violations (must be zero);
- deterministic replay equality and resource-limit correctness;
- abstention correctness for ambiguous, unsupported, unavailable and insufficient-evidence cases.

A family is not certified from one positive, a renderer's output, aggregate accuracy or a test in another owner context. A family/context/profile cell is not certified until its independent oracle is sufficient and threshold approved. If evidence is insufficient, report counts/failure taxonomy and leave it unqualified.

### 14.14 Joint M2/M3 inference and downstream hand-off

M2 and M3 are not sequential inference systems. The joint algorithm runs a bounded agenda over independent lexical/grammar hypotheses and neutral geometric/structural candidates. Geometry can seed ordered operand-group parse requests; Earley parses those text intervals and returns SPPF roots; the graph solver binds roots to geometric components through grammar role slots and source-addressed constraints. Parse-root boundaries constrain geometry; geometric groups can expose parse candidates that a flattened owner-line parse misses.

The shared artifact contains: source/page/owner references; ordered text-token streams and geometry-seeded parse requests; lexical alternatives; complete/partial Earley roots and SPPF provenance; neutral geometric primitives/relations; structural candidates; grammar role slots; accepted/rejected/unresolved constraints; packed joint structures; all rule/profile versions; resource limits and unprocessed work; and separate source-observation versus derived-hypothesis accounting.

The joint solver is deterministic and bounded. It applies hard source/page/owner/frame/grammar constraints, versioned geometric predicates and global nesting/component rules. It preserves multiple globally consistent alternatives and returns incomplete status on a declared bound. It does not call SD-05 recursively, and no finalized M3 result is fed into a second M2 parse. A new explicitly versioned recognition run is required if a downstream owner/layout stage identifies a missing source boundary.

M.2/M.3 acceptance gates divide implementation maturity: M.2 establishes the shared graph/forest interface and a small end-to-end joint vertical slice; M.3 expands structural families and qualifies global conflict resolution. They do not divide grammar from geometry.

The joint notation artifact is handed to M.4/M.5 owner composition and M.6 display/rendering. Those stages preserve exact source membership and consume the same artifact; they do not parse or invent internal expression structure independently.



### 14.15 M2-02 closure decision

The M2-02 joint scope matrix is now defined by §§14.8–14.14. It covers the complete family inventory in Part 24 and SD-05, SD-06/SD-07 evidence prerequisites, M2/M3/M4/M5/M6 boundaries, four owner contexts, compositional/adversarial oracle requirements, convention cases, outcome semantics, measurement dimensions and M2-to-M3 hand-off.

**M2-02 disposition: complete as a scope/evidence/oracle blueprint.** This does not mean M2-03 oracle artifacts have been authored, any family has passed recognition qualification, the parser has been selected, or production implementation is complete. Those remain separate gates and require independent evidence.

## 15. M2-01/M2-02 gate outcome and next action

| Item | Outcome | Evidence / remaining condition |
|---|---|---|
| M2-01 — implementation inventory and gap audit | **Complete** | §13 records the actual V1 implementation, reuse opportunities and gaps. |
| M2-02 — complete family/evidence/oracle blueprint | **Complete** | §§14.8–14.14 map all Part 24/SD-05 families, lexical/grammar requirements, evidence prerequisites, four owner contexts, adversarial oracle requirements, metrics and M2-to-M3 hand-off. |
| M2-03 — independent recognition oracle and adversarial controls | **In progress — source-derived semantic expectations implemented; independent review gate open** | `scripts/build_notation_source_oracle.py` preserves all 44 generation cases, emits stable source-addressed token identities, lexical roles, delimiter trees and source-explicit construct candidates (including fraction component ranges and TeX environments), and records per-case review metadata. The integration ledgers bind source elements/tokens to actual P1/P2 observations and preserve PDF hashes, capture profiles, runtime and explicit support discrepancies. The six imported LaTeX pages remain page-scope-linked where glyph correspondence is not established. Remaining: independently reviewed semantic production trees/alternatives, stronger token-to-glyph correspondence where supported, family × owner-context matrix gaps, independent reviewer sign-off and held-out split. |
| Parser strategy selection | **Deferred pending prototype** | Compare bounded generalized parsing approaches against the complete compositional requirements; do not select based on the current flat matcher. |
| M.2 implementation/qualification | **Corrective implementation in progress; qualification blocked** | The project owner subsequently authorized bounded implementation of the adjudicated M2 token-coverage defect and M2–M3 stacked-fraction hand-off. The changes are recorded in §17; no M2/M3 qualification is claimed. |

**Next action:** complete the remaining M2-03 oracle and independent-review gates. The owner-authorized corrective implementation in §17 is a bounded remediation prototype, not a waiver of the oracle, held-out, family-coverage or qualification gates; do not expand grammar families or declare M2/M3 complete until those gates pass.


## 16. M2-03 AI self-adjudication progress — 2026-12-16

The project owner explicitly authorized ChatGPT to self-adjudicate this phase. The resulting [M2–M3 Self-Adjudication Packet](../../validation/stage-4m-m2-m3-self-adjudication-20261216.md) and [44-case machine-readable ledger](../../validation/stage-4m-m2-m3-self-adjudication-20261216.json) record semantic decisions for the 22 original M0 cases, 16 generated equation cases and 6 imported-LaTeX cases.

The adjudication is independent of recognizer output: expected meaning was derived from controlled fixture declarations, exact source coordinates, imported TeX source and project-owner findings. Conflicts were retained rather than silently normalized. The packet identifies the `fraction_competing_bars` fixture/description mismatch, the `footnote_ambiguous` disposition conflict, the semantic role of the minus-sign control, and the seven owner-reported problem cases.

**M2-03 progress decision:** AI semantic adjudication is complete for all 44 case IDs. This does not yet satisfy the complete M2-03 exit gate: the semantic ledger still needs exact per-case PDF/capture/P2 locator bindings, independently qualified owner paths, rendered-PDF visual adjudication for all required structural cases, matched controls for every admitted production, and a held-out partition. The six imported-LaTeX cases are adjudicated from TeX source only; rendered-PDF/P1/P2 qualification is not claimed.

The same packet adjudicates the current implementation against Part 29 Step 2 and Step 3. M2 remains a lexical/pattern candidate baseline rather than a complete compositional recognizer. M3 remains neutral geometry plus a narrow fraction/script resolver rather than full structural reconstruction. Neither Step 2 nor Step 3 is certified complete. The M2/M3 defects and minimal implementation sequence are recorded in the packet; M2-01 and M2-02 are not reopened.


## 17. Owner-authorized M2/M3 corrective implementation — 2026-12-17

The project owner explicitly directed implementation of the two highest-priority defects on `feat/dev_canonical_model_impl_p4`. This authorizes a bounded corrective implementation despite the still-open independent M2-03 exit gate; it does not waive that gate or certify either step.

- **M2 complete-token coverage:** `recognized` now requires the grammar evidence token set to equal all significant tokens in the candidate interval. Partial grammar matches retain their production/evidence references as `pattern_only` and expose `unconsumed_token_ids`; they are no longer promoted to complete recognition. The coverage predicate is explicit and unit-tested against a prose-prefixed equation interval.
- **M2 operand hand-off:** M2 separately preserves lexical operand-candidate token IDs for numeric and single-symbol tokens. These are neutral lexical candidates, not semantic claims that a token is a numerator or denominator.
- **M3 stacked-fraction resolution:** M3 now combines independent M2 operand candidates from above and below a source-attributed horizontal stroke using existing neutral projection edges and the existing local alignment/spacing checks. Accepted structures retain both M2 candidate IDs. Stroke qualification is scale-relative to captured drawing bounds. Multiple strokes claiming the same operand pair collapse to one ambiguous decision rather than multiple accepted fractions.
- **Tests changed:** the notation relationship tests now cover complete-token coverage, the stacked-fraction hand-off, and competing-bar ambiguity. These tests have been authored but have **not yet been executed** in this work session; the latest branch commit has no associated Actions run available to verify them.

**Current disposition:** corrective code is committed; runtime/test validation remains outstanding. The fraction resolver remains deliberately limited to one token above and one token below a horizontal stroke. Multi-token operands, nested fractions, rotated fractions, recursive notation grammar, and complete competing-structure resolution remain out of scope. M1-B script acceptance remains blocked on its unqualified measurement. Step 2 and Step 3 remain **not complete**.


## 18. Owner-authorized compositional M2 grammar implementation — 2026-12-17

The owner explicitly directed expansion of the existing M2 lexical alternatives and narrow line grammar against SD-05–SD-09. This section records the current implementation slice. It does not waive the M2-03 independent-oracle gate or claim M2 completion.

### 18.1 Historical implementation snapshot

The initial implementation notes below describe the bounded precedence-profile/Pratt prototype and its then-current test status. They are historical evidence, not a description of the current public parser. The selected Earley/SPPF implementation and current status are recorded in §18.3, §19 and Part 30.

- Added `specialists/notation_grammar.py`: a deterministic, bounded recursive precedence-profile parser over source-addressed tokens, with a shared packed parse DAG that interns same-span nodes and packs competing production/child choices. It records parse trees, packed-node IDs, production IDs, family labels, token membership, convention-profile identity and grammar/parser versions. It retains alternatives across explicit profiles for implicit multiplication versus division, relation/division associativity, unary/power and script precedence, identifier-call versus multiplication, function-power application, large-operator versus function interpretation, unit-vocabulary interpretation, differential notation and case-sensitive chemical-symbol interpretation.
- Expanded productions for unary/binary/n-ary composition, equations, definitions, constraints, relation chains and systems, addition/subtraction, multiplication/division, powers, implicit juxtaposition, nested mathematical grouping, function application/composition/powers, radicals, derivative ratios and differential terms, large-operator candidates, vector-calculus operator applications, quantity/unit products/quotients/powers, set/logic/geometry relations and quantifiers, chemical element-sequence/formula concatenation and reaction-arrow candidates, sequence ellipses, and comma/semicolon-separated array candidates. The generic nested mathematical grouping does not establish nested chemical formula groups. A configured physics-style profile emits a syntax-pattern alternative only when relation syntax composes with quantity, calculus or vector evidence; it does not infer physical meaning.
- Preserved whole alphabetic source tokens. Chemical element sequences are lexical alternatives only when the complete source token has an exact case-sensitive segmentation in the finite element-symbol vocabulary; the original token and ordinary identifier interpretation remain available. No source characters are silently split or rewritten.
- Expanded the finite, versioned unit vocabulary. Unit identity remains an alternative to identifier identity; quantity recognition does not imply dimensional validation.
- Added source-address-scoped half-open token ranges using the `rawdict_span_character_index` offset unit. Parse alternatives reference exact token IDs and retain grammar, convention and parser versions.
- Added bounded subregion parsing within an owner line. A valid expression embedded in prose can be retained as `partially_recognized` with the surrounding source tokens explicitly unconsumed. Spaced prose words are not implicitly multiplied merely because they are alphabetic.
- Added explicit nesting-depth, production-step, parse-alternative, per-region token, per-owner-line token and page grammar-token bounds. Each limit reports its exact name/value. Reaching the page grammar-token budget preserves the complete lexical token/source inventory while later candidates receive `resource_limit_exceeded`; it does not drop the tail. Unexpected parser exceptions fail only the affected candidate and are recorded by stable exception class.
- Structural constructs requiring upstream neutral evidence carry explicit prerequisites such as `sd06.script_attachment`, `sd06.function_script_scope`, `sd06.sd07.operator_limits`, `sd07.radical_scope` and `sd07.array_membership`. They remain pattern/partial candidates until those evidence contracts are met; M2 does not assign graphical roles.
- Added exactly-one terminal disposition records for each declared owner-line notation candidate. Candidate-set validation rejects missing/duplicate terminal records, mismatched dispositions, duplicate source-observation ownership, and broken token-to-source-observation lineage. Unconsumed source observations remain explicit.
- Added `specialists/notation_claims.py` to bind every candidate to P3 material claims and a P3 claim-evidence index. Claims cite the full candidate region through P2 source-address entries; ambiguous parses are preserved as non-exhaustive alternatives with alternative-specific evidence. A complete syntax parse is only a tentative syntax claim, never a claim of mathematical truth. Page and archive/index bindings are checked.

### 18.2 Tests authored

Added `tests/unit/pipeline/v1/specialists/test_notation_grammar.py` for recursive grouping, relation/arithmetic composition, relation systems and n-ary sequences, definitions/constraints, function application/composition/powers, unary/power/script precedence, convention alternatives including `a/bc`, identifier-call ambiguity, large-operator/function ambiguity, unit alternatives, chemical word/element ambiguity, derivative/differential terms, vector calculus, integral-bound prerequisites, physics-style syntax alternatives, reaction arrows, array/sequence candidates, malformed delimiters, inline prose subregions, packed-forest serialization and resource limits. Extended `test_notation_relationships.py` with generated PDFs asserting exact subregion membership, unconsumed prose, source-range metadata, total-token-limit preservation, exactly-one terminal accounting and P3 claim/evidence binding for ambiguous parses.

**Historical execution note:** at the time this test inventory was written, tests had been authored but not yet executed in that session. Subsequent focused CI evidence is recorded in §19.6–§19.11; the latest run reports three failures.

### 18.3 Explicit remaining M2 gaps

This is a meaningful grammar expansion and the selected bounded Earley/SPPF parser is now implemented on the public recognition path, but it is not qualified. Further required work includes higher-order/mixed derivatives, piecewise/conditional constructs, bounded-operator/sequence coverage, physics-pattern coverage, and chemistry nested formula groups, complete reaction-arrow vocabulary, compact participant separators, isotope/superscript-charge scope, geometry-attached reaction conditions and exact source-subspan preservation. The V1 chemistry grammar currently lacks required nested formula-group productions; hydrate components are legacy-supported but explicitly deferred outside the current M2-02 scope. The legacy chemistry_profile.py parser is not evidence of V1 support. Also required: complete lexical convention profiles; family × owner-context oracle coverage; exact source-range/lineage reconciliation against all M1/P2 source atoms; page/facet unavailable and out-of-scope terminal accounting; P3 claim-builder invocation in the V1 stage orchestration; and V1 stage integration/reload tests. Array syntax is only a candidate until SD-07 Phase 1/Phase 2 evidence establishes structure; matrices are not accepted by M2 from commas or alignment alone.

SD-06 remains a neutral positional-evidence provider: raw geometric relations and candidate attachments may seed the joint solver, but unqualified measurements cannot independently establish exponent, subscript, charge or isotope roles. SD-07 Phase 1 produces neutral page geometry; structural hypotheses from SD-07 participate with SD-05 grammar in the same bounded solver. M.2/M.3 are implementation slices of that joint algorithm, not separate inference passes. SD-08 prose interleaving and SD-09 display grouping/alignment/labels remain M4/M6 responsibilities and are not implemented here.

**Current disposition:** M2 grammar capability has expanded substantially, but M2 remains **in progress and unqualified**. Step 2 and Step 3 remain open until their independent exit gates, current-HEAD CI, corpus and owner-context evidence pass.


**M2 work-package refinement (current):** M2-04 has source-address-scoped half-open lexical ranges; M2-05 uses the selected bounded Earley/SPPF parser on the public path, with grammar/materialization correctness still open; M2-06 has explicit convention profiles and lexical alternatives but not the complete SD-05 convention matrix; M2-07 emits explicit SD-06/SD-07 prerequisites without assigning structure; M2-08 has candidate-level terminal dispositions and a P3 claim/evidence builder but is not wired into the V1 stage; M2-09 has parser/region/owner-line/page bounds and per-candidate fail-closed handling, but the same max_alternatives input still couples Earley state/node caps to public AST projection and Earley limit names are misreported; page/facet unavailable/excluded accounting also remains open. M2-10/M2-11/M2-12 owner-context, held-out corpus and stage integration gates remain open.


## 18. Parser architecture correction — generalized Earley decision (2026-12-17)

**Historical decision record:** the implementation-status statements in this section describe the point when the Earley architecture was selected. They are superseded by the current implementation checkpoint in §19; the rationale and selected architecture remain authoritative.

The previous M2 implementation used a hand-written Pratt parser across multiple convention profiles, then constructed a packed parse DAG from the resulting alternatives. This was a useful bounded prototype for precedence-sensitive expressions, but it did not satisfy SD-05 §5 as the authoritative parser: profile enumeration is not generalized parsing, and a packed DAG built after deterministic parsing cannot recover lexical or syntactic derivations that were never explored.

The design decision is now recorded in [Part 30 — M2 generalized parser architecture and implementation](30-pipeline-v1-p4-stage-4m-m2-generalized-parser-design.md).

**Selected target:** a bounded Earley parser over a lexical-token lattice, backed by a shared packed parse forest (SPPF). Earley is selected over GLR for the initial implementation because M2's principal requirement is general CFG composition with lexical ambiguity and evidence-gated productions. GLR remains a measured optimization alternative. A Pratt helper is permitted only inside a production whose lexical identity and precedence are already settled; it is not the grammar engine.

**Implementation status at the time of this decision:** the architecture and design artifact were committed, but the existing Pratt implementation was still the production code. That historical statement is superseded: the public `parse_notation_tokens()` entry point has since been migrated to Earley. The remaining current implementation defect is the integral `Content` wrapper relationship recorded in Part 30 §12.7.

**Dependency decision:** Lark remains a development-only prototype/comparison dependency. The production parser must enforce SD-05's explicit chart-work and packed-alternative limits before unbounded expansion; a library adapter is not accepted until those limits can be demonstrated at the parser boundary.

**Qualification boundary:** parser implementation and M2 corpus qualification remain separate. Independent oracle review, held-out evaluation, exact P1/P2 source bindings, four owner-context coverage, and SD-06/SD-07 structural evidence qualification remain open.


## 19. Current M2 parser implementation and qualification checkpoint — 2026-12-17

**Authority structure**

- **Part 24 and SD-05–SD-09:** governing product scope, domain contracts, evidence requirements and ownership.
- **Part 29:** five-step delivery roadmap, responsibility boundaries, sequencing and completion gates.
- **Part 28 (this document):** M2 work packages, evidence matrix, implementation status and qualification gates.
- **Part 30:** authoritative M2 parser architecture, correctness invariants, implementation and parser-regression tracker.

**Current implementation/CI baseline:** branch `feat/dev_canonical_model_impl_p4`, source/test baseline commit `4bc0d35fff7ceebc7f4d46ecbc1cb13473c997c8`; focused CI [run `50156490687`](https://github.com/balajit/learning_platform/actions/runs/50156490687) reports **82 passed, 1 failed**. The remaining failure is `test_integral_application_composes_bounds_body_and_differential`.

The public `parse_notation_tokens()` path now uses the selected bounded Earley/SPPF architecture. The previous failing diagnostic showed a full-span `CalculusExpression` but no corresponding `Content -> CalculusExpression` wrapper. It did not include the parser limit fields, so that partial forest was insufficient to prove a grammar-composition defect. Source inspection found that completion scanned all chart states at an origin and charged unrelated waiters against the work budget. This implementation replaces that scan with an insertion-ordered index keyed by expected nonterminal, without increasing the 20,000-step bound. The revised regression checks the limit state, raw forest edge and public materialization separately. CI validation is pending; see Part 30 §12.8.

**Current work-package disposition**

- M2-01 inventory: complete.
- M2-02 family/evidence/oracle blueprint: complete as a design artifact.
- M2-03 independent oracle adjudication: partial; the 44-case adjudication packet exists, but independent review, held-out cases and full family/owner-context coverage remain open.
- M2-04 source-preserving tokenization and lexical alternatives: implemented in the current parser path; full P1/P2 lineage reconciliation and page/facet accounting remain open.
- M2-05 compositional grammar and parser implementation: Earley/SPPF selected and public entry point migrated; completion now uses indexed nonterminal waiters to avoid charging unrelated chart states; integral regression validation is pending.
- M2-06 parser-strategy decision: selected Earley; decision complete, empirical implementation/performance/qualification evidence remains open.
- M2-07 structural recognition/global resolution: remains constrained by the SD-06/SD-07 evidence and ownership gates; no geometry is inferred by M2.
- M2-08 recognition dispositions, P3 evidence and terminal accounting: candidate-level mechanisms exist; full page/facet accounting and V1 stage orchestration remain open.
- M2-09 determinism, bounded work and failure containment: explicit limits are implemented; current integral composition must pass within the existing 20,000-step limit, and broader bound/omission reporting remains to be verified.
- M2-10 through M2-12 owner-context, controlled/real-PDF qualification and stage integration/reload: open.

**Remaining sequence:** verify the indexed completion fix with all three focused parser modules; inspect the limit state, SPPF grammar reachability, Content wrapper edge and public materialization independently; reconcile the Part 30 issue tracker against exact CI evidence; then continue independent-oracle, held-out, owner-context, provenance, P3/V1 integration and SD-06/SD-07 qualification. Focused parser CI is an implementation gate, not a substitute for M2 corpus qualification.

**Disposition: PARTIAL — M2 remains in progress and unqualified.** No Step 2 or Step 3 completion claim is made.


### 19.1 Earley completion scheduling correction — validation pending

The Earley engine's completion path now indexes waiting chart states by expected nonterminal and chart boundary. This avoids repeatedly scanning unrelated states and consuming the bounded work budget on waiters that cannot advance. The change preserves insertion order, the existing resource limits and the selected Earley/SPPF architecture. The integral regression now checks the parser limit state, complete-span forest node, exact Content-wrapper child edge and public AST result independently. A separate engine regression exercises many irrelevant waiters under a fixed work budget.

The implementation is committed with the tests; CI validation is pending. P4-M2-07 remains open until the focused parser modules pass.

### 19.2 Earley and AST-materialization diagnostics — implementation checkpoint

The parser result now exposes immutable aggregate and per-production counters for prediction, lexical-edge scanning, accepted state paths, completion attempts, relevant completion waiters, duplicate-state reuse, duplicate-path rejection, packed-forest node creation and packed-alternative insertion. Counters are returned for successful parses and parser resource-limit exits. Existing `steps` semantics and configured bounds are unchanged.

The public grammar result also exposes a separate materialization diagnostic record for packed nodes expanded, derivation combinations examined, AST alternatives emitted and cap-truncation witnesses. The truncation count is intentionally a count of observed omitted witnesses, not a claim to enumerate every derivation beyond a cap. Per-production attribution follows the production whose state/alternative is being processed, with completion waiter work assigned to the waiting production.

This instrumentation is intended to distinguish chart/forest work from SPPF-to-AST projection. It does not raise or otherwise alter the current 64-alternative cap, change grammar productions or identifiers, change persisted parse-alternative serialization, or qualify M2. Focused counter tests have been added; their CI result is pending. The prior `max_parse_alternatives` failure remains unresolved until independently diagnosed and corrected.

### 19.3 Diagnostics validation checkpoint

Focused CI run [50161343664](https://github.com/balajit/learning_platform/actions/runs/50161343664) reported **86 passed, 1 failed**. The remaining failure is the integral-composition test, which still reports `max_parse_alternatives=64` after 2,197 parser steps. This is not evidence of a `max_steps` failure and is not resolved by the diagnostics implementation.

The failure assertion now reports the aggregate Earley and materialization counters plus high-work/cap-truncated production entries. The next run is intended to distinguish a chart-state/forest alternative limit from AST materialization truncation. The state-path counter was also corrected to count only paths admitted after the per-state cap check. All resource limits remain unchanged; M2 remains unqualified.

### 19.4 Underlying Earley limit source

The public grammar result now carries the raw Earley `limit_name` and `limit_value` in addition to the existing compatibility-facing limit fields. This preserves the distinction between a chart/parser bound and a materializer cap without changing existing limit labels.

Focused CI run [50161692951](https://github.com/balajit/learning_platform/actions/runs/50161692951) reported **87 passed, 1 failed**. The integral failure still occurs at `max_parse_alternatives=64` after 2,197 parser steps. Materialization counters show 151 packed nodes expanded, 1,517 combinations examined, 64 AST alternatives emitted and 8 truncation witnesses. The materializer therefore encountered its cap; the raw Earley limit field is added to establish whether a parser-side alternative bound was also reached. No cap increase or qualification claim is made.

### 19.5 Integral regression source — confirmed

Focused CI run [50162046084](https://github.com/balajit/learning_platform/actions/runs/50162046084) reports **88 passed, 1 failed**. The integral case still maps to public `max_parse_alternatives=64` after 2,197 Earley steps, but the retained raw Earley limit name/value are both `None`: the Earley engine itself did not exhaust a parser resource bound.

Run [50161692951](https://github.com/balajit/learning_platform/actions/runs/50161692951) measured 151 packed nodes expanded, 1,517 derivation combinations examined, 64 AST alternatives emitted and 8 truncation witnesses. The current evidence therefore locates the failure in AST materialization. Per-production materialization counters are available for the next policy decision. Do not increase the cap without first reconciling deterministic projection, completeness and public-result behavior. M2 remains unqualified.


## 19.6 Separate intermediate materialization work from public alternatives

**Implementation baseline:** commit `4180ef2c6b06012fae5d38e9a9324474c41a6d09`; corrective implementation and focused regression are prepared in the next source change; CI pending.

The confirmed defect is a limit-semantics collision in `materialize_sd05_earley_result()`: the `max_alternatives` argument is applied to every intermediate packed-forest node and then applied again to completed public alternatives. An intermediate node can therefore truncate derivations before the root projection has filtered, deduplicated and selected complete candidates. That intermediate truncation is incorrectly surfaced as `max_parse_alternatives`, even when the public root set itself has not exceeded 64 alternatives.

The correction keeps the public contract unchanged and separates the bounds:

- `MAX_PARSE_ALTERNATIVES = 64` remains the cap on completed public alternatives per source span.
- `MAX_MATERIALIZATION_COMBINATIONS = 20_000` bounds the total intermediate SPPF-to-AST derivation combinations examined across the materialization operation.
- Hitting the intermediate work bound reports `max_materialization_combinations`; it is not mislabeled as a public alternative overflow.
- Intermediate nodes are expanded round-robin across packed productions under the global work budget. The materializer still preserves the packed forest and reports omitted derivations through its truncation diagnostics.
- Nesting-depth and Earley chart-work limits remain independent and unchanged.

The integral regression asserts that materialization examines more than 64 derivation combinations while still returning a complete, non-limited public result. The explicit `max_alternatives=1` regression asserts that intermediate expansion proceeds beyond one combination while the final public result still reports its own alternative limit when appropriate.

**Validation status:** focused CI run [50165690088](https://github.com/balajit/learning_platform/actions/runs/50165690088) reported 86 passed, 3 failed. The integral case still reports the public 64-alternative cap; two chemistry composition assertions also fail after the global intermediate expansion change. The corrective approach is not accepted. This change does not qualify M2.

## 19.7 First separated-budget CI result and diagnosis continuation

Focused CI run [50165690088](https://github.com/balajit/learning_platform/actions/runs/50165690088) reported **86 passed, 3 failed**. The integral case still reports `max_parse_alternatives=64`, which means the expanded intermediate derivations now also overflow the completed public-result cap. Two chemistry regressions lost expected public alternatives (phase-marker composition and full reaction-span coverage), indicating that the global expansion budget/order is starving later derivations or that the projection is exposing too many alternatives before those candidates are reached.

The 20,000-combination global budget is therefore not accepted as the final policy. The next run adds concise per-production materialization diagnostics to the three failing assertions so the next correction can distinguish:
- genuine completed-root alternative overflow;
- intermediate derivation expansion that starves later productions;
- root ordering/projection that omits required chemistry alternatives.

Do not relax the public 64-alternative cap or mark P4-M2-07 resolved from this run. The implementation remains partial and M2 remains unqualified.

## 19.8 Grammar terminal-role and production-inventory correction — 2026-12-17

The current token projection admits reaction-arrow tokens as both generic relation and chemistry reaction terminals. The Earley grammar can therefore derive both a generic relation and a dedicated chemical reaction from the same arrow token. The latest focused run [50166184548](https://github.com/balajit/learning_platform/actions/runs/50166184548) reports **86 passed, 3 failed**. In the two chemistry failures, `sd05.relation.binary.v1` accounts for 11,400 and 7,400 derivation combinations respectively, while the expected phase-marker or reaction-side public alternative is absent.

This is a verified overlap and a materialization-work observation. It is not yet a complete causal proof of where each expected alternative disappears. The correction must trace the same candidate through lexical role generation, Earley forest construction, root collection, AST expansion, structural filtering, deduplication and public result.

Required changes to the M2 work package:

1. Separate the observed arrow glyph from its candidate terminal roles.
2. Require a reaction-arrow role plus complete chemical-species composition on both sides for a chemical-reaction production.
3. Retain generic mapping/relation alternatives when independently licensed; do not suppress genuine ambiguity.
4. Do not create generic relation derivations solely from the arrow glyph when the surrounding structure does not independently license a mathematical relation. If both reaction and relation parses are independently supported, preserve both.
5. Inventory grammar productions and reconcile equivalent rules by syntax, evidence prerequisites, profile and observable structure.
6. Assert raw forest and public-result behavior for reaction, mapping, ambiguous arrow, reversible arrow, graphic-arrow and incomplete-side cases.

The selected Earley/SPPF architecture remains in force. This item does not reopen parser selection or authorize a parser rewrite. The materialization failures are tracked separately in Part 30 and the consolidated equation-building remediation review.


## 19.9 SPPF-first root preservation and bounded AST projection — 2026-12-17

### Verified implementation gap

The current materializer expands every child node into AST-option tuples, enumerates their Cartesian product, and stores fully expanded intermediate trees before it filters and deduplicates complete roots. Its structural signature includes production ID. It applies the public 64-alternative cap before its final maximal-span filter, which removes strict token-ID subsets without proving that they are redundant. The projected forest-node record also drops the Earley node's explicit start/end boundaries.

The Earley result already provides root-node IDs, but the materialized GrammarResult does not retain them independently. The candidate builder derives grammar production IDs and evidence token IDs from materialized alternatives; the candidate model then requires every serialized forest node to be covered by those derived evidence IDs. A materialization limit can therefore leave forest/root evidence without a complete candidate representation. This contract must be corrected and tested.

### Required target algorithm

1. Keep the Earley SPPF authoritative and preserve all packed nodes, exact start/end boundaries, packed alternatives, family/profile/evidence attributes and child references.
2. Preserve the complete start-symbol root and all partial root references independently of AST projection. Each reference includes the root node ID, exact source interval, ordered token coverage and complete/partial status.
3. Discover and classify roots from packed metadata without expanding the Cartesian product of child derivations.
4. Deduplicate at the packed/structural level. Structural identity includes node kind, exact interval, ordered token IDs, child structure, family/profile and meaning-bearing evidence attributes. Production IDs remain provenance; they are not alone a semantic distinction.
5. Keep distinct family/profile/evidence/source-coverage alternatives. Merge only demonstrably equivalent structures and retain all derivation provenance.
6. Do not remove roots globally by strict token-ID set inclusion. Use exact source intervals and root roles; retain independent partial candidates with explicit outcomes.
7. Materialize fully expanded AST trees only when required by a consumer, under a separate deterministic projection-work budget. A projection limit must not erase an SPPF root.
8. Apply the public per-span AST projection cap after root-level structural deduplication. Keep chart, forest, root, projection-work and projected-output limit outcomes separate.
9. Derive candidate grammar evidence and source accounting from root references/forest coverage, not solely from materialized ParseAlternative trees. Persist forest-only tokens even when no complete AST projection is available.

### Required regressions

- Full-span integral and full-span chemical reaction roots survive independently of AST expansion.
- More than 64 intermediate child combinations do not by themselves trigger the public 64-root projection cap.
- More than 64 genuinely distinct public projections trigger only the public projection limit and preserve the packed roots.
- Equivalent trees with different production IDs deduplicate structurally while retaining provenance.
- Different family/profile/evidence interpretations remain separate.
- Nested and partial root intervals are not discarded by token-set subset heuristics.
- A forest node containing tokens absent from all materialized ASTs can still be serialized and validated in the candidate artifact.
- Every parser/materializer limit reports its own name/value and unprocessed scope.

### Current disposition

The latest focused run [50166184548](https://github.com/balajit/learning_platform/actions/runs/50166184548) remains **3 failed, 86 passed**. The first separated-budget implementation is not accepted. No materializer fix or M2 qualification is claimed.


## 19.10 Recognition result versus AST projection contract — 2026-12-17

The M2 result contract must not make successful AST expansion a prerequisite for preserving a grammar recognition result.

### Required result fields and derivation rules

- Preserve both the complete Earley start-symbol root (when one covers the requested input interval) and all partial start-symbol root references.
- Each root reference carries its packed node ID, exact source start/end boundaries, ordered source token IDs, family/profile alternatives and complete/partial disposition.
- Preserve exact start/end boundaries on every serialized packed forest node. Token-ID sets alone are not an interval contract.
- Preserve packed alternatives, child-node references, production provenance and evidence prerequisites even when no AST projection is produced.
- Derive grammar production IDs, family labels, profiles, ambiguity, complete coverage and grammar-evidence token IDs from root references and reachable packed alternatives—not only from materialized ParseAlternative trees.
- Keep source accounting distinct: tokens covered by complete roots, tokens covered only by partial roots, tokens present only in packed substructure, and tokens with no grammar/forest coverage must be distinguishable.
- A serialized forest node may reference any token in the candidate's source token set. It need not be covered by a materialized AST alternative. Root coverage and forest coverage are validated separately.

### Independent outcomes

Recognition outcome and AST projection outcome are separate:

- Recognition is determined by chart/forest completion, exact root interval, token coverage and required evidence.
- AST projection is one of not-requested, complete, limited or unavailable.
- A complete root may remain recognized when an optional AST projection is limited. A consumer that requires the expanded AST must explicitly require projection=complete.
- A chart/forest limit may leave recognition partial or resource-limited while preserving roots already constructed.
- An AST materialization-work or public AST-projection limit must not erase a complete root or reclassify its source tokens as unconsumed.
- An aggregate limit flag may be retained for convenience, but exact parser/forest and projection limit names/values must remain separate.

The current candidate model requires a non-empty materialized ParseAlternative for outcome=recognized and derives ambiguity, completeness, production IDs and evidence-token IDs from those alternatives. The target contract must remove that accidental coupling. The same max_alternatives argument is also used to derive Earley per-state/per-node bounds, so parser storage and public AST projection limits are not independently configurable today. A complete root reference and its source coverage are the recognition evidence; the AST projection is a separate consumer view.

### Distinct limit units

Do not conflate:
- Earley chart steps/states;
- packed alternatives per chart state;
- packed alternatives per forest node;
- forest node count;
- root-reference count;
- AST derivation combinations examined;
- AST projections emitted per source interval.

In particular, do not translate max_alternatives_per_state or max_alternatives_per_node into max_parse_alternatives. Preserve the actual limit name and value. The current parser also derives the Earley per-state/per-node caps from the same max_alternatives argument used for the public AST cap (max(32, value) and max(64, value * 2)); those must become independently named configuration values. The public AST projection cap is applied only after root-level structural deduplication; it does not cap the packed root references.

### Required candidate-model regressions

- A complete root with no AST projection is still represented as a recognized grammar candidate with projection=not-requested or limited.
- A chart/forest limit and an AST projection limit produce different recognition/projection outcomes.
- Every packed forest node references only source candidate tokens, while root/evidence coverage is validated independently of projected AST coverage.
- A token present only in a partial root or packed substructure is not silently classified as either fully recognized or wholly unconsumed.
- A candidate with more than 64 packed alternatives preserves all root references while reporting the bounded AST projection result separately.


## 19.11 Chemistry vocabulary and formula/reaction composition — 2026-12-17

### Verified current implementation

- Legacy chemistry_profile.py has a case-sensitive element set and a recursive formula parser that supports nested groups, multipliers, isotopes, charges, phases and hydrate components. It returns aggregated element counts and hydrate source strings rather than a source-addressed formula tree.
- The legacy reaction parser obtains reaction-arrow glyphs from math_helper.reaction_arrows(), but splits reaction participants with whitespace around plus. Its source references are reaction-level and are copied to every participant.
- V1 notation_grammar.py maintains a second element-symbol set and a greedy case-sensitive complete-token segmentation. It creates subspan lattice edges with the original token ID and lexical_subspan/source-order attributes.
- V1's Earley reaction-arrow terminal set is hardcoded to a subset of the legacy shared candidate registry; the private precedence-parser branch in notation_grammar.py has a third set that also includes unregistered generic arrows such as <-> and =>.
- V1 Earley productions cover element/sequence candidates, formula concatenation, atom-count, isotope, script-charge, phase, coefficient, reaction-side composition and reaction arrows. They do not include nested ChemicalFormula groups or geometry-attached reaction-condition/catalyst production. Hydrate components and baseline ASCII charge forms are deferred because they are not required by the current M2-02 family matrix.
- V1 reaction-side composition currently reuses the generic additive terminal for plus separators.
- The packed forest projection retains token IDs but drops terminal-node attributes, including lexical_subspan, unless they survive in a materialized AST terminal node. This is insufficient for source-addressed element segmentation when AST projection is limited.

### Required domain model

Do not create a new chemistry helper/parser. V1 consumes a neutral, versioned, data-only registry containing the 118 element records and reaction-arrow candidate glyphs. The registry should expose exact symbol and atomic number (canonical name may be display metadata); do not add speculative valence, oxidation-state or bonding properties. The V1 parser must not import legacy chemistry_profile.py or math_helper.py to obtain parser behavior. Extract only shared data into a neutral registry used by both paths if the legacy path remains supported.

The formula representation required now is an ordered source-addressed tree: FormulaSequence, ElementUnit, FormulaGroup, isotope/charge attachments and ChemicalSpecies. Aggregated element counts are derived data. No bond, valence, molecular identity or reaction mechanism is inferred.

### Required composition algorithm

1. Preserve the whole source token and emit element-symbol subspan candidates only for complete case-sensitive registry segmentations. Retain identifier/prose alternatives and exact half-open subspan/source lineage. Compose adjacent formula units only across contiguous source intervals or explicitly qualified chemistry-formatting adjacency; never bridge ordinary prose whitespace.
2. Parse FormulaSequence in source order. Use a delimiter stack for nested parenthesis/bracket groups; reject empty/mismatched/unclosed groups.
3. Attach atom counts to element bases and group multipliers to closing groups only with SD-06 evidence or an explicitly qualified textual convention.
4. Keep isotope/charge attachment scope explicit. A plus sign may be a charge or a reaction participant separator; do not decide from whitespace.
5. Attach a leading stoichiometric coefficient and phase marker to the complete species.
6. Compose reaction sides from ordered complete species and a distinct participant-separator role. A configured reaction-arrow candidate plus complete species on both sides is required for a reaction.
7. Attach conditions/catalysts only when SD-07 geometry and ownership evidence establish their relationship to the arrow.
8. Compute atom/charge balance only as a separate validation result. Never auto-balance or rewrite source.

The data registry must be the only periodic-table and reaction-arrow vocabulary authority. A glyph registry hit is a candidate role, not a complete reaction interpretation.

### Required qualification

Add V1 tests for nested groups, atom/group/species coefficient distinctions, isotope/charge scope, all configured reaction arrows, compact and spaced participant separators, ordinary-word collisions, source subspan persistence through packed-forest serialization and geometry-attached conditions. Test both the raw forest and the public candidate. Add independently adjudicated source-PDF cases before claiming support.

No new helper, parser fork or chemistry semantic inference is authorized. The current legacy chemistry_profile.py remains separate until consumer inventory and a migration decision are complete.


### EQB-03 scope classification

**Required now:** one authoritative case-sensitive element-symbol vocabulary; nested formula groups and group multipliers required by CHEM-01; atom-count/isotope/superscript-charge attachment; species coefficients and phase markers; reaction-arrow vocabulary reconciliation; explicit reaction participant-separator role; source-addressed element subspans.

**Deferred:** hydrate-component grammar and baseline ASCII charge forms. They exist in the legacy chemistry_profile.py and its tests, but are not required by the current M2-02 CHEM-01/02 matrix. Trigger reconsideration only when an owner-approved legacy-parity requirement or an independently adjudicated V1 source example demonstrates the need. Preserve such input as unsupported/ambiguous; do not add placeholder grammar or model fields.


## 19.12 Quantity/unit and physics-style pattern gaps — 2026-12-17

### Verified implementation facts

- The legacy MathSymbolSpec unit registry and math_reconstruction._PHYSICS_UNITS each contain the same 21 unit symbols.
- V1 notation_candidates.py has a separate 44-symbol unit set, version 1.2, encoded in lexical rule IDs.
- The V1 set omits °C although QTY-01 includes 20 °C. The lexicalizer's unit-candidate branch accepts all-letter tokens only; °C and split degree/C observations are not composed as a unit candidate.
- V1 has Quantity := number UnitExpression and UnitExpression atom/product/quotient/power/juxtaposition productions. It has no measured-value uncertainty/tolerance production for 1.2 ± 0.1 m.
- V1 physics_style.composition wraps Relation and is retained if any child family is quantities_units, vector_calculus or calculus. This is broader than an explicit pattern catalog.
- The legacy PhysicsExpressionProfile uses weak observed-token hints; domain_classification remains unknown_scientific_expression.
- PHY-01 permits F=ma to be generic plus a physics-style pattern alternative, while the current test chooses generic-only. This is an acceptance ambiguity that needs an explicit pattern/negative-control rule. The existing positive test covers a quantity-bearing relation (`v = 12 m/s`) and the F=ma generic-only outcome; it does not cover °C, measured-value uncertainty, calculus-only false positives or the v² template.

### Required corrections

1. Define one neutral versioned unit registry with explicit legacy/V1 support profiles; preserve 21 legacy symbols and the 44 current V1 symbols.
2. Add exact °C compound-unit recognition to the V1 vocabulary and lexicalizer, including contiguous split-token observations. Increment the unit vocabulary version when implemented.
3. Add a measured-value/uncertainty composition that attaches the unit to the complete measured value while retaining generic plus-minus arithmetic.
4. Replace the broad physics-style relation/family gate with explicit configured syntax-pattern rules. A calculus family alone is not sufficient.
5. Keep generic algebra as an alternative and make all physics-style labels non-semantic.
6. Resolve the F=ma matrix/test acceptance ambiguity and define the v²=u²+2as pattern expectation before changing tests or code. Until that decision is recorded, preserve the generic-only F=ma test as current behavior, require generic algebra, and do not claim a physics-pattern acceptance result.

### Legacy metadata boundary

The legacy PhysicsExpressionProfile is not a physics model. unit_bearing is a unit-token-near-number hint, uncertainty is a glyph-presence hint, equation_group is merely relation presence, and vector/tensor flags are notation hints. These values do not establish a physical quantity, law, dimensional validity or correctness. They must not be promoted into V1 semantic classification.


## 19.13 Calculus composition and complete-root materialization — 2026-12-17

### Verified current behavior

- The Earley parser is called with stop_after_full_span=True. EarleyParseResult exposes root_node_id for the full-span root and root_node_ids for all Content roots, including partial spans.
- Forest nodes are ordered by start/end; root_node_ids therefore places shorter Content spans before the full-span root.
- materialize_sd05_earley_result() loops root_node_ids, not root_node_id. It applies the 64-alternative cap per token-ID span and sets one global public_alternative_limit flag when any span reaches the cap. It removes strict-subset token-ID alternatives only after the cap.
- The latest integral failure in CI run 50166184548 reports max_parse_alternatives=64 after 3,053 derivation combinations, with 588 truncation witnesses and no Earley chart limit. The first result alternative is a differential_term_candidate; the assertion does not print its exact root interval. The cap is per token-ID span but the limit flag is global: partial spans can set it, and generic full-span alternatives can consume the shared full-span cap before a later calculus-specific root.
- The calculus grammar has Content -> DifferentialTerm and Content -> CalculusExpression. The bounded integral production is a flat sequence of operator, lower marker/bound, upper marker/bound and DifferentialTerm. DifferentialTerm contains an Expression and DifferentialAtom; there are no explicit IntegralBounds, IntegralBody or DifferentialAttachment nodes.
- notation_earley.py contains exact duplicate derivative productions: derivative_ratio.identifier.v1/v2 and derivative_ratio.expanded.v1/v3 have identical sides, node kind, family, profile and attributes.
- The materializer enumerates child Cartesian products without intermediate structural deduplication. Its tree signature includes production_id but omits node attributes.

### Required corrections

1. Partition root_node_ids by exact source interval. Project all complete-span roots first; retain root_node_id as the complete-root anchor, not as a reason to discard other complete roots. Preserve partial roots separately and do not let their caps set the complete parse limit status.
2. Apply the public cap after complete/partial root selection, structural deduplication and candidate classification. Partial roots use separate status/limit accounting.
3. Replace global token-ID subset filtering with exact source-interval and root-role handling.
4. Model IntegralOperator, optional IntegralBounds, IntegralBody and DifferentialAttachment as distinct linked components.
5. Retain standalone DifferentialTerm recognition only when it covers the requested source region; inside a full integral it is a partial substructure.
6. Consolidate the two exact duplicate derivative-production pairs while retaining production IDs as provenance.
7. Deduplicate intermediate structural options before Cartesian expansion; structural identity includes exact intervals, token order, node kind, family/profile assignments, meaning-bearing attributes and children.
8. Preserve per-node convention profiles. Do not reduce a mixed-profile tree to only the first non-standard profile or cross-product unrelated convention choices.
9. Keep 20,000 materialization combinations and 64 public alternatives unchanged until the corrected algorithm is measured.

### Required qualification

- Full-span integral root survives forest, Content wrapper and public result.
- Partial differential-term roots do not set the complete parse's limit flag.
- Bound, body and differential components have exact source intervals and attachment evidence.
- Duplicate derivative productions do not multiply structural alternatives.
- Function/identifier and convention alternatives remain when genuinely distinct.
- A standalone differential term remains valid for its own full source span.
- Chemistry root and phase-marker failures are traced independently; do not assume the integral root-selection defect is their only cause.



### 19.13 Calculus root selection and integral composition — 2026-12-17

The current parser call uses stop_after_full_span=True. This does not remove partial Content roots already present in the Earley forest. EarleyParseResult.root_node_id identifies the complete root; root_node_ids includes partial roots and is ordered by start/end, so shorter spans precede the complete root.

materialize_sd05_earley_result() loops root_node_ids rather than projecting root_node_id first. It applies max_alternatives per token-ID span and sets one global limit flag when any span reaches 64. It removes strict-subset token-ID alternatives only after the cap. The latest integral failure begins with a differential_term_candidate; the current assertion output does not identify its exact root interval. The materializer processes partial and complete Content roots together, and the public cap can be reached by a partial span or by generic full-span roots before a calculus-specific full-span root. Partition roots by exact interval, process all complete roots first, preserve all complete roots, and give partial roots separate status and limit accounting.

The current bounded-integral production is flat: integral token, lower marker/bound, upper marker/bound and DifferentialTerm. DifferentialTerm contains Expression plus DifferentialAtom. The target IntegralApplication links separate IntegralOperator, optional IntegralBounds, IntegralBody and DifferentialAttachment components. A standalone DifferentialTerm is a complete candidate only when it covers the requested source interval; inside a full integral it is a partial substructure.

The current materializer also expands Cartesian products without intermediate structural deduplication. Its tree signature includes production_id but excludes attributes. Two exact duplicate derivative production pairs exist: derivative_ratio.identifier.v1/v2 and derivative_ratio.expanded.v1/v3. Merge only those proven-equivalent definitions and retain production IDs as provenance.

Required tests: complete-root selection before partial roots; partial-root cap cannot set complete-root limit; explicit integral components and source intervals; standalone differential term remains valid for its own span; exact duplicate derivative productions merge without losing provenance; function/identifier and convention alternatives remain where genuinely distinct. Keep the 20,000 materialization and 64 public projection limits unchanged.

## 19.14 Superseded script/geometry evidence snapshot — EQB-06 (2026-12-18)

**Status: historical wording only; superseded by EQB-07 §19.15.**

Historical snapshot only: the original EQB-06 wording treated M2 as consuming SD-06 and SD-07 Phase 1 evidence before a downstream Phase 2 structure pass. That one-way dependency is superseded by §19.15. The enduring rule is that a typographic/geometric observation alone is not a semantic notation role.

**Script-position prerequisite.** A script-dependent production names the required SD-06 evidence explicitly: source-resolvable script and base/base-group references; native TextPage superscript flag and span provenance when present; measured geometric position state; coordinate-frame/transform reference; baseline hypothesis and its source; measurement-uncertainty contract; attachment alternatives; and rule-profile version. These are independent claims. A native flag does not prove raised geometry; raised/lowered geometry does not prove attachment; attachment does not prove exponent/index/atom-count/charge/isotope role. If the production requires a geometric position or attachment that remains unresolved, it cannot be promoted to structurally recognized.

**Measurement rule.** No universal point, percentage, font-size-ratio or distance cutoff is authorized. A geometric position classification requires a defensible source/provider measurement-error bound applicable to the observations and coordinate frame. A finite corpus can expose counterexamples and qualify the mechanics; it cannot be used to invent a general threshold. Without the bound, preserve raw displacement and return unresolved position. M1-B's deferred 0.5 measurement remains unqualified and cannot be a production prerequisite.

**Geometry prerequisite.** M2 may consume SD-07 Phase 1 only: exact P2-resolvable nodes and neutral relations with raw measurements, frame/transform, precision/uncertainty, producer/method version, intervening/occluding observations and source-inventory accounting. LOS, proximity, font/style and a derived envelope are candidate-generation/context only, never acceptance proof. Incompatible frames or missing transforms make the affected relation unresolved/unavailable.

**Historical non-circularity note.** The old downstream Phase 2 rule is superseded. The current solver is a bounded joint agenda over immutable evidence and append-only candidates; it does not recursively invoke specialists or feed a finalized layout result back into the same pass. Every production declares required evidence types/states; missing evidence yields pattern-only, partial, ambiguous, insufficient-evidence or unavailable status with source atoms and alternatives retained.

**Adversarial tests.** Include native superscript footnotes/ordinals, superscripted units, geometric scripts with no native flag, mixed/rotated/vertical/bidirectional writing, multi-character and competing bases, missing/contradictory baseline or frame, unavailable uncertainty, table rules/underlines/minus signs, clipped/covered paths, blocked LOS, misleading visible LOS, and relations crossing region/column hypotheses while remaining inside hard owner boundaries. Assert exact source locators, all alternatives, rejected predicates, abstention reason and complete inventory accounting.

## 19.15 Joint syntax–geometry reconstruction architecture — EQB-07 (2026-12-18)

This section supersedes earlier Part 28 statements that make M2 a grammar-only recognizer and M3 a downstream geometry-only resolver, including the prior §1 delivery paragraph, §5 M2-06/M2-07 language, §14.3–§14.14, §18.3 and §19.14 geometry-consumption statements.

**Verified current implementation gap.** The existing resolver consumes an already-built grammar candidate set and geometry graph; fraction resolution currently requires a grammar candidate to exist, so geometry cannot seed the candidate. The current text-token lattice does not represent path/image components as first-class linear tokens. Fraction acceptance relies on fixed local overlap/gap constants. EquationPayload remains a string projection, not the joint source-addressed notation artifact. No V1 code or tests were changed by this design correction.

**Target parser/graph boundary.**
- Earley/SPPF remains the parser for ordered text-token streams and source-addressed text intervals. It is not a general two-dimensional graph parser.
- Geometry can propose candidate notation regions and ordered operand groups before a complete parse exists. The joint solver submits bounded parse requests for those groups and receives exact SPPF roots.
- The graph solver binds those roots to source-addressed geometric candidates through explicit role slots and constraints. Fraction candidates bind a separator plus numerator/denominator roots; script candidates bind base/script roots plus attachment evidence; matrix candidates bind cell roots plus row/column relations.
- Parse-root boundaries constrain geometry; geometry-seeded groups expose parse candidates that a flattened owner-line scan may miss. Image-only/unknown glyph groups remain geometry-backed partial candidates with unresolved lexical identity.
- Local normalized measurements and versioned geometric predicates may be used when independently qualified on positive, negative and ambiguous cases. No universal threshold, nearest-neighbor choice, proximity, LOS or single score alone establishes membership.

**Joint algorithm.**
1. Freeze the immutable source inventory; create stable owner-scoped text sequences and a page spatial index.
2. Generate neutral geometry primitives and structural candidates independently of grammar completion.
3. Generate ordinary owner/line parse requests and geometry-seeded ordered operand-group requests; deduplicate by source-member sequence and grammar/profile version.
4. Run bounded Earley/SPPF for each text interval and retain complete/partial roots.
5. Convert roots into grammar role slots and bind them to geometric component candidates.
6. Propagate hard source/page/owner/frame/grammar constraints and evaluate versioned geometric/syntactic predicates.
7. Resolve globally with deterministic propagation and bounded branching. Preserve nested/competing structures as packed alternatives.
8. Accept only when declared prerequisites hold and the selected interpretation is unique under the versioned policy; otherwise preserve ambiguity/partial state.
9. Stop at explicit parser-query, chart, forest, geometry-edge, agenda, branch, iteration, time or memory bounds with separate unprocessed-work accounting.

**Required two-way tests/ablations.**
- Geometry seeds a stacked-fraction candidate and operand parse intervals before a complete text parse exists.
- Grammar parse roots constrain which bars/operand groups can be accepted as a fraction.
- Geometry seeds a script/base candidate; grammar role constraints distinguish exponent/index/charge/isotope/footnote alternatives.
- Removing geometry prevents acceptance of a structure that requires spatial evidence while preserving text parses.
- Removing grammar leaves geometric candidates visible but prevents unsupported notation roles.
- Disabling geometry-seeded parse requests loses a demonstrably recoverable candidate.
- Minus sign, underline, table rule, blocked/misleading LOS, nested fraction, competing bases, multi-character scripts, owner boundaries and image-only/unknown-glyph controls remain explicit.

**M2/M3 boundary:** M2 builds the shared graph/forest interface and initial joint vertical slice. M3 expands structural families and hardens global resolution in the same algorithm. Neither stage consumes a finalized output from the other as a separate inference pass. M4/M5/M6 consume the joint artifact for owner composition/display/rendering.

**Canonical boundary:** one typed source-addressed notation interpretation artifact is referenced by the existing canonical Equation/notation element. Preserve grammar roots, geometric candidates, constraints, packed structures, source lineage, versions, independent status dimensions and resource-limit outcomes. Do not create a second canonical tree or claim the existing EquationPayload implements this contract.

## 19.16 M2-03 semantic-oracle status and closure plan — EQB-09 (2026-12-18)

> **Historical snapshot:** the owner-case descriptions in this section predate the authoritative owner decision record dated 2026-12-18. Use §19.17 and [the EQB-04 / EQB-09 Owner Decision Record](../../reviews/eqb-04-eqb-09-owner-decision-proposal-20261218.md) for current case dispositions. Earlier statements that all seven issues await owner clarification are superseded.

**Current evidence, verified at the branch's source/fixture blobs:**
- 44 cases = 22 original M0 controlled cases + 16 generated equation cases + 6 imported-LaTeX cases.
- The source-oracle builder emits no semantic parse: parse_status=not_produced, children=[], adjudication=pending_independent_review. The unit/integration tests cover source/token accounting and P1/P2 capture, not semantic parse correctness or end-to-end V1 owner composition.
- expected_results.json v1.2 has 22 draft outcomes (13 recognized, 4 non-notation, 2 recognized-with-profile, 2 ambiguous, 1 capture-smoke-only). These are proposals, not approved semantic parses.
- The 44-row F-01 CSV has no completed adjudication fields.
- The AI self-adjudication JSON has 44 AI recommendations and reports production_acceptance=not_granted. Its adjudicator is ChatGPT GPT-6; this is not independent human/domain approval.
- The M0 owner record reports 7 issue cases and 15 working cases. The 15 are owner-reported working, not case-level approved semantic truth.
- canonical_owner_path is null for all 44 cases; labels such as standalone/paragraph/list_item/table_cell are not owner proof.
- Historical status at the time of the original review: six imported-LaTeX pages lacked a generated PDF. Current status: CI builds the six-page PDF from the exact committed TeX source and uploads it; see §19.18. The PDF is not tracked. The separate two-page latex.pdf remains unrelated and is not a substitute.
- The source artifacts inspected at the current branch have the same blob hashes as those listed in the historical M2-03 record. That record's reviewed HEAD (4d56be5) is not the current branch HEAD, so retain it as historical evidence and do not claim a fresh review from its date.

**Seven owner issue dispositions (do not silently rewrite the original fixtures):**
1. mixed_math_table_layout — reproduce and capture the exact failed stage/assertion/output before assigning a root cause.
2. fraction_competing_bars — checked-in fixture is a single-bar 35/4 fraction; it does not represent the reported competing-bars adversary. Create a corrected version only after the owner confirms the intended geometry.
3. footnote_ambiguous — current expected_results says non-notation while the review packet says ambiguous; owner says the input is clear but output ambiguous. Resolve the intended expected disposition explicitly.
4. chemistry_formula — owner says input is wrong but cites the same textual reaction; obtain the exact corrected rendered fixture/source before treating it as a positive oracle.
5. matrix_ambiguous — correct the matrix enclosure and visually verify it.
6. vector_arrow_ambiguous — redraw a small arrow immediately above v; preserve a separate diagram-annotation negative control.
7. chemistry_charge_script — ensure the 4 in SO4 is visibly subscripted and charges remain correctly attached/superscripted.

**Required sequence:**
1. Freeze v1 source PDFs, suites, expected_results, source-oracle output, hashes and current test logs.
2. Resolve the seven owner findings. For fixture defects, create a v2 suite/PDF revision with new hashes and owner sign-off; preserve v1 unchanged. For semantic disputes, record accepted/ambiguous/unsupported with rationale rather than guessing.
3. Preserve the CI-generated six-page PDF and source hash; verify the six page-level P1/P2 locators and explicitly record that character-level correspondence is not inferred. Do not substitute the unrelated two-page latex.pdf.
4. Complete a qualified human review for all 44 cases using the rendered PDFs/crops and source evidence. Require second review for ambiguous/disputed cases. Keep AI recommendations in a separate non-authoritative field.
5. Fill every F-01 row with reviewer, date, reading, alternatives, evidence/rationale, limitations, confidence and disposition. No case is approved solely because it is owner-reported working or AI-adjudicated.
6. Rebuild the source oracle at current HEAD; verify PDF/source hashes, P1/P2 archive/index identity, exact token/glyph/path references and canonical_owner_path. Keep repeated/ambiguous/unavailable bindings unresolved.
7. Build the family × production × owner-context × evidence-profile matrix with matched positive, negative, ambiguous and malformed/incomplete cases. Split held-out data by source document/template, not adjacent pages from the same generated template.
8. Add end-to-end tests: PDF → P1/P2 → source mapping → lexical/grammar hypotheses → geometry-seeded parse requests → joint solver → canonical notation artifact → owner composition → serialize/reload. Keep parser, geometry, semantic-oracle and renderer outcomes separate.
9. Report precision/recall, false forced-resolution rate, ambiguity correctness, component membership, source/token coverage, owner-boundary leakage, unresolved rate, deterministic replay and each resource-limit outcome by production/context. Do not invent thresholds before the adjudicated corpus is representative.

**Closure gate:** M2-03 remains open until human adjudication and owner corrections are complete, current-head source correspondence and canonical owner paths are established for claimed contexts, matched/held-out coverage exists for each admitted production, and the joint end-to-end path passes. No new notation-family functionality or production-acceptance claim should be built on the current 44-case source inventory alone.

## 19.17 P0 status reconciliation — 2026-12-18

**Repository baseline:** branch `feat/dev_canonical_model_impl_p4`, HEAD `81815fbcc1a4a20c6d94a33eab4a24a1468b5ee7`.
**Focused parser evidence:** [M2 Parser Focused CI run #1811](https://github.com/balajit/learning_platform/actions/runs/50233339871), code/test commit `6e8a2a53754acf5485a21bac8f9cfa04e48c045f`, conclusion `success`; the job log reports **121 passed**. It ran the seven notation grammar, Earley, composition-contract, candidate-contract, reconstruction, scientific-symbol-registry and chemistry-profile test modules.

This green focused regression supersedes the historical 86/88-passed failure snapshots in §§19.3–19.9 for those seven modules only. The job did not run `tests/unit/test_notation_source_oracle.py`, `tests/integration/test_notation_pdf_generator_e2e.py`, a current-HEAD source-oracle rebuild, the six-page imported-LaTeX capture, or full Stage 4_M E2E. Do not widen the CI claim.

**Authoritative owner decisions:** [EQB-04 / EQB-09 Owner Decision Record](../../reviews/eqb-04-eqb-09-owner-decision-proposal-20261218.md), dated 2026-12-18, supersedes provisional seven-case language in earlier M2-03 records:
- Five checked-in v1 cases are invalid/not accepted for their declared purposes: `fraction_competing_bars`, `chemistry_formula`, `matrix_ambiguous`, `vector_arrow_ambiguous`, and `chemistry_charge_script`. Their rejection is not a recognizer pass or failure.
- `mixed_math_table_layout` remains open because the failing stage/assertion/output and reproducible command are not recorded.
- `footnote_ambiguous` remains open because the intended interpretation of the raised `1` is not precise enough to replace the expected outcome.
- The record authorizes no fixture or recognizer changes. Preserve v1; corrections require separately versioned v2 fixtures, new hashes and a correction manifest. The chemistry-formula visual correction remains underspecified by the cited reaction text alone.
- The intended chemistry notation for `chemistry_charge_script` is `Fe³⁺ + SO₄²⁻`; the 4 is a subscript. Chemistry cases remain under a chemistry-specific domain contract.

**Verified M2-03 artifacts and gaps at this branch:**
- The corpus remains 44 cases: 22 M0 controlled, 16 generated equation cases, and 6 imported-LaTeX cases.
- The source-oracle contract deliberately emits `parse_status: not_produced`, empty semantic children and `pending_independent_review`; it is source inventory/correspondence evidence, not semantic truth.
- `docs/chatgpt/reviews/f01-semantic-notation-adjudication-records.csv` still has 44 rows with all adjudication fields blank. The seven owner decisions are not 44-case human adjudication.
- The AI review JSON contains recommendations, not human/domain approval.
- The source oracle retains `canonical_owner_path: null` for all 44 cases; expected-context labels do not prove actual owner paths.
- `tests/fixtures/notation_recognition_oracle/equation_corpus.pdf` is not tracked, but CI now builds it deterministically from the exact committed `equation_corpus.tex` (fixed `SOURCE_DATE_EPOCH`), verifies six pages, generates the 22-case equation PDF suite and uploads the PDF as an artifact. Run #1822 recorded source TeX SHA-256 `4e4f0825d1b931f02afc13a7aa161995ff886ba2e61aed4d418335fd8a4086da` and imported PDF SHA-256 `1a177b82b65d9daba13a29065bde4a60b8234ff07e66428e9701323c452f7b47`. All six imported pages have P1/P2 page-scope locators; the ledger explicitly does not infer source-to-character correspondence. The separate two-page `docs/chatgpt/testdata/latex.pdf` remains unrelated and is not a substitute.
- The source-oracle/P1/P2 correspondence and all six imported-LaTeX pages therefore still require current-HEAD capture/replay and exact source-address verification.

**P0 execution sequence (no gate waiver):**
1. Reproduce and localize `mixed_math_table_layout`; record exact command, failing stage, assertion/output and relevant source/capture artifacts.
2. Record the owner's intended interpretation and expected disposition for `footnote_ambiguous`; retain ambiguity if evidence does not establish a single reading.
3. Freeze v1 inputs, PDFs, expected outcomes and hashes. Prepare v2 corrections only from recorded owner specifications. The visually actionable defects are competing fraction bars, matrix enclosure, vector-accent geometry and sulfate subscript/charge geometry. Keep `chemistry_formula` blocked pending an exact visual/source correction specification.
4. Preserve the reproducible CI-generated six-page PDF, source TeX SHA-256 and PDF SHA-256. CI has run P1/P2 capture and generated page-scope locators; remaining work is any required finer source-to-character correspondence, not PDF restoration.
5. Complete human adjudication for all 44 rendered cases; obtain independent second review for ambiguous/disputed cases. Populate the F-01 CSV only from actual human review evidence, never from AI recommendations.
6. Establish exact P1/P2 observation locators and canonical owner paths for every claimed case/context. Rebuild the source-oracle and correspondence ledger at current HEAD.
7. Build the family × production × owner-context × evidence-profile matrix with matched positive, negative, ambiguous and malformed/incomplete controls. Split held-out data by source document/template, not adjacent pages from the same generated template.
8. Run the joint PDF → P1/P2 → source binding → lexical/grammar → geometry-seeded parse → joint solver → canonical notation artifact → owner composition → serialize/reload qualification. Report each layer independently.

**Current disposition:** M2 parser architecture selected and the focused parser/grammar/chemistry/composition regression set is green. M2-03 remains OPEN; M2 is not corpus-qualified; Stage 4_M remains PARTIAL. A parser-focused CI pass is not semantic-oracle, source-correspondence, owner-context or joint end-to-end qualification.
## 19.18 Current-head P1/P2 execution results — runs #1822–1825 (2026-12-18)

[Run #1822](https://github.com/balajit/learning_platform/actions/runs/50236411196) used branch commit `4c5fd569b885f25b26966b34b6c71a2f5541a800`. The parser job passed (121 tests). The M2-03 source-corpus job built the six-page PDF, generated all 22 M0 PDFs and all 22 equation-suite PDFs, and uploaded the capture artifacts. Run #1823 preserved the raw 79-row evidence ledger and localized the four repeated references: all are in `chemistry_formula`, where three P2 text spans are selected by overlapping text selectors (for example, the same span matches both `2H` and `2`). These are distinct selector-to-observation claims, not duplicate P2 source identities. The global observation-ID uniqueness assertion was therefore too strict.

**Current M0 source-binding inventory (22 cases):** 15 `supported`, 6 `partial`, 1 `unresolved`. This is source evidence only, not semantic acceptance. The seven owner-reviewed cases now have these observed source-binding dispositions:
- `mixed_math_table_layout`: partial; 20 observed, 3 absent and 3 unsupported. The exact gaps are `overlap-box` (no matching rect component), `diagram-node` (circle unsupported), `diagram-connector` (polyline unsupported), `tiny-image` (image unsupported), `intentional-overflow` (no complete text span), and `partially-off-page` (no complete text span). This localizes P1/P2 binding gaps; it does not determine the intended semantic/layout disposition.
- `fraction_competing_bars`: P1/P2 source binding is supported, but the rendered v1 PDF visibly contains one bar, not competing bars. It remains an invalid v1 fixture for its declared test purpose.
- `footnote_ambiguous`: P1/P2 source binding is supported; the intended semantic interpretation remains unresolved.
- `chemistry_formula`: unresolved at source binding because `inline_text` has no exact binding rule. The rendered reaction alone still does not identify the owner-specified visual defect.
- `matrix_ambiguous`: P1/P2 source binding is supported; the owner has rejected the v1 enclosure, so source binding does not rehabilitate the fixture.
- `vector_arrow_ambiguous`: partial because the arrow is represented as an unsupported `polyline` source element.
- `chemistry_charge_script`: partial; the `iron-charge` glyph binding is absent and `sulfate-charge` glyph binding is ambiguous despite the visually rendered `Fe³⁺ + SO₄²⁻` form.

**Equation-suite source locator inventory (22 cases):** 12 cases are `supported`, 10 are `partial`. The 16 generated-equation cases include 12 supported and 4 partial; all six imported-LaTeX pages are page-scope partial by design. Each imported page retains its exact TeX source range and source SHA-256, and each has a current P1/P2 archive/index identity. No source-to-character mapping is claimed for the imported pages.

Run [#1824](https://github.com/balajit/learning_platform/actions/runs/50239433929) then passed both jobs: parser-focused 121 passed; M2-03 source-corpus 12 passed (one FastMCP import fallback warning). The test now qualifies the 17 non-invalidated M0 cases against the existing expected-source-evidence and archive/index identity baselines, preserves all 22 source-evidence records, and excludes the five owner-invalidated v1 cases from strict qualification. The uploaded [qualification summary and source artifacts](https://github.com/balajit/learning_platform/actions/runs/50239433929/artifacts/17201895673) report status=partial, 17 qualified cases, 5 excluded v1 cases, 79 evidence rows, 75 unique observation IDs, and 52/52 exact matches for the qualified subset.

| Owner-invalidated v1 case | Expected v1 observations | Actual evidence rows | Actual unique observations | Strict status |
|---|---:|---:|---:|---|
| fraction_competing_bars | 5 | 3 | 3 | Excluded; v1 has one bar |
| chemistry_formula | 1 | 11 | 7 | Excluded; three text spans satisfy overlapping selectors |
| matrix_ambiguous | 2 | 4 | 4 | Excluded; owner rejected enclosure |
| vector_arrow_ambiguous | 5 | 5 | 5 | Excluded; owner rejected vector-arrow geometry |
| chemistry_charge_script | 4 | 4 | 4 | Excluded; owner rejected script attachment/source geometry |

The repeated chemistry_formula IDs are selector sharing over the same P2 text spans, not duplicate source objects. The test now requires unique (case_id, oracle_selector, observation_id) rows and confines repeated observation IDs to the owner-invalidated v1 set. The five cases remain diagnostic-only until corrected v2 source evidence is independently qualified.

Run [#1825](https://github.com/balajit/learning_platform/actions/runs/50240340562) also passed: parser-focused 121 passed; M2-03 source-corpus 12 passed. The workflow generated the three v2 candidate PDFs successfully and uploaded them with the source ledgers in [artifact 17202051370](https://github.com/balajit/learning_platform/actions/runs/50240340562/artifacts/17202051370). This is visual generation only; the v2 candidates were not included in P1/P2 source binding or semantic qualification.

**Canonical ownership and semantic truth remain open:** all 44 source-oracle records still carry `pending_independent_review`; canonical owner paths are not available from the P1 baseline mapper. The source-corpus run does not close human adjudication, owner-path qualification, matched/held-out coverage or the joint M2/M3 path.

**Source-accounting resolution:** the repeated IDs are multiple selectors matching the same P2 text spans in the owner-invalidated `chemistry_formula` v1 fixture. The 17 remaining cases (15 owner-reported working cases plus the two owner-open cases) match the existing expected-source-evidence and archive/index identity baselines exactly: **52 evidence rows / 52 unique observation IDs**. The five owner-invalidated v1 cases are now excluded from strict qualification but remain in the diagnostic ledger with their actual-vs-expected counts. The test preserves uniqueness at the evidence-row key `(case_id, oracle_selector, observation_id)` and requires duplicate observation IDs to be confined to those five excluded cases. This is a scope correction based on the owner decision record, not a weakened source-identity invariant.


## 19.19 Provisional held-out partition matrix

A source-group-atomic partition candidate is now recorded in [the M2-03 held-out matrix note](../../reviews/m2-03-held-out-matrix-candidate-20261218.md) and [its 44-row CSV](../../reviews/m2-03-held-out-matrix-candidate-20261218.csv). It groups 22 M0 controlled cases as development candidates, 16 generated equation cases as validation candidates, and all six imported pages from the same TeX document as one held-out candidate group. This is only a provisional split: family, production, owner-context and matched-control assignments remain pending human adjudication, and one held-out source document is not enough to claim broad generalization.

## 19.20 V2 owner-correction candidates

A separate visual-only candidate suite is recorded at [controlled_suite_v2_candidate.json](../../testdata/m2-03-v2-candidate/controlled_suite_v2_candidate.json), with its scope and limits in [the README](../../testdata/m2-03-v2-candidate/README.md). It proposes source/geometry corrections for three owner-invalidated v1 cases: add a second bar for fraction_competing_bars; represent the small vector accent as three distinct line primitives for vector_arrow_ambiguous; and split the 3+ and 2- charge groups into individual source-addressable glyphs for chemistry_charge_script. Run #1825 generated all three PDFs successfully; see [the source-correlation artifact](https://github.com/balajit/learning_platform/actions/runs/50240340562/artifacts/17202051370). These PDFs are for visual review only. No expected semantic outcomes, source-evidence gold, P1/P2 v2 binding, or production fixture changes are authorized by this candidate suite. chemistry_formula and matrix_ambiguous remain blocked on exact visual correction specifications.

## 19.21 Current-head M2 contract reconciliation — 2026-12-18

This addendum records implementation present in the branch after the M2 contract commits below. It supersedes the implementation-gap statements in §§19.11–19.13 where the current source now contains the described behavior. **Qualification remains pending** until the focused tests listed here are run at the current branch head.

### Verified implementation present

- The neutral data-only `scientific_symbol_registry.py` is now the shared source for 118 case-sensitive element symbols, reaction-arrow candidates, the 21-symbol legacy unit profile and the 45-symbol V1 unit profile. The V1 profile includes `°C`; legacy behavior does not. Legacy chemistry/math modules and V1 grammar/lexicalization import the shared registry.
- V1 compound `°C` lexicalization, measured-value uncertainty composition, explicit optional physics-pattern alternatives, and chemistry-context reaction-arrow roles are present. The generic arithmetic/relation alternatives remain available where independently licensed. Physics-pattern outputs remain syntax candidates, not physical-law or dimensional claims.
- The existing M2 candidate set retains complete/partial/forest-only/unconsumed token accounting. Packed forest nodes are now represented by immutable typed models; terminal text, lexical subspan, source order, exact boundaries and derivation attributes survive candidate JSON reload.
- Lexical subspan materialization now selects only the P2 character observations whose exact nested character indices fall inside the requested half-open subspan. It no longer attaches every character observation from the whole provider span to each subspan.
- The P3 notation stage is exported through the V1 specialists package and its result is a versioned immutable model. It validates archive/index binding, one claim per terminal candidate, exact tokenized/unconsumed source accounting, page/facet scope uniqueness and a digest over the retained page/facet coverage. The result supports JSON serialization/reload through the existing specialist runner boundary.

### Implementation commits

- `0494d02c3bfb91f754b492a6364aa5f1733ead12` — serializable P3 notation-stage output and page/facet accounting.
- `6d1a904b65f6102dd2467da2680b0b4546b3793d` — exact P2 character selection for lexical subspans.
- `990c9524e74193c7fac8225af0a35097b459b5b5`, with follow-ups `2af819bfdceb17624a8a6ff9d7180bf1cf475f95`, `e6b6a988cf9dad5b9e77c504ee9ca7aeadaa5b6e`, `4bec8f322fb4643796e1cc11e15fd51a216651a6`, `abe874af3b0dbef050a629ad0587ea41656d768d`, `44c1243e626f8718b963152fe43ae63ce8565816`, and `121f43733a7ee4ddd8fe9700d2de0c7cdff1c320` — immutable packed-forest contracts, required exact node intervals, lexical-subspan width validation, and round-trip/source-boundary regressions.

### Focused qualification required

```bash
uv run pytest -q tests/unit/test_scientific_symbol_registry.py
uv run pytest -q tests/unit/pipeline/v1/specialists/test_notation_grammar.py
uv run pytest -q tests/unit/pipeline/v1/specialists/test_notation_candidate_contract.py
uv run pytest -q tests/unit/pipeline/v1/specialists/test_notation_reconstruction.py
uv run pytest -q tests/unit/pipeline/v1/specialists/test_notation_claims.py
```

The tests are authored but are not reported green in this addendum. The optional F=ma and v² pattern behavior remains a bounded syntax-candidate contract; it does not authorize semantic physics acceptance. M2-03 human semantic adjudication and the joint M2/M3 vertical slice remain separate open gates.
### Additional current-source verification

- Chemistry nested-group and group-multiplier productions are present, alongside formula composition, isotope/charge/phase handling and context-qualified reaction-arrow roles. The corresponding grammar tests include `test_nested_chemistry_formula_groups_and_group_multiplier_are_compositional` and the reaction composition/arrow regressions.
- Calculus grammar now has explicit IntegralOperator, IntegralBounds, IntegralBody and DifferentialAttachment productions. Complete roots are projected before partial roots; structural alternatives are deduplicated before parent Cartesian expansion; partial-root projection limits are tracked separately; duplicate derivative production IDs are retained as provenance aliases on the consolidated production.
- These are source-level implementation facts. Run the notation grammar/Earley tests before treating the corresponding qualification as closed.

## 19.22 CI qualification record — 2026-12-18

Branch: `feat/dev_canonical_model_impl_p4`  
Commit tested: `8f2f6a3cd60aaf7b52993367b5f9ffbcbba2d130`  
Workflow: `M2 Parser Focused CI`, run `50363901838`  
Run URL: https://github.com/balajit/learning_platform/actions/runs/50363901838  
Overall conclusion: **failure**. Neither the M2 parser gate nor the M2-03 source-corpus gate is qualified at this commit.

### Job 1 — M2 generalized parser focused tests

- Result: **failed** — 1 failed, 122 passed.
- Failing test: `tests/unit/pipeline/v1/specialists/test_notation_candidate_contract.py::test_candidate_set_round_trip_preserves_immutable_source_addressed_forest`.
- Failure: the round-trip assertion expects derivation attributes `profile_id=standard` and `node_kind=expression`, but the fixture supplies only `family=algebra`. This is a test-fixture/contract mismatch in the newly added regression. It does not demonstrate a parser grammar failure, but the contract gate remains red until corrected.
- The job also reports the existing FastMCP/MCP SDK import compatibility warning; this is not the failure cause.

### Job 2 — M2-03 source corpus and P1/P2 correspondence

- Result: **failed** — 2 failed, 19 passed.
- `test_generated_adversarial_suite_qualifies_through_normal_v1_capture_and_mapping`: `NameError: all_source_outputs_accounted is not defined`.
- `test_latex_equation_corpus_exports_p1_p2_source_locator_inventory`: `NameError: bound_elements is not defined`.
- Source inspection confirms stale/mismatched local variable names in the integration test: one path computes `element_bindings` but later references `bound_elements`; another references render-accounting values that are not defined in that test's scope. Correct the test's accounting from the actual binding results, not by introducing placeholder booleans or weakening assertions.
- The workflow successfully generated the deterministic six-page equation corpus and the three PDF suites; artifact upload also succeeded. Those setup successes do not qualify the failed source-correspondence tests.

### Capture qualification scope

The repository currently has one workflow file, `.github/workflows/ci.yml`, named `M2 Parser Focused CI`. It runs the parser suite and M2-03 source-corpus/P1-P2 integration tests. It does **not** run the full dedicated capture qualification set (including the pinned PyMuPDF behavior and representative-PDF qualification commands). Therefore there is no CI result at this head that closes the standalone Capture qualification gate. The M2-03 integration failures also prevent treating its partial P1/P2 coverage as qualified.

### Gate disposition

| Gate | CI evidence at `8f2f6a3` | Disposition |
|---|---|---|
| Capture qualification | No dedicated capture qualification job; M2-03 P1/P2 integration job failed | **Open** |
| M2 parser contracts | 122 passed, 1 failed | **Open** |
| M2-03 source corpus / P1-P2 correspondence | 19 passed, 2 failed | **Open** |
| Performance/resource qualification | Capture gate not passed | **Blocked** |
| Joint M2/M3 vertical slice | M2 gate not passed | **Blocked** |

Do not start or accept performance/resource budgets until capture qualification passes. Do not advance the joint M2/M3 vertical slice until the M2 parser and source-corpus gates pass.



## 19.23 Follow-up CI and stale corpus assertion correction — 2026-12-18

Branch: `feat/dev_canonical_model_impl_p4`  
Qualification commit: `4859bf4f17ec466670b0285e8bface3916f4fbb2`  
Workflow: `M2 Parser Focused CI`, run `50385847940`  
Run URL: https://github.com/balajit/learning_platform/actions/runs/50385847940

### Results at the qualification commit

- **M2 generalized parser focused tests: passed.** The prior forest round-trip fixture failure is resolved.
- **P1 capture qualification: passed.** The dedicated pinned PyMuPDF runtime job passed both the capture/geometry/layout-list/table/M1-A source-facet contract suite and the representative 18-page PDF qualification.
- **M2-03 source corpus and P1/P2 correspondence: failed.** The earlier two NameError defects are resolved; the job now reports 20 passed and one failed. The remaining failure is a stale test expectation: the test searches the generated equation suite for `mixed_math_table_layout`, but that case is not in the current suite. The actual ledger includes `scripts_accents_and_primes`, whose `x_sub` element is explicitly absent because no complete P2 text span equals that generator source string; substring matching is deliberately not accepted.

### Corrective test commit

- `da7fafb9185a3b5e00f8d502e9c409fa4c1036b6` — replace the obsolete mixed-layout expectation with an exact assertion for the current `scripts_accents_and_primes/x_sub` source-binding disposition. The assertion preserves the expected single absence and its reason rather than weakening source-accounting checks.
- Follow-up CI run `50386872309` was queued for this commit at the time of this record: https://github.com/balajit/learning_platform/actions/runs/50386872309

### Gate disposition

| Gate | Result | Disposition |
|---|---|---|
| P1 capture qualification | Passed on `4859bf4` | **Cleared** |
| M2 parser contracts | Passed on `4859bf4` | **Cleared** |
| M2-03 source corpus / P1-P2 correspondence | One stale case-id assertion fixed in `da7fafb`; rerun queued | **Awaiting rerun** |
| Performance/resource qualification | Capture gate passed; benchmark qualification still outstanding | **Eligible to begin, not yet established** |
| Joint M2/M3 vertical slice | M2-03 source-corpus gate still awaiting rerun | **Blocked pending green source-corpus CI** |

Do not treat the source-corpus gate as green until run `50386872309` passes. Capture CI success qualifies the capture contract only; it does not establish performance/resource budgets.
