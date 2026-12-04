# B4 qualification — poller row isolation

**Status:** IMPLEMENTED — POLLER SUITE VALIDATED; COMBINED SUITE BLOCKED BY TEST IMPORT (CORRECTED, RETEST REQUIRED)  
**Branch:** `feat/learning_resource_design`  
**Implementation commit:** `c35ffe8e6c05ad6086d0c3bfd0f0263acaa07c1c`  
**Test commits:** `d0f309fdc4bf3ba430fa64c74fefec7a95c49b99`, `1d1d6ed5b393c3ac32c5363654e92b8b9c31ea0c`, `3fa7e8aa179f67b8a080fec79eb168ad9a99473f`

## Scope

Prevent one malformed or inconsistent `lp_document_process` row from aborting processing or restart recovery for unrelated rows in the same poller batch.

No queue model, lifecycle state, retry policy, Resource authorization rule, publication rule, or Book processing behavior is changed.

## Implementation

### Pending batch

`FilePoller._process_pending()` catches exceptions at the per-row boundary around `_try_process(row)`. The row-level session is owned by `_try_process`; an exception raised during pre-worker reconciliation unwinds that session before the batch continues. The poller logs the process ID and exception, then attempts the next row.

### Restart recovery

`FilePoller._recover_processing_rows_after_restart()` wraps each row's reconciliation/requeue transition in a SQLAlchemy nested transaction (savepoint). A failed row rolls back its own state changes, is logged with its process ID, and remains unresolved for investigation. Subsequent rows continue through recovery. Successfully recovered/reconciled rows remain part of the outer transaction and are committed together.

The poller marks startup recovery complete after the batch, even if individual rows remain unresolved. Those rows remain in their prior durable state and are not falsely acknowledged. This is intentional fail-closed behavior; operator visibility/repair remains necessary for malformed rows.

## Tests added

- `test_restart_recovery_isolates_invalid_resource_row_from_later_rows`: first processing row has typed Resource identity but missing Resource run marker; recovery leaves it processing and successfully requeues a later legacy row.
- `test_pending_batch_continues_after_one_row_raises`: first pending row raises during worker handling; second row is still attempted.

## Validation feedback and fixture correction

Luna's first poller test run reported 13 passed and 1 failed. The failure occurred before the poller assertion: the test attempted to mutate `ResourceSourceUploadRow.document_id` to a UUID that did not satisfy the Resource/document composite foreign key. The schema correctly rejected that invalid fixture during autoflush.

The test now creates a second, valid Resource/document/upload-receipt tuple and changes only the first run's immutable provenance receipt reference to the second Resource's real receipt. This exercises the poller validator's cross-Resource receipt-binding rejection while both receipts remain valid under database constraints. The expected failure is `ValueError` from the validator, not an integrity error from fixture setup.

This is a test-only correction; no production code or schema constraint was weakened. Luna must rerun the test and combined suite at the new branch head before this result can be considered validated.

## Combined-suite collection correction

After the corrected poller test was confirmed on Luna's clean checkout, Luna reported:

- Isolated receipt-mismatch test: **1 passed, 1 warning**.
- Complete poller test file: **14 passed, 1 warning**.
- Combined B4 regression suite: collection stopped before test execution with `ImportError: cannot import name 'LearningUnitIdentityRow' from learning_platform.infrastructure.persistence.models.learning_unit`.

Inspection at the reported branch head showed that `LearningUnitIdentityRow` is defined in `models/processing_run.py`, not `models/learning_unit.py`. The publication test imported it from the wrong module. Corrected the test import only; no production model or persistence behavior changed.

Correction commit: `3fa7e8aa179f67b8a080fec79eb168ad9a99473f`.

The combined suite must be rerun against the branch head containing this correction. Its previous collection failure is not a test result for the affected test cases.

## Validation required from Luna

Run against the exact branch HEAD containing both commits:

```bash
ruff check src/learning_platform/poller.py tests/unit/test_resource_processing_poller.py
pytest -q tests/unit/test_resource_processing_poller.py
pytest -q tests/unit/test_resource_processing_poller.py tests/unit/test_resource_processing_acceptance.py tests/unit/test_resource_snapshot_publication.py tests/unit/test_resource_source_integrity.py tests/unit/test_resource_source_integrity_integration.py
```

Also run the complete focused Resource suite and Book/document regression suite used by the B4 qualification plan. Report exact HEAD before and after tests, working-tree status, commands, counts, warnings, and any failures. Do not repair tests by weakening production invariants.

## Limitations

ChatGPT inspected the changed source and authored the tests but did not execute them. This work is not qualified until Luna executes the commands and the results are reviewed. It does not by itself qualify the rest of B4 (API/replay/retry, worker/recovery matrix, publication failure injection, PostgreSQL migration/concurrency, or full regressions).

## Publication fixture SQLite FK correction

At HEAD `6946b704cf513bdfb1830055ff50f5fe6a633330`, Luna reported Ruff clean and the combined suite at 39 passed / 18 failed / 6 warnings. All 18 failures were in `test_resource_snapshot_publication.py`; SQLite rejected inserts into `lp_document_pages` with a foreign-key violation. The poller, acceptance, and source-integrity portions executed.

Inspection found `_seed_pipeline_evidence()` staged the `DocumentProcessRow`, `DocumentUnitRow`, and `DocumentPageRow` in one flush using scalar foreign-key IDs and no ORM relationships. The fixture did not explicitly persist the parent rows before staging their children. I changed the fixture to flush the process before adding the unit and flush the unit before adding its page. This makes the fixture's FK dependency order explicit under SQLite's immediate FK enforcement.

Test-only correction commit: `5c60a0ed39725af021b6e74804cd827bafbee220`.

This is a targeted fixture-ordering hypothesis based on the failing insert and FK graph; it is not yet validated. Luna must rerun the publication test file first, then the combined suite. If any FK violation remains, capture the complete traceback including the violated table/constraint and SQL parameters before making another change.

## Publication fixture composite run-unit FK correction

Luna subsequently identified the exact remaining publication-fixture failure at the `GraphNodeRow` insert. The violated constraint is `fk_lp_graph_nodes_run_unit_identity`, which references the composite key `(processing_run_id, identity_id)` in `lp_document_processing_run_unit`. The fixture staged `DocumentProcessingRunUnitRow` and its dependent `GraphNodeRow` before a flush, so SQLite could emit the graph-node insert before the composite parent row was persisted.

I added an explicit flush immediately after staging `DocumentProcessingRunUnitRow` and before adding `GraphNodeRow`. This is a bounded test-only fixture correction; production code and database constraints are unchanged.

Correction commit: `af84f983bd7f4c896e5fe4ac46848228ed1d5407`.

Validation is pending. Luna must run `pytest -q tests/unit/test_resource_snapshot_publication.py` at this commit. If it passes, rerun the combined B4 regression suite. If another FK failure occurs, identify the exact constraint and parent row before further edits; do not infer another ordering defect without the traceback.
