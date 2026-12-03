# Learning Resource Phase 2 — Stage 0 Readiness Review

**Date:** 2026-12-03  
**Branch:** `feat/learning_resource_design`  
**Commit:** `b79a20600e3c5a2d9c170acebd72dd6f3ce37681`  
**Result:** **NOT CERTIFIED**  
**Scope:** Read-only Stage 0 certification for Learning Resource Phase 2. Book integration and Book behavior are out of scope.

## 1. Executive result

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
