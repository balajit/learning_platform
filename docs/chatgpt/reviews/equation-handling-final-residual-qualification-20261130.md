# Scientific Equation Handling — Final Residual Qualification

**Date:** 2026-11-30
**Repository:** `balajit/learning_platform`
**Branch:** `feat/math-equation-handling`
**Final qualification HEAD:** `2e86a9f`
**Production implementation HEAD:** `f9cd657`
**Remote baseline before this final qualification:** `9ed97e0273703d1edd236a09cd46f7e8813f20ea`
**Prior implementation commit:** `58e56218306b4e280adc9bf0aca4404b6ce5e124`
**Disposition:** **NOT READY — REMAINING FINDINGS**

## 1. Scope and environment

This report supersedes neither the historical consolidated review nor the residual review. It records the final bounded remediation and independent qualification of EQ-R13–EQ-R26 at final HEAD `2e86a9f`. Production behavior remains the exact implementation qualified at `f9cd657`; later commits add regression assertions, local M6 fixtures/generators, and report corrections.

The learning-platform repository was clean at preflight, on branch `feat/math-equation-handling`, with HEAD and `origin/feat/math-equation-handling` both at `9ed97e0` before the final remediation commits. Python qualification used the repository virtual environment, pytest, and the existing locked project dependencies. The local PostgreSQL test database was used only for the server-marked test population.

The sibling consumer revisions evaluated were:

| Consumer | Revision |
|---|---|
| Backend | `eb094c3f26586604703e7e194d90488348ebc697` |
| Frontend | `734ce2f6ea79a9e6a9b8705de06b3696afb6761c` |

## 2. Implemented remediation

### Worked-problem boundaries

`problem_graph.py` and `emit.py` now require explicit source-backed example/problem/solution markers rather than lexical keyword matches or per-layout-block grouping. Supported boundaries preserve page, column, table/figure, heading, and large-gap ownership. Explicit markers can span layout blocks and can split multiple marked examples within one source block. Inline math runs receive stable equation references and source references.

Page transitions are explicit boundaries. Cross-page problem grouping is not inferred; content without a supported same-page boundary remains ordinary or unresolved content.

### Chemistry and LaTeX regressions

Direct tests now cover empty groups, nested empty groups, malformed hydrate separators, zero hydrate multipliers, multiplier bounds, empty reactions, valid neighboring formulas, malformed environment commands, environment pairing/nesting, and conservative no-digit chemistry classification.

### Native integration

The native PDF integration test now exercises:

- PyMuPDF PDF creation and opening.
- Public `extract_page_layout()` processing across multiple pages.
- Reaction extraction and chemistry profile metadata.
- An unbalanced reaction whose validation remains invalid without source rewriting.
- An ordinary mathematical equation.
- Inline mathematical prose.
- An unsupported `\input{secrets}` source construct preserved as source text.
- An explicit worked-example graph with source-backed step references.
- Canonical `DocumentNode` validation and serialization/reload.
- Extraction archive write/reload and page identity preservation.

### M6 evidence

The committed fixture and source-coverage artifacts now have:

- Exact schema assertions.
- Reconciled discovered/attempted/processed/failed/skipped counts.
- Unique source-entry checks.
- Stable SHA-256 digest checks for both committed artifacts.
- Explicit distinction between artifact integrity and source regeneration.

## 3. Finding dispositions

| Finding | Disposition | Evidence and limitation |
|---|---|---|
| EQ-R13 | **CLOSED** | Empty formula/group and reaction regression tests pass. |
| EQ-R14 | **CLOSED** | Zero hydrate, empty hydrate, separator, and bound tests pass. |
| EQ-R15 | **CLOSED for supported scope** | Explicit source-backed same-page boundaries, inline references, and ownership boundaries are tested. Cross-page association remains explicitly unsupported/unresolved. |
| EQ-R16 | **CLOSED with conservative ambiguity policy** | No-digit formula/ion production cases pass; neutral single-element and ambiguous identifier cases remain unknown rather than overclassified. |
| EQ-R17 | **CLOSED for tested native/archive/consumer contracts** | Native PDF, canonical reload, archive reload, backend API/Book path, frontend API mapping, renderer, tests, and build are qualified. No single network-level producer-to-frontend test exists. |
| EQ-R18 | **CLOSED** | Ordered environment pairing and nesting validation pass. |
| EQ-R19 | **CLOSED for committed artifact integrity** | Manifest, schema, counts, outcomes, uniqueness, and digests reconcile. |
| EQ-R20 | **CLOSED for supported scope** | Block-scoped lexical grouping was replaced by explicit boundaries; page/column/table/heading/gap adversarial tests pass. |
| EQ-R21 | **CLOSED** | Malformed `begin`/`end` syntax cannot bypass validation. |
| EQ-R22 | **CLOSED** | Direct parser, validator, classifier, and production regression tests pass. |
| EQ-R23 | **OPEN — BLOCKED** | The original 247-source population is present and was rescanned, but the repository does not contain the original fixture-generation algorithm. Committed artifact integrity is verified; byte-level fixture regeneration remains unproven. |
| EQ-R24 | **CLOSED** | Canonical reload assertions now compare reloaded problem graphs, equation references, chemistry profiles, source metadata, ordinary math, and unsupported-content preservation against pre-canonical output. |
| EQ-R25 | **CLOSED** | The page-boundary regression uses natural page order and verifies no inherited graph boundary across pages; a new explicit page-2 boundary is tested separately. |
| EQ-R26 | **CLOSED** | The qualification report uses `LOCAL_TEST_DATABASE_URL` and contains no credential-shaped PostgreSQL URL. |

## 4. Qualification evidence

### Learning-platform production implementation `f9cd657` and final test/evidence HEAD `2e86a9f`

Focused population:

```text
pytest -o addopts='' -q \
  tests/unit/test_chemistry_profile.py \
  tests/unit/test_math_contracts.py \
  tests/unit/test_problem_graph.py \
  tests/unit/test_equation_production_integration.py \
  tests/unit/test_adhu_equation_fixture.py

45 passed, 6 warnings
```

Full serial non-server population:

```text
pytest -o addopts='' -q --ignore=tests/server

1856 passed, 9 skipped, 14 warnings in 312.80s
```

Supplementary parallel non-server population:

```text
pytest -o addopts='' -n auto --dist loadscope -q --ignore=tests/server

1856 passed, 9 skipped, 129 warnings in 133.42s
```

The serial and parallel populations have matching pass and skip counts. Warning counts differ by execution mode. Matching aggregate counts do not establish per-test equivalence; no divergent failure was observed in the completed runs. The full populations were run against the production implementation at `f9cd657`. Later commits add tests, local fixtures/generators, and documentation only; the focused population was rerun directly at final HEAD `2e86a9f`.

PostgreSQL server population:

```text
DATABASE_URL="$LOCAL_TEST_DATABASE_URL" \
pytest -o addopts='' -q tests/server

12 passed in 6.94s
```

`LOCAL_TEST_DATABASE_URL` must be configured locally with the authorized development test-database connection; credentials are intentionally omitted from the report.

Changed-domain lint population:

```text
ruff check \
  src/learning_platform/pipeline/document/problem_graph.py \
  src/learning_platform/pipeline/document/math_reconstruction.py \
  tests/unit/test_chemistry_profile.py \
  tests/unit/test_math_contracts.py \
  tests/unit/test_equation_production_integration.py \
  tests/unit/test_adhu_equation_fixture.py

All checks passed.
```

### Sibling backend `eb094c3f`

```text
uv run --locked --with aiosqlite pytest -q \
  src/tests/integration/test_book_pipeline.py::test_equation_producer_repository_api_round_trip \
  src/tests/integration/test_book_pipeline.py::test_book_repository_save_and_reload \
  src/tests/test_flashcard_generator.py

38 passed, 4 warnings
```

The targeted backend population verifies EquationItem LaTeX, labels, chemistry/physics/problem metadata, source references, SQLite canonical save/reload, and API schema serialization.

### Sibling frontend `734ce2f6`

```text
npm test

9 test files passed; 45 tests passed
```

```text
npm run build

TypeScript and Vite production build passed.
```

The consumer uses KaTeX with `throwOnError: true`. A direct current-revision runtime probe accepted `x = \frac{1}{2}` and rejected both `\input{secrets}` and malformed `\begin{matrix}x`.

## 5. M6 reproducibility disposition

Read-only source-population scan:

```text
uv run python <read-only PyMuPDF source scan>

pdf_files=247 pages=2876
coverage paths present: 247/247
```

The scan identified PDFs by file signature rather than filename suffix because many source files do not end in `.pdf`.

The committed artifact digests currently verify these exact files:

- Fixture SHA-256: `fe192fa66a718dc482186e06b3b2aece1d2e9c6a447992e4ce5141c81cd11ea2`.
- Source-coverage SHA-256: `27b4b9f28821c38c662fafa53095dc5cdd809b00f6abdc929968b3c71677965a`.
- Local source-manifest SHA-256: `c9a622b2a800c88e03cc7bc53c182a079f11d9b4e2ed72e3393bb068db7b3a22`.

The authorized source population contains 247 PDF files by `%PDF-` signature, totaling 2,876 pages. All 247 source inputs were copied as repository-local one-page fixtures with anonymized local IDs. The reconstructed local generator produced 2,443 candidate records, versus the historical 1,986 records, with different container classification; that output was not adopted. Artifact integrity and source-population coverage are verified; deterministic historical-fixture regeneration remains **BLOCKED** pending recovery/reconciliation of the original algorithm.

## 6. Remaining findings and blocked items

1. **EQ-R23 remains OPEN/BLOCKED:** provide or reconstruct the original deterministic M6 fixture-generation procedure, regenerate the 1,986 records and 247-source coverage output from the now-available source set, and compare canonical output and byte-level digests.
2. Cross-page worked-problem grouping is unsupported by design and remains explicitly unresolved rather than inferred.
3. No single network-level producer-to-frontend test was available; backend API/Book, frontend API mapping, renderer, full frontend tests, and build were qualified independently at exact sibling revisions.
4. The local PostgreSQL schema was reconciled for development qualification, but the prior manual local schema stamp is not evidence of clean migration-chain reproducibility.
5. No GitHub CI status or workflow result was available; local qualification is the evidence source.

## 7. Documentation

- `docs/chatgpt/reviews/equation-handling-final-residual-qualification-20261130.md`
- `docs/chatgpt/implementation/scientific-equation-handling-implementation-plan-20261130.md`
- `docs/chatgpt/ideas/ledger.md`
- `docs/learning_platform_Arch_Eng_Recommendations.md`
- `verification/fixtures/phase4/m6_adhu_equation_fixture_20261130/m6_result_manifest.json`
- `scripts/prepare_m6_local_fixture.py`
- `scripts/regenerate_m6_local_fixture.py`
- `tests/unit/fixtures/pdfs/m6_source_pages_20261130/`

## 8. Superseding remediation findings

EQ-R24–EQ-R26 were raised after the original report:

- **EQ-R24** is closed by the canonical reload metadata comparisons in `tests/unit/test_equation_production_integration.py`.
- **EQ-R25** is closed by the natural page-order boundary test and explicit page-2 boundary case.
- **EQ-R26** is closed by replacing the credential-shaped URL with `LOCAL_TEST_DATABASE_URL` and scanning the report for the removed pattern.

## 9. Final disposition

**NOT READY — REMAINING FINDINGS**

EQ-R13–EQ-R22 are closed for the documented supported scope and exact tested consumer contracts. EQ-R23 remains blocked because the source population is now verified but the deterministic fixture-generation procedure is not present and byte-level regeneration has not been demonstrated. The implementation is qualified for independent review, but the feature is not self-approved for merge or final closure.
