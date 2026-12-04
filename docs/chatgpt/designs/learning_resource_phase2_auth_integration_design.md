# Learning Resources — Phase 2 Authentication, Authorization, API, and Document Lifecycle Integration

**Status:** Approved for design; implementation not authorized by this document  
**Date:** 2026-12-02  
**Design baseline:** `balajit/learning_platform`, branch `feat/learning_resource_design`, accepted Phase 1 baseline `dd7de61227836191a473e1c9c296662b9de94c92`  
**Host authentication reference:** `balajit/master-it-backend`, branch `main` (source reviewed 2026-12-02)  
**Scope:** Learning Resource Phase 2 only. Book integration remains explicitly out of scope.

---

## 1. Purpose

Phase 1 established the independent Learning Resource domain and persistence foundation. Phase 2 makes that foundation safely usable by authenticated platform users and connects the Learning Resource lifecycle to the existing document-processing pipeline.

Phase 2 must solve six related concerns:

1. Resolve an authenticated user from the host platform's authoritative authentication/session system.
2. Define explicit authorization policies for Learning Resources, Courses, and Course–Learning Resource associations.
3. Expose authenticated Learning Resource and Course-association APIs.
4. Make source upload, processing, canonical snapshot publication, and ResourceRevision creation one coherent lifecycle.
5. Migrate clients away from the legacy document-centric upload/process routes through a planned deprecation period.
6. Preserve existing document-processing behavior and prevent accidental coupling to Book workflows.

This document is a target design and implementation contract. It does not authorize production code changes, migrations, route removal, or deployment.


## Architecture correction — LP independence and host-managed relationship (2026-12-04)

**Normative status:** This correction supersedes any conflicting earlier wording in this document. Learning Platform (LP) is an independently operable module. The host application manages its relationship to LP; the host is not the owner of LP's Course identity or domain model.

### A. Bounded-context ownership

1. LP owns LP Course UUIDs, Learning Resources, ResourceRevisions, CourseLearningResource associations, canonical document lifecycle, and LP persistence.
2. LP allocates its own Course UUID. It does not derive that UUID from a host integer Course ID.
3. The host provisions an LP Course and persists the relationship between its own Course ID and the LP Course UUID returned by LP. That mapping is host-owned, durable, unique, and managed entirely by the host.
4. LP must not persist host Course IDs, add host Course foreign keys, query host Course tables, or import host Course models/repositories.
5. Host provisioning must define idempotency and failure recovery: retrying a provision request must not create duplicate LP Courses or ambiguous mappings. If LP creation succeeds but host mapping persistence fails, the host must be able to recover the LP Course identity safely.
6. LP remains independently usable. It can create/manage LP Courses without a host Course or host mapping.

The current deterministic host integer-to-LP UUID helper is not the target identity contract. Replace it with LP-generated identity and a host-persisted mapping in the coordinated integration work.

### B. Authentication and principal identity

LP authentication is provider-neutral and adapter-based. The LP application defines a PrincipalResolver contract and receives a trusted resolver through application configuration. The host supplies an adapter when embedding LP; a standalone LP deployment supplies its own trusted identity adapter.

The normalized principal is identified by the pair (issuer, subject). Subject alone is not globally unique. Host integer user IDs are not LP ownership foreign keys. Persist issuer and subject for ownership/audit provenance, or use an equivalently collision-safe canonical principal key. Do not make LP persistence depend on the host users table.

The host adapter must validate credentials and resolve active host sessions using the host's authoritative mechanism. LP must not accept a token solely because its signature and expiry validate. LP must not import host auth/session/database internals. A missing resolver on a protected deployment fails closed; there is no local JWT-only fallback.

See the separate Learning Platform Authentication Architecture document for the complete authentication contract.

### C. Authorization boundary

Authentication establishes the principal; it does not grant blanket access.

- Host authorizes host-Course-scoped actions using its own Course mapping, ownership, enrollment, and permission rules before invoking LP.
- LP enforces LP-owned Resource ownership and LP Course/association policies.
- LP never resolves an LP Course UUID to a host integer Course ID and never queries host authorization tables.
- A principal alone does not prove host Course management authority.
- Any delegated host authorization context must be supplied over a trusted authenticated integration boundary, scoped to the target LP Course and operation, and validated by the configured adapter. Caller-controlled booleans or role fields are prohibited.
- Standalone LP uses LP-owned authorization policy or an explicitly configured policy adapter.

The host mapping does not create Resource ownership or sharing rights. Course association and Resource ownership remain separate decisions.

### D. Ownership and schema correction

Reassess the Phase 1 nullable LP Course owner field. It must not be interpreted as a host user ID. Inspect every consumer before deciding whether it represents a legitimate LP-owned concept or should be removed.

Review LearningResource owner/creator fields, document owner fields, and upload ownership markers. Subject-only ownership is insufficient across multiple issuers. The target identity is issuer + subject. Make owner identity non-null for user-owned protected resources; if system-owned resources are legitimate, represent them explicitly with an owner kind and service principal rather than NULL or a sentinel user.

This is a pre-production system, so correct schema and consumers directly when evidence justifies it; do not retain compatibility solely for hypothetical production data. However, inspect all development databases and fixtures before destructive changes. The Stage 0 isolated database being empty does not prove every development database is empty. Do not infer ownership from a host Course mapping, filename, path, title, or caller-supplied identifier.

### E. Decisions and remaining gates

Settled:
- LP Course identity is LP-owned; host mapping is host-owned.
- LP has no host Course/user schema dependency.
- Authentication is adapter-based and provider-neutral.
- Principal identity is issuer + subject.
- Host authorizes host-Course-scoped operations; LP authorizes LP-owned operations.
- LP standalone operation remains supported.

Stage 0 delta must still establish:
1. Host mapping storage, uniqueness, provisioning idempotency, and recovery behavior.
2. Every consumer and actual semantics of the LP Course owner field.
3. Ownership field/marker inventory across development databases and fixtures, and the required migration.
4. Host resolver composition point and active-session contract.
5. LP standalone resolver and Course policy configuration.
6. Whether host integration is in-process or service-to-service and the corresponding trusted delegation mechanism.
7. Same-transaction ResourceRevision publication or durable outbox/reconciliation.
8. Actual mounted route paths and consumer inventory.

### F. Scope and implementation sequence

The existing Phase 2 scope remains unchanged: authentication, authorization, APIs, Course association, upload/processing lifecycle, canonical publication, and staged legacy-route deprecation. Book integration remains excluded.

The revised stages are:
- Stage 0: read-only delta certification against this correction.
- Stage 1: LP authentication core and configured trusted resolver; host adapter integration.
- Stage 2: issuer-scoped ownership persistence, LP authorization policies, and host-owned mapping implementation in the host repository.
- Stage 3: LP Resource and Course association APIs.
- Stage 4: Resource-scoped upload/processing.
- Stage 5: canonical snapshot publication and ResourceRevision.
- Stage 6: legacy route/client migration.
- Stage 7: adversarial acceptance and release readiness.
- Stage 8: separate sunset decision.

This is a design correction, not implementation authorization. No production code, schema, migration, route, or host-auth behavior is authorized by this document.


## 2. Existing architecture and evidence

### 2.1 Phase 1 foundation

Phase 1 is accepted at commit `dd7de61227836191a473e1c9c296662b9de94c92`. It introduced:

- `lp_learning_resource`, `lp_resource_revision`, and `lp_course_learning_resource` persistence.
- `LearningResourceService` and `CourseLearningResourceService` as internal application services.
- A `LearningResource` with at most one attached `CanonicalDocument` in v1.
- `ResourceRevision` as immutable provenance for one published canonical source snapshot and its exact processing run.
- A Course association carrying course-specific role/order/notes.
- No public Learning Resource routes, no caller authorization, and no upload/processing publication hook.

The Phase 1 services explicitly state that Phase 2 must supply authenticated actor resolution and authorization. They remain the application-service foundation; routes must not bypass them and write directly to repositories.

### 2.2 Host authentication authority

`master-it-backend/src/auth.py` currently:

- Issues HS256 JWTs with `sub`, `sid`, `iat`, and `exp`.
- Uses `sub` as the string representation of the host's integer user ID.
- Resolves the `sid` against the persistent host `sessions` table in `get_current_user()`.
- Returns the authoritative user record and current roles/permissions after session lookup.

`master-it-backend/src/database/session.py` checks session expiry and returns no active session when the session is missing or expired. It also resolves roles and permissions from the database. The host authorization module separately checks instructor/admin capability and Course ownership for management operations.

**Required authority rule:** `master-it-backend` remains the source of truth for authentication, active sessions, host user identity, roles, permissions, and host Course ownership. Learning Platform must not independently decide that a JWT is still active merely because its signature and `exp` validate.

### 2.3 Current Learning Platform authentication gap

`learning_platform/api/auth.py` currently validates the JWT signature and expiry using the shared secret, then returns the decoded claims. It does not resolve `sid` against the host session store. Consequently, a revoked/deleted host session can remain usable on Learning Platform routes until token expiry.

The Learning Platform app is mounted by the host using `app.mount("/lp", get_lp_app())`. A mounted ASGI application does not automatically inherit the host FastAPI router dependencies. The integration must be explicit.

### 2.4 Existing ownership behavior is not a safe authorization policy

`documents_common.py` derives a subject from JWT `sub` (or falls back to `id`). Its current upload and persisted-document ownership helpers permit access when an owner marker or persisted `owner_sub` is absent. This may be a legacy compatibility behavior, but it is not acceptable as the authorization rule for new Learning Resource APIs.

**Required rule:** missing ownership evidence must never be interpreted as proof that the caller is authorized. Legacy records without trustworthy ownership must be handled by an explicit migration/adjudication policy, not an allow-by-default fallback.

### 2.5 Identity and Course key distinctions

The host `users.id` is an integer. Host `courses.id` is also an integer and `courses.owner_id` references `users.id`.

The Learning Platform `lp_courses.id` is a UUID. `lp_courses.owner_id` is an optional integer field, while `LearningResource.owner_sub` is a string. Therefore:

- A host user ID and a Learning Resource `owner_sub` are different representations and require an explicit mapping contract.
- A host Course ID and an LP Course UUID are not interchangeable.
- Do not cast, stringify, or otherwise equate identifiers without a defined mapping.
- Course provisioning/mirroring must be inspected before Phase 2 implementation chooses the authoritative mapping from host Course to LP Course.

The Course ID mapping is a **blocking implementation decision** if the current host provisioning flow does not persist a durable one-to-one host-course-to-LP-course reference.

## 3. Goals and non-goals

### 3.1 Goals

- A request to any protected Learning Platform endpoint is rejected if the host session is missing, expired, or revoked.
- All authenticated requests use a normalized principal with a stable host identity.
- Learning Resource ownership is checked independently from Course management rights.
- Course associations require authorization for both the target Course and the Learning Resource.
- New upload/processing work is initiated through a Learning Resource lifecycle.
- A published canonical snapshot creates exactly one corresponding ResourceRevision, idempotently.
- ResourceRevision records identify the exact document, processing run, and snapshot used.
- Existing clients receive a controlled migration path from document-centric endpoints.
- New routes have explicit request/response schemas, error contracts, and tests.
- The existing Book pipeline is not made a prerequisite for Learning Resource processing.

### 3.2 Non-goals

- Book integration, Book projection, Book readiness, Book authorization, Book revisions, BookProcess linkage, Book routing, or Book pipeline changes.
- Replacing the host's authentication provider or redesigning login, registration, OAuth, JWT issuance, or host session storage.
- Introducing a second Learning Platform user table or a separate Learning Platform login/session authority.
- Inferring ownership for legacy records from filenames, course titles, upload paths, or caller-supplied IDs.
- Automatic synchronization of Course subject/level with Learning Resource subject/intended level.
- Adding ResourceClassification or ClassificationAssertion.
- Learning Resource deletion API.
- Changing the Phase 1 domain cardinality: one Learning Resource has at most one canonical source document in v1.
- Removing legacy document routes as part of the initial Phase 2 rollout.

## 4. Target architecture

### 4.1 Component responsibilities

| Component | Responsibility |
|---|---|
| `master-it-backend` authentication/session layer | Validate JWT; resolve `sid`; reject inactive sessions; return authoritative user ID, roles, and permissions |
| Host-to-LP principal adapter | Adapt the authenticated host user into a small, typed Learning Platform principal contract |
| Learning Platform authentication dependency | Require the injected principal resolver; fail closed if not configured; expose principal to route handlers |
| Learning Platform authorization policies | Enforce LR ownership, Course management, and association-specific rules |
| Learning Resource API routes | Validate schemas, invoke policies, call application services, manage request-scoped transactions |
| `LearningResourceService` | Create/update resource metadata, attach canonical document, record published snapshot revision |
| `CourseLearningResourceService` | Add/remove Course associations after policy checks |
| Existing document pipeline | Process the uploaded source and persist canonical document/snapshot/run artifacts |
| Publication integration | Detect successful publication of a canonical snapshot and create the matching ResourceRevision idempotently |

### 4.2 Explicit principal injection contract

The preferred integration is an explicit host-supplied principal resolver installed on the mounted LP application at startup. The LP app must not import host database internals or independently query host session tables.

Conceptual contract:

```python
@dataclass(frozen=True)
class AuthenticatedPrincipal:
    host_user_id: int
    subject: str
    email: str | None
    roles: frozenset[str]
    permissions: frozenset[str]
    session_id: str
```

```python
class PrincipalResolver(Protocol):
    async def __call__(self, request: Request) -> AuthenticatedPrincipal: ...
```

Host startup configures the resolver on the LP app instance before serving requests. The resolver:

1. Extracts the Bearer credential from the request.
2. Uses the host's existing token validation.
3. Resolves `sid` using the host session lookup.
4. Rejects missing, expired, or revoked sessions with HTTP 401.
5. Returns the authoritative host user ID and current DB-derived roles/permissions.
6. Does not trust caller-supplied identity headers, body fields, query parameters, or JWT role claims.

LP's `get_current_principal` dependency obtains this resolver from application state and invokes it. If the resolver is missing or malformed, LP returns a server configuration error and does not fall back to its current signature-only decoder. A separately deployed LP service would need a separately designed trusted identity contract; that is not silently inferred by this mounted-app design.

The exact Python callable shape may be adjusted during implementation to fit FastAPI dependency injection, but the trust boundary and behavior above are normative.

### 4.3 Stable ownership subject

The Phase 1 `owner_sub` and `created_by_sub` fields are strings. For the current host, JWT `sub` is the string form of `users.id`, while `get_current_user()` returns that user ID as an integer.

The adapter must expose both:
- `host_user_id`: integer for host Course ownership checks and host authorization calls.
- `subject`: canonical string used for LP ownership/provenance fields.

For compatibility with the existing host token contract, the initial canonical subject should be the decimal string form of the authoritative `host_user_id`, unless inspection of actual persisted Phase 1/legacy data shows a different established representation. Do not derive it from an unvalidated token claim once the session has been resolved.

Before implementation, inventory existing `owner_sub`, `created_by_sub`, and `.owner_sub` marker values. If they do not consistently match this mapping, define a controlled data migration or explicit legacy ownership policy. Do not silently rewrite ownership.

### 4.4 Authorization placement

Authorization is enforced at the API/application boundary before calling Phase 1 services. Repositories remain persistence components and are not authorization engines.

Policies should be pure or narrowly scoped services with explicit inputs:
- authenticated principal;
- target Learning Resource;
- target LP Course and its verified host Course mapping;
- requested operation.

No route may accept `owner_sub`, `created_by_sub`, `actor_sub`, `owner_id`, or roles/permissions as caller-controlled authority fields. These values are derived from the principal or authorization result.

## 5. Authorization model

### 5.1 Learning Resource policy

For v1, a Learning Resource is owner-managed.

| Operation | Allowed principal |
|---|---|
| Create Learning Resource | Authenticated user; owner is assigned from principal |
| Read own Learning Resource and revisions | Owner |
| Update metadata | Owner |
| Attach source document | Owner, through lifecycle operation |
| Start/retry processing | Owner |
| Read processing status/results through the resource | Owner, subject to the same ownership rule |
| Read another user's resource | Deny unless a future explicit sharing policy is designed |
| Change owner | Not supported in v1 |
| Delete resource | Not supported in v1 |

A host admin role must not automatically imply LR ownership or access unless a deliberate administrative-support policy is approved and audited. General admin bypass is not inferred from Course management privileges.

### 5.2 Course management policy

Course authorization is based on the authoritative host Course record, not on a caller-provided LP Course owner field.

- Course managers must satisfy the host's instructor/admin capability policy.
- A non-admin manager must own the host Course, consistent with the host `require_course_manager` behavior.
- An admin may manage Courses according to the host policy.
- Learner enrollment/content access is not sufficient to create or remove Course–Learning Resource associations.
- Read access to a Course's Learning Resource list may later support enrolled learners, but that is distinct from management operations and must be explicitly specified before implementation.

The implementation must resolve LP Course UUID to its host Course record through a durable, verified mapping. It must not assume UUID and integer Course IDs are the same.

### 5.3 Association policy

A Course–Learning Resource association is a separate authorization decision:

- Adding a resource requires the caller to be authorized to manage the Course **and** to manage/attach the Learning Resource.
- Removing an association requires Course management rights and must not delete the Learning Resource or its ResourceRevisions.
- Course ownership does not grant ownership of every attached Learning Resource.
- Learning Resource ownership does not grant management rights over arbitrary Courses.
- Association role, position, and notes remain attributes of the association.
- Association actor provenance is derived from the principal, never accepted from the request body.

For v1, the safest default is owner-only association: the caller must own the LR and be a manager of the target Course. Cross-owner sharing is not implied by the association table and requires a later explicit sharing/consent design.

### 5.4 Legacy records

Records with NULL/empty owner identity or untrusted historical owner markers are not automatically accessible to all users.

Before enabling new resource-scoped APIs over legacy documents:
1. Inventory ownership coverage.
2. Classify records with authoritative ownership evidence versus ambiguous ownership.
3. Define whether ambiguous records are quarantined, admin-adjudicated, or migrated from an authoritative host relationship.
4. Record any migration provenance.
5. Ensure authorization tests prove that missing ownership fails closed.

No automatic ownership assignment from Course association, filesystem directory, document title, or upload caller is permitted without authoritative evidence.

## 6. API design

The API surface is resource-oriented. Exact schema names and endpoint paths may be refined, but the semantics below are required.

### 6.1 Learning Resource endpoints

Proposed base: `/lp/api/learning-resources`

| Method | Path | Purpose | Authorization |
|---|---|---|---|
| `POST` | `/` | Create metadata-only Learning Resource | Authenticated; owner derived |
| `GET` | `/{resource_id}` | Get resource metadata and current revision summary | Owner |
| `PATCH` | `/{resource_id}` | Update metadata only | Owner |
| `GET` | `/{resource_id}/revisions` | List immutable ResourceRevisions | Owner |
| `GET` | `/{resource_id}/revisions/{revision_id}` | Get revision provenance | Owner |
| `POST` | `/{resource_id}/source` | Upload/replace source and initiate processing | Owner |
| `GET` | `/{resource_id}/processing` | Get current/latest processing state | Owner |
| `POST` | `/{resource_id}/processing/retry` | Retry failed/eligible processing | Owner |

A resource can be created before a source is uploaded. Uploading or replacing the source is a lifecycle operation that attaches one canonical document to the resource and starts processing. A second independent source document is a separate Learning Resource in v1.

`PATCH` must distinguish omitted fields from explicit `null` where null is a supported clear operation. This avoids the Phase 1 API-contract ambiguity around clearing optional metadata.

### 6.2 Course association endpoints

Proposed base: `/lp/api/courses/{course_id}/learning-resources`

| Method | Path | Purpose | Authorization |
|---|---|---|---|
| `GET` | `/` | List resources associated with Course | Course read policy; define separately from management |
| `POST` | `/` | Associate an existing LR with Course | Course manager + LR owner |
| `PATCH` | `/{resource_id}` | Update association role/order/notes | Course manager + LR owner |
| `DELETE` | `/{resource_id}` | Remove association only | Course manager |

The `course_id` path parameter is the LP Course UUID for this API unless a stable external-ID route is explicitly chosen. Mapping to the host integer Course ID must be resolved server-side.

### 6.3 Upload request contract

The new upload operation should accept:
- source file as multipart upload;
- optional/required metadata only where the domain requires it;
- idempotency key for retry-safe request submission, preferably via `Idempotency-Key`;
- no owner, creator, Course owner, actor, processing-run, snapshot, or canonical-document identifiers supplied as authority.

The response should return:
- `resource_id`;
- `document_id`;
- processing operation/run identifier when created;
- status (`accepted`/`queued`);
- a status URL or resource processing URL.

Do not return a filesystem path. Do not expose upload directory names as security tokens.

### 6.4 Processing status and errors

Processing is asynchronous and should use an explicit status model (for example `queued`, `processing`, `published`, `failed`, `cancelled` if supported by the existing pipeline). The implementation must map the actual persisted process/run states rather than inventing a second inconsistent state machine.

Use stable error semantics:
- `401`: missing/invalid token or inactive host session.
- `403`: authenticated but unauthorized.
- `404`: resource/course/revision not found (avoid leaking existence where policy requires concealment).
- `409`: invalid lifecycle transition, active duplicate processing, or incompatible state.
- `413`: upload exceeds configured size limit.
- `415`: unsupported media type.
- `422`: schema or semantic validation failure.
- `503`: required host identity resolver or processing dependency unavailable, where appropriate.
- `500`: unexpected internal failure without exposing secrets or filesystem details.

## 7. Document processing and publication lifecycle

### 7.1 Target flow

1. Authenticated request reaches the host application.
2. Host validates the JWT and resolves the active session.
3. LP receives a normalized principal from the injected resolver.
4. LP verifies resource ownership and lifecycle eligibility.
5. Upload bytes are validated and stored using the existing secure upload/storage abstractions.
6. A canonical `Document` is created/identified and attached to the Learning Resource through `LearningResourceService.attach_document`.
7. The document processing run is enqueued using the existing processing infrastructure.
8. The pipeline produces its canonical document snapshot and associated provenance.
9. A publication integration point records a ResourceRevision using:
   - resource ID;
   - document ID;
   - exact processing run ID;
   - exact canonical snapshot ID;
   - `created_by_sub` derived from the authenticated principal/system publication actor.
10. The ResourceRevision creation is idempotent and only occurs after the snapshot is durably published.
11. API status becomes `published` only when the canonical snapshot and ResourceRevision are both durable and consistent.

### 7.2 Publication hook semantics

`LearningResourceService.record_published_snapshot(...)` already exists as a Phase 1 service operation, but Phase 1 intentionally has no producer/hook calling it.

Phase 2 must add the hook at the authoritative canonical-snapshot publication boundary—not at upload time, not merely when a process row is enqueued, and not on a partial/intermediate pipeline stage.

Requirements:
- The hook receives identifiers from the actual publication transaction/result; it must not rediscover or guess the current snapshot.
- The ResourceRevision references the exact document/run/snapshot tuple.
- The tuple must be validated against persisted records.
- Repeated delivery/retry must not create duplicate revisions.
- A failed ResourceRevision write must be recoverable without rerunning the entire document pipeline unnecessarily.
- The system must not report successful resource publication while the revision record is absent.
- Transaction boundaries must be explicit. If canonical snapshot and ResourceRevision cannot share one database transaction, use a durable outbox/retry mechanism or equivalent reconciliation process; do not rely on a best-effort in-process callback.
- Publication must be independent of Book creation, Book readiness, Book revisions, or Book processing.

### 7.3 Source replacement and revision semantics

- A resource has at most one current canonical document attachment in v1.
- Replacing its source is an explicit owner-authorized operation.
- A new source document must not silently overwrite or mutate a previously published canonical snapshot.
- A newly published canonical snapshot creates a new ResourceRevision.
- Metadata-only updates do not create ResourceRevisions.
- Failed or unpublished processing attempts do not create a published ResourceRevision.
- Define whether a resource can temporarily have no current document while a replacement is processing; preserve prior published revision provenance regardless.
- Concurrency control must prevent two simultaneous source replacements from racing and attaching inconsistent documents or publishing out of order.

## 8. Deprecation and migration of existing document routes

### 8.1 Policy

The existing document-centric endpoints are legacy lifecycle APIs. Phase 2 should migrate clients to Learning Resource-scoped operations and then deprecate the legacy upload/process/enrich flow.

**Deprecation is staged, not immediate removal.** Existing clients must have a documented transition period. Do not remove routes in the same change that introduces the replacement API.

The existing `POST /upload` route is already declared `deprecated=True` in the current `documents_write.py`; Phase 2 should make the deprecation intentional, consistent, and comprehensive rather than treating that one decorator as a completed migration.

### 8.2 Route inventory and treatment

The following paths are defined inside the LP app under the `/lp/api/documents` router prefix. The host mounts the LP app at `/lp`; verify the externally visible composed path during implementation because the current configuration may result in a repeated `/lp` prefix.

| Existing route | Current purpose | Phase 2 treatment |
|---|---|---|
| `POST /lp/api/documents/upload` | Upload source file and return `doc_id` | Already marked deprecated; retain temporarily, add migration guidance and response headers; replacement is `POST /lp/api/learning-resources/{id}/source` or equivalent |
| `POST /lp/api/documents/{doc_id}/process` | Queue full document pipeline; includes `agents_only` option | Deprecate document-centric invocation for LR-owned sources; replacement is resource processing operation. Preserve Book-specific agent behavior separately and do not migrate it into LR |
| `POST /lp/api/documents/{doc_id}/enrich` | Queue or return cached processing/enrichment results | Deprecate for LR lifecycle; use resource processing/status/results. Book-only enrichment semantics remain outside LR scope |
| `GET /lp/api/documents/{doc_id}/tree` | Read canonical document tree | Mark deprecated only when equivalent resource/revision-scoped read is available; preserve during client migration |
| `GET /lp/api/documents/{doc_id}/units` | Read extracted learning units | Same staged read-route deprecation |
| `GET /lp/api/documents/{doc_id}/concepts` | Read concept graph | Same staged read-route deprecation |
| `GET /lp/api/documents/{doc_id}/study-plan` | Read generated study plan | Same staged read-route deprecation |
| `GET /lp/api/documents/{doc_id}/export/json` | Export pipeline outputs | Same staged read-route deprecation; preserve export capability |
| `GET /lp/api/documents/{doc_id}/nodes/{node_id}/image` | Read figure image bytes | Same staged read-route deprecation; resource/revision read must preserve image access |

`POST /lp/api/documents/book-shelf` is Book-shelf functionality and is **not** deprecated by this Learning Resource design. It remains outside the LR lifecycle. Likewise, Book-only agent processing behavior must not be reinterpreted as a Learning Resource operation.

The `documents` routes also contain behavior that is not simply a file upload lifecycle. The implementation must inspect every route and caller before marking it deprecated; this table is the current known route inventory, not permission to remove unrelated capabilities.

### 8.3 Deprecation phases

**Stage A — Replacement availability**
- Implement and secure LR upload/processing/status/read operations.
- Add route-level and OpenAPI deprecation metadata to the applicable legacy endpoints.
- Add `Deprecation`, `Sunset`, and `Link` headers where the platform's API conventions support them.
- Document the replacement route and migration example.
- Emit structured usage telemetry for legacy route calls without logging tokens, file contents, or sensitive payloads.

**Stage B — Client migration**
- Migrate first-party UI and platform workflows to Learning Resource APIs.
- Identify external/unknown consumers from telemetry and API usage inventory.
- Provide a compatibility mapping where a legacy `doc_id` can be resolved to its owning `resource_id`; do not guess for orphan/legacy documents.
- Maintain old routes for the announced deprecation window.
- Where safe, legacy write routes may delegate to the new application-service lifecycle only if the request can be mapped to a single authorized Learning Resource. They must not create unowned documents or bypass LR ownership checks.

**Stage C — Sunset**
- Announce a concrete sunset date only after replacement parity and client migration evidence exist.
- Return a clear migration error after sunset, or remove the route in a separately reviewed release.
- Do not delete stored documents, snapshots, ResourceRevisions, or Book data as part of route removal.
- Keep any necessary read-only compatibility endpoint only if explicitly approved and secured.

No fixed sunset date is set by this design. It is a release-management decision based on consumer inventory and migration evidence.

### 8.4 Compatibility constraints

- Existing `doc_id` values must not be reinterpreted as `resource_id`.
- A document may be legacy/unowned or may not have a Learning Resource. Such records require explicit handling.
- The legacy upload endpoint currently requires `course_name` and `course_id`; this request shape is not a substitute for a Learning Resource identifier or authorization proof.
- Legacy owner markers that are missing must not grant access.
- Deprecating the route does not deprecate the underlying canonical document, processing, export, or image capabilities.
- Avoid a flag day migration.

## 9. Suggested package layout

The final layout should follow existing package conventions, but keep the new concerns separated:

```text
src/learning_platform/
  api/
    auth.py                         # LP principal dependency; no independent JWT authority
    principal.py                    # Principal and resolver protocol (or equivalent)
    authorization/
      __init__.py
      learning_resource.py          # owner policy
      course.py                     # Course manager policy adapter
      association.py                # dual-authorization policy
    routes/
      learning_resources.py         # LR CRUD, source, revisions, processing
      course_learning_resources.py  # Course association API
      documents_write.py            # legacy compatibility routes, staged deprecation
      documents_read.py             # legacy read routes, staged deprecation
    schemas/
      learning_resource.py
      course_learning_resource.py
  services/
    learning_resource_service.py    # Phase 1 service, extended only where needed
    course_learning_resource_service.py
    resource_processing_service.py  # lifecycle orchestration / idempotency
    resource_publication.py         # exact snapshot -> ResourceRevision hook
```

Avoid creating generic policy frameworks or a second identity subsystem. The design calls for a small, explicit set of principal and authorization contracts.

## 10. Data and migration considerations

Phase 1 schema is the baseline. Do not add tables or columns simply to duplicate data already authoritative in the host.

Potential schema changes should be proposed only after inspecting the existing Course provisioning/mapping flow and ownership data. In particular:

- Determine whether `lp_courses.owner_id` is reliably populated from host `courses.owner_id`.
- Determine how host integer Course IDs map to LP UUID Course IDs.
- Determine whether a mapping table/column already exists in the host provisioning workflow.
- Determine whether LP `owner_sub` values match decimal host user IDs.
- Determine whether legacy documents have persisted owner identity and whether upload marker ownership is complete.
- Determine whether processing run/snapshot publication can share a transaction with ResourceRevision creation or needs an outbox.

Any required migration must be additive, reversible where feasible, tested against PostgreSQL and SQLite minimum support, and must not infer ownership for ambiguous rows. Do not backfill Learning Resources from all existing documents automatically.

## 11. Security requirements

1. Host session lookup is mandatory on every protected request; JWT signature validation alone is insufficient.
2. LP fails closed when the host principal resolver is absent.
3. Do not trust caller-supplied owner, actor, role, permission, Course owner, document owner, or processing provenance values.
4. Do not accept identity from arbitrary forwarding headers. If a trusted internal header is ever selected instead of in-process resolver injection, host middleware must strip inbound copies and inject a cryptographically/authentically protected value over a trusted boundary. This is not the preferred design.
5. Resource ownership and Course management are separate checks.
6. Course association requires both checks.
7. Missing ownership metadata is deny/quarantine, not allow.
8. Use opaque identifiers and avoid existence leaks where required.
9. Validate upload filename, content type, size, storage path, and file contents using existing safe storage controls.
10. Do not return local filesystem paths or sensitive processing internals.
11. Do not log bearer tokens, session IDs, source bytes, or private document text.
12. Enforce authorization on reads as well as writes, including images and exports.
13. Background processing must carry immutable, server-created resource/document/run correlation; it must not depend on an HTTP request context remaining alive.
14. Audit security-sensitive ownership/association changes with principal identity and target IDs.

## 12. Transaction, idempotency, and concurrency requirements

- Route handlers own request transaction boundaries; service methods should not unexpectedly commit if Phase 1's caller-owned transaction contract is retained.
- Upload persistence and process enqueue must be recoverable if one succeeds and the other fails.
- Use an idempotency key or equivalent deduplication for client retries.
- Prevent concurrent attachment/replacement operations for one resource from racing.
- Prevent multiple active processing runs for the same resource/source where the pipeline does not support them.
- Snapshot publication and ResourceRevision creation must be idempotent.
- A retry of the publication hook must not create a second revision for the same exact source snapshot.
- Use explicit state transitions and optimistic/pessimistic concurrency controls consistent with the existing persistence design.
- Do not treat an HTTP 202 response as proof of processing success or snapshot publication.

## 13. Observability and operational behavior

Record structured events for:
- authenticated principal resolution success/failure (without token/session secrets);
- authorization denials by policy and operation;
- LR creation and metadata updates;
- source upload and attachment;
- processing enqueue/start/completion/failure;
- snapshot publication;
- ResourceRevision creation/retry/failure;
- legacy route usage by route template and client/application identifier.

Metrics should include:
- legacy route request counts;
- LR upload and processing counts;
- processing latency and failure rate;
- publication-hook retry/failure count;
- resources with processing complete but missing revision;
- ambiguous legacy ownership records;
- authorization denials.

A reconciliation task or operational query should detect published canonical snapshots that lack a matching ResourceRevision. Any automated repair must be idempotent and auditable.

## 14. Implementation sequence

Implementation should be split into reviewable increments. Each increment must include focused tests and must preserve the Phase 1 boundary.

### Increment 0 — Resolve prerequisites
- Inspect host Course provisioning and LP Course mirror creation.
- Confirm authoritative host Course-to-LP Course mapping.
- Inventory `owner_sub`, `created_by_sub`, `.owner_sub`, and document ownership coverage.
- Inspect exact canonical snapshot publication transaction/callback.
- Inventory all clients of legacy document routes and confirm effective mounted URL paths.
- Decide the legacy orphan-document policy.
- Record any schema change proposal separately before implementation.

### Increment 1 — Host principal integration
- Define typed principal and resolver contract.
- Inject host resolver into mounted LP app during host startup.
- Make LP protected routes use the resolver.
- Remove signature-only fallback from protected routes.
- Test active session, missing session, expired session, revoked session, invalid signature, missing resolver, and role/permission refresh.

### Increment 2 — Authorization policies
- Implement LR owner policy.
- Implement Course manager policy using authoritative host Course data/mapping.
- Implement association dual-authorization policy.
- Ensure all policy failures occur before writes.
- Test owner/non-owner, admin, instructor, learner, cross-owner association, missing owner, and missing Course mapping.

### Increment 3 — Learning Resource APIs
- Add schemas and authenticated resource CRUD/read routes.
- Add revision list/detail routes.
- Add Course association routes.
- Wire existing Phase 1 services and transaction management.
- Test validation, ownership, not-found behavior, metadata patch semantics, and association invariants.

### Increment 4 — Source upload and processing lifecycle
- Add resource-scoped source upload.
- Secure storage and document attachment.
- Enqueue processing with resource correlation.
- Add processing status/retry behavior.
- Test upload limits, invalid files, idempotency, duplicate requests, concurrent replacement, and enqueue failure recovery.

### Increment 5 — Publication hook
- Integrate at durable canonical snapshot publication boundary.
- Create ResourceRevision from exact IDs.
- Add idempotent retry/reconciliation.
- Test wrong document/run/snapshot combinations, duplicate delivery, partial failure, and no-Book dependency.

### Increment 6 — Legacy route deprecation
- Mark applicable write and read routes deprecated.
- Add migration headers/docs/telemetry.
- Migrate first-party consumers.
- Prove old and new routes enforce equivalent authorization during transition.
- Do not remove routes in this increment.

### Increment 7 — Adversarial acceptance and sunset readiness
- Run full relevant test suites and PostgreSQL integration tests.
- Perform route inventory and client-consumer audit.
- Verify no signature-only protected path remains.
- Verify no missing-owner allow path remains for new LR operations.
- Verify every published LR snapshot has exactly one ResourceRevision.
- Produce an evidence-based acceptance report.
- Set sunset date only after migration evidence and separate approval.

## 15. Test strategy and acceptance criteria

### 15.1 Authentication tests
- A valid JWT with active host session succeeds.
- A valid JWT with deleted/revoked session returns 401 immediately.
- An expired host session returns 401 even if JWT `exp` has not elapsed.
- Invalid signature/algorithm/token returns 401.
- A missing resolver fails closed.
- Roles/permissions are sourced from host session resolution, not request claims.
- LP does not silently fall back to local JWT decoding.

### 15.2 Authorization tests
- Owner can create/read/update own LR.
- Another user cannot read/update/upload/process the LR.
- A learner enrollment alone cannot manage Course associations.
- A valid Course manager can associate only a resource they are authorized to attach.
- Resource ownership alone cannot grant access to an unrelated Course.
- Course ownership alone cannot grant ownership of another user's LR.
- Missing owner identity is denied or quarantined.
- All image/export/read routes enforce authorization.

### 15.3 Lifecycle tests
- Resource can exist without a document.
- Upload attaches one document to one resource.
- A second independent source is represented by a second LR.
- Processing enqueue is retry-safe.
- Failed processing does not create a ResourceRevision.
- Successful publication creates a revision for the exact document/run/snapshot.
- Duplicate hook delivery creates no duplicate revision.
- New published snapshot creates a new revision.
- Metadata-only changes do not create revisions.
- Book services/readiness/revisions are not invoked as a prerequisite.

### 15.4 Deprecation tests
- Legacy routes are identified in OpenAPI as deprecated.
- New routes are not deprecated.
- Legacy endpoints remain available during the transition period.
- Legacy routes cannot bypass the new principal/authorization boundary.
- A legacy document without a verified LR mapping is not silently assigned to a caller.
- Usage telemetry counts legacy calls without sensitive data.
- Book-shelf and explicitly Book-only behavior are not accidentally removed or rewritten.

### 15.5 Release acceptance
Phase 2 is acceptable only when:
- Host session revocation is effective for LP endpoints.
- Identity mapping is documented and tested.
- Course ID mapping is authoritative and tested.
- All LR and association operations have explicit authorization tests.
- Resource upload, processing, publication, and revision provenance work end-to-end.
- No ResourceRevision is created from an unpublished or mismatched snapshot.
- Legacy route deprecation is observable and documented.
- Existing Book workflows remain unaffected.
- PostgreSQL integration tests and relevant regression suites pass.
- An adversarial review finds no critical/high unresolved authorization or provenance gaps.

## 16. Blocking decisions and explicit open questions

These are implementation gates, not assumptions to fill in during coding:

1. **Host Course ↔ LP Course mapping:** What durable field/table maps integer `master-it-backend.courses.id` to UUID `lp_courses.id`? Does current provisioning already persist it? This must be established before Course authorization routes are implemented.
2. **Legacy ownership coverage:** Do existing LP document rows and `.owner_sub` markers consistently contain the string host user ID? What is the approved disposition for NULL/ambiguous ownership?
3. **Resource source replacement:** During replacement processing, does the prior published revision remain the current readable revision until the new snapshot publishes, or is the resource marked unavailable? The design recommends retaining the last published revision while replacement is pending.
4. **Snapshot publication transaction:** Can ResourceRevision creation participate in the canonical snapshot transaction? If not, what durable outbox/retry mechanism is already available?
5. **Legacy route sunset window:** What deprecation period is appropriate after first-party migration and consumer inventory? No date is assumed here.
6. **Course read policy:** Should enrolled learners be able to read resources associated with a Course, and if so, which resource fields/results are visible? Management rights remain separate.
7. **Cross-owner sharing:** v1 defaults to requiring LR owner plus Course manager for association. Is cross-owner sharing intentionally deferred? This design assumes yes.
8. **Mounted path normalization:** The host mounts the LP app at `/lp`, while the LP child app currently registers `/lp/api/...` paths. Confirm actual externally exposed paths and correct the prefix composition as a separate routing concern if necessary; do not silently break existing clients.

## 17. Phase boundaries and change control

- This document authorizes design documentation only.
- Phase 2 implementation requires a separate implementation go-ahead after the blocking prerequisites are resolved or explicitly accepted.
- No code, schema, migration, route, or host-auth changes are authorized by this document.
- No Book integration is authorized.
- Phase 1 remains accepted and should not be reopened absent a new, evidence-backed defect.
- Existing legacy routes are to be deprecated through a staged migration; they are not to be removed immediately.
- No commit or push is implied by producing this design artifact.

## 18. Source references reviewed

### Learning Platform (`feat/learning_resource_design`)
- `src/learning_platform/api/auth.py`
- `src/learning_platform/api/app.py`
- `src/learning_platform/api/deps.py`
- `src/learning_platform/api/routes/documents.py`
- `src/learning_platform/api/routes/documents_common.py`
- `src/learning_platform/api/routes/documents_write.py`
- `src/learning_platform/api/routes/documents_read.py`
- `src/learning_platform/api/routes/courses.py`
- `src/learning_platform/api/schemas.py`
- `src/learning_platform/services/learning_resource_service.py`
- `src/learning_platform/services/course_learning_resource_service.py`
- `src/learning_platform/infrastructure/persistence/models/course.py`
- `src/learning_platform/infrastructure/persistence/models/learning_resource.py`
- `src/learning_platform/infrastructure/persistence/repositories/course.py`

### Host (`master-it-backend`, `main`)
- `src/auth.py`
- `src/authorization.py`
- `src/database/session.py`
- `src/database/models.py`
- `src/database/repositories/users.py`
- `src/main.py`

**Review limitation:** This design was prepared from remote GitHub source inspection. No local checkout, code changes, test execution, or runtime integration verification was performed for this design artifact.