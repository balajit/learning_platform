# B4 — Learning Resource Processing Orchestration Design

**Status:** DESIGN APPROVED — all six B4 owner decisions approved on 2026-12-04T19:16:47Z. Final adversarial refinements recorded; implementation boundary/authorization remains a separate gate.
**Date:** 2026-12-04
**Repository:** `balajit/learning_platform` only
**Branch:** `feat/learning_resource_design`
**Inspected source HEAD:** `b61e4807e91bb67fed8dde4cf65bbe6a43d74fa9` (application source unchanged by subsequent documentation-only commits)
**Governing sequence:** `docs/chatgpt/implementation/engineering_delivery_playbook.md` §7.2
**Prerequisite contract:** `docs/chatgpt/designs/learning_resource_phase2_lifecycle_contract_design.md`
**Technical lead:** ChatGPT
**Validation executor:** Luna, when explicitly assigned

---

## 1. Executive recommendation

B4 is **Processing orchestration**: define and complete one bounded Resource enqueue/status/retry contract with immutable provenance. Do not rewrite the processing engine or create a second queue.

B2 already implements substantial processing behavior:
- Organization-authorized initial-process and reprocess POST endpoints.
- Server-derived Resource, organization, initiating principal, operation, issuer/subject, and DocumentProcess correlation in ProcessingRun provenance.
- A DocumentProcess row and ProcessingRun created in the enqueue transaction.
- A per-document lock and an active-row partial unique index.
- Resource-aware FilePoller execution, completion, publication handoff, and restart reconciliation.
- Bounded automatic retries using DocumentProcess retry_count/max_retries.

The remaining B4 gap is the **public and durable orchestration contract** around those primitives: replay-safe acceptance, authorized status retrieval, explicit terminal-failure retry semantics, and exact behavior across duplicate requests, concurrency, failure, and restart. The recommendation is to extend existing identities and state transitions minimally, not introduce a new queue, outbox, or retry subsystem.

## 2. Source inspected and current behavior

Inspected at `b61e4807e91bb67fed8dde4cf65bbe6a43d74fa9`:
- `src/learning_platform/services/learning_resource_processing_service.py`
- `src/learning_platform/api/routes/learning_resources.py`
- `src/learning_platform/infrastructure/persistence/models/document_process.py`
- `src/learning_platform/infrastructure/persistence/models/processing_run.py`
- `src/learning_platform/infrastructure/persistence/repositories/document_process.py`
- `src/learning_platform/infrastructure/persistence/repositories/processing_run.py`
- `src/learning_platform/poller.py`
- `src/learning_platform/pipeline/document/runner.py`
- `src/learning_platform/services/resource_snapshot_publication.py`
- `tests/unit/test_resource_processing_acceptance.py`
- `tests/unit/test_resource_snapshot_publication.py`
- `tests/server/test_processing_run_concurrency.py`
- `tests/api/test_learning_resource_source_upload_api.py`
- B1 lifecycle contract and B4 playbook definition.

### 2.1 Enqueue

`LearningResourceProcessingService.enqueue_resource_processing()`:
1. Checks current persisted permissions: initial process requires `document.process` + `learning_resource.publish`; reprocess requires `document.reprocess` + `learning_resource.publish`.
2. Resolves the Resource in the requested organization.
3. Requires an attached document and locks the CanonicalDocument row.
4. Checks initial-vs-reprocess preconditions against the current ResourceRevision.
5. Resolves the attached source path and requires a file.
6. Rejects an already active DocumentProcess for that path.
7. Creates a DocumentProcess and a new queued ProcessingRun with server-derived provenance.

The API commits before returning 202 and returns Resource, document, process, and run IDs.

Concurrency protection currently consists of the document row lock plus the partial unique index `uq_lp_document_process_active_abs_path` for `pending/processing` rows. A duplicate active request is returned as 409, not as the original accepted response.

### 2.2 Status

The Resource router exposes process and reprocess POST endpoints, Resource metadata reads, and revision reads. It does **not** expose a Resource-specific processing status endpoint. The queue and run states are persisted, but callers have no Resource-scoped API contract to retrieve them.

### 2.3 Retry

The generic DocumentProcess machinery has:
- `retry_count` and `max_retries` (default 3);
- automatic in-place retry by returning the same DocumentProcess row to pending;
- resume state and stage markers;
- generic retry-chain helpers.

The Resource poller reuses the same queue row and ProcessingRun for automatic resume while the run remains queued/running. A failed ProcessingRun is reconciled as terminal failure. There is no Resource-specific user-initiated retry endpoint.

Important constraint: `DocumentProcessRepository.create_retry_entry()` reuses the original ProcessingRun. That is unsuitable as-is for a Resource retry because the immutable run provenance contains the original `document_process_id`, while the new queue row has a different ID; Resource runner/recovery explicitly requires exact equality. A terminal failed ProcessingRun also cannot transition back to running. A user retry therefore must not reuse that helper unchanged.

### 2.4 Provenance and recovery

The Resource discriminator and queue correlation are stored in ProcessingRun.provenance_json. The runner and poller verify `operation_type == "learning_resource"` and exact `document_process_id` association. The poller:
- resumes queued/running runs;
- attempts publication for a completed run with an exact selected snapshot;
- requires an exact ResourceRevision for published runs;
- completes superseded runs only when no revision exists;
- treats failed runs as terminal.

The existing Resource tests cover authorization-at-acceptance after permission revocation, publication idempotency/CAS, and one pending-row-after-publication recovery case. The API test directory currently contains the B3 source-upload API suite; no dedicated Resource processing API contract suite was found in the inspected directory.

## 3. Contract invariants

1. **Organization is authority.** Every enqueue, replay, status read, and explicit retry resolves the Resource in the requested organization and checks current persisted permissions appropriate to that operation.
2. **Accepted work is durable.** Once the enqueue transaction commits, later revocation does not cancel or re-authorize the accepted work (B1 decision).
3. **One accepted request maps to one queue/run pair.** A replay of the same idempotent request returns the original process and run IDs, including after completion or a lost response.
4. **No active duplicate execution.** Distinct requests for the same Resource/document cannot create concurrent active processing operations. The existing lock and partial unique index remain defense in depth.
5. **Immutable provenance.** Resource ID, organization ID, operation, initiating principal/issuer/subject, ProcessingRun ID, and queue-row correlation are server-derived and cannot be overwritten by clients or retries.
6. **Run identity follows lifecycle semantics.** A processing attempt that reaches terminal failed state is not reset to running. A new user-authorized retry creates a new ProcessingRun with a new DocumentProcess correlation.
7. **Automatic retry is bounded.** Transient in-place resume uses the same queue/run pair only while that run remains resumable (queued/running), and remains bounded by max_retries.
8. **Publication is not duplicated here.** B4 does not change B5's exact snapshot publication contract or B2's ResourceSnapshotPublicationService. A successful run continues through the existing publication path.
9. **Previous revision survives failure.** A failed reprocess creates no ResourceRevision and does not alter the current published revision.
10. **No Book dependency.** Resource processing does not create BookProcess, invoke Book readiness, or require Book state.

### 3.1 Stable source identity and processing-attempt identity — owner-confirmed

The owner has explicitly confirmed the following invariant for B4:

> If the attached source remains unchanged, all processing and publication recovery for that source must retain the same CanonicalDocument ID. A processing or publication failure must never cause creation of a replacement CanonicalDocument.

The lifecycle identities are intentionally distinct:

| Entity | Required behavior |
|---|---|
| CanonicalDocument | Reuse the Resource's existing attached document ID for every processing attempt against the unchanged source |
| DocumentProcess | Create a new durable queue/correlation row for each newly accepted processing attempt |
| ProcessingRun | Create a new run ID for each newly accepted processing attempt; never reset a terminal failed run |
| CanonicalSourceSnapshot | Create a new immutable snapshot for each processing attempt that reaches snapshot capture |
| ResourceRevision | Create only after the run is successfully published against its exact selected snapshot |
| Current published revision | Remains unchanged when processing fails, publication fails/rolls back, or a run is superseded |

This contract applies equally to:
- initial processing after source attachment;
- intentional reprocessing of the same attached source;
- explicit retry of a terminal failed initial-process or reprocess attempt;
- recovery after a committed run/publication boundary.

Automatic transient retry remains different: it resumes the same DocumentProcess/ProcessingRun while that run remains in a resumable queued/running lifecycle state. It does not allocate a new run or new snapshot identity merely because an execution attempt is resumed.

A retry must use the Resource's already-attached CanonicalDocument ID and the exact same canonical source path. It must not call a source-identity creation path in a way that can mint or substitute a document identity. The enqueue transaction must verify that the Resource attachment, CanonicalDocument row, source path, and any typed Resource/process binding all agree before accepting work.

**Explicit non-goal:** B4 does not define student StudyPlan assignment, continuity, adoption, migration, or progress preservation. The owner has deferred that concern as a separate high-priority architectural item. B4 must not change StudyPlan persistence or assignment behavior as a side effect.

### 3.2 Additional source-review constraints and design refinements

**CanonicalDocument binding must be explicit at the repository boundary.** The current DocumentProcessRepository.create_entry() calls _ensure_document_identity(abs_path, source_type), which resolves or creates a CanonicalDocument by source path. That generic behavior is appropriate for generic document ingestion, but Resource orchestration already has an authoritative resource.document_id. B4 must not rely solely on path inference to preserve that identity. Add an explicit optional document_id argument (or a narrowly scoped Resource-specific repository operation) so Resource enqueue:
- supplies the already-attached resource.document_id;
- verifies that the loaded CanonicalDocument exists and its stored source resolves to the exact attached source path;
- creates the ProcessingRun against that exact document ID;
- rejects any mismatch without creating a second CanonicalDocument.

The generic path-inference behavior for non-Resource callers must remain unchanged. This is a narrow Resource identity guarantee, not a general rewrite of document ingestion.

**Locking and concurrency.** The current Resource service locks the CanonicalDocument before creating a run; ProcessingRunRepository.create_run() also locks that document and captures expected_current_run_id from the current pointer. B4 should retain the CanonicalDocument row as the serialization point for Resource enqueue/retry. Do not add a Resource-first lock without a complete lock-order proof: publication currently locks the CanonicalDocument and later locks the Resource when creating the ResourceRevision. A document-first order avoids introducing a new inversion into the processing/publication path. The active-path partial unique index remains defense in depth; the idempotency unique constraint is a separate guarantee.

**Source-byte integrity is distinct from CanonicalDocument identity.** B3 persists the original PDF content SHA-256 in ResourceSourceUploadRow.content_sha256. The current B2 enqueue path checks that the attached file exists, but does not compare its bytes with that receipt before a new reprocess/retry. A stable path and CanonicalDocument ID alone cannot prove that the file contents remain unchanged. Recommended B4 behavior:
- for receipt-backed Resources, verify the attached file's SHA-256 against the immutable upload receipt at the worker boundary before extraction or snapshot creation;
- on mismatch, fail the new attempt with a stable source-integrity error, create no snapshot or ResourceRevision, and retain the same CanonicalDocument ID and previous published revision;
- do not repair the mismatch by creating a new CanonicalDocument or rewriting the receipt;
- for legacy attached Resources without a B3 receipt, preserve current compatibility and explicitly classify source-byte integrity as unverifiable rather than fabricating/backfilling a receipt.

This behavior is owner-approved. The implementation must verify the digest over the exact bytes consumed by extraction, not merely hash the path and then reopen it (which leaves a time-of-check/time-of-use gap). Use a private per-attempt immutable copy or a stream/file-handle design that guarantees the extractor consumes the verified bytes. Preserve the Resource's canonical source path and CanonicalDocument ID as logical identity. Record an immutable run policy in provenance: receipt-backed SHA-256 verification with receipt ID/digest, or legacy-unverified when no receipt exists. Surface legacy-unverified status explicitly; never fabricate/backfill a receipt. Test matching bytes, mutated bytes, missing source, receipt/document mismatch, mutation between verification and extraction, and legacy no-receipt attachment. If the existing path-based runner cannot guarantee same-byte consumption, include only the narrow runner input adaptation required to establish this invariant.

**Authorization catalogue.** learning_resource.view already exists in lp021_authorization_catalog.py; the status endpoint requires no new permission-catalog migration. It should still check current persisted permission on every request.

**Retry lineage.** DocumentProcessRow.original_process_id and root_process_id already provide a retry-chain representation. A Resource explicit retry should set original_process_id to the immediately failed attempt and preserve the root chain, while creating a new run and a new immutable document_process_id in provenance. Do not use the generic create_retry_entry() helper because it reuses the old ProcessingRun and conflicts with Resource provenance correlation.

**Run predecessor.** ProcessingRunRepository.create_run() locks the same CanonicalDocument and captures the currently published run as expected_current_run_id. A retry therefore gets a fresh CAS predecessor based on the still-current published run; it must not copy the failed run's stale predecessor blindly.

**Persistence refinement (proposed, not approved).** Prefer these nullable typed fields on lp_document_process:
- resource_id and organization_id, bound together by a composite FK to lp_learning_resource(id, organization_id);
- resource_id and the existing document_id, bound together by a second composite FK to lp_learning_resource(id, document_id), proving the queue row references the Resource's actual attached document;
- resource_operation (initial_process or reprocess), representing the underlying operation retained across explicit retries;
- idempotency_key_sha256 and request_fingerprint_sha256, both 64-character digests.

All five new typed fields are either NULL for legacy/non-Resource queue rows or populated for Resource request rows; the existing document_id must also be non-NULL for a Resource row. Add a unique constraint on (resource_id, idempotency_key_sha256); multiple NULL legacy rows remain valid under PostgreSQL and SQLite uniqueness semantics. Use the existing original_process_id for retry parent linkage; the request fingerprint includes whether the request is a first enqueue or a retry and, for retry, the failed parent process ID. Cross-check these typed fields against the ProcessingRun's immutable Resource provenance at creation, status reads, retry eligibility checks, and worker/recovery boundaries. The existing Resource table already has unique keys on (id, organization_id) and (id, document_id), so both composite FK targets are supported by the inspected ORM model. For receipt-backed processing, include the immutable receipt ID, expected SHA-256, and integrity policy in run provenance; for legacy no-receipt processing, record an explicit legacy-unverified policy.

The exact migration must be authored only after confirming the live migration head and testing SQLite/PostgreSQL DDL behavior. Current branch migration head is lp031; a B4 additive migration would be tentatively lp032.

## 4. Proposed API contract

### 4.1 Enqueue and idempotency

Keep the existing routes:
- `POST /organizations/{organization_id}/{resource_id}/process`
- `POST /organizations/{organization_id}/{resource_id}/reprocess`

Require an `Idempotency-Key` header, normalized and hashed using the same principles as B3. Scope the key to the Resource, not to the initiating principal. The persisted request fingerprint must include the operation and canonical document identity (and any other request parameters if later added).

Recommended behavior:
- First authorized request creates one durable acceptance record, one DocumentProcess, and one ProcessingRun in the same transaction; return 202 and their IDs.
- Exact same-key/same-fingerprint replay rechecks current authorization and returns the original acceptance response, even if the job is now completed or failed.
- Same key with a different operation/fingerprint returns 409.
- Different key while another operation for that document is active returns 409.
- Different key after a terminal operation may create a new operation only if initial/reprocess lifecycle preconditions still hold.
- Perform receipt lookup under the Resource/document lock before checking active-work or current-revision preconditions, so an exact replay is not rejected after the original operation changes state.

**Persistence recommendation:** extend the existing DocumentProcess acceptance identity with nullable Resource-specific typed columns (Resource FK, operation, key digest, request fingerprint) and a unique partial constraint on Resource + key digest. Preserve ProcessingRun.provenance_json as the immutable execution provenance and verify typed columns agree with it. This avoids a separate queue or receipt subsystem while allowing database-enforced replay uniqueness. Confirm migration-head and SQLite/PostgreSQL partial-index behavior before implementation.

### 4.2 Status

Add an organization-scoped read endpoint, recommended shape:

`GET /organizations/{organization_id}/{resource_id}/processing/{process_id}`

Require current `learning_resource.view`. Resolve the Resource in the organization, then verify the DocumentProcess → ProcessingRun → provenance/typed Resource binding exactly matches the requested Resource and organization. Do not trust a caller-supplied run/resource association.

Return a bounded response:
- resource_id, document_id, process_id, processing_run_id, operation;
- queue status and ProcessingRun status;
- created_at / updated_at;
- retry_count / max_retries;
- last_completed_stage and failed_stage where safe;
- stable error_code and a server-authored retryability classification.

Do not return raw exception text, stack traces, filesystem paths, issuer/subject, or internal provenance JSON. Cross-organization and mismatched IDs must not disclose whether another organization's process exists.

### 4.3 Explicit retry

Add an organization-scoped retry operation for a terminal failed Resource process, recommended shape:

`POST /organizations/{organization_id}/{resource_id}/processing/{process_id}/retry`

Require current permission composition matching the original operation:
- original initial process: `document.process` + `learning_resource.publish`;
- original reprocess: `document.reprocess` + `learning_resource.publish`.

Recommended semantics:
- Only a terminal failed Resource operation is eligible; pending/processing returns 409; published/completed/superseded is not retryable.
- Retry acceptance is a new user action and therefore rechecks current authorization. This does not alter the B1 rule for already accepted work.
- Create a **new** ProcessingRun and DocumentProcess row, with new immutable `document_process_id` provenance and a durable parent link to the failed process. Preserve the original operation type and Resource/document/organization binding. Reuse the exact CanonicalDocument ID already attached to the Resource; do not create or attach a replacement document.
- The new run captures the current published run as its expected predecessor. A failed reprocess leaves the prior published revision current.
- The retry request itself uses an Idempotency-Key and exact replay returns the same new acceptance.
- Do not call `create_retry_entry()` unchanged: it reuses the old ProcessingRun and violates Resource queue/run correlation. A dedicated Resource orchestration method may reuse lower-level repository primitives.

### 4.4 Automatic retry versus explicit retry

Keep these distinct:
- **Automatic retry:** bounded transient resume of the same DocumentProcess/ProcessingRun while the run remains queued/running; no new user request and no new run identity.
- **Explicit retry:** after terminal failure, current authorization is checked and a new DocumentProcess/ProcessingRun pair is accepted, linked to the failed attempt.

Do not reset a terminal failed ProcessingRun to queued/running. Do not create unbounded retries. Preserve existing max-retry policy unless evidence shows it is not correctly applied to Resource work.

## 5. Persistence and transaction design

No new queue table, outbox, event bus, or generic retry subsystem.

Recommended additive migration (tentative `lp032`, subject to migration-head inspection):
- nullable Resource-specific typed association and request idempotency fields on `lp_document_process`;
- unique Resource/key digest constraint/index;
- appropriate FK/check constraints ensuring Resource operation fields are all-null for non-Resource rows and complete/consistent for Resource rows.

Keep run provenance JSON server-derived and immutable after creation, including the queue correlation. Do not mutate the provenance of an existing run to point to a retry row.

Acceptance transaction:
1. authorize against current persisted organization membership/permissions;
2. resolve the Resource in the requested organization and read its attached CanonicalDocument ID;
3. lock the CanonicalDocument row first; then re-read/validate the Resource-to-document and Resource-to-organization binding (lock the Resource row second only if required by the concrete repository operation);
4. lookup the Resource-scoped idempotency key before state preconditions;
5. if exact replay, return existing process/run after current authorization; if key fingerprint differs, return 409;
6. validate initial/reprocess or terminal-retry preconditions;
7. create new ProcessingRun and DocumentProcess with matching typed fields and immutable provenance;
8. commit both atomically before returning 202.

The lock order is **CanonicalDocument first, Resource second**. The existing B2 enqueue path locks the CanonicalDocument. Publication also acquires the document lock before the Resource lock when creating a ResourceRevision. Reversing this order in B4 could deadlock enqueue/retry against publication. The Resource attachment is immutable after B3, but B4 must still revalidate the Resource/document/organization tuple after acquiring the document lock. If a Resource row lock is needed, acquire it only after the document lock. Add PostgreSQL concurrency/failure tests for enqueue/retry racing publication; do not introduce a Resource-first lock.

Status reads are read-only and should not lock lifecycle rows unless a specific consistency need is demonstrated.

## 6. State model

Queue and run status remain separate projections with explicit correlation:

| Lifecycle situation | DocumentProcess | ProcessingRun | API interpretation |
|---|---|---|---|
| Accepted | pending | queued | accepted |
| Executing | processing | running | processing |
| Automatic retry scheduled | pending | queued/running | retrying |
| Successful publication | completed | published | completed |
| CAS loser | completed | superseded | superseded |
| Terminal failure | failed | failed | failed / explicit retry eligible |
| Restart after committed publication, queue not finalized | pending/processing then completed | published + exact revision | recovery completes queue row |
| Restart before processing transaction commits | pending after recovery | queued/running | resumable |

The API must not infer success solely from DocumentProcess.status=completed. For Resource work, verify the associated run terminal state and exact ResourceRevision (or superseded/no-revision condition).

## 7. Adversarial challenge

### 7.1 Duplicate and concurrent requests

- Two simultaneous same-key requests must produce one process/run pair and identical 202 response IDs.
- Same key with different operation/fingerprint must conflict.
- Two different keys racing for one Resource must produce at most one active operation.
- Lost response after commit must be recoverable by exact replay.
- Database unique constraints, not only preflight queries, must decide races.

### 7.2 Transaction and failure injection

Test failures:
- before run creation;
- after run flush but before queue row flush;
- after both flushes but before commit;
- commit acknowledged but HTTP response lost;
- commit outcome ambiguous;
- duplicate key constraint race;
- queue row references missing/foreign run;
- provenance/typed columns disagree;
- current permission revoked before a replay/status/retry request;
- retry accepted, then actor permission revoked (accepted retry continues);
- retry fails again and a second explicit retry is bounded and correlated.

No half-created accepted request may be visible. On ambiguous commit, exact idempotent replay must resolve whether the operation was accepted.

### 7.3 Poller/recovery

Test Resource-specific behavior at:
- accepted/pending before worker start;
- queue row processing with run queued;
- queue row processing with run running;
- pipeline failure before snapshot;
- partial output followed by retry;
- completed run with selected snapshot before publication;
- publication transaction rollback;
- publication commit before queue row completion;
- published run with exact revision;
- published run missing/mismatched revision (fail closed);
- superseded run with no revision;
- failed run;
- duplicate poller delivery / concurrent worker claim.

The existing startup recovery and pending-row pre-execution reconciliation paths must agree. A published run must never transition back to running.

### 7.4 Authorization and information disclosure

- Enqueue, replay, status, and explicit retry all use current persisted organization authorization.
- Status must not disclose foreign Resource/process existence or internal exception text.
- Workers do not re-authorize an already accepted operation.
- No authority is inferred from owner_sub or provenance fields; those fields prove correlation/provenance only.

### 7.5 Existing retry helper incompatibility

The generic `create_retry_entry()` reuses the original ProcessingRun while creating a new DocumentProcess ID. Resource runner and recovery require `provenance_json["document_process_id"] == str(row.id)`. Reusing this helper for Resource jobs would violate the invariant. A Resource explicit retry must allocate a new ProcessingRun and immutable queue correlation.

## 8. Required validation evidence

- API tests for enqueue, exact replay, key mismatch, status, retry, authorization, and non-disclosure.
- Unit tests for lifecycle preconditions and immutable provenance.
- PostgreSQL concurrency tests for same-key and different-key acceptance races.
- Failure injection for transaction boundaries and ambiguous commit/replay.
- Poller tests for automatic retry, terminal failure, explicit retry, duplicate delivery, and each durable recovery boundary.
- Existing Resource publication/CAS tests.
- Existing Book/document regressions proving no Book behavior change.
- Ruff for all changed production/test files.
- Migration upgrade/downgrade/re-upgrade if additive persistence changes are approved.
- Exact HEAD, environment, commands, executor, counts, warnings, and DB cleanup evidence.

## 9. Scope boundary

In scope for a future B4 implementation, after owner approval:
- Resource processing service and Resource API routes;
- minimal DocumentProcess typed persistence additions if approved;
- narrow repository/poller changes required for the contract;
- Resource API, unit, and PostgreSQL concurrency tests;
- B4 design, validation, and recommendation records.

Out of scope:
- B5 snapshot publication redesign or new publication identities;
- B6 broad adversarial acceptance;
- new queue, outbox, event bus, cleanup worker, or generic retry framework;
- Book pipeline behavior changes;
- StudyPlan assignment, student progress, version adoption, or continuity behavior (recorded as a separate high-priority deferred item);
- host repository/integration;
- source upload changes except direct regression dependencies;
- production deployment, merge, or production migration.



**Owner-confirmed identity decision (2026-12-04):** The owner approved the stable CanonicalDocument / new DocumentProcess / new ProcessingRun / new per-attempt snapshot / success-only ResourceRevision contract recorded in §3.1. The owner also approved all six B4 decisions in §10 at 2026-12-04T19:16:47Z. This approves the design, not implementation; the exact implementation boundary and authorization remain separate.

## 10. Owner-approved B4 decisions

1. **APPROVED — Enqueue idempotency:** require `Idempotency-Key` on process/reprocess/retry, scoped to Resource, with exact replay returning the original accepted process/run IDs; mismatch conflicts.
2. **APPROVED — Status visibility:** use `learning_resource.view` for the Resource-scoped process status endpoint, with sanitized status/error fields only.
3. **APPROVED — Explicit retry semantics:** terminal-failure retry creates a new ProcessingRun + DocumentProcess pair, preserves the original operation, links to the failed attempt, and requires current permission plus an idempotency key.
4. **APPROVED — Persistence boundary:** add the five nullable typed Resource fields on `lp_document_process` described in §3.2, including composite Resource/organization and Resource/document FKs and a unique Resource/key digest constraint, rather than a separate request/receipt table. Final migration and constraints still require implementation-time schema and migration-head verification.
5. **APPROVED — Explicit retry limit:** each explicit retry is a single new user-initiated attempt; automatic retries remain bounded by the existing per-DocumentProcess max_retries. B4 imposes no separate lifetime cap on manually authorized retries. One active operation per document and idempotency-key replay still apply.
6. **APPROVED — Source-byte integrity:** verify receipt-backed source SHA-256 at the worker boundary and fail closed before extraction/snapshot creation on mismatch. The extractor must consume the exact bytes verified, avoiding a hash-then-reopen TOCTOU gap. Preserve legacy no-receipt Resources as explicitly integrity-unverified without synthetic receipt backfill.

**Disposition:** All six decisions approved by the owner. Design gate is complete subject to the final implementation-boundary review below. This reuses existing lifecycle identities, avoids a second queue/retry subsystem, provides recoverable acceptance, and makes status/retry behavior observable and testable.

**Implementation gate:** Design approval is recorded. No B4 source, test, or migration implementation is authorized until the owner separately approves the exact implementation boundary and acceptance criteria. B3 remains NOT QUALIFIED; B4 approval does not change B3 disposition.

## 11. Final adversarial design review — 2026-12-04

The following design defects/ambiguities were found and resolved before presenting the implementation boundary:

1. **Lock-order contradiction:** an earlier transaction sequence proposed Resource-then-document locking, conflicting with existing document-first enqueue and publication behavior. The design now mandates CanonicalDocument-first, Resource-second (only if a Resource row lock is needed), with post-lock tuple revalidation. This avoids introducing an enqueue/publication lock inversion.
2. **Source-integrity TOCTOU:** hashing the source path and then letting the path-based extractor reopen it would not prove that the extracted bytes were the bytes hashed. The approved invariant now requires same-byte consumption via an immutable per-attempt copy or verified stream/file handle. If a narrow runner input adaptation is required, it is in scope; no source identity changes are permitted.
3. **Canonical identity inference:** generic DocumentProcess creation infers/creates a document from abs_path. Resource enqueue must pass the already-attached document_id explicitly and validate the Resource/document/source tuple; generic non-Resource behavior remains unchanged.
4. **Retry correlation:** the generic retry helper reuses a ProcessingRun and is incompatible with Resource's exact document_process_id provenance invariant. B4 must create a new run/process pair and preserve parent/root lineage.
5. **Persistence integrity:** the Resource table already exposes unique (id, organization_id) and (id, document_id) keys, supporting the proposed composite FKs. The migration must still prove SQLite/PostgreSQL behavior and preserve legacy NULL rows.
6. **StudyPlan scope:** StudyPlan assignment/progress/continuity remains High priority but deferred; no B4 changes to StudyPlan persistence or student state.

No additional architecture expansion is recommended. The remaining work is implementation planning against the bounded scope in §9, then a separate owner authorization to implement. The source-integrity implementation technique must be selected after tracing the actual PyMuPDF/runner input path; the invariant is fixed, but implementation must not claim same-byte verification until demonstrated by a mutation-between-check-and-read test.
