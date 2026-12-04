# Learning Resource Phase 2 — Stage 0 Delta Certification

**Delta date:** 2026-12-03  
**Historical report preserved:** `docs/chatgpt/reviews/learning_resource_phase2_stage0_readiness.md`  
**Branch:** `feat/learning_resource_design`  
**Current commit:** `55d1b104021037f6f73310853f07683771f7ad27`  
**Result:** **NOT CERTIFIED**  
**Scope:** Delta only. This document does not rewrite or supersede the original Stage 0 report's historical conclusions.

## 1. Purpose and comparison basis

This delta re-certifies Stage 0 against the updated:

- `docs/chatgpt/designs/learning_resource_phase2_auth_integration_design.md`, including the 2026-12-04 architecture correction;
- `docs/chatgpt/designs/learning_platform_authentication_architecture.md`;
- `docs/chatgpt/implementation/learning_resource_phase2_staged_implementation_plan.md`, including its revised execution contract.

The original report remains the historical record of the earlier assumptions, evidence boundary, and `NOT CERTIFIED` result. This delta records only changed contracts, changed findings, and their effect on readiness.

## 2. Current baseline checks

| Check | Result |
|---|---|
| Branch | `feat/learning_resource_design` |
| Current commit | `55d1b104021037f6f73310853f07683771f7ad27` |
| Working tree | Clean at inspection |
| Alembic graph | `lp013 -> lp014 -> lp015 -> lp016 -> lp017`; single head `lp017` |
| Production code/schema changes during delta | None |
| Host repository/runtime inspection | Still unavailable in the authorized workspace |

## 3. Changed architecture conclusions

### 3.1 Course identity mapping — blocker redefined, not removed

The updated architecture settles the ownership boundary:

- LP generates and owns the LP Course UUID.
- The host owns the relationship between its integer Course ID and the LP Course UUID.
- The host persists that mapping durably, uniquely, idempotently, and with retry/partial-failure recovery.
- LP must not persist host Course IDs, import host Course models, query host Course tables, or derive an LP UUID from a host integer.
- Host authorization for host-Course-scoped actions occurs before invoking LP.

This resolves the prior design ambiguity about where the mapping belongs. It does **not** certify the mapping implementation: the host repository and provisioning path remain unavailable, and the LP source still has no evidence of the host-managed mapping contract. Stage 2/3 host integration remains blocked on host evidence and coordinated implementation.

### 3.2 Authentication — contract is now explicit

The updated authentication architecture settles a provider-neutral LP boundary:

- LP receives a configured `PrincipalResolver` at application composition time.
- The normalized identity is `(issuer, subject)`, not subject alone and not a host integer ID.
- Host adapters validate credentials and active sessions; standalone deployments provide another trusted adapter.
- Missing resolver configuration fails closed.
- LP must not decode tokens itself as a fallback, import host auth/session/database modules, or create a second identity subsystem.
- Roles and permissions are trusted adapter context, not raw JWT claims.

The current LP source still has `api.auth.decode_token()` and `get_current_user()` as a local HS256/JWT dependency, and `create_app()` has no resolver configuration. The architecture is clearer, but the implementation gap is now a confirmed Stage 1 finding rather than an unresolved design question.

### 3.3 Ownership identity — stronger target contract

The updated contract rejects subject-only ownership across multiple issuers. User-owned protected records must persist issuer plus subject, or an equivalent collision-safe principal key. System-owned resources require explicit owner kind/service identity rather than NULL or a sentinel user.

The current LP schema remains subject-only in the inspected surfaces:

- `lp_documents.owner_sub` is nullable;
- upload markers contain only `.owner_sub`;
- `lp_learning_resource.owner_sub`, `created_by_sub`, and association actor fields contain no issuer counterpart;
- `CourseRow.owner_id` remains nullable and is not a host mapping.

The updated plan also requires inspection of all development databases and fixtures before non-null or cleanup changes. The earlier empty isolated database count is therefore insufficient for Stage 0 data certification.

### 3.4 LP independence and host boundary

The updated documents explicitly prohibit LP host-schema dependencies. This confirms that the needed Course mapping and host authorization changes belong at the host composition/integration boundary, not in LP ORM foreign keys or host-table queries. The original report's recommendation to resolve the mapping remains valid, but its implementation location is now settled.

### 3.5 Publication and lifecycle

The updated architecture does not resolve the publication transaction choice. The required invariant remains: ResourceRevision is created only after successful canonical snapshot publication and pins the exact document/run/snapshot tuple. The current code still has an internal `record_published_snapshot()` service method with no inspected production caller. Atomic transaction integration versus durable outbox/reconciliation remains an implementation decision requiring evidence and authorization.

## 4. Delta to the blocking-decision matrix

| Decision | Historical status | Delta status | Effect |
|---|---|---|---|
| Host Course ↔ LP Course mapping | Unresolved ownership/source of truth | **Boundary resolved; implementation/evidence unresolved** | Host owns durable mapping; LP must remain independent. Host inspection and coordinated integration are still required. |
| Legacy ownership coverage | Unresolved | **Unresolved, with stricter target identity** | Inventory all development databases/fixtures; subject-only and NULL ownership cannot be assumed safe. |
| Resource replacement behavior | Design recommendation | **Unchanged** | Confirm retain-last-published-versus-unavailable behavior before lifecycle implementation. |
| Snapshot publication transaction/outbox | Unresolved | **Unchanged** | No production LR publication caller or recovery mechanism was evidenced. |
| Legacy route sunset | Unresolved | **Unchanged** | Host/consumer inventory and deprecation window remain required. |
| Course read policy | Unresolved | **Boundary clarified** | Host authorizes host Course actions; LP owns standalone LP Course policy. Learner read behavior remains a policy decision. |
| Cross-owner sharing | Deferred/default assumption | **Boundary clarified** | No sharing is implied; LP policy must explicitly enforce the approved v1 behavior. |
| Mounted path normalization | Unresolved | **Unchanged** | Host mount code is still unavailable; external route composition remains uncertified. |

## 5. Updated findings

| ID | Severity | Delta finding | Required next action |
|---|---|---|---|
| LR2-S0-D01 | High | Provider-neutral resolver and issuer+subject identity are now normative, but current LP authentication remains local JWT decoding with no resolver injection. | Stage 1 must implement the LP resolver core and a host adapter at the host composition boundary; no LP-local fallback. |
| LR2-S0-D02 | High | Host-managed Course mapping is now the approved boundary, but host provisioning/idempotency/recovery cannot be inspected or certified. | Inspect the host repository/runtime and coordinate the host mapping implementation; do not add host IDs to LP schema. |
| LR2-S0-D03 | High | Current ownership fields do not meet the issuer+subject/non-null protected-resource target. | Inventory every development database and fixture, identify system-owned records, then propose bounded schema/data remediation. |
| LR2-S0-D04 | High | ResourceRevision publication remains disconnected from canonical snapshot publication. | Select and authorize atomic transaction integration or a durable outbox/reconciliation path. |
| LR2-S0-D05 | Medium | Route composition, host-to-LP trust boundary, and first-party clients remain unverified. | Inspect host mount/callers and define compatibility-tested external paths before API rollout. |
| LR2-S0-D06 | Medium | Course read and LP-owned association policy remain incomplete even though host Course authorization ownership is clarified. | Define the LP policy matrix and host delegated-capability contract before Stage 2/3. |

## 6. Revised Stage 0 acceptance reconciliation

| Criterion | Delta status |
|---|---|
| Exact branch/head and current migration graph | VERIFIED |
| Corrected LP-independent Course identity boundary | VERIFIED as design contract; implementation not evidenced |
| Host mapping provisioning/idempotency/recovery | NOT VERIFIED; host repository unavailable |
| Issuer+subject principal and resolver contract | VERIFIED as design contract; current code does not implement it |
| Active-session host semantics and resolver injection path | NOT VERIFIED; host repository/runtime unavailable |
| Ownership issuer/subject coverage across all development data | NOT VERIFIED; only the earlier empty isolated database was queried |
| Snapshot publication to ResourceRevision atomicity/recovery | NOT VERIFIED |
| Route composition and first-party consumers | PARTIAL; LP routes inspected, host/consumer paths unavailable |
| Revised schema/migration necessity | IDENTIFIED, not authorized for implementation by this certification |

## 7. Delta certification decision

**NOT CERTIFIED.** The updated documents successfully resolve important architecture ambiguity: LP owns LP Course identity, the host owns the Course mapping, and authentication uses a configured provider-neutral resolver with issuer+subject identity. Those corrections narrow the implementation target but do not establish the required host evidence, development-data ownership coverage, resolver implementation, publication integration, or route/consumer compatibility.

The original report remains historical evidence and is not rewritten. Stage 1 remains gated pending the user implementation decision and the missing cross-repository/data evidence.

## 8. Commands actually run

```text
git branch --show-current
feat/learning_resource_design

git rev-parse HEAD
55d1b104021037f6f73310853f07683771f7ad27

PYTHONPATH=src .venv/bin/python scripts/check_lp_migrations.py --expected-head lp017
lp_migration_chain=valid head=lp017
```

No pytest suite, migration, database write, source-code change, or host-repository operation was performed during this delta certification.
