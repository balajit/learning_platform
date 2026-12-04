# Phase A — Last Administrator Protection Implementation Review

**Date:** 2026-12-04  
**Repository:** `balajit/learning_platform`  
**Branch:** `feat/learning_resource_design`  
**Status:** Implementation authored; runtime validation pending  
**Decision authority:** Owner approval recorded in the canonical organization authorization design and recommendation ledger.

## 1. Scope

This increment implements the owner-approved invariant that every active organization must retain at least one active principal with effective `organization.manage_members` permission after a committed administrative demotion.

The Organization Administrator catalog mapping is also confirmed as owner-approved: all 15 LP-defined permissions. The Instructor mapping remains the approved 12-permission mapping and excludes all three organization-management permissions. No catalog migration change was required because `lp021_authorization_catalog.py` already seeds the approved mappings.

No first-administrator bootstrap operation was added. Organization creation still provisions empty `Admins` and `Instructors` groups; it does not add a principal to either group. The trusted bootstrap contract remains separately defined in the canonical design and must not be exposed as a member-facing operation.

## 2. Source inspected

- `src/learning_platform/infrastructure/persistence/repositories/group_authorization.py`
- `src/learning_platform/infrastructure/persistence/repositories/organization.py`
- `src/learning_platform/infrastructure/persistence/models/group.py`
- `src/learning_platform/infrastructure/persistence/models/organization.py`
- `src/learning_platform/infrastructure/persistence/models/authorization_catalog.py`
- `alembic.lp/versions/lp021_authorization_catalog.py`
- `alembic.lp/versions/lp023_role_assignments.py`
- `tests/unit/test_lp_group_authorization.py`
- `tests/unit/test_lp_organization_membership.py`
- `pyproject.toml` for test markers and PostgreSQL test conventions.

## 3. Implementation

### 3.1 Effective administrator calculation

Added `repositories/organization_admin_guard.py`:

- Uses the permission key `organization.manage_members`, not a role display name or membership in the specially named `Admins` group.
- Counts distinct active principals, not grant rows.
- Includes active direct member-role assignments and active group-role assignments reached through active group membership.
- Requires active organization membership and an active principal.
- Raises `LastAdministratorError` if no effective administrator remains.

This preserves additive grants: a principal who has both direct and group-derived administrator grants remains an administrator when only one grant is revoked.

### 3.2 Serialization and guarded mutations

All relevant organization authorization mutations use the same `lp_organization` row lock:

- Add/remove group membership.
- Assign roles to groups and direct members.
- Revoke group and direct member roles.
- Change organization membership status.
- Organization status transitions already lock the organization row; reactivation now requires an active administrator to exist.

The demotion paths flush the proposed state, evaluate the invariant in the same transaction, and restore the prior row state before raising if the invariant would be broken. Additive grant operations take the same organization lock so grant/demotion races serialize consistently.

### 3.3 Application service boundary

Added `services/organization_authorization_service.py`. Its administrative demotion operations run inside an operation-level savepoint. The outer unit-of-work remains owned by the caller. Repository checks remain in place as defense in depth for internal callers that do not use the service façade.

The service assumes the caller has already performed the required authorization check. It does not make caller-supplied principal IDs or role names authoritative and does not introduce HTTP routes.

## 4. Tests authored

### Unit tests

Extended `tests/unit/test_lp_group_authorization.py` to cover:

- Reject removing the only administrator from the Admins group.
- Reject revoking the only direct Organization Administrator role.
- Reject revoking the Organization Administrator role from a group that contains the only administrator.
- Reject suspending the only administrator's organization membership.
- Allow demotion when another distinct active administrator remains.
- Allow revoking one of multiple grants held by the same principal when another effective administrator grant remains.
- Exercise the operation-level savepoint service façade for rejected demotions.

Updated `tests/unit/test_lp_organization_membership.py` so the membership lifecycle test retains a separate active administrator while suspending/removing a non-administrator.

### PostgreSQL concurrency test

Added `tests/integration/test_lp_last_administrator_concurrency.py`, marked `server`. It creates an isolated temporary schema and uses two concurrent sessions attempting to remove two different administrators. A temporary PostgreSQL trigger adds a bounded delay to force overlap between the updates. Exactly one demotion must succeed, the other must fail with `LastAdministratorError`, and exactly one active administrator must remain.

Run explicitly with an async PostgreSQL URL in `LP_TEST_DATABASE_URL`:

```bash
LP_TEST_DATABASE_URL='postgresql+asyncpg://…' pytest -m server tests/integration/test_lp_last_administrator_concurrency.py
```

The normal project pytest addopts exclude the `server` marker, so this test is not part of the default test selection.

## 5. Adversarial review and limitations

- The common organization lock is acquired before reading the affected assignment/membership and retained until the caller's outer transaction completes.
- Grant paths use the same lock, preventing a concurrent grant from racing past a demotion check.
- The invariant is based on effective permission and distinct active principal, so duplicate grant paths do not inflate the administrator count.
- Rejected demotions restore the prior state and the service savepoint rolls back the operation if the domain exception is caught by an outer caller.
- Organization creation intentionally remains without an initial administrator. No bootstrap implementation was added in this increment.
- There is no principal-status mutation method in the inspected principal repository. If global principal suspension/deactivation is introduced, it must acquire the organization locks for every affected organization and apply the same invariant before changing principal status.
- Direct ad hoc ORM writes that bypass the repository/service boundary are not prevented by a database trigger. Production mutation paths must use these repository/service operations; if raw SQL administration is in scope later, add a database-level enforcement strategy.
- SQLite tests can validate the invariant logic but cannot prove PostgreSQL row-lock behavior. The dedicated PostgreSQL concurrency test must run before this finding is closed.

## 6. Validation status

**Executed by ChatGPT:** None. The GitHub source was inspected and code/tests were authored remotely; no Python test command, migration, or database test was executed in this environment.

**Required from Luna:**

1. Run focused unit tests:
   ```bash
   pytest tests/unit/test_lp_group_authorization.py tests/unit/test_lp_organization_membership.py
   ```
2. Run lint/type checks on changed source and tests:
   ```bash
   ruff check src/learning_platform/infrastructure/persistence/repositories/organization_admin_guard.py src/learning_platform/infrastructure/persistence/repositories/group_authorization.py src/learning_platform/infrastructure/persistence/repositories/organization.py src/learning_platform/services/organization_authorization_service.py tests/unit/test_lp_group_authorization.py tests/unit/test_lp_organization_membership.py tests/integration/test_lp_last_administrator_concurrency.py
   ```
3. Run the PostgreSQL concurrency test using `LP_TEST_DATABASE_URL` and `pytest -m server`.
4. Report exact commands, environment/database version, commit SHA, pass/fail/skip outcomes, and any failure trace.

Until these results are reported, PA-12 remains implementation-authored but runtime-unverified. Phase A's other findings and Phase B remain outside this increment.


## 7. Subsequent runtime validation and certification reconciliation — 2026-12-04

This section supersedes the runtime-pending statements above for the implementation present at tested HEAD `a72a4259ff1297168e35ff9aebacebae31123982`; the earlier static-review observations remain historical.

**Luna-reported validation:**
- The documented focused Phase A Ruff command passed: all checks passed.
- The documented focused Phase A pytest population passed: `102 passed, 1 warning in 29.14s`, at exact HEAD `a72a4259ff1297168e35ff9aebacebae31123982`, with a clean working tree. The suite includes the group authorization and organization membership unit tests described above.
- The separate PostgreSQL concurrency command `pytest -m server tests/integration/test_lp_last_administrator_concurrency.py` was reported as `1 passed in 1.14s` against the Docker PostgreSQL test instance. The execution note did not record the exact SHA; treat it as separate supporting evidence, not part of the 102-test run.
- PostgreSQL migration cycle evidence is recorded in `docs/chatgpt/validation/learning_platform_phaseA_implementation_status_20261204.md`.

**Bootstrap disposition:** No in-repository first-administrator bootstrap operation was added. This is treated as an explicit boundary: initial administrator provisioning is a trusted external operational responsibility, not a member-facing LP API and not an automatic action on organization creation. The organization must be provisioned with an active administrator before use. The external provisioning mechanism itself was not evidenced in this repository review.

**Residual limitations:** There is no global principal-status mutation method in the inspected repository; any future such operation must lock every affected organization and preserve the invariant. Direct ad hoc ORM/raw SQL writes can bypass repository-level enforcement and remain outside the supported mutation boundary. These are documented constraints, not claims of database-trigger enforcement.

**Review reconciliation:** The effective-permission invariant, organization-row serialization, guarded repository mutations, savepoint service boundary, and PostgreSQL concurrent-demotion test support closure of the last-administrator protection finding for the current supported mutation paths. The Phase A certification record retains the external bootstrap prerequisite and does not authorize merge, deployment, or production migration.
