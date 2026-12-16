# 28 — Pipeline V1 P4 Stage 4_M.2: Bounded Notation Recognition Plan

**Status:** M2-01 implementation inventory and M2-02 initial support-scope freeze complete; M2-03 independent oracle expansion is next; M.2 implementation and recognition qualification have not started  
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

## 14. M2-02 — Frozen initial supported-family and evidence matrix

### 14.1 Scope decision

The initial M2 implementation scope is deliberately **text-first, owner-line, flat arithmetic grammar recognition**. It is not a general expression parser and does not accept geometric structures in this first slice.

A candidate may be called `recognized` only in the narrow existing sense: a named line-local grammar production matched source-addressed tokens. It does **not** mean that a complete mathematical expression tree has been reconstructed, that the expression is semantically valid, or that a canonical Equation can be emitted.

### 14.2 Admitted lexical and grammar matrix

| Capability | Initial M2 status | Required evidence and conditions | Explicit exclusions |
|---|---|---|---|
| Numeric lexical runs | **In scope — lexical only** | Contiguous captured Unicode decimal-digit characters; exact token text and P2 observation lineage. | Decimal points, numeric separators, signed-number semantics, locale-specific numeric parsing and scientific-notation exponent semantics. |
| Alphabetic runs | **In scope — lexical alternatives** | Preserve each contiguous alphabetic run intact with identifier/prose alternatives; single-letter runs may also retain a single-symbol alternative. | Splitting words into variables, element symbols, unit prefixes or function names without a separately admitted production. |
| Operators and relations | **In scope — lexical alternatives** | Preserve exact operator glyph and source order. | A lexical operator is not automatically a recognized relation or domain role. |
| Delimiters, punctuation and whitespace | **In scope — lexical only** | Preserve exact captured characters and order. | Grouping, nesting, delimiter matching and punctuation normalization. |
| Script characters | **In scope — neutral lexical alternative** | Preserve superscript/subscript/modifier characters and neutral geometry references. | Accepted exponent, subscript, charge, isotope, atom-count or index attachment. |
| Unit vocabulary v1.0 | **In scope — lexical alternative only** | Retain the existing finite, versioned vocabulary as a competing lexical interpretation. | Quantity/unit grammar, dimensional analysis, conversion, prefix decomposition or unbounded SI lookup. |
| Flat additive expression | **In scope — grammar candidate** | One owner/provider line; atom/operator/atom chain using `+`, `-` or `−`; every matched token and source observation retained. | Unary signs, grouped operands, nested expressions, precedence tree or algebraic evaluation. |
| Flat multiplicative expression | **In scope — grammar candidate** | One owner/provider line; atom/operator/atom chain using `×`, `*`, `·`, `÷` or `/`; every matched token and source observation retained. | Fractions represented by drawing bars, implicit multiplication beyond the separately excluded narrow prototype heuristic, precedence tree or slash-chain semantic grouping. |
| Equality-like relation | **In scope — grammar candidate** | One owner/provider line; `=`, `≡` or `≈` between non-empty flat left/right expression candidates. | Inequality/ordering, logical implication, equivalence semantics, multi-line relation alignment or equation numbering. |
| General juxtaposition | **Out of scope** | Preserve adjacent tokens as lexical evidence. | Do not promote the current narrow adjacent single-symbol/number pattern to a general multiplication production. |
| Radical | **Out of scope for recognition; preserve lexical/pattern evidence** | Preserve `√` and following tokens, with no asserted radicand membership. | No accepted radical structure or inferred radicand scope. |
| Stacked/geometric fraction | **Out of scope for accepted structure** | Preserve drawing components and neutral projection relationships; report unresolved/unsupported where the pipeline classifies a fraction-like pattern. | No accepted numerator/bar/denominator structure in the initial slice. |
| Script attachment | **Out of scope for accepted structure** | Preserve script tokens, neutral position evidence and provisional base alternatives. | No semantic attachment; no use of M1-B's deferred `0.5` measurement. |
| Chemistry | **Out of scope** | Preserve whole words, symbols, operators and scripts as lexical alternatives. | No element-symbol segmentation, formula/count grammar, charge recognition, reaction arrows as chemistry or bond inference. |
| Matrices, arrays, calculus, limits, vectors, sets/logic and specialist notation | **Out of scope** | Preserve source evidence and return explicit unsupported/insufficient-evidence outcomes. | No family-level support claim based on a prototype parser or a single generated example. |

**Atom vocabulary for the admitted flat grammar:** number candidates, whole identifier candidates and single-symbol candidates. If a token has competing prose/unit alternatives, those alternatives remain attached; grammar matching does not erase them or claim a semantic variable/unit decision.

**Operator interpretation:** additive/multiplicative labels are syntactic production labels only. M2 does not select a precedence/associativity tree. The project arithmetic convention in Part 24 remains the future parser's governing requirement; it is not implemented by this flat candidate matcher.

### 14.3 Owner-context matrix

The same lexical rules and flat grammar apply under each already-established owner path. Owner context is an input scope, not a separate grammar.

| Existing owner context | M2 recognition scope | Boundary |
|---|---|---|
| Standalone/equation owner | In scope | Recognize source-addressed owner-line candidates only; no display-layout or canonical Equation projection. |
| Paragraph | In scope | Recognize within existing owner lines; do not split prose spans or interleave Equation elements. |
| List item | In scope | Recognize within existing item/paragraph owner lines; preserve item ownership and source order. |
| Table cell | In scope | Recognize within an already-established cell owner; do not infer cell topology or compose cell content. |

M2 must use one shared candidate/grammar implementation across all four contexts. If an upstream owner is absent or ambiguous, recognition must preserve the unattributed/unresolved evidence rather than inventing an owner.

### 14.4 Evidence and disposition rules

1. Every grammar match must identify the exact token IDs, P2-backed observation IDs, archive ID, source-index digest, page and complete existing owner path.
2. A grammar match is limited to the owner/provider line. It cannot bridge lines, pages or owner boundaries.
3. Lexical alternatives are non-exclusive. A grammar match may narrow a syntactic production but must not delete the original lexical alternatives.
4. Drawing, image, text-trace and bbox-log evidence remain separate modalities. Geometry may support later structural work but cannot seed an accepted M2 grammar match.
5. If the admitted grammar does not match, preserve a pattern-only, insufficient-evidence, ambiguous or unsupported disposition; do not coerce it into an expression.
6. Resource-limit outcomes must eventually retain references to all unprocessed analysis units. Exception-only failure is not sufficient for M2 exit.
7. A P3 material claim is required only when M2 asserts a material grammar/structural interpretation; raw lexical alternatives are evidence, not individual P3 claims. Such claims must cite archive observations and preserve competing alternatives/qualification. No claim may imply mathematical correctness or semantic domain validation.
8. The word `recognized` in the current candidate schema means **grammar candidate matched**, not complete expression reconstruction or canonical Equation readiness.

### 14.5 M.0 oracle mapping and evidence sufficiency

The current M.0 oracle provides useful starting examples for the admitted grammar:

- `inline_paragraph_equation` — `F=ma`
- `list_item_worked_step` — `v=d/t`
- `table_cell_equation` — `v=d/t`
- `minus_sign_negative_control` — `a-b` (negative control for fraction-bar interpretation, but a positive arithmetic expression)

These are not yet a sufficient recognition benchmark. The M.0 run validated capture/evidence selectors, not recognizer output; the current corpus does not provide a fully matched set of false-positive and incomplete controls for every admitted arithmetic production. M2-03 must add independently authored controls for prose lookalikes, isolated operators, incomplete left/right operands, ambiguous identifiers, repeated relation markers, line breaks and owner-boundary conflicts. Existing M.0 fraction, script, radical, quantity, chemistry, matrix, limit and vector cases remain useful negative/ambiguity or future-family material; they do not expand the frozen initial support matrix.

### 14.6 M2-02 decision and change control

**Frozen initial M2 scope:** source-preserving lexical alternatives plus flat, text-only, owner/provider-line additive, multiplicative and equality-like grammar candidates across already-established standalone, paragraph, list-item and table-cell owner paths.

The following are explicitly deferred: complete expression trees and precedence, grouped/nested expressions, unary operators, general juxtaposition, geometric fractions, semantic scripts, radical structure, quantity/unit recognition, chemistry, matrices, calculus, limits, vectors and all downstream composition/display/rendering work.

Any proposed scope expansion must include:
- a named grammar production and version;
- exact required P2 observation/component evidence;
- positive, negative, ambiguous and incomplete oracle cases;
- an independent held-out case where feasible;
- explicit owner/context and terminal-disposition behavior; and
- a compatibility/replay plan.

**M2-02 disposition: complete.** This is the initial implementation and qualification target. It is intentionally narrower than the proposal in §4 and supersedes §4 wherever the two differ.

---

## 15. M2-01/M2-02 gate outcome and next action

| Item | Outcome | Evidence / remaining condition |
|---|---|---|
| M2-01 — implementation inventory and gap audit | **Complete** | §13 maps existing behavior, gaps, evidence dependencies and owning work packages. |
| M2-02 — initial support matrix freeze | **Complete** | §14 freezes lexical alternatives and flat owner-line additive/multiplicative/equality-like candidates only. |
| M2-03 — independent oracle and adversarial controls | **Not started** | Add matched positive, negative, ambiguous and incomplete cases for each admitted production and owner-context coverage. |
| Parser strategy selection | **Deferred** | The frozen scope does not yet require a generalized parser; compare only if M2-03 demonstrates the flat matcher cannot meet the bounded contract. |
| M.2 implementation/qualification | **Not started** | No production code or test changes are included in this M2-01/M2-02 documentation update. |

**Next action:** execute M2-03 against the frozen scope. Do not add fractions, scripts, units or chemistry to the admitted matrix as a shortcut to using more of the M.0 corpus.
