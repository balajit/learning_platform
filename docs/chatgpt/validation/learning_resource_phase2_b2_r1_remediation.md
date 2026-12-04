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

## 4. Required validation

The following are **pending**; no results are claimed here.

1. Ruff over all B2 changed production and test files.
2. Focused Resource suite, including:
   - `tests/unit/test_learning_resource_negative_paths.py`
   - `tests/unit/test_resource_processing_acceptance.py`
   - `tests/unit/test_resource_snapshot_publication.py`
   - `tests/unit/test_learning_resource_upload_cleanup.py`
   - Existing Resource persistence/authorized-read, document-persister, and processing-run repository tests.
3. Existing Book/document regression suite.
4. PostgreSQL concurrency qualification against a dedicated disposable database. The runner must create the database, migrate through `lp030`, run pytest, capture its exit status, and drop the database in an unconditional cleanup/finally step. A pytest pass with teardown errors is not a pass.
5. `lp030` migration upgrade, schema inspection, downgrade, and re-upgrade on a disposable database.
6. Luna independent validation against the exact remediation HEAD, including source review and test output.

## 5. Upload cleanup contract

- Failure before commit attempt: remove the new upload directory best-effort.
- Deterministic `IntegrityError`: rollback; if rollback succeeds, remove the new upload directory best-effort.
- Other SQLAlchemy errors after commit attempt: preserve uploaded bytes because the commit outcome may be ambiguous.
- If rollback itself fails, preserve uploaded bytes because the database outcome is not established.

No cleanup worker or durable retry mechanism is introduced.

## 6. Scope and safety

No host application or other repository changes. No outbox, event bus, cleanup worker, reconciliation subsystem, or new retry infrastructure. No Book redesign. No production database operation, merge, or deployment.

## 7. Current qualification status

**INCOMPLETE — REMEDIATION IMPLEMENTED, NOT YET VALIDATED.**

Implementation changes and documentation updates are not evidence of correctness. B2 remains incomplete until the required commands execute successfully and Luna reports on the exact resulting commit.


## 8. Timing checkpoint

- Authorization/start: 2026-12-04T16:49:42Z.
- Checkpoint: 2026-12-04T16:56:05Z.
- Planned estimate: 45–75 minutes active engineering plus 20–35 minutes validation.
- Elapsed wall-clock time: 6 minutes 23 seconds.
- Active effort: not separately measured.
- Waiting/rework: not separately measured.
