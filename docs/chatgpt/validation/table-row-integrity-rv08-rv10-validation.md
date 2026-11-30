# RV-08–RV-10 Validation Report

## Repository state

- Branch: `feat/pdf-extraction-integrity-reconstruction`
- Starting HEAD: `dd519b916b0fa9c00a0d331be2e83e8ef36c4467`
- Validation state: implementation changes uncommitted
- Scope: RV-08, RV-09, RV-10, and `pre_row` investigation only

## Qualification commands

The following focused commands passed after implementation:

```text
.venv/bin/pytest -q tests/unit/test_table_row_ownership_rv08_rv10.py
3 passed, 6 warnings

.venv/bin/pytest -q tests/unit/test_a2_p16_table_row_integrity.py tests/unit/test_table_reconstruction_tdr.py tests/unit/test_merged_assembly.py tests/unit/test_table_typing.py
52 passed, 7 warnings

.venv/bin/pytest -q tests/unit/test_completeness.py tests/unit/test_document_extraction.py tests/unit/test_pipeline_document.py -m 'not slow and not server'
206 passed, 1 skipped, 6 warnings
```

The exact `a2_p16` reproduction remains successful with three tables, DD `7x3`, FF `6x2`, EE `3x3`, and 134 fenced lines. The graph remains present in the page regression test.

## RV-08 result

**IMPLEMENTED AND VERIFIED.** Occupancy-only first-row deletion was removed. The sparse title-like line in the source-backed `t_quantities` fixture remains ordinary flow rather than being silently deleted or promoted into the matrixed table. Row vectors and rebuilt grid vectors are shape-validated before commit.

## RV-09 result

**IMPLEMENTED AND VERIFIED within the qualified source scope.** Source identities are carried on lines and inventoried before segmentation. Recovery requires distinct source-line evidence in a shared observed row band and refuses ambiguous single-line external content. Existing table-owned identities are not admitted a second time. The owner’s no-legacy decision is intentional: geometry-only recovery is not retained.

## RV-10 result

**IMPLEMENTED AND VERIFIED within document-flow/archive scope.** Production flow derivation now preserves duplicate and foreign owners for validation instead of collapsing them. Missing, duplicate, foreign, and archive-reloaded identity mutations are rejected by the exactly-once contract. A positive empty-node flow round trip proves every inventory atom receives one ordinary-flow disposition after archive reload.

## `pre_row` result

**IMPLEMENTED, PARTIALLY VERIFIED.** The mapping is gated by explicit matrixed formation evidence. The ordinary a2_p16 source-backed path does not depend on it. No source-backed two-tier-header fixture is present, so two-tier-header support remains unclaimed.

## Full-tier qualification

```text
.venv/bin/pytest -q -m 'not slow and not server'
1801 collected
1717 executed
1704 passed
13 failed
12 skipped
79 deselected
14 warnings
exit code 1
```

The exact 13 failure IDs are a strict subset of the approved 16-node residual baseline in `verification/fixtures/phase4/rv_20261129/rv_fast_nonserver.txt`. The three prior merged-assembly failures are resolved and no new failure ID appeared. Raw output is retained at `verification/fixtures/phase4/rv_20261129/rv08_rv10_fast_nonserver_current.txt`; SHA-256 is `b7c6bb7a444799d386af25a3ad1bb46988aa4e913da7b7ced7bd092b1ca71d53`. The machine-readable manifest is `verification/fixtures/phase4/rv_20261129/rv08_rv10_result_manifest.json`.

Existing approved unsupported scopes and residual baseline failures remain outside RV-08–RV-10.
