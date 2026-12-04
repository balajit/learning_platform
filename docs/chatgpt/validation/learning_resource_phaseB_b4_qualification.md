# Learning Resource Phase B4 — Qualification Record

**Status:** Implementation in progress; Luna validation pending  
**Branch:** `feat/learning_resource_design`  
**Implementation checkpoint:** `365bb005b642d4a03522ecbe4e975b2acf71a30e`  
**B4 design:** `docs/chatgpt/designs/learning_resource_phaseB_b4_processing_orchestration_design.md`  
**Scope:** Complete B4 processing orchestration qualification. No merge, deployment, or production migration is authorized.

## Qualification order and dependencies

1. **Acceptance API contract:** permission checks, required Resource-scoped idempotency, exact replay, fingerprint conflict, active-operation exclusion, status authorization/non-disclosure, terminal retry, new attempt correlation and actor provenance.
2. **Worker/poller/recovery identity:** fail-closed bidirectional typed identity/provenance checks, source receipt binding, retry lineage, and Book-path isolation.
3. **Source integrity:** Task 2A/2B/2C complete at the preceding source-integrity checkpoint; exact verified execution-copy usage is covered by the real PyMuPDF/DB integration test and runtime reader guards.
4. **Publication completeness:** only a fully processed Resource run with complete durable page/unit evidence and exact run artifacts can create a ResourceRevision; failed, incomplete, or source-digest-mismatched runs must not publish.
5. **Database qualification:** SQLite migration chain and PostgreSQL lp032 migration rehearsal, Resource enqueue concurrency, publication CAS, transaction rollback and restart/recovery.
6. **Regression and evidence reconciliation:** full focused Resource suite, Book/document regression suite, exact HEAD, warnings, DB cleanup, and outstanding-risk disposition.

## Implementation changes in this qualification pass

### Acceptance service and API

- Resource processing status now validates the typed `DocumentProcessRow`, `ProcessingRun`, Resource/document/organization binding, initiating actor provenance, source-integrity policy, receipt tuple/digest, and retry lineage.
- Exact enqueue replay validates the existing process/run binding before returning the original acceptance IDs. Replay is checked before lifecycle/file preconditions and remains subject to current authorization.
- Enqueue and explicit retry recheck the required current permissions after acquiring the CanonicalDocument-then-Resource locks, closing the preflight-to-acceptance revocation window. Retry revalidates the source tuple after locking, checks the idempotency replay before terminal-state/lifecycle checks, and rejects active work.
- Explicit retry creates a new process/run, preserves operation and receipt provenance, records the failed parent/root lineage, and attributes the new attempt to the currently authorized retrying principal rather than copying the previous actor.
- Retry now verifies the parent process and parent run are terminally failed and checks root lineage.
- Initial/reprocess/retry endpoints accept the header as optional input only so the shared validator can return a controlled HTTP 400 for missing/invalid keys rather than FastAPI's generic missing-header 422.
- Status and retry persistence failures are mapped to service-unavailable responses; status consistency failures return a sanitized conflict detail rather than internal validator messages.
- Status retryability is derived from terminal failure plus current lifecycle eligibility: no active same-source operation, source still present, and the original initial/reprocess revision precondition still holds. It is a lifecycle classification, not an authorization grant.
- Transaction failure tests cover failure after both run/queue flush but before commit, failure before commit, and ambiguous commit acknowledgement during explicit retry with exact replay and no duplicate attempt.
- API tests cover successful initial publication followed by reprocess acceptance, exact replay of both operations after publication and across authorized principals without changing the original actor, reprocess explicit retry and lineage, current-permission rechecks after preflight/locks, and retryability suppression while a retry child is active.

### Worker and poller

- Poller reconciliation rejects Resource typed identity with missing Resource run provenance, missing run correlation, document mismatch, or typed identity/provenance mismatch.
- Poller completion applies the same Resource identity/receipt/retry-lineage validation and cannot route a typed Resource queue row through the Book path.
- Pending queue rows are claimed with a conditional `UPDATE ... WHERE status='pending' RETURNING id`; the poller checks the claim result before running work, preventing two pollers from executing the same process concurrently.
- Automatic transient retries resume the same process/run and stop at the existing per-process retry limit; an attachment failure with otherwise complete units leaves the queue pending and creates no revision.
- Pending-batch and restart-recovery failures are isolated per queue row; malformed rows remain unresolved and are logged without preventing later independent rows from progressing.
- Legacy non-Resource queue rows with all Resource typed fields null and no Resource operation marker retain the existing Book path.

### Publication integrity

- Publication now validates the durable DocumentProcess/ProcessingRun/Resource tuple through the shared Resource contract validator.
- Publication rejects a failed queue row.
- Publication no longer trusts `detail_json` alone. It verifies:
  - at least one planned DocumentUnit and all units in `complete` state;
  - exact page-number coverage for each unit;
  - every page has full-depth layout and extraction payloads;
  - required segment/detect/resolve/verify stage statuses are complete;
  - exact selected LearningUnit versions match persisted run-produced versions;
  - a KnowledgeGraph exists for the exact run;
  - the selected StudyPlan, source snapshot, and run artifact tuple belong to the exact document/run;
  - the snapshot has a persisted source archive identifier;
  - receipt-backed snapshot `metadata_json.extraction.source_sha256` equals the immutable upload receipt digest (the snapshot's separate `source_digest` remains the canonical payload digest).
- The existing caller-owned transaction still owns publication CAS, ResourceRevision insertion, and rollback.
- Terminal outcome validation is shared by status, worker completion, and poller recovery: a `published` run must have a ResourceRevision for the exact selected snapshot; `superseded` and `failed` runs must not have a ResourceRevision.
- An incomplete reprocess negative case proves the prior published pointer and ResourceRevision remain current when a later attempt contains a failed unit.

### Migration and PostgreSQL concurrency

- lp032 uses SQLite-only view preservation around SQLite's batch table rebuild. PostgreSQL uses native additive `ALTER TABLE` operations and leaves `v_document_health` untouched, preserving its owner, grants, options, and comments instead of dropping/recreating it.
- Migration chain/rehearsal tests now target lp032 and seed a pre-lp032 generic DocumentProcess row to prove all five additive nullable Resource identity columns remain NULL while legacy queue identity survives.
- Added PostgreSQL-only concurrent enqueue/retry tests for same-key replay, distinct-key active-operation exclusion, same-key/different-operation conflict, same-key retry replay, distinct-key retry exclusion, and atomic single-worker claim. The tests are restricted to the disposable `book_redesign_agent_test` database; the external qualification runner owns cleanup.

## Changed production files

- `src/learning_platform/infrastructure/persistence/repositories/document_process.py`
- `src/learning_platform/services/learning_resource_processing_service.py`
- `src/learning_platform/services/resource_processing_contract.py`
- `src/learning_platform/api/routes/learning_resources.py`
- `src/learning_platform/poller.py`
- `src/learning_platform/services/resource_snapshot_publication.py`
- `alembic.lp/versions/lp032_resource_processing_identity.py`

## Changed/added test files

- `tests/api/test_learning_resource_source_upload_api.py` (expanded for successful reprocess/replay and reprocess retry, exact replay after failure, pre-commit/run-flush rollback, ambiguous process/retry commit, missing key, active conflict, status non-disclosure, preflight-to-lock permission revocation, lifecycle-accurate retryability, cross-principal replay, retry actor and multi-attempt lineage)
- `tests/unit/test_resource_processing_poller.py` (added for identity, automatic retry limit, attachment failure, terminal publication, restart recovery, and per-row isolation)
- `tests/unit/test_resource_snapshot_publication.py` (expanded for failed/incomplete publication, prior-revision preservation, page/stage/lesson/graph/archive evidence, receipt digest, CAS and rollback)
- `tests/unit/test_lp_migration_chain.py`
- `tests/unit/test_lp017_migration_rehearsal.py`
- `tests/server/test_resource_processing_concurrency.py`

Task 2 source-integrity tests remain:
- `tests/unit/test_resource_source_integrity.py`
- `tests/unit/test_resource_source_integrity_integration.py`

## Luna validation commands

Run Ruff on all changed Python files, then:

```bash
pytest -q \
  tests/api/test_learning_resource_source_upload_api.py \
  tests/unit/test_resource_processing_acceptance.py \
  tests/unit/test_resource_processing_poller.py \
  tests/unit/test_resource_snapshot_publication.py -vv

pytest -q \
  tests/unit/test_resource_source_integrity.py \
  tests/unit/test_resource_source_integrity_integration.py \
  tests/unit/test_resource_processing_acceptance.py \
  tests/unit/test_resource_processing_poller.py \
  tests/unit/test_resource_snapshot_publication.py \
  tests/unit/test_document_extraction.py \
  tests/unit/test_extraction_resource_limits.py

pytest -q \
  tests/unit/test_lp_migration_chain.py \
  tests/unit/test_lp017_migration_rehearsal.py
```

Then run the complete focused Resource suite, including upload storage/cleanup, negative paths, persistence, authorized reads, append-only persister, processing-run repository, and document ownership authorization tests. Run the established Book/document regression suite unchanged.

### PostgreSQL lp032 migration rehearsal

Use a disposable PostgreSQL database only. Do not point this rehearsal at a shared, staging, or production database.

**Operational precondition:** drain/stop the Resource worker and ensure there are no pending or processing pre-lp032 Resource queue rows before applying lp032. Those older rows do not contain the approved typed Resource identity or B4 idempotency fingerprint; the new poller intentionally fails closed rather than treating Resource provenance with NULL typed fields as Book work. Historical terminal rows may remain NULL. No synthetic idempotency key or provenance backfill is authorized.

1. Upgrade to `lp031`.
2. Seed a generic legacy `lp_document_process` row associated with an existing document/run.
3. In the view-present database, record the `v_document_health` definition, owner, grants/ACL, reloptions/security options, and comments.
4. Upgrade to `lp032`.
5. Verify the five new columns exist, the legacy queue row and its existing values are unchanged, all five new Resource fields are NULL, and the health view's definition, owner, grants/ACL, options, and comments are unchanged.
6. Verify the composite Resource/document and Resource/organization foreign keys, all-or-none Resource field check, operation check, digest checks, and Resource-scoped unique idempotency constraint.
7. Repeat the upgrade in a separate disposable database where `v_document_health` is absent; lp032 must succeed and leave the view absent.
8. Downgrade to `lp031`; verify the five columns/constraints are removed and the legacy queue row remains.
9. Re-upgrade to `lp032`; verify schema and row state again.
10. Drop both disposable databases and verify they no longer exist.

### PostgreSQL concurrency and cleanup

```bash
pytest -m server -q \
  tests/server/test_resource_processing_concurrency.py \
  tests/server/test_processing_run_concurrency.py \
  tests/server/test_poller_db_state.py
```

The runner must confirm it used only `book_redesign_agent_test`, drop the disposable database, and verify the database is absent afterward.

## Evidence record

| Gate | Status | Evidence required |
|---|---|---|
| Task 2 source integrity (2A/2B/2C) | Validated by Luna | Prior checkpoint `c51f3d0d775776ac1692be1fad6f906ad7794561`; 24 source-integrity tests and 59 combined source/extraction tests reported passing |
| API acceptance/idempotency/status/retry | Implementation committed; pending | Ruff, API contract suite, exact replay after failure, ambiguous commit replay, authorization revocation, retry lineage/actor |
| Poller/worker/recovery provenance | Implementation committed; pending | Unit poller tests, focused Resource suite, Book regressions, restart/recovery server evidence |
| Publication completeness | Implementation committed; pending | Negative cases for failed units, missing pages, degraded verification, missing selected units/graph/archive, incomplete outcome and receipt digest mismatch; rollback/CAS tests |
| SQLite lp032 migration | Implementation committed; pending | Updated migration chain and rehearsal tests |
| PostgreSQL lp032 migration | Pending | Disposable-database upgrade/downgrade/re-upgrade and absent/present view checks |
| PostgreSQL Resource enqueue concurrency | Implementation committed; pending | Server tests and verified database cleanup |
| Full Resource + Book/document regressions | Pending | Exact commands, counts, warnings, and exact tested HEAD |

## Qualification rule

B4 is not qualified until every gate above has execution evidence against the exact implementation HEAD, the full focused Resource and Book/document regressions pass, and the PostgreSQL disposable database is confirmed dropped. Report tests executed by Luna separately from ChatGPT's source inspection. No merge, deployment, or production migration is authorized by this record.
