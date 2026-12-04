# Organization-Based Identity, Ownership, and Authorization Design

**Status:** Approved for Increment A implementation  
**Implementation branch:** `eat/learning_resource_design`  
**Baseline commit:** `8a5ed5087cc21c6483c65981cb2e0b57cd4d7d27`  
**Scope:** Learning Platform repository only

## 1. Purpose

Replace individual-subject ownership as the authorization boundary for Courses and Learning Resources with organization-scoped authorization. A Learning Resource is a collaborative organizational asset. Its creator is recorded as provenance, not treated as its exclusive owner.

The Learning Resource is the aggregate root for the later source-document lifecycle: uploaded source → CanonicalDocument → processing runs → ResourceRevisions. That lifecycle is Increment B and is not implemented by this change.

## 2. Canonical identity

- A canonical principal is identified by an LP-generated UUID.
- Each external identity maps through the unique pair `(issuer, subject)`.
- Email, display name, provider role claims, and bare subject are not identity keys.
- Multiple external identities may be linked to one principal only through an explicit trusted provisioning/admin operation. No automatic account merge is performed.
- An authenticated external identity without an LP identity mapping has no organization membership and receives no organization-scoped access.
- LP authorization does not trust the `roles` or `permissions` snapshots stored in `lp_auth_session`.

## 3. Organization model

An organization is the ownership and authorization boundary (institution, publisher, school, company, or equivalent).

A principal may have memberships in multiple organizations. A membership has an active/inactive lifecycle. Groups, group membership, role assignments, and Learning Resource/Course scope are all organization-specific.

Default groups created at trusted provisioning are:
- **Admins**
- **Instructors**

There is deliberately no Student group, Student role, enrollment model, or student-facing authorization in this increment.

## 4. Roles and permissions

Roles are LP-defined, globally stable keys. Organizations may create groups and assign the available platform roles to groups or individual memberships. Organizations cannot define arbitrary permission keys or redefine the permission set of a platform role in this increment.

Default roles:
- `organization_admin`
- `instructor`

Effective permissions are additive: the union of permissions granted by all roles assigned directly to the membership and all roles assigned to groups of which the membership is a member. There are no deny rules in this increment.

Permission catalog:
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

The Organization Administrator role receives the full catalog. Instructor receives Course view/resource-association management and Learning Resource create/view/update/attach plus document upload/process/reprocess. Publishing and organization administration remain administrator-only initially. Permission vocabulary for document lifecycle is registered now; enforcement on upload/process/reprocess/publish is Increment B.

## 5. Authorization resolution

Every organization-protected request:
1. Resolves a verified provider-neutral `AuthenticatedPrincipal`.
2. Requires an explicit `X-Organization-ID` selection.
3. Resolves the external identity by exact issuer and subject.
4. Requires an active membership in the selected active organization.
5. Computes roles and permissions from authoritative LP persistence.
6. Checks the requested permission.

No authorization decision uses session JSON role/permission snapshots, email matching, client-supplied role data, creator identity, or an organization inferred from a Course/resource/document.

Authorization is re-read from persistence on every request. Membership/role/group revocation is effective on the next authorization check. If the authorization store is unavailable, the request fails closed with service-unavailable behavior.

## 6. Organization provisioning and membership

Creating an organization and its first administrator is a trusted provisioning operation, not a public self-service endpoint. The initial administrator's external identity is explicitly bound to an LP principal and is placed in the organization's Admins group.

Organization administrators can add memberships using an explicit issuer/subject pair, create groups, add active members to groups, and assign LP-defined roles to groups or memberships. Email is profile metadata only. These operations do not merge identities based on email.

## 7. Course and Learning Resource ownership

- `lp_courses` remains the existing LP-owned Course entity. It gains nullable `organization_id`; no competing Course entity is introduced.
- `lp_learning_resource` gains nullable `organization_id` and `created_by_principal_id`.
- Organization scope, not `owner_id` or `owner_sub`, is authoritative for Course and Learning Resource authorization.
- Existing `lp_courses.owner_id` is retained and is explicitly non-authoritative. It is not interpreted as a host user ID. Removal is deferred until all consumers are audited.
- Existing Learning Resource `owner_sub` is retained for legacy document-link compatibility/provenance only. It is not an authorization key. New rows record canonical creator principal ID; metadata updates record the latest updater principal ID.
- A Learning Resource can be viewed/managed by any active organization member with the required permission, regardless of which principal created it.
- Course management and Learning Resource management remain distinct permissions.
- Associating a resource to a course requires both `learning_resource.attach_to_course` and `course.manage_resources`. Updating/removing an association requires `course.manage_resources`.
- Course and Learning Resource must have the same organization. Service checks and composite database foreign keys enforce the invariant whenever the association is organization-scoped.

## 8. Legacy records and migration policy

The `lp019` migration adds schema only. It does not backfill, infer, or convert organization ownership.

- Existing Courses and Learning Resources retain `organization_id = NULL`.
- Existing Course–Resource associations retain `organization_id = NULL`.
- Organization-scoped queries filter by the selected organization and therefore cannot return unscoped records.
- No organization is inferred from `owner_id`, `owner_sub`, creator, Course mapping, filename, title, or document marker.
- Unscoped records are quarantined from organization-scoped operations until explicitly adjudicated by a trusted owner decision and a separately authorized data migration.
- Existing document rows and upload markers are not assigned to organizations in Increment A.

## 9. Legacy document-route boundary

Legacy document upload/process/read routes remain a separate transitional surface because document-to-resource parentage and issuer-safe document provenance are Increment B. This increment removes the missing-owner fail-open behavior: absent upload owner markers and absent persisted document ownership are denied. The current legacy subject-only marker is still not issuer-safe; this residual limitation is recorded and must not be mistaken for full organization-scoped document authorization.

Book-shelf and Book-specific workflows are not redesigned by this increment. No Book readiness, revision, or agent-processing behavior is converted into Learning Resource lifecycle behavior.

## 10. Transaction and concurrency

- Provisioning/admin service operations flush but leave commit/rollback to their route/caller boundary.
- Unique constraints protect external identity, organization slug, membership, group slug, role key, permission key, and assignment uniqueness.
- Composite foreign keys prevent cross-organization group membership and Course–Resource association when organization IDs are supplied.
- A deactivated membership is excluded by every authorization resolution, even if stale group/role assignments remain.
- There are no implicit cross-organization operations.

## 11. Increment boundary

### Increment A — approved
Canonical principal/external identity mapping; organizations and memberships; groups, roles, permissions and direct/group role assignments; trusted bootstrap; organization-scoped authorization; Course and Learning Resource scope; same-organization Course–Resource integrity; fail-closed missing legacy document ownership; migration and tests; documentation.

### Increment B — not authorized in this increment
Resource-parented source uploads; CanonicalDocument child relationship; Resource-scoped processing/reprocessing; processing-run provenance; ResourceRevision publication integration; safe replacement/failure recovery; Book-independent Resource processing; full document lifecycle authorization and issuer-safe document provenance.

## 12. Known residual risks / decisions

1. `lp_courses.owner_id` consumer inventory must be completed before removal. It is retained and non-authoritative here.
2. Existing document `owner_sub` and `.owner_sub` markers are subject-only. Missing ownership is denied, but same-subject collisions across issuers remain a legacy limitation until the Increment B identity/resource linkage is implemented.
3. Course creation remains outside this increment; Course listing and Course–Resource association endpoints are organization-scoped. Learning Resource metadata create/list/read/update endpoints are included. Source upload, document processing/reprocessing, and revision publication remain Increment B.
4. Course–Resource association removal is currently a hard delete and does not preserve the removing actor or historical association state. Append-only association audit events should be considered before requiring full lifecycle attribution.
5. No database migration was applied to a live/development database during authoring. The migration script and rehearsal tests require execution in the repository environment.

## 13. Source inspection baseline

Inspected on branch `eat/learning_resource_design`:
- Authentication principal and resolver contracts and session persistence.
- Course, Learning Resource, document, and association ORM models.
- Course, Learning Resource, and Course–Resource repositories/services.
- Course listing route and document common/read/write route behavior.
- Alembic revisions lp017/lp018 and LP migration rehearsal/chain checks.
- Existing Learning Resource persistence and negative-path tests.

No local checkout or test runtime was available during remote source inspection. Source changes were prepared through the repository Git interface; no test execution is claimed by this document.
