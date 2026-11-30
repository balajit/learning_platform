# Scientific Equation Handling — Commit Review at 8259bdc

**Date:** 2026-11-30  
**Repository:** `balajit/learning_platform`  
**Branch:** `feat/math-equation-handling`  
**Reviewed commit / remote branch HEAD:** `8259bdc721cd878ba6bb1b31cd3e6558d6a77f96`  
**Previous review:** `docs/chatgpt/reviews/equation-handling-residual-review-20261130.md`  
**Disposition:** **NOT APPROVED FOR MERGE OR FEATURE CLOSURE**

## 1. Executive decision

The commit `8259bdc` is a substantive and generally well-directed remediation. The code changes appear to close the parser defects in EQ-R13 and EQ-R14, add environment-stack matching for well-formed LaTeX environment tokens, improve the M6 count/coverage assertions, and add a public `emit_nodes(PageLayout)` chemistry test.

I do **not** agree that all residual findings are closed.

The most significant remaining defect is in worked-problem graph construction. The implementation still does not establish semantic problem boundaries. Its new lexical check operates inside a `block_group` that is assigned per layout block, so it cannot reliably join the prose prompt in one block to equations emitted from another block. It can also classify incidental prose as a worked problem based on substring matches. Inline math is represented inside paragraph runs, but the graph builder treats the whole paragraph as a prose step and does not populate equation references for that embedded math.

The new production test exercises `emit_nodes()` on a synthetic `PageLayout`; it does not demonstrate native PDF capture through canonical persistence/archive, reload, and consumer serialization. The LaTeX validator's stack check is an improvement, but malformed `\\begin`/`\\end` syntax that the regex fails to recognize can still pass as valid. Parser fixes also lack direct regression tests in the chemistry test module.

**Final disposition remains NOT APPROVED FOR MERGE OR FEATURE CLOSURE.** The commit closes some code defects but does not yet establish the full production contract or adequate regression/qualification evidence.

## 2. Commit and change-set verification

The comparison from the previous documentation commit `6ead1638396abcfdcaff6141de327962b9ee4a23` to `8259bdc721cd878ba6bb1b31cd3e6558d6a77f96` reports one commit ahead, zero behind, with these seven changed files:

| File | Change |
|---|---|
| `src/learning_platform/pipeline/document/chemistry_profile.py` | Reject empty formula groups and empty hydrate segments; reject zero hydrate coefficients. |
| `src/learning_platform/pipeline/document/emit.py` | Add marker-based problem grouping; broaden no-digit formula classification. |
| `src/learning_platform/pipeline/document/math_reconstruction.py` | Add stack matching for recognized LaTeX environments. |
| `tests/unit/test_adhu_equation_fixture.py` | Add fixture/container/kind/coverage assertions. |
| `tests/unit/test_equation_production_integration.py` | Add a public `emit_nodes()` reaction test and a manually constructed worked-example test. |
| `verification/fixtures/phase4/m6_adhu_equation_fixture_20261130/m6_result_manifest.json` | Update reported focused verification count from 24 to 30. |
| `docs/learning_platform_Arch_Eng_Recommendations.md` | Add reported serial/server/fixture/database qualification notes. |

The branch reference `feat/math-equation-handling` resolves to the reviewed commit. This is consistent with the owner-provided local/remote equality statement.

The GitHub combined-status query returned no status entries, and the commit workflow-run query returned no runs. This means there is no CI result available from those queries; absence is not a pass.

## 3. Reassessment of EQ-R13–EQ-R19

| Finding | Commit effect | Current assessment |
|---|---|---|
| EQ-R13 — Empty formula groups | Parser now raises `empty-group` when a closing delimiter is reached with no parsed elements. | **CODE ADDRESSED; REGRESSION EVIDENCE MISSING.** No new tests for `()`, `[]`, nested empty groups, or reaction use were added to `test_chemistry_profile.py`. |
| EQ-R14 — Zero hydrate multipliers/empty hydrate segments | Hydrate splitting retains empty components; zero and out-of-range multipliers are rejected; empty parsed components are rejected. | **CODE ADDRESSED; REGRESSION EVIDENCE MISSING.** No new tests for `H2O·0NaCl`, leading/trailing/repeated separators, or empty hydrate components were added. |
| EQ-R15 — Worked-problem boundaries | A lexical marker gate and `block_group` grouping were added. | **PARTIALLY ADDRESSED; STILL BLOCKING.** The grouping key is a layout-block identifier, not a source-backed problem boundary. See EQ-R20. |
| EQ-R16 — No-digit chemistry classification | Parsed formulas are classified when they contain multiple elements, charge, phase, or digits. This covers examples such as `NaCl` and common charged ions. | **PARTIALLY ADDRESSED.** The production classifier has no new no-digit formula/ion regression tests. Neutral single-element species remain unclassified unless another cue exists; document this as an intentional ambiguity policy or add contextual classification. |
| EQ-R17 — Complete native-to-canonical integration | A public `emit_nodes(PageLayout)` test now verifies reaction metadata. | **PARTIALLY ADDRESSED; STILL BLOCKING.** This is an emission-level synthetic-layout test, not a native PDF-to-canonical/archive/reload/API path. |
| EQ-R18 — LaTeX environment pairing | A stack now checks recognized begin/end events for matching order and nesting. | **PARTIALLY ADDRESSED.** The regex only sees syntactically complete `\\begin{...}`/`\\end{...}` tokens. Malformed command forms can be ignored and pass. No new environment regression tests were added. See EQ-R21. |
| EQ-R19 — M6 fixture/source coverage | Tests now assert container counts, kind counts, 247 unique sources, and processed statuses. | **PARTIALLY ADDRESSED.** Schema validation and deterministic regeneration remain absent; the test hard-codes the manifest's `verification.passed == 30`, which checks a self-reported count rather than proving that the recorded command produced that count. |

## 4. New residual findings

### EQ-R20 — HIGH: Worked-problem graph grouping is block-scoped and does not model problem boundaries

**Files:**
- `src/learning_platform/pipeline/document/emit.py`
- `tests/unit/test_equation_production_integration.py`

**Relevant implementation:**
- `_block_group()` creates a group from the layout column/block index.
- `emit_nodes()` creates one such group for each layout block.
- `_attach_problem_solution_metadata()` groups nodes by `metadata.block_group` and searches concatenated content for substrings such as `example`, `worked`, `solution`, `given`, `find`, `calculate`, `solve`, `substitute`, and `therefore`.

This does not establish a worked-problem boundary. It only asks whether a keyword appears somewhere in one layout block.

Consequences:

1. A prompt/prose block and its equation block normally have different `block_group` values. The graph builder cannot associate them across blocks, even when they are adjacent parts of one worked example.
2. A block with incidental wording can trigger a graph. Substring matching means terms such as `finding` contain `find`; `solution` or `therefore` in ordinary explanatory text can also cause a false positive.
3. Multiple examples or unrelated steps inside one layout block are not separated by semantic problem boundaries.
4. The fallback `node-{index}` makes nodes without a group independent one-node groups; it cannot recover cross-node relationships.
5. `_emit_merged_paragraph()` represents prose plus inline math as one paragraph node whose math is stored in runs/metadata. The graph builder classifies that node as `prose` and only adds `equation_references` when the canonical node type is `equation`. Thus inline equations in a paragraph are not represented as equation references in the problem graph.

The new test `test_worked_example_gets_observed_problem_graph` manually gives both nodes the same `block_group`. It does not exercise the actual `emit_nodes()` behavior where block groups are generated independently for separate layout blocks.

**Required remediation:**
- Define a source-backed problem-boundary and membership contract that can span layout blocks without merging unrelated content.
- Use explicit structural/semantic evidence (for example, source-backed example/solution markers plus spatial/order association) rather than substring matching.
- Preserve separate problem IDs/boundaries when multiple examples occur on a page or within one block.
- Represent inline math runs as equation references or typed embedded equation steps, preserving their source references.
- Keep ambiguous content as ordinary canonical content with unresolved diagnostics; do not infer a solution graph from a keyword alone.

**Required tests:**
- Prompt in one layout block and equations in following blocks.
- Worked example spanning prose, display equations, and inline equations.
- Two independent examples within one page and within one source block.
- Ordinary explanatory prose containing words such as “finding”, “solution”, or “therefore”.
- Exercise prompt without a worked solution.
- Multiple columns and table-contained equations.
- Assert graph step order, equation references, source references, and boundaries.

**Acceptance:** Only content with explicit source-backed problem membership is linked; cross-block steps in one problem are associated correctly; unrelated examples/prose remain separate; inline equations retain typed references.

### EQ-R21 — MEDIUM: LaTeX environment validator can accept malformed begin/end syntax it does not tokenize

**File:** `src/learning_platform/pipeline/document/math_reconstruction.py`  
**Function:** `validate_latex_projection()`

The stack check is sound for the environment events that the regex recognizes. However, the validator first uses a regex that only captures the exact form `\\begin{NAME}` or `\\end{NAME}`. The command allowlist explicitly permits `begin` and `end`. If a malformed command is present but does not match the environment-event regex—for example, `\\begin matrix` or `\\begin{matrix`—the command can be accepted by the allowlist while no environment event is pushed onto the stack. With otherwise balanced braces, the function can return `valid`.

This is a validator false-positive: “no recognized environment events” is not equivalent to “no malformed environment syntax”.

**Required remediation:**
- Tokenize `\\begin` and `\\end` commands independently of their braced argument.
- Require exactly one valid braced environment name after each command.
- Reject missing braces, empty names, extra tokens, malformed command boundaries, and unmatched begin/end constructs.
- Retain the existing supported-name allowlist and stack validation.

**Required tests:** `\\begin matrix`, `\\begin{matrix`, `\\end matrix`, `\\begin{}`, unmatched begin/end, mismatched nesting, valid nested environments, and escaped backslash/control cases.

**Acceptance:** Any occurrence of a begin/end command must be syntactically valid and paired; malformed syntax cannot fall through as a valid projection.

### EQ-R22 — MEDIUM: Parser and validator fixes are not protected by direct regression tests

**Files:**
- `tests/unit/test_chemistry_profile.py`
- `tests/unit/test_math_contracts.py`

The implementation commit changes the parser and LaTeX validator, but neither of these test files is changed in the commit. The current chemistry tests still cover invalid elements and leading zero coefficients, but not the exact empty-group/hydrate-zero defects fixed here. The current math contract tests cover command allowlisting and a valid fraction, but not environment pairing, malformed environment syntax, or nesting.

This means the code changes are not protected against regression and the reported focused suite count alone does not prove the new behavior is asserted.

**Required remediation:** Add direct unit tests for EQ-R13, EQ-R14, and EQ-R21, plus production-level classification tests for EQ-R16. Include valid neighboring cases to guard against over-rejection.

**Acceptance:** Every fixed defect has a named regression test that fails against the pre-fix implementation and passes against the corrected implementation.

### EQ-R23 — MEDIUM: M6 fixture verification remains partly self-reported and is not reproducibly regenerated

**File:** `tests/unit/test_adhu_equation_fixture.py`

The new test improves static reconciliation by checking record totals, container counts, kind counts, unique source names, and all-processed statuses. However:

- It does not validate the full coverage-record schema or reconcile discovered/attempted/processed/failed/skipped totals as distinct fields.
- It does not regenerate the fixture from a deterministic input or compare a canonical digest.
- `manifest["verification"]["passed"] == 30` is a hard-coded self-report. The test does not independently establish that the recorded command actually produced 30 passes at the manifest's exact revision.
- The manifest says the fixture is deterministic, but the test only checks duplicate tuples; it does not prove stable ordering or byte-for-byte deterministic output.

**Required remediation:**
- Validate exact keys/types and allowed statuses for each coverage entry.
- Record and reconcile all source outcomes (discovered, attempted, processed, failed, skipped).
- Provide a deterministic generation/reconciliation command and stable digest or canonical output comparison.
- Keep test-result counts in qualification evidence generated by the test runner, not as a self-asserted invariant inside the test.

**Acceptance:** M6 counts, coverage outcomes, and deterministic fixture content can be reproduced and independently checked from committed evidence.

## 5. Exact-HEAD qualification assessment

The new architecture-recommendations entries report:
- serial non-server execution: 1,845 passed, 9 skipped, 14 warnings;
- PostgreSQL server execution: 12 passed;
- M6 focused verification metadata updated to 30 tests;
- local development database schema columns added and database stamped at Alembic `lp007` head.

These are reported results; I did not execute the tests in this review. The ledger says the serial run was performed against the residual working tree and separately notes server qualification. It does not provide a parallel result for this commit or an explicit post-commit exact-HEAD rerun. GitHub returned no combined status entries and no workflow runs for `8259bdc`.

**R6 remains OPEN.** Before closure:
1. Run the focused parser, problem-graph, rendering, production integration, and M6 populations at exact HEAD.
2. Run the complete serial non-server suite and PostgreSQL server suite at exact HEAD.
3. Run the agreed deterministic parallel subset and compare per-test outcomes, not only aggregate counts.
4. Publish command, exact SHA, environment, result artifacts, skips, warnings, and failures.
5. Reconcile sibling canonical/archive/API/frontend evidence against exact sibling revisions and the historical 38-pass versus 52-pass/2-fail ledger summaries.
6. Treat no CI status as unavailable, not pass.

The local development database update/stamp is not a repository migration and is not evidence that a clean database can reach the same schema through the committed migration chain. If that schema operation is retained as qualification evidence, document the exact local-only DDL and separately verify a clean database migration path. Do not imply that a manual schema stamp validates migrations.

## 6. Updated finding disposition

| Finding | Status at 8259bdc | Merge impact |
|---|---|---|
| EQ-R13 — Empty formula groups | Code appears fixed; direct regression tests absent | Test closure required |
| EQ-R14 — Zero hydrate multiplier/empty hydrate components | Code appears fixed; direct regression tests absent | Test closure required |
| EQ-R15 — Problem graph boundaries | Partially addressed; residual EQ-R20 | **BLOCKING** |
| EQ-R16 — No-digit chemistry classification | Improved for multi-element/charged/phased forms; production regression tests absent | Partially open |
| EQ-R17 — Native-to-canonical integration | Public emit test added; full pipeline/archive/consumer path remains unproven | **BLOCKING** |
| EQ-R18 — Environment pairing | Stack matching added; malformed command syntax can bypass it (EQ-R21) | Open |
| EQ-R19 — Fixture/source coverage | Static count and status assertions added; determinism/schema/qualification provenance incomplete (EQ-R23) | Open |
| EQ-R20 — Block-scoped/lexical worked-problem grouping and inline math links | New finding | **BLOCKING** |
| EQ-R21 — Malformed LaTeX environment syntax false-positive | New finding | Open |
| EQ-R22 — Missing direct regression coverage for parser/validator fixes | New finding | Open |
| EQ-R23 — M6 deterministic regeneration and evidence provenance | New finding | Open |

## 7. Dependency-ordered next work

1. **Problem graph contract and implementation:** EQ-R20. This is the primary functional blocker; fix before claiming worked-problem support.
2. **Parser regression suite:** EQ-R22 for EQ-R13/EQ-R14; verify empty groups and all hydrate coefficient positions.
3. **LaTeX validator closure:** EQ-R21 plus direct tests.
4. **Chemistry classification:** add production tests for no-digit formulas/ions and explicitly document ambiguous single-element cases.
5. **Native-to-canonical integration:** EQ-R17; exercise PDF/layout through canonical persistence/archive, reload, and API/Book consumer.
6. **M6 evidence:** EQ-R23; deterministic generation, schema validation, and reconciled outcome counts.
7. **R6 exact-HEAD qualification:** rerun serial, server, parallel, and consumer populations after all code changes.

## 8. Non-negotiable constraints

Preserve all established boundaries:
- Native PDF extraction remains independent of OCR; OCR remains deferred and downstream.
- Never auto-balance chemistry, autonomously solve problems, or silently correct source content.
- Preserve source text, geometry, provenance, transformation IDs, and token dispositions.
- Keep extraction/reconstruction, rendering, and scientific validation separate.
- Preserve table topology, cell/row ownership, and unrelated block boundaries.
- Do not invent coefficients, conditions, units, intermediate steps, or final answers.
- Keep unsupported/ambiguous constructs source-preserved with explicit unresolved outcomes.
- Do not weaken Gate F resource, completeness, archive, certification, or provenance guarantees.

## 9. Final disposition

**NOT APPROVED FOR MERGE OR FEATURE CLOSURE.**

Commit `8259bdc` closes several implementation defects and improves test assertions. It does not close the worked-problem boundary problem, prove the complete native-to-canonical consumer path, or complete exact-HEAD qualification. The LaTeX validator and M6 evidence also retain residual gaps. EQ-R20 and EQ-R17 are high-severity blockers; EQ-R21–EQ-R23 and direct regression coverage must be addressed before final closure.

This review is based on the committed source diff and repository artifacts. Tests were not independently executed in this review. The report does not authorize additional implementation, database changes, migrations, dependency changes, commits, or pushes.
