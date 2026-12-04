# Learning Platform Organization Authorization — Phase A Design

**Status:** Approved for Phase A implementation by the repository owner on 2026-12-04  
**Branch:** `feat/learning_resource_design`  
**Design baseline:** `8a5ed5087cc21c6483c65981cb2e0b57cd4d7d27`  
**Scope:** LP-owned organization, principal, membership, group, role, permission, Course, and Learning Resource authorization foundation  
**Supersedes:** Conflicting individual-owner authorization assumptions in earlier Phase 2 design text. Historical Stage 0/Stage 1 reports remain unchanged evidence.

## 1. Purpose and decision summary

Learning Platform (LP) is an independently operable application and owns its canonical organizational and authorization domain. External identity providers authenticate people; LP maps authenticated identities to LP principals and evaluates LP permissions against LP-owned organization membership and assignments.

The organization is the business ownership boundary. A Learning Resource belongs to an organization, not exclusively to its creator. A Course also belongs to exactly one organization. Authorized members collaborate on organization-owned resources according to LP-defined permissions. Creator, uploader, processor, and publisher are actor-provenance facts, not ownership grants.

Phase A implements this authorization foundation. It does not implement the subsequent Resource-parented upload, processing, reprocessing, canonical publication, or ResourceRevision lifecycle integration (Phase B).

## 2. Normative architectural invariants

1. **LP owns authorization.** Organization, membership, group, role, permission, and assignment semantics are LP domain concepts and persistence. Provider claims do not directly authorize LP operations.
2. **Identity is issuer-scoped.** External identity is the pair `(issuer, subject)`. Email, display name, provider role names, and bare subject are not identity keys.
3. **Principal and external identity are distinct.** A canonical LP principal may have multiple external identity mappings only through an explicit trusted identity-linking/provisioning operation. Never merge principals by matching email or display name.
4. **Membership is organization-scoped.** One principal may belong to multiple organizations. No membership or permission in one organization implies access in another.
5. **Groups organize members; roles describe responsibilities; permissions authorize operations.** A member may belong to multiple groups and receive direct role assignments as well as group-derived roles.
6. **Effective permissions are additive.** Effective permission set is the union of permissions from active direct role assignments and active group-role assignments for the principal in the selected organization. There are no deny rules in Phase A.
7. **Authorization is current-state based.** For each protected request, LP resolves current membership and assignments from authoritative persistence. Session JSON roles/permissions are not authoritative. Revocation applies on the next authorization check. Authorization-store errors fail closed.
8. **Organization owns Courses and Learning Resources.** Creator identity is audit provenance only. Creator departure does not orphan or transfer an organization-owned entity.
9. **No implicit access.** Course association does not grant Resource management; Resource access does not grant Course management; group membership is not ownership; creator identity does not grant access outside explicit policy.
10. **No host coupling.** LP does not store host Course IDs, import host ORM/repositories, or query host authorization tables. Host-owned Course mapping remains outside this repository.
11. **Legacy ambiguity is quarantined.** No ownership/organization is inferred from creator, owner subject, email, filename, path, Course association, or caller. Unscoped legacy rows are inaccessible to organization-scoped operations until explicitly adjudicated.
12. **No Student model in Phase A.** Student groups, student roles, enrollment, assignments, and student-facing access are explicitly out of scope.

## 3. Canonical domain and persistence model

The following is the target relational model. Exact SQLAlchemy naming and migration conventions should follow the existing repository, but the keys, uniqueness, foreign-key scope, and semantics are normative.

### 3.1 Principal and external identity

- `lp_principal`: canonical LP principal UUID, lifecycle timestamps/status, and non-secret profile attributes only where required.
- `lp_external_identity`: principal FK, normalized issuer, subject, provider metadata/timestamps; unique constraint on `(issuer, subject)`; index by principal.
- One external identity maps to exactly one principal. A principal may have multiple external identities after explicit trusted linking.
- The authenticated principal from the provider-neutral resolver is resolved to an LP principal using exact issuer+subject. A missing mapping may be created only through the defined trusted provisioning policy; ordinary request data cannot link identities or select a principal ID.
- No email-based identity linking, automatic cross-provider account merge, or host integer user FK.

### 3.2 Organization and membership

- `lp_organization`: canonical organization UUID, stable key/slug, display name, status, timestamps.
- `lp_organization_membership`: organization FK, principal FK, status, timestamps, and actor provenance for membership administration.
- Unique `(organization_id, principal_id)`; all organization operations require an active membership unless the operation is the trusted bootstrap/provisioning path.
- Suspended or removed membership contributes no effective permissions. Membership state is checked on every protected request.
- Organization status other than active denies ordinary organization operations.

### 3.3 Groups and role assignments

- `lp_group`: organization-scoped group, stable key/name, status, timestamps. Group keys are unique within an organization.
- `lp_group_membership`: organization, group, and membership references. Composite constraints must ensure the group and membership belong to the same organization.
- `lp_role`: LP-defined stable role catalog. Phase A does not permit organizations to define arbitrary roles or permission keys.
- `lp_permission`: LP-defined stable permission catalog.
- `lp_role_permission`: role-to-permission catalog relation.
- `lp_group_role_assignment`: organization-scoped assignment of an LP role to a group.
- `lp_member_role_assignment`: organization-scoped direct assignment of an LP role to a membership.
- Assignment constraints must ensure the assigned group/membership belongs to the same organization as the assignment. Duplicate assignments are prevented by unique constraints.
- `organization.manage_roles` means managing role assignments to groups/members; it does not permit defining new roles or changing the platform permission catalog. `organization.manage_groups` governs group creation and group membership. `organization.manage_members` governs membership administration. No self-promotion path exists.

### 3.4 Default groups and roles

Organization provisioning creates the default `Admins` and `Instructors` groups idempotently. The default role catalog includes Organization Administrator and Instructor. The Admins group is assigned Organization Administrator; the Instructors group is assigned Instructor.

The initial administrator membership and group membership must be supplied by a trusted provisioning/bootstrap operation. Creating an organization must not implicitly grant the requester administrator authority. There is no self-service first-admin endpoint. Provisioning must be auditable and protected outside ordinary organization-member authorization.

Other organization-specific groups (for example Content Reviewers, Publishers, Teaching Assistants, or Course Coordinators) may be created by authorized administrators. They receive capabilities only through explicit role assignments.

### 3.5 Initial permission catalog

Phase A seeds the following LP-defined permission keys:

- `organization.manage_members`
- `organization.manage_groups`
- `organization.manage_roles`
- `course.create`
- `course.view`
- `course.update`
- `course.manage_resources`
- `learning_resource.create`
- `learning_resource.view`
- `learning_resource.update`
- `learning_resource.attach_to_course`
- `document.upload`
- `document.process`
- `document.reprocess`
- `learning_resource.publish`

The latter document lifecycle permissions are vocabulary/catalog entries only in Phase A. Enforcement of upload/process/reprocess/publish belongs to Phase B. `document.process` is initial processing; `document.reprocess` is a distinct permission for a subsequent run against an existing source.

## 4. Organization context and authorization contract

Organization-owned API operations must identify the target organization explicitly (prefer an organization-scoped route/resource context). The organization identifier is a selector, not proof of access. LP must resolve the caller's exact principal, verify active membership in that organization, load current role assignments, compute effective permissions, and enforce the required permission.

Do not rely on a mutable session-level “active organization” as the authorization boundary. If an active-organization convenience is later added, it remains a UI/context hint and every request must still verify membership and permissions against the selected organization.

Authorization belongs at application-service boundaries, not only in HTTP route guards. Repositories should expose organization-scoped query/update operations so an unscoped read followed by an in-memory check cannot leak cross-organization data. Route dependencies may establish request context, but services must not accept caller-supplied principal IDs, role names, or permission sets as authority.

A request must fail closed for unknown principal mapping, inactive/missing membership, inactive organization, missing permission, inconsistent scope, or unavailable authorization persistence. Never fall back to session role/permission JSON or legacy owner-sub checks.

## 5. Course and Learning Resource ownership

### 5.1 Course

The existing LP Course entity and UUID remain authoritative. Add organization scope; do not introduce a competing Course model. New Courses are created within an authorized organization and require `course.create`. Reads require `course.view`; updates require `course.update`; Course–Resource association management requires `course.manage_resources`.

The former nullable integer `Course.owner_id` represented the user who created the Course; it is not canonical LP identity and has no authorization role. The consumer audit found no application-level dependency, and the owner has decided to remove the column. Course ownership is represented exclusively by `organization_id`; access is controlled by persisted organization membership, roles, and permissions. No replacement creator field is introduced as part of this change.

### 5.2 Learning Resource

A Learning Resource has one owning organization. New Resource creation requires `learning_resource.create`; reads require `learning_resource.view`; metadata changes require `learning_resource.update`. Creator principal is recorded as provenance, not ownership. The repository must query/update by both Resource ID and organization scope.

The existing `owner_sub` value is legacy data and must not remain an authorization predicate. Preserve it as legacy provenance only if needed for compatibility/audit; do not infer issuer or organization from it. New actor provenance should use canonical principal identity, not bare subject.

### 5.3 Course–Resource association

Both Course and Learning Resource must belong to the same organization. Enforce this in the application service and in the database with composite unique keys and composite foreign keys (or an equivalently strong relational constraint).

- Add association: requires `learning_resource.attach_to_course` and `course.manage_resources`.
- Update association metadata: requires `course.manage_resources`.
- Remove association: requires `course.manage_resources`.
- Association does not transfer Resource ownership or grant Resource management.
- Actor provenance records the canonical LP principal.

## 6. Legacy records and migration policy

Phase A performs no production-data ownership inference, automatic organization backfill, or legacy-record conversion. Existing Course and Learning Resource rows without a proven organization remain unscoped/quarantined and are excluded from organization-scoped lists, reads, updates, associations, and exports.

Prefer nullable `organization_id` during the additive migration to preserve ambiguous legacy rows, with service/repository invariants requiring non-null organization for all new writes. If an explicit scope-state column is introduced, its allowed transitions and constraints must be documented and tested; NULL organization remains non-authoritative. Do not set organization from `owner_sub`, the now-removed historical `owner_id`, creator, or associated Course.

The `Course.owner_id` consumer audit is complete and its removal is implemented by the forward `lp029` migration. Do not infer organization scope from that historical field. Continue to treat `LearningResource.owner_sub`, subject-only actor columns, and document ownership markers according to their separate compatibility contracts. Phase A must not redesign the document pipeline or convert document rows to Resource-parented storage. Existing document-centric Book behavior must remain unchanged except for narrowly required fail-closed access corrections.

Migration must follow the existing LP Alembic chain after `lp018`, preserve legacy rows, seed the stable role/permission catalog idempotently, and support upgrade/downgrade rehearsal. The migration-chain test must validate the current head rather than stale `lp017`.

## 7. Authentication and session integration

Retain the existing provider-neutral authenticated principal and app-scoped authentication resolver. The authenticated external identity resolves to an LP principal; it does not carry authoritative organization roles/permissions. Existing `lp_auth_session` JSON role/permission fields may remain temporarily for compatibility/diagnostics but are ignored by Phase A authorization.

LP authorization persistence is queried for each protected request. A membership/assignment revocation is effective at the next check. If performance later requires caching, that is a separately designed optimization with explicit invalidation/revocation semantics; no authorization cache is introduced in Phase A.

## 8. Phase A implementation boundary

In scope:
- Principal/external identity persistence and mapping.
- Organization and membership persistence/services.
- Groups and group membership.
- LP-defined role/permission catalog and role-permission mapping.
- Direct member and group role assignments.
- Trusted organization bootstrap/provisioning contract.
- Organization-scoped Course and Learning Resource authorization.
- Course list isolation and Course–Resource same-organization enforcement.
- Fail-closed behavior for protected legacy document operations where the current route helper otherwise grants access for missing ownership evidence; preserve valid Book-specific workflow behavior.
- Additive migration after lp018, migration-chain correction, focused unit/integration/negative tests.
- Documentation and ledger updates.

Out of scope (Phase B or later):
- Resource-parented upload/source record.
- CanonicalDocument child relationship and document-pipeline redesign.
- Resource-scoped initial processing or reprocessing orchestration.
- Processing-run provenance and worker changes.
- ResourceRevision publication integration and atomic publication pointer changes.
- Student groups/roles/enrollment/student-facing authorization.
- Organization-defined custom roles or custom permission keys.
- Host repository changes, host Course mapping, host DB queries.
- Deployment, release, merge, or branch integration.

## 9. Required verification and acceptance criteria

Phase A is not complete until evidence demonstrates:

1. Exact issuer+subject maps to one LP principal; same subject under different issuers does not collide; email equality never merges identities.
2. One principal can hold active memberships in multiple organizations without cross-organization permission leakage.
3. Suspended/removed membership and inactive organization deny access on the next request.
4. Group-derived and direct roles combine additively; duplicate assignments are rejected; group/membership/role assignments cannot cross organizations.
5. No ordinary user can create an organization or grant themselves the first administrator role through an untrusted path.
6. Role catalog and permission keys are LP-defined; org admins can assign but cannot mutate catalog definitions.
7. Course listing/detail/update are organization-scoped and permission-checked; no unfiltered Course query remains reachable.
8. Resource create/read/update is organization-scoped; creator identity does not restrict other authorized members.
9. Course–Resource add/update/remove enforce the permission matrix and same-org invariant in service and DB.
10. Legacy rows without organization scope remain preserved but invisible/inaccessible to org-scoped operations; no owner inference occurs.
11. Missing/invalid document ownership evidence denies protected access before file/cache read or processing side effect, without breaking valid Book behavior.
12. Migration chain is single-head after lp018; upgrade/downgrade/re-upgrade and legacy fixture preservation pass on supported PostgreSQL.
13. Tests cover authorization-store outage, transaction rollback, duplicate assignment races, membership/role revocation, and cross-org negative paths.

Tests must be reported with exact command, environment, commit SHA, and whether actually executed. Static inspection, tests reported by another agent, and tests executed in this environment must be distinguished.

## 10. Decisions intentionally deferred

- Whether principal records are created lazily for a first authenticated identity or only by provisioning. Recommendation: allow exact issuer+subject principal creation through a narrowly defined trusted identity-provisioning service; organization membership remains separately provisioned and never implicit.
- Exact organization identifier format in route contracts. Recommendation: stable LP organization UUID in path, with lookup by authenticated membership.
- Course.owner_id removal is decided and implemented in lp029; organization_id is the sole Course ownership boundary. No creator replacement field is introduced.
- Exact service/API provisioning interface for the initial organization administrator. It must be trusted, auditable, and unavailable to ordinary member callers.
- Whether legacy document endpoints remain fully usable for known valid owner pairs or are limited to existing Book workflow; preserve current valid behavior unless security requires denial.

Any change to these decisions that affects the invariants above requires owner review before implementation scope expands.


## 11. Default role and permission catalog — owner decision update (2026-12-04)

The platform permission catalog is LP-defined and globally stable in this increment. Organization administrators may assign these roles to organization members and groups; they may not create permission keys or redefine platform role definitions.

The approved Instructor mapping is:

- `course.view`
- `course.create`
- `course.update`
- `course.manage_resources`
- `learning_resource.create`
- `learning_resource.view`
- `learning_resource.update`
- `learning_resource.attach_to_course`
- `document.upload`
- `document.process`
- `document.reprocess`
- `learning_resource.publish`

Instructor explicitly excludes `organization.manage_members`, `organization.manage_groups`, and `organization.manage_roles`.

**Owner-approved (2026-12-04):** Organization Administrator receives all 15 platform-defined permissions, including `organization.manage_members`, `organization.manage_groups`, and `organization.manage_roles`. This mapping is additive with Instructor or other direct/group role grants. The role catalog remains LP-defined and cannot be changed by organization administrators.

Each new organization receives the platform-defined `Admins` and `Instructors` groups, mapped respectively to Organization Administrator and Instructor. Group creation does not add any principal to either group. First-administrator assignment must be performed by a trusted bootstrap path, not self-service.

The permission catalog includes `document.reprocess`, but Phase A does not implement upload, processing, reprocessing, or publication lifecycle operations; those remain Phase B.


## 12. Administrative transition safety and first-administrator bootstrap

All operations that can remove or reduce organization-administration capability must execute in one database transaction while holding a row-level lock on the target `lp_organization` row (`SELECT ... FOR UPDATE`). The lock serializes competing administrative transitions within one organization.

The invariant is: after every committed administrative transition, at least one active principal in an active organization must retain the `organization.manage_members` permission. This capability is derived from active direct-member or active group-role assignments, active group membership, active organization membership, and an active principal. It is not inferred from the creator identity or a role label in the authentication session.

The invariant applies to at least:
- Suspending or removing an organization membership.
- Removing a member from a group.
- Revoking a role from a group.
- Revoking a direct member role.

The operation must evaluate the invariant after applying the proposed mutation but before commit. If no active administrator remains, reject the mutation and roll back the operation. The application service must execute each operation inside an operation-level savepoint so a caller can handle the domain exception without retaining a partial mutation. The repository layer must independently acquire the organization-row lock and enforce the same post-mutation invariant as defense in depth; this protects internal callers that do not use the service façade. The caller owns the outer unit-of-work commit/rollback. PostgreSQL concurrency tests must prove two concurrent demotions cannot both remove the last administrators.

First-administrator bootstrap is a separate trusted provisioning operation:
1. The organization must exist and be active.
2. The target external identity must already resolve by exact issuer+subject to an active LP principal.
3. The organization must have zero active administrators.
4. In one locked transaction, create or reactivate the target's organization membership and add it to the system `Admins` group, whose Organization Administrator role assignment is platform-provisioned.
5. The operation is not exposed as a member-facing API and cannot accept an arbitrary caller-supplied principal as proof of authority. It is callable only from a trusted provisioning boundary.

Ordinary membership/group/role management always requires current persisted permission checks. It cannot invoke the bootstrap bypass. A bootstrap retry after an administrator already exists must fail rather than silently transfer or add bootstrap authority.

Acceptance tests must cover last-admin membership suspension/removal, last-admin group removal, last-admin role revocation, preservation when another administrator remains, concurrent attempts, rollback, and trusted bootstrap rejection when an administrator already exists.
