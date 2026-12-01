# Scientific Equation Handling — Consolidated Remediation Review

**Date:** 2026-11-30  
**Repository:** `balajit/learning_platform`  
**Branch:** `feat/math-equation-handling`  
**Reviewed HEAD:** `767ca452bc71b4c7b77b03e007826a78a95742ed`  
**Base:** `25afaaf08c7d7101c750af591b6b045ae55ba023`  
**Scope:** Cumulative equation-handling implementation changes on the branch, including chemistry, physics/math reconstruction, worked-problem representation, rendering, fixtures, and qualification evidence.  
**Disposition:** NOT APPROVED FOR FEATURE CLOSURE OR MERGE — remediation and exact-HEAD qualification required.

## 1. Executive decision

The branch contains useful implementation work, but the cumulative result has correctness, integration, rendering, and evidence gaps. These issues should not be addressed as one undifferentiated cleanup. They are grouped below by dependency so that foundational semantic defects are resolved before production integration and final qualification.

The remediation order is:

1. **Phase R1 — Chemistry parser and reaction correctness**
2. **Phase R2 — Worked-problem graph integrity**
3. **Phase R3 — Shared symbol/arrow contract and rendering integrity**
4. **Phase R4 — Production-pipeline and canonical integration**
5. **Phase R5 — Fixture quality and qualification evidence**
6. **Phase R6 — Final exact-HEAD qualification and closure review**

R1–R3 establish trustworthy domain primitives and derived outputs. R4 must consume those stable contracts; it must not integrate known-invalid parsers or renderer projections. R5 then establishes that the integrated behavior is exercised by representative fixtures and auditable source coverage. R6 qualifies the exact final commit.

**Do not interpret this remediation phase numbering as a replacement for the existing M1–M6 implementation plan.** It is a dependency-ordered defect-remediation sequence for the findings in this review.

## 2. Review basis and limitations

The branch comparison against `25afaaf08c7d7101c750af591b6b045ae55ba023` reports 13 commits ahead and 0 behind. The cumulative comparison reports changes to the equation design/review documents, implementation plan and requirements, chemistry and problem-graph modules, math reconstruction and markers, tests, Adhu fixture, and M5/M6 evidence manifests.

The reviewed implementation locations include:

- `src/learning_platform/pipeline/document/chemistry_profile.py`
- `src/learning_platform/pipeline/document/problem_graph.py`
- `src/learning_platform/pipeline/document/math_helper.py`
- `src/learning_platform/pipeline/document/math_reconstruction.py`
- `src/learning_platform/pipeline/document/markers.py`
- `src/learning_platform/pipeline/document/emit.py`
- `src/learning_platform/models/document.py`
- `tests/unit/test_chemistry_profile.py`
- `tests/unit/test_problem_graph.py`
- `tests/unit/test_math_contracts.py`
- `tests/unit/test_adhu_equation_fixture.py`
- `tests/unit/fixtures/equations/adhu_equation_variations.json`
- `verification/fixtures/phase4/m5_equation_handling_20261130/m5_result_manifest.json`
- `verification/fixtures/phase4/m6_adhu_equation_fixture_20261130/m6_result_manifest.json`

This is a source review of the branch at the stated HEAD. Test totals and phase outcomes below are identified as reported evidence where applicable; this review did not independently execute the test suite. No production changes are authorized by this document.

## 3. Dependency overview

```text
R1 Chemistry parser and reaction correctness
    | formula grammar, valid species, complete reaction sides,
    | charge/isotope/subscript notation, balance preconditions
    v
R3 Shared symbol/arrow contract and rendering integrity
    | one registry; safe and internally consistent derived projections
    |
R2 Worked-problem graph integrity
    | truthful solution status and complete graph provenance
    |
    +---------------------------+
                                v
R4 Production pipeline and canonical integration
    | classification -> domain interpretation -> emission
    | -> canonical model -> archive/reload -> consumers
                                |
                                v
R5 Fixture quality and qualification evidence
    | equation/mixed-content classification and source coverage
                                |
                                v
R6 Exact-HEAD qualification and closure review
```

R1, R2, and R3 can be implemented as bounded, independently testable foundations. R4 depends on their contracts. R5 depends on the actual integrated behavior and must not be treated as a substitute for R4. R6 is only meaningful after all preceding phases are closed.

## 4. Phase R1 — Chemistry parser and reaction correctness

**Priority:** BLOCKING  
**Objective:** Ensure that chemistry parsing and validation cannot accept malformed or chemically invalid structures as successfully parsed or balanced.

### R1.1 — Empty chemical reactions can be reported as valid

**Finding:** EQ-R02  
**Severity:** HIGH — correctness defect  
**File:** `src/learning_platform/pipeline/document/chemistry_profile.py`  
**Relevant functions:** `parse_reaction()`, `validate_reaction()` (approximately lines 209–249 and 251 onward at review HEAD).

The parser does not require at least one reactant and one product. An arrow-only input such as `→` can produce empty participant collections. The balance validator can then compare two empty atom counters and zero charges, allowing an empty reaction to receive a valid balance outcome. A reaction with only one populated side has the same class of defect.

**Required changes:**
- Require at least one nonempty participant on both sides for a parsed reaction.
- Reject empty participants and malformed separators.
- Distinguish malformed input from an indeterminate validation result.
- Never return a valid atom/charge-balance result for an empty or incomplete reaction.
- Preserve the original source text and diagnostic evidence.

**Required tests:**
- `→`
- `H2 →`
- `→ H2`
- `H2 + → O2`
- `H2 → + O2`
- repeated arrows and empty intermediate participant segments
- valid balanced and unbalanced reactions to ensure no regression

**Acceptance:** Every parsed reaction has at least one valid participant on each side. Invalid/incomplete reactions cannot receive `valid` balance status.

### R1.2 — Invalid element symbols are accepted

**Finding:** EQ-R03  
**Severity:** HIGH — correctness defect  
**File:** `src/learning_platform/pipeline/document/chemistry_profile.py`  
**Relevant function:** `_FormulaParser.sequence()` (approximately lines 124–150).

The parser accepts uppercase-plus-optional-lowercase symbol shapes without validating them against a periodic-table symbol set. A fabricated symbol such as `Xx` can therefore be represented as a parsed element and participate in reaction validation.

**Required changes:**
- Validate element symbols against an authoritative, versioned periodic-table symbol set.
- Define explicit treatment for any supported temporary, historical, or domain-specific symbols rather than accepting arbitrary letter pairs.
- Keep case sensitivity: `Co` and `CO` must remain distinct source interpretations.
- Preserve invalid source strings with an unresolved/invalid-formula diagnostic.

**Required tests:** Valid one- and two-letter element symbols; invalid symbols; case-sensitive near-collisions; nested groups containing invalid symbols; invalid symbols in reaction participants.

**Acceptance:** No unrecognized element symbol can enter a successfully parsed formula or a successful balance calculation.

### R1.3 — Zero and invalid coefficients are accepted

**Finding:** EQ-R03  
**Severity:** HIGH — correctness defect  
**File:** `src/learning_platform/pipeline/document/chemistry_profile.py`  
**Relevant definitions:** `_COEFFICIENT_RE`, `_parse_count()`, `parse_formula()`.

The positive-count check in `_parse_count()` does not protect leading stoichiometric coefficients or hydrate coefficients. The coefficient regular expression accepts zero, and those values can flow into formula totals.

**Required changes:**
- Enforce strictly positive stoichiometric, hydrate, and group multipliers.
- Define handling for leading zeros and numeric overflow/maximum supported magnitude.
- Do not silently coerce invalid coefficients to one.
- Preserve malformed source and emit explicit diagnostics.

**Required tests:** `0H2O`, `0H2O·H2O`, zero group multipliers, leading-zero cases, very large counts, and valid positive coefficients.

**Acceptance:** Every parsed multiplier is a positive bounded integer; invalid values cannot be treated as a valid formula.

### R1.4 — Common ionic and Unicode chemical notation is incomplete

**Finding:** EQ-R04  
**Severity:** HIGH — domain coverage  
**File:** `src/learning_platform/pipeline/document/chemistry_profile.py`  
**Relevant definitions:** `_CHARGE_RE`, `_parse_count()`, `parse_formula()` (approximately lines 103–204).

The current grammar recognizes a limited caret-based charge representation and standalone superscript plus/minus. It does not adequately parse common plain ASCII ionic signs, Unicode subscript digits, or Unicode superscript charge magnitudes.

Representative cases requiring explicit behavior include:

- `Na+`
- `Fe3+`
- `NH4+`
- `SO₄²⁻`
- `NH₄⁺`
- `Fe³⁺`
- isotope notation represented with Unicode superscripts

**Required changes:**
- Define a documented normalization and lexical contract for Unicode subscript and superscript digits, charge signs, and isotope notation.
- Retain the exact original source representation and source geometry/script evidence.
- Do not normalize ambiguous typography into a guessed chemical meaning.
- Distinguish baseline arithmetic signs from ionic charge signs using source-backed structure and context.
- Explicitly mark unsupported or ambiguous cases unresolved.

**Required tests:** Each ASCII and Unicode form above, nested polyatomic ions, charge magnitudes, isotope notation, and ambiguous baseline/superscript placement.

**Acceptance:** Supported forms parse deterministically and retain original source evidence; unsupported or ambiguous forms remain unresolved rather than being misinterpreted.

### R1 exit criteria

- All R1 defects have regression tests.
- Formula and reaction parsers reject malformed structures without losing source text.
- Balance validation is only run on structurally valid reactions.
- Atom and charge validation remains separate from extraction/reconstruction status.
- No auto-balancing, coefficient inference, or source correction is introduced.

**Dependency:** R1 must be complete before chemistry interpretation is wired into the production pipeline in R4.

## 5. Phase R2 — Worked-problem graph integrity

**Priority:** BLOCKING for worked-problem claims  
**Objective:** Ensure graph-level status and provenance faithfully describe the represented source steps and relationships.

### R2.1 — Unresolved steps can produce an overall observed solution

**Finding:** EQ-R05  
**Severity:** HIGH — correctness defect  
**File:** `src/learning_platform/pipeline/document/problem_graph.py`  
**Relevant function:** `build_problem_solution()` (approximately lines 161–186).

The current solution status calculation is based on relationship statuses and does not adequately inspect step statuses. An unresolved step with no relationships can therefore coexist with an overall `observed` solution status. The existing partial/multiple-path test constructs an unresolved step but does not assert the overall status.

**Required changes:**
- Define explicit solution-level status precedence over both step and relationship statuses.
- An unresolved step must prevent a fully observed solution status.
- An unresolved relationship must prevent a fully observed solution status.
- Define empty graph, missing target, partial solution, multiple path, and incomplete final-answer semantics.
- Preserve the status through dictionary/JSON serialization and reload.

**Required tests:**
- observed steps + observed relationships
- unresolved step + no relationships
- unresolved step + observed relationships
- observed steps + unresolved relationship
- partial and multiple-path solution
- empty solution
- missing relationship endpoints
- round-trip preservation of each status

**Acceptance:** Overall status cannot claim `observed` when any required step or relationship is unresolved or incomplete.

### R2.2 — Graph-level provenance omits relationship-only evidence

**Finding:** EQ-R10  
**Severity:** MEDIUM — provenance integrity  
**File:** `src/learning_platform/pipeline/document/problem_graph.py`  
**Relevant function:** `ProblemSolution.__post_init__()`.

The solution-level `source_references` are derived from step references. References attached only to relationships are not included in the graph-level reference set. Relationship evidence can therefore be omitted from the aggregate provenance.

**Required changes:**
- Define whether graph-level provenance is the union of step and relationship references.
- Include relationship-only references when the contract says they support graph relationships.
- Preserve stable ordering and deduplicate without discarding evidence.
- Validate relationship endpoints and ensure relationship evidence is not silently detached.

**Required tests:** Relationship-only reference, duplicate references, stable ordering, missing endpoints, and serialization round-trip.

**Acceptance:** Every source reference supporting a step or relationship is represented in the graph-level provenance according to the documented contract.

### R2 exit criteria

- Solution status is a truthful aggregate of step and relationship status.
- Graph provenance includes all evidence required by the graph contract.
- Partial, unresolved, and multiple-path solutions remain representable.
- No autonomous solving, inferred missing edges, or fabricated intermediate steps.

**Dependency:** R2 must be complete before R4 integrates problem graphs into canonical documents or downstream consumers.

## 6. Phase R3 — Shared symbol/arrow contract and rendering integrity

**Priority:** BLOCKING for trustworthy equation projections  
**Objective:** Establish one authoritative symbol contract and ensure invalid/unsupported render projections cannot be presented as successful outputs.

### R3.1 — Chemistry arrows have a second source of truth

**Finding:** EQ-R06  
**Severity:** MEDIUM — architecture/consistency  
**Files:** `src/learning_platform/pipeline/document/chemistry_profile.py`; `src/learning_platform/pipeline/document/math_helper.py`; `src/learning_platform/pipeline/document/markers.py`.

The chemistry parser defines a private `_ARROWS` collection while the generic math subsystem maintains a symbol registry. This duplicates the definition of supported reaction arrows and creates a drift risk between display admission, tokenization, parsing, rendering, and chemistry interpretation.

**Required changes:**
- Establish one authoritative, versioned symbol/operator registry.
- Have display admission, tokenization, parser, renderer, and chemistry reaction parsing consume that contract.
- Include Unicode and multi-codepoint variants with explicit support status and projection mapping.
- Ensure unsupported arrows remain source-preserved and diagnosed.

**Required tests:** A registry-driven matrix that exercises each supported arrow through admission, tokenization, generic reconstruction, chemistry reaction parsing, and rendering.

**Acceptance:** No independent reaction-arrow allowlist remains that can drift from the authoritative registry.

### R3.2 — LaTeX validation does not enforce the stated command safety contract

**Finding:** EQ-R07  
**Severity:** MEDIUM — security boundary not established  
**File:** `src/learning_platform/pipeline/document/math_reconstruction.py`  
**Relevant function:** `validate_latex_projection()` (approximately lines 99–115).

The current validation checks brace balance and control characters, but does not establish the allowlisted-command contract described in the design. Command strings such as `\\input{...}` can pass these structural checks. This is not, by itself, proof of exploitability; actual risk depends on the downstream renderer and its configuration.

**Required changes:**
- Define an explicit allowlist of supported generated LaTeX commands and environments.
- Reject or explicitly classify unsupported commands and macro constructs.
- Verify the actual downstream renderer configuration and whether it executes or expands untrusted TeX.
- Preserve source text when a safe projection is unavailable.
- Do not introduce shell-based TeX compilation into extraction.

**Required tests:** Disallowed file/input commands, macro definitions, nested commands, unknown commands, malformed environments, valid generated output, and renderer configuration behavior.

**Acceptance:** Generated LaTeX is checked against a documented allowlist and the real renderer boundary is verified; unsupported commands cannot be marked as safely rendered.

### R3.3 — MathML projection can emit invalid output

**Finding:** EQ-R08  
**Severity:** MEDIUM — output integrity  
**File:** `src/learning_platform/pipeline/document/math_reconstruction.py`  
**Relevant function:** `project_mathml()` (approximately lines 117 onward).

Some projection branches interpolate child projection results without verifying that all children were successfully projected. If an unsupported child returns `None`, the parent can embed the literal `None` string in the generated MathML.

**Required changes:**
- Propagate unsupported child projections as an unsupported parent projection.
- Never serialize Python `None` as MathML content.
- Validate the completed output as well-formed XML.
- Keep MathML support bounded to explicitly supported generic nodes; do not claim parity for unsupported nodes.

**Required tests:** Nested unsupported nodes under fractions, scripts, roots, vectors, relations, and compound expressions; XML parsing of every successful projection.

**Acceptance:** Every non-null MathML projection is well-formed XML and contains no placeholder/null child output. Unsupported subtrees yield an explicit unavailable/unsupported projection.

### R3.4 — Resource rejection leaves stale renderer-derived fields

**Finding:** EQ-R09  
**Severity:** MEDIUM — status consistency  
**File:** `src/learning_platform/pipeline/document/math_reconstruction.py`  
**Relevant location:** resource-failure handling around lines 580–590.

When a final render-resource check rejects a reconstruction, the code clears the node and LaTeX, but does not consistently invalidate previously derived MathML projection and renderer-validation metadata. The result can therefore contain stale derived outputs after the source structure has been rejected.

**Required changes:**
- Define atomic lifecycle/invalidation rules for all renderer-derived fields.
- When the node is invalidated, clear or explicitly invalidate LaTeX, MathML, renderer validation, and renderer status consistently.
- Ensure reconstruction status cannot be upgraded by the presence of a derived projection.
- Preserve diagnostics explaining the resource rejection.

**Required tests:** Resource-limit failure after projection generation; assert every derived field and status; verify deterministic serialization of the rejected result.

**Acceptance:** No renderer-derived output remains presented as valid after its underlying reconstruction has been invalidated.

### R3 exit criteria

- One registry governs symbol and arrow support across all relevant stages.
- LaTeX command safety is explicit and tied to the actual renderer.
- Every non-null MathML projection is valid XML.
- Renderer outputs and statuses are invalidated consistently.
- Source text and provenance remain available for unsupported or rejected output.

**Dependency:** R3 must be complete before R4 wires domain projections into canonical outputs.

## 7. Phase R4 — Production-pipeline and canonical integration

**Priority:** BLOCKING — feature-level integration  
**Objective:** Demonstrate that the new domain models are actually produced and retained by the native document pipeline, rather than existing only as independently tested modules.

### R4.1 — Chemistry and worked-problem capabilities are not integrated into the production pipeline

**Finding:** EQ-R01  
**Severity:** HIGH — feature integration gap  
**Files include:**
- `src/learning_platform/pipeline/document/chemistry_profile.py`
- `src/learning_platform/pipeline/document/problem_graph.py`
- `src/learning_platform/pipeline/document/math_reconstruction.py`
- `src/learning_platform/pipeline/document/emit.py`
- `src/learning_platform/models/document.py`

The reviewed production reconstruction path invokes generic `reconstruct_equation()`, but does not invoke the new chemistry parsing/validation or problem-graph construction functions. The reconstruction result retains its default `unknown_scientific_expression` classification unless explicitly populated. The canonical model and emission path do not demonstrate typed chemistry reaction/formula or worked-problem graph output.

The implementation plan also describes canonical/API persistence integration as unchanged. Consequently, passing unit tests for standalone domain modules does not prove that processing a PDF produces these domain representations.

**Required changes:**
1. Trace the real production path from native capture through equation admission, segmentation, resolution, reconstruction, domain interpretation, emission, canonical model, archive/reload, and consumers.
2. Define the explicit domain-classification contract and evidence. Classification must be conservative and reversible; it must not silently infer unsupported semantics.
3. Integrate chemistry formula/reaction interpretation using the R1 grammar and R3 registry.
4. Integrate worked-problem graph construction using the R2 status and provenance contracts. Link steps only where source-backed relationships exist.
5. Define canonical structured fields or a versioned metadata contract. Keep existing LaTeX, MathML, labels, block flags, and metadata consumers compatible.
6. Preserve source text, token dispositions, geometry, source references, transformations, diagnostics, and ownership.
7. Verify table cells and mixed prose/equation runs without crossing row, cell, table, or unrelated block boundaries.
8. Demonstrate archive/reload and downstream API/presentation/search/enrichment compatibility.
9. Ensure enrichment adds annotations/links and does not mutate source equations.

**Required production-path tests:**
- A chemical formula that remains a formula/value, not an invented display reaction.
- A forward reaction and reversible/equilibrium reaction.
- Balanced and unbalanced reactions, with extraction status separate from balance status.
- A mixed prose/reaction paragraph with ordered runs.
- A table cell containing formula/reaction content with ownership retained.
- A worked problem with prompt, prose, equations, substitutions, intermediate results, and final answer where explicitly present.
- A partial/incomplete worked problem whose missing relationships remain unresolved.
- Archive/reload and canonical/API serialization for each supported typed structure.
- Unsupported/ambiguous input remains source-preserved and explicitly unresolved.

**Acceptance:**
- Tests demonstrate the new domain structures are created by the actual production pipeline.
- The structures survive canonical emission, persistence/archive, reload, and applicable consumers.
- Every domain classification and relationship has source-backed evidence.
- Existing generic math and LaTeX consumers remain compatible.
- No source correction, auto-balancing, autonomous solving, or OCR dependency is introduced.

**Dependencies:** R1, R2, and R3 must be closed before R4 is accepted.

## 8. Phase R5 — Fixture quality and source-coverage evidence

**Priority:** HIGH — qualification integrity  
**Objective:** Make the real-document fixture and its capture evidence support the claims made by the fixture contract and M6 manifest.

### R5.1 — The Adhu equation fixture includes mixed equation/prose fragments under an equation-variation contract

**Finding:** EQ-R11  
**Severity:** MEDIUM — fixture contract mismatch  
**Files:**
- `tests/unit/fixtures/equations/adhu_equation_variations.json`
- `tests/unit/test_adhu_equation_fixture.py`

Some fixture records contain equation text followed by explanatory prose, for example:

- `(1.6 m/s) = 0.8 N∙s to the right. The cart came`
- `(10 N)(30 cm) = 300 N∙cm clockwise; the left`

Mixed content is useful test material, but it is not equivalent to an equation-only variation. The current test checks aggregate record count, allowed container names, exact field keys, and nonempty text. It does not establish that every record is an equation/formula, verify uniqueness, or assert all per-container counts and mixed-content classification.

**Required changes:**
- Either separate equation-only and mixed-content records, or explicitly broaden the fixture contract to include mixed content.
- If mixed content is retained, add a record classification that distinguishes equation/formula from mixed prose/equation content while preserving the required container ownership.
- Add checks for duplicate records and deterministic fixture generation.
- Assert all expected container counts, including `flow_equation`, against the committed manifest.
- Keep the fixture free of prohibited source paths, page numbers, and hashes as required by the M6 scope.

**Required tests:** Equation-only record, mixed-content record, duplicate detection, invalid/unknown classification, container count reconciliation, JSON determinism, and exact allowed field schema.

**Acceptance:** The fixture schema accurately describes every record and its test enforces the complete declared contract.

### R5.2 — M6 source coverage is not independently demonstrated by the fixture manifest

**Finding:** EQ-R12  
**Severity:** MEDIUM — qualification evidence  
**File:** `verification/fixtures/phase4/m6_adhu_equation_fixture_20261130/m6_result_manifest.json`.

The manifest reports 247 PDFs scanned and aggregate record/container counts. The equation fixture intentionally excludes source paths and hashes, which is consistent with the stated fixture constraint. However, the aggregate manifest alone does not provide independently auditable evidence that all 247 inputs were processed and reconciled.

**Required changes:**
- Produce a separate, appropriately scoped source-coverage record.
- Reconcile the number of discovered PDFs, attempted PDFs, successfully processed PDFs, failed PDFs, and skipped PDFs.
- Record per-input processing outcomes in the separate coverage artifact, subject to the owner's source-identifier/privacy constraints.
- Reconcile aggregate extracted record counts with the fixture and container totals.
- Do not put prohibited source paths, page numbers, or hashes into the equation fixture itself.
- Document any unreadable, encrypted, unsupported, or failed source inputs rather than counting them as successfully scanned.

**Required tests/checks:** Manifest schema validation, count reconciliation, missing/duplicate input detection, failed/skipped input accounting, and deterministic aggregate generation.

**Acceptance:** The coverage evidence supports the stated total and makes omissions/failures visible without violating the fixture's data constraints.

### R5 exit criteria

- Fixture records have accurate content classifications and container ownership.
- Fixture generation is deterministic and duplicate-aware.
- Manifest counts reconcile exactly with the committed fixture.
- Source coverage and failure accounting are independently auditable.
- M6 claims do not exceed the evidence actually recorded.

**Dependency:** R5 must validate the integrated R4 behavior; fixture-only success cannot substitute for production-path integration.

## 9. Phase R6 — Exact-HEAD qualification and closure review

**Priority:** BLOCKING — final acceptance  
**Objective:** Establish that all remediation and integration changes are qualified at one exact, committed HEAD.

### Evidence currently reported

The M5 manifest reports qualification at commit `4a3391365e3fe804951f234b96dfaf03e6539249`, including:

- targeted serial: 160 passed
- PostgreSQL server: 12 passed
- parallel subset: 53 passed
- full non-server serial: 1,834 passed, 9 skipped

The M6 manifest reports 24 passing tests. These are reported manifest values, not independently rerun results in this review. M5's reported qualification commit is earlier than the reviewed HEAD `767ca452bc71b4c7b77b03e007826a78a95742ed`. The retrieved GitHub commit status and workflow-run queries returned no reported status entries/runs for the reviewed HEAD.

### Required changes and evidence

1. Close R1–R5 with commit references and finding-by-finding evidence.
2. Run focused regression tests for each remediation phase.
3. Run the required repository qualification, including server/database-dependent tests under the documented environment.
4. Run serial qualification as the primary evidence; use parallel execution only as supplementary evidence where authorized.
5. Record exact commands, environment, branch, HEAD, test counts, skips, failures, warnings, and any known limitations.
6. Ensure all qualification evidence refers to the exact final committed HEAD.
7. Reconcile the M1–M6 implementation plan, requirements, findings ledger, and recommendations ledger with actual implementation and qualification status.
8. Do not label a phase complete based only on helper-unit tests if production-path acceptance criteria remain unmet.

### R6 exit criteria

- No unresolved HIGH finding remains.
- All MEDIUM findings are closed or explicitly accepted by the owner with rationale and bounded residual risk.
- Production-path, canonical, archive/reload, and consumer tests pass for the claimed feature scope.
- Qualification manifests are exact-HEAD and reproducible.
- Documentation accurately distinguishes implemented, integrated, qualified, deferred, and unsupported capabilities.
- Final disposition is explicitly recorded as APPROVED, APPROVED WITH BOUNDED EXCEPTIONS, or NOT APPROVED.

## 10. Consolidated finding register

| Finding | Severity | Phase | Blocking dependency / reason |
|---|---|---|---|
| EQ-R01 — Domain modules not integrated into production/canonical pipeline | HIGH | R4 | Depends on stable R1–R3 contracts |
| EQ-R02 — Empty reactions can validate as balanced | HIGH | R1 | Must prevent false scientific validation |
| EQ-R03 — Invalid elements and zero coefficients accepted | HIGH | R1 | Must establish formula validity |
| EQ-R04 — Ionic/Unicode notation incomplete | HIGH | R1 | Required for common chemistry notation |
| EQ-R05 — Unresolved steps can yield observed solution | HIGH | R2 | Must establish truthful graph status |
| EQ-R06 — Duplicate arrow registry | MEDIUM | R3 | Must unify admission, parsing, and rendering |
| EQ-R07 — LaTeX allowlist/security contract absent | MEDIUM | R3 | Must establish safe projection boundary |
| EQ-R08 — MathML can contain invalid child projection output | MEDIUM | R3 | Must guarantee output integrity |
| EQ-R09 — Stale renderer metadata after resource rejection | MEDIUM | R3 | Must keep status and projections consistent |
| EQ-R10 — Relationship-only provenance omitted | MEDIUM | R2 | Must preserve graph evidence |
| EQ-R11 — Equation fixture includes unclassified mixed content | MEDIUM | R5 | Fixture contract and assertions need reconciliation |
| EQ-R12 — M6 source coverage not independently auditable | MEDIUM | R5 | Aggregate claim needs auditable coverage evidence |

## 11. Global non-negotiable constraints

All remediation phases must preserve these constraints:

- Native PDF extraction must complete independently of OCR. OCR remains deferred, downstream, and separately gated.
- Source text, geometry, provenance, transformations, and token disposition evidence must not be silently discarded.
- Do not invent symbols, coefficients, units, conditions, intermediate steps, or final answers.
- Do not auto-balance chemical reactions or autonomously solve worked problems.
- Do not silently correct source equations, even when they are scientifically invalid.
- Keep extraction/reconstruction, rendering, and scientific validation as separate outcomes.
- Preserve table topology and cell/row ownership. Never merge across cells, rows, tables, or unrelated blocks to force a parse.
- Preserve existing LaTeX and canonical consumer compatibility while introducing typed representations additively.
- Keep unsupported and ambiguous constructs source-preserved with explicit unresolved/unsupported diagnostics.
- Do not introduce unapproved dependencies, migrations, external service requirements, or unrelated refactoring.
- Do not weaken Gate F resource, completeness, archive, certification, or provenance guarantees.

## 12. Authorization boundary

This document records review findings and a dependency-ordered remediation plan. It does not itself authorize implementation, test execution, commits, pushes, migrations, dependency changes, or branch operations.

Implementation should proceed one bounded remediation phase at a time, with the phase's scope and acceptance criteria reviewed before the next dependent phase begins. Any change that expands scope or alters the global constraints requires explicit owner approval.

## 13. Final review disposition

**NOT APPROVED FOR FEATURE CLOSURE OR MERGE.**

The implementation should be retained as a remediation baseline, not represented as complete scientific equation handling. Re-review is required after R1–R6 evidence is available at the exact final HEAD.
