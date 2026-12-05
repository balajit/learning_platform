# B5 — Snapshot Publication Integration and Recovery Validation Plan

**Status:** B5-A through B5-F test implementation committed; Luna validation pending  
**Date:** 2026-12-05  
**Repository:** balajit/learning_platform  
**Branch:** feat/learning_resource_design  
**Planning baseline:** aba37d9af2a0d49c5bf5070ee3cab8de661131ee  
**Owner authorization:** 2026-12-05T00:45:06Z  
**Executor:** Luna executes the validation commands and reports raw results. ChatGPT authors/reviews bounded test changes and independently reviews evidence; it must not claim Luna's commands were executed by ChatGPT.

---

## 1. Purpose

B5 qualifies the existing Resource snapshot-publication lifecycle across the real processing path, transaction failure, restart recovery, reprocessing, and concurrency.

This is a **test and qualification slice**, not a publication redesign. The approved B1 lifecycle contract and current implementation remain authoritative. B5 must establish whether the implementation satisfies those contracts under integrated and failure conditions.

Central invariant:

> A ResourceRevision is created only for the exact successful ProcessingRun, CanonicalSourceSnapshot, and selected run artifact that wins the document-scoped publication CAS. The canonical current-run pointer and corresponding ResourceRevision are committed atomically. Failed, incomplete, or superseded attempts do not create a ResourceRevision or displace the previously published Resource revision.

## 2. Scope and constraints

### In scope

- Real Resource upload/acceptance through the actual worker/poller and document pipeline to publication.
- Atomicity of snapshot/artifact publication, current-run pointer, run publication status, and ResourceRevision.
- Recovery when publication committed but queue completion did not.
- Failed and successful reprocessing with append-only revision behavior.
- Duplicate delivery and concurrent publication behavior.
- Resource/Book compatibility and focused regression gates.
- Validation evidence, exact commands, warnings, database lifecycle, and residual-risk recording.

### Explicitly out of scope

- Production behavior changes unless a concrete defect is found and separately approved.
- New migrations or persistence-model changes.
- Outbox, event bus, new worker, reconciliation subsystem, or retry subsystem.
- Book Redesign work or unrelated full-suite failures.
- Host application integration.
- Merge, deployment, or production database operations.

If a test exposes a production defect, stop and report the root cause, affected invariant, minimal correction, and required regression evidence. Do not silently modify production code under this qualification authorization.

### Non-negotiable invariants

1. CanonicalDocument identity remains stable for the attached source; upload ID is not document identity.
2. Resource publication uses the existing Resource-specific attachment/publication path and does not depend on Book readiness or create a BookRevision.
3. The document-scoped ProcessingRun CAS remains the single publication winner mechanism.
4. Lock order remains CanonicalDocument before Resource.
5. The caller owns the transaction; publication coordinator/repositories do not commit independently.
6. The current pointer and matching ResourceRevision are atomic.
7. Failed, incomplete, or superseded candidates create no ResourceRevision.
8. A prior published ResourceRevision remains current after a failed reprocess.
9. A committed publication recovered after queue-completion interruption is reconciled without extraction rerun or duplicate revision.
10. The legacy Book path remains compatible and continues to use its existing Book-specific readiness/publication behavior.

## 3. Source baseline and call path

The source audit was performed against baseline aba37d9af2a0d49c5bf5070ee3cab8de661131ee.

Primary production paths inspected:

- src/learning_platform/pipeline/document/runner.py
- src/learning_platform/pipeline/document/structure.py
- src/learning_platform/poller.py
- src/learning_platform/services/resource_snapshot_publication.py
- src/learning_platform/infrastructure/persistence/repositories/processing_run.py
- src/learning_platform/infrastructure/persistence/repositories/learning_resource.py
- src/learning_platform/services/learning_resource_processing_service.py

Resource worker path under test:

1. FilePoller claims the persisted DocumentProcess row and creates/resumes the associated ProcessingRun.
2. FilePoller invokes pipeline.document.runner.run_pipeline.
3. The runner selects Resource-owned execution from persisted server-created Resource operation provenance; it must not infer Resource mode from caller-supplied identity or incidental fields.
4. Resource execution reaches structure.attach_resource and shared pagewise canonical persistence.
5. Canonical source snapshot, selected run artifact, and run-scoped canonical outputs are persisted.
6. ResourceSnapshotPublicationService.publish_for_run() runs in the caller-owned SQLAlchemy transaction.
7. The coordinator validates exact evidence, invokes ProcessingRunRepository.publish_run() CAS, and creates the matching ResourceRevision only for the winner.
8. The transaction commits. FilePoller subsequently marks the DocumentProcess row completed in its queue lifecycle.

Important transaction nuance: pagewise/unit extraction evidence can be committed before the final attachment/publication transaction. B5 must prove that earlier run-scoped evidence is not externally treated as a published Resource revision, and that a failed final transaction can be retried without corrupting or publishing partial evidence.

Recovery states to qualify:

- Published ProcessingRun + exact ResourceRevision + queue row not completed: complete the existing queue row without rerunning extraction.
- Completed run not yet published: reconcile publication using its selected evidence, subject to the same validation and CAS rules.
- Superseded run: no ResourceRevision; reconcile as terminal superseded.
- Failed run: reconcile as terminal queue failure.
- Published run without the exact matching ResourceRevision: fail closed.
- Uncommitted queued/running attempt after restart: resume the existing attempt according to existing retry/requeue behavior; never transition a published run back to running.

## 4. Existing test inventory

Preserve these existing tests. Extend them only where B5 assertions fit naturally; otherwise add clearly named tests in the same modules.

### Publication and transaction tests

File: tests/unit/test_resource_snapshot_publication.py

- test_resource_publication_is_atomic_idempotent_and_records_actor
- test_pending_resource_queue_row_reconciles_after_publication
- test_failed_resource_queue_row_cannot_publish_complete_run
- test_completed_resource_run_is_published_during_restart_reconciliation
- test_incomplete_reprocess_preserves_previous_published_revision
- test_resource_cas_loser_creates_no_revision
- test_published_resource_run_without_revision_fails_recovery_closed
- test_incomplete_resource_evidence_cannot_publish
- test_resource_publication_rejects_missing_persisted_evidence
- test_receipt_backed_resource_snapshot_must_match_verified_digest
- test_revision_failure_rolls_back_snapshot_artifact_and_publication

File: tests/unit/test_processing_run_repository.py

- test_first_run_publication_sets_pointer_and_published_status
- test_stale_completed_candidate_is_superseded_without_switching_pointer
- test_failed_run_cannot_publish_or_change_existing_pointer
- test_republishing_same_current_run_is_idempotent
- test_publication_refuses_a_different_documents_run
- test_artifact_selection_refuses_snapshot_from_another_run
- test_repository_leaves_transaction_ownership_to_caller
- test_publication_pointer_and_status_rollback_together
- test_publication_without_book_revision_demotes_prior_book_marker

### Poller/recovery tests

File: tests/unit/test_resource_processing_poller.py

Relevant existing cases include:

- test_resource_attachment_failure_does_not_complete_or_publish
- test_failed_resource_run_is_reconciled_as_terminal_queue_failure
- test_resource_completion_rejects_published_run_without_exact_revision
- test_restart_recovery_isolates_invalid_resource_row_from_later_rows
- test_pending_batch_continues_after_one_row_raises
- test_resource_recovery_rejects_malformed_provenance_permutation
- test_resource_recovery_rejects_malformed_retry_lineage
- test_legacy_document_process_remains_on_non_resource_path

### Source integrity / actual runner test

File: tests/unit/test_resource_source_integrity_integration.py

- test_resource_pipeline_extracts_and_attaches_only_verified_pdf_bytes

This exercises actual PyMuPDF parsing, SQLite persistence, Resource runner/attachment, archive/snapshot/revision persistence, and source-reader instrumentation. It is not by itself proof of the complete upload API → worker → publication lifecycle.

### Existing PostgreSQL concurrency tests

File: tests/server/test_processing_run_concurrency.py

- test_concurrent_resource_revision_creation_is_idempotent
- test_concurrent_same_document_runs_have_one_cas_publication_winner

These are repository-level concurrency primitives. B5 must add or adapt an integrated Resource publication race if the existing tests do not prove the combined invariant.

### Resource acceptance and Book regression

- tests/unit/test_resource_processing_acceptance.py::test_accepted_resource_job_survives_later_permission_revocation
- Existing Book/document regression modules listed in §10.4.

## 5. B5-A — End-to-end successful Resource publication

**Priority:** High  
**Goal:** Prove the real accepted Resource upload reaches publication through the actual worker/poller and PDF pipeline, not by directly invoking the publication coordinator.

Add a test in the most appropriate existing integration/acceptance module, or create tests/integration/test_resource_publication_lifecycle.py if repository integration-test conventions and fixtures support it. Reuse existing application, database, storage, authorization, and poller fixtures; do not invent a parallel test harness.

Suggested test name:

    test_resource_upload_process_poller_publishes_exact_snapshot_and_revision

### Execution path

1. Create an organization and authorized principal using existing test factories/fixtures.
2. Create a Resource through the actual Resource API/service boundary.
3. Upload a valid multi-page PDF through the actual upload endpoint; retain upload receipt and source digest.
4. Accept processing through the actual Resource process API with a valid Idempotency-Key.
5. Capture accepted DocumentProcess ID, ProcessingRun ID, Resource ID, CanonicalDocument ID, and attached receipt identity from persisted state.
6. Execute the actual FilePoller worker path. Do not directly call publish_for_run() to make the test pass.
7. Allow real Resource runner, PyMuPDF extraction, attach_resource, snapshot selection, publication coordinator, CAS, and ResourceRevision write to execute.
8. Reload all state in a new session after commit.

### Required assertions

- Resource remains attached to the same CanonicalDocument ID established by upload/attachment contract.
- Accepted DocumentProcess, ProcessingRun, Resource, organization, and CanonicalDocument relationships are exact and mutually consistent.
- Run has the expected selected CanonicalSourceSnapshot and selected run artifact.
- Document current-run pointer references the exact winning ProcessingRun.
- ProcessingRun is in the published terminal state.
- Exactly one ResourceRevision exists for the Resource/run/snapshot tuple.
- Resource current revision resolves to that exact revision.
- Queue row reaches completed only after publication is durable.
- Receipt digest and source-integrity provenance correspond to the processed source.
- No BookRevision is created and no Book readiness gate is invoked for this Resource-owned operation.
- Do not assert absence of all Book compatibility marker updates; the shared document pointer may synchronize legacy Book current markers as specified by B1 §14.
- Record enough identifiers to diagnose mismatch without logging source bytes or secrets.

### Pass condition

One real API-accepted operation produces one exact published ResourceRevision, with all identifiers and pointers agreeing in committed database state.

## 6. B5-B — Publication transaction atomicity and failure injection

**Priority:** High  
**Goal:** Prove a failure during final Resource publication cannot leave a partial canonical pointer/revision publication.

Existing test test_revision_failure_rolls_back_snapshot_artifact_and_publication is the starting point. Extend it only if it does not already cover every assertion below.

### Required failure injection

Inject a deterministic failure at ResourceRevision insertion/flush after the publication coordinator has reached the CAS path but before the caller-owned transaction commits.

Also verify caller-owned transaction behavior by failing the final commit/transaction boundary where the existing fixture can do so deterministically.

Do not simulate an ambiguous commit as though it were a normal rollback. If commit outcome is ambiguous, first resolve durable state in a fresh session; do not assert rollback without evidence.

### Required assertions after deterministic rollback

Reload using a fresh session and prove:

- No ResourceRevision exists for the failed candidate run.
- Canonical current-run pointer has not advanced to the candidate.
- Candidate run is not durably marked published.
- Previous published ResourceRevision and current pointer remain unchanged.
- Snapshot/artifact rows written in the same attachment/publication transaction are rolled back.
- Pagewise evidence committed before that transaction remains run-scoped and cannot be read as the current published Resource revision.
- No queue completion is recorded for the failed publication attempt.
- A subsequent retry/recovery does not create duplicate snapshot/revision identity or publish incomplete evidence.

### Pass condition

Injected failure leaves no partially published state. Prior published state is unchanged, and a subsequent valid retry can complete under the existing lifecycle contract.

## 7. B5-C — Crash-window recovery after publication commit

**Priority:** High  
**Goal:** Prove the exact crash window between durable publication commit and DocumentProcess queue completion is safely recovered.

Seeded-state tests are necessary but not sufficient. Add a test that creates durable state through the real publication path, then deliberately stops before poller queue completion.

Suggested test name:

    test_restart_after_publication_commit_completes_queue_without_reprocessing

### Test choreography

1. Start with a valid accepted Resource operation and run it through real extraction/attachment/publication.
2. Arrange a deterministic test seam after the Resource publication transaction commits and before the queue row is marked completed. Prefer a narrow test hook/monkeypatch around the poller completion boundary; do not add production hooks solely for tests unless no existing boundary can be intercepted.
3. Simulate worker termination by abandoning the worker/session after publication commit. Do not roll back or delete committed publication state.
4. Verify in a fresh session that run and exact ResourceRevision are published while queue row remains incomplete.
5. Instantiate a fresh poller/recovery execution using a new session/worker instance.
6. Run normal startup recovery or pending-row reconciliation.

### Required assertions

- Existing DocumentProcess row is completed; no replacement row is created.
- Already-published ProcessingRun remains published and is never transitioned back to running.
- Exact ResourceRevision remains the only revision for that run/snapshot.
- Document current-run pointer does not change.
- Extraction, page processing, archive creation, and attachment are not rerun. Prove with call counters/spies at runner/extraction boundary, not merely by asserting IDs did not change.
- No new ProcessingRun, snapshot, or ResourceRevision is created during recovery.
- A later duplicate poll/delivery remains idempotent.

### Pass condition

Restart completes the original queue row using committed publication evidence only, without reprocessing or creating a second revision.

## 8. B5-D — Failed reprocess preservation and successful append

**Priority:** High  
**Goal:** Prove append-only Resource revision semantics across a real prior publication, failed reprocess, and subsequent successful attempt.

Existing test test_incomplete_reprocess_preserves_previous_published_revision is a useful unit-level baseline. B5 must establish behavior across the actual Resource processing lifecycle.

Suggested test name:

    test_failed_reprocess_preserves_current_revision_and_successful_retry_appends

### Test choreography

1. Create and process a Resource through B5-A to obtain real published revision R1.
2. Record R1 ID, run ID, snapshot ID, document current-run pointer, and Resource current-revision selection.
3. Initiate reprocessing through actual Resource API with a new idempotency key.
4. Inject deterministic extraction/attachment/publication failure after attempt acceptance. Choose a failure point proving no candidate revision can be published; document exact injection boundary.
5. Reconcile failed attempt through normal poller/recovery path.
6. Assert R1 remains current and unchanged.
7. Initiate a new valid explicit retry/reprocess operation using API contract and fresh idempotency key where required.
8. Execute real worker path and allow successful publication.

### Required assertions

After failed attempt:

- R1 still exists with identical immutable identity and content tuple.
- Resource current revision still resolves to R1.
- Canonical current-run pointer still references last successful published run.
- Failed attempt has no ResourceRevision.
- Failed attempt does not mutate or delete R1.
- Queue/run terminal state reflects failure, not success.

After successful retry:

- Exactly one new ResourceRevision R2 is created for successful run/snapshot.
- R2 is current; R1 remains persisted and unchanged as historical revision.
- R2 references exact successful run/snapshot/artifact.
- Failed attempt remains failed and is not retroactively published.
- No BookRevision or Book readiness dependency is introduced.

### Pass condition

A real failed reprocess cannot displace previous current revision; a later successful operation appends exactly one new revision.

## 9. B5-E — PostgreSQL publication concurrency and idempotency

**Priority:** High  
**Goal:** Prove the combined publication invariant under PostgreSQL concurrency.

Preserve existing tests:

- tests/server/test_processing_run_concurrency.py::test_concurrent_resource_revision_creation_is_idempotent
- tests/server/test_processing_run_concurrency.py::test_concurrent_same_document_runs_have_one_cas_publication_winner

Add an integrated Resource-level race test if existing tests do not cover concurrent invocation of publication coordinator and revision writer as one logical operation.

Suggested tests:

- test_concurrent_same_resource_run_publication_creates_one_exact_revision
- test_concurrent_competing_resource_runs_publish_one_winner_and_preserve_prior_revision

### Required race cases

**Same Resource/run/snapshot, concurrent duplicate publication**
- Two independent sessions attempt publication for exact same Resource/run/snapshot.
- Exactly one matching ResourceRevision exists.
- Both callers observe a consistent terminal outcome; no duplicate revision or conflicting current pointer is possible.
- Final revision points to exact run/snapshot/artifact.

**Competing runs for one CanonicalDocument**
- Begin with a previously published ResourceRevision.
- Two distinct candidate runs for same document compete to publish.
- Document-scoped CAS permits only one winner.
- Loser is terminal superseded and creates no ResourceRevision.
- Winning ResourceRevision and document pointer agree exactly.
- Previously published revision remains in history and is not mutated.
- No stale candidate can move pointer backward.

**Snapshot substitution**
- A run must not publish a snapshot selected by another run or a different Resource/document tuple.
- Assert rejection/fail-closed behavior using persisted state after attempt.

### Execution constraints

- Tests must run against PostgreSQL using independent database sessions/connections and real transaction boundaries.
- SQLite, mocks, and sequential calls do not satisfy this concurrency gate.
- Use a fresh disposable database with repository-required prerequisite tables and Alembic schema through current required migration revision (planning baseline is lp032 unless branch migration head has advanced).
- Follow existing server fixture database guard. Never use a production/shared database.
- Do not call broad metadata drop_all() against unrelated dependent objects. External test runner owns disposable database creation and unconditional drop.

### Pass condition

PostgreSQL run demonstrates one winner, exact tuple binding, no duplicate revision, and preservation of previous current revision across concurrent attempts.

## 10. B5-F — Regression and compatibility gates

Run focused B5 tests first, then these regression groups. Adjust only if branch test layout changed; record adjustment and reason.

### 10.1 Changed-file Ruff

Run Ruff on every changed Python source/test file. No blanket noqa additions or warning suppression to make the gate pass. Record exact command and result.

### 10.2 Focused publication / poller / source integrity

    pytest -q \
      tests/unit/test_resource_snapshot_publication.py \
      tests/unit/test_processing_run_repository.py \
      tests/unit/test_resource_processing_poller.py \
      tests/unit/test_resource_source_integrity.py \
      tests/unit/test_resource_source_integrity_integration.py

### 10.3 Resource acceptance and authorization regressions

    pytest -q \
      tests/unit/test_resource_processing_acceptance.py \
      tests/unit/test_learning_resource_authorized_reads.py \
      tests/unit/test_learning_resource_negative_paths.py \
      tests/unit/test_learning_resource_persistence.py \
      tests/unit/test_learning_resource_upload_cleanup.py \
      tests/unit/test_document_ownership_authorization.py

If a named file is absent at execution HEAD, report a repository-layout discrepancy and inspect current tree before modifying command. Do not silently omit it.

### 10.4 Book/document compatibility

Run existing B2 Book/document regression group:

    pytest -q \
      tests/unit/test_book_revision_repository.py \
      tests/unit/test_book_revision_persistence_models.py \
      tests/unit/test_book_revision_readiness.py \
      tests/unit/test_book_assembler_boundaries.py \
      tests/unit/test_book_revision_pipeline.py \
      tests/server/test_poller_db_state.py

The server-marked test must run with required database configuration and fixtures. If pytest configuration excludes server tests by default, explicitly report this group separately.

### 10.5 PostgreSQL concurrency

    pytest -m server -q tests/server/test_processing_run_concurrency.py

Run against disposable, migration-created PostgreSQL database described in §9. Record PostgreSQL version, database name, migration revision, connection configuration with credentials redacted, result, and teardown verification.

### 10.6 Complete configured default suite

Run only after focused and server gates:

    git rev-parse HEAD
    git status --short --branch
    ruff check .
    pytest -q
    git rev-parse HEAD
    git status --short --branch

Repository configured default pytest suite may exclude server and slow markers. Call this the **configured default suite**, not the complete universe of tests. Report collection errors separately from test failures. If known Book Redesign failures recur, list exact failing node IDs and traceback summaries and adjudicate whether they are within B5 scope; do not relabel a failing full suite as passing because failures are believed unrelated.

## 11. Luna execution protocol

Luna must execute validation against the exact commit containing final B5 test changes. Do not mix results from different checkouts.

### Before execution

    git fetch origin
    git checkout feat/learning_resource_design
    git status --short --branch
    git rev-parse HEAD
    git log -1 --oneline --decorate

- Confirm working tree is clean before starting.
- Record exact HEAD SHA.
- Confirm branch contains B5 plan and all intended test changes.
- If branch advanced beyond planning baseline, inspect intervening commits and re-evaluate affected source/tests before using this plan.
- Do not reset, rebase, cherry-pick, or discard user work.

### During execution

- Run gates in §10 in order.
- Preserve complete command output, exit codes, durations, warnings, and failing node IDs.
- For PostgreSQL, capture setup/migration/test/teardown output as one evidence record.
- Do not suppress warnings or use -W ignore.
- Do not repair a failing test or production source during validation. Stop, preserve failure, and report it for adjudication.
- If an environmental prerequisite is missing, report BLOCKED with exact missing prerequisite and command that could not run; do not report PASS.

### After execution

    git rev-parse HEAD
    git status --short --branch
    git diff --check

- Confirm HEAD did not change during validation.
- Confirm working tree remains clean. If tests generate tracked/untracked artifacts, report them and do not silently delete them.
- Verify disposable PostgreSQL database was dropped and is absent.
- Attach complete test output or stable evidence artifact path/reference.

## 12. Required Luna validation report

Luna's report must use this structure. Do not provide only a summary such as "all tests passed".

### A. Checkout identity

- Repository:
- Branch:
- Exact HEAD before tests:
- Exact HEAD after tests:
- Working tree before/after:
- Test executor and environment:
- Python version:
- OS/runtime:
- PostgreSQL version/database (if applicable):

### B. Results matrix

| Gate | Exact command / test node IDs | Result | Duration | Warnings | Evidence |
|---|---|---|---|---|---|
| B5-A E2E | | PASS / FAIL / BLOCKED | | | |
| B5-B atomicity | | PASS / FAIL / BLOCKED | | | |
| B5-C crash recovery | | PASS / FAIL / BLOCKED | | | |
| B5-D reprocess preservation | | PASS / FAIL / BLOCKED | | | |
| B5-E PostgreSQL concurrency | | PASS / FAIL / BLOCKED | | | |
| B5-F Ruff | | PASS / FAIL / BLOCKED | | | |
| B5-F focused Resource | | PASS / FAIL / BLOCKED | | | |
| B5-F Book/document | | PASS / FAIL / BLOCKED | | | |
| B5-F configured default suite | | PASS / FAIL / BLOCKED | | | |

### C. State evidence

For each B5-A through B5-E, record concrete Resource ID, CanonicalDocument ID, DocumentProcess IDs, ProcessingRun IDs, snapshot IDs, ResourceRevision IDs, and before/after current pointers as applicable. Redact credentials, tokens, and source contents.

### D. Failure and recovery evidence

- Exact injected failure point:
- Database state before injection:
- Database state after rollback/restart:
- Prior revision preservation:
- Whether extraction reran (instrumentation/counter evidence):
- Whether duplicate process/run/snapshot/revision was created:
- Whether queue state matches run/publication state:

### E. PostgreSQL lifecycle evidence

- PostgreSQL version:
- Disposable database name:
- Required prerequisite schema:
- Alembic revision before/after:
- Confirmation schema was migration-created:
- Exact command and result:
- Database drop command/result:
- Independent confirmation database is absent:

### F. Warnings and failures

For every warning: category, exact text, originating module/file/line, whether application or dependency emitted it, and observed behavioral impact.

For every failure: exact node ID, traceback/root cause, whether B5-scoped, and whether it blocks qualification. Do not collapse collection errors, environment failures, and assertion failures into one count.

### G. Final disposition

Choose exactly one:

- **QUALIFIED** — every mandatory B5 gate passed on exact final HEAD.
- **QUALIFIED WITH ACCEPTED FOLLOW-UPS** — all mandatory invariants are proven; only explicitly owner-accepted non-blocking follow-ups remain.
- **NOT QUALIFIED** — one or more mandatory invariants failed or lack evidence.
- **BLOCKED** — required execution could not be completed due to documented environmental/access prerequisite.

List unverified requirements and residual risks. A test pass does not prove scenarios the test did not execute.

## 13. B5 qualification decision criteria

B5 may be qualified only if all are established:

1. B5-A proves a real accepted Resource upload is processed through actual worker/poller and produces one exact published ResourceRevision.
2. B5-B proves publication transaction rollback prevents partial publication and preserves prior current revision.
3. B5-C proves restart after publication commit completes existing queue row without extraction rerun or duplicate revision.
4. B5-D proves failed reprocess preserves prior current revision and successful subsequent processing appends exactly one new revision.
5. B5-E proves PostgreSQL concurrency yields one CAS winner and exact revision binding, with no duplicate or stale publication.
6. B5-F focused Resource, Book/document, Ruff, and PostgreSQL gates pass; configured default suite is reported honestly, including unrelated failures.
7. All results are from same exact final HEAD and final working tree is clean.
8. No unresolved high-severity defect or unproven mandatory invariant remains.

A partial test matrix is not qualification. If a gate cannot be completed, mark B5 NOT QUALIFIED or BLOCKED as appropriate and retain exact evidence gap.

## 14. Prior evidence and known limitations

B2-R1 validation record: docs/chatgpt/validation/learning_resource_phase2_b2_r1_remediation.md.

That record reports focused Resource tests, Book/document regressions, Ruff, and PostgreSQL concurrency at its stated historical commit. It explicitly did **not** demonstrate:
- Full live upload → PDF processing → publication → permission revocation → reprocess E2E.
- Preservation of an already-published revision after a real processing failure.
- Populated ResourceRevision preservation during migration.

B4 final qualification record: docs/chatgpt/validation/learning_resource_phaseB_b4_final_qualification_test_matrix.md.

B4 is qualified with accepted LOW warning follow-ups. The configured full repository suite was not clean due to reported Book Redesign failures outside B4 scope. B5 must report current observed state; historical B4 dispositions do not automatically classify new failures.

B5 planning baseline was lp032-era and no B5 migration was originally planned. PostgreSQL qualification subsequently exposed a concrete lp013 schema/ORM mismatch for `lp_graph_nodes.unit_id`: the migration retained a legacy FK to `lp_learning_units.id`, while the ORM and run-unit contract define the column as a logical `lp_learning_unit_identity.id`. The bounded lp033 correction replaces the legacy FK with the ORM-declared identity FK. Validate lp032 → lp033 on the disposable migration-created PostgreSQL database and prove that distinct identity/version IDs can be persisted. This is a required B5-F schema correction, not a fixture-only accommodation.

## 15. Change control and closure

- This plan is a validation specification, not authorization to change production code.
- Test-only changes must be traceable to B5-A through B5-F.
- Any production defect requires a separate proposed remediation and owner approval before implementation.
- No merge, deployment, or production migration is authorized.
- Final B5 qualification record should be added under docs/chatgpt/validation/ and the durable recommendation ledger updated with B5 findings, severity, disposition, and evidence references.
- Preserve distinction between tests executed by Luna, source inspection by ChatGPT, and assumptions not yet verified.


---

## 16. Implementation traceability and Luna handoff

**Implementation HEAD before this documentation update:** a2e8bb213c4cc0237d47e5adc2c0e2d25f49d0b5  
**Implementation status:** A–F test code and validation instructions authored; no production source or migration changes.  
**Execution status:** Not yet executed by ChatGPT. Luna must run the commands below against the exact implementation HEAD and provide raw evidence.

### 16.1 Ordered implementation record

The following commits were authored in the requested A → B → C → D → E → F order:

| Order | Work | Commit |
|---|---|---|
| A | Real upload API → process API → FilePoller → actual Resource PDF runner/attachment/publication | 3a34060615825c4b9b2d54070e2a8fd1745c937a |
| B | ResourceRevision insertion failure rollback; preserve prior revision and previously committed run-scoped page evidence | 5c89f01660f92a9e66c051473fa893823117d3e9 |
| C | Simulated worker termination after publication commit; restart recovery without extraction replay | 6febad706ab37d4fecc05603eea47910cb55b6a3 |
| D | Real initial publication, injected reprocess extraction failure, previous revision preservation, API explicit retry, successful append | c68b73eb21d1d1a1af3583690b3a71096e4c8b77 |
| E | PostgreSQL duplicate-publication race and competing Resource run CAS/revision race, including snapshot substitution rejection | b8b615e17e696316d91718ccc30a2eea0adafcd8; f28d4bf16180bed3d0cf91af318cfb6182e637bf |
| E refinement | Assert that the B5-D injected extraction failure was actually invoked | d89565c869bcc8dea5aea2b0763e94966eb46d70 |
| Test hardening | Normalize API response UUID strings before ORM primary-key lookups; strengthen R1 immutability assertions | f250dc48af1c8d33ac6a041dca28e5ac1b27a989; dd4f9dbe70cdbdd4350716361267d7906aecfcbc; f56da171c581650b3715993b4a80cdac5fd34b7c; 2fa8d14410cf2b4aee0f511f2d7592aa4838532f |
| Fixture hardening | Allow distinct Resource idempotency digests in shared evidence fixture and use them for competing runs | a5d7ebd0e686f37b14428399dfad7b6cadbd82ba; cf9b95465685cf1dfd173cdc0ec1b2cef44a29a7 |
| E refinement | Mark competing candidates completed before racing publication, respecting the one-active-DocumentProcess-per-source invariant | ac71dc6d968953db790cef0618795dc234e88f6c |
| A refinement | Create the B5-A Resource through the actual organization Resource creation API; add the required create permission to the test fixture | 0982724375ce72d3cf6ed8be32234fac18f2a58e |
| B refinement | Add deterministic final caller-owned commit failure and verify pointer/run/revision rollback | c224380027f64bb6d9513de14a8a0a98ff71d8ef |
| C refinement | Re-deliver the stale pre-crash queue object after restart and assert the completed row is a no-op | a2e8bb213c4cc0237d47e5adc2c0e2d25f49d0b5 |

The B5 plan itself was committed separately at bfc6fa3ee116105e4ea25b92a5214127c1f15533.

### 16.2 Implemented test nodes

**B5-A**
- tests/api/test_learning_resource_source_upload_api.py::test_resource_upload_process_poller_publishes_exact_snapshot_and_revision

The test creates a Resource through the organization Resource creation HTTP endpoint, generates a real PDF with PyMuPDF, uploads through the HTTP endpoint, accepts through the HTTP process endpoint, invokes FilePoller._try_process, and asserts the committed run/snapshot/artifact/current pointer/ResourceRevision/queue state. It makes the Book attachment path fail if invoked.

**B5-B**
- tests/unit/test_resource_snapshot_publication.py::test_resource_revision_insert_failure_preserves_prior_revision_and_run_evidence
- Existing baseline: tests/unit/test_resource_snapshot_publication.py::test_revision_failure_rolls_back_snapshot_artifact_and_publication

The new test first establishes R1, stages a reprocess and commits its pagewise evidence, then injects ResourceRevision insertion failure during the final publication transaction. It checks rollback of snapshot/artifact/CAS changes, preservation of R1, pending queue state, and survival of the second attempt's run-scoped page evidence. It then separately injects a deterministic failure at the caller-owned commit boundary and verifies that flushed publication state is rolled back.

**B5-C**
- tests/api/test_learning_resource_source_upload_api.py::test_restart_after_publication_commit_completes_queue_without_reprocessing

The test raises a BaseException-derived simulated worker termination at the _finish_single boundary after the actual runner has committed publication. A fresh poller performs startup recovery. Runner and unit-processing counters establish that extraction is not invoked a second time. The test then redelivers the stale pre-crash row to the restarted poller and proves the completed database row makes the duplicate delivery a no-op.

**B5-D**
- tests/api/test_learning_resource_source_upload_api.py::test_failed_reprocess_preserves_current_revision_and_successful_retry_appends

The test performs a real initial publication, injects a failure into page-unit extraction for an accepted reprocess, sets that attempt's retry limit to one so the failure becomes terminal, verifies R1 remains current, then uses the explicit retry API and real worker to publish R2. It asserts the failed run has no ResourceRevision and R1 remains unchanged.

**B5-E**
- tests/server/test_processing_run_concurrency.py::test_concurrent_same_resource_run_publication_creates_one_exact_revision
- tests/server/test_processing_run_concurrency.py::test_concurrent_resource_publication_cas_and_revision_are_one_atomic_outcome

Both tests use independent sessions and the PostgreSQL-only fixture. The first races duplicate publication of the same run/snapshot. The second establishes R1, races two reprocess candidates that share the same predecessor, and verifies one published winner, one superseded loser, one appended revision, and rejection of snapshot substitution.

The server tests reuse the evidence-seeding helpers from tests/unit/test_resource_snapshot_publication.py. The competing-run test marks each completed candidate process/run completed before the race so the test respects the production partial unique index allowing only one pending/processing process per canonical source. The two runs therefore race only at publication CAS. If Luna's environment cannot import that test helper module, report the collection failure; do not silently replace the helper or mark the concurrency gate passed.

### 16.3 Required B5-A through B5-E command

Run the four non-server integration/failure cases together:

    pytest -q \
      tests/api/test_learning_resource_source_upload_api.py::test_resource_upload_process_poller_publishes_exact_snapshot_and_revision \
      tests/unit/test_resource_snapshot_publication.py::test_resource_revision_insert_failure_preserves_prior_revision_and_run_evidence \
      tests/api/test_learning_resource_source_upload_api.py::test_restart_after_publication_commit_completes_queue_without_reprocessing \
      tests/api/test_learning_resource_source_upload_api.py::test_failed_reprocess_preserves_current_revision_and_successful_retry_appends

Then run the PostgreSQL concurrency gate:

    pytest -m server -q tests/server/test_processing_run_concurrency.py

### 16.4 B5-F changed-file Ruff command

    ruff check \
      tests/api/test_learning_resource_source_upload_api.py \
      tests/unit/test_resource_snapshot_publication.py \
      tests/server/test_processing_run_concurrency.py

This command supplements, and does not replace, the full regression commands in §10.

### 16.5 Final execution identity

Luna must first confirm the exact branch and implementation HEAD:

    git fetch origin
    git checkout feat/learning_resource_design
    git status --short --branch
    git rev-parse HEAD
    git log -1 --oneline --decorate

Code implementation HEAD before this documentation update:

    a2e8bb213c4cc0237d47e5adc2c0e2d25f49d0b5

This documentation update will itself advance the branch. Luna must execute against the latest branch HEAD after fetching, not check out the older code SHA above. If the branch advances again before execution, inspect the intervening commits and record the actual final HEAD. Do not reset or discard user changes. All mandatory B5-A through B5-F commands must be run against one exact final HEAD; record before/after SHA and clean working-tree state.

### 16.6 Current evidence limitation

No pytest or Ruff command has been executed by ChatGPT for these B5 implementation commits. The tests are authored, not yet demonstrated passing. In particular:

- The real PDF pipeline tests may expose environment/dependency or extraction-fixture issues.
- The PostgreSQL concurrency tests have not yet been executed against the disposable database.
- No production code has been changed to accommodate these tests.
- B5 remains **NOT QUALIFIED** until Luna supplies the required results and the evidence is independently reviewed.


### 16.7 PostgreSQL graph-node identity FK correction (lp033)

The B5 PostgreSQL concurrency fixture exposed that lp013 retained the historical single-column foreign key from `lp_graph_nodes.unit_id` to `lp_learning_units.id`, while the ORM maps `GraphNodeRow.unit_id` to `lp_learning_unit_identity.id` and lp013 also adds the run-scoped composite FK to `lp_document_processing_run_unit.identity_id`.

The intended domain meaning is the logical LearningUnit identity, not a particular version row. lp013 seeds each pre-existing LearningUnit's identity with its historical version UUID, so existing legacy graph-node values continue to resolve to the corresponding identity row. lp033 replaces the retained FK with the ORM-declared FK to `lp_learning_unit_identity.id`; the composite run-unit FK continues to enforce that a run-scoped graph node refers to an identity selected by that run. The ORM model and production graph repository already use the logical identity and require no change.

The shared evidence fixture now generates distinct `identity_id` and `version_id` values and persists `GraphNodeRow.unit_id=identity_id`. This deliberately proves that the schema no longer depends on identity/version UUID coincidence.

Required schema verification on the disposable PostgreSQL database after migration:
- `fk_lp_graph_nodes_unit_identity` exists on `lp_graph_nodes(unit_id)` and references `lp_learning_unit_identity(id)`.
- No single-column FK from `lp_graph_nodes.unit_id` to `lp_learning_units.id` remains.
- The composite `fk_lp_graph_nodes_run_unit_identity` remains and references `lp_document_processing_run_unit(processing_run_id, identity_id)`.
- The shared publication/concurrency evidence fixture inserts a graph node with distinct identity and version UUIDs.
- Upgrade lp032 → lp033 and run the PostgreSQL concurrency gate. lp033 is forward-only; downgrade must fail explicitly rather than restore a constraint incompatible with valid distinct identity/version values.
