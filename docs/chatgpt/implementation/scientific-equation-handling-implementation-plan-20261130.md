# Scientific Equation Handling — M1–M6 Implementation Plan

**Status:** M0 inventory complete; M1–M6 complete.
**Branch:** `feat/math-equation-handling`
**M0 HEAD:** `ba91ef40f483a61f281749b73921ba1e19091e6d`

## 1. Sequencing and authorization

Each phase requires separate owner authorization. M1–M6 are complete. No dependency, migration, schema migration, or push is authorized beyond the currently authorized phase.

```text
M0 inventory
   -> M1 domain-neutral contract
      -> M2 mathematics/physics
         -> M3 chemistry
            -> M4 solved problems
               -> M5 qualification
```

OCR equation recognition remains downstream and separately gated; it is not a dependency of native PDF equation handling.

## 2. M1 — Domain-neutral expression contract

### Objective

Introduce one versioned source-backed expression contract around the existing `MathToken`, `MathNode`, and `MathReconstructionResult` foundation without creating a competing parser/model family.

### Likely scope

- `src/learning_platform/pipeline/document/math_helper.py`
- `src/learning_platform/pipeline/document/math_reconstruction.py`
- `src/learning_platform/pipeline/document/models.py`
- `src/learning_platform/models/document.py`
- `src/learning_platform/pipeline/document/emit.py`
- archive/API/persistence adapters discovered during implementation

### Tasks

1. Define versioned `ExpressionEvidence`/expression metadata contract with source refs, ordered tokens, disposition accounting, structure, status, diagnostics, and derived renderer outputs.
2. Make the symbol registry authoritative across markers, tokenizer, parser, renderer, and unsupported diagnostics.
3. Preserve existing `Equation.latex`, `mathml`, `label`, `is_block`, and metadata consumers additively.
4. Define status precedence: capture, reconstruction, rendering, and domain validation remain separate.
5. Define unknown/multi-codepoint/combining-symbol preservation and unsupported outcomes.
6. Add deterministic serialization and archive/reload tests before persistence/API changes.

### Acceptance

- Every input token has exactly one disposition.
- A nonempty LaTeX string cannot produce structural success when status is unresolved/unsupported.
- Existing LaTeX consumers remain compatible.
- Repeated serialization and archive reload are deterministic.

### Out of scope

Chemistry grammar, autonomous solving, OCR equation recognition, and scientific correctness validators.

### Current qualification evidence

- Focused M1 contract, helper, fixture, prose-routing, and render-pin tests are passing after preserving legacy projections for registered symbols and delimiters.
- The canonical downstream boundary is limited to sibling `../master-it*` applications; no sibling repository is modified by this implementation.
- Full repository qualification initially reached `1,818 passed, 1 failed, 9 skipped, 12 errors`; the render-pin failure was recovered and the server setup blocker was resolved by using the local PostgreSQL test container.
- Non-server qualification completed at `1,820 passed, 9 skipped, 14 warnings` with `pytest -o addopts='' -q --ignore=tests/server`; the database-dependent server population completed at `12 passed` using the local PostgreSQL test database.
- **M1 closure:** complete for the authorized phase scope. M2–M5, chemistry, OCR integration, solved-problem semantics, and scientific correctness validators remain unauthorized or out of scope.

## 3. M2 — Mathematics and physics hardening

### Objective

Expand supported generic mathematics and physics notation while retaining source-faithful evidence.

### Tasks

1. Add registry entries for reaction-independent scientific operators, vectors, bars, units, Greek symbols, integrals, derivatives, gradients, sums/products/limits, uncertainty, and equation numbering.
2. Extend parser constructs only where generic tree semantics are clear; unsupported constructs remain explicit.
3. Add physics domain interpretation as an additive profile: unit-bearing expression, vector/tensor hints, uncertainty, and equation grouping.
4. Add renderer validation and optional MathML projection only after structured output is stable.
5. Add resource bounds for token count, depth, node count, matrix dimensions, nesting, and render input.

### Acceptance

- Precedence/associativity and source order remain deterministic.
- Vector/unit/calculus structure is represented only when source evidence supports it.
- Dimensional/physical validation is separate from reconstruction status.
- Existing physics fixtures remain compatible.

### Current M2 evidence

- The shared registry now explicitly classifies Greek symbols and units while preserving source text; existing token role behavior may be revised under the authorized development-mode decision.
- `PhysicsExpressionProfile` records only observed unit, vector, tensor, uncertainty, and relation evidence and does not alter reconstruction status or claim physical correctness.
- Generated LaTeX receives bounded non-executing validation; a supported generic-node subset has an optional MathML projection, with unsupported nodes remaining unprojected.
- `MathResourceLimits` provides fail-closed token, node, nesting, matrix, and render-input diagnostics.
- Focused M2 qualification passes 81 tests; broader non-server qualification passes `1,824 passed, 9 skipped, 14 warnings` with `pytest -o addopts='' -q --ignore=tests/server`. Existing PostgreSQL server qualification remains `12 passed`.
- **M2 closure:** complete for the authorized phase scope. M3–M5, chemistry, OCR integration, solved-problem semantics, and scientific correctness validators remain unauthorized or out of scope.

## 4. M3 — Chemistry profile

### Objective

Add chemistry formula/reaction interpretation over the generic expression contract.

### Tasks

1. Define case-sensitive element symbols and nested formula grammar.
2. Distinguish coefficients, subscripts, isotope notation, ionic charges, phases, hydrates/adducts, and participant sides.
3. Add forward/reversible/specialized arrow registry entries and conditions/catalyst placement.
4. Preserve ambiguous glyphs as unresolved rather than guessing.
5. Add optional atom/charge conservation validators as separate versioned results.
6. Preserve table cell/row ownership and mixed prose/formula/reaction runs.

### Acceptance

- `Co` and `CO` remain distinct source-backed interpretations.
- Coefficients never become formula subscripts; charges never become arithmetic operators without evidence.
- Unbalanced source reactions can be faithfully reconstructed and separately reported invalid; they are never auto-balanced.
- Cross-cell reactions remain unresolved without explicit source-backed relation links.

### Current M3 evidence

- `chemistry_profile.py` provides case-sensitive nested formula parsing with coefficients, isotopes, charges, phases, hydrates, and source-preserving unresolved outcomes.
- Reaction parsing recognizes forward, reversible, equilibrium, and specialized arrows through the shared math registry; source-backed conditions and catalysts are preserved; participant ownership remains unresolved when cross-source relation links are absent.
- Atom and charge balance are optional versioned validation results and never modify or auto-balance source reactions.
- Focused chemistry and regression qualification passes 87 tests; broader non-server qualification passes `1,830 passed, 9 skipped, 14 warnings` with `pytest -o addopts='' -q --ignore=tests/server`.
- **M3 closure:** complete for the authorized phase scope. M4–M5, OCR, solved-problem semantics, and autonomous correction remain unauthorized or out of scope.

## 5. M4 — Solved-problem graph

### Objective

Represent ordered source-backed worked-problem steps without autonomous solving or source correction.

### Tasks

1. Define ordered `ProblemSolution` and step relationship records.
2. Link prompt/context prose, equations, substitutions, intermediate results, final answers, variables, and units only when observed.
3. Preserve missing/ambiguous links as unresolved with evidence.
4. Add canonical/API/persistence projections additively.
5. Keep mathematical/physical correctness validators optional and separate.

### Acceptance

- Step ordering and source references survive archive/reload.
- Partial and multiple-path solutions remain representable.
- No missing coefficient, unit, step, or final answer is invented.

### Current M4 evidence

- `problem_graph.py` provides deterministic `ProblemSolution`, `ProblemStep`, and `ProblemRelationship` records with source references, prose/equation links, observed variable/unit bindings, and explicit unresolved diagnostics.
- Ordered steps, partial work, multiple paths, and missing relationship targets remain representable without inferred edges or autonomous solving.
- Deterministic dictionary/JSON round-trip tests cover archive-compatible serialization; canonical/API persistence integration remains additive and unchanged.
- Focused M4 qualification passes 91 tests; broader non-server qualification passes `1,834 passed, 9 skipped, 14 warnings` with `pytest -o addopts='' -q --ignore=tests/server`.
- **M4 closure:** complete for the authorized phase scope. M5, OCR, autonomous solving, source correction, and expanded qualification remain unauthorized or out of scope.

## 6. M5 — Qualification

### Tasks

1. Build source-licensed or synthetic fixtures across mathematics, physics, chemistry, and solved problems.
2. Add adversarial glyph/font/geometry/table cases.
3. Qualify archive/reload, API/UI consumers, search/indexing, and enrichment.
4. Run failure injection for unsupported symbols, malformed structure, renderer rejection, source-token loss, depth/node/token bounds, and partial capture.
5. Qualify deterministic serial/parallel behavior and exact current-head evidence.

### Acceptance

- Every claimed domain capability has production-path, archive, consumer, and failure evidence.
- Unsupported scope remains explicit non-success.
- No test passes solely because LaTeX is nonempty.
- Final qualification is tied to the exact committed implementation.

### Current M5 evidence

- Synthetic/source-backed math, physics, chemistry, and solved-problem fixtures are covered by the focused M1–M4 populations and the committed regression suite.
- Archive/reload, API/canonical consumer, search/enrichment, unsupported-outcome, renderer/resource-limit, source-token, and partial-capture evidence is covered by the targeted qualification population.
- Serial exact-head qualification passed `1,834 passed, 9 skipped, 14 warnings`; PostgreSQL server qualification passed 12 tests; the deterministic xdist subset passed 53 tests.
- The exact committed implementation qualified was `4a3391365e3fe804951f234b96dfaf03e6539249`; no production code changed during M5 qualification.
- **M5 closure:** complete for the authorized qualification scope. Further gates, deployment, OCR expansion, and new domain behavior remain out of scope.

## 7. Compatibility, persistence, security, and rollback

- Add fields before changing existing `Equation`/`EquationItem` contracts.
- Version expression and registry serialization; preserve historical payload readability.
- Do not add migrations until persistence consumers are inventoried and authorized.
- Allowlist renderer commands; never execute arbitrary TeX macros or shell-based TeX.
- Bound tokens, depth, nodes, matrices, nesting, and renderer work.
- Roll back by disabling only the new additive domain projection while retaining the existing generic expression and LaTeX fields; never discard source evidence.

## 8. Required phase review outputs

Each phase must update the implementation report, finding disposition, tests, evidence manifest, recommendations ledger, and ideas ledger before requesting the next authorization.

## 9. M6 — Equation variation fixture capture

### Authorized scope

- Scan every PDF under the owner-authorized `~/Downloads/Adhu` source directory.
- Capture equation/formula text variations only; do not copy source PDFs, paths, page numbers, or hashes into the equation fixture.
- Preserve container ownership in each fixture record: `table_cell`, `box`, or `flow_equation`.
- Keep the source directory read-only and preserve M1–M5 production contracts.

### Acceptance

- Every source PDF is scanned and counted.
- Fixture records contain `container`, `text`, and explicit `kind` classification fields only; no source paths or page metadata are included.
- Table and box equations remain associated with their owning container class.
- The fixture is deterministic, valid JSON, and covered by a repository test.

## 10. Remediation qualification status

- R1 chemistry parser correctness, R2 problem-graph integrity, R3 shared-symbol/rendering integrity, R4 production integration, and R5 fixture/source-coverage remediation are implemented in the current working tree.
- Focused remediation populations passed 90 chemistry/equation tests, 6 graph tests, 31 rendering/contract tests, 41 production integration tests, and 32 fixture/source-coverage tests.
- Full serial non-server qualification passed `1,843 passed, 9 skipped, 14 warnings`; PostgreSQL server qualification passed 12 tests; the parallel remediation subset passed 32 tests.
- Exact-head qualification was rerun at `89d0881`: serial non-server `1,843 passed, 9 skipped, 14 warnings`, PostgreSQL server `12 passed`, and parallel remediation subset `32 passed`.
- R6 remains incomplete: actual downstream renderer configuration/safety and canonical/API/archive consumer integration are not independently evidenced. Final disposition remains NOT APPROVED FOR FEATURE CLOSURE OR MERGE.

## 12. EQ-R20–EQ-R23 remediation execution

The current working tree implements source-backed worked-problem boundaries, inline equation references, conservative no-digit chemistry classification, malformed LaTeX environment-command rejection, direct parser/validator regressions, native-PDF-to-canonical/archive reload coverage, and deterministic M6 digest/outcome reconciliation. The focused remediation population passes 112 tests, including the native public-path test. Serial exact-working-tree qualification passes 1,855 non-server tests with 9 skips and 14 warnings; PostgreSQL server qualification passes 12 tests; and the supplementary parallel population passes 1,855 tests with 9 skips and 129 warnings in 140.08 seconds. Sibling-consumer reconciliation and final closure review remain pending.

## 14. EQ-R24–EQ-R26 final review remediation

At final test/documentation HEAD `1eb6a24`, canonical reload assertions compare reloaded problem-solution graphs, equation references, chemistry profiles, source provenance, ordinary mathematics, and unsupported-content preservation. The page-boundary test uses natural page order and verifies explicit page-2 boundary behavior. The final qualification report uses `LOCAL_TEST_DATABASE_URL` and contains no credential-shaped PostgreSQL URL. The authorized source directory contains all 247 PDFs and all coverage paths exist; EQ-R23 remains OPEN/BLOCKED because the original fixture-generation algorithm is not present and byte-level fixture regeneration remains unproven.


## 11. Follow-up review at commit 8259bdc — closure status supersession

**Review:** `docs/chatgpt/reviews/equation-handling-commit-review-8259bdc-20261130.md`  
**Reviewed exact commit:** `8259bdc721cd878ba6bb1b31cd3e6558d6a77f96`  
**Disposition:** **NOT APPROVED FOR MERGE OR FEATURE CLOSURE.**

The commit closes the implementation paths for empty formula groups, zero/empty hydrate components, and recognized LaTeX environment pairing; it improves M6 static assertions and adds a synthetic public emission test. These changes are progress, not complete qualification.

Residual blockers and follow-up findings:
- **EQ-R20 HIGH:** Worked-problem detection is based on per-layout-block `block_group` and keyword substrings. It cannot reliably join a prompt and equations emitted from separate blocks; it can false-positive on incidental wording; inline math runs are not represented as equation references.
- **EQ-R17 HIGH:** A synthetic `emit_nodes(PageLayout)` test is not the full native PDF → canonical persistence/archive → reload → API/Book consumer path.
- **EQ-R21 MEDIUM:** Malformed `\\begin`/`\\end` command syntax may evade the environment-event regex.
- **EQ-R22 MEDIUM:** Direct regression tests for EQ-R13/EQ-R14 parser changes and EQ-R18 environment syntax changes are absent.
- **EQ-R23 MEDIUM:** M6 fixture schema/outcome reconciliation and deterministic regeneration are not demonstrated; the test hard-codes the self-reported manifest test count.
- EQ-R16 has improved coverage logic but needs production regression cases for no-digit formula/ion forms and a documented ambiguity policy for single-element neutral species.

Qualification is not independently established at exact commit: project docs report 1,845 serial non-server passes, 12 server passes, and 30 fixture-focused passes, but these results were not rerun in this review; no parallel result was established for this commit. GitHub returned no status entries and no workflow runs. Manual local DB stamping at Alembic `lp007` does not substitute for a clean database migration-chain test.

The previous section 10 test totals and R1–R5 statements are historical reported evidence, not closure evidence for the current residual findings. Requalify the exact final HEAD after remediation using focused, full serial, server, deterministic parallel, and sibling consumer populations. Keep OCR deferred and preserve all source/provenance, no-correction, no-solving, no-auto-balancing, table-ownership, and Gate F constraints.

## 13. Final residual qualification at `f9cd657`

The final production implementation HEAD is `f9cd657`; final test/documentation HEAD is `1eb6a24`. Focused qualification passed 45 tests with 6 warnings; full serial non-server qualification passed 1,856 tests with 9 skips and 14 warnings; supplementary parallel qualification passed 1,856 tests with 9 skips and 129 warnings in 133.42 seconds; and PostgreSQL server qualification passed 12 tests. Sibling backend revision `eb094c3f` passed 38 targeted tests with 4 warnings; sibling frontend revision `734ce2f6` passed 45 tests and its production build. The source directory contains 247 PDF-signature files and all 247 coverage paths exist, but the original fixture-generation algorithm is absent, so EQ-R23 remains BLOCKED for byte-level fixture regeneration. Final disposition: NOT READY — REMAINING FINDINGS.
