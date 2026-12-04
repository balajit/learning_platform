# Phase A Organization Authorization — Design Challenge and Repository Review

**Date:** 2026-12-04  
**Repository:** `balajit/learning_platform`  
**Branch:** `feat/learning_resource_design`  
**Reviewed baseline:** `8a5ed5087cc21c6483c65981cb2e0b57cd4d7d27`  
**Review type:** Read-only source/design review and adversarial challenge before implementation  
**Implementation authorization:** The repository owner has authorized Phase A implementation. This review does not authorize Phase B or host-repository changes.

## 1. Executive assessment

The existing authentication work establishes a provider-neutral authenticated principal, but it does not establish an organization authorization domain. Current Course and Learning Resource access still contains individual-owner or unscoped behavior. Phase A must introduce an LP-owned organization model and make organization scope authoritative for Course and Resource operations.

The design in `docs/chatgpt/designs/learning_platform_organization_authorization_design.md` is the normative target. The findings below must be addressed and tracked in the engineering recommendation ledger and ideas ledger.

## 2. Findings

### PA-01 — Critical: Course listing exposes unscoped organization data

**Location:** `src/learning_platform/api/routes/courses.py`, `list_courses()`  
**Evidence from inspected baseline:** The authenticated principal is discarded and the query selects all rows from `lp_courses`.  
**Risk:** Any authenticated caller can enumerate Courses across organizations.  
**Required resolution:** Require explicit organization context and `course.view`; apply organization scope in the repository query itself. Add cross-org list/detail negative tests and verify there is no fallback unfiltered query.

### PA-02 — Critical: no canonical organization authorization domain

**Location:** Authentication and persistence models; no canonical Organization, Membership, Group, Role, Permission, or assignment model was present in the inspected source set.  
**Risk:** There is no durable source of truth for organizational access, role assignment, membership revocation, or multi-organization identity.  
**Required resolution:** Add LP-owned principal/external identity, organization, membership, group, role, permission, and assignment persistence with unique and composite constraints. Resolve effective permissions from current persistence on every protected request.

### PA-03 — Critical: legacy document ownership helpers fail open

**Location:** `src/learning_platform/api/routes/documents_common.py`  
**Evidence from inspected baseline:** Missing upload owner marker and missing/invalid persisted owner evidence can return without denial.  
**Risk:** Protected reads or operations can proceed without verifiable ownership; cache/file access or processing may bypass the intended boundary.  
**Required resolution:** Deny missing, blank, malformed, mismatched, or absent persisted ownership evidence before side effects. Use issuer+subject where legacy user ownership remains relevant. Preserve valid Book-specific behavior and add cache-hit/side-effect negative tests.

### PA-04 — High: Learning Resource is individually owned rather than organization-owned

**Location:** `src/learning_platform/infrastructure/persistence/models/learning_resource.py`, Resource repository and service.  
**Evidence from inspected baseline:** Resource predicates and mutations use `owner_sub`.  
**Risk:** Other authorized organization members cannot collaborate; creator departure can orphan access; subject-only identity can collide across issuers.  
**Required resolution:** Add authoritative organization scope and creator-principal provenance. Remove `owner_sub` from authorization predicates. Query/mutate by Resource ID plus organization scope. Preserve ambiguous legacy rows as quarantined; do not infer organization.

### PA-05 — High: Course owner field is not canonical and consumers are not fully adjudicated

**Location:** Course persistence model/repository and consumers of `CourseRow.owner_id`.  
**Evidence from inspected baseline:** `owner_id` is nullable integer and not a canonical LP principal identity. The full consumer audit remains a required implementation precondition.  
**Risk:** Retaining it as authority couples LP to host identity; dropping it without audit can break real callers.  
**Required resolution:** Inventory every consumer. Keep it only as non-authoritative transitional data if a real consumer requires it; otherwise remove it. Never map it to a host user FK or use it for organization assignment.

### PA-06 — High: Course–Resource association does not enforce same-organization scope

**Location:** Course/Resource association model, repository, and `CourseLearningResourceService`.  
**Evidence from inspected baseline:** Independent FKs establish existence but not common organization; service authorization is incomplete and removal lacks policy enforcement.  
**Risk:** Cross-organization associations and unauthorized unlinking.  
**Required resolution:** Enforce `Course.organization_id == LearningResource.organization_id` in service and database composite FK/unique-key constraints. Add requires `learning_resource.attach_to_course` and `course.manage_resources`; metadata update and remove require `course.manage_resources`.

### PA-07 — High: session role/permission JSON is not a valid authorization authority

**Location:** `lp_auth_session`, session resolver, authentication dependency.  
**Evidence from inspected baseline:** Session roles and permissions are serialized and reconstructed into the authenticated principal.  
**Risk:** Stale or externally sourced role snapshots can outlive membership/assignment revocation and bypass LP policy.  
**Required resolution:** Treat session roles/permissions as non-authoritative compatibility metadata. Resolve current LP membership and effective permissions from persistence on each protected request. Fail closed if the store is unavailable.

### PA-08 — High: Phase A can accidentally absorb Phase B document lifecycle redesign

**Location:** `documents_write.py`, `DocumentPersister`, CanonicalDocument persistence, Resource attachment.  
**Evidence from inspected baseline:** Upload and processing remain document-centric and use subject-only ownership markers/fields.  
**Risk:** Combining authorization foundations with processing redesign makes changes hard to review and risks Book workflow regressions.  
**Required resolution:** Phase A limits itself to organization authorization and narrowly required fail-closed legacy access. Resource-parented uploads, source records, processing/reprocessing, worker provenance, and publication are Phase B. Preserve existing Book behavior.

### PA-09 — Medium: migration-chain validation is stale

**Location:** `tests/unit/test_lp_migration_chain.py`  
**Evidence from inspected baseline:** The chain test expects `lp017` while the branch includes `lp018`.  
**Risk:** The migration test does not validate the actual current head and may miss an incorrect chain.  
**Required resolution:** Update the test to validate the actual latest single head, with lp019 (or the next revision) following lp018. Add upgrade/downgrade/re-upgrade rehearsal and legacy-row preservation.

## 3. Adversarial design checks

The implementation must explicitly cover:

- **Identity collision:** same subject from two issuers remains two external identities unless a trusted linking operation explicitly maps them to one principal.
- **Privilege escalation:** no user-controlled principal ID, group ID, role ID, or permission list is accepted as authority; first-admin bootstrap is trusted and auditable.
- **Cross-org foreign keys:** group membership, role assignments, Course–Resource association, and all update/delete operations preserve organization equality at the database boundary.
- **Revocation race:** each request reads current membership/assignments; assignment revocation commits atomically and affects subsequent checks. No cache is introduced without a separately approved invalidation design.
- **TOCTOU/data leak:** repository queries include organization scope; do not fetch an entity globally and then rely only on route-level checks.
- **Failure behavior:** missing principal mapping, inactive org/member, missing permission, or database outage denies access. No session-claim fallback.
- **Bootstrap/lockout:** organization creation and first administrator assignment are one trusted, idempotent, auditable provisioning operation; normal admins cannot remove the last administrator unless a safe recovery policy exists.
- **Migration preservation:** unscoped legacy rows remain intact and inaccessible; downgrade does not silently discard data.
- **Book compatibility:** valid existing Book/document flows continue; only the documented fail-closed security gaps change.
- **Permission meaning:** `organization.manage_roles` manages assignment of LP-defined roles, not role/permission catalog mutation.
- **Student exclusion:** no Student group, role, membership, enrollment, or learner API appears in Phase A.

## 4. Implementation order and review gates

1. Commit canonical design and adversarial review documentation.
2. Commit roadmap and ledger reconciliation separately.
3. Implement principal/organization/membership/group/role/permission persistence and migration in small source increments.
4. Implement authorization service/dependency and negative tests.
5. Apply organization scope to Course and Learning Resource service/repository paths and test.
6. Enforce Course–Resource same-org constraints and permission matrix and test.
7. Harden legacy document fail-closed behavior with regression tests.
8. Correct migration-chain validation and run migration rehearsal.
9. Review each commit against this design; only then perform integrated Phase A verification.

## 5. Evidence limitations

This review is based on remote source inspection at the stated branch baseline. It is not a runtime test report. The consumer audit for `CourseRow.owner_id` must be completed before deciding whether the column is removed. Actual development database and upload-store contents were not available in this review; no data inventory or backfill is claimed.

**Tests executed by this review:** None.  
**Required next evidence:** Complete owner_id consumer audit; implement and test each bounded increment; execute PostgreSQL migration rehearsal and focused authorization regression suite on the exact resulting commits.
