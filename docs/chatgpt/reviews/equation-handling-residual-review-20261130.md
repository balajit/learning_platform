# Scientific Equation Handling — Residual Adversarial Review

**Date:** 2026-11-30  
**Repository:** `balajit/learning_platform`  
**Branch:** `feat/math-equation-handling`  
**Reviewed HEAD:** `054c2a6e2bd752003ea41fb1050a304c804c182a`  
**Implementation remediation commit:** `89d0881e4fd826f55c0446567cf141a0a7622c02`  
**Prior consolidated review:** `docs/chatgpt/reviews/equation-handling-remediation-review-20261130.md`  
**Disposition:** NOT APPROVED FOR MERGE OR FEATURE CLOSURE

## 1. Executive summary

Luna's R1–R5 remediation materially improves the implementation. The review of the current branch confirms meaningful changes to chemistry parsing, problem-graph status/provenance, shared symbol handling, LaTeX/MathML projection, production emission, and M6 fixture/source-coverage evidence.

However, the current branch still has residual correctness and integration defects. This report records seven follow-up findings, EQ-R13 through EQ-R19. These are additive to the original EQ-R01–EQ-R12 register; they do not silently erase the original history.

The principal blockers are:
- empty formula groups can enter a parsed formula and can undermine reaction-balance validation;
- zero hydrate-component multipliers are not rejected consistently;
- page-level paragraphs/equations are assembled into a `ProblemSolution` without demonstrated worked-problem boundary detection;
- chemistry production classification relies on the presence of a digit and misses valid formula/ion forms without digits;
- current production integration tests do not exercise the complete native-PDF-to-canonical path.

LaTeX environment pairing and M6 fixture/coverage assertions also need strengthening.

## 2. Review basis and limitations

The review inspected the current branch reference and source at HEAD `054c2a6e2bd752003ea41fb1050a304c804c182a`, including:

- `src/learning_platform/pipeline/document/chemistry_profile.py`
- `src/learning_platform/pipeline/document/problem_graph.py`
- `src/learning_platform/pipeline/document/math_reconstruction.py`
- `src/learning_platform/pipeline/document/emit.py`
- `tests/unit/test_chemistry_profile.py`
- `tests/unit/test_problem_graph.py`
- `tests/unit/test_math_contracts.py`
- `tests/unit/test_equation_production_integration.py`
- `tests/unit/test_adhu_equation_fixture.py`
- `verification/fixtures/phase4/m6_adhu_equation_fixture_20261130/m6_result_manifest.json`
- `verification/fixtures/phase4/m6_adhu_equation_fixture_20261130/m6_source_coverage.json`
- `docs/chatgpt/ideas/ledger.md`
- `docs/learning_platform_Arch_Eng_Recommendations.md`

This is a source review. I did not independently execute the repository test suites or sibling-repository tests. Test results quoted in project documentation remain reported evidence, not independently rerun results. GitHub status/workflow queries for the implementation commit did not return status entries or workflow runs; absence of status is not a pass.

## 3. Residual findings

### EQ-R13 — HIGH: Empty formula groups can be parsed as valid formulas and undermine reaction validation

**File:** `src/learning_platform/pipeline/document/chemistry_profile.py`  
**Relevant code:** `_FormulaParser.sequence()`, `parse_formula()`, and downstream `validate_reaction()`.

The formula parser permits an empty parenthesized or bracketed group. When the parser encounters a closing delimiter immediately, it returns an empty element counter. There is no postcondition requiring a successfully parsed formula to contain at least one element.

Representative adversarial inputs:
- `()`
- `[]`
- `(())`
- `() → ()`

If empty formulas are admitted as parsed reaction participants, the atom counters and charges can both be empty/zero. This creates a route to a false balanced result despite the earlier empty-reaction remediation.

**Required remediation:**
- Reject empty groups at every nesting depth.
- Require at least one element in every successfully parsed formula and every reaction participant.
- Ensure a reaction cannot receive a valid atom/charge-balance result if any participant has empty elemental composition.
- Preserve original source and explicit parse/validation diagnostics.

**Required tests:** Empty round/square groups, nested empty groups, empty groups with multipliers, empty groups in both reaction sides, and regression tests for valid grouped formulas.

**Acceptance:** Empty chemical structures cannot receive parsed/valid status or participate in a successful balance result.

### EQ-R14 — HIGH: Zero hydrate-component multipliers are accepted

**File:** `src/learning_platform/pipeline/document/chemistry_profile.py`  
**Relevant code:** hydrate component parsing in `parse_formula()`.

The leading formula coefficient is checked for positivity, but the hydrate-component path checks only the upper bound. A zero multiplier on a later hydrate component can therefore pass through parsing.

Representative input:
- `H2O·0NaCl`

The hydrate split also filters empty components, which risks silently accepting malformed leading, trailing, or repeated hydrate separators.

**Required remediation:**
- Apply the same strictly-positive bounded-integer validation to every hydrate component multiplier.
- Reject empty hydrate components rather than filtering them away.
- Define and test behavior for repeated separators, leading/trailing separators, and both supported separator glyphs.

**Required tests:** `H2O·0NaCl`, `H2O.0NaCl`, `H2O··NaCl`, `·H2O`, `H2O·`, and valid hydrate examples.

**Acceptance:** Every multiplier is strictly positive and bounded; malformed hydrate syntax remains unresolved.

### EQ-R15 — HIGH: Production emission creates problem graphs without establishing worked-problem boundaries

**File:** `src/learning_platform/pipeline/document/emit.py`  
**Relevant function:** `_attach_problem_solution_metadata()`.

The reviewed helper walks paragraph and equation nodes, converts them to `ProblemStep` records, builds a `ProblemSolution`, and attaches the graph to the first emitted node. The reviewed implementation does not first establish that the selected content represents a worked problem or identify boundaries between distinct problems/examples.

This risks combining unrelated explanatory prose and equations into a single solution graph. A textbook page can contain several laws, unrelated equations, a worked example, and exercise prompts. Their co-location on a page is not evidence that they form one solution.

The current focused integration test uses an ordinary equation such as `x = 1` and expects a problem-solution representation. That proves metadata construction, not correct worked-problem classification.

**Required remediation:**
- Define a source-backed worked-problem boundary/association contract.
- Do not create a `ProblemSolution` merely because a page contains paragraph/equation nodes.
- Keep ordinary equations and explanatory prose as ordinary canonical content unless evidence associates them with a worked problem.
- Prevent graphs from spanning distinct examples, exercises, columns, tables, or unrelated content blocks.
- Preserve unresolved relationships rather than manufacturing a complete solution graph.

**Required tests:** Ordinary equation-only page; explanatory prose with equations; two independent examples on one page; exercise prompt without solution; genuine worked example with source-backed steps; mixed prose/equation example; table-contained equation; partial worked example.

**Acceptance:** A solution graph is emitted only for source content that meets the documented worked-problem contract, and graph boundaries do not cross unrelated content.

### EQ-R16 — HIGH: Production chemistry classification misses valid formulas/ions without digits

**File:** `src/learning_platform/pipeline/document/emit.py`  
**Relevant function:** `_math_reconstruction_result()`.

The production classification condition requires a parsed formula and at least one digit in the source text. This excludes valid chemical formulas and ions that contain no numeric character, including:
- `NaCl`
- `Na+`
- `Cl-`
- `H+`

The parser may understand these forms, but the production profile is not attached. The production classifier and supported chemistry grammar therefore disagree.

**Required remediation:**
- Replace the digit-presence heuristic with an explicit conservative classification contract.
- Distinguish chemistry formulas/ions from ordinary identifiers and prose using source-backed evidence and context.
- Preserve ambiguous strings as unknown/unresolved rather than forcing a domain label.
- Add production-level tests for formula/ion forms without digits and for ambiguous identifiers.

**Acceptance:** Every supported chemistry form has a defined production-classification outcome; parser capability is not silently discarded by an unrelated digit heuristic.

### EQ-R17 — HIGH: Integration tests do not establish the complete native-to-canonical production path

**File:** `tests/unit/test_equation_production_integration.py`.

The reviewed tests call the private reconstruction helper and the private problem-metadata attachment helper directly with constructed inputs. They do not establish the complete path from native PDF capture/layout through admission, tokenization, reconstruction, domain interpretation, emission, canonical document persistence/archive, reload, and consumers.

The documentation reports sibling backend/frontend/renderer verification, but those are not independently executable from the branch's committed test population as reviewed. The project ledger also contains conflicting summaries of sibling backend/frontend outcomes, so those reports must not be collapsed into a single all-green claim without reconciliation.

**Required remediation:**
- Add a test that invokes the public production document pipeline with a representative PDF or controlled native layout fixture.
- Verify typed chemistry metadata and problem-graph behavior in emitted canonical output.
- Exercise flow, table-cell, and mixed prose/equation ownership.
- Verify persistence/archive and reload using the actual canonical schema.
- Reconcile sibling test reports, exact sibling revisions, commands, populations, failures, and artifacts.
- Clearly label any sibling-only evidence that cannot be reproduced from this repository.

**Acceptance:** The claimed feature path is demonstrated end-to-end with reproducible tests and exact revision/evidence references. Private-helper tests remain useful unit tests but are not substituted for production integration evidence.

### EQ-R18 — MEDIUM: LaTeX validator does not verify environment pairing and nesting

**File:** `src/learning_platform/pipeline/document/math_reconstruction.py`  
**Relevant function:** `validate_latex_projection()`.

The validator checks environment names against an allowlist, but the reviewed implementation collects names into a set. This does not establish matching `\\begin{...}` and `\\end{...}` pairs, proper order, or nesting.

An unmatched construct such as `\\begin{matrix}x` can pass the environment-name allowlist check and be reported as valid by this internal validator.

**Required remediation:**
- Parse environment begin/end tokens in order.
- Enforce proper pairing and nesting.
- Reject unmatched, mismatched, or prematurely closed environments.
- Keep the validator bounded and non-executing.
- Preserve downstream renderer checks as an additional boundary, not a replacement for internal validation.

**Required tests:** Missing end, missing begin, mismatched names, nested valid environments, nested invalid environments, and supported valid output.

**Acceptance:** A LaTeX projection cannot receive valid status unless supported environments are correctly paired and nested.

### EQ-R19 — MEDIUM: M6 fixture and source-coverage claims are not fully enforced by tests

**Files:**
- `tests/unit/test_adhu_equation_fixture.py`
- `verification/fixtures/phase4/m6_adhu_equation_fixture_20261130/m6_result_manifest.json`
- `verification/fixtures/phase4/m6_adhu_equation_fixture_20261130/m6_source_coverage.json`

The fixture now classifies all 1,986 records and checks duplicate tuples and some container counts. The separate coverage artifact contains 247 entries, each reported as processed. However, the reviewed fixture test does not assert all declared counts, including:
- flow-equation records: 774;
- table-cell records: 547;
- box records: 665;
- kind counts: 1,633 equation, 229 formula, 124 mixed-content.

The test also does not validate the 247-entry source-coverage artifact, its uniqueness, or its status distribution, nor does it prove deterministic regeneration.

**Required remediation:**
- Assert every declared container and kind count against the manifest.
- Validate coverage schema, source-entry uniqueness, count, and status distribution.
- Reconcile discovered, attempted, processed, failed, and skipped inputs.
- Add deterministic generation/reconciliation evidence.
- Keep source identifiers and other excluded data out of the equation fixture itself.

**Acceptance:** Fixture and source-coverage assertions mechanically verify all manifest claims and make missing/failed/skipped inputs visible.

## 4. Finding register — status after this review

This table supplements the original EQ-R01–EQ-R12 register. “Addressed” means the reviewed implementation appears to resolve the specific original defect; it does not mean the whole feature is approved.

| Finding | Original severity | Current assessment | Notes |
|---|---|---|---|
| EQ-R01 — Domain modules not integrated into production/canonical pipeline | HIGH | PARTIALLY ADDRESSED | Domain metadata is attached in production helpers; complete native-to-canonical path remains unproven (EQ-R17). |
| EQ-R02 — Empty reactions can validate as balanced | HIGH | PARTIALLY ADDRESSED | Empty reaction sides were addressed; empty formula groups reopen the false-balance class (EQ-R13). |
| EQ-R03 — Invalid elements and zero coefficients accepted | HIGH | PARTIALLY ADDRESSED | Element validation and leading/group coefficient bounds improved; hydrate zero remains (EQ-R14). |
| EQ-R04 — Ionic/Unicode notation incomplete | HIGH | ADDRESSED FOR REVIEWED FORMS | Common ASCII/Unicode examples have parser coverage; broader scientific notation remains bounded by documented grammar. |
| EQ-R05 — Unresolved steps can yield observed solution | HIGH | ADDRESSED AT GRAPH-MODEL LEVEL | Aggregate status now accounts for steps/relationships; production problem-boundary classification remains open (EQ-R15). |
| EQ-R06 — Duplicate arrow registry | MEDIUM | ADDRESSED | Shared registry is used for reaction arrows. |
| EQ-R07 — LaTeX allowlist/security contract absent | MEDIUM | PARTIALLY ADDRESSED | Command allowlist and downstream KaTeX rejection evidence reported; environment structure validation remains incomplete (EQ-R18). |
| EQ-R08 — MathML can contain invalid child projection output | MEDIUM | ADDRESSED IN REVIEWED PATHS | Unsupported projection propagation and XML validation are present in reviewed code. |
| EQ-R09 — Stale renderer metadata after resource rejection | MEDIUM | ADDRESSED IN REVIEWED PATHS | Derived renderer fields are invalidated with rejected reconstruction. |
| EQ-R10 — Relationship-only provenance omitted | MEDIUM | ADDRESSED AT GRAPH-MODEL LEVEL | Step/relationship source-reference union is implemented. |
| EQ-R11 — Equation fixture includes unclassified mixed content | MEDIUM | ADDRESSED | Fixture now distinguishes equation, formula, and mixed-content records. |
| EQ-R12 — M6 source coverage not independently auditable | MEDIUM | PARTIALLY ADDRESSED | Separate coverage artifact exists; automated validation/reconciliation remains incomplete (EQ-R19). |

### New residual register

| Finding | Severity | Phase | Disposition |
|---|---|---|---|
| EQ-R13 — Empty formula groups can enter successful chemistry validation | HIGH | R1 follow-up | OPEN — BLOCKING |
| EQ-R14 — Zero hydrate multipliers accepted | HIGH | R1 follow-up | OPEN — BLOCKING |
| EQ-R15 — Problem graphs lack worked-problem boundary detection | HIGH | R2/R4 follow-up | OPEN — BLOCKING |
| EQ-R16 — Formula/ion classification uses digit heuristic | HIGH | R4 follow-up | OPEN — BLOCKING |
| EQ-R17 — Complete native-to-canonical path not proven | HIGH | R4/R6 follow-up | OPEN — BLOCKING |
| EQ-R18 — LaTeX environment pairing/nesting not validated | MEDIUM | R3 follow-up | OPEN |
| EQ-R19 — M6 fixture/coverage assertions incomplete | MEDIUM | R5 follow-up | OPEN |

## 5. Dependency-ordered residual remediation

1. **R1a — Chemistry parser closure:** EQ-R13 and EQ-R14. Close before relying on reaction-balance outcomes.
2. **R2/R4a — Worked-problem boundary semantics:** EQ-R15. Define boundaries and classification before representing page content as a solution graph.
3. **R3a — LaTeX structural validation:** EQ-R18. Close before treating the internal renderer-validation status as authoritative.
4. **R4a — Chemistry classification and production integration:** EQ-R16 and EQ-R17. Integrate only after R1 parser contracts are stable.
5. **R5a — Fixture/coverage reconciliation:** EQ-R19. Validate all fixture and source coverage claims mechanically.
6. **R6a — Exact final-HEAD qualification:** Re-run the required focused and full qualification after all residual changes; reconcile sibling consumer evidence and exact revisions.

## 6. Qualification evidence and limitations

The branch documentation reports:
- 90 chemistry/equation focused tests;
- 6 problem-graph tests;
- 31 rendering/contract tests;
- 41 production-integration tests;
- 32 fixture/source-coverage tests;
- 1,843 serial non-server tests, 9 skipped;
- 12 PostgreSQL server tests;
- 32 parallel remediation tests.

Sibling verification is also described in project documentation, including backend/API/archive, frontend, and KaTeX checks. The project ledger has differing historical summaries (including a 38-pass account and a later 52-pass/2-fail account, plus frontend caveats). These must be reconciled against exact sibling revisions and result artifacts before any all-green consumer qualification claim is made.

These are reported results. This review did not rerun them. No GitHub status/workflow entries were returned for the reviewed implementation commit; that absence is recorded as no status, not success.

## 7. Non-negotiable constraints

All remediation must preserve:
- native PDF processing independently of OCR; OCR remains deferred and downstream;
- source text, geometry, provenance, transformations, and token-disposition evidence;
- no invented coefficients, units, conditions, steps, or final answers;
- no automatic chemical balancing, autonomous solving, or silent source correction;
- extraction/reconstruction, rendering, and scientific validation as separate outcomes;
- table topology and cell/row ownership; no merging across unrelated content;
- additive canonical metadata and existing LaTeX/API consumer compatibility;
- explicit unresolved/unsupported outcomes for ambiguous or unsupported content;
- Gate F resource, completeness, archive, certification, and provenance guarantees.

## 8. Final disposition

**NOT APPROVED FOR MERGE OR FEATURE CLOSURE.**

The branch has materially improved, and several original findings are addressed. EQ-R13 through EQ-R17 remain high-severity blockers. EQ-R18 and EQ-R19 must also be closed or explicitly accepted with documented rationale before final feature closure.

This paragraph records the authorization state at the original 2026-11-30 review snapshot. The owner subsequently authorized the bounded EQB-09 follow-up; its implementation and qualification are recorded below. The follow-up does not silently close unrelated residual findings.


## EQB-09 — Independent semantic adjudication and end-to-end qualification (2026-12-18)

**Implementation HEAD:** `6e8a2a53754acf5485a21bac8f9cfa04e48c045f`  
**Focused CI:** M2 Parser Focused CI run `1811` — **passed** (run ID `50233339871`).

### Independent semantic adjudication

The expected dispositions are curated separately from parser output in `tests/unit/test_equation_production_integration.py::test_independent_semantic_adjudication_matrix`. The matrix includes compact notation and text-derived examples from the M6 ADHU equation-variation fixture.

The adjudication boundary is:

- A successful formula parse is necessary but not sufficient for chemistry classification.
- Formula evidence includes explicit charge, phase, isotope, a multi-letter element symbol in a multi-element compound, a subscript pattern across multiple elements, or hydrate components.
- A reaction arrow is not sufficient: arrows also express mappings and other mathematical relations. A reaction classification requires the arrow plus chemistry-specific evidence from at least one participant.
- Ambiguous identifiers and abstract species remain `unknown_scientific_expression`; the parser does not force a domain label merely because a formula grammar can tokenize the text.
- Native PDF spacing between coefficient, element, subscript, and group glyphs is normalized only for parsing. The original formula string remains in the parse result. Whitespace between adjacent element symbols is not silently joined.

Positive adjudication cases include balanced molecular and ionic reactions, phase annotations, no-digit ionic notation, and spaced source forms such as `2 CH 4 (g) ⇌ C 2 H 2 (g) + 3 H 2 (g)`, `CaF 2 (s) ⇌ Ca 2+ (aq) + 2 F - (aq)`, and `AgCl(s) ⇌ Ag + (aq) + Cl - (aq)`.

Negative/ambiguous cases include `CO`, `Na`, `O2`, `H2`, `C2`, `CO -> NO`, `C -> O`, `x -> y`, and the abstract reaction `aA + bB ⇌ cC + dD`. These remain generic unless additional source evidence establishes their domain meaning.

### End-to-end qualification

`tests/unit/test_equation_production_integration.py::test_native_pdf_public_path_reaches_canonical_reload` creates a controlled native PDF with PyMuPDF and exercises:

1. Native page extraction and page-evidence capture.
2. Layout-to-canonical-node emission and page/unit construction.
3. CanonicalDocument JSON serialization and reload.
4. Extraction archive write and reload.
5. Verification that chemistry classification, reaction balance status, source references, domain evidence, worked-problem graph references, ordinary equations, inline prose, and unsupported source text survive the round trip.

The test distinguishes balanced reactions from unbalanced source reactions without auto-balancing or source correction, and verifies that ambiguous mathematical arrows do not acquire chemistry profiles.

Direct parser qualification in `tests/unit/test_chemistry_profile.py` covers spaced coefficients, subscripts, nested groups, phase labels, and separated ionic charges, including a guard that `C O` is not silently converted into `CO`.

### Disposition and limits

**EQB-09 implementation and repository-local focused qualification: COMPLETE.** The result is bounded to the repository's native-PDF-to-canonical/archive path and the curated semantic adjudication set. It is not a claim that every record in the 1,986-entry M6 text fixture or every one of the 247 source PDFs has received independent semantic review. Nor does this run establish downstream database/API/frontend/renderer consumer qualification. Those remain separate integration gates; the known M6 deterministic-regeneration discrepancy remains open.

**Residual-finding reconciliation:** EQ-R16's semantic-classification ambiguity is addressed by the evidence-based classifier and independent adjudication matrix. EQ-R17 is partially addressed by the native-PDF, canonical serialization/reload, and extraction-archive round trip; downstream API/Book/frontend/renderer consumer qualification remains open. EQ-R18 and EQ-R19 are outside EQB-09 and remain open. This scoped completion does not change the overall historical **NOT APPROVED FOR FEATURE CLOSURE** disposition.
