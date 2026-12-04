# Phase A A1–A3 Persistence Review Delta

**Date:** 2026-12-04  
**Branch:** `feat/learning_resource_design`  
**Reviewed HEAD:** `e7e44a389423aa95263fb0af1747d721228d3b93`  
**Review type:** Read-only static follow-up  
**Runtime validation:** Not executed.

## 1. Scope

This delta supersedes only the remediation statuses in the earlier review `learning_platform_phaseA_a1_a3_persistence_review_20261204.md`. It does not erase the original findings or certify A1–A3.

Inspected the role-assignment model/repository, organization model/repository, migrations `lp025` and `lp026`, migration-chain/rehearsal assertions, and focused group-authorization tests.

## 2. Remediation dispositions

### A3-R1 — Role revocation deletes assignment evidence

**Status: RESOLVED BY STATIC INSPECTION.**

- `GroupRoleAssignmentRow` and `MemberRoleAssignmentRow` now have active/revoked state, revoker principal, and revocation timestamp.
- `revoke_group_role` and `revoke_member_role` lock and transition active rows instead of deleting them.
- Reassignment reactivates an existing revoked row and clears the latest revocation fields.
- Effective-permission queries include only active assignments.
- Migration `lp025` adds the fields and constraints.
- Tests assert revocation provenance, immediate permission removal, and reactivation.

Not verified: runtime migration, ORM loading, concurrent race behavior, PostgreSQL locking.

### A3-R2 — Organization status changes do not persist the updating actor

**Status: RESOLVED BY STATIC INSPECTION.**

- `OrganizationRow.updated_by_principal_id` references `lp_principal`.
- `set_organization_status` validates that a supplied actor is an active member of the organization and persists the actor ID.
- Migration `lp026` adds the nullable FK.
- Migration rehearsal asserts the column exists.

Not verified: runtime migration and persistence behavior.

## 3. Remaining findings

### A3-R3 — Last-administrator protection and trusted bootstrap

**Severity:** High  
**Status:** OPEN — OWNER DESIGN GATE.

Canonical design Section 12 now proposes:
- Lock the organization row for admin-affecting state changes.
- In one transaction, enforce that at least one active principal retains `organization.manage_members` after mutation.
- Apply to membership suspension/removal, group removal, group-role revocation, and direct-role revocation.
- Bootstrap the first administrator only through a trusted provisioning path, after resolving an exact issuer+subject identity to an active LP principal, and only when the organization has no active administrators.
- Do not expose the bootstrap bypass through ordinary member APIs.

The proposal requires owner approval before implementation.

### A3-R4 — Organization Administrator permission mapping

**Status:** OWNER CONFIRMATION REQUIRED.

The Instructor mapping is approved and remains exactly 12 permissions, excluding the three organization-management permissions. The current migration seeds Organization Administrator with all 15 catalog permissions; this mapping was proposed but not separately confirmed.

### A3-R5 — Runtime verification

**Severity:** High  
**Status:** OPEN.

No tests or migrations were executed by ChatGPT. The migration chain currently targets `lp026`; PostgreSQL upgrade/downgrade/re-upgrade and focused unit/integration tests remain unverified.

## 4. Conclusion

A3-R1 and A3-R2 are statically remediated. A3 is not closed because A3-R3 and A3-R4 remain open and A3-R5 has no runtime evidence. Do not expose administrative APIs or begin A4 request enforcement until the last-administrator design is approved and implemented, and the role-matrix decision is settled.
