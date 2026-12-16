# 28 — Pipeline V1 P4 Stage 4_M.2: Bounded Notation Recognition Plan

**Status:** M2-01 implementation inventory complete; M2-02 full notation-family/evidence/oracle blueprint complete; M2-03 independent oracle authoring not started  
**Decision date:** 2026-12-16  
**Repository baseline:** `feat/dev_canonical_model_impl_p4`  
**Scope:** Bounded, source-backed recognition of mathematical and scientific notation inside already established page and canonical-owner scopes  
**Governing design:** [Part 24 — Stage 4_M design](24-pipeline-v1-p4-stage-4m-mathematical-scientific-notation-design.md)  
**Predecessors:** [Part 25 — M.0 contract decisions](25-pipeline-v1-p4-stage-4m-m0-contract-decisions.md), [Part 26 — M.0 qualification progress](26-pipeline-v1-p4-stage-4m-m0-qualification-progress.md), [Part 27 — M.1 source-neutral evidence qualification](27-pipeline-v1-p4-stage-4m-m1-source-neutral-evidence-qualification-progress.md)  
**Primary solution contracts:** SD-05 notation recognition, consuming SD-06 neutral script evidence and SD-07 Phase 1/Phase 2 relationship evidence

---

## 1. Executive decision

Stage 4_M is the complete mathematical/scientific notation handling capability for Pipeline V1 P4. It is governed by Part 24 and the coordinated solution contracts SD-05 through SD-09. It must not be reduced to a token scanner or to a small arithmetic-only feature set.

**M.2 owns bounded compositional notation recognition:** converting existing P1/P2-backed observations and M.1-qualified neutral evidence into deterministic, source-addressed notation regions, lexical alternatives, grammar productions, parse alternatives and explicit recognition outcomes. “Bounded” means explicit source/evidence boundaries, grammar/profile versions, ambiguity preservation, deterministic resource limits and complete accounting. It does not mean arbitrarily omitting the notation families already required by the governing design.

The Stage 4_M delivery sequence then completes candidate-bound geometric structures and global resolution (M.3 / SD-06 and SD-07 Phase 2), inline prose/notation interleaving in paragraph and list owners (M.4 / SD-08), table-cell composition (M.5 / SD-08 plus the accepted Stage 4_T cell-owner contract), and display-equation layout, rendering and corpus certification (M.6 / SD-09). These are distinct work packages with dependency boundaries, not capabilities removed from Stage 4_M.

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

**Deliverable:** complete versioned family/construct × grammar × evidence × owner-context × oracle-requirement matrix, explicit convention-profile requirements, vocabulary governance and M2-to-M3 responsibility contract (see §§14.8–14.14).

**Exit:** every family and construct in Part 24/SD-05 is mapped to grammar responsibilities, required evidence, downstream structural dependencies, owner-context coverage, expected outcomes and independent oracle requirements. No production can be reported as recognized unless its production and evidence prerequisites are named. **M2-02 is complete as a blueprint; M2-03 remains a separate gate.**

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
- Keep geometry-based relationship resolution separate from grammar parsing; do not make the parser infer missing source components.
- Record the chosen implementation and why rejected alternatives are not used. If the deterministic baseline remains best for the bounded scope, retain it and state the unsupported cases.

**Deliverable:** parser-strategy comparison report, decision record, dependency/license review if a new dependency is proposed.

**Exit:** a reproducible comparison exists and the production parser strategy is explicitly selected or explicitly deferred with a safe bounded baseline.

### M2-07 — Expand structural recognition and global constraint resolution

- Reuse M1-qualified page spatial maps and neutral relationship candidates; do not treat proximity, line-of-sight, paint order, font size or a single measurement as proof.
- Implement only the admitted structural productions: e.g. complete fractions, supported radicals, explicit delimiters/grouping, arithmetic operator/operand relationships and any admitted matrix/array or domain-specific form.
- Preserve candidate graph edges separately from accepted/rejected/ambiguous decisions.
- Resolve competing structures globally within the validated page and canonical owner. Enforce component exclusivity, grammar compatibility, source order/writing direction, delimiter nesting, explicit enclosure and complete required component membership.
- Preserve incompatible supported alternatives as a bounded forest/packed representation or equivalent typed alternatives; do not force one tree.
- Keep SD-06 neutral script candidates distinct from accepted semantic script attachments. The deferred M1-B `0.5` measurement cannot be used as an acceptance threshold.
- Do not cross page identity or hard canonical owner boundaries. Region/column hypotheses remain spatial context, not mathematical owners.
- Record rule ID/version, required and observed components, evidence references, rejected alternatives and reason for every material decision.

**Deliverable:** deterministic source-addressed structural hypotheses and resolver decisions, including ambiguity/abstention.

**Exit:** positive structures satisfy all declared preconditions; every negative/ambiguous control remains rejected or unresolved as expected; no accepted structure depends on an unqualified geometric heuristic.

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
| **G1a — Scope/evidence blueprint freeze** | M2-02 | Complete family/construct, evidence, convention, owner-context and M2-to-M3 matrix in §§14.8–14.14. |
| **G1b — Independent oracle freeze** | M2-03 | Owner-approved adjudication ledger and independent positive/negative/ambiguous/malformed/adversarial oracle derived from the frozen matrix. |
| **G2 — Lexical contract** | M2-04 | Exact source ranges, lexical alternatives, provenance and replay. |
| **G3 — Grammar/parser** | M2-05, M2-06 | Explicit conventions and evidence-driven parser decision. |
| **G4 — Structural recognition** | M2-07 | Candidate/decision separation, global constraints, ambiguity and abstention. |
| **G5 — Integrity/operations** | M2-08, M2-09 | P3 evidence, exactly-one accounting, deterministic replay and resource limits. |
| **G6 — Context and end-to-end** | M2-10, M2-11, M2-12 | Four-owner recognition, generated/real-PDF qualification and V1 integration. |
| **G7 — Closure** | M2-13 | Exact evidence, scope, limitations and hand-off recorded. |

Do not start G3 by selecting a parser before G1 freezes the supported productions and oracle. Do not promote G4 geometry candidates before G2/G3 evidence and grammar requirements are clear. Do not declare G6 passed from unit tests alone.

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

**M2-01 and M2-02 are complete** in §§13–15 below. Proceed to **M2-03 — independent recognition oracles and adversarial controls** for the frozen text-line arithmetic scope. Do not begin parser expansion or structural recognition until each admitted production has matched positive, negative, ambiguous and incomplete controls.

---

**Disposition:** M.2 activity plan documented. No M.2 production implementation, parser selection, recognition accuracy or new CI result is claimed by this document.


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
4. **SD-07** — page-wide neutral spatial/relationship evidence and candidate-bound structural reconstruction with global constraint resolution.
5. **SD-08** — exact inline mathematical/prose interleaving within existing logical owners.
6. **SD-09** — display-equation placement, line grouping, alignment, labels, continuation and derivation relationships.

The full notation-family coverage in Part 24 §9.3 and SD-05 is retained. It includes arithmetic/algebra and relations; identifiers, Greek symbols and named functions; fractions, nested fractions, radicals and delimiter scope; scripts, accents, primes and multi-character bases; derivatives, integrals, limits, sums/products and multi-line operators; vectors and vector calculus; matrices, determinants, arrays and systems; quantities/units, powers and uncertainty; physics-style patterns; chemical formulae/reactions including counts, charges, isotopes, phases, coefficients, arrows and conditions; sets/logic and configured engineering/statistics notation; and explicit unsupported, malformed, image-only and unknown-glyph cases. The exact production/evidence contract for each family is taken from SD-05 and its dependencies, not invented by this plan.

The four canonical owner contexts remain required across Stage 4_M: standalone/equation, paragraph, list item and table cell. The same grammar and notation representation apply in each context; owner adapters preserve existing canonical boundaries. SD-08/SD-09 behavior is not optional merely because it is delivered in later work packages.

### 14.3 What “bounded” means

Boundedness is an engineering and evidence-integrity property, not a reduction of the product's notation remit. It requires:

- one versioned compositional grammar with explicit lexical vocabularies, aliases, identifier/unit conventions, notation-family productions and precedence/associativity profiles;
- source-backed candidate regions and exact P1/P2 observation, source-range, page and full-owner provenance;
- SD-06 neutral script facts consumed without assuming unqualified measurement or assigning semantic roles from position alone;
- SD-07 neutral geometry/relationship evidence followed by candidate-bound structures and deterministic global constraint resolution; no proximity-only acceptance or independent nearest-neighbor decisions;
- bounded generalized parsing that retains competing valid parses/packed shared substructure rather than forcing one parse;
- explicit ambiguity, partial, unsupported, insufficient-evidence and resource-limit outcomes;
- complete source-atom and terminal-unit accounting, including every unprocessed unit after a resource limit;
- deterministic replay for the same source archive and versioned profiles;
- no semantic correctness, mathematical evaluation, dimensional validation, chemical balancing or physical interpretation claims.

The deferred M1-B `0.5` measurement remains unqualified. It cannot be used as a shortcut for script attachment. This does not remove scripts from the Stage 4_M target; it means the relevant SD-06/SD-07 rule must use qualified evidence or preserve the relationship as unresolved until its prerequisite is satisfied.

### 14.4 Work-package ownership across Stage 4_M

| Stage 4_M work package | Governing contract | Required capability | Boundary |
|---|---|---|---|
| M.2 — notation recognition | SD-05, consuming SD-06 neutral facts and SD-07 Phase 1 neutral evidence | Compositional lexical/syntactic recognition for the complete configured notation-family remit; versioned conventions; bounded parse alternatives; typed recognition outcomes and exact provenance | Does not perform SD-07 Phase 2 geometric structure adjudication, owner-sequence replacement or display grouping. |
| M.3 — candidate-bound expression geometry | SD-06 and SD-07 Phase 2 | Scripts, fractions, radicals, delimiters, arrays/matrices, large-operator limits, vector accents and other supported compound structures; global consistency resolution over the page-wide candidate graph | Accept only complete, source-supported component membership; retain competing structures and abstain. |
| M.4 — paragraph/list composition | SD-08 | Inline math/prose/graphic interleaving, exact source interval replacement, punctuation/whitespace ownership, wrapped expressions and worked-example order | Reuse paragraph and list-item owners; no new sentence tree or owner invention. |
| M.5 — table-cell composition | SD-08 plus accepted Stage 4_T cell-owner contract | Same notation and interleaving model inside cells, including mixed prose, quantities, multi-line expressions and chemical species | No cross-cell/row/table leakage; this does not certify all table topology. |
| M.6 — display layout, rendering and certification | SD-09 plus Part 24 rendering/corpus contract | Inline/display distinction, display-region grouping, line continuation vs derivation vs independent equations, alignment, labels, rendering/source fallback and full corpus qualification | Display placement does not upgrade recognition; rendering does not upgrade recognition or reconstruction. |

This is a dependency-aware delivery sequence, not a set of exclusions from the overall Stage 4_M scope. Each work package must be implemented and qualified before the corresponding Stage 4_M capability is reported complete.

### 14.5 M2-02 deliverable — complete recognition/evidence matrix

M2-02 is not complete until the recognition matrix maps **every** notation family and construct in Part 24 §9.3 / SD-05 to:

- the grammar production(s) and version;
- lexical alternatives and identifier/unit/symbol conventions;
- required P1/P2 observations and neutral SD-06/SD-07 evidence;
- structural dependencies on SD-07 Phase 2, where applicable;
- precedence/associativity and writing-direction conventions;
- parse alternatives and ambiguity behavior;
- positive, negative, ambiguous, malformed/incomplete and adversarial oracle cases;
- expected recognition outcome and exact source/owner accounting;
- the responsible M2–M6 work package and its acceptance gate.

The matrix must include compositional examples combining multiple notation families; it must not treat each family as an isolated classifier. It must cover all four owner contexts and the Part 24 geometry/layout adversarial dimensions. Where a prerequisite evidence capability is not yet qualified, record the dependency and required abstention behavior; do not silently delete that family from the product scope.

M2-03's independent oracle work must therefore be planned against this complete matrix. It must not be limited to the previous flat arithmetic productions. The M.0 generated PDFs and expected-results manifest remain useful starting material, but M.0 qualification was capture/evidence qualification, not recognition accuracy. Add independent recognition truth for all admitted productions and the corresponding false-positive/ambiguous/incomplete controls before claiming family qualification.

### 14.6 Parser and resolver decisions

The parser remains unselected. Follow SD-05 and Part 24: prototype a bounded generalized parsing approach (including Earley-style/GLR-style candidates or another justified alternative) and compare compositional coverage, ambiguity preservation, packed-forest behavior, deterministic replay, resource bounds and implementation complexity. A Pratt parser may be useful within settled productions but is not sufficient as the sole parser if lexical and syntactic alternatives must be retained.

The global structural resolver follows SD-07/Part 24: deterministic, evidence/constraint-driven resolution over the complete candidate graph, with source-component exclusivity, source order/writing direction, grammar compatibility, nesting/containment, owner boundaries and complete structural preconditions. Do not introduce a learned edge-scoring model as a shortcut; any later learned approach must beat a qualified deterministic baseline on independent held-out cases while preserving evidence and alternatives.

### 14.7 M2-02 decision status

**Historical decision — superseded by §14.15.** At the time of the scope correction, M2-02 was reopened because the arithmetic-only matrix had been withdrawn. The completed full family/evidence/oracle blueprint in §§14.8–14.14 now closes M2-02. M2-03 remains the next independent-oracle activity.

### 14.8 Complete notation-family and construct matrix

This is the M2-02 scope baseline. It translates the complete family inventory in Part 24 §9.3 and SD-05 §§3–4, 8–11 into recognition responsibilities and explicit evidence dependencies. Rows are composable grammar contributions to one grammar, not independent recognizers or execution tiers.

Status vocabulary:
- **M2 grammar responsibility:** tokenize, retain lexical alternatives, recognize configured syntax/production candidates, preserve source intervals and competing parses.
- **M3 structural dependency:** grammar may identify a structural candidate, but acceptance of the corresponding two-dimensional relationship requires SD-07 Phase 2 component membership and global resolution.
- **Evidence-gated:** the family remains in scope, but a source-dependent role cannot be accepted until its named evidence prerequisite is qualified. Until then emit the strongest justified pattern/partial/ambiguous/insufficient-evidence outcome.
- **Configured extension:** a versioned production is admitted only after its vocabulary, conventions, evidence contract and independent oracle are added. This is not a claim of arbitrary-notation support.

| ID / family | M2 lexical and grammar productions | Evidence and M3 dependency | Required restraint | Oracle examples and controls |
|---|---|---|---|---|
| LEX-01 Numeric atoms | Integer, decimal, signed/scientific-notation lexical candidates; decimal separator and exponent-marker conventions; sign may remain a separate operator. | RAWDICT character identity/order/ranges and exact capture configuration; script exponent attachment is separate. | Do not normalize spelling, infer a missing decimal point or fold unary sign into a number outside the configured convention. | 12, 0.25, 3.2×10⁻⁴; controls: 1,000 locale ambiguity, 1. sentence punctuation, incomplete 1e, similar glyphs. |
| LEX-02 Identifiers and named symbols | Whole identifier runs; configured Latin/Greek identities and aliases; multi-character identifiers; split alternatives only under declared conventions. | Character Unicode/glyph identity, span/source order; typography is context only. | Never split xy merely because multiplication is plausible. Italic, Greek, digits or capitalization alone do not prove mathematical use. | x, θ, v₀; controls: prose in/As, italic prose, xy as identifier versus product. |
| LEX-03 Operators and relations | Unary/binary/n-ary operators; + − - × * · ÷ /; equality, approximation, inequality, equivalence, implication and configured relation chains. | Exact glyph identity/order; graphical operators require neutral SD-07 Phase 1 facts and M3 membership. | Distinguish hyphen, dash, minus, fraction stroke and table rule. Unknown glyphs remain ambiguous. | a+b, x≤y, a=b=c; controls: prose hyphen, underline, table rule, diagram arrow. |
| LEX-04 Delimiters and grouping | Parentheses, brackets, braces, bars, absolute-value/norm candidates, separators, punctuation and ellipsis; nested grouping productions. | Text glyphs may be lexical; paired/enclosing relationships may require M3 containment evidence. | Do not pair unmatched delimiters by guess or absorb sentence punctuation automatically. | (a+b), [x,y], absolute-value bars around x; controls: prose punctuation, unmatched delimiters, vertical-bar ambiguity, table border. |
| ALG-01 Arithmetic and algebra | Primary, unary/binary/n-ary expressions; explicit multiplication/division; constrained implicit multiplication; addition/subtraction; powers; groups; relations/chains. | Source tokens and declared precedence profile; non-linear script/graphical structure requires M3. | No solving, simplification, equivalence or correctness validation. Preserve juxtaposition and precedence alternatives. | v²=u²+2as, a/b/c, a/bc, -x², xy, 3 sin x; prose lookalikes and incomplete operands. |
| FUN-01 Functions and trigonometry | Named function/operator vocabulary; application, composition, argument grouping, function powers and application-versus-product alternatives. | Function token candidates, delimiters and source adjacency; superscript scope needs qualified script evidence. | Preserve sin² x, sin(x²) and (sin x)² distinctions; no natural-language guess. | sin(x²), sin² x, f(x), a(x+1), 3 sin x; controls: function name in prose and application/product ambiguity. |
| FRAC-01 Fractions and quotients | Linear slash division; structural numerator/denominator productions; nested fractions and fraction expressions as operands. | Slash may be text; stacked fraction requires SD-07 Phase 1 bar/cluster facts and M3 complete bar, numerator, denominator and scope membership. | No acceptance from stroke/proximity alone. Distinguish underlines, table rules, minus signs and diagram strokes. | a/b, a/(b+c), nested fraction; controls: table rule, underline, minus, competing bars and incomplete operands. |
| RAD-01 Radicals | Radical token, optional index, radicand expression and nested radical productions. | Radical glyph/path identity plus M3-supported radicand scope and index attachment. | Radical glyph alone is not a complete radical; no nearest-text inference. | √x, √(a+b), indexed/nested radical; controls: checkmark/decoration and incomplete radicand. |
| SCR-01 Scripts, accents and primes | Raised/lowered runs, primes, accents, multi-character bases, nested scripts and candidate base alternatives. | SD-06 neutral position/attachment facts; M3 resolves candidate-bound base and compound structure. M1-B 0.5 is unqualified and not an acceptance threshold. | Position does not identify exponent, index, footnote, ordinal, charge, isotope or atom count. Preserve unattached alternatives. | x², x_i, x_i², f′(x), NH₄⁺, isotope forms; controls: footnotes, ordinal suffixes, raised prose and ambiguous bases. |
| CAL-01 Derivatives | Ordinary/partial derivative operators, Leibniz forms/ratios, higher/mixed derivatives, differential terms and nested applications. | Linear tokens/grammar; stacked numerator/denominator or scripts require M3. | Syntax only; no calculus evaluation or inferred variable meaning. Preserve d/∂ identity and order. | dy/dx, d²x/dt², ∂f/∂x, d/dt(mv); controls: prose d, missing differential and stacked-fraction ambiguity. |
| CAL-02 Integrals | Integral operators, integrand, differential term, lower/upper limits, multiple/nested and configured contour/surface/volume variants. | Operator identity and linear scope; vertically placed limits require M3. | Do not attach nearby limits/differentials by proximity; no integration/evaluation. | ∫a dx, ∫₀ᵗa(τ)dτ, nested integral; controls: detached limit, missing integrand/differential. |
| CAL-03 Limits, sums, products and sequences | Limit operator/approach expression; sum/product operators, bounds, index, body, separators and ellipsis. | Linear grammar plus M3 operator-limit attachment where vertically placed. | Do not infer a sequence from arbitrary values or attach unrelated nearby text as a bound. | lim x→0, Σᵢ₌₁ⁿi², ∏; controls: sigma as identifier and detached bounds. |
| VEC-01 Vectors/vector calculus | Vector-decorated identifiers; dot/cross products; gradient, divergence, curl, Laplacian and nested operator applications. | Textual operators may parse; accent/arrow attachment requires M3 source-supported component relation. | Arrow path is not automatically a vector accent; no physical vector meaning inferred. | ∇·F, ∇×(∇×A), v×B; controls: diagram arrows and accent/base ambiguity. |
| MAT-01 Matrices, arrays and determinants | Array/matrix expression, row/column/cell separators, determinant notation, vector/matrix operands, indexed entries and nested cell expressions. | M3 establishes delimiters/enclosure, row/column membership and complete cell set; no invented empty cells. | Preserve malformed/ragged/ambiguous arrays; do not infer dimensions from proximity or aligned prose. | A x=b, det(A−λI)=0, column vector; controls: aligned prose, table cells, missing separator/incomplete row. |
| SYS-01 Systems and constraints | System/group productions for multiple relations, piecewise/constraint forms and source-declared common grouping. | M2 recognizes explicit markers/grammar candidates; M3/SD-09 establish enclosure and grouping membership. | Do not group neighboring equations from alignment/proximity or infer mathematical dependency. | Explicit brace system, piecewise cases; controls: adjacent independent equations and repeated alignment. |
| QTY-01 Quantities and units | Quantity = numeric expression plus configured unit expression; unit products, quotients, prefixes, powers, uncertainty and tolerance. | Versioned unit vocabulary and exact source interval; scripts/powers may require M3. Existing finite vocabulary is only a starting point. | No dimensional analysis/conversion. Retain unit-versus-identifier and quantity-versus-prose alternatives. | 9.8 m/s², 5 kg·m/s, 1.2±0.1 m, 20 °C; controls: m as variable/metre and unit-like prose. |
| PHY-01 Physics-style patterns | Configured compositions of quantities, units, vectors, derivatives, operators, relations and uncertainty; labels may coexist with generic algebra. | Depends on underlying productions and their evidence; vector/script/operator structures retain M3 prerequisites. | Pattern label only, not physical interpretation. F=ma may be generic algebra and physics-style syntax; no physical meaning inferred. | F=ma, v²=u²+2as, vector force expression; controls: same strings in prose and absent vector evidence. |
| CHEM-01 Chemical formulae | Case-sensitive element-symbol candidates; formula groups; coefficients; atom-count scripts; isotope/charge forms; nested parentheses/brackets. | Versioned element-symbol vocabulary and exact case; script/base relation from SD-06/M3; source-supported grouping. | Never case-fold or split arbitrary words to force element symbols. Vocabulary match is not proof of chemical use; no bond-line interpretation or chemistry validation. | H₂O, NaCl, NH₄⁺, isotope forms, Ca(OH)₂; controls: In, As, He in prose and malformed symbols. |
| CHEM-02 Chemical reactions | Formula/species sequence, coefficients, separators, reaction/equilibrium arrows, phases and conditions/catalysts linked to arrows where geometry supports attachment. | Text arrow may be lexical; graphical arrow and above/below conditions require neutral SD-07 facts and M3 attachment. | No balancing, mechanism, reaction correctness or molecular connectivity. Diagram arrows are not reaction arrows without evidence. | 2H₂+O₂→2H₂O, phase markers and arrow conditions; controls: diagram arrows, detached conditions, incomplete species. |
| SET-01 Sets and logic | Membership, subset/superset, set construction, quantifiers, logical connectives, implication/equivalence, predicates and relation chains. | Source glyph identity and recursive grammar; graphical delimiter scope may require M3. | No proof validation; do not infer logical meaning from ambiguous punctuation. | x∈A, {x∈R:x>0}, ∀x∃y; controls: prose braces, colon punctuation and malformed scope. |
| GEO-01 Geometry notation | Configured angle, segment, ray, parallel, perpendicular, congruence, similarity, measure and labeled-geometry notation. | Configured symbol vocabulary; diagram linkage remains separate and requires an explicit relationship contract. | Do not infer geometric facts from a diagram or treat labels as proven objects. | ∠ABC, AB∥CD, △ABC; controls: letter sequences in prose and unlinked diagram labels. |
| ENG-01 Engineering/statistics | Configured productions for explicitly admitted engineering/statistics symbols and patterns, estimators, distributions, uncertainty and domain relations. | Each addition requires named vocabulary, grammar, evidence contract, owner cases and independent oracle. | No catch-all or promise to parse every discipline; no statistical inference or engineering validation. | Cases selected/adjudicated in M2-03; controls: symbol reuse in prose and unconfigured domain tokens. |
| MAL-01 Malformed/unsupported | Open expressions, unmatched delimiters, missing operands, unknown glyphs/operators, malformed formulae, unsupported constructs and partial intervals. | Preserve every known atom and missing/unavailable evidence state; image-only content remains a graphic reference. | Failure to match is not proof of prose. Never repair into a plausible expression or silently discard. | Truncated fraction, unmatched (, unknown glyph, incomplete integral, image-only equation, unsupported array and malformed chemical token. |

This matrix distinguishes lexical/syntactic recognition from structural acceptance. A linear textual fraction can be parsed by grammar; a visually stacked fraction remains a candidate until M3 establishes the bar and operand membership. A script group can be recognized as raised/lowered while its base attachment and semantic role remain unresolved.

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

Each production declares its token/structure pattern, operand positions, required delimiters, permitted omissions, evidence prerequisites, owner/page scope, alternatives, malformed behavior and terminal outcomes. Candidate grammar matches are not accepted graphical structures. SD-07 Phase 2 remains downstream and acyclic.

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
| SD-06 neutral script facts | Raw displacement, native superscript flag, local axes, baseline hypotheses and neutral base candidates. | No exponent/index/charge/isotope/atom-count role from position. M1-B 0.5 remains unqualified. |
| SD-07 Phase 1 map/graph | Candidate-agnostic primitive and relationship facts; region hypotheses; LOS and non-LOS evidence. | No fraction/radical/vector/matrix labels, proximity-only recognition or role inference from LOS/envelope. |
| SD-07 Phase 2 | Downstream M3 hand-off only, not an input to the same M2 pass. | No cyclic feedback into SD-05. |
| Owner/page/layout context | Exact page and hard owner bounds; region/column remain spatial context. | Do not invent owners or make region/column hypotheses hard owners. |
| Explicit framework marker | May support EXPLICITLY_IDENTIFIED only if producer, semantics and provenance are verified. | Do not imply PyMuPDF supplies a general math AST/recognizer. |
| Image/unknown glyph | Preserve graphic/glyph identity and emit unresolved/unsupported/insufficient evidence. | No OCR/vision or text synthesis from captions or geometry. |

Outcome semantics:
- **EXPLICITLY_IDENTIFIED:** traceable source/framework marker explicitly identifies mathematical content.
- **STRUCTURALLY_RECOGNIZED:** supported grammar parse and all evidence required at the M2 boundary are established; this does not imply M3 graphical membership acceptance.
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

Each case records stable case ID; source PDF SHA-256 and fixture; capture profile/version; page, coordinate frame and region; exact P2 observation IDs/nested locators; canonical owner path/type; source atom sequence and half-open ranges/offset unit; expected lexical alternatives and token boundaries; grammar production IDs and parse roots/packed alternatives; required SD-06/SD-07 evidence including absent/unqualified facts; expected disposition/reason and unresolved atoms; positive/negative/ambiguous/malformed/adversarial role and matched-pair ID; independent adjudicator/date/schema version/review status; and training/validation/held-out partition. Held-out labels are not used for rule tuning.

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
- F=ma — generic algebra and physics-style pattern alternatives without physical interpretation.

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

### 14.14 M2-to-M3 hand-off and non-circularity

M2 emits recognition candidates, not final geometric expression trees or canonical owner composition. Its typed hand-off to M3 contains: bounded candidate identity and exact owner/page refs; ordered source atoms/tokens/lexical alternatives/ranges; grammar matches and parse roots/packed alternatives/family labels; each production's structural prerequisites and neutral SD-06/SD-07 Phase 1 refs; source-supported component candidates and unresolved membership hypotheses; disposition/reason/contradictory or missing evidence/unassigned atoms; vocabulary, identifier, grammar, precedence, parser and schema versions; resource limits, work consumed, limit state and all unprocessed references.

M3 may use SD-07 Phase 2 to accept/reject/retain fractions, radicals, delimiters, scripts, arrays/matrices, large-operator limits, vector accents and other compound structures. Its decisions do not feed back into the same M2 parse. If downstream structure shows the candidate region was incomplete, request a new explicitly versioned recognition pass; do not mutate the emitted artifact or create a hidden cycle.

M2 does not perform SD-08 partial-span replacement, paragraph/list/cell sequence composition, SD-09 display grouping/alignment/labels, rendering, canonical Equation projection or Stage 4_T table certification. It preserves the exact references and boundaries those stages require.

### 14.15 M2-02 closure decision

The M2-02 scope matrix is now defined by §§14.8–14.14. It covers the complete family inventory in Part 24 and SD-05, SD-06/SD-07 evidence prerequisites, M2/M3/M4/M5/M6 boundaries, four owner contexts, compositional/adversarial oracle requirements, convention cases, outcome semantics, measurement dimensions and M2-to-M3 hand-off.

**M2-02 disposition: complete as a scope/evidence/oracle blueprint.** This does not mean M2-03 oracle artifacts have been authored, any family has passed recognition qualification, the parser has been selected, or production implementation is complete. Those remain separate gates and require independent evidence.

## 15. M2-01/M2-02 gate outcome and next action

| Item | Outcome | Evidence / remaining condition |
|---|---|---|
| M2-01 — implementation inventory and gap audit | **Complete** | §13 records the actual V1 implementation, reuse opportunities and gaps. |
| M2-02 — complete family/evidence/oracle blueprint | **Complete** | §§14.8–14.14 map all Part 24/SD-05 families, lexical/grammar requirements, evidence prerequisites, four owner contexts, adversarial oracle requirements, metrics and M2-to-M3 hand-off. |
| M2-03 — independent recognition oracle and adversarial controls | **Not started** | Must be derived from the complete family/construct matrix, including compositional, positive, negative, ambiguous, malformed/incomplete and four-owner-context cases. |
| Parser strategy selection | **Deferred pending prototype** | Compare bounded generalized parsing approaches against the complete compositional requirements; do not select based on the current flat matcher. |
| M.2 implementation/qualification | **Not started** | No production implementation change is authorized by this scope correction. |

**Next action:** execute M2-03 against the frozen §§14.8–14.14 blueprint: author and independently adjudicate the source-addressed recognition oracle and matched adversarial controls. Do not select the production parser or begin M2 implementation until the M2-03 scope/oracle gate is approved.



### 14.8 Complete notation-family and construct matrix

This is the M2-02 scope baseline. It translates the complete family inventory in Part 24 §9.3 and SD-05 §§3–4, 8–11 into recognition responsibilities and explicit evidence dependencies. Rows are composable grammar contributions to one grammar, not independent recognizers or execution tiers.

Status vocabulary:
- **M2 grammar responsibility:** tokenize, retain lexical alternatives, recognize configured syntax/production candidates, preserve source intervals and competing parses.
- **M3 structural dependency:** grammar may identify a structural candidate, but acceptance of the corresponding two-dimensional relationship requires SD-07 Phase 2 component membership and global resolution.
- **Evidence-gated:** the family remains in scope, but a source-dependent role cannot be accepted until its named evidence prerequisite is qualified. Until then emit the strongest justified pattern/partial/ambiguous/insufficient-evidence outcome.
- **Configured extension:** a versioned production is admitted only after its vocabulary, conventions, evidence contract and independent oracle are added. This is not a claim of arbitrary-notation support.

| ID / family | M2 lexical and grammar productions | Evidence and M3 dependency | Required restraint | Oracle examples and controls |
|---|---|---|---|---|
| LEX-01 Numeric atoms | Integer, decimal, signed/scientific-notation lexical candidates; decimal separator and exponent-marker conventions; sign may remain a separate operator. | RAWDICT character identity/order/ranges and exact capture configuration; script exponent attachment is separate. | Do not normalize spelling, infer a missing decimal point or fold unary sign into a number outside the configured convention. | 12, 0.25, 3.2×10⁻⁴; controls: 1,000 locale ambiguity, 1. sentence punctuation, incomplete 1e, similar glyphs. |
| LEX-02 Identifiers and named symbols | Whole identifier runs; configured Latin/Greek identities and aliases; multi-character identifiers; split alternatives only under declared conventions. | Character Unicode/glyph identity, span/source order; typography is context only. | Never split xy merely because multiplication is plausible. Italic, Greek, digits or capitalization alone do not prove mathematical use. | x, θ, v₀; controls: prose in/As, italic prose, xy as identifier versus product. |
| LEX-03 Operators and relations | Unary/binary/n-ary operators; + − - × * · ÷ /; equality, approximation, inequality, equivalence, implication and configured relation chains. | Exact glyph identity/order; graphical operators require neutral SD-07 Phase 1 facts and M3 membership. | Distinguish hyphen, dash, minus, fraction stroke and table rule. Unknown glyphs remain ambiguous. | a+b, x≤y, a=b=c; controls: prose hyphen, underline, table rule, diagram arrow. |
| LEX-04 Delimiters and grouping | Parentheses, brackets, braces, bars, absolute-value/norm candidates, separators, punctuation and ellipsis; nested grouping productions. | Text glyphs may be lexical; paired/enclosing relationships may require M3 containment evidence. | Do not pair unmatched delimiters by guess or absorb sentence punctuation automatically. | (a+b), [x,y], absolute-value bars around x; controls: prose punctuation, unmatched delimiters, vertical-bar ambiguity, table border. |
| ALG-01 Arithmetic and algebra | Primary, unary/binary/n-ary expressions; explicit multiplication/division; constrained implicit multiplication; addition/subtraction; powers; groups; relations/chains. | Source tokens and declared precedence profile; non-linear script/graphical structure requires M3. | No solving, simplification, equivalence or correctness validation. Preserve juxtaposition and precedence alternatives. | v²=u²+2as, a/b/c, a/bc, -x², xy, 3 sin x; prose lookalikes and incomplete operands. |
| FUN-01 Functions and trigonometry | Named function/operator vocabulary; application, composition, argument grouping, function powers and application-versus-product alternatives. | Function token candidates, delimiters and source adjacency; superscript scope needs qualified script evidence. | Preserve sin² x, sin(x²) and (sin x)² distinctions; no natural-language guess. | sin(x²), sin² x, f(x), a(x+1), 3 sin x; controls: function name in prose and application/product ambiguity. |
| FRAC-01 Fractions and quotients | Linear slash division; structural numerator/denominator productions; nested fractions and fraction expressions as operands. | Slash may be text; stacked fraction requires SD-07 Phase 1 bar/cluster facts and M3 complete bar, numerator, denominator and scope membership. | No acceptance from stroke/proximity alone. Distinguish underlines, table rules, minus signs and diagram strokes. | a/b, a/(b+c), nested fraction; controls: table rule, underline, minus, competing bars and incomplete operands. |
| RAD-01 Radicals | Radical token, optional index, radicand expression and nested radical productions. | Radical glyph/path identity plus M3-supported radicand scope and index attachment. | Radical glyph alone is not a complete radical; no nearest-text inference. | √x, √(a+b), indexed/nested radical; controls: checkmark/decoration and incomplete radicand. |
| SCR-01 Scripts, accents and primes | Raised/lowered runs, primes, accents, multi-character bases, nested scripts and candidate base alternatives. | SD-06 neutral position/attachment facts; M3 resolves candidate-bound base and compound structure. M1-B 0.5 is unqualified and not an acceptance threshold. | Position does not identify exponent, index, footnote, ordinal, charge, isotope or atom count. Preserve unattached alternatives. | x², x_i, x_i², f′(x), NH₄⁺, isotope forms; controls: footnotes, ordinal suffixes, raised prose and ambiguous bases. |
| CAL-01 Derivatives | Ordinary/partial derivative operators, Leibniz forms/ratios, higher/mixed derivatives, differential terms and nested applications. | Linear tokens/grammar; stacked numerator/denominator or scripts require M3. | Syntax only; no calculus evaluation or inferred variable meaning. Preserve d/∂ identity and order. | dy/dx, d²x/dt², ∂f/∂x, d/dt(mv); controls: prose d, missing differential and stacked-fraction ambiguity. |
| CAL-02 Integrals | Integral operators, integrand, differential term, lower/upper limits, multiple/nested and configured contour/surface/volume variants. | Operator identity and linear scope; vertically placed limits require M3. | Do not attach nearby limits/differentials by proximity; no integration/evaluation. | ∫a dx, ∫₀ᵗa(τ)dτ, nested integral; controls: detached limit, missing integrand/differential. |
| CAL-03 Limits, sums, products and sequences | Limit operator/approach expression; sum/product operators, bounds, index, body, separators and ellipsis. | Linear grammar plus M3 operator-limit attachment where vertically placed. | Do not infer a sequence from arbitrary values or attach unrelated nearby text as a bound. | lim x→0, Σᵢ₌₁ⁿi², ∏; controls: sigma as identifier and detached bounds. |
| VEC-01 Vectors/vector calculus | Vector-decorated identifiers; dot/cross products; gradient, divergence, curl, Laplacian and nested operator applications. | Textual operators may parse; accent/arrow attachment requires M3 source-supported component relation. | Arrow path is not automatically a vector accent; no physical vector meaning inferred. | ∇·F, ∇×(∇×A), v×B; controls: diagram arrows and accent/base ambiguity. |
| MAT-01 Matrices, arrays and determinants | Array/matrix expression, row/column/cell separators, determinant notation, vector/matrix operands, indexed entries and nested cell expressions. | M3 establishes delimiters/enclosure, row/column membership and complete cell set; no invented empty cells. | Preserve malformed/ragged/ambiguous arrays; do not infer dimensions from proximity or aligned prose. | A x=b, det(A−λI)=0, column vector; controls: aligned prose, table cells, missing separator/incomplete row. |
| SYS-01 Systems and constraints | System/group productions for multiple relations, piecewise/constraint forms and source-declared common grouping. | M2 recognizes explicit markers/grammar candidates; M3/SD-09 establish enclosure and grouping membership. | Do not group neighboring equations from alignment/proximity or infer mathematical dependency. | Explicit brace system, piecewise cases; controls: adjacent independent equations and repeated alignment. |
| QTY-01 Quantities and units | Quantity = numeric expression plus configured unit expression; unit products, quotients, prefixes, powers, uncertainty and tolerance. | Versioned unit vocabulary and exact source interval; scripts/powers may require M3. Existing finite vocabulary is only a starting point. | No dimensional analysis/conversion. Retain unit-versus-identifier and quantity-versus-prose alternatives. | 9.8 m/s², 5 kg·m/s, 1.2±0.1 m, 20 °C; controls: m as variable/metre and unit-like prose. |
| PHY-01 Physics-style patterns | Configured compositions of quantities, units, vectors, derivatives, operators, relations and uncertainty; labels may coexist with generic algebra. | Depends on underlying productions and their evidence; vector/script/operator structures retain M3 prerequisites. | Pattern label only, not physical interpretation. F=ma may be generic algebra and physics-style syntax; no physical meaning inferred. | F=ma, v²=u²+2as, vector force expression; controls: same strings in prose and absent vector evidence. |
| CHEM-01 Chemical formulae | Case-sensitive element-symbol candidates; formula groups; coefficients; atom-count scripts; isotope/charge forms; nested parentheses/brackets. | Versioned element-symbol vocabulary and exact case; script/base relation from SD-06/M3; source-supported grouping. | Never case-fold or split arbitrary words to force element symbols. Vocabulary match is not proof of chemical use; no bond-line interpretation or chemistry validation. | H₂O, NaCl, NH₄⁺, isotope forms, Ca(OH)₂; controls: In, As, He in prose and malformed symbols. |
| CHEM-02 Chemical reactions | Formula/species sequence, coefficients, separators, reaction/equilibrium arrows, phases and conditions/catalysts linked to arrows where geometry supports attachment. | Text arrow may be lexical; graphical arrow and above/below conditions require neutral SD-07 facts and M3 attachment. | No balancing, mechanism, reaction correctness or molecular connectivity. Diagram arrows are not reaction arrows without evidence. | 2H₂+O₂→2H₂O, phase markers and arrow conditions; controls: diagram arrows, detached conditions, incomplete species. |
| SET-01 Sets and logic | Membership, subset/superset, set construction, quantifiers, logical connectives, implication/equivalence, predicates and relation chains. | Source glyph identity and recursive grammar; graphical delimiter scope may require M3. | No proof validation; do not infer logical meaning from ambiguous punctuation. | x∈A, {x∈R:x>0}, ∀x∃y; controls: prose braces, colon punctuation and malformed scope. |
| GEO-01 Geometry notation | Configured angle, segment, ray, parallel, perpendicular, congruence, similarity, measure and labeled-geometry notation. | Configured symbol vocabulary; diagram linkage remains separate and requires an explicit relationship contract. | Do not infer geometric facts from a diagram or treat labels as proven objects. | ∠ABC, AB∥CD, △ABC; controls: letter sequences in prose and unlinked diagram labels. |
| ENG-01 Engineering/statistics | Configured productions for explicitly admitted engineering/statistics symbols and patterns, estimators, distributions, uncertainty and domain relations. | Each addition requires named vocabulary, grammar, evidence contract, owner cases and independent oracle. | No catch-all or promise to parse every discipline; no statistical inference or engineering validation. | Cases selected/adjudicated in M2-03; controls: symbol reuse in prose and unconfigured domain tokens. |
| MAL-01 Malformed/unsupported | Open expressions, unmatched delimiters, missing operands, unknown glyphs/operators, malformed formulae, unsupported constructs and partial intervals. | Preserve every known atom and missing/unavailable evidence state; image-only content remains a graphic reference. | Failure to match is not proof of prose. Never repair into a plausible expression or silently discard. | Truncated fraction, unmatched (, unknown glyph, incomplete integral, image-only equation, unsupported array and malformed chemical token. |

This matrix distinguishes lexical/syntactic recognition from structural acceptance. A linear textual fraction can be parsed by grammar; a visually stacked fraction remains a candidate until M3 establishes the bar and operand membership. A script group can be recognized as raised/lowered while its base attachment and semantic role remain unresolved.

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

Each production declares its token/structure pattern, operand positions, required delimiters, permitted omissions, evidence prerequisites, owner/page scope, alternatives, malformed behavior and terminal outcomes. Candidate grammar matches are not accepted graphical structures. SD-07 Phase 2 remains downstream and acyclic.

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
| SD-06 neutral script facts | Raw displacement, native superscript flag, local axes, baseline hypotheses and neutral base candidates. | No exponent/index/charge/isotope/atom-count role from position. M1-B 0.5 remains unqualified. |
| SD-07 Phase 1 map/graph | Candidate-agnostic primitive and relationship facts; region hypotheses; LOS and non-LOS evidence. | No fraction/radical/vector/matrix labels, proximity-only recognition or role inference from LOS/envelope. |
| SD-07 Phase 2 | Downstream M3 hand-off only, not an input to the same M2 pass. | No cyclic feedback into SD-05. |
| Owner/page/layout context | Exact page and hard owner bounds; region/column remain spatial context. | Do not invent owners or make region/column hypotheses hard owners. |
| Explicit framework marker | May support EXPLICITLY_IDENTIFIED only if producer, semantics and provenance are verified. | Do not imply PyMuPDF supplies a general math AST/recognizer. |
| Image/unknown glyph | Preserve graphic/glyph identity and emit unresolved/unsupported/insufficient evidence. | No OCR/vision or text synthesis from captions or geometry. |

Outcome semantics:
- **EXPLICITLY_IDENTIFIED:** traceable source/framework marker explicitly identifies mathematical content.
- **STRUCTURALLY_RECOGNIZED:** supported grammar parse and all evidence required at the M2 boundary are established; this does not imply M3 graphical membership acceptance.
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

Each case records stable case ID; source PDF SHA-256 and fixture; capture profile/version; page, coordinate frame and region; exact P2 observation IDs/nested locators; canonical owner path/type; source atom sequence and half-open ranges/offset unit; expected lexical alternatives and token boundaries; grammar production IDs and parse roots/packed alternatives; required SD-06/SD-07 evidence including absent/unqualified facts; expected disposition/reason and unresolved atoms; positive/negative/ambiguous/malformed/adversarial role and matched-pair ID; independent adjudicator/date/schema version/review status; and training/validation/held-out partition. Held-out labels are not used for rule tuning.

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
- F=ma — generic algebra and physics-style pattern alternatives without physical interpretation.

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

### 14.14 M2-to-M3 hand-off and non-circularity

M2 emits recognition candidates, not final geometric expression trees or canonical owner composition. Its typed hand-off to M3 contains: bounded candidate identity and exact owner/page refs; ordered source atoms/tokens/lexical alternatives/ranges; grammar matches and parse roots/packed alternatives/family labels; each production's structural prerequisites and neutral SD-06/SD-07 Phase 1 refs; source-supported component candidates and unresolved membership hypotheses; disposition/reason/contradictory or missing evidence/unassigned atoms; vocabulary, identifier, grammar, precedence, parser and schema versions; resource limits, work consumed, limit state and all unprocessed references.

M3 may use SD-07 Phase 2 to accept/reject/retain fractions, radicals, delimiters, scripts, arrays/matrices, large-operator limits, vector accents and other compound structures. Its decisions do not feed back into the same M2 parse. If downstream structure shows the candidate region was incomplete, request a new explicitly versioned recognition pass; do not mutate the emitted artifact or create a hidden cycle.

M2 does not perform SD-08 partial-span replacement, paragraph/list/cell sequence composition, SD-09 display grouping/alignment/labels, rendering, canonical Equation projection or Stage 4_T table certification. It preserves the exact references and boundaries those stages require.

### 14.15 M2-02 closure decision

The M2-02 scope matrix is now defined by §§14.8–14.14. It covers the complete family inventory in Part 24 and SD-05, SD-06/SD-07 evidence prerequisites, M2/M3/M4/M5/M6 boundaries, four owner contexts, compositional/adversarial oracle requirements, convention cases, outcome semantics, measurement dimensions and M2-to-M3 hand-off.

**M2-02 disposition: complete as a scope/evidence/oracle blueprint.** This does not mean M2-03 oracle artifacts have been authored, any family has passed recognition qualification, the parser has been selected, or production implementation is complete. Those remain separate gates and require independent evidence.

