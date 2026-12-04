# Learning Resource Phase 2 — Independent Stage 0 Assessment

**Assessment date:** 2026-12-04  
**Repository:** `balajit/learning_platform`  
**Branch:** `feat/learning_resource_design`  
**Inspected HEAD:** `7d983c5a788513211b60c4813915d9f6287139b3`  
**Prior source baseline:** `55d1b104021037f6f73310853f07683771f7ad27`  
**Result:** **NOT CERTIFIED — implementation prerequisites identified; implementation not performed by this assessment**  
**Scope:** LP repository only. No host repository changes, Book integration, Book pipeline changes, or host Course mapping implementation are included.

## 1. Executive decision

The revised architecture is sound, but the current LP implementation does not satisfy it. The Stage 0 delta's `NOT CERTIFIED` result is upheld.

This assessment makes the following LP-side decisions:

1. Replace LP's local JWT decoding with a provider-neutral, application-injected `PrincipalResolver`. LP must not retain a JWT-only fallback. The LP branch implements the principal contract and injection seam; a host-specific adapter is not implemented in this repository.
2. Make principal identity the pair `(issuer, subject)` throughout ownership and actor provenance. Remove host integer identity from LP Course persistence. Do not infer an issuer for existing subject-only records.
3. Change every legacy document/upload ownership check to fail closed when the row, owner identity, or upload marker is absent or incomplete. Missing ownership is not public access.
4. Put authorization in LP application services/policies, not only in HTTP routes. Resource ownership and LP Course/association permissions remain separate.
5. Keep LP Course UUID generation inside LP. LP exposes an LP-owned provisioning contract; it does not derive UUIDs from host Course IDs or store host Course IDs.
6. Give Learning Resource processing and publication a Book-independent path. ResourceRevision creation must be atomic with the LP document publication pointer in one LP database transaction. Do not use Book readiness as a prerequisite.
7. Correct LP's hard-coded `/lp` child-app route prefixes. The LP app should define paths relative to its mount; the host's `/lp` mount should produce externally visible `/lp/api/...` paths.
8. Retain legacy document routes during migration, but deprecate the applicable document-centric routes and enforce the same fail-closed authentication/authorization. Do not remove routes in this increment.

The branch is not ready for Phase 2 implementation acceptance because there is no evidence covering all development database contents and upload storage. This assessment does not assume those environments are empty. The schema plan must preserve unadjudicated legacy records as inaccessible until their ownership is explicitly established.

## 2. Evidence boundary

The assessment used remote GitHub source inspection at the exact LP branch HEAD above. The compare from `55d1b104` to `7d983c5` contains only:
- the revised Stage 0 delta report; and
- the recommendations-ledger entry.

No production source or migration changed in that interval.

The Luna delta records that the migration-chain validator was run at the previous source baseline and reported `lp013 -> lp014 -> lp015 -> lp016 -> lp017`, single head `lp017`. The `lp017` migration itself declares `Revises: lp016`. I did not independently execute the migration validator.

No connected development database, upload directory, or local checkout was available to this assessment. Therefore:
- no row counts or ownership coverage across actual development databases are certified;
- no upload-marker coverage is certified;
- no runtime ASGI mount test is certified;
- no pytest, migration, or application command was executed by ChatGPT.

The migration rehearsal fixture is evidence that the test suite intentionally covers legacy states: it seeds a Course with `owner_id=42`, a Course with NULL `owner_id`, a document with `owner_sub`, and a document with NULL `owner_sub`. This does not establish the contents of any developer database.

## 3. Findings and required disposition

### LR2-S0-CG01 — Critical: local JWT authentication is not the approved authentication boundary

**Evidence**
- `src/learning_platform/api/auth.py` decodes HS256 JWTs using LP's `JWT_SECRET`; it returns raw claims and does not resolve an active session.
- `src/learning_platform/api/app.py:create_app()` does not accept or install a principal resolver.
- `src/learning_platform/api/deps.py` has no principal dependency or resolver configuration.
- `tests/unit/test_auth.py` tests local JWT signature, expiry, and missing-secret behavior only.

**Decision**
Implement an immutable `AuthenticatedPrincipal` with `issuer` and `subject`, plus a provider-neutral async `PrincipalResolver` protocol. Inject the resolver per LP app instance. Protected routes fail closed when no resolver is configured. Remove LP's local JWT decoder and the LP `JWT_SECRET` dependency. Health/liveness may remain explicitly public.

The LP repository will implement the contract and fake-resolver tests. It will not import host modules or implement a host session adapter. The host adapter is a separate deployment composition responsibility and is not a reason to couple LP to host persistence.

**Required tests**
- valid resolver result; missing/malformed credentials; resolver misconfiguration; resolver outage; immutable principal;
- same subject under different issuers remains distinct;
- all protected routes use the resolver;
- no signature-only fallback and no caller-controlled identity/role headers or body fields.

### LR2-S0-CG02 — Critical: missing ownership evidence currently grants access

**Evidence**
- `src/learning_platform/api/routes/documents_common.py:authorize_upload_owner()` returns without denial when `.owner_sub` is absent or blank.
- `authorize_persisted_document_owner()` returns without denial when the document row is absent or its owner is missing/invalid.
- `user_subject()` accepts `sub` or falls back to `id`, which permits host integer identity to enter LP ownership checks.
- Document read routes, image access, export, enrich, and process use these helpers.

**Decision**
Missing document rows, missing upload markers, blank/invalid ownership, or incomplete owner identity must deny access. There is no public/anonymous fallback and no owner inference. Use the authenticated principal's issuer+subject pair for comparisons. A missing persisted document row must not allow a cache hit to bypass authorization.

Existing upload directories with no verifiable owner marker remain inaccessible through protected routes. Do not assign them to the caller who first requests them.

**Required tests**
- absent marker, blank marker, malformed marker, absent document row, NULL owner, mismatched issuer, mismatched subject;
- verify that cached content cannot be returned when the ownership row is absent;
- verify denial occurs before enqueue, file read, image read, or export side effects.

### LR2-S0-CG03 — High: ownership and actor provenance are subject-only

**Evidence**
- `lp_documents.owner_sub` is nullable.
- Upload markers contain only `owner_sub`.
- `lp_learning_resource.owner_sub` is non-null but has no issuer.
- `ResourceRevisionRow.created_by_sub` and Course association `created_by_sub/updated_by_sub` have no issuer.
- `LearningResourceService` and its repository predicates accept only `owner_sub`.
- `DocumentPersister.ensure_document_identity()` accepts optional `owner_sub` and can create a document with no owner.
- `CourseRow.owner_id` is a nullable integer. LP's Course repository does not use it for an LP-owned authorization policy; it is a legacy host-identity coupling.

**Decision**
Add issuer-scoped ownership and actor provenance consistently:
- canonical document owner: `owner_issuer + owner_sub`;
- Learning Resource owner: `owner_issuer + owner_sub`;
- ResourceRevision actor: `created_by_issuer + created_by_sub`;
- association actors: `created_by_issuer + created_by_sub`, and `updated_by_issuer + updated_by_sub`;
- upload sidecar: structured issuer+subject identity, not a subject-only text marker.

All new user-owned Resource, Document, Revision, and association writes require a complete pair. Keep existing records with unknown issuer inaccessible; do not guess a provider from the subject value. Explicit service ownership is not added unless an actual system-owned LR use case is evidenced. Background execution must preserve the initiating principal or use a separately modelled service identity; it must not fabricate a human principal.

Remove `lp_courses.owner_id` from the LP domain/schema. Do not replace it with a host Course ID or host user FK. If Course creator provenance is needed for standalone LP policy/audit, use issuer+subject and keep it semantically distinct from host Course ownership.

**Migration gate**
Before enforcing non-null constraints or changing legacy records, inventory all development databases and upload stores. Use an additive issuer-column migration first if legacy rows exist. Records whose issuer cannot be proven remain unassigned/inaccessible pending explicit disposition. No automatic owner backfill.

### LR2-S0-CG04 — High: LP Course and association authorization is incomplete

**Evidence**
- `src/learning_platform/api/routes/courses.py:list_courses()` authenticates a caller but discards the principal and returns every row in `lp_courses`.
- `CourseLearningResourceService.add_resource_to_course()` checks existence only; it does not check Resource ownership or Course management authority.
- `remove_resource_from_course()` removes an association without an authorization policy.
- The Phase 1 repositories are internal and have no authorization contract.

**Decision**
Implement explicit LP policy checks at the application-service boundary:
- Resource read/update/attach/revision access: Resource owner only in v1.
- Add/update association: caller must be authorized for the Resource and the LP Course; no implicit cross-owner sharing.
- Remove association: LP Course manager authority is required; it removes only the association.
- Learner enrollment is not a management capability.
- Standalone LP uses a minimal LP-owned policy (creator/owner-based); a deployment may inject a trusted policy adapter for delegated Course capabilities.
- Host Course authorization remains the host's responsibility and is not reimplemented or queried by LP.
- The current unfiltered Course list must not remain an authorization bypass. Apply the configured Course read policy; deny by default when no policy grants visibility.

### LR2-S0-CG05 — High: ResourceRevision publication is not connected and the existing publication path is Book-gated

**Evidence**
- `LearningResourceService.record_published_snapshot()` delegates to `create_revision_for_snapshot()`, but no production caller was identified in the inspected LP source.
- `LearningResourceRepository.create_revision_for_snapshot()` already checks attached document, published run, current pointer, selected artifact, and exact snapshot; it locks the Resource and is idempotent by Resource/run.
- `ProcessingRunRepository.publish_run()` advances the document pointer and marks the run published, then invokes Book and StudyPlan current-revision side effects.
- `BookProcessPoller._complete_and_publish_run()` is the inspected caller. It requires a Book artifact, Book revision, persisted readiness assessment, and Book readiness completion before publishing.
- `DocumentPersister._persist_outputs()` describes complete candidates as remaining running until Book readiness and enqueues BookProcess rows.

**Decision**
Learning Resource processing must not depend on BookProcess, BookPipeline, Book readiness, BookRevision, or Book routing. Add an LP-owned publication application service for LR processing:
1. verify the exact document/run/snapshot and complete pipeline output;
2. perform the existing compare-and-swap current-run publication;
3. if the document is attached to the target LR, create the matching ResourceRevision;
4. commit the current pointer, run status, and ResourceRevision in the same LP database transaction.

Prefer one transaction over an outbox: the publication pointer and ResourceRevision are in the same LP database, and no external side effect is required for this invariant. Keep the existing Book publication path and its behavior intact; factor the generic pointer CAS so the LR path can use it without invoking Book side effects. A stale CAS creates no ResourceRevision. Duplicate publication is idempotent. Failed replacement leaves the previous published revision current.

### LR2-S0-CG06 — High: existing processing/persistence path is Book-oriented

**Evidence**
- The legacy FilePoller uses `pipeline/document/runner.py` and `attach_book()`.
- `DocumentPersister._persist_outputs()` enqueues BookProcess rows for complete candidates and documents Book readiness as the publication owner.
- The BookProcess poller runs BookPipeline and readiness before the current generic publish method is called.

**Decision**
Implement a separate Resource-scoped processing workflow using LP-owned queue/state and the existing document-processing primitives where safe. Reuse extraction, canonical snapshot, unit, graph, and plan persistence; do not enqueue BookProcess or call Book readiness for an LR. Preserve existing Book workflows unchanged. Carry Resource ID and initiating issuer+subject through the durable job/run provenance. The processing worker must be restart-safe and idempotent.

Do not retrofit the legacy Book poller into an LR worker or add LR-specific conditionals that change Book behavior.

### LR2-S0-CG07 — High: mounted route prefixes are composed incorrectly

**Evidence**
- `src/learning_platform/api/app.py:create_app()` registers document and Course routers with `/lp/api/...` prefixes and docs paths `/lp/docs`, `/lp/redoc`, `/lp/openapi.json`.
- The host mounts the LP ASGI app at `/lp` (integration context from the prior host source inspection).

**Decision**
LP child-app routes and docs must be relative to the app root: `/api/documents`, `/api/courses`, `/docs`, `/redoc`, and `/openapi.json`. The host mount then produces `/lp/api/...`. Standalone LP can serve the same app at its own root or behind a deployment-level prefix. Verify with an actual ASGI mounted-app test. Preserve intentional health behavior.

### LR2-S0-CG08 — Medium: legacy route deprecation is incomplete

**Evidence**
- `POST /upload` is marked deprecated.
- `POST /{doc_id}/process`, `POST /{doc_id}/enrich`, and document read/export/image routes are not consistently marked deprecated.
- `POST /book-shelf` is Book-specific and must not be removed or repurposed as LR behavior.

**Decision**
Keep legacy document routes during transition. Mark applicable document-centric routes deprecated, document their replacements, and make them use the new principal/ownership policy. Keep Book-shelf behavior unchanged. Do not remove routes or migrate/delete existing documents in this increment. First-party client compatibility needs verification before any later sunset.

## 4. LP-side implementation sequence

This is the recommended bounded sequence for the LP branch. Host mapping persistence and host adapter implementation are explicitly excluded.

### Increment A — Authentication and principal contract
Files: `api/auth.py`, `api/app.py`, `api/deps.py`, new principal/auth core module, `config.py`, authentication tests.
- Principal and resolver protocol.
- Per-app resolver injection.
- Protected dependency fail-closed.
- Remove LP-local JWT decode and JWT_SECRET configuration.
- Fake-resolver and route coverage tests.

### Increment B — Ownership and authorization foundation
Files: document/resource/course ORM models; domain models; repositories; services; upload ownership helper; new migration; focused tests.
- Issuer+subject ownership and actor provenance.
- Remove LP Course host `owner_id`.
- Deny missing owner/row/marker.
- Add Resource and Course policy interfaces and enforce at service boundaries.
- No owner backfill without database inventory.

### Increment C — LP Course and Learning Resource APIs
Files: API route modules, schemas, app router composition, tests.
- LP creates its own Course UUID and returns it.
- Resource metadata CRUD/read and revision provenance APIs.
- Course association list/add/update/remove APIs.
- Principal-derived identity only; no caller-supplied owner/actor fields.
- Relative route prefixes and mounted ASGI path tests.

### Increment D — Resource-scoped upload, processing, and publication
Files: LR processing service/queue/worker, document persistence coordination, publication service, migration if required, tests.
- One Resource has one attached canonical document.
- Source replacement uses a new processing run/snapshot on the same document identity; previous published revision remains current until successful replacement publication.
- Failed or incomplete runs never create ResourceRevision.
- Publish pointer and ResourceRevision atomically.
- No Book readiness, BookProcess, BookRevision, or Book pipeline dependency.

### Increment E — Legacy route deprecation and adversarial acceptance
- Deprecate applicable document-centric routes without removing them.
- Verify authorization parity and Book regressions.
- Run PostgreSQL migration and transaction/concurrency tests.
- Luna independently certifies exact commits and executes tests.

## 5. Data and migration decision

The available source proves legacy nullable/subject-only states are part of the test contract, but it does not establish real development database contents. Before a destructive or non-null migration, Luna should inventory every configured development database and upload directory and report exact counts for:
- documents with owner pair complete, subject-only, NULL, or missing row;
- upload directories with valid structured owner marker, legacy subject marker, blank/missing marker;
- Learning Resources by owner state and attached-document state;
- ResourceRevision and association actor identity coverage;
- LP Courses with `owner_id` populated/NULL and all consumers of that field.

No automatic ownership inference or Learning Resource backfill is authorized. Unknown legacy records remain inaccessible/quarantined until an explicit owner mapping is evidenced. The LP migration must not add host Course/user foreign keys or persist host Course IDs.

## 6. Stage 0 decision matrix

| Area | Status | Decision |
|---|---|---|
| LP-owned Course UUID boundary | Resolved as design | LP generates UUID; host mapping is external to this repository |
| Principal resolver contract | Resolved as design | Implement LP protocol/injection; no local JWT fallback |
| Active host session behavior | External adapter contract | Not implemented in LP; host adapter must satisfy contract later |
| Issuer+subject ownership | Required change | Add across protected owner/actor fields |
| Existing development data | Unverified | Inventory before destructive/non-null migration |
| Missing owner behavior | Defect confirmed | Fail closed immediately |
| LP Course authorization | Incomplete | Add explicit injected policy; deny by default |
| Association authorization | Incomplete | Enforce Resource and Course policies in services |
| LR publication | Missing | Same-transaction LR publication service |
| Book independence | Not satisfied by existing processing path | Add separate LR worker path; preserve Book path |
| Route composition | Static mismatch identified | Relative child paths plus ASGI mount test |
| Legacy route sunset | Not ready | Deprecate, do not remove |

**Stage 0 result: NOT CERTIFIED.** The target architecture is sufficiently clear to define the LP-side implementation. The remaining blocker to schema finalization is the actual development-data and upload-store inventory. This assessment does not authorize production-code implementation; the bounded increments above are submitted for the user's implementation gate.

## 7. Tests and verification

**Executed by ChatGPT:** None. This was remote source and documentation inspection only.

**Reported by Luna in the existing Stage 0 delta:** migration graph validation command `PYTHONPATH=src .venv/bin/python scripts/check_lp_migrations.py --expected-head lp017`, reporting `lp_migration_chain=valid head=lp017`, at baseline `55d1b104`. This result is not represented as independently executed by ChatGPT.

**Required before acceptance:** migration upgrade/downgrade on supported PostgreSQL, ASGI mount path tests, resolver and authorization negative tests, ownership migration/data reconciliation tests, concurrent ResourceRevision publication tests, failure/retry/restart tests, and Book regression tests demonstrating unchanged Book behavior.
