# Learning Resources Phase 2 — Staged Implementation Plan

**Status:** B2-R1 is COMPLETE / QUALIFIED at `38b7a37f1fcb1a53b70d3b8b2ea035701af68615`. B3 Upload and attachment implementation and bounded cleanup remediation are committed through pushed HEAD `b61e4807e91bb67fed8dde4cf65bbe6a43d74fa9`; the specific cleanup finding is closed after Luna-reported validation and ChatGPT diff review, but B3 overall qualification has not been granted. The next pilot slice is B4 Processing orchestration; current work is UNDERSTAND/DESIGN ONLY. No B4 implementation, merge, deployment, or production migration is authorized.  
**Date:** 2026-12-04  
**Target repository:** `balajit/learning_platform`  
**Target branch:** `feat/learning_resource_design`  
**Design authority:** [Learning Resource Phase 2 Authentication, Authorization, API, and Document Lifecycle Integration](../designs/learning_resource_phase2_auth_integration_design.md); [B1 Lifecycle Contract](../designs/learning_resource_phase2_lifecycle_contract_design.md)  
**Last inspected branch baseline (B1):** `114ed35113acdd0f2bfe30cc5c60fb6ca0becb6e`  
**B2 implementation baseline:** `b877a08c96b2fa6aa7cff55f52b527329165f001` (2026-12-04T14:57:49Z)  
**External repository references:** Historical only; no host repository is in Phase B scope or is a dependency.  
**Scope:** `learning_platform` only. Host integration and cross-repository dependencies are explicitly out of scope.

---

## 1. Purpose and delivery model

This plan decomposes Phase 2 into independently reviewable stages. The objective is to make Learning Resources safely usable by authenticated platform users, connect resource-scoped source processing to canonical snapshot publication, and provide a controlled migration from document-centric routes.

The implementation must follow the owner-approved B1 lifecycle contract. The three B1 owner decisions are resolved in that design; B2 implementation was explicitly authorized by the owner at 2026-12-04T14:53:35Z. This plan is an execution sequence and bounded handoff contract.

### Responsibility legend

- **[CHATGPT — INVESTIGATE/CERTIFY]** ChatGPT performs read-only source investigation, prerequisite analysis, adversarial review, and certification recommendations.
- **[CHATGPT — DESIGN/IMPLEMENT/REVIEW]** ChatGPT owns technical design, source-code implementation, and independent implementation review within the user-approved scope.
- **[LUNA — VALIDATE/TEST]** Luna executes explicitly assigned tests, lint, migration, and runtime validation commands against the exact commit and reports commands, environment, duration, and raw results. Luna does not implement, investigate/certify architecture, or make scope decisions.
- **[USER GATE]** The user approves material architecture, scope, and implementation progression.

**Default stage workflow:** ChatGPT investigates and defines the bounded stage contract → ChatGPT challenges the design and identifies blockers → the user authorizes the implementation scope → ChatGPT implements → Luna executes the agreed validation commands → ChatGPT reviews the exact commit and adjudicates evidence → the user approves the next stage.

A design review, certification recommendation, or request to prepare documentation is not implementation authorization.



## Architecture correction and revised execution contract (2026-12-04)

This section is normative and supersedes conflicting earlier wording in this plan.

### Independent LP boundary

- LP owns LP Course UUIDs and LP domain/persistence. LP generates the UUID and returns it when a Course is provisioned.
- The host owns the relationship between its Course ID and the LP Course UUID. The host persists a durable unique mapping and handles provisioning retries and partial failures.
- LP must not derive its UUID from a host integer, persist host Course IDs, import host Course models, or query host Course/user tables.
- Host authorization for host-Course-scoped actions occurs in the host before invoking LP. LP enforces LP-owned Resource and Course policies.
- LP remains independently operable without a host application.

### Authentication contract

- LP defines a provider-neutral PrincipalResolver configured at application composition.
- Principal identity is issuer + subject. Subject alone and host integer IDs are not global LP identity keys.
- Host integration supplies an adapter that validates the host token and active session. Standalone LP supplies a trusted adapter for its chosen identity authority.
- Missing resolver configuration fails closed. No signature-only fallback.
- LP does not import host authentication/session/database modules or implement a second login/token issuer.
- See docs/chatgpt/designs/learning_platform_authentication_architecture.md.

### Revised stage responsibilities

**Stage 0 delta — [CHATGPT: CERTIFY, READ ONLY]**
Certify the corrected architecture against current source. Specifically inspect host-owned mapping storage/provisioning/idempotency/recovery; LP Course identity allocation; every consumer of LP Course owner_id; issuer+subject ownership coverage across all available development databases and fixtures; host resolver composition and active-session semantics; standalone resolver configuration; host-to-LP call trust boundary; publication transaction/outbox; and actual route composition/consumers. Preserve the original Stage 0 report as historical evidence and append a dated delta rather than rewriting its original assumptions. No code/schema changes.

**Stage 1 — [CHATGPT: IMPLEMENT/REVIEW; LUNA: VALIDATE/TEST]**
Implement LP authentication core, immutable issuer+subject principal, resolver protocol, app-scoped injection, error mapping, fail-closed configuration, and host adapter at the host composition boundary. Add no LP-local login, user table, or token issuer. Verify active-session revocation.

**Stage 2 — [CHATGPT: IMPLEMENT/REVIEW; LUNA: VALIDATE/TEST]**
Implement LP-owned authorization and issuer-scoped owner/creator persistence. Implement host Course-to-LP Course mapping only in host-owned persistence. LP Course UUIDs are generated by LP. Verify no host schema dependency in LP. Correct nullable/subject-only ownership schema based on Stage 0 evidence; model system ownership explicitly if required.

**Stage 3 — [CHATGPT: IMPLEMENT/REVIEW; LUNA: VALIDATE/TEST]**
Implement Resource and Course association APIs using LP IDs. Host-facing Course operations must be authorized by the host before LP invocation. Standalone LP uses configured LP Course policy.

Stages 4–8 retain their existing lifecycle, publication, legacy-route migration, acceptance, and sunset responsibilities, but must observe this corrected boundary.

### Updated global implementation constraints

1. Schema changes are permitted when required to achieve the approved pre-production target architecture. They are not prohibited pending user approval of every individual column; however, Stage 0 must establish necessity and the user must approve the bounded implementation scope.
2. Inspect all development databases and fixtures before destructive changes. Do not infer emptiness from the isolated Stage 0 database.
3. Do not introduce compatibility abstractions solely for hypothetical production consumers. Preserve real development consumers and test fixtures intentionally.
4. Host mapping and host Course authorization belong to the host integration. LP domain and persistence remain host-independent.
5. No Book integration, Book pipeline changes, or scope expansion.
6. Documentation update does not authorize Phase 2 production implementation. Stage 0 delta and the user implementation gate remain required.


## 2. Global invariants and scope controls

These apply to every stage:

1. The host is authoritative for its own users, credentials, sessions, roles, permissions, and host Course ownership; LP does not depend on host persistence.
2. LP accepts a trusted configured principal resolver and fails closed if it is absent or invalid. No signature-only fallback is allowed on protected routes.
3. Principal identity is issuer + subject. Host integer user IDs are not LP ownership keys.
4. LP Course UUIDs are generated by LP. Host Course ↔ LP Course mapping is persisted and managed only by the host.
5. Host authorizes host-Course-scoped operations before invoking LP. LP independently enforces LP-owned policies and domain invariants.
6. Resource ownership and LP Course association permissions are separate; no implicit cross-owner sharing.
7. Missing or ambiguous ownership metadata never grants access. Correct pre-production schema/data rather than retaining compatibility for hypothetical consumers, subject to development-data inventory.
8. ResourceRevision is created only for a successfully published canonical snapshot and pins the exact document/run/snapshot tuple; duplicate delivery is idempotent.
9. Phase 1 services remain the application-service foundation. Routes must not bypass them by writing directly to repositories.
10. Book behavior remains independent; no Book integration, readiness dependency, revision linkage, routing, or pipeline change.
11. Existing document upload/process/read routes are inventoried and deprecated in stages; removal requires a separate sunset decision.
12. No automatic Learning Resource backfill from existing documents and no inferred ownership migration.
13. Migrations are allowed when required by the approved target architecture. Inspect all development databases and fixtures; test upgrade/downgrade; do not assume all development data is empty.
14. Preserve request-scoped transaction ownership and explicit idempotency/failure handling.
15. No secrets, bearer tokens, session IDs, source bytes, or private document text in logs.
16. Each stage has bounded file/package scope, negative-path tests, acceptance criteria, and a recorded commit SHA.

## 3. Stage 0 — Current-head readiness and prerequisite certification

**Type:** Read-only investigation; no production code changes  
**Lead:** [CHATGPT — INVESTIGATE/REVIEW]  
**Review:** [CHATGPT — CHALLENGE]  
**Gate:** User authorization received for the staged LP authentication implementation

### Objective

Certify that the Phase 2 design still matches the current branch after the Book redesign and migration-chain changes. The previous design was authored against an earlier Phase 1 baseline; the current branch must be treated as authoritative.

### Luna work items

- [CHATGPT — INVESTIGATE/REVIEW] Record the exact branch HEAD and verify the working target is `feat/learning_resource_design`.
- [CHATGPT — INVESTIGATE/REVIEW] Reconcile the current Alembic graph, including Book redesign migrations and the Learning Resource migration now numbered `lp017`. Identify the true head, parent chain, duplicate/branched revisions, and any stale references to the former LR migration number.
- [CHATGPT — INVESTIGATE/REVIEW] Trace host Course provisioning/mirroring and determine whether a durable host integer Course ID ↔ LP Course UUID mapping already exists. Identify the source of truth and uniqueness guarantees.
- [CHATGPT — INVESTIGATE/REVIEW] Inventory `owner_sub`, `created_by_sub`, upload `.owner_sub` markers, persisted document ownership, and NULL/ambiguous cases. Report coverage with counts/queries where available; do not infer ownership.
- [CHATGPT — INVESTIGATE/REVIEW] Trace canonical document, processing run, and snapshot persistence through the exact successful-publication boundary. Identify transaction boundaries, callbacks/events, retry behavior, and whether ResourceRevision creation can be atomic or needs a durable outbox/reconciliation path.
- [CHATGPT — INVESTIGATE/REVIEW] Trace host authentication/session resolution and the mounted LP app startup path in both repositories. Identify the exact point where the host resolver can be injected and the current LP auth dependency consumers.
- [CHATGPT — INVESTIGATE/REVIEW] Inventory every document upload/process/enrich/read route, effective externally visible mounted path, router prefix composition, and first-party caller. Distinguish Book-shelf/Book-only behavior from candidate LR legacy routes.
- [CHATGPT — INVESTIGATE/REVIEW] Identify legacy orphan-document cases and present safe disposition choices; do not choose a policy on the user's behalf.
- [CHATGPT — INVESTIGATE/REVIEW] Reconcile all eight design blocking decisions in Section 16 of the design document. Mark each as resolved with evidence, unresolved, or requiring a user decision.
- [CHATGPT — INVESTIGATE/REVIEW] Propose any required schema or cross-repository change as a separate, bounded recommendation. Do not implement it.

### Required deliverable

Create `docs/chatgpt/reviews/learning_resource_phase2_stage0_readiness.md` containing:
- exact branch and commit SHA;
- inspected repositories, files, and relevant symbols;
- current migration graph and actual LR migration revision;
- Course identity mapping evidence;
- ownership coverage and ambiguous-record disposition proposal;
- exact publication callback/transaction analysis;
- auth injection path and mounted-route path analysis;
- route/client inventory;
- design blocking-decision matrix;
- findings with severity, evidence, recommendation, and whether user decision is required;
- explicit result: `CERTIFIED`, `CONDITIONALLY CERTIFIED`, or `NOT CERTIFIED`;
- tests actually run (if any), exact commands, environment, and results; otherwise state that no tests were run.

### Acceptance criteria

Stage 0 is complete only when every Stage 1 prerequisite is evidenced, every unresolved design question is explicit, and no implementation assumption is hidden in the report. Any unresolved Course mapping or host resolver integration blocker must be addressed before the affected implementation stage begins.

## 4. Stage 1 — LP authentication core and trusted principal integration

**Type:** Authentication implementation  
**Lead:** [CHATGPT — DESIGN/IMPLEMENT/REVIEW]  
**Independent check:** [CHATGPT — INVESTIGATE/REVIEW], then [LUNA — VALIDATE/TEST]  
**Gate:** User authorization received for Stages 1A–1D; each sub-stage is independently certified before progression

### Objective

Implement authentication in four ordered increments: 1A provider-neutral core; 1B default OIDC JWT API bearer adapter; 1C interactive OIDC Authorization Code + PKCE and optional LP-owned revocable sessions; 1D generic custom-provider callback adapter. All flows converge on one issuer+subject principal. Host-specific adapter code remains in the embedding application and is not part of this LP-only change.

### Bounded implementation scope

- Stage 1A: immutable principal, typed failures, provider/resolver protocols, explicit registry, app-scoped injection, fail-closed dependency, and fake-provider tests.
- Stage 1B: OIDC discovery/JWKS JWT bearer validation, explicit issuer/API audience/client ID/algorithm/claim mapping, bounded metadata cache, key rotation, and trusted endpoint allow-list.
- Stage 1C: Authorization Code + PKCE, state/nonce, encrypted transaction cookie, one-time server-side state, ID-token validation, LP-owned opaque sessions, idle/absolute expiry, revocation, cookie flags, and CSRF.
- Stage 1C persistence: additive LP Alembic revision lp018 for session and one-time login-state tables.
- Stage 1D: generic callback provider for deployment-owned custom authorities; no host-specific imports or host repository changes.
- Remove the LP local shared-secret JWT decoder and JWT_SECRET configuration.
- Focused positive/negative tests for each increment.

### Required behavior

1. Principal identity is (issuer, subject); roles/permissions are trusted adapter attributes, not caller input.
2. The OIDC API adapter accepts only configured JWT access tokens intended for the LP API; OIDC ID tokens are rejected by the API bearer path.
3. Discovery and signing-key endpoints come only from trusted configuration and a configured HTTPS host allow-list; unknown key IDs trigger one bounded refresh.
4. Interactive login validates state, nonce, PKCE, exact redirect URI, signature, issuer, client audience, expiry, and one-time callback state.
5. LP sessions use opaque high-entropy cookies; only token hashes are persisted; session revocation and idle/absolute expiry are enforced.
6. Cookie-authenticated state-changing requests require double-submit CSRF validation; bearer and cookie credentials cannot be combined.
7. Custom adapters return the same immutable principal and are injected at app composition; host-specific validation remains host-owned.
8. No identity is accepted from caller-controlled headers, query parameters, or request body; authentication and authorization remain separate.
9. No LP-owned password store, external credential store, or identity-provider token issuer is introduced.

### Luna validation items

- [CHATGPT — INVESTIGATE/REVIEW] Verify provider-neutral contract, issuer+subject semantics, registry isolation, app-scoped resolver injection, and fail-closed dependency.
- [LUNA — VALIDATE/TEST] Execute OIDC JWT positive/negative cases: issuer, audience, client-ID/ID-token rejection, signature, algorithm, exp/nbf, unknown kid, JWKS rotation, malformed discovery, untrusted JWKS host, and authority outage.
- [LUNA — VALIDATE/TEST] Execute interactive flow cases: state/nonce mismatch, replay, PKCE, callback validation, open-redirect rejection, token exchange failure, cookie flags, CSRF, logout, idle/absolute expiry, revocation, and multi-instance persistence.
- [LUNA — VALIDATE/TEST] Run lp018 upgrade/downgrade against PostgreSQL and SQLite, including table/index metadata and rollback.
- [LUNA — VALIDATE/TEST] Verify custom callback adapter error mapping and that LP has no host imports or local JWT fallback.
- [CHATGPT — INVESTIGATE/REVIEW] Review exact implementation commit, all security boundaries, and outstanding host integration contract.

### Acceptance criteria

- API bearer and interactive OIDC both produce the same immutable issuer+subject principal.
- Entra JWT API access tokens are accepted only for the configured LP API audience; standard Google opaque access tokens are not misrepresented as JWTs.
- Interactive Google/Entra login uses the configured OIDC client and optional LP-owned sessions.
- Custom providers can be injected without changing LP domain services.
- LP auth core contains no host-specific imports, password store, or local JWT authority.
- All protected routes use the configured resolver; no local JWT fallback remains.
- Session persistence, expiry, revocation, and CSRF tests pass; lp018 migration upgrade/downgrade is verified.
- Authentication tests pass and exact commit/test evidence is recorded.

## 5. Stage 2 — Learning Resource and Course authorization policies

**Type:** Authorization implementation  
**Lead:** [CHATGPT — DESIGN/IMPLEMENT/REVIEW]  
**Independent check:** [CHATGPT — INVESTIGATE/REVIEW], [LUNA — VALIDATE/TEST]  
**Gate:** [USER GATE] after Stage 1 acceptance

### Objective

Implement explicit policies without conflating Learning Resource ownership, Course management, and association authority.

### Required behavior

- LR owner policy: create assigns owner from principal; only owner can read/update/upload/process/retry/read revisions in v1.
- Course manager policy delegates to authoritative host authorization behavior and uses the Stage 0 verified Course mapping.
- Association policy requires both LR-owner authorization and Course-manager authorization to add/update an association; removal requires Course-manager authorization and removes only the association.
- Learner enrollment does not grant management authority.
- Admin access follows host policy only where explicitly applicable; no blanket admin bypass for LR ownership is inferred.
- Missing/ambiguous owner identity and missing Course mapping fail closed.
- Authorization checks occur before writes and are enforced on reads as well as writes.
- Avoid a generic policy framework or a second user/identity subsystem.

### Luna work items

- [CHATGPT — INVESTIGATE/REVIEW] Review policy truth tables and adversarial cases before implementation, including cross-owner association, Course owner attaching another user's resource, LR owner attaching to unrelated Course, learner enrollment, admin, missing owner, missing mapping, and existence leakage.
- [LUNA — VALIDATE/TEST] Execute unit and API/service tests for allow/deny matrix and verify denied requests make no persistence changes.
- [CHATGPT — INVESTIGATE/REVIEW] Review all routes/services for authorization bypasses and ensure policy checks cannot be skipped by direct route paths.

### Acceptance criteria

Every LR and association operation has a named policy and negative tests. Course and LR authority remain independent. No missing-owner allow path exists. Failed authorization causes no write. Mapping lookup is authoritative and tested.

## 6. Stage 3 — Learning Resource APIs and Course association APIs

**Type:** API implementation  
**Lead:** [CHATGPT — DESIGN/IMPLEMENT/REVIEW]  
**Independent check:** [CHATGPT — INVESTIGATE/REVIEW], [LUNA — VALIDATE/TEST]  
**Gate:** [USER GATE] after Stage 2 acceptance

### Objective

Expose the Phase 1 services through authenticated, schema-validated APIs with stable error and transaction contracts.

### Required API surface

Learning Resource:
- create metadata-only resource;
- get resource;
- patch metadata;
- list revisions;
- get revision provenance.

Course association:
- list associated resources under the explicitly approved Course read policy;
- associate an existing LR;
- update association role/order/notes;
- remove association only (never delete LR or revisions).

Source upload and processing endpoints are deliberately deferred to Stage 5.

### Required behavior

- Use principal-derived ownership/actor values; reject or ignore no caller-supplied authority fields—prefer schemas that do not expose them.
- Reuse Phase 1 application services; no direct repository writes from routes.
- Request handlers own transaction boundaries consistent with current service contracts.
- PATCH distinguishes omitted fields from explicit null for supported clear operations.
- Use stable 401/403/404/409/422/5xx behavior and avoid resource/course existence leaks where required.
- Confirm and correct effective mounted route prefixes without breaking existing external URLs; treat route-prefix changes as compatibility-sensitive.
- Define Course read policy before exposing list results. Do not infer enrolled learner access without a user decision.

### Luna work items

- [CHATGPT — INVESTIGATE/REVIEW] Review endpoint contracts, schemas, OpenAPI, transaction handling, error semantics, and compatibility before implementation.
- [LUNA — VALIDATE/TEST] Test schema validation, owner isolation, not-found behavior, PATCH omitted-vs-null, revision immutability, association invariants, and Course read policy.
- [CHATGPT — INVESTIGATE/REVIEW] Verify routes invoke services and policies rather than repositories directly, and no delete endpoint or Book coupling was introduced.

### Acceptance criteria

Only approved APIs exist; schemas do not accept authority fields; service contracts are preserved; transaction boundaries are tested; all reads and writes are authorized; route prefixes are externally correct and documented.

## 7. Stage 4 — Resource-scoped source upload and processing lifecycle

**Type:** Lifecycle implementation  
**Lead:** [CHATGPT — DESIGN/IMPLEMENT/REVIEW]  
**Independent check:** [CHATGPT — INVESTIGATE/REVIEW], [LUNA — VALIDATE/TEST]  
**Gate:** [USER GATE] after Stage 3 acceptance

### Objective

Make source upload and processing a Learning Resource operation rather than an unowned/document-centric operation.

### Required behavior

- Upload source against an existing authorized resource.
- Validate filename, content type, size, file signature/content, storage path, and safe-storage behavior using existing platform controls.
- Attach exactly one canonical document to the LR in v1.
- A second independent source document requires a separate LR.
- Carry immutable server-created resource/document correlation into asynchronous processing; do not rely on request context after enqueue.
- Provide processing status and retry semantics mapped to actual pipeline state.
- Support idempotency keys or equivalent deduplication for client retries.
- Prevent concurrent replacement/attachment races and unsupported concurrent active processing.
- Make upload persistence plus enqueue recoverable if either side fails.
- Preserve the last successfully published revision while a replacement is pending, unless the user explicitly decides otherwise.
- Return no filesystem paths or internal storage tokens.

### Luna work items

- [CHATGPT — INVESTIGATE/REVIEW] Before implementation, challenge upload lifecycle state transitions, storage security, idempotency scope, concurrency control, enqueue failure recovery, replacement behavior, and background correlation.
- [LUNA — VALIDATE/TEST] Execute upload tests for size/type/signature/path rejection, duplicate idempotency key, conflicting payload with same key, duplicate request, concurrent upload/replacement, enqueue failure, retry, and unauthorized access.
- [CHATGPT — INVESTIGATE/REVIEW] Review that processing is resource-correlated, no owner/actor/provenance comes from the client, and existing document pipeline semantics remain intact.

### Acceptance criteria

Upload creates/attaches one valid document to an authorized resource, processing is retry-safe and recoverable, concurrent replacement cannot corrupt resource state, and no ResourceRevision is created merely because upload/enqueue returned successfully.

## 8. Stage 5 — Canonical snapshot publication and ResourceRevision integration

**Type:** Provenance integration  
**Lead:** [CHATGPT — DESIGN/IMPLEMENT/REVIEW]  
**Independent check:** [CHATGPT — INVESTIGATE/REVIEW], [LUNA — VALIDATE/TEST]  
**Gate:** [USER GATE] after Stage 4 acceptance

### Objective

Create an immutable ResourceRevision only when the exact canonical snapshot has been durably published.

### Required behavior

- Hook at the durable canonical snapshot publication boundary identified in Stage 0.
- Construct the revision from server-side exact identifiers: resource ID, canonical document ID, processing run ID, and snapshot ID.
- Validate that the document belongs to the resource and that run/snapshot/document provenance matches the Phase 1 relational invariants.
- Duplicate hook delivery for the same exact published snapshot must be idempotent.
- A later successfully published snapshot creates a new ResourceRevision.
- Failed/partial processing must not create a revision.
- If atomic same-transaction persistence is not possible, use an existing durable outbox/event/retry facility or introduce a narrowly scoped durable mechanism only after design approval.
- Provide reconciliation detection for published snapshots missing a matching revision; any repair must be idempotent and auditable.
- No Book service, Book readiness, Book revision, or Book pipeline dependency.

### Luna work items

- [CHATGPT — INVESTIGATE/REVIEW] Review the publication boundary, transaction/outbox choice, exact tuple validation, uniqueness/idempotency strategy, retry and reconciliation design before implementation.
- [LUNA — VALIDATE/TEST] Test wrong document/run/snapshot combinations, duplicate delivery, new snapshot delivery, failed publication, crash/partial failure between snapshot and revision, retry/reconciliation, and transaction rollback.
- [CHATGPT — INVESTIGATE/REVIEW] Verify every created ResourceRevision traces to one durable published snapshot and no Book dependency was introduced.

### Acceptance criteria

Every successful published LR source snapshot maps to exactly one ResourceRevision. No failed, unpublished, or mismatched snapshot produces a revision. Duplicate deliveries are harmless; missing publication records are detectable and recoverable.

## 9. Stage 6 — Legacy document route deprecation and client migration

**Type:** Compatibility and rollout  
**Lead:** [CHATGPT — DESIGN/IMPLEMENT/REVIEW]  
**Independent check:** [CHATGPT — INVESTIGATE/REVIEW], [LUNA — VALIDATE/TEST]  
**Gate:** [USER GATE] before any deprecation metadata/header rollout

### Objective

Move consumers from legacy document-centric routes to resource-scoped APIs without a flag-day migration or accidental removal of Book/document capabilities.

### Required behavior

- Use Stage 0 route and consumer inventory as baseline.
- Mark only applicable legacy LR upload/process/enrich/read routes as deprecated after equivalent resource-scoped capabilities exist.
- Add OpenAPI deprecation metadata and appropriate `Deprecation`, `Sunset`, and `Link` headers where supported by platform conventions.
- Emit structured route-usage telemetry without sensitive payloads.
- Migrate first-party clients/workflows and document replacement routes.
- Maintain legacy endpoints during an announced transition window.
- Legacy endpoints must not bypass the new principal/authorization boundary.
- A legacy document with no verified LR mapping must not be silently assigned to the caller.
- Preserve `POST /documents/book-shelf`, Book-only agent behavior, and unrelated canonical document/read/export/image capabilities.
- Do not remove routes or set a sunset date in this stage. Removal requires a separate user-approved release decision based on telemetry and consumer evidence.

### Luna work items

- [CHATGPT — INVESTIGATE/REVIEW] Verify exact route classification and consumer mapping; challenge any route proposed for deprecation that also serves Book or non-LR workflows.
- [LUNA — VALIDATE/TEST] Verify OpenAPI deprecation flags, headers, telemetry privacy, compatibility behavior, authorization parity, and continued availability of legacy routes.
- [CHATGPT — INVESTIGATE/REVIEW] Confirm no route was removed and no Book-shelf/Book-only capability was changed.

### Acceptance criteria

Applicable legacy routes are observably deprecated, clients have a documented replacement path, authorization is not weakened during transition, and all legacy routes remain available until separately approved sunset.

## 10. Stage 7 — Adversarial acceptance and release readiness

**Type:** Cross-stage qualification  
**Lead:** [CHATGPT — REVIEW]  
**Independent check:** [CHATGPT — INVESTIGATE/REVIEW], [LUNA — VALIDATE/TEST]  
**Gate:** [USER GATE] before release or sunset planning

### Luna work items

- [LUNA — VALIDATE/TEST] Execute the relevant full test suites across both repositories, including PostgreSQL integration tests and migration upgrade/downgrade checks for any approved migration.
- [LUNA — VALIDATE/TEST] Execute end-to-end authenticated workflows: create resource, upload, process, publish, create/read revision, associate with Course, deny unauthorized actors, and retry idempotently.
- [LUNA — VALIDATE/TEST] Execute host session revocation/expiry scenarios against mounted LP endpoints.
- [LUNA — VALIDATE/TEST] Execute Book regression workflows and verify no Book integration dependency.
- [CHATGPT — INVESTIGATE/REVIEW] Perform final source audit for signature-only auth paths, missing-owner allow paths, authorization bypasses, caller-supplied authority fields, route-prefix mistakes, provenance mismatch, duplicate revision creation, and legacy route regressions.
- [CHATGPT — INVESTIGATE/REVIEW] Produce a final evidence report tied to exact repository SHAs, test commands, environment, outputs, and unresolved risks.

### ChatGPT review items

- Independently compare implementation against the approved design and each stage's acceptance criteria.
- Challenge test coverage and fixtures, including whether negative tests prove the intended failure rather than failing for unrelated reasons.
- Verify the final commit diff and all cross-repository contracts.
- Classify findings by severity and identify what remains unverified.

### Acceptance criteria

Phase 2 is accepted only when:
- host session revocation/expiry is effective on LP endpoints;
- host identity and Course mapping are authoritative and tested;
- every LR and association operation has explicit authorization tests;
- upload, processing, publication, and revision provenance work end-to-end;
- each published LR snapshot has exactly one ResourceRevision;
- legacy route deprecation is documented and observable without premature removal;
- Book workflows remain unaffected;
- relevant PostgreSQL and regression suites pass;
- no critical/high authorization or provenance finding remains unresolved;
- evidence is tied to exact commits and actual test execution.

## 11. Stage 8 — Sunset decision (separate release decision)

**Type:** Optional future release action; not part of initial Phase 2 implementation  
**Lead:** [USER GATE]  
**Support:** [CHATGPT — INVESTIGATE/REVIEW], [CHATGPT — REVIEW]

- [CHATGPT — INVESTIGATE/REVIEW] Provide legacy route usage telemetry, consumer inventory, first-party migration evidence, compatibility risks, and proposed sunset options.
- [CHATGPT — REVIEW] Assess whether replacement parity, security, and operational readiness are demonstrated.
- [USER GATE] Select the deprecation window and approve a concrete sunset date or decide to retain compatibility routes.
- No route removal, data deletion, or forced migration is authorized by this plan.

## 12. Cross-repository change coordination

Stage 1 is expected to require coordinated changes in both `learning_platform` and `master-it-backend`. Later stages may require host Course mapping integration depending on Stage 0 findings.

- Do not assume a change in one repository is complete because the other repository compiles.
- Record the compatible host and LP commit SHAs for every integration milestone.
- Keep PR/commit sequencing explicit. If one repository must land before the other, document the safe intermediate behavior.
- No shared secret, token format, login provider, or host session model redesign is in scope.
- No commit or push should be made to either repository without the user's explicit authorization for that implementation increment.

## 13. Stage handoff and certification report contract

For each stage, Luna's validation report must include:

1. Stage number/name and certification purpose (pre-implementation or post-implementation).
2. Exact repository, branch, and commit SHA(s).
3. Files, symbols, routes, migrations, and tests inspected.
4. Design requirements checked, with requirement-to-evidence traceability.
5. Findings with severity, concrete evidence, impact, and recommended disposition.
6. Tests actually executed: exact commands, environment, count, pass/fail, and relevant output. Separate these from static inspection and tests reported by another agent.
7. Tests not executed and why.
8. Cross-repository compatibility status.
9. Outstanding assumptions, user decisions, and blockers.
10. One disposition: `CERTIFIED`, `CONDITIONALLY CERTIFIED`, or `NOT CERTIFIED`.

A stage is not certified by a generic statement that the code "looks good." Every critical acceptance criterion must be tied to evidence. Conditional certification must enumerate conditions and identify who owns each closure action.

## 14. Immediate next actions

1. **[CHATGPT — INVESTIGATE/REVIEW]** Perform Stage 0 read-only readiness certification against the latest `feat/learning_resource_design` HEAD and current `master-it-backend/main`.
2. **[CHATGPT — DOCUMENT]** Commit or otherwise provide the Stage 0 report at `docs/chatgpt/reviews/learning_resource_phase2_stage0_readiness.md` as part of the ChatGPT-led read-only certification; no application code changes are permitted.
3. **[CHATGPT — CHALLENGE]** Adversarially review the Stage 0 report against source and current commits; do not accept unsupported assumptions.
4. **[USER GATE]** Resolve/accept Stage 0 blockers and authorize Stage 1 implementation scope.
5. **[CHATGPT — IMPLEMENT]** Implement Stage 1 only after explicit authorization, coordinating both repositories as approved.
6. **[LUNA — VALIDATE/TEST]** Execute Stage 1 tests against the exact resulting commit(s) and report commands, environment, duration, and raw results; ChatGPT adjudicates validation and recommends closure.
7. **[CHATGPT — REVIEW]** Independently review Stage 1 before asking the user to authorize Stage 2.

**Historical execution note (superseded):** The earlier Stage 1A implementation-in-progress status and pending validation statement are retained here only as history. The current Phase A implementation and validation disposition is recorded in `docs/chatgpt/validation/learning_platform_phaseA_implementation_status_20261204.md`; current Phase B readiness is recorded in `docs/chatgpt/reviews/learning_resource_phase2_stage0_readiness.md`.


---

## Owner authorization and execution correction — Phase A organization authorization (2026-12-04)

**Normative status:** This section supersedes conflicting implementation gates and individual-owner assumptions elsewhere in this roadmap. The earlier Stage 0/Stage 1 records remain historical evidence. The repository owner has explicitly authorized Phase A implementation on `feat/learning_resource_design`.

**Canonical design:** `docs/chatgpt/designs/learning_platform_organization_authorization_design.md`  
**Adversarial review:** `docs/chatgpt/reviews/learning_platform_phaseA_organization_authorization_design_review_20261204.md`  
**Documentation design commit:** `115e2d05824779765c3ee4a5374d91e1f334a1af`

### Delivery sequence

The owner requires documentation first, then bounded source/test increments, then review. Do not bundle documentation, all source changes, and all tests into one commit.

1. **Documentation baseline — committed.** Canonical Phase A design and adversarial review were added in the documentation-only commit above. The remaining plan and ledgers are updated in a separate documentation commit.
2. **A1 — Principal and identity persistence.** Add canonical LP principal and issuer+subject external identity mapping. Test issuer collision, uniqueness, and explicit identity-linking rules. No email merge.
3. **A2 — Organization and membership.** Add organization and organization membership persistence/services, lifecycle checks, and trusted bootstrap contract. Test multi-org membership, suspension/removal, and no self-promotion.
4. **A3 — Groups, roles, permissions, assignments.** Add LP-defined catalogs, group membership, direct/group role assignments, additive permission resolution, seed defaults idempotently, and enforce same-org assignment constraints. Test duplicates, cross-org assignment rejection, and revocation.
5. **A4 — Authorization service and request context.** Resolve current persisted authorization on every protected request; fail closed on store failure; do not trust session JSON roles/permissions. Test current-state revocation and outage.
6. **A5 — Course and Learning Resource organization scope.** Complete the `CourseRow.owner_id` and ownership-field consumer audit first. Add organization-scoped repository/service behavior and permission enforcement. Test cross-org list/detail/update isolation and collaborative access by authorized non-creators.
7. **A6 — Course–Resource association integrity.** Enforce the permission matrix and same-organization rule in service and database. Test add/update/remove, cross-org FK rejection, and transaction rollback.
8. **A7 — Legacy document fail-closed corrections.** Harden only the existing protected route paths that currently fail open. Preserve valid Book-specific behavior. Do not add Resource-parented upload or processing.
9. **A8 — Migration-chain and integrated acceptance.** Add the next migration after lp018; preserve/quarantine unscoped legacy rows; correct stale migration-head validation; run PostgreSQL upgrade/downgrade/re-upgrade and focused regression suites.

### Commit and review discipline

- Keep each commit cohesive and small. Source changes and their directly relevant tests may be committed together; do not defer all tests to one final commit.
- Documentation commits remain separate from source/test commits.
- After each commit, inspect the exact diff and run the smallest relevant test selection when an executable environment is available. Record exact commit SHA, commands, outcomes, and limitations.
- Do not move to the next increment while the current increment has unresolved design defects or failing acceptance tests.
- If remote GitHub writes are used, update the branch with an expected-head check. Never force-update or overwrite concurrent branch work.
- No merge, deployment, Phase B work, or host repository changes are authorized.

### Phase B boundary

Resource-parented upload/source persistence, CanonicalDocument child linkage, initial processing/reprocessing orchestration, processing-run provenance, ResourceRevision publication, and publication recovery remain Phase B. The permission catalog may include `document.upload`, `document.process`, `document.reprocess`, and `learning_resource.publish`, but Phase A does not implement those lifecycle operations.

### Current execution state

- Documentation design/review commit: `115e2d05824779765c3ee4a5374d91e1f334a1af`.
- Documentation plan/ledger reconciliation: this increment records the Phase A execution sequence and validation boundaries; commit SHA recorded after write.
- Source implementation: started as bounded A1–A6 work on `feat/learning_resource_design`; no claim of Phase A completion.
- A7 legacy document fail-closed corrections and A8 integrated migration/acceptance remain open.
- Tests executed by ChatGPT for Phase A: none; remote GitHub authoring does not provide a runnable project environment.



---

## Phase A implementation status — A1–A3 persistence (2026-12-04)

**Current branch:** `feat/learning_resource_design`  
**Reviewed source HEAD:** `76e65573f020870f8fa435eba91f8aa4b65ce36d`  
**Review:** `docs/chatgpt/reviews/learning_platform_phaseA_a1_a3_persistence_review_20261204.md`

- **A1 — Principal/external identity persistence:** implemented in `lp019`; issuer+subject uniqueness and explicit mapping repository are present.
- **A2 — Organization/membership persistence:** implemented in `lp020`; active/suspended/removed lifecycle and multi-organization membership are present.
- **A3 — Permission catalog, groups, and role assignments:** migrations `lp021`–`lp024) and persistence repositories are present. Instructor permission mapping is owner-approved. A3 remains open pending revocation audit remediation, organization status actor persistence, transactional last-administrator protection design, and confirmation of the Administrator permission mapping.
- **A4 — Request-level authorization:** not yet implemented. Do not claim the authenticated request is currently authorized by these persistence records.
- **A5–A8:** not yet implemented. Course/Resource scope, association integrity, legacy document fail-closed corrections, and integrated PostgreSQL acceptance remain open.

### Source commit sequence

- A1 principal/identity: `cdd1c071da68ac88847d9a38bd8810576e2ba54c`, followed by migration/rehearsal and style corrections.
- A2 organization/membership: `893f64297a01d568b261b235dc746557b40f33bd`, followed by lifecycle and rehearsal corrections.
- A3 permission catalog: `1e88c103d32b0a738fd7817eb4a7707b79fcb2ec`.
- A3 groups and group membership: `4bbb68de7df44a21fdf2387bc75aa5ca4b29aeaf), with default-group provisioning corrections.
- A3 group/direct role assignments: `46a1869d5ca34dca76fea07777c6c85559a2ca77), with subsequent repository/test corrections.
- A3 actor provenance and SQLite migration compatibility: `80fde3fa54ff1b8306d7e0ff7ec4efd7d57e2903`, `bb3438477f3c765ba1e9f476d9ccd550a6bea5d0`, and current follow-up commits.

**Validation status:** No tests or migrations were executed by ChatGPT. Source and migration files were inspected through GitHub. GitHub Actions had no run evidence for this branch when checked. Do not report A1–A3 as runtime-verified or Phase A as certified.

**Next bounded increment:** remediate A3-R1/A3-R2, settle A3-R4, and design/implement the transactional last-administrator invariant before moving to A4 request integration.


## A3 persistence review delta — revocation and actor provenance (2026-12-04)

Static follow-up review against source HEAD `d4a12810d7c07b637c764dc074b3a502c62d0c9d` found the following corrections committed:

- **A3-R1 resolved in source:** role assignment revocation is now a persisted `active` → `revoked` transition with revoking principal and timestamp; reactivation reuses the row, and effective-permission queries filter to active assignments. Migration `lp025`.
- **A3-R2 resolved in source:** organization status transitions persist `updated_by_principal_id`. Migration `lp026`.

These are static-review dispositions only. The new migration and tests have not been executed.

Still open:
- **A3-R3:** transactional last-administrator protection and trusted first-administrator bootstrap. The proposed invariant and transaction boundary are now specified in Section 12 of the canonical design; owner approval is required before implementation.
- **A3-R4:** confirm whether Organization Administrator should receive all 15 catalog permissions. Instructor's 12-permission mapping is approved.
- **A3-R5:** execute tests and PostgreSQL migration rehearsal.

Do not begin A4 request-level authorization or expose administrative APIs until A3-R3 is implemented and the permission-matrix decision is settled.


## Engineering delivery playbook adoption — normative role correction (2026-12-04)

The role labels and workflow in this plan are superseded by `docs/chatgpt/implementation/engineering_delivery_playbook.md` and this explicit contract:

- **ChatGPT is the implementation lead.** ChatGPT performs source investigation, detailed design, adversarial review, implementation, test design, failure remediation, independent code review, evidence adjudication, and certification recommendation.
- **Luna is validation-only.** Luna executes the explicitly assigned tests, lint, migration, and runtime validation commands against an exact commit and reports command, environment, duration, and raw result. Luna does not implement or make architecture/scope decisions.
- **The user retains approval authority** for substantial architecture, scope, and implementation authorization.
- B0 is a ChatGPT-led, read-only certification. No Phase B implementation is authorized by B0 completion or by adoption of the playbook.
- Each work item records a pre-work estimate, start/end timestamps, active effort, elapsed time, blocked/waiting time, validation duration, rework, and measurement confidence. The phase status report is the durable time ledger.

Any remaining historical references to Luna certification or implementation describe the earlier handoff model and are not operative.


## B0 current-head disposition and Phase B gate (2026-12-04)

The current-head Stage 0 delta is recorded in `docs/chatgpt/reviews/learning_resource_phase2_stage0_readiness.md`. It supersedes the earlier Stage 0 assumptions where current source evidence differs.

- **Historical B0 result superseded:** B0 is now **COMPLETE for progression to B1**. LR2-B0-08 is resolved; LR2-B0-07 is deferred, low priority, and out of scope for this phase. Host authentication, host Course identity mapping/provisioning, host persistence, and external consumer integration are out of scope and must not block Phase B.
- The Phase B lifecycle pilot sequence is defined in `docs/chatgpt/implementation/engineering_delivery_playbook.md` (B0–B6). Do not confuse that lifecycle sequence with the older numbered Stage 1 authentication/authorization plan above.
- B1 lifecycle contract design is in progress. The draft is recorded in docs/chatgpt/designs/learning_resource_phase2_lifecycle_contract_design.md; three owner decisions remain open. B1 does not authorize implementation. Any LP lifecycle code change requires an approved bounded design and explicit user authorization. Host application integration is outside this plan.
- ChatGPT leads B0 source investigation and certification. Luna's role is limited to executing specifically assigned validation commands; no Luna certification or implementation handoff is operative.
- Task-level estimates and timestamps must be captured prospectively under the engineering delivery playbook. The B0 report records the first run's aggregate elapsed time and explicitly discloses that subtask timing was not measured.



## Repository scope correction — 2026-12-04

The Phase B workstream is restricted to the `learning_platform` repository. This explicit boundary supersedes any earlier B0 report language that inspected or treated the host application as a prerequisite.

- Do not inspect or modify the host application or other repositories as part of Phase B.
- Do not include host authentication, host Course mapping/provisioning, host database state, or host consumer integration in Phase B findings, dependencies, blockers, or acceptance criteria.
- Assess only LP-owned source, contracts, persistence, migrations, document pipeline, publication lifecycle, tests, and LP development data/fixtures.
- Provider-neutral LP interfaces may be designed and tested independently; their correctness must not be conditioned on a specific host integration.
- Any external integration work requires a separate scope and explicit user authorization.


 
## B0 closeout and B1 authorization to proceed — 2026-12-04

The B0 closeout is recorded in docs/chatgpt/reviews/learning_resource_phase2_stage0_readiness.md and supersedes the earlier B0 status above.

- **B0: COMPLETE for progression to B1.** The current branch certification is accepted as the validation baseline; no additional Luna recertification is required for this transition.
- **LR2-B0-08: RESOLVED.** The available PostgreSQL development database is an empty scratch database for testing only. Repository tests predominantly use isolated SQLite in-memory fixtures; PostgreSQL qualification is guarded to the dedicated book_redesign_agent_test database. No pre-existing LP development data requires classification or preservation.
- **LR2-B0-07: DEFERRED / LOW PRIORITY / OUT OF SCOPE FOR THIS PHASE.** Do not introduce an outbox, event bus, reconciliation worker, or comparable new reliability subsystem. Keep the issue as deferred technical debt, not a readiness blocker or acceptance criterion.
- **Next activity: B1 — Lifecycle Contract.** ChatGPT is authorized to proceed with LP-only source understanding, lifecycle/identity contract design, and adversarial challenge. B1 is a design stage; it does not authorize implementation, schema changes, or migrations. A bounded implementation slice still requires explicit user approval after design and challenge.

For B1, retain the LP-only repository boundary. Define the relationships among Learning Resource, CanonicalDocument, ProcessingRun, canonical source snapshot, and ResourceRevision using existing LP-owned contracts. Treat ResourceRevision publication reliability enhancements (outbox/reconciliation/new retry infrastructure) as explicitly excluded. Do not conflate this B1 lifecycle-contract work with the older numbered authentication/authorization stages in this historical plan; the B0–B6 pilot sequence in the engineering delivery playbook is the operative Phase B sequence.

### B0 closeout timing

| Task | Estimate | Start (UTC) | End (UTC) | Active effort | Elapsed | Waiting | Rework | Result |
|---|---:|---|---|---:|---:|---:|---:|---|
| B0-CLOSE-01 — Resolve database/fixture and publication-boundary dispositions; update B0 artifacts | 10 min | 2026-12-04T14:24:27Z | 2026-12-04T14:26:08.508Z | Not separately measured | 1.69 min | 0 min observed | 0 min observed | Complete |


## B1 lifecycle contract — design draft (2026-12-04)

B1 source understanding, design, and adversarial challenge produced:
docs/chatgpt/designs/learning_resource_phase2_lifecycle_contract_design.md

**Status:** Draft prepared; owner decisions pending. This is not an implementation authorization.

Key baseline findings:
- Existing Resource, CanonicalDocument, ProcessingRun, CanonicalSourceSnapshot, and ResourceRevision persistence identities are present.
- Resource upload/process/reprocess/publication application workflows are absent.
- Current DocumentPersister queues BookProcess for completed outputs, and BookProcess publication requires Book readiness. Resource publication must be independent of Book.
- ProcessingRunRepository supports publication without a Book selection and has no-Book tests; proposed Resource publication reuses this existing path.
- ResourceRevision creation can use the existing exact-tuple repository writer in the same caller-owned transaction. No outbox or new reconciliation/retry subsystem is in scope.
- New lifecycle authorization must use organization scope and Phase A permissions, never owner_sub.

Three owner decisions are recorded in the B1 design: ResourceRevision principal provenance, queued-work behavior after permission revocation, and exact permission composition/automatic publication semantics. Resolve these and approve the design before any B2/B3 implementation. No source, schema, or migration changes are authorized by B1 design work.

B1 task timing: estimate 25 min active; start 2026-12-04T14:26:08Z; end 2026-12-04T14:34:07Z; elapsed 7.98 min; active effort and waiting not separately measured.


---

## Phase B lifecycle pilot — B1 decisions resolved and B2 authorized (2026-12-04)

The B1 lifecycle contract is owner-approved for implementation. The owner authorized B2 implementation at 2026-12-04T14:53:35Z, subject to the design invariants and implementation boundary in docs/chatgpt/designs/learning_resource_phase2_lifecycle_contract_design.md.

### B1 recorded decisions

- Add ResourceRevision.created_by_principal_id as an additive FK to lp_principal.id; retain created_by_sub; do not cascade-delete revision provenance.
- Authorize at durable enqueue acceptance. Accepted queued work continues after later permission revocation; actor identity is provenance, not worker-time authority.
- Use Option A: successful Resource processing automatically invokes an internal publication coordinator.
- Permission composition: upload = document.upload + learning_resource.update; initial processing = document.process + learning_resource.publish; reprocessing = document.reprocess + learning_resource.publish.
- Preserve a reusable internal publication coordinator for possible future Option B, but do not build approval workflow or unpublished candidate APIs now.

### B2 — Resource-owned upload, processing, and automatic publication

**Status:** Authorized; implementation in progress.
**Scope:** learning_platform only.

**Required implementation areas (exact paths may be adjusted only when source evidence requires it):**
- src/learning_platform/infrastructure/persistence/models/learning_resource.py
- src/learning_platform/infrastructure/persistence/repositories/learning_resource.py
- src/learning_platform/services/learning_resource_service.py
- src/learning_platform/api/routes/learning_resources.py
- src/learning_platform/infrastructure/persistence/models/document_process.py
- src/learning_platform/infrastructure/persistence/repositories/document_process.py
- src/learning_platform/infrastructure/persistence/repositories/processing_run.py
- src/learning_platform/services/document_persister.py
- src/learning_platform/pipeline/document/runner.py
- src/learning_platform/poller.py
- New LP-owned Resource processing/publication service(s) only where needed to preserve clear application-service boundaries.
- New additive Alembic migration after the actual current LP migration head.
- Focused tests under tests/unit and tests/server.

**Required behavior and invariants:**
1. Source attachment is organization-scoped; the Resource row is locked; one document can attach once; cross-organization, conflicting, or owner_sub-only attachment is rejected.
2. The Resource/document link and canonical identity are established atomically in the database. File cleanup after DB failure is best-effort and cannot report success.
3. Resource queue/run provenance is generated by LP: Resource ID, organization ID, initiating principal ID, operation type, and request/queue correlation. No authority/provenance values are accepted from the client.
4. The queue operation is explicitly typed as Resource-owned. Do not infer it from legacy owner_sub or incidental lookup.
5. Accepted queued work continues after authorization revocation; worker execution does not re-check initiating principal permissions.
6. Resource processing persists canonical outputs/snapshot but does not create BookProcess rows, invoke Book readiness, or propagate Book shelf links.
7. Resource restart recovery reconciles Resource run/publication/revision state; missing BookProcess is not an error for Resource-owned work.
8. Automatic publication uses the existing run CAS and exact snapshot selection. Run publication and ResourceRevision insertion are one transaction.
9. ResourceRevision actor principal is persisted from trusted provenance. Existing created_by_sub remains populated for compatibility.
10. Book and StudyPlan marker updates from publish_run are verified to be safe/no-op where no corresponding Book/plan exists. No Book readiness dependency is permitted.
11. Existing non-Resource Book processing behavior is unchanged.
12. No outbox, event bus, new retry/reconciliation subsystem, host dependency, Book redesign, or separate approval workflow.

**Required tests:**
- Permission allow/deny composition for upload, initial processing, and reprocessing; deny must leave no accepted queue/run or attachment mutation.
- Cross-organization Resource/document mismatch and immutable attachment.
- Server-derived provenance; reject client attempts to supply actor, organization, Resource, or operation provenance.
- Queued operation still executes after initiating membership/permission revocation.
- Resource completion creates exactly one ResourceRevision for the exact selected snapshot.
- Failed/incomplete processing creates no revision and preserves previous current revision.
- CAS loser creates no revision and is marked superseded.
- Revision insert failure rolls back current pointer and run publication.
- Duplicate delivery is idempotent.
- Resource path creates no BookProcess and does not call Book readiness/shelf propagation.
- Restart recovery for Resource work at each durable boundary, including after output persistence and before publication commit.
- Existing Book-path regression tests.
- PostgreSQL concurrency coverage for same-document publication and same-Resource revision numbering where feasible.

**Acceptance criteria:**
- The complete Resource lifecycle works without Book creation/readiness.
- Resource authorization uses only organization ownership and current persisted permissions at acceptance.
- Run publication and ResourceRevision are atomic and exact.
- Restart recovery cannot misclassify Resource jobs as Book failures.
- Existing Book path regression suite remains green.
- Migration upgrade/downgrade is validated against the LP scratch PostgreSQL database.
- Exact commit, commands, environment, results, and unverified gaps are recorded. Luna is validation-only and must be explicitly assigned; no tests may be reported as run unless actually executed.

**Out of scope:** host application/repositories, outbox/reconciliation infrastructure, Book redesign, production migration/deployment, merge, and changes outside learning_platform.

### B2 task timing

- Start: 2026-12-04T14:53:35Z.
- Planned estimate: 90 minutes active engineering effort (initial estimate; revise if source investigation changes scope).
- Actual active effort and elapsed wall-clock time must be recorded at closeout; do not infer active effort from elapsed time.


### B2 design refinement — actual pagewise execution seam (2026-12-04)

The active FilePoller does not call DocumentPersister. It invokes pipeline.document.runner.run_pipeline, which calls pipeline.document.structure.attach_book. That function currently combines canonical snapshot/artifact persistence with Book revision assembly and Book readiness publication. The implementation must therefore:

1. Extract the shared canonical persistence portion of attach_book into a Book-neutral internal function.
2. Keep attach_book as a behavior-preserving Book wrapper over that shared function.
3. Add a Resource wrapper over the same canonical persistence function that skips BookRevision assembly, Book readiness assessment, agent enqueue, and Book publication.
4. In the Resource wrapper, invoke the Resource publication coordinator in the same transaction as snapshot/artifact persistence.
5. Route only explicitly Resource-typed ProcessingRuns to the Resource wrapper. Preserve all non-Resource calls through attach_book.
6. Make FilePoller startup recovery recognize a Resource run already published with its exact ResourceRevision, completing the queue row without trying to restart the published run. Keep Book recovery unchanged.

DocumentPersister remains outside the direct FilePoller execution path and should not be modified merely to make the pagewise Resource path work. It may only be changed if an identified Resource caller actually uses it.


### B2 publication marker clarification (2026-12-04)

Resource publication uses the existing document-scoped current-run CAS and retains the default Book/StudyPlan compatibility-marker synchronization:
- No Book row: Book marker synchronization is a no-op.
- Existing Book with no Book selection in the new Resource run: clear the prior Book revision is_current marker because it no longer represents the canonical current run.
- This does not assemble a Book, create a BookRevision, run Book readiness, enqueue agents, or require BookProcess.
- The selected Resource run's StudyPlan marker is updated normally.
- Do not suppress Book marker synchronization or introduce a separate Resource pointer in B2. The existing test test_publication_without_book_revision_demotes_prior_book_marker is the regression contract.


### B2 implementation progress — 2026-12-04

**Implemented on `feat/learning_resource_design` (not yet locally executed or independently validated):**

- `lp030_resource_revision_actor_principal.py`: additive nullable FK from ResourceRevision to canonical `lp_principal.id`, with RESTRICT deletion.
- `learning_resource.py` model/repository: actor principal provenance, organization-scoped immutable document attachment, and exact revision lookup by run.
- `learning_resource_service.py`: upload preflight and immutable source attachment under the approved permissions.
- `learning_resource_processing_service.py`: initial/reprocess enqueue use cases with the approved permission composition; enqueue locks the canonical document before checking revision history and active work.
- `api/routes/learning_resources.py`: Resource source upload, initial process, and reprocess endpoints. Upload size is configurable through `MAX_UPLOAD_SIZE_BYTES` (default 100 MiB).
- `document_process.py`: durable Resource run provenance includes the server-generated DocumentProcessRow ID for queue/run correlation.
- `resource_snapshot_publication.py`: automatic publication coordinator validates the exact snapshot, full canonical artifact inventory, selected StudyPlan, Resource/document/organization binding, and actor provenance; it performs CAS publication and ResourceRevision insertion in the caller-owned transaction.
- `pipeline/document/structure.py` and `pipeline/document/runner.py`: shared canonical pagewise persistence is separated from Book assembly; explicit Resource runs use the Resource wrapper and bypass Book assembly/readiness/agent enqueue.
- `poller.py`: Resource-specific terminal-state handling and restart/pending-row recovery avoid transitioning published runs back to running or requiring BookProcess evidence.
- Regression and negative-path tests added/extended for actor FK provenance, authorization-at-enqueue and later revocation, automatic publication/idempotency, CAS losers, rollback atomicity, and PostgreSQL concurrent revision creation.

**Important publication invariant:** Resource publication retains the existing document-level Book/StudyPlan marker synchronization. If a Book exists but the Resource run selects no Book revision, the legacy Book current marker is cleared because the canonical document pointer has changed. This is not Book readiness and does not create a Book revision.

**Validation state:** No tests, lint, migrations, or runtime workflows have been executed in this session. The GitHub branch head has no associated push workflow runs or commit status checks. The PostgreSQL migration rehearsal and concurrency test remain unexecuted. These are verification tasks, not evidence of failure or success.

**Remaining B2 verification:**
1. Run Ruff and the focused Resource unit tests.
2. Run the existing Book/pagewise regression suite.
3. Run the PostgreSQL CAS and ResourceRevision concurrency tests against the empty LP scratch database.
4. Upgrade/downgrade/re-upgrade migrations through lp030 on the scratch database.
5. Review exact test output and source diff; record any defects before declaring B2 complete.

No merge, deployment, production migration, or host-repository work has occurred or is authorized.


### B2 timing checkpoint — 2026-12-04T15:25:44Z

- Start: 2026-12-04T14:53:35Z.
- Planned estimate: 90 minutes active engineering effort.
- Elapsed wall-clock time: 32 minutes 9 seconds.
- Active effort: not separately measured.
- Waiting time: not separately measured.
- Rework effort: not separately measured.
- Status: implementation changes are present on the branch; final source review and runtime verification remain outstanding.



### B2-R1 — independent validation remediation (2026-12-04)

**Status:** COMPLETE / QUALIFIED at exact HEAD `38b7a37f1fcb1a53b70d3b8b2ea035701af68615`; Luna's final focused validation passed. Detailed evidence: `docs/chatgpt/validation/learning_resource_phase2_b2_r1_remediation.md`.

**Remediation baseline:** `b795e3c602e592c4f25ea5b326b3ba434ab60b7a`.

**Changes made:**
1. `tests/unit/test_resource_processing_acceptance.py`: flush RoleRow and PermissionRow before RolePermissionRow insertion; remove the unsupported `filename` argument from `attach_uploaded_source`. The existing scenario still exercises source attachment, initial enqueue, durable acceptance, later role revocation, denial of subsequent initial/reprocess enqueue, and persisted run provenance.
2. `tests/unit/test_learning_resource_negative_paths.py`: assert the organization-scoped generic not-found contract and verify the Resource remains unattached after the foreign-organization attempt.
3. `tests/unit/test_resource_snapshot_publication.py`: correct import ordering for Ruff.
4. `tests/server/test_processing_run_concurrency.py`: remove unsafe metadata-wide teardown. The fixture now disposes its engine; the external qualification runner owns creation and unconditional disposal of the dedicated disposable database.
5. `src/learning_platform/api/routes/learning_resources.py`: after an IntegrityError, clean uploaded bytes only after rollback succeeds. Other SQLAlchemy failures after commit attempt continue to preserve bytes because the commit outcome may be ambiguous.
6. Added `tests/unit/test_learning_resource_upload_cleanup.py`: inject a deterministic IntegrityError, an ambiguous OperationalError during commit, and a rollback failure; assert cleanup only after confirmed rollback and preservation otherwise.

**Required validation (not yet executed by ChatGPT):**
- Ruff across all B2 changed production and test files.
- Exact focused Resource unit test set, including the acceptance and upload-cleanup tests.
- Book/document regression suite.
- PostgreSQL concurrency test bodies with zero teardown errors; create the database before pytest and drop it externally in a finally/cleanup step even if pytest exits nonzero.
- lp030 migration upgrade, schema inspection, downgrade, and re-upgrade on a disposable database.
- Luna independent validation of the exact remediation HEAD.

**Qualification status:** QUALIFIED at `38b7a37f1fcb1a53b70d3b8b2ea035701af68615`. The focused Resource suite (64 passed), production Ruff, changed-file Ruff, Book/document regressions (66 passed, 13 deselected), and PostgreSQL concurrency (2 passed) passed per Luna's exact-checkout report. ChatGPT verified the commit ancestry and exact one-line diff; ChatGPT did not execute the tests. See the B2-R1 validation record for commands, environment, and residual E2E/migration evidence limitations. No merge, deployment, production migration, host integration, outbox, cleanup worker, or new retry/reconciliation infrastructure is authorized.


**B2-R1 timing checkpoint — 2026-12-04T16:56:05Z**
- Authorization/start: 2026-12-04T16:49:42Z.
- Planned estimate: 45–75 minutes active engineering plus 20–35 minutes validation.
- Elapsed wall-clock time: 6 minutes 23 seconds.
- Active effort: not separately measured.
- Waiting/rework: not separately measured.
- Status: QUALIFIED at `38b7a37f1fcb1a53b70d3b8b2ea035701af68615`; focused validation gates passed per Luna. Active effort was not separately measured.


### B2-R1 closeout — 2026-12-04T17:13:43Z

**Disposition:** B2-R1 COMPLETE / QUALIFIED at exact branch HEAD `38b7a37f1fcb1a53b70d3b8b2ea035701af68615`.

**Final validation reported by Luna at 2026-12-04T17:12:16Z:**
- Exact checkout and clean working tree verified.
- Focused Learning Resource suite: 64 passed, 0 failed, 0 skipped; 1 existing FastMCP fallback warning.
- Production Ruff: all checks passed.
- B2-R1 changed-file Ruff: all checks passed.
- Book/document regression suite: 66 passed, 13 deselected, 0 failed; 1 existing FastMCP fallback warning.
- PostgreSQL 16.15 concurrency qualification: 2 passed, 0 failures/errors/warnings; dedicated database was dropped and absence verified.
- No repository modifications, commit, or push during validation.

**Independent review:** ChatGPT verified that the remediation commit is exactly one commit after `b36c008caf747f66974df6daf308f8c9bddf59ca`, changes only `tests/unit/test_learning_resource_negative_paths.py`, and changes only the immutable-attachment assertion message pattern. ChatGPT did not independently execute tests or Ruff.

**Residual evidence limits:** The full live upload-to-PDF-processing-to-publication-to-revocation-to-reprocess workflow was not executed. A real processing failure preserving the previous published revision was not exercised end-to-end. The `lp030` migration rehearsal was previously reported at the original B2 validation head, not rerun at this final B2-R1 head; populated pre-existing ResourceRevision preservation was not demonstrated. See the validation record for details.

**B3 sequencing reconciliation:** The earlier B1=source upload/B2=processing/B3=publication numbering was not the operative Phase B pilot sequence. `docs/chatgpt/implementation/engineering_delivery_playbook.md` §7.2 is authoritative: B1 lifecycle contract, B2 persistence boundary, B3 upload and attachment, B4 processing orchestration, B5 snapshot publication, B6 adversarial acceptance. The separate historical staged plan's Stage 4/Stage 5 labels are not the B0–B6 pilot numbering. B2 implementation already contains partial B3/B4/B5 behavior; B3 must close the upload/attachment gaps without duplicating existing functionality. Draft design: `docs/chatgpt/designs/learning_resource_phaseB_b3_upload_attachment_design.md`. Implementation remains gated on owner approval.

### B3 — Resource source upload and attachment (design checkpoint, 2026-12-04T17:17Z)

**Sequence:** B3 — Upload and attachment, per `engineering_delivery_playbook.md` §7.2. This corrects the prior closeout note that conflated B3 with B5 snapshot publication.

**Baseline inspected:** `d8f7e9647456e9662e4301c3262eea3288f061a9` on `feat/learning_resource_design`.

**Current-state conclusion:** B2 branch already contains a Resource source-upload endpoint and service. It checks current `document.upload` + `learning_resource.update` permissions, validates non-empty/maximum size and sanitized filename, writes an upload directory/compatibility owner marker, registers a canonical document identity, and attaches one immutable document to the Resource. B2-R1 also corrected cleanup behavior for deterministic and ambiguous database failures.

**B3 gaps identified:** no idempotency key or durable upload receipt; retries after a lost successful response return conflict rather than the original result; no Resource-specific API test suite; no PDF media/signature/extension validation; upload byte limit is not independently enforced during copy; preserving bytes on ambiguous commit does not itself provide retry correlation/recovery.

**Design artifact:** `docs/chatgpt/designs/learning_resource_phaseB_b3_upload_attachment_design.md`.

**Proposed boundary:** harden the existing Resource upload path, not a greenfield rewrite. Add a one-to-one durable upload receipt and deterministic same-key replay; validate bounded PDF input; test authorization, validation, duplicate/concurrent requests, storage failures, transaction recovery, and absence of processing/publication side effects.

**Owner approval:** Received 2026-12-04T12:26-05:00 for PDF-only uploads, one-to-one durable receipt, Resource-scoped idempotency with current authorization on every replay, and no B3 cleanup worker (documented orphan-storage residual accepted).

**Implementation baseline:** Source state inspected at `d8f7e9647456e9662e4301c3262eea3288f061a9`. B3 implementation and subsequent adversarial refinements are committed at exact HEAD `8fef14a3eb2e68782447b8d3a94e60273dfb64aa` on `feat/learning_resource_design`.

**Implemented boundary:** `lp031` receipt migration (parent `lp030`); receipt ORM/export; Resource-lock and receipt repository methods; preflight + locked re-authorization + receipt-backed service orchestration; PDF-only upload validation, streamed size enforcement and SHA-256, deterministic Resource/key upload ID, private staging and atomic promotion, exact replay and mismatch conflicts, commit ambiguity preservation; no processing enqueue or ResourceRevision creation.

**Tests added/updated:** `tests/api/test_learning_resource_source_upload_api.py` (authorization, replay, collaborator replay, conflict, PDF validation, cross-org isolation, no B4/B5 side effects, ambiguous commit recovery); `tests/unit/test_resource_upload_storage.py`; `tests/unit/test_learning_resource_upload_cleanup.py`; `tests/server/test_learning_resource_source_upload_concurrency.py`.

**Adversarial refinements:** The preflight transaction is released before staging so a database connection is not held during file copying. The final transaction acquires the Resource row lock, then rechecks current authorization, then reads the receipt. Receipt lookup precedes the already-attached check; lock precedes canonical document creation. This is required so an exact replay is not rejected by preflight and competing requests cannot create competing canonical documents. The final permission check happens after any wait for the Resource lock.

**Residual risk accepted:** With no B3 cleanup worker, process interruption can leave private staging directories or uncommitted deterministic final directories. Same-key retry can reuse the final location only after the locked receipt lookup confirms no committed receipt. No bytes are deleted when a committed reference may exist. On POSIX, marker/file contents and directory entries are fsynced before DB commit; Windows directory-entry durability remains platform-limited. The byte limit is enforced while copying from Starlette's UploadFile spool; this does not limit request bytes before multipart parsing/spooling, which remains an operational ingress/temp-disk control.

**Status:** IMPLEMENTATION COMMITTED at `8fef14a3eb2e68782447b8d3a94e60273dfb64aa` / VALIDATION PENDING. ChatGPT has not executed Ruff, pytest, migrations, or PostgreSQL concurrency tests. Luna must validate the exact implementation commit and report commands, environment, and results. No merge, deployment, or production migration is authorized.

## B3 remediation closeout and B4 transition (2026-12-04)

### B3 staging-cleanup remediation closeout

- Final implementation/remediation commit: `b61e4807e91bb67fed8dde4cf65bbe6a43d74fa9`, parent `20945f1c4827f106dbfa2a11b63fec87048d3031`; pushed to `feat/learning_resource_design`.
- Documentation status correction: the B3 validation run itself made no commit or push; the subsequent remediation commit and push are recorded separately in `docs/chatgpt/validation/learning_resource_phaseB_b3_upload_attachment.md`.
- The production correction delegates staging exception cleanup to the existing best-effort cleanup helper and preserves the original staging/write exception. The combined failure regression covers simultaneous destination-write and cleanup failure.
- Luna-reported validation at the pre-commit source state: Ruff passed; storage/cleanup 32 passed; B3 API/storage/cleanup 46 passed; complete focused Resource suite 108 passed with one existing FastMCP warning. ChatGPT reviewed the exact diff but did not execute Ruff or pytest.
- **Disposition:** the specific staging-cleanup finding is CLOSED. B3 overall remains **NOT QUALIFIED**. Race-level symlink substitution/TOCTOU and Windows path/filesystem/cleanup/directory-fsync behavior remain OPEN/UNVERIFIED. See the B3 validation record for exact evidence and limitations.

### B4 — Processing orchestration: next-stage gate

Per `docs/chatgpt/implementation/engineering_delivery_playbook.md` §7.2, B4 is **Processing orchestration**. Its intended outcome is one bounded enqueue/status/retry contract with immutable provenance. Exit evidence includes failure injection, idempotency, duplicate/concurrent request behavior, and run-correlation tests.

B2 already implemented substantial parts of this behavior: Resource initial/reprocess enqueue endpoints and service, durable Resource/org/principal/operation/DocumentProcess provenance, Resource-specific worker execution, publication integration, and Resource-aware poller recovery. B4 must be a source-evidence-driven gap assessment and bounded completion of the approved contract, not a rewrite or duplicate implementation.

**Current authorization:** B4 Understand/Design/Challenge only. Inspect exact current source and tests, reconcile them with the approved B1 lifecycle contract and B2 implementation decisions, identify missing behavior and evidence, and produce an adversarial B4 design with exact files, invariants, failure cases, and acceptance criteria. No B4 source/test/schema changes are authorized until the user approves the design and implementation boundary. B3 qualification status must not be silently changed by beginning B4 design.

### B4 — Processing orchestration (design-only checkpoint, 2026-12-04)

**Authoritative slice:** B4 per `engineering_delivery_playbook.md` §7.2. The target is one bounded enqueue/status/retry contract with immutable provenance.

**Source baseline inspected:** application source at `b61e4807e91bb67fed8dde4cf65bbe6a43d74fa9`; later branch commits in this transition are documentation-only.

**Current implementation inventory:**
- Initial process and reprocess POST routes exist.
- Enqueue checks current persisted `document.process` + `learning_resource.publish` or `document.reprocess` + `learning_resource.publish`.
- Document locking, active-path partial unique index, durable DocumentProcess/ProcessingRun creation, server-derived Resource/org/actor/operation provenance, and queue-row correlation exist.
- FilePoller has Resource-aware execution completion and restart/pending-row reconciliation.
- Automatic retry uses existing DocumentProcess retry counters and resumes the same queue/run while the ProcessingRun remains queued/running.
- There is no Resource-specific processing-status endpoint or user-initiated terminal-failure retry endpoint in the inspected Resource router.
- Enqueue duplicate active requests return conflict; no durable request idempotency key currently replays the original process/run IDs.
- The generic `create_retry_entry()` reuses the old ProcessingRun but creates a new DocumentProcess ID; that violates the Resource invariant that run provenance `document_process_id` exactly matches its queue row. It must not be reused unchanged for Resource explicit retry.
- Existing Resource tests cover authorization-at-acceptance and one publication-recovery case, but no dedicated Resource processing API suite or PostgreSQL enqueue-idempotency race suite was found in the inspected test paths.

**Design artifact:** `docs/chatgpt/designs/learning_resource_phaseB_b4_processing_orchestration_design.md`.

**Recommendation:** Reuse DocumentProcess and ProcessingRun. Add durable Resource-scoped enqueue idempotency; a Resource-authorized status read; and explicit retry of terminal failure as a new ProcessingRun/DocumentProcess pair with new immutable queue correlation. Keep bounded automatic resume distinct from user-initiated retry. Do not add another queue, outbox, or retry subsystem.

**Owner decisions:** All six B4 design decisions approved by the owner at 2026-12-04T19:16:47Z. The approved contract includes Resource-scoped idempotency/replay, `learning_resource.view` status authorization, explicit terminal retry as a new run/process pair, typed Resource/idempotency persistence with composite Resource/org and Resource/document FKs, bounded automatic retry with no separate manual retry lifetime cap, and TOCTOU-safe receipt-backed source-byte verification (legacy no-receipt sources remain explicitly integrity-unverified).

**Final adversarial refinements:** CanonicalDocument-first then Resource-second lock order; explicit Resource document_id binding rather than generic path-based identity creation; same-byte verification/extraction; exact retry lineage and immutable run correlation. StudyPlan continuity remains a separate high-priority deferred item and is outside B4.

**Current gate:** DESIGN APPROVED. The next step is a bounded implementation plan and exact file/migration/test boundary for owner review. This is not implementation authorization. No B4 source, test, or migration changes are authorized until the owner separately approves that implementation boundary. Canonical design: `docs/chatgpt/designs/learning_resource_phaseB_b4_processing_orchestration_design.md`.

