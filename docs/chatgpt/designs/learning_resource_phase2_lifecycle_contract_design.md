# B1 — Learning Resource Lifecycle Contract

**Status:** Owner decisions resolved; design approved for B2 implementation — 2026-12-04. Implementation is authorized within the bounded B2 scope recorded in the staged plan.  
**Date:** 2026-12-04  
**Repository:** balajit/learning_platform  
**Branch:** feat/learning_resource_design  
**Baseline HEAD:** a2a6037088af00e5477250e2ba75aa156282c44f  
**Scope:** learning_platform only  
**Owner:** User — architecture, scope, and implementation approval  
**Technical lead:** ChatGPT — investigation, design, challenge, implementation after approval  
**Validation:** Luna — validation execution only, when explicitly assigned

---

## 1. Executive recommendation

Use the existing Learning Resource, CanonicalDocument, ProcessingRun, CanonicalSourceSnapshot, and ResourceRevision persistence identities. Do not introduce a second document/snapshot model, an outbox, an event bus, a reconciliation worker, or a new durable retry subsystem.

The principal B1 design requirement is to provide a Resource-owned processing/publication path that is independent of Book creation and Book readiness. The current generic document processing path is not yet Resource-independent: it queues BookProcess work, and the BookProcess publication path requires a Book readiness assessment. A Resource-only workflow must not depend on that path.

Recommended target:

1. Authorize upload/process/reprocess/publish through current LP organization authorization and the existing Phase A permission catalog.
2. Attach one canonical document identity to one organization-owned Learning Resource before processing.
3. Reuse the existing document-processing and immutable snapshot persistence capabilities.
4. For Resource-owned runs, publish the completed ProcessingRun without requiring a Book artifact or Book readiness assessment.
5. In the same existing SQLAlchemy transaction, create the ResourceRevision for the exact published snapshot. The existing repository method already validates the tuple and is idempotent for the same resource/run/snapshot.
6. Preserve the existing Book path for non-Resource document processing. Do not change Book domain behavior or make Learning Resource correctness depend on it.

This is the owner-approved B1 contract. Implementation is authorized only within the bounded B2 scope recorded in Section 12.5.

## 2. Scope and authoritative decisions

### 2.1 In scope

- Resource-parented source upload and attachment.
- CanonicalDocument child identity and immutable attachment rule.
- Initial processing and subsequent reprocessing.
- Durable correlation among Resource, document, processing request, ProcessingRun, and snapshot.
- Exact ResourceRevision provenance.
- Organization-scoped authorization for lifecycle operations.
- LP-owned processing/publication orchestration that does not require Book creation/readiness.
- Focused unit, persistence, authorization, and lifecycle tests.

### 2.2 Explicitly out of scope

- Any host application or other repository.
- Book creation, Book classification, Book readiness, Book revisions, Book routing, or Book pipeline redesign.
- Multi-document or multi-file composition within one Resource.
- Automatic backfill or inferred ownership of legacy documents/Resources.
- New outbox, event bus, reconciliation worker, or new durable retry subsystem.
- A new snapshot store or duplicate ProcessingRun model.
- Merge, deployment, production migration, or production data operations.

### 2.3 Governing ownership and identity rules

The Phase A organization authorization design is authoritative:

- Organization is the ownership boundary for Learning Resources.
- External identity is exact (issuer, subject), resolved to an LP principal.
- Creator, uploader, processor, and publisher are provenance only; they do not own the Resource and do not grant access.
- LearningResource.organization_id is the authorization scope.
- owner_sub and document ownership markers are legacy compatibility/provenance fields only. They must never be used as Resource authorization predicates.
- New writes require a known organization scope. NULL-scoped legacy records remain quarantined.
- Services enforce current persisted permissions. A caller-supplied principal ID, role, permission, or owner marker is never authority.

The older Learning Resource Phase 1 design remains useful for the one-document-per-Resource and exact-snapshot invariants, but its earlier owner_sub authorization assumptions and Course owner_id references are superseded by Phase A.

## 3. Identity and cardinality contract

| Identity | Meaning | Authority |
|---|---|---|
| LearningResource.id | Stable LP Resource identity | Parent/ownership identity |
| LearningResource.organization_id | Owning organization | Sole Resource authorization scope |
| LearningResource.document_id | Optional attached CanonicalDocument identity | Unique child link; immutable after attachment in v1 |
| upload_id | Random upload-storage directory identity | Storage correlation only; never a document or Resource identity |
| CanonicalDocument.id | Canonical document identity | Stable source-document identity |
| ProcessingRun.id | One processing attempt for one CanonicalDocument | Attempt/provenance identity |
| CanonicalSourceSnapshot.id | Immutable canonical source output for one exact run | Snapshot identity |
| ResourceRevision.id | One published Resource content revision | Resource version identity |

Required cardinalities:

- One LearningResource has zero or one CanonicalDocument in v1.
- One CanonicalDocument is attached to at most one LearningResource.
- One CanonicalDocument has many ProcessingRuns.
- One ProcessingRun has one selected canonical source snapshot for publication.
- One ResourceRevision references exactly one Resource, one document, one ProcessingRun, and one canonical source snapshot.
- One Resource may have many ResourceRevisions.
- A ResourceRevision is created only for a run that won publication and whose current-run pointer selects that exact run.
- A failed, incomplete, superseded, or unpublished run creates no ResourceRevision.
- Metadata and Course association edits do not create ResourceRevisions.
- Reprocessing uses the same attached document identity and creates a new ProcessingRun; it does not replace the Resource's CanonicalDocument.
- Replacing the underlying independent source document requires a new Resource in v1 unless a later owner-approved design changes the cardinality rule.

The current highest revision_number is the current ResourceRevision. Do not add another mutable latest-revision pointer.

## 4. Current LP source baseline

Inspected current source and tests at baseline HEAD a2a6037088af00e5477250e2ba75aa156282c44f.

### 4.1 Existing persistence

- LearningResourceRow and ResourceRevisionRow are in src/learning_platform/infrastructure/persistence/models/learning_resource.py.
- LearningResourceRepository is in src/learning_platform/infrastructure/persistence/repositories/learning_resource.py.
- CanonicalDocumentRow is in src/learning_platform/infrastructure/persistence/models/document.py.
- ProcessingRunRow, DocumentCurrentRunRow, and CanonicalSourceSnapshotRow are in src/learning_platform/infrastructure/persistence/models/processing_run.py.
- DocumentRepository stages and reads snapshots in src/learning_platform/infrastructure/persistence/repositories/document.py.
- ProcessingRunRepository selects artifacts and performs compare-and-swap publication in src/learning_platform/infrastructure/persistence/repositories/processing_run.py.
- Migration lp017 created the Resource, ResourceRevision, and Course association tables. Later Phase A migrations added organization ownership/provenance fields and constraints.

ResourceRevision's composite foreign keys enforce:
- resource/document agreement;
- document/run agreement;
- run/snapshot agreement.

The repository writer create_revision_for_snapshot locks the Resource row, verifies the attached document, verifies the run is published and is the current document run, verifies the selected artifact and exact snapshot, returns an existing row for the same resource/run/snapshot, and allocates the next revision number under the Resource lock. It flushes but does not commit.

### 4.2 Existing service and API gaps

- LearningResourceService supports organization-scoped create, list, read, metadata update, and revision reads.
- It has no Resource source upload, attachment, processing, reprocessing, or publication use case.
- The Resource routes expose metadata and revision reads; there is no Resource-parented source-upload endpoint.
- The ResourceRevision writer is currently exercised directly through the repository in tests. The application service does not expose a publication operation that coordinates run publication and ResourceRevision creation.
- The existing attach_document repository method is owner_sub-scoped and checks document.owner_sub. It is a legacy method and must not be reused as the authorization boundary for new organization-scoped operations. Add an organization-scoped service/repository operation instead.

### 4.3 Existing document processing and publication

- The existing document pipeline stages CanonicalSourceSnapshot records and selects the exact run artifact.
- DocumentPersister persists completed outputs and queues BookProcess work for complete documents.
- BookProcessPoller invokes BookPipeline and its publication path requires a persisted Book readiness assessment and a Book-selected run artifact.
- The generic ProcessingRunRepository.publish_run operation itself supports publication with no Book selection; existing tests cover publication without a Book revision. It updates the authoritative current-run pointer and run status in the caller's transaction.
- ProcessingRunRepository.publish_run also maintains existing Book and StudyPlan current markers. Existing tests exercise the no-Book case; do not assume that Book readiness is required by this repository method.
- The Book-specific poller and readiness workflow must not become the Resource publication contract.

This is the central lifecycle gap: current Resource processing cannot simply reuse the existing BookProcess completion path and claim to be Book-independent.

### 4.4 Existing test evidence

Relevant tests inspected:

- tests/unit/test_learning_resource_persistence.py — organization-scoped Resource persistence and Course association behavior.
- tests/unit/test_learning_resource_negative_paths.py — Resource/document attachment, ResourceRevision tuple/FK rejection, direct repository creation, idempotency, mismatch rejection, and metadata-without-revision behavior.
- tests/unit/test_canonical_source_snapshot_repository.py — immutable run-scoped snapshots and image hydration.
- tests/unit/test_processing_run_repository.py — run lifecycle, publication CAS, idempotent publication, no-Book publication, and transaction rollback.
- tests/unit/test_document_persister_append_only.py — run-scoped persistence and append-only processing output behavior.
- tests/unit/test_book_revision_repository.py — Book-specific publication and current-marker behavior.
- tests/server/test_processing_run_concurrency.py — PostgreSQL same-document publication CAS qualification.

Most persistence tests use isolated SQLite in-memory databases. PostgreSQL-specific concurrency qualification is guarded to the dedicated scratch test database. No tests were executed during this B1 source review.

## 5. Target lifecycle contract

### 5.1 Create and attach source

1. The caller identifies the organization and Resource explicitly.
2. The application service resolves the authenticated principal and checks current organization membership and permissions.
3. The Resource must exist in the selected organization and must not already have a different document attached.
4. Upload storage uses a random upload_id. It is not the CanonicalDocument ID.
5. The server resolves the stored source path and derives the CanonicalDocument ID using the existing document_id_for_path convention. This identity convention must be verified at implementation time and must not be confused with upload_id.
6. Register the CanonicalDocument identity and attach its ID to the Resource in one database transaction. The Resource/document relationship must satisfy the existing composite FK.
7. File storage and the database are not one transaction. If database registration/attachment fails after writing the file, remove the just-created upload directory best-effort. Never return success if the Resource/document link did not persist.
8. The attachment is immutable after the first successful attachment in v1.

The legacy owner_sub value may need to be copied from the Resource row to satisfy the existing composite document-owner FK. That is a compatibility/provenance constraint only; it must not authorize the request or imply that the creator owns the Resource. The upload and worker flow must not infer organization or principal identity from owner_sub.

### 5.2 Initial processing

- Initial processing is allowed only for a Resource with an attached CanonicalDocument.
- The server creates one durable DocumentProcess/ProcessingRun association for the request.
- The ProcessingRun provenance records the Resource ID, organization ID, initiating LP principal ID, and operation type using server-derived values. Do not accept these values from the request body.
- The worker loads the Resource by its persisted document relationship and verifies that the Resource/document/organization association is consistent.
- The worker reuses the existing canonical extraction and snapshot persistence path.
- A complete run is eligible for publication only after the required pipeline artifacts and exact source snapshot have been persisted and selected.
- A partial or failed run is not published and does not create a ResourceRevision.

### 5.3 Reprocessing

- Reprocessing operates on the already-attached CanonicalDocument; it does not create a second document link.
- A new ProcessingRun is created with a new run identity and expected-current predecessor.
- Reprocessing requires the distinct document.reprocess permission; initial processing uses document.process.
- Only the run that wins the existing compare-and-swap publication can become the current published run and create a ResourceRevision.
- A stale competing run becomes superseded and creates no ResourceRevision.
- Prior snapshots and ResourceRevisions remain immutable and readable through the organization-scoped Resource boundary.

### 5.4 Publication and ResourceRevision

The publication coordinator is an LP application-service boundary, not an HTTP route writing directly to repositories.

For a Resource-owned candidate:

1. Verify the Resource/document/run relationship.
2. Verify the selected artifact references the exact canonical source snapshot for that run and document.
3. Verify the run is complete and eligible for publication.
4. Call the existing ProcessingRunRepository.publish_run using the same AsyncSession.
5. If the run loses the predecessor CAS, stop; do not create a ResourceRevision.
6. If the run wins and the current pointer references that exact run, call LearningResourceRepository.create_revision_for_snapshot using the exact Resource/document/run/snapshot tuple and the server-derived actor provenance.
7. Let the caller commit the transaction once.

The existing repository methods flush and leave transaction ownership to the caller. This allows run status/current pointer and ResourceRevision insertion to share the existing database transaction without adding an outbox. Do not add a second publication mechanism. Do not create a ResourceRevision before successful canonical snapshot publication.

This contract deliberately does not add a durable outbox, reconciliation process, or independent retry subsystem. The previously discussed publication-reliability enhancement remains deferred and out of scope. The lifecycle must still avoid knowingly creating a revision for an unpublished or mismatched snapshot.

### 5.5 Resource lifecycle states

Do not add a second persisted state machine unless implementation evidence proves the existing records cannot represent the lifecycle.

Derive user-visible state from existing records:

| Derived state | Evidence |
|---|---|
| draft | Resource has no attached document |
| attached | Resource has a CanonicalDocument; no processing attempt yet |
| processing | Current relevant DocumentProcess/ProcessingRun is queued or running |
| processing_failed | Latest relevant attempt failed; prior published revision, if any, remains current |
| published | Current-run pointer selects a published run and a matching ResourceRevision exists |
| superseded | Candidate run lost publication CAS; it is historical and not current |

Do not report a Resource as published merely because upload or enqueue returned successfully. Do not replace the last successful revision when a later run fails.

## 6. Authorization contract

Use the existing Phase A permission vocabulary:

| Operation | Required permission |
|---|---|
| Read Resource and revision history | learning_resource.view |
| Change Resource metadata / attach the one source document | learning_resource.update plus document.upload for source upload |
| Initial source processing | document.process |
| Reprocess existing source | document.reprocess |
| Publish the resulting ResourceRevision | learning_resource.publish |
| Course association changes | Existing Phase A association permission matrix; not part of this lifecycle slice |

Every request must resolve the exact issuer+subject principal and evaluate current persisted organization membership and permissions. The organization ID is a selector, not proof of access.

Application services must verify Resource.organization_id equals the requested organization. Resource/document/run/snapshot identifiers must be loaded from persisted relations; request-supplied IDs are selectors only and cannot establish provenance.

Background workers must receive a durable, server-created job/run correlation. They must not trust client-provided owner_sub, organization IDs, principal IDs, roles, or permissions. The persisted initiating principal is provenance, not authorization authority.

**Authorization timing decision to confirm:** the Phase A contract requires current persisted authorization on protected requests. The B1 recommendation is to authorize each enqueue request and persist the initiating principal and organization in run provenance. The worker then executes that accepted durable operation. If the owner requires permission revocation to cancel already-queued work, that is a separate explicit policy decision and must be specified before implementation.

## 7. Persistence and transaction boundaries

- Reuse lp_learning_resource.document_id as the one-to-one child link.
- Reuse lp_document_process for durable queue correlation unless implementation proves it cannot represent the Resource operation without weakening existing Book behavior.
- Reuse lp_document_processing_run, lp_canonical_source_snapshot, and lp_document_processing_run_artifact.
- Reuse lp_document_current_run as the authoritative published pointer.
- Reuse lp_resource_revision with the exact composite tuple.
- Keep repository methods flush-only; application/request/worker orchestration owns commit and rollback.
- Resource attachment and CanonicalDocument identity registration share one database transaction.
- Resource run publication and ResourceRevision creation share one database transaction using the same AsyncSession.
- File storage is outside the database transaction and uses best-effort cleanup on failed registration.
- No new outbox/reconciliation infrastructure is included.

Potential provenance schema gap: ResourceRevision currently has created_by_sub but no created_by_principal_id. Phase A says new actor provenance should use canonical LP principal identity, not a bare subject. Recommendation: add a nullable created_by_principal_id FK for new revisions while retaining created_by_sub as a compatibility snapshot, or obtain owner approval for another exact-principal provenance representation. Do not use created_by_sub as an authorization key. This is a proposed schema delta, not authorized migration work.

## 8. Processing orchestration boundary

The Resource processing path must be separate from Book readiness while reusing the generic canonical pipeline.

Recommended logical responsibilities:

- LearningResourceService: organization-scoped metadata and source attachment use cases.
- LearningResourceProcessingService: authorize initial process/reprocess requests, create durable process/run correlation, and expose processing status.
- ResourceSnapshotPublicationService: validate the completed exact run, publish through ProcessingRunRepository, and create ResourceRevision in the same transaction.
- Existing document extraction/persistence: continue producing CanonicalDocument and CanonicalSourceSnapshot outputs.
- Existing BookProcess/BookPipeline path: remains the path for Book workflows and must not be invoked as a prerequisite for Resource publication.

The current DocumentPersister queues BookProcess for complete outputs. The implementation design must provide an explicit Resource-owned branch so a Resource run does not enter BookProcess merely to publish its canonical snapshot. The Book branch for non-Resource documents must remain unchanged.

The current FilePoller restart-reconciliation path also assumes a document process waiting on pipeline completion will have a BookProcess row; absence of a Book row is treated as failure. If the Resource branch bypasses BookProcess, that recovery path must recognize the Resource lifecycle explicitly or the implementation must choose a different LP-owned worker boundary. This is a mandatory design item before B2/B3 implementation, not a reason to add an outbox.

## 9. Adversarial design challenge

| Risk | Evidence / reason | Required design response |
|---|---|---|
| Resource processing accidentally depends on Book readiness | BookProcessPoller publication requires a Book artifact and readiness assessment | Resource publication must use a non-Book path |
| Generic persister enqueues BookProcess for all complete outputs | DocumentPersister currently queues BookProcess | Add explicit Resource-owned branch; preserve legacy Book behavior |
| Restart recovery assumes BookProcess exists | FilePoller reconciliation treats missing BookProcess as failure for pipeline-waiting rows | Define Resource-aware recovery/worker completion behavior |
| owner_sub accidentally remains an authorization predicate | Legacy attach_document and document helpers use owner_sub; Phase A explicitly demotes it to provenance | New Resource services authorize by organization/principal; owner_sub only satisfies legacy compatibility |
| Cross-resource or cross-run provenance confusion | ResourceRevision tuple spans four identities | Preserve composite FK checks and validate the exact tuple before creation |
| Concurrent processing candidates | ProcessingRun uses expected-current predecessor and CAS publication | Only CAS winner may create the current ResourceRevision |
| Duplicate publication attempt | ResourceRevision repository is idempotent for same resource/run/snapshot | Reuse existing writer and unique constraints; no separate idempotency subsystem |
| Unscoped legacy Resource/document | organization_id may be NULL on legacy rows | Do not infer organization; deny new lifecycle operations unless Resource is explicitly organization-scoped |
| Actor provenance loses issuer identity | ResourceRevision currently stores created_by_sub only | Add canonical principal provenance or obtain an explicit owner decision |
| Existing Book path regresses | DocumentPersister and pollers serve existing Book workflows | Add negative and regression tests proving non-Resource Book behavior is unchanged |

### Simpler alternatives considered

1. **Reuse BookProcessPoller for Resource publication.** Rejected: its publication contract requires Book readiness and violates Resource independence.
2. **Create a new outbox/reconciliation subsystem.** Rejected by owner direction; not justified for this phase.
3. **Publish directly from the HTTP route.** Rejected: processing is asynchronous and the route cannot prove that the exact canonical snapshot has been successfully persisted and selected.
4. **Create ResourceRevision from the mutable lp_documents projection.** Rejected: it would not pin immutable run/snapshot provenance.
5. **Use owner_sub as Resource ownership.** Rejected: conflicts with Phase A organization ownership and exact issuer+subject identity.

## 10. Acceptance evidence for a later implementation slice

The eventual implementation design should require:

- Organization isolation for upload, process, reprocess, status, and revision reads.
- Permission matrix coverage for document.upload, document.process, document.reprocess, and learning_resource.publish.
- No authority derived from owner_sub, request-supplied principal IDs, roles, or organization membership claims.
- One Resource-to-one-document attachment; duplicate attachment and replacement rejection.
- upload_id and canonical document_id remain distinct.
- ProcessingRun provenance records the Resource and initiating principal using server-derived values.
- Initial processing creates one published run and one matching ResourceRevision.
- Reprocessing appends a new run/snapshot/revision and preserves prior revisions.
- Failed/incomplete processing creates no revision and preserves the last successful revision.
- A stale concurrent run cannot publish or create a ResourceRevision.
- Duplicate publication of the same run/snapshot does not create a duplicate revision.
- Resource publication succeeds without creating a Book or Book readiness assessment.
- Resource-owned processing does not enqueue BookProcess.
- FilePoller restart/recovery behavior is correct for Resource-owned work.
- Existing non-Resource Book processing and publication regressions remain green.
- Same-session transaction rollback removes both the new publication pointer/status and ResourceRevision if the transaction is rolled back.
- PostgreSQL concurrency evidence where the behavior depends on row locks/CAS.
- No tests or migrations are claimed until executed against an exact commit.

## 11. Original draft owner decisions — superseded by Section 12

This section is retained for audit history. None of the decisions below remain open; Section 12 is the authoritative owner decision record.


1. **ResourceRevision actor provenance:** approve an additive created_by_principal_id FK for new revisions while retaining created_by_sub as legacy provenance, or specify a different canonical principal provenance contract.
2. **Queued-work revocation semantics:** should an already-authorized queued process continue if the initiating principal later loses the relevant organization permission, or should the worker revalidate and cancel before processing/publication? Recommendation: preserve the accepted request and its server-recorded provenance; do not silently turn a queue into a second user request. If immediate revocation of queued work is required, define it explicitly.
3. **Permission composition:** recommendation is document.upload + learning_resource.update for source attachment; document.process for initial processing; document.reprocess for later processing; learning_resource.publish for ResourceRevision publication. Confirm whether publication is an automatic consequence of an authorized processing request or a separately authorized action.

This paragraph records the pre-approval draft state and is superseded by Section 12.5. The owner resolved the decisions and authorized the bounded B2 implementation at 2026-12-04T14:53:35Z.

## 12. B1 time record

| Task | Owner | Estimate | Start (UTC) | End (UTC) | Active effort | Elapsed | Waiting | Rework | Result |
|---|---|---:|---|---|---|---|---|---|---|
| B1-UNDERSTAND-DESIGN-01 — Inspect LP lifecycle source/tests, reconcile Phase A ownership, define and challenge lifecycle contract | ChatGPT | 25 min active | 2026-12-04T14:26:08Z | 2026-12-04T14:34:07Z | Not separately measured | 7.98 min | Not separately measured | 0 min observed | Draft prepared; owner decisions pending |

Active effort is not separately measured. The estimate is prospective and will not be rewritten after completion.


---

## 12. Owner decision record and adversarial challenge resolution (2026-12-04)

This section is normative and supersedes conflicting earlier draft language in Sections 5–7 and 11.

### 12.1 Owner decisions

1. **Actor provenance:** Add nullable ResourceRevision.created_by_principal_id referencing lp_principal.id, while retaining created_by_sub for compatibility/provenance. The new value is derived from the authenticated LP principal at request acceptance and carried as trusted server-side run provenance. It is never accepted from a request body. The FK must not cascade-delete revision history; use restrictive deletion semantics consistent with append-only audit provenance.
2. **Queued-work authorization:** Authorization is evaluated against current persisted organization membership and permissions when the enqueue request is accepted. Once durably accepted, queued work continues even if the initiating principal subsequently loses permissions. The stored principal and organization are provenance, not continuing authorization authority. A worker must not re-authorize the initiating principal or silently cancel accepted work because of later permission changes.
3. **Publication behavior — Option A:** Initial processing and reprocessing automatically publish after successful processing. Publication is not a separate user operation or HTTP endpoint in this phase. A reusable internal publication coordinator owns the publication transaction and may be reused by a future approval flow, but no approval workflow, unpublished-candidate API, reviewer role, or second state machine is introduced now.
4. **Permission composition:** Source attachment requires document.upload and learning_resource.update; initial processing requires document.process and learning_resource.publish; reprocessing requires document.reprocess and learning_resource.publish. Read and metadata permissions remain learning_resource.view and learning_resource.update, respectively. All checks occur at request acceptance using current persisted authorization.
5. **Option B evolution:** A future separate approval/publication workflow may invoke the same internal publication coordinator. It must not require changes to CanonicalDocument, ProcessingRun, CanonicalSourceSnapshot, or ResourceRevision identities. That future workflow is not part of B2.

### 12.2 Adversarial challenge finding — Resource/Book pipeline coupling

**Severity: HIGH implementation hazard; resolved by an explicit Resource-owned execution path.**

The current DocumentPersister._persist_outputs queues BookProcess rows for complete outputs, and the existing FilePoller restart reconciliation treats a pipeline-complete DocumentProcess row without a corresponding BookProcess row as failed. Reusing the generic path unchanged would make Resource processing depend on Book infrastructure and could falsely fail accepted Resource work after a restart.

B2 must therefore:
- Carry an explicit server-created Resource operation discriminator/correlation through the durable DocumentProcess and ProcessingRun records. Do not infer operation type from owner_sub, a client field, or incidental Resource lookup.
- Route Resource-owned work through a Resource-specific processing completion path.
- Persist the same canonical outputs and selected source snapshot, but do not enqueue BookProcess work, invoke Book readiness, or perform Book shelf propagation for Resource-only operations.
- Make restart recovery understand the Resource operation and reconcile from durable run/publication/revision state. A missing BookProcess row is not a Resource failure.
- Preserve the existing generic Book path and its behavior for non-Resource work.
- Keep queue/run provenance server-derived and transactionally correlated.

### 12.3 Publication transaction invariants

- The completed Resource run, current-run compare-and-swap, and matching ResourceRevision insertion must commit in one SQLAlchemy transaction.
- A CAS loser is superseded and creates no ResourceRevision.
- A failed or incomplete run creates no ResourceRevision and leaves the previous current revision intact.
- If ResourceRevision insertion fails after the run pointer is tentatively updated, the entire transaction rolls back; no published pointer may exist without the matching ResourceRevision.
- Repeated delivery for the same Resource/run/snapshot is idempotent. A run must never be rebound to a different snapshot.
- Publication must verify the Resource/document/organization relationship and the exact selected snapshot before writing.
- Preserve the existing Book/StudyPlan marker synchronization in ProcessingRunRepository.publish_run. With no Book row it is a no-op; if a Book exists but the Resource run selects no Book revision, clear the prior Book is_current marker because the shared document current-run pointer changed. This is compatibility-marker maintenance, not Book readiness or a Resource dependency.

### 12.4 B2 implementation boundary

B2 implements the approved Option A lifecycle inside learning_platform only:
- Organization-authorized source attachment to one immutable Resource/document relationship.
- Durable Resource operation enqueue with server-derived organization, principal, Resource, operation, and run correlation.
- Resource-specific processing completion, automatic publication, and exact ResourceRevision creation.
- Additive actor-principal provenance migration.
- Focused positive, negative, rollback, idempotency, concurrency, authorization-at-acceptance, and restart-recovery tests.

B2 does not introduce an outbox, event bus, reconciliation subsystem, new durable retry system, Book redesign, host integration, or separate approval/publication workflow. The B0 decision to defer publication-reliability infrastructure remains in force.

### 12.5 Design and implementation status

The owner decisions above are resolved. The design is approved for the bounded B2 implementation. B2 implementation is authorized by the owner on 2026-12-04T14:53:35Z, subject to the scope and invariants above. This authorization does not authorize merge, deployment, production migration, or production data operations.


---

## 13. B2 source-path correction from final adversarial review (2026-12-04)

This section supersedes any implication in Sections 4.3 and 12.2 that DocumentPersister is the active FilePoller execution path.

### 13.1 Actual active pagewise execution path

The active FilePoller path is:
1. FilePoller claims a DocumentProcessRow and transitions its associated ProcessingRun to running.
2. FilePoller invokes pipeline.document.runner.run_pipeline.
3. run_pipeline performs prescan/pagewise extraction and calls pipeline.document.structure.attach_book.
4. attach_book constructs the CanonicalDocument, extraction archive/binding, and pagewise units; _stage_pagewise_run persists the exact source snapshot, images, LearningUnit versions/lineage, annotations, concepts, graph, and StudyPlan.
5. attach_book then hydrates figures, assembles a Book revision, and calls validate_and_record_book_study_plan.
6. validate_and_record_book_study_plan validates Book readiness, seals the Book artifact tuple, transitions the ProcessingRun to completed, and invokes ProcessingRunRepository.publish_run. The publication path is therefore reached through Book readiness in this active runner.

DocumentPersister is a separate persistence orchestration path that also queues BookProcess rows for complete outputs. It is not the direct FilePoller -> run_pipeline -> attach_book path described above. It must not be assumed to be the active Resource processing implementation.

### 13.2 Required B2 extraction/assembly separation

The correct seam is inside pipeline.document.structure:
- Factor the shared pagewise canonical persistence work from attach_book into a Book-neutral internal operation. It must continue to produce the exact CanonicalDocument, immutable CanonicalSourceSnapshot, selected run artifact, images, units, lineage, annotations, concepts, graph, and StudyPlan.
- Keep attach_book as the existing Book-specific wrapper: invoke the shared canonical persistence operation, hydrate Book-facing figures as currently required, assemble the Book revision, and execute Book readiness/publication without behavior change.
- Add a Resource-specific wrapper that invokes the same canonical persistence operation but does not assemble a Book, create a BookRevision, call validate_and_record_book_study_plan, enqueue agents, or depend on Book readiness.
- The Resource-specific wrapper must invoke the internal Resource publication coordinator in the same SQLAlchemy transaction as canonical output persistence. The coordinator transitions the run to completed, uses the existing ProcessingRunRepository.publish_run CAS, verifies the exact current pointer and selected snapshot, and inserts the ResourceRevision with actor provenance. If any step fails, the transaction rolls back all output/publication/revision writes made in that transaction.
- run_pipeline must select the wrapper only from an explicit, server-created Resource operation discriminator persisted in durable ProcessingRun provenance linked from DocumentProcessRow. The repository also persists the server-generated DocumentProcessRow ID in provenance, and the runner/recovery path verify the exact association. It must not infer Resource mode from owner_sub, request fields, or incidental lookup.
- Preserve the generic non-Resource Book execution path exactly.

### 13.3 Restart and terminal-state behavior

- Resource publication and ResourceRevision insertion are atomic with canonical output persistence. A committed published run must have its matching ResourceRevision.
- If the process crashes after the Resource transaction commits but before FilePoller marks the queue row completed, both startup recovery and the pending-row pre-execution check must detect the published run plus exact ResourceRevision and mark the DocumentProcess row completed without re-running or transitioning the published run.
- If the run remains queued/running because the Resource transaction did not commit, the existing retry/requeue behavior may resume it. A published run must never be transitioned back to running.
- Resource-owned processing rows must not be reconciled by requiring BookProcess or Book readiness. The existing Book reconciliation path remains unchanged for Book-owned work.
- CAS losers are terminal superseded attempts, not successful Resource revisions. They create no ResourceRevision and must not displace the previous current revision.

### 13.4 Corrected adversarial disposition

The high-severity finding is a pipeline-boundary defect, not merely a missing BookProcess queue branch. The implementation must split canonical pagewise persistence from Book assembly/readiness at the existing attach_book seam. This remains within the owner-approved B2 requirement that Resource processing be independent of Book creation/readiness; it does not introduce a new document identity, a new processing engine, an outbox, or another durable queue.


---

## 14. Shared current-run pointer and legacy Book marker semantics

The canonical current-run pointer is document-scoped and shared by consumers. Resource publication must preserve the existing ProcessingRunRepository.publish_run marker synchronization; it must not suppress it.

- A Resource-owned run publishes through the same document-level CAS. The run artifact selects the canonical source snapshot and StudyPlan, but no Book revision.
- If no Book exists for the document, BookRepository.mark_current_revision_for_run is a no-op.
- If a Book exists but the newly published run has no Book selection, the existing repository deliberately clears the Book revisions' legacy is_current marker. The prior Book revision no longer corresponds to the document's current canonical run.
- This marker update is a compatibility consequence of the shared document-level pointer, not Book assembly or Book readiness. Resource processing must not create a BookRevision, call validate_and_record_book_study_plan, enqueue agents, or wait for BookProcess.
- StudyPlanRepository.mark_current_for_run continues to select the StudyPlan version associated with the newly published Resource run.
- Do not add a switch to suppress Book marker synchronization or introduce a separate Resource current-run pointer in B2. Current reads remain based on the document pointer and exact run artifact, not the legacy Book is_current flag.

The existing unit test test_publication_without_book_revision_demotes_prior_book_marker establishes the marker behavior. B2 must retain that contract.


## 15. B2 implementation-level source upload constraints

- The Resource source upload endpoint enforces a configurable maximum upload size through `MAX_UPLOAD_SIZE_BYTES`; the default is 100 MiB.
- File bytes are stored under a server-generated upload UUID directory. The canonical document ID is derived from the resolved source path; the upload UUID is storage correlation, not the document identity.
- If registration fails before a database commit is attempted, the new upload directory is removed best-effort. Once commit is attempted, the directory is preserved if the commit result is ambiguous, avoiding deletion of bytes potentially referenced by a committed CanonicalDocument. This can leave an orphan directory after a failed commit; no cleanup worker is introduced in B2.



## 16. B2-R1 validation remediation contract (2026-12-04)

B2-R1 is an owner-authorized, bounded remediation of the independent validation findings against B2 HEAD `b795e3c602e592c4f25ea5b326b3ba434ab60b7a`. It does not reopen the approved lifecycle architecture or expand the B2 boundary.

### 16.1 Required corrections

- Repair the Resource acceptance fixture so RoleRow and PermissionRow records are flushed before RolePermissionRow association records are inserted. The test must call the actual `LearningResourceService.attach_uploaded_source` signature; the service does not accept a filename argument.
- Preserve organization non-disclosure: an organization-scoped lookup for a Resource outside the requested organization returns the generic Resource-not-found contract. The negative test must assert that no attachment mutation occurred.
- Sort the Resource publication test imports so the changed-file Ruff gate can pass.
- Keep PostgreSQL concurrency tests isolated to a dedicated disposable database. The pytest fixture may create schema objects and dispose its engine, but must not call broad `Base.metadata.drop_all()` against legacy dependent objects. The external qualification runner owns database creation and unconditional database disposal.
- Distinguish a deterministic `IntegrityError` from an ambiguous database/connection failure during upload registration. After a successful rollback of an IntegrityError, remove the upload directory best-effort. If commit outcome remains ambiguous, preserve uploaded bytes to avoid deleting a file potentially referenced by a committed CanonicalDocument. If rollback itself fails, preserve bytes.

### 16.2 Required regression evidence

- The authorization-at-acceptance test executes the complete accepted-enqueue, permission-revocation, subsequent-enqueue-denial, and persisted-run-provenance assertions.
- The upload cleanup test injects a deterministic integrity failure and an ambiguous commit/connection failure, proving cleanup in the first case and preservation in the second.
- The foreign-organization attachment test verifies the generic not-found contract and unchanged Resource attachment.
- PostgreSQL concurrency qualification exits with zero test and teardown errors; the external runner drops the disposable database even if pytest fails.
- Ruff and the focused Resource, Book/document, migration, and PostgreSQL qualification commands are rerun against the exact resulting commit.

### 16.3 Scope guard

B2-R1 adds no outbox, event bus, cleanup worker, reconciliation subsystem, retry infrastructure, Book redesign, host integration, production migration, merge, or deployment. No qualification claim is made until Luna validates the exact remediation commit and reports the executed commands and results.


### 16.4 B2-R1 qualification disposition (2026-12-04)

B2-R1 is **COMPLETE / QUALIFIED** at exact implementation HEAD `38b7a37f1fcb1a53b70d3b8b2ea035701af68615`. Luna reported the focused Resource suite (64 passed), production Ruff, B2-R1 changed-file Ruff, Book/document regressions (66 passed, 13 deselected), and PostgreSQL concurrency qualification (2 passed, zero teardown errors) against that exact checkout. ChatGPT independently verified the commit ancestry and one-file/one-line test-contract correction; ChatGPT did not execute the reported tests or Ruff commands.

Qualification is bounded by the evidence in `docs/chatgpt/validation/learning_resource_phase2_b2_r1_remediation.md`. In particular, full live upload-to-reprocess E2E, real processing-failure preservation of the prior revision, and populated ResourceRevision migration preservation remain unverified. The `lp030` migration rehearsal was previously reported at the original B2 validation head, not rerun at the final B2-R1 head. This qualification does not authorize merge, deployment, or production migration.

