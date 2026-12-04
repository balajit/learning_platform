# B2-R1 Remediation Record

**Date:** 2026-12-04  
**Owner authorization:** 2026-12-04T16:49:42Z  
**Repository:** `balajit/learning_platform`  
**Branch:** `feat/learning_resource_design`  
**Remediation baseline:** `b795e3c602e592c4f25ea5b326b3ba434ab60b7a`

## 1. Purpose and disposition

This record tracks the bounded remediation of Luna's independent B2 validation findings. The report's qualification recommendation was **INCOMPLETE**. The findings were reviewed against the exact reported source revision.

B2-R1 does not reopen the approved B1 lifecycle design, change authorization timing, or expand B2 scope.

## 2. Finding dispositions and changes

| Finding | Adjudication | Change |
|---|---|---|
| B2-VAL-001 | Confirmed. Acceptance fixture failed before exercising the required workflow. | Flush referenced Role and Permission rows before RolePermission association inserts. Remove unsupported `filename` argument from the source attachment service call. |
| B2-VAL-002 | Confirmed test expectation mismatch. | Assert organization-scoped generic not-found and verify the Resource remains unattached. |
| B2-VAL-003 | Confirmed Ruff import ordering failure. | Reorder principal and processing-run imports in the publication test. |
| B2-VAL-004 | Confirmed unsafe fixture teardown. | Remove metadata-wide `drop_all()`; dispose the engine. The external runner must create and drop the disposable database even on test failure. |
| B2-VAL-005 | Confirmed cleanup defect. | After `IntegrityError`, rollback first and allow cleanup only if rollback succeeds. Other SQLAlchemy errors after commit attempt retain bytes because outcome may be ambiguous. |

Additional defect: the acceptance test called `LearningResourceService.attach_uploaded_source(..., filename=...)`, but the actual method has no `filename` parameter. The test now follows the existing service contract.

## 3. Files changed

- `src/learning_platform/api/routes/learning_resources.py`
- `tests/unit/test_resource_processing_acceptance.py`
- `tests/unit/test_learning_resource_negative_paths.py`
- `tests/unit/test_resource_snapshot_publication.py`
- `tests/server/test_processing_run_concurrency.py`
- `tests/unit/test_learning_resource_upload_cleanup.py` (new)
- `docs/chatgpt/designs/learning_resource_phase2_lifecycle_contract_design.md`
- `docs/chatgpt/implementation/learning_resource_phase2_staged_implementation_plan.md`
- `docs/learning_platform_Arch_Eng_Recommendations.md`

## 4. Final validation evidence

Luna reports that validation was executed against exact HEAD `38b7a37f1fcb1a53b70d3b8b2ea035701af68615`, with no repository modifications, commits, or pushes during validation.

### 4.1 Checkout and working tree

- Commands: `git rev-parse HEAD`; `git status --short --branch`.
- HEAD: `38b7a37f1fcb1a53b70d3b8b2ea035701af68615`.
- Branch: `feat/learning_resource_design`.
- Working tree: clean.
- Exit code: 0.

### 4.2 Focused Learning Resource suite

Command:

```bash
pytest -q \
  tests/unit/test_learning_resource_negative_paths.py \
  tests/unit/test_resource_processing_acceptance.py \
  tests/unit/test_resource_snapshot_publication.py \
  tests/unit/test_learning_resource_upload_cleanup.py \
  tests/unit/test_learning_resource_persistence.py \
  tests/unit/test_learning_resource_authorized_reads.py \
  tests/unit/test_document_persister_append_only.py \
  tests/unit/test_processing_run_repository.py \
  tests/unit/test_document_ownership_authorization.py
```

Result: **64 passed, 0 failed, 0 skipped**, 1 existing FastMCP import-fallback warning; 13.44 seconds; exit code 0. Luna identifies this as the complete focused Resource suite for the covered upload, metadata, attachment, processing/reprocessing, authorization, negative-path, publication, persistence, and cleanup behaviors.

### 4.3 Ruff

Production command covered the Resource route, config, Resource services, publication service, Resource model/repository, document-process repository, document runner/structure, poller, and `lp030_resource_revision_actor_principal.py`.

Result: **All checks passed**, 0 violations, 0 warnings; exit code 0.

Changed-file command covered:
- `src/learning_platform/api/routes/learning_resources.py`
- `tests/server/test_processing_run_concurrency.py`
- `tests/unit/test_learning_resource_negative_paths.py`
- `tests/unit/test_learning_resource_upload_cleanup.py`
- `tests/unit/test_resource_processing_acceptance.py`
- `tests/unit/test_resource_snapshot_publication.py`

Result: **All checks passed**, 0 violations, 0 warnings; exit code 0.

### 4.4 Book/document regression

Command:

```bash
pytest -q \
  tests/unit/test_book_revision_repository.py \
  tests/unit/test_book_revision_persistence_models.py \
  tests/unit/test_book_revision_readiness.py \
  tests/unit/test_book_assembler_boundaries.py \
  tests/unit/test_book_revision_pipeline.py \
  tests/server/test_poller_db_state.py
```

Result: **66 passed, 13 deselected, 0 failed**, 1 existing FastMCP import-fallback warning; 3.66 seconds; exit code 0.

### 4.5 PostgreSQL concurrency

- PostgreSQL 16.15 Docker container: `learning_platform_db_testing`, endpoint `localhost:5433`.
- Dedicated database: `book_redesign_agent_test`.
- Fresh database setup, LP migrations through `lp030`, and external database drop/absence verification were reported.
- Command: `DATABASE_URL=postgresql+asyncpg://<redacted>@localhost:5433/book_redesign_agent_test pytest -m server tests/server/test_processing_run_concurrency.py`.
- Result: **2 passed, 0 failed, 0 errors, 0 skipped, 0 warnings**; 0.47 seconds; exit code 0.
- Covered idempotent concurrent ResourceRevision creation and single-CAS-winner concurrent same-document publication.
- An initial attempt using a differently named database was rejected by the fixture guard before test execution; that database was cleaned up. The required guarded database rerun passed.

### 4.6 Validation provenance and limitations

- Executor: Luna (reported results); ChatGPT independently inspected the exact commit ancestry and one-line diff but did not execute these commands.
- Exact checkout: confirmed by Luna for every reported command.
- Repository modifications during validation: none reported.
- The `lp030` migration upgrade/downgrade/re-upgrade rehearsal was previously reported against the original B2 validation head, not rerun in this final B2-R1 report. The migration file was not changed by B2-R1; this is retained as prior evidence, not represented as an exact-final-HEAD rerun.
- Full live end-to-end upload → PDF processing → publication → permission revocation → reprocess was not executed.
- Preservation of an already-published revision after a real processing failure was not exercised end-to-end.
- Existing populated ResourceRevision preservation during migration was not demonstrated by the earlier migration rehearsal because no pre-existing revisions were present.
- These are residual evidence limitations, not failures in the reported focused gates.

## 5. Upload cleanup contract

- Failure before commit attempt: remove the new upload directory best-effort.
- Deterministic `IntegrityError`: rollback; if rollback succeeds, remove the new upload directory best-effort.
- Other SQLAlchemy errors after commit attempt: preserve uploaded bytes because the commit outcome may be ambiguous.
- If rollback itself fails, preserve uploaded bytes because the database outcome is not established.

No cleanup worker or durable retry mechanism is introduced.

## 6. Scope and safety

No host application or other repository changes. No outbox, event bus, cleanup worker, reconciliation subsystem, or new retry infrastructure. No Book redesign. No production database operation, merge, or deployment.

## 7. Final qualification status

**QUALIFIED — B2-R1 COMPLETE at `38b7a37f1fcb1a53b70d3b8b2ea035701af68615`.**

The focused Learning Resource suite, production Ruff, B2-R1 changed-file Ruff, Book/document regression suite, and PostgreSQL concurrency qualification all passed as reported by Luna against the exact requested checkout. ChatGPT independently verified the commit ancestry and exact one-file/one-line test-contract diff.

Qualification is limited to the stated focused gates. It is not a claim that the full live Resource lifecycle or all migration/data-preservation scenarios have been exercised. The residual limitations are listed in §4.6. No merge, deployment, or production migration is authorized by this qualification.


## 8. Timing checkpoint

- Authorization/start: 2026-12-04T16:49:42Z.
- Checkpoint: 2026-12-04T16:56:05Z.
- Planned estimate: 45–75 minutes active engineering plus 20–35 minutes validation.
- Elapsed wall-clock time: 6 minutes 23 seconds.
- Active effort: not separately measured.
- Waiting/rework: not separately measured.
