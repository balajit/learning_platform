# Increment A — Organization Authorization Validation Record

**Branch:** `eat/learning_resource_design`  
**Source/test commits:**
- `1b047ec949bfcb5dd3110c2ca70bf97933c67d85` — organization identity, schema, authorization foundation
- `9f0d7e9978e475317d464fea62af45fb1b01ba86` — collaborative Resource and organization administration APIs
- `f0fafb8d7abc89e4ca62ea2dc7ebf3e17f7ab056` — close multi-permission dependency and admin lifecycle gaps
- `c5b4de73d3c6f9efd31a060f91167ba1e226d04a` — scope legacy Course listing compatibility and strengthen authorization/migration tests
- `809c87e0560ec1169ce7d256359a0a0597b73982` — record Resource metadata updater provenance
- `e2179f64bb4677e3f1fe0022fcb3e05589ba31ad` — align API and persistence tests with organization scope

**Documentation-only commits:** `9566100d5b3df183b4faf8ead2795fbfbf8b43f4`, `4cc27e537ad46af727b1e1d202a6e5fe6c788268`, `454612631ba7dfb56f5944baf3e00db74737aab4`, `8bfd2031bcf22e5ca4ee48af8058a6604030452e`

**Code validation baseline:** `66426424972b2a2b606daad14becb2125be3edc1` (latest source/test commit; subsequent commits update this validation record only).  
**Status:** Source changes committed; runtime validation pending. This is not a certification.

## Changes included

- Canonical LP principal and exact external identity mapping by issuer + subject.
- Organization and membership persistence; active/inactive status.
- Organization groups, platform roles, permission catalog, group and direct role assignments.
- Trusted bootstrap with Admins and Instructors groups; no Student concepts.
- Per-request persisted authorization resolver and organization selector header.
- Course listing and Learning Resource metadata APIs scoped to organization.
- Course–Resource association add/list/update/remove API with permission checks.
- Same-organization service checks and composite database foreign keys.
- Membership/group/role administration endpoints, including last-active-admin protection and membership reactivation.
- Nullable organization scope for existing Course/Resource/association rows; no backfill or inferred ownership.
- Fail-closed behavior for missing legacy document owner metadata; document API tests now use explicit issuer/subject identities.
- Resource metadata updates persist `updated_by_principal_id`; Course subject-list compatibility query requires organization scope.
- Updated migration chain/rehearsal expectations and new authorization/negative-path tests.
- New design, implementation plan, adversarial review, and supersession notes for historical Phase 2 documents.

## Validation evidence

| Validation | Result | Evidence |
|---|---|---|
| Branch creation | PASS | `eat/learning_resource_design` created from `feat/learning_resource_design` at `8a5ed5087cc21c6483c65981cb2e0b57cd4d7d27`. |
| Commit ancestry | PASS | Branch is ahead of the source branch; implementation commits preserve parent history. |
| Diff scope | PASS | GitHub compare confirms 36 changed files, confined to Learning Platform source, migrations, tests, and documentation. |
| Unit tests | NOT RUN | No local checkout/test runtime was available in this session. |
| Ruff | NOT RUN | No local checkout/test runtime was available in this session. |
| Mypy | NOT RUN | No local checkout/test runtime was available in this session. |
| SQLite migration rehearsal | NOT RUN | lp019 rehearsal assertions were added/updated but not executed. |
| PostgreSQL migration round trip | NOT RUN | Not executed. |
| Live OIDC/provider flows | NOT RUN | No provider credentials/runtime were available. |
| GitHub checks | NOT AVAILABLE | Latest commit reports zero status checks and zero check runs; no `.github/workflows` files are present on the branch. |

## Required execution before acceptance

Run from the repository checkout:

```bash
ruff check src tests
mypy src/learning_platform
pytest -q \
  tests/unit/test_organization_authorization.py \
  tests/unit/test_learning_resource_persistence.py \
  tests/unit/test_learning_resource_negative_paths.py \
  tests/unit/test_api.py \
  tests/unit/test_lp_migration_chain.py \
  tests/unit/test_lp017_migration_rehearsal.py
```

Then execute the repository's PostgreSQL migration upgrade → downgrade to lp018 → upgrade to head rehearsal against a disposable development database. Record exact commands, DB version, commit SHA, test counts, skips, and failures.

## Residual risks and boundaries

1. `lp_courses.owner_id` remains untouched and non-authoritative. Complete consumer inventory before removal.
2. Existing document owner fields and upload markers remain subject-only. Missing owner metadata is denied, but issuer-collision safety is not complete until Increment B introduces issuer-safe canonical principal provenance and Resource-parented document lifecycle.
3. Legacy Course, Learning Resource, and association rows remain organization-unscoped and unavailable to organization-scoped APIs until separately adjudicated. No ownership inference or data backfill was performed.
4. Increment B (source upload, processing, reprocessing, publication/revision lifecycle) remains unimplemented and unauthorized by this Increment A approval.
5. Course–Resource association removal remains a hard delete and does not retain the removing actor/history; this is recorded as an audit limitation in the adversarial review.
6. No host repository changes, merge, or deployment were performed.
