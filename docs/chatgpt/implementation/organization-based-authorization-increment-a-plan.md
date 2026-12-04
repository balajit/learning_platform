# Increment A — Organization-Based Authorization Implementation Plan

**Status:** Authorized for implementation  
**Branch:** `eat/learning_resource_design`  
**Design:** `docs/chatgpt/designs/organization-based-authorization-design.md`

## Objective

Implement the approved organization ownership and authorization foundation without implementing Resource document lifecycle (Increment B) or migrating legacy data.

## Bounded file/package scope

### Persistence and domain
- Add `src/learning_platform/infrastructure/persistence/models/organization.py`.
- Extend model exports in `infrastructure/persistence/models/__init__.py`.
- Extend `CourseRow`, `LearningResourceRow`, `ResourceRevisionRow`, and `CourseLearningResourceRow` with organization/principal provenance fields and integrity constraints. Learning Resource metadata updates must record `updated_by_principal_id`.
- Add `alembic.lp/versions/lp019_organization_authorization.py`.
- Keep `lp_courses.owner_id` and legacy `owner_sub` fields; do not treat them as authorization.

### Authorization and provisioning
- Add `learning_platform/authorization/service.py` for per-request database resolution.
- Add `learning_platform/authorization/provisioning.py` for trusted organization bootstrap and membership/group/role operations.
- Add `api/authorization.py` for permission dependencies using `X-Organization-ID`.
- Do not use `lp_auth_session.roles` or `permissions` for authorization.
- Do not add email-based identity merging or public organization self-provisioning.

### Services and routes
- Scope Course repository listing to organization.
- Scope Learning Resource repository/service create, list, update and lookup operations to organization.
- Scope Course–Resource association operations to organization; expose add/list/update/remove endpoints with the required permission checks (add requires both resource-attach and course-resource-management).
- Protect Course listing with `course.view`.
- Add Learning Resource metadata endpoints (create/list/read/update) and organization administration endpoints for membership, group, and role assignment; source upload/process/reprocess remains Increment B.
- Do not create Student behavior, enrollment, or student-facing APIs.
- Preserve Book-specific endpoints and behavior; only missing legacy document ownership is changed from allow to deny.

### Tests and docs
- Update existing Learning Resource persistence tests to seed organization/principal records.
- Add authorization tests for issuer collision, membership isolation/revocation, direct and group role union, and cross-organization isolation.
- Update migration-chain expected head and lp019 rehearsal assertions.
- Add design, adversarial review, implementation/validation report; update recommendations and owner-decision ledgers.

## Required invariants

1. External identity uniqueness is exact `(issuer, subject)`.
2. No email-based principal merge.
3. An active principal can hold multiple organization memberships.
4. No membership means no organization access.
5. Inactive organization or membership means no access.
6. Effective permissions are additive union of direct and group role assignments.
7. Role and permission catalog is LP-defined; orgs cannot define permission keys.
8. No Students.
9. Course and Learning Resource each have at most one organization.
10. New Course–Resource associations must carry organization scope and same-org checks; composite FKs reject mismatched non-null organization IDs.
11. Creator is audit provenance, not exclusive ownership.
12. Unscoped legacy records remain inaccessible to organization-scoped queries.
13. Session JSON claims are not authorization authority.
14. Authorization-store failures fail closed.
15. No host repository or host schema changes.

## Adversarial acceptance cases

- Same subject from two issuers resolves to different principals and cannot share membership accidentally.
- Same principal can have distinct memberships in two organizations with different permissions.
- A membership deactivation blocks the next request without waiting for session expiry.
- Group role and direct role permissions union; absence of one does not cancel the other.
- An inactive membership cannot inherit group permissions.
- An organization cannot deactivate or remove the last active administrator; an administrator must transfer the role first.
- Repeated group/member role PUT assignments are idempotent; DELETE operations revoke the selected assignment without crossing organization scope.
- A group from organization A cannot contain a membership from organization B.
- A Course in A cannot be associated with a Resource in B.
- Missing/unknown organization header is denied.
- Session role/permission snapshots do not grant access.
- Database unavailability returns fail-closed behavior.
- Unscoped Course/Resource rows are not returned by organization queries.
- Missing legacy upload/document owner metadata is denied.
- Book-shelf behavior remains unchanged.
- No Student role/group/permission is seeded.

## Migration acceptance

- lp019 is the single Alembic head after lp018.
- Upgrade/downgrade/re-upgrade succeeds on SQLite rehearsal and PostgreSQL integration environment.
- Existing Courses, documents, processing runs, and snapshots are preserved.
- Existing Course/Resource organization IDs remain NULL; no backfill is performed.
- New organization/identity/role tables and Course/Resource organization columns exist.
- Composite same-organization association constraints reject mismatched IDs.
- Downgrade removes only lp019 schema and preserves pre-lp019 rows.

## Execution evidence policy

The GitHub repository interface can create source commits, but this environment has no local checkout/test runtime. Do not report tests as run here. A repository-side test runner or local developer run must execute Ruff, mypy, targeted unit tests, full non-server suite, migration-chain checks, SQLite migration rehearsal, and PostgreSQL upgrade/downgrade/re-upgrade before acceptance. Record exact commands, environment, commit SHA, results, and skipped tests.
