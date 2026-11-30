# Gate A — PDF Extraction Integrity Validation

**Date:** 2026-11-30
**Branch:** `feat/pdf-extraction-integrity-post-implementation`
**Baseline HEAD:** `8c0db9e2a5138266eca3f774e46455bc4fdeba85`
**Gate:** A — certification soundness
**Authorized findings:** PIR-01, PIR-02, PIR-03, PIR-04, PIR-07, PIR-08

## 1. Scope and closure decision

Gate A implementation was explicitly authorized after Gate 0. This gate covered native-census reconciliation, source-flow preservation, item-level table/image failure propagation, unresolved text mapping, and empty-OCR semantics. Gates B–E were excluded and were not started.

**Closure decision: VERIFIED and owner-approved for the authorized Gate A scope.** All authorized PIR-01/PIR-02/PIR-03/PIR-04/PIR-07/PIR-08 acceptance criteria exercised by this gate have production-seam, archive/mutation, and qualification evidence. Unsupported cases and Gates B–E remain outside this authorization.

## 2. Completion inventory

| ID | Requirement | Provenance | Status | Evidence |
|---|---|---|---|---|
| A-01 | Reconcile documented comparable native/archive categories and block unexplained mismatches | ORIGINAL_REQUIREMENT / PIR-01 | VERIFIED for implemented category/count scope | `completeness.py`, `test_native_census_mismatch_blocks_certification`, `test_empty_successful_native_census_has_no_comparable_categories` |
| A-02 | Preserve authoritative source-flow disposition without synthetic ordinary-flow fallback | ORIGINAL_REQUIREMENT / PIR-02 | VERIFIED for exercised production/archive scope | Parent/page/block/line/span/character/word mapping matrix, duplicate/foreign mutations, and archive-reloaded source deletion certification test |
| A-03 | Propagate required table-cell failures into certification | ORIGINAL_REQUIREMENT / PIR-03 | VERIFIED for exercised failure model | `test_required_table_and_image_item_failures_block_certification`, focused/full qualification |
| A-04 | Propagate image resource and occurrence failures into certification | ORIGINAL_REQUIREMENT / PIR-04 | VERIFIED for exercised failure model | `test_required_table_and_image_item_failures_block_certification`, focused/full qualification |
| A-05 | Treat unresolved/lossy text mapping as a certification blocker | ORIGINAL_REQUIREMENT / PIR-07 | VERIFIED for exercised unresolved mapping path | Completeness reference-resolution mutation coverage and focused/full qualification |
| A-06 | Treat provider-empty OCR as unresolved/non-success | ORIGINAL_REQUIREMENT / PIR-08 | VERIFIED for exercised empty-OCR path | `detect.py`, `test_empty_ocr_result_is_unresolved_and_blocks_certification`, archive/reload OCR tests |
| A-07 | Complete Gate A qualification population | DERIVED_REQUIREMENT | VERIFIED | `gate_a_full_current.txt`; 1,806 passed, 9 skipped, 14 warnings, 0 failed |

## 3. Implemented behavior

### PIR-01 — Native census reconciliation

- Added an explicit mapping for documented comparable categories only: text blocks/lines/spans/characters, words, image resources/occurrences, tables/rows/cells, links, annotations, and widgets.
- Added typed per-page reconciliation records containing scope, native category, archive category, observed value, expected value, and disposition.
- Unexplained populated-category mismatches produce failed findings and failed accounting, preventing certification.
- An explicitly successful empty census remains a valid “no comparable categories observed” result; it is not converted into a synthetic page mismatch.
- Diagnostic categories without documented one-to-one archive semantics remain non-comparable and are not naïvely equated.

### PIR-02 — Source-flow proof

- Preserved the existing no-synthetic-ordinary-flow behavior and terminal source inventory.
- Added explicit production mapping from page/block/line/character/word parent or derived references to terminal `TextRunAtom` identities; span references remain direct terminal mappings.
- Existing duplicate, missing, foreign, orphan, and archive-reload flow validation remains green.
- Source deletion after archive write/reload produces a foreign-identity flow finding and blocks completeness certification.

### PIR-03/PIR-04 — Item failure propagation

- Failed table cells are added to failed elements and page findings.
- Image resource and image occurrence extraction failures are added to failed elements and page findings.
- These failures therefore participate in the existing non-certified predicate rather than being masked by aggregate presence counts.

### PIR-07/PIR-08 — Text fidelity and OCR

- Unresolved source text mapping is rejected during canonical reference resolution.
- `ocr_empty` is recorded as unresolved and no longer claims `ocr_only` reconciliation.
- Empty OCR and unresolved mapping mutation tests prove non-certification.

## 4. Qualification evidence

### Focused Gate A population

```text
DATABASE_URL=postgresql+asyncpg://postgres_user:<local-test-password>@localhost:5433/learning_platform_testing pytest -o addopts='' -q tests/unit/test_completeness.py tests/unit/test_document_extraction.py tests/unit/test_pipeline_document.py tests/unit/test_table_contracts.py tests/unit/test_table_row_ownership_rv08_rv10.py tests/unit/test_extraction_resource_limits.py tests/server/test_poller_db_state.py
```

Result: **239 passed, 1 skipped, 6 warnings**. The first invocation without `DATABASE_URL` produced 12 server setup errors; the qualified PostgreSQL rerun passed and is the authoritative focused result.

### Complete population

```text
DATABASE_URL=postgresql+asyncpg://postgres_user:<local-test-password>@localhost:5433/learning_platform_testing pytest -o addopts='' -q
```

Result: **1,806 passed, 9 skipped, 14 warnings, 0 failed** in **310.80 seconds**.
Summary output: `verification/fixtures/phase4/pir0_20261129/gate_a_full_current.txt`
SHA-256: `2be1494771e28ebf0cc4917d20030ced13f70d35515619353708c7965c74af24`

An earlier full run exposed one PIR-01 regression (`native_census={}` was treated as a page mismatch): 1,802 passed, 9 skipped, 1 failed. The empty-census handling was corrected, targeted tests passed, and the complete rerun passed.

## 5. Outstanding work and boundaries

| ID | Status | Work remaining | Actionability |
|---|---|---|---|
| A-08 | OUT_OF_SCOPE | OCR source-image identity/provenance (PIR-05/PIR-06) | Gate B only; not authorized. |
| A-09 | OUT_OF_SCOPE | Resource/lifecycle boundaries (PIR-09/PIR-10) | Gate C only; not authorized. |
| A-10 | OUT_OF_SCOPE | Reproducibility and supported-scope qualification (PIR-11–PIR-13) | Gates D–E only; not authorized. |

Owner approved Gate A on 2026-11-30. No commit or push was performed. Gate B remains unauthorized and must not begin without separate explicit approval.
