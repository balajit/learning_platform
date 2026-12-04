# Phase A A1–A3 Persistence Increment — Adversarial Review

**Date:** 2026-12-04  
**Branch:** `feat/learning_resource_design`  
**Reviewed HEAD:** `76e65573f020870f8fa435eba91f8aa4b65ce36d`  
**Review type:** Read-only static source and migration review  
**Runtime validation:** Not executed by ChatGPT; no local checkout or executable test environment was available.

## 1. Scope inspected

The review covered the Phase A principal, organization, membership, permission catalog, group, and role-assignment persistence increments:

- `src/learning_platform/infrastructure/persistence/models/principal.py`
- `src/learning_platform/infrastructure/persistence/models/organization.py`
- `src/learning_platform/infrastructure/persistence/models/authorization_catalog.py`
- `src/learning_platform/infrastructure/persistence/models/group.py`
- `src/learning_platform/infrastructure/persistence/repositories/principal.py`
- `src/learning_platform/infrastructure/persistence/repositories/organization.py`
- `src/learning_platform/infrastructure/persistence/repositories/group_authorization.py`
- Migrations `lp019` through `lp024`
- Focused principal, organization, group, authorization-catalog, and migration-chain tests.

No source changes were made as part of this review.

## 2. Positive findings

1. Canonical principal identity is separated from external identity and uniqueness is enforced on exact `(issuer, subject)`; email is not used as a merge key.
2. Organization membership is distinct from principal identity, supports multiple organizations, and models active/suspended/removed states.
3. Organization-local groups and both group/member role assignments carry organization scope. Composite foreign keys prevent cross-organization membership and assignment references.
4. Role and permission definitions are LP-owned global catalog rows. The migration seeds the approved Instructor permission set and the Organization Administrator baseline.
5. Effective permission resolution unions group-derived and direct assignments and checks active organization, principal, and membership state. It does not read session role/permission snapshots.
6. New organizations provision the default Admins and Instructors groups and map them to the corresponding platform roles. No user is automatically added to Admins; first-admin provisioning remains a trusted workflow.
7. Legacy rows are not assigned organizations by inference. The migration rehearsal now uses the same SQLite database file for legacy seeding and Alembic execution.

## 3. Findings requiring remediation or explicit disposition

### A3-R1 — Role revocation deletes assignment evidence

**Severity:** High  
**Affected:** `GroupAuthorizationRepository.revoke_group_role()`, `revoke_member_role()`

Both operations currently delete assignment rows. They do not retain who revoked the grant or when it was revoked. This conflicts with the requirement to retain actor provenance for authorization changes and prevents reliable audit/reconstruction.

**Required correction:** Model revocation as a persisted state transition (active/revoked) with `revoked_by_principal_id` and `revoked_at`. Reassignment should reactivate the existing assignment under a row lock or use an append-only assignment-event model. Effective-permission queries must include active assignments only. Add tests for revocation actor/time, immediate permission removal, reactivation, duplicate assignment races, and transaction rollback.

**Status:** OPEN. Do not treat A3 as complete until corrected.

### A3-R2 — Organization status changes do not persist the updating actor

**Severity:** Medium  
**Affected:** `OrganizationRow`, `OrganizationRepository.set_organization_status()`

The method validates that an optional actor is an active member of the organization, but the organization row has no `updated_by_principal_id` field. The actor is therefore discarded after validation.

**Required correction:** Add nullable `updated_by_principal_id` with an LP principal FK and persist it on status transitions. Add a migration and tests for actor persistence and null/system provisioning transitions.

**Status:** OPEN.

### A3-R3 — Role revocation and membership lifecycle require a single transaction boundary

**Severity:** High  
**Affected:** Group/member role assignment repository operations and future authorization service.

The repository exposes individual persistence mutations but no service-level transaction boundary or last-administrator protection. A sequence that revokes an Admins-group role, removes its last active member, or suspends the last administrator could leave an organization with no administrator. Concurrent changes could race.

**Required correction:** Before exposing administrative APIs, implement an organization-scoped authorization service that locks the organization row for administrator-affecting transitions, verifies that at least one active principal retains the organization-administration capability, and commits the complete state change atomically. Add concurrent/negative tests. Trusted bootstrap must be a separate explicit path and must not be callable by an ordinary member.

**Status:** OPEN; blocks administrative API exposure.

### A3-R4 — Organization Administrator permission mapping has not been separately confirmed

**Severity:** Medium (decision)  
**Affected:** `lp021_authorization_catalog.py`

The current seed grants all 15 catalog permissions to Organization Administrator. The owner explicitly approved the 12-permission Instructor mapping, excluding the three organization-management permissions. The all-15 Administrator mapping was the implementation recommendation but was not separately restated in the approval.

**Required disposition:** Confirm that Organization Administrator should receive all 15 permissions before treating the role matrix as final. The Instructor mapping is approved and must remain exactly as documented.

**Status:** OWNER CONFIRMATION REQUIRED.

### A3-R5 — Runtime migration and test evidence is still absent

**Severity:** High (verification gate)  
**Affected:** Migrations `lp019`–`lp024` and the new unit/rehearsal tests.

Static inspection does not establish that the SQLAlchemy mappings load, the migrations upgrade/downgrade/re-upgrade, or the async repository tests pass. SQLite migration rehearsal is not a substitute for the required PostgreSQL rehearsal.

**Required correction:** Execute focused tests and the full LP migration rehearsal against supported PostgreSQL. Record exact command, environment, commit SHA, and result. Include failure/rollback and duplicate-assignment concurrency cases.

**Status:** OPEN; no tests are claimed as executed by ChatGPT.

## 4. Remaining Phase A work

The following previously identified Phase A findings remain open and are not addressed by A1–A3 persistence:

- PA-01: Course listing/detail organization isolation and permission enforcement.
- PA-03: Fail-closed legacy document ownership checks.
- PA-04: Learning Resource organization ownership and collaborative access.
- PA-05: Complete `CourseRow.owner_id` consumer audit and disposition.
- PA-06: Same-organization Course–Resource association constraints and permission matrix.
- PA-07: Request-level authorization must resolve current LP persistence on every protected request and fail closed on store outage.
- PA-08: Preserve the Phase B boundary; no Resource-parented document processing in Phase A.
- PA-09: PostgreSQL migration upgrade/downgrade/re-upgrade and legacy-data preservation evidence.

## 5. Review conclusion

**A1–A2:** Source implementation is present; static inspection only.  
**A3:** Persistence foundation is present but not review-closed because A3-R1 through A3-R4 remain open.  
**Phase A:** NOT COMPLETE and NOT CERTIFIED. No runtime test execution is claimed.

Next implementation work should remediate A3-R1/R2, settle A3-R4, and design the A3-R3 transactional administrator invariant before request-level authorization or administrative API exposure.
