# 28 — Pipeline V1 P4 Stage 4_M.2: Bounded Notation Recognition Plan

**Status:** Planning baseline — M.0 and M.1 are closed; M.2 implementation and recognition qualification have not started as a declared workstream  
**Decision date:** 2026-12-16  
**Repository baseline:** `feat/dev_canonical_model_impl_p4`  
**Scope:** Bounded, source-backed recognition of mathematical and scientific notation inside already established page and canonical-owner scopes  
**Governing design:** [Part 24 — Stage 4_M design](24-pipeline-v1-p4-stage-4m-mathematical-scientific-notation-design.md)  
**Predecessors:** [Part 25 — M.0 contract decisions](25-pipeline-v1-p4-stage-4m-m0-contract-decisions.md), [Part 26 — M.0 qualification progress](26-pipeline-v1-p4-stage-4m-m0-qualification-progress.md), [Part 27 — M.1 source-neutral evidence qualification](27-pipeline-v1-p4-stage-4m-m1-source-neutral-evidence-qualification-progress.md)  
**Primary solution contracts:** SD-05 notation recognition, consuming SD-06 neutral script evidence and SD-07 Phase 1/Phase 2 relationship evidence

---

## 1. Executive decision

Stage 4_M.2 is the next implementation slice after M.0 contract/test-infrastructure closure and M.1 source/neutral-evidence closure.

**M.2 owns bounded notation recognition:** converting existing P1/P2-backed observations and M.1-qualified neutral evidence into deterministic, source-addressed lexical alternatives, grammar candidates, supported structural interpretations and explicit unresolved/unsupported outcomes.

M.2 is not a general mathematical parser, symbolic algebra system, OCR system, document-layout engine or canonical owner-composition stage. Its output is an internal typed recognition artifact with complete source lineage and explicit evidence/decision status. A later Stage 4_M slice owns source-range-aware mixed-content composition and canonical Equation projection. Display grouping/labels and inline/display interleaving remain governed by SD-08/SD-09 and their separately gated activities.

The objective is not to maximize the number of expressions labelled as recognized. It is to recognize a deliberately bounded set correctly, preserve plausible alternatives, and abstain rather than infer structure that the archived evidence does not establish.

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

**Deliverable:** versioned M.2 support matrix and grammar/vocabulary change policy.

**Exit:** no production can be reported as recognized unless its required evidence and production are named in the matrix.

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
| **G1 — Scope and oracle freeze** | M2-02, M2-03 | Owner-approved supported-family matrix and independent positive/negative/ambiguous oracle. |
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

Start with **M2-01 and M2-02 together as a design/inspection gate**: produce the verified implementation gap matrix and propose the smallest support matrix that can be independently adjudicated from the current 22-case generator plus selected real-PDF fixtures. Do not begin parser implementation or add grammar families until that matrix and its oracle are reviewed.

---

**Disposition:** M.2 activity plan documented. No M.2 production implementation, parser selection, recognition accuracy or new CI result is claimed by this document.
