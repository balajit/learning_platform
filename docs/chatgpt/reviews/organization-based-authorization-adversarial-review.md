# Increment A — Organization Authorization Adversarial Review

**Review status:** Design challenge completed; implementation verification pending  
**Design:** `docs/chatgpt/designs/organization-based-authorization-design.md`  
**Branch:** `eat/learning_resource_design`

## Findings

| ID | Severity | Finding | Required control / disposition |
|---|---|---|---|
| ORG-01 | Critical | Bare-subject identity can collide across issuers. | Canonical principal UUID plus unique external `(issuer, subject)`; no email merge. |
| ORG-02 | Critical | Session JSON roles/permissions can become stale and are not an authorization source. | Resolve membership and permissions from LP persistence on every protected request. |
| ORG-03 | Critical | Organization selection alone must not grant access. | Require active membership and persisted permission for the selected organization. |
| ORG-04 | High | Group membership or role assignment could cross organization boundaries. | Store organization scope on group-membership and enforce composite FKs to both group and membership. |
| ORG-05 | High | Course–Resource association could connect objects from different organizations. | Check both objects in service and use composite FKs over object ID + organization ID. |
| ORG-06 | High | Creator-based ownership would prevent collaboration and incorrectly couple lifecycle to one person. | Organization owns Resource; creator principal is provenance only. |
| ORG-07 | High | Legacy rows have no trustworthy organization. | Leave scope NULL; no inference/backfill; org-scoped queries exclude them. |
| ORG-08 | High | Missing legacy document owner markers currently allow access. | Change missing marker/document owner from allow to deny; retain Book-specific routes. |
| ORG-09 | High residual | Existing document owner fields/markers are subject-only and cannot prove issuer. | Do not claim full document authorization; carry forward as Increment B requirement. |
| ORG-10 | Medium | Course.owner_id semantics/consumers are not fully proven. | Retain unchanged and non-authoritative; complete consumer audit before removal. |
| ORG-11 | Medium | Direct and group roles need consistent additive semantics. | Compute union of role IDs and permission keys; no deny semantics. |
| ORG-12 | Medium | Membership revocation must not wait for auth-session expiry. | Query active membership on every request; inactive membership is excluded immediately. |
| ORG-13 | Medium | Organization bootstrap could allow self-promotion if publicly exposed. | Provisioning entry point is trusted/internal only; no public organization-create endpoint. |
| ORG-14 | Medium | Student/enrollment semantics could leak into generic authorization. | Explicitly excluded; no Student group/role/enrollment APIs. |
| ORG-15 | High | Removing or deactivating the last active organization administrator can permanently lock out organization administration. | Guard membership deactivation and Admins-group membership removal; require administrator transfer before removing the final admin. |
| ORG-16 | Medium | Group and direct-role assignment operations need retry-safe add/remove behavior. | Make PUT assignments idempotent and provide scoped DELETE operations; do not allow removal of the system administrator role from its group. |
| ORG-17 | High | Collaborative Resource edits must retain the identity of the editor, not only the creator. | Record `updated_by_principal_id` for Resource metadata updates; source/document/revision actor provenance remains Increment B. |
| ORG-18 | Medium residual | Course–Resource association removal is a hard delete and does not retain the removing actor/history. | Consider append-only association audit events before requiring full historical attribution; this does not change organization authorization but remains an audit limitation. |

## Design challenge notes

- A user-provided organization header is only a selector; it is never proof of membership.
- A profile email is mutable and not a safe account-linking key.
- A global role catalog avoids organizations silently inventing permissions. Custom roles are deferred.
- Deactivation leaves historical assignments intact for audit but removes effective permissions immediately because resolution requires active membership.
- Resource and Course creator identities must not determine collaborative access.
- Composite FKs protect non-null organization-scoped associations. Legacy association rows with NULL scope are quarantined; application writes must always set scope. A separate data adjudication is required before assigning any legacy association.
- A Resource's legacy document attachment still carries owner_sub coupling. That coupling is not expanded into an authorization rule; document-parentage/reprocessing changes remain Increment B.
- Missing legacy owner metadata is denied. Existing subject-only owner markers remain a residual issuer-collision risk until issuer-safe Resource/document provenance exists.

## Verification gates still required

1. Inspect final diff against approved scope.
2. Execute type/lint/unit tests and test negative authorization paths.
3. Execute SQLite migration rehearsal and PostgreSQL migration round trip.
4. Confirm migration preserves all legacy rows and does not populate organization IDs.
5. Verify all API routes requiring organization access use permission dependencies, including Learning Resource metadata and Course–Resource association routes.
6. Verify the last-active-administrator guard and direct/group role revocation paths.
7. Verify Resource metadata updates persist the acting canonical principal. Record the association-removal audit limitation separately.
6. Audit all callers of Course.owner_id, owner_sub, and new organization-scoped methods.
7. Verify no host repository/schema changes, no Student concepts, and no Increment B lifecycle changes.

No finding is marked verified closed solely because source code was authored. Runtime and test evidence remains pending.
