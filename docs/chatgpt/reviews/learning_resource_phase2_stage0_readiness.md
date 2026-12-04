# Learning Resource Phase 2 — Stage 0 Readiness Review

**Date:** 2026-12-03  
**Branch:** `feat/learning_resource_design`  
**Commit:** `b79a20600e3c5a2d9c170acebd72dd6f3ce37681`  
**Current B0 disposition:** **COMPLETE FOR PROGRESSION TO B1**  
**Original 2026-12-03 result:** NOT CERTIFIED (historical; superseded by the 2026-12-04 B0 closeout below)  
**Scope:** Read-only Stage 0 certification for Learning Resource Phase 2. Book integration and Book behavior are out of scope.

## 1. Executive result

**Historical baseline note:** This original 2026-12-03 assessment predates the LP-only scope correction and the 2026-12-04 B0 closeout. Its initial NOT CERTIFIED result is not the current B0 disposition. See the dated closeout at the end of this report.

The current Learning Platform branch contains the Phase 1 Learning Resource persistence/domain slice and the corrected Alembic chain, but Stage 1 prerequisites are not all established. In particular, the host repository was not available inside the authorized workspace, no durable host Course-ID-to-LP-Course-UUID mapping was found in the inspected LP repository, the current LP authentication dependency is local JWT validation rather than an injected active-session resolver, and the Learning Resource publication hook is not connected to the successful canonical snapshot publication boundary.

No production code, schema, migration, route, or host repository was changed for this review. Stage 1 implementation must not begin until the unresolved cross-repository contracts and owner decisions below are resolved or explicitly accepted.

## 2. Inspected baseline and evidence boundary

### Repositories

| Repository | Inspection result |
|---|---|
| Learning Platform | Inspected locally at the exact branch/commit above. |
| Host repository | Not available in the authorized workspace. The design references it as a related repository, but no local checkout was inspected and no external checkout was created. Host authentication, Course provisioning, session storage, role resolution, mount wiring, and first-party clients therefore remain unverified. |

### Primary inspected files and symbols

- `alembic.lp/versions/lp014_book_semantic_relationships.py`, `lp015_book_revision_source_provenance.py`, `lp016_agent_process_leases_and_active_revision.py`, and `lp017_learning_resources.py` — migration graph and LR schema.
- `scripts/check_lp_migrations.py` — static chain validator.
- `src/learning_platform/api/auth.py` — `decode_token`, `get_current_user`.
- `src/learning_platform/api/app.py` — `create_app`, route prefixes, app lifecycle.
- `src/learning_platform/api/deps.py` — session/settings dependencies.
- `src/learning_platform/api/routes/courses.py` — current Course read route.
- `src/learning_platform/api/routes/documents_write.py` — upload/process/enrich/Book-shelf routes.
- `src/learning_platform/api/routes/documents_read.py` — document tree, units, concepts, StudyPlan, export, and image routes.
- `src/learning_platform/api/routes/documents_common.py` — `user_subject`, upload marker and persisted-owner helpers.
- `src/learning_platform/services/learning_resource_service.py` — Phase 1 internal service contract.
- `src/learning_platform/infrastructure/persistence/models/learning_resource.py` — LR, ResourceRevision, and Course association ORM contracts.
- `src/learning_platform/infrastructure/persistence/models/course.py` — LP Course identity and nullable `owner_id`.
- `src/learning_platform/infrastructure/persistence/models/document.py` — nullable persisted `owner_sub`.
- `src/learning_platform/infrastructure/persistence/repositories/learning_resource.py`, `course.py`, and `course_learning_resource.py` — persistence behavior.
- `src/learning_platform/services/document_persister.py` and `src/learning_platform/infrastructure/persistence/repositories/processing_run.py` — snapshot/run staging and publication boundaries.
- `src/learning_platform/poller.py` — successful run publication path.
- `docs/chatgpt/designs/learning_resource_phase2_auth_integration_design.md` §§16–18 — design blocking decisions and source references.

## 3. Migration graph

The current static graph is a single linear chain with head `lp017`:

```text
lp013
  -> lp014  Book semantic relationships
  -> lp015  Book source provenance
  -> lp016  Agent leases
  -> lp017  Learning Resources
```

The Learning Resource migration is now `alembic.lp/versions/lp017_learning_resources.py` with `down_revision = "lp016"`. The former LR `lp015` references in `docs/chatgpt/reviews/learning_resource_phase1_adversarial_review.md` are historical records from before the chain correction and should not be used as current-head evidence.

The static validator reported `lp_migration_chain=valid head=lp017`. The PostgreSQL migration rehearsal separately completed `upgrade lp017`, `downgrade lp013`, and `upgrade lp017` on the isolated testing database after the Book migrations were included and made reversible. That database result verifies migration execution, not Phase 2 auth or lifecycle readiness.

## 4. Course identity mapping

### Current LP evidence

`CourseRow.id` is a UUID. `CourseRow.owner_id` is a nullable integer, but it is not declared as a host Course mapping, has no foreign key to a host table, and is not consumed by `CourseRepository` authorization. The LR migration adds only `subject` and `level` to `lp_courses`; it does not add a host Course ID mapping table or uniqueness contract.

`CourseLearningResourceRow.course_id` references the LP UUID `lp_courses.id`. The current `courses` route selects every LP course and ignores the authenticated user.

### Conclusion

No durable, evidenced mapping from a host integer Course ID to an LP Course UUID was found in the inspected repository. The host provisioning source of truth and uniqueness guarantees could not be inspected because the host repository was unavailable.

**Required disposition:** resolve the host/LP mapping contract before Course authorization or association APIs. Do not treat `CourseRow.owner_id` as the mapping without host evidence and an explicit owner decision.

## 5. Ownership coverage and disposition

### Current ownership surfaces

| Surface | Current contract |
|---|---|
| `lp_documents.owner_sub` | Nullable string; persisted document ownership may be absent. |
| Upload `.owner_sub` marker | Written on upload and read by document routes; missing marker returns no owner. |
| Route identity | `user_subject()` prefers JWT `sub`, then falls back to JWT `id`; this is not yet a host-authoritative principal contract. |
| `lp_learning_resource.owner_sub` | Required string. New LR creation receives a trusted service argument, but no Phase 2 route/principal supplies it yet. |
| `lp_resource_revision.created_by_sub` | Required string; supplied by the internal service caller. |
| Course association actor fields | `created_by_sub`/`updated_by_sub` are persisted, but no Phase 2 authorization route currently supplies or validates them. |

### Available database counts

Read-only query against the restarted isolated PostgreSQL testing database (`localhost:5433/learning_platform`) returned:

| Query | Count |
|---|---:|
| `lp_courses` | 0 |
| `lp_documents` | 0 |
| `lp_documents WHERE owner_sub IS NULL` | 0 |
| `lp_learning_resource` | 0 |
| `lp_resource_revision` | 0 |
| `lp_course_learning_resource` | 0 |

The empty test database provides no production or legacy coverage. No ownership inference is made from those zero counts.

### Safe disposition proposal for legacy orphan records

This review does not choose a policy on the owner's behalf. The safe options are:

1. **Quarantine/deny:** retain the record, mark it inaccessible to Phase 2 protected operations, and require explicit administrative remediation.
2. **Explicit mapping migration:** import a reviewed host identity mapping for each record, with audit evidence and fail-closed rejection of unresolved rows.
3. **Legacy read-only compatibility:** allow only an explicitly bounded legacy route under a separate policy while preventing LR mutation, association, processing, or revision publication.

The unsafe option is to infer ownership from filename, path, title, JWT claims, Course association, or current request identity.

## 6. Canonical publication and ResourceRevision boundary

`DocumentPersister` stages canonical source snapshots and processing-run artifacts. The processing-run repository publishes the current run through `publish_run(document_id, processing_run_id)`. The Book process poller invokes `_complete_and_publish_run()` after successful processing and publishes the run/current pointer in its own session transaction.

`LearningResourceService.record_published_snapshot()` calls `LearningResourceRepository.create_revision_for_snapshot()`, which validates the exact document/run/snapshot tuple and provides idempotent revision allocation. No inspected production caller invokes this method from `DocumentPersister`, `ProcessingRunRepository.publish_run`, or the poller publication path.

Therefore, ResourceRevision creation is currently reachable only by direct internal service invocation. It is not atomic with canonical snapshot publication and has no durable outbox/reconciliation path. A successful source publication can currently exist without a corresponding ResourceRevision.

### Required Stage 5 prerequisite

Before lifecycle implementation, choose one of:

- extend the caller-owned publication transaction to create the ResourceRevision after exact artifact publication; or
- add a durable publication event/outbox and idempotent reconciler that can recover a ResourceRevision after process failure.

The design's exact document/run/snapshot checks should remain mandatory in either option.

## 7. Authentication, session resolution, and app mounting

### Current LP authentication

`src/learning_platform/api/auth.py:get_current_user()` extracts a bearer token and calls `decode_token()`. `decode_token()` validates the locally configured `JWT_SECRET` with HS256 and returns claims. No active host-session lookup, `sid` revocation check, host role refresh, injected resolver, or resolver-missing failure path exists.

Protected document and Course routes depend directly on this local JWT dependency. `create_app()` has no resolver parameter or startup configuration hook. `app.state.settings` is the only inspected application state injection.

### Host integration

The host repository and its startup/mount code were not available for inspection. Consequently, the exact host resolver injection point, session store, active-session semantics, role/permission source, and mounted application lifecycle are unresolved.

### Mounted paths

The LP app registers:

- OpenAPI/docs: `/lp/openapi.json`, `/lp/docs`, `/lp/redoc`.
- Documents router prefix: `/lp/api/documents`.
- Courses router prefix: `/lp/api/courses`.
- Health route: `/health`.

The design states that the host mounts LP at `/lp`; without host startup code, the externally visible composition cannot be certified. If the host mounts the LP app at `/lp`, the internal `/lp/api/...` prefixes may produce duplicated external paths. This must be confirmed before route compatibility work.

## 8. Current route and caller inventory

### Externally registered LP routes

| Effective LP registration | Behavior | Classification |
|---|---|---|
| `/health` | Health check | Public. |
| `/lp/api/courses/` | Lists all LP courses; authenticated dependency is present but user is ignored | Candidate legacy/course route; authorization is incomplete. |
| `/lp/api/documents/upload` | Uploads a file and writes `.owner_sub`; deprecated | Legacy document route; candidate LR migration surface. |
| `/lp/api/documents/{doc_id}/process` | Queues document processing or agents-only Book processing | Legacy document route; Book branch behavior must remain separate. |
| `/lp/api/documents/{doc_id}/enrich` | Queues or returns cached processing result | Legacy document route; candidate LR migration surface. |
| `/lp/api/documents/book-shelf` | Creates Book shelf grouping | Book-specific; out of LR Phase 2 scope. |
| `/lp/api/documents/{doc_id}/tree` | Reads canonical document tree | Legacy document read route. |
| `/lp/api/documents/{doc_id}/units` | Reads LearningUnits | Legacy document read route. |
| `/lp/api/documents/{doc_id}/concepts` | Reads concept graph | Legacy document read route. |
| `/lp/api/documents/{doc_id}/study-plan` | Reads StudyPlan | Legacy document read route. |
| `/lp/api/documents/{doc_id}/export` | Exports document data | Legacy document read route. |
| `/lp/api/documents/{doc_id}/nodes/{node_id}/image` | Reads a document image | Legacy document read route. |

No Learning Resource or Course-association HTTP routes were found. The Phase 1 LR services are internal-only, as their docstrings state.

No first-party callers could be certified because the host repository and external consumer repositories were not available locally. The LP repository contains no LR API client.

## 9. Design blocking-decision matrix

| # | Decision | Current status | Evidence | User decision required |
|---:|---|---|---|---|
| 1 | Host integer Course ID ↔ LP Course UUID mapping | **UNRESOLVED / BLOCKING** | LP Course uses UUID; nullable `owner_id` is not a proven mapping; host repository unavailable. | Yes. |
| 2 | Legacy ownership coverage and NULL/ambiguous disposition | **UNRESOLVED / BLOCKING** | LP document ownership is nullable; upload markers may be absent; no legacy corpus was available. | Yes. |
| 3 | Resource replacement visibility during processing | **DESIGN RECOMMENDATION, NOT ACCEPTED AS RUNTIME CONTRACT** | Design recommends retaining the last published revision; current LR publication hook is not connected. | Yes, confirm retention or unavailable behavior. |
| 4 | ResourceRevision publication transaction/outbox | **UNRESOLVED / BLOCKING** | Snapshot/run publication exists; LR revision hook is not called. | Yes. |
| 5 | Legacy route sunset window | **UNRESOLVED** | Routes are marked/de facto legacy in places, but host clients and migration inventory were unavailable. | Yes. |
| 6 | Course read policy for enrolled learners | **UNRESOLVED / BLOCKING for Course APIs** | Current route lists all courses and ignores user; host enrollment/authorization unavailable. | Yes. |
| 7 | Cross-owner sharing | **DESIGN DEFAULT ONLY** | Design assumes LR owner plus Course manager and deferred sharing; no implementation exists. | Yes, confirm v1 policy. |
| 8 | Mounted path normalization | **UNRESOLVED / BLOCKING for API rollout** | LP registers `/lp/...`; host mount was not inspectable. | Yes, provide/confirm external paths. |

## 10. Findings

| ID | Severity | Finding | Recommendation | User decision |
|---|---|---|---|---|
| LR2-S0-01 | High | Host authentication/session resolver cannot be certified; LP currently trusts local JWT validation. | Inspect host startup/session/authorization code and define an injected principal resolver before Stage 1. | Required. |
| LR2-S0-02 | High | No durable host Course-ID-to-LP Course-UUID mapping was found. | Define the source of truth, provisioning/mirroring behavior, uniqueness, and missing-mapping behavior. | Required. |
| LR2-S0-03 | High | Ownership coverage is unknown and LP documents permit NULL `owner_sub`. | Obtain a read-only legacy inventory, choose quarantine/mapping/legacy-read-only disposition, and fail closed for unresolved rows. | Required. |
| LR2-S0-04 | High | ResourceRevision publication is not connected to the successful canonical snapshot publication boundary. | Select atomic transaction integration or durable outbox/reconciliation before Stage 5. | Required. |
| LR2-S0-05 | Medium | External route composition cannot be certified; LP prefixes already include `/lp`. | Inspect host mount wiring and publish one compatibility-tested external path contract. | Required. |
| LR2-S0-06 | Medium | Course read authorization is undefined; the current Course route returns all courses and ignores the principal. | Decide manager/enrolled-learner read policy before Course API implementation. | Required. |
| LR2-S0-07 | Medium | Legacy document routes and first-party callers are not fully inventoried across repositories. | Inspect host/consumer repositories and define the staged deprecation window; do not remove routes yet. | Required. |
| LR2-S0-08 | Medium | Current LR service API requires the caller to supply `resource_id` for publication, while the pipeline boundary is document/run/snapshot keyed. | Reconcile the service contract with the selected publication transaction/outbox design. | Required before Stage 5. |

## 11. Stage 0 acceptance reconciliation

| Criterion | Status |
|---|---|
| Exact branch and commit recorded | VERIFIED |
| Alembic graph and LR revision reconciled | VERIFIED; current head `lp017` |
| Host Course mapping certified | NOT VERIFIED; host repository unavailable and LP mapping absent |
| Ownership coverage certified | NOT VERIFIED; no legacy corpus and nullable ownership remain |
| Publication transaction/callback certified | NOT VERIFIED; LR hook has no production caller |
| Auth injection and host mount certified | NOT VERIFIED; host repository unavailable; LP uses local JWT validation |
| Route/client inventory complete | PARTIAL; LP routes inventoried, host/consumer callers unavailable |
| Eight design blocking decisions reconciled | NOT VERIFIED; five require host evidence and/or owner decisions |
| Separate schema/cross-repository recommendations proposed | VERIFIED in findings LR2-S0-01 through LR2-S0-08 |

## 12. Tests and commands actually run

No pytest suite was run; this was a read-only certification task.

Executed checks:

```text
git branch --show-current
feat/learning_resource_design

git rev-parse HEAD
b79a20600e3c5a2d9c170acebd72dd6f3ce37681

PYTHONPATH=src .venv/bin/python scripts/check_lp_migrations.py --expected-head lp017
lp_migration_chain=valid head=lp017

Read-only PostgreSQL ownership/count query against localhost:5433/learning_platform
lp_courses                    0
lp_documents                  0
documents_owner_null          0
learning_resources            0
resource_revisions            0
course_resource_links         0
```

The PostgreSQL query was run against an isolated testing database and does not establish production or legacy ownership coverage.

## 13. Certification decision

**NOT CERTIFIED.** The current branch is not ready for Stage 1 implementation because the authoritative host principal contract, Course identity mapping, ownership disposition, publication transaction/outbox boundary, and external route composition are not evidenced. The LP-only Phase 1 persistence foundation and migration graph are coherent, but they do not resolve the cross-repository prerequisites required by Phase 2.

Stage 1 may proceed only after the user resolves or explicitly accepts the blocking decisions, and the host repository/runtime evidence is available for independent certification.


---

# Stage 0 current-head delta — delivery playbook trial (2026-12-04)

**Review lead:** ChatGPT  
**Validation role:** Luna (commands only; no implementation or architecture certification)  
**LP branch:** `feat/learning_resource_design`  
**LP source baseline:** `9d79ae0d84816071df9a2e1ab5e22f212e89bb49`  
**Host source baseline:** `balajit/master-it-backend`, `main` (source fetched from branch; exact branch-head SHA was not independently pinned in this review)  
**Mode:** Read-only source investigation. No application code, schema, migrations, routes, or data were changed.  
**Result:** **NOT CERTIFIED — Phase B implementation prerequisites remain unresolved.**  
**Purpose:** Re-check the 2026-12-03 blockers against the post-Phase-A source and test the engineering delivery playbook on a real cross-repository task.

## 1. Updated executive result

The previous Stage 0 report remains historical evidence at commit `b79a206`; it is not overwritten. This delta rechecks its material findings against the Phase A source state.

Some earlier findings have materially changed:

- LP now has a provider-neutral `AuthenticatedPrincipal`, a `PrincipalResolver` protocol, app-scoped resolver injection, and a fail-closed `resolve_current_principal()` dependency.
- LP `create_app()` registers Course and Learning Resource routers under `/api/...`; the host mounts the LP app at `/lp`. The resulting route family is `/lp/api/...`, so the old duplicated-`/lp` prefix concern is not supported by the current source.
- LP now exposes organization-scoped Course, Learning Resource, and Course–Resource association APIs.
- Phase A is documented as certified for development scope at `a72a4259ff1297168e35ff9aebacebae31123982`; current branch documentation HEAD is `9d79ae0d84816071df9a2e1ab5e22f212e89bb49`.

However, the host integration remains materially incompatible with the revised independent-LP architecture and current Phase A model:

1. Host startup mounts `get_lp_app()` without injecting a host principal resolver. The host still issues HS256 tokens and validates active sessions in its own `auth.py`; LP no longer has a local shared-secret JWT fallback. No working host-to-LP authentication adapter or token contract was evidenced.
2. Host Course provisioning still derives an LP UUID deterministically from the host integer ID. It does not persist an LP-generated UUID mapping. The revised design requires LP to generate its UUID and the host to persist a durable unique mapping.
3. Host provisioning directly imports LP ORM models and obtains an LP SQLAlchemy session factory, bypassing the LP API/service boundary. This contradicts the approved one-way integration boundary.
4. Host `_create_lp_course()` still constructs `CourseRow(owner_id=...)`, but Phase A removed `owner_id` from LP `CourseRow`. The current host provisioning path is therefore source-incompatible with the LP ORM.
5. Host `_create_lp_course()` catches and logs its own exceptions without re-raising. Its caller can therefore take the success branch and mark provisioning `ready` even when LP persistence failed.
6. The host Course mirror does not supply the required LP organization scope. Its direct ORM write leaves `organization_id` unset; Phase A organization-scoped Course APIs operate on an organization boundary and preserve NULL-scoped legacy rows outside scoped access.
7. The current Learning Resource service and inspected document persistence/publication path do not evidence ResourceRevision creation as part of successful canonical snapshot publication, nor a durable outbox/reconciliation mechanism.
8. Current ownership coverage across all development databases and fixtures remains unknown. The previous isolated test database counts at the old `lp017` baseline cannot certify coverage after Phase A or stand in for other development databases.

Accordingly, B0 remains **NOT CERTIFIED**. The blockers are now more precise and include concrete source incompatibilities, rather than only missing evidence.

## 2. Current source inspected

### Learning Platform — `feat/learning_resource_design`

Baseline commit verified from the Phase A certification chain: `9d79ae0d84816071df9a2e1ab5e22f212e89bb49`.

Inspected source and records:

- `src/learning_platform/api/auth.py` — compatibility dependency delegates to `resolve_current_principal`; no local JWT decoder or shared secret.
- `src/learning_platform/api/app.py` — `create_app(principal_resolver=...)`, fail-closed authentication configuration, and router prefixes `/api/documents`, `/api/courses`, and `/api/learning-resources`.
- `src/learning_platform/authentication/dependencies.py` — app-scoped resolver lookup; missing resolver fails closed; typed invalid-credential, unavailable-authority, and configuration error mapping.
- `src/learning_platform/api/routes/courses.py` — organization-scoped Course and association endpoints.
- `src/learning_platform/services/learning_resource_service.py` — organization-scoped Resource operations; no Resource publication orchestration method is exposed in the inspected current service.
- `src/learning_platform/infrastructure/persistence/models/course.py` — LP Course UUID and nullable `organization_id`; no `owner_id` field.
- `src/learning_platform/services/document_persister.py` — stages canonical source snapshots and run artifacts; explicitly does not publish a run.
- `src/learning_platform/infrastructure/persistence/repositories/processing_run.py` — run and snapshot persistence/publication repository boundary.
- `docs/chatgpt/validation/learning_platform_phaseA_implementation_status_20261204.md` — Phase A certification, migration `lp029`, and explicit operational limitations.
- `docs/chatgpt/implementation/learning_resource_phase2_staged_implementation_plan.md` — revised independent LP boundary and Phase 2 stage contracts.

### Host — `balajit/master-it-backend`, `main`

Inspected source:

- `src/main.py` — host app mounts `get_lp_app()` at `/lp` with no resolver argument or host adapter.
- `src/auth.py` — host HS256 token issue/validation and active-session lookup; token subject is the host integer user ID string.
- `src/database/models.py` — host Course retains its own integer `owner_id` and provisioning status/error/attempt fields; no persisted LP Course UUID mapping field is present in the inspected model.
- `src/database/repositories/courses.py` — `course_id_to_uuid()` deterministically converts the integer ID into a UUID; no LP UUID mapping is persisted.
- `src/routers/courses.py` — host Course creation and `_create_lp_course()` directly write LP ORM rows; helper passes `owner_id` and suppresses exceptions.

**Evidence limitation:** Host source was fetched from the `main` ref, but this review did not independently pin its exact branch-head commit SHA. No host runtime, host database, or consumer repository was available for execution-level verification.

## 3. Findings and dispositions

| ID | Severity | Finding | Evidence and disposition |
|---|---|---|---|
| LR2-B0-01 | **Critical** | Host authentication is not integrated with LP's current principal resolver. | Host mounts `get_lp_app()` without `principal_resolver`; host issues HS256/session-backed tokens; LP requires an injected resolver or explicitly configured supported provider and has no local JWT fallback. No compatible adapter/token flow was evidenced. Blocking for protected LP API use. |
| LR2-B0-02 | **High** | Host Course-to-LP identity mapping violates the revised ownership boundary. | Host uses deterministic `course_id_to_uuid()`; no persisted host mapping is present. Revised contract: LP generates UUID and returns it; host persists the unique mapping and owns retries/recovery. Blocking for Course API integration. |
| LR2-B0-03 | **Critical** | Host Course provisioning is incompatible with the current LP ORM. | Host constructs `CourseRow(owner_id=owner_id)`; current LP `CourseRow` has no `owner_id`. This is a direct constructor incompatibility. Host helper catches the exception internally, so failure may be hidden. |
| LR2-B0-04 | **High** | Host provisioning can report false success. | `_create_lp_course()` catches exceptions and only logs them; caller's `try/except` does not observe the failure and can mark provisioning `ready`. Existing status fields do not make this safe without correct exception propagation and idempotent recovery. |
| LR2-B0-05 | **High** | Host bypasses the LP service/API boundary. | Host imports LP ORM models and LP session factory and writes `lp_courses`/`lp_book_shelf` directly. Revised architecture requires LP-owned domain/persistence and host-to-LP API integration; no host imports or direct writes into LP persistence. |
| LR2-B0-06 | **High** | Host Course mirror does not satisfy organization ownership. | LP Course has nullable `organization_id`; host direct write omits it. Phase A organization-scoped APIs require an organization selector and do not make NULL legacy rows visible to organization-scoped operations. Host organization mapping/provisioning is not evidenced. |
| LR2-B0-07 | **High** | ResourceRevision publication is not integrated with successful canonical snapshot publication. | Current inspected Resource service exposes organization-scoped CRUD/read/revision access but no publication orchestrator. DocumentPersister stages snapshots and does not publish; no ResourceRevision hook or durable outbox/reconciler was evidenced in the inspected path. Re-trace the exact current Book publication transaction before selecting an implementation seam. |
| LR2-B0-08 | **High** | Ownership coverage is not certified across development data. | No current all-database inventory or fixture reconciliation was available. The prior isolated DB counts were empty at old `lp017`; they do not establish current `lp029` data coverage or other databases. Do not infer ownership or destructive migration safety. |
| LR2-B0-09 | **Medium** | Consumer and legacy route inventory remains incomplete. | LP and host route composition is now clearer, but front-end/other consumers and full route usage were not exhaustively inspected. Do not remove legacy document routes or change host-facing contracts based only on this review. |
| LR2-B0-10 | **Resolved in source** | Previous concern about duplicated `/lp` path composition. | LP registers `/api/...`; host mounts the app at `/lp`; effective mounted paths are `/lp/api/...`. Confirm with runtime route test during integration validation, but static prefix composition is consistent. |

The LR2-B0-01 through LR2-B0-10 dispositions are also recorded in `docs/learning_platform_Arch_Eng_Recommendations.md`; the readiness report is the detailed evidence source.

## 4. Revised prerequisite matrix

| Prerequisite | Current status | Required before affected implementation |
|---|---|---|
| LP principal resolver core | **Implemented in LP** | Host adapter and host app composition still required. |
| Host token/session → LP principal contract | **BLOCKING** | Define issuer+subject, active-session validation/revocation, role/permission freshness, error mapping, and resolver injection at host composition. |
| LP Course UUID generation and host mapping | **BLOCKING** | Replace deterministic ID derivation with LP-generated UUID returned by LP API and durable host-owned mapping with uniqueness/idempotency/recovery. |
| Host-to-LP integration boundary | **BLOCKING** | Replace direct LP ORM/session writes with an explicit API/service contract. |
| Organization scope for host Courses | **BLOCKING** | Establish host organization mapping and provisioning contract consistent with Phase A; no implicit NULL-scope access. |
| Legacy ownership coverage | **BLOCKING / UNKNOWN** | Inventory every available development database and fixture; classify NULL/ambiguous ownership without inference. |
| ResourceRevision publication | **BLOCKING** | Trace exact successful canonical snapshot publication transaction; select atomic same-transaction creation or durable outbox/reconciliation with idempotent exact-tuple validation. |
| Effective mounted route paths | **STATICALLY CONSISTENT** | Add runtime route composition tests when host integration is authorized. |
| Consumer/legacy route inventory | **PARTIAL** | Inspect first-party clients and external consumers before compatibility or sunset decisions. |

## 5. Adversarial observations

- The host's `provisioning_status` is not reliable evidence of LP readiness while the provisioning helper swallows exceptions.
- Retrying the current deterministic-ID write is not a substitute for an idempotent LP API and host-owned mapping. The retry contract must handle LP creation success followed by host mapping persistence failure.
- The host direct-write path is coupled to LP ORM shape. The `owner_id` removal demonstrates that this coupling already breaks under the Phase A redesign.
- A host token subject that is merely an integer string is not sufficient identity by itself. The LP principal key is issuer + subject; the host adapter must establish a stable issuer and validate active host session state.
- A nullable `organization_id` is a legacy-preservation mechanism, not a default ownership policy. A host-created NULL-scoped Course will not become a valid organization-owned Course by virtue of its host `owner_id`.
- Publication must pin the exact document/run/snapshot tuple and must not create a ResourceRevision for failed, stale, superseded, or incomplete runs. Retry and crash recovery are part of the design, not follow-up polish.

## 6. Tests and execution evidence

- No pytest, Ruff, Alembic, host runtime, LP runtime, or database query was executed by ChatGPT for this delta.
- This delta is based on static inspection of the source files listed above and the existing Phase A evidence document.
- The Phase A tests and PostgreSQL migration evidence remain Luna-reported historical evidence at their documented exact commits; they do not validate the host integration findings in this delta.
- Luna has not executed any B0 validation command for this delta.

## 7. B0 certification decision

**DECISION: NOT CERTIFIED — Phase B implementation must not begin.**

The LP authentication core and organization-scoped APIs are materially further along than the prior B0 baseline. However, host integration currently violates the approved independent boundary, the host Course provisioning code is incompatible with the current LP Course ORM, the host-to-LP authentication contract is not demonstrated, and publication/ownership prerequisites remain unresolved.

The next step is not broad implementation. It is to resolve and approve the cross-repository integration contracts as bounded design decisions, then authorize the smallest prerequisite implementation slice. In particular, host integration and LP-owned lifecycle work must remain separated into explicit slices with their own tests and user gates.

## 8. Delivery playbook trial — time record

The playbook is recorded at `docs/chatgpt/implementation/engineering_delivery_playbook.md`. This first B0 run did not have per-subtask timers running before work began, so active effort cannot be reconstructed reliably. The aggregate wall-clock interval is captured from the conversation's recorded start and closeout timestamps.

| Work item | Estimate | Start (UTC) | End (UTC) | Active effort | Blocked/waiting | Rework | Elapsed | Result |
|---|---|---|---|---:|---:|---:|---:|---|
| B0-00 — Read-only certification, source investigation, reconciliation, and evidence/playbook authoring | Not captured before start | 2026-12-04T14:06:00Z | 2026-12-04T14:11:58Z | Unavailable | Not separately measured | Not separately measured | 5.97 min | Completed; certification NOT CERTIFIED |

The investigation contained four logical work items (prior evidence/design review; LP source inspection; host source inspection; findings and documentation), but their individual boundaries were not timestamped. **No per-subtask durations are claimed.** Active effort, blocked/waiting time, and rework were not separately measured; the elapsed interval includes source inspection, tool calls, and documentation corrections. The next work item must use the playbook template prospectively, with a pre-work estimate and task-specific start/end records.

## 9. Playbook trial assessment

| Hypothesis | B0 observation | Assessment |
|---|---|---|
| Bounded source inspection reduces repeated context loading | Prior Stage 0 report, current LP source, and host integration files isolated the principal cross-repository blockers. | **Provisionally supported**; one B0 sample is insufficient for a strong conclusion. |
| One invariant per slice reduces review/remediation complexity | B0 identified distinct auth, Course identity, persistence boundary, organization scope, and publication invariants. | **Supported as a planning recommendation**; not yet measured against implementation. |
| Focused validation shortens feedback cycles | B0 was static/read-only and required no test run; integration runtime evidence remains absent. | **Not yet measurable.** |
| Exact commit handoffs reduce ambiguity | LP baseline was pinned to `9d79ae0`; host `main` SHA was not pinned. | **Partially supported**; cross-repository commit pinning must be mandatory. |
| Per-task time records expose delay sources | This first run lacked subtask timers. | **Not tested successfully**; prospective timing is required for B1. |
| Incremental evidence updates reduce end-of-phase reconciliation | This B0 delta preserves the prior report and records new findings in place. | **Provisionally supported.** |

**Process adjustment before B1:** Pin exact SHAs for every repository before source inspection; create task records before starting each work item; separately time design, implementation, Luna validation wait/execution, remediation, and review. B1 remains unauthorized.


---

# Scope correction — LP repository only (2026-12-04)

**Owner direction:** Phase B is limited to the `learning_platform` repository. The host application must not be considered. This correction is authoritative and supersedes the cross-repository portions of the B0 delta above.

The prior B0 delta inspected `balajit/master-it-backend` and recorded host authentication, host Course mapping/provisioning, and host persistence findings. That investigation exceeded the agreed boundary and was scope creep. No host source was changed, but those findings are withdrawn from the Phase B assessment. They must not appear as Phase B blockers, dependencies, acceptance criteria, or implementation tasks.

## Corrected B0 finding disposition

| Earlier finding | Corrected disposition |
|---|---|
| LR2-B0-01 — Host authentication resolver integration | **OUT OF SCOPE — withdrawn from Phase B** |
| LR2-B0-02 — Host Course UUID mapping | **OUT OF SCOPE — withdrawn from Phase B** |
| LR2-B0-03 — Host provisioning ORM incompatibility | **OUT OF SCOPE — withdrawn from Phase B** |
| LR2-B0-04 — Host provisioning false-ready behavior | **OUT OF SCOPE — withdrawn from Phase B** |
| LR2-B0-05 — Host direct persistence access | **OUT OF SCOPE — withdrawn from Phase B** |
| LR2-B0-06 — Host Course organization provisioning | **OUT OF SCOPE — withdrawn from Phase B** |
| LR2-B0-07 — ResourceRevision publication at canonical snapshot boundary | **DEFERRED — LOW PRIORITY — OUT OF SCOPE FOR THIS PHASE** |
| LR2-B0-08 — LP development database and fixture ownership coverage | **RESOLVED — empty scratch DB; isolated test fixtures reviewed** |
| LR2-B0-09 — External consumer/legacy-route inventory | **OUT OF SCOPE for Phase B — withdrawn** |
| LR2-B0-10 — Host mount-prefix composition | **OUT OF SCOPE — withdrawn** |

## Corrected scope and certification decision

Phase B investigation, design, implementation, validation, and acceptance are confined to `learning_platform`. Relevant evidence includes LP source, LP-owned APIs/services, persistence models and migrations, document processing, canonical snapshot publication, tests, and LP development databases/fixtures.

LP's provider-neutral principal resolver and app-scoped injection remain LP-owned capabilities. They may be assessed for their internal contract and fail-closed behavior, but a particular host adapter, external issuer, host token format, or host app composition is not a prerequisite for Phase B.

**Historical status superseded by the B0 closeout below:** LR2-B0-07 is deferred as low priority and out of scope; LR2-B0-08 is resolved by the owner clarification and LP test-fixture review. Neither is a B0 blocker. B0 is complete for progression to B1. No host application work is required or permitted in this workstream.

## Process correction

The engineering delivery playbook and Phase 2 staged plan now state the LP-only repository boundary. Future B0/B1+ tasks must not search, inspect, or change another repository. If an external integration request arises, it is excluded and requires a separate scope authorization.

## Time record — scope correction

| Work item | Estimate | Start (UTC) | End (UTC) | Active effort | Elapsed | Result |
|---|---|---|---|---|---:|---|
| B0-COR-01 — Correct scope boundary and amend playbook, staged plan, and B0 dispositions | Not captured before start | 2026-12-04T14:13:20Z | 2026-12-04T14:14:09Z | Not separately measured | 0.82 min | Completed |

This is wall-clock elapsed time; active effort was not separately measured.

 
# B0 closeout — LP-only readiness disposition (2026-12-04)

**Disposition:** B0 is **COMPLETE for progression to B1**. The two previously retained LP-internal questions are no longer B0 blockers. This closeout supersedes the earlier “B0 remains NOT CERTIFIED” statement in the scope-correction section above. The branch has been certified by the owner-designated validation process immediately before this closeout; no additional Luna recertification is requested or required for this B0 disposition.

## LR2-B0-08 — Development database and fixture ownership

**RESOLVED.** The owner confirmed that the available PostgreSQL development database is an empty scratch database used only for testing; it contains no application data. No existing development records require classification or preservation. The repository test review establishes the fixture model:

- Most persistence tests create isolated SQLite in-memory databases, build the SQLAlchemy Base metadata, and dispose of the engine after each test. Relevant examples include tests/unit/test_learning_resource_persistence.py, tests/unit/test_processing_run_repository.py, tests/unit/test_canonical_source_snapshot_repository.py, tests/unit/test_book_revision_repository.py, and tests/unit/test_document_persister_append_only.py.
- The processing-run and Book-revision fixtures enable SQLite foreign-key enforcement where relational behavior is under test.
- tests/server/test_processing_run_concurrency.py is the PostgreSQL-specific qualification. Its fixture restricts execution to the dedicated book_redesign_agent_test database, creates the schema for the test, and drops it during teardown.
- These are synthetic/isolated test fixtures; the tests do not rely on pre-existing development data.

No database cleanup, data migration, or destructive operation was performed. The PostgreSQL scratch database is not evidence of production-data state and is not used as such.

## LR2-B0-07 — ResourceRevision publication consistency

**DEFERRED — LOW PRIORITY — OUT OF SCOPE FOR THIS PHASE.** The owner reaffirmed the prior decision that this concern does not justify introducing an outbox or comparable coordination subsystem. Do not add an outbox, event bus, reconciliation worker, or new durable retry infrastructure as part of this phase. Retain the concern as deferred technical debt only; it is not a B0/B1 readiness gate or a Phase B acceptance criterion. B1 may define the existing ResourceRevision identity and lifecycle relationship, but must not expand into a new publication-reliability subsystem.

## B0 exit decision

B0 has established the LP-only baseline, current branch certification is accepted as the validation baseline, the development database/fixture question is resolved, and the ResourceRevision reliability enhancement is explicitly deferred. **Proceed to B1 — Lifecycle Contract.** B1 is design work: source understanding, contract definition, and adversarial design review. This B0 closeout does not authorize Phase B source changes, migrations, or implementation.

## Time record — B0 closeout documentation

| Work item | Estimate (active) | Start (UTC) | End (UTC) | Active effort | Elapsed | Waiting/blocked | Rework | Result |
|---|---:|---|---|---|---:|---:|---:|---|
| B0-CLOSE-01 — Reconcile owner database clarification, inspect LP test fixtures, and update B0 dispositions | 10 min | 2026-12-04T14:24:27Z | 2026-12-04T14:26:08.508Z | Not separately measured | Calculated from timestamps | 0 min observed | 0 min observed | Completed |

Elapsed is wall-clock from the user's instruction to completion of the B0 documentation update. Active effort is not separately measured; the estimate is retained unchanged.


# B1 lifecycle contract — source understanding, design, and challenge (2026-12-04)

**Status:** Draft design prepared; awaiting owner decisions. B1 is not yet approved for implementation.

## Inspected LP source

At baseline HEAD a2a6037088af00e5477250e2ba75aa156282c44f, inspected:
- Canonical design: docs/chatgpt/designs/learning_resource_design.md and docs/chatgpt/designs/learning_resource_phase2_auth_integration_design.md.
- Phase A ownership contract: docs/chatgpt/designs/learning_platform_organization_authorization_design.md.
- Resource model/repository/service/routes: LearningResourceRow, ResourceRevisionRow, LearningResourceRepository, LearningResourceService, and learning_resources.py.
- Canonical document and processing persistence: CanonicalDocumentRow, DocumentRepository, DocumentProcessingRunRow, CanonicalSourceSnapshotRow, DocumentProcessRow, ProcessingRunRepository, and DocumentProcessRepository.
- Pipeline orchestration: DocumentPersister, document runner, FilePoller, BookProcessPoller, BookPipeline, and Book readiness publication.
- Relevant Resource, snapshot, run, Book revision, and PostgreSQL concurrency tests.

## Key findings

1. The core identity/persistence model already exists: Resource, CanonicalDocument, ProcessingRun, canonical source snapshot, and ResourceRevision.
2. ResourceRevision has composite FKs enforcing the exact Resource/document/run/snapshot tuple. Its repository writer validates a published current run, selected artifact, and exact snapshot; it locks the Resource, is idempotent for the same Resource/run, and flushes without committing.
3. The Resource application service/API currently has no source upload, processing, reprocessing, or publication use case. The ResourceRevision write path is tested directly at repository level rather than through an application publication service.
4. Current document persistence queues BookProcess work for complete outputs. The BookProcess publication path requires a Book readiness assessment. This is incompatible with the Phase B invariant that a Learning Resource can process and publish without Book creation/readiness.
5. The existing ProcessingRunRepository publication operation supports a no-Book selected artifact and has unit coverage for no-Book publication. It can be reused by a Resource publication coordinator; no outbox or new reliability subsystem is needed.
6. Existing attach_document is owner_sub-scoped. It must not be reused as the authorization boundary; new lifecycle operations must use organization scope and current LP permissions.
7. Existing tests cover important repository invariants, but not the complete Resource upload-to-publication workflow.

## Design and challenge outcome

The proposed B1 contract is recorded in docs/chatgpt/designs/learning_resource_phase2_lifecycle_contract_design.md. It reuses existing identities, keeps organization_id as the sole Resource authorization scope, uses the Phase A document lifecycle permissions, and proposes a Resource-owned publication path that bypasses BookProcess/Book readiness while preserving the existing Book path for non-Resource documents.

The design explicitly excludes an outbox, event bus, reconciliation worker, new durable retry subsystem, host integration, and Book redesign. Resource run publication and ResourceRevision insertion are proposed in one existing database transaction, using the same session and existing flush-only repository methods.

## Owner decisions requested

1. ResourceRevision actor provenance: approve an additive created_by_principal_id FK for new revisions while retaining created_by_sub as compatibility provenance, or specify another exact-principal representation.
2. Queued-work revocation: decide whether already-authorized queued work continues after the initiating principal loses permission, or whether workers revalidate and cancel.
3. Permission composition: confirm document.upload + learning_resource.update for source attachment; document.process for initial processing; document.reprocess for later processing; learning_resource.publish for ResourceRevision publication, and whether publication is automatic or separately authorized.

No code, schema, or test files were changed. No tests were executed. B1 remains design-only until the owner decisions are resolved and the design is approved.

## Time record — B1 Understand/Design/Challenge

| Task | Estimate | Start (UTC) | End (UTC) | Active effort | Elapsed | Waiting/blocked | Rework | Result |
|---|---:|---|---|---|---:|---:|---:|---|
| B1-UNDERSTAND-DESIGN-01 — Inspect LP lifecycle source/tests, reconcile Phase A ownership, define and challenge lifecycle contract | 25 min active | 2026-12-04T14:26:08Z | 2026-12-04T14:34:07Z | Not separately measured | 7.98 min | Not separately measured | 0 min observed | Draft prepared; owner decisions pending |

The estimate is retained unchanged. Elapsed is wall-clock; active effort and waiting were not separately measured.
