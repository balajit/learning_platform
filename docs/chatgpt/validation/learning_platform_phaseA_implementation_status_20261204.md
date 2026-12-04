# Learning Platform Phase A — implementation status

**Date:** 2026-12-04  
**Repository:** `balajit/learning_platform`  
**Branch:** `feat/learning_resource_design`  
**Reviewed HEAD before this status document:** `1de204d54527839b5eaf1716fb7892ea112f4e64`  
**Status:** Implementation substantially advanced; not yet certified complete.

This status supplements the approved Phase A design and staged implementation plan. It does not supersede their invariants or turn static inspection into test evidence.

## 1. Implementation delivered

### A4 — current-state authorization and request enforcement

- Course and Learning Resource HTTP operations resolve the provider-neutral authenticated principal and pass exact issuer+subject to their application services.
- Application services resolve the LP principal from persisted external identity and call current effective-permission resolution for the selected organization.
- Effective permissions require an active principal, active organization, and active organization membership, and union active direct/group role grants. Session role/permission claims are not used by these services.
- Authorization persistence failures are translated to service-unavailable responses by the Course and Learning Resource routes.
- Added API regression coverage for authorization-store outage fail-closed behavior.

Relevant implementation: `OrganizationAuthorizationService`, `GroupAuthorizationRepository.effective_permissions`, `CourseService`, `LearningResourceService`, and the organization-scoped route modules.

### A5 — organization-owned Course and Learning Resource

- Added nullable organization scope to Course and Learning Resource persistence. Nullable values preserve unadjudicated legacy rows; organization-scoped repository methods do not return those rows.
- Course create/list/get/update require `course.create`, `course.view`, or `course.update` and scope all repository operations by organization.
- Learning Resource create/list/get/metadata update require `learning_resource.create`, `learning_resource.view`, or `learning_resource.update` and scope all repository operations by organization.
- Creator principal is recorded as provenance. Authorized collaborators are not restricted by the creator's subject.
- Added a collaboration/isolation test for Learning Resources and Course organization-isolation tests.
- Successful Course and Learning Resource mutations now commit in the route transaction boundary. The session dependency itself does not auto-commit.
- Removed unscoped Learning Resource lifecycle wrappers from the application service; the document attachment/revision persistence operations remain internal repository compatibility operations for the deferred lifecycle work.

**Course owner field disposition:** The owner decided to remove `lp_courses.owner_id`. The application consumer audit found no read/write use in Course, Learning Resource, document, Book, service, repository, or API paths. The field was not an authorization predicate. Migration `lp029` removes it from the current schema; no replacement creator field is introduced. The historical `lp001` migration remains unchanged to preserve migration history.

### A6 — Course–Resource association integrity

- Added organization scope and actor-principal provenance to association persistence.
- Migration `lp028` adds composite foreign keys from the association to both Course and Learning Resource organization keys. Legacy NULL-scoped associations remain unmodified and are excluded from scoped operations.
- Application service checks:
  - list: `course.view`;
  - add: both `learning_resource.attach_to_course` and `course.manage_resources`;
  - update/remove: `course.manage_resources`.
- Added Course association list/add/update/remove API operations under the explicit organization/Course path.
- Association update distinguishes omitted fields from explicit NULL. Nullable `position` and `notes` can be cleared; `source_role` cannot be set to NULL and is validated against the enum.
- Mutation routes commit explicitly.
- Added tests for the permission matrix, duplicate association, cross-organization composite-FK rejection, nullable metadata clearing, and mutation transaction commits.

### A7 — legacy document fail-closed corrections

- Missing or malformed upload owner markers, symlinked owner markers, malformed authenticated subjects, missing persisted rows, missing persisted owner evidence, and owner mismatch now deny access.
- Persisted-document authorization occurs before cache reads in the protected read/enrichment paths. An upload that has not yet produced a persisted row is accepted only through the explicit upload-marker path.
- Valid existing owner-matched Book/document behavior is retained; no Resource-parented upload or processing path was added.

Relevant tests include `test_document_ownership_authorization.py` and the existing API regression suite.

### A8 — migration and legacy preservation

- `lp027` adds nullable organization scope to Courses and Learning Resources.
- `lp028` adds nullable organization scope and actor provenance to Course–Resource associations, with same-organization composite foreign keys.
- Migration `lp029` removes the obsolete Course `owner_id` column; the migration-chain assertion now expects the single head `lp029`.
- The SQLite Alembic rehearsal seeds legacy Course, Learning Resource, and association rows at `lp026`; verifies `lp027/lp028` preserve the Course `owner_id` values and legacy Resource/association rows; then verifies `lp029` removes `owner_id`. Downgrade restores the nullable column shape but not its values, and re-upgrade removes it again.

## 2. Logical commit groups

The implementation was pushed as small commits rather than one aggregate change. Key commits after the earlier A5/A6 baseline include:

- Course/Resource route authorization and transaction boundary: `dba2da42`, `4dacd78a`, `d7d86a7e`.
- Legacy document ownership hardening: `cf81a639`, `855ad77b`, `92eea5cb`.
- Organization-scoped association service and API: `21939dc2`, `64d77a52`, `af6f2bcb`, `2fd23c97`.
- Compatibility fixture updates and nullable association patch tests: `2581c235`, `e54a0da6`, `a53db952`, `29f06cd4`, `bbdfe98c`, `ca374426`, `16111aaa`, `ee569c2a`.
- Migration legacy Resource/association preservation rehearsal: `436c658d`, `fb36a4f0`, `71ebba23`.
- Authorized Resource revision read APIs and tests: `59b2e9f2`, `930df607`, `dcb005fd`.
- Removal of unscoped Resource lifecycle service wrappers: `0b0bb88a`.
- Course organization isolation and authorization-store outage tests: `2b614589`, `82352bc9`, `1de204d5`.

## 3. Verification status

**Earlier Phase A focused result (historical):** Luna reported Ruff passing and `102 passed, 1 warning` against `f0de6f27d878befc63c154c62447c6e1585dcd3a`. This predates the `lp029`/`CourseRow.owner_id` removal and must not be represented as an exact-current-HEAD result.

**Owner-removal regression result:** After the `lp029` implementation at `53fb394`, Luna corrected the ORM metadata expectations and reported Ruff passing and `48 passed, 1 warning` in `16.62s`. The run covered `tests/unit/test_orm_models.py`, the migration-chain and migration-rehearsal tests, and Learning Resource persistence tests. The warning was the existing FastMCP import fallback warning. The test correction and evidence documentation were committed in `a72a425`. The exact Ruff/pytest command lines were not included in the report.

For a final exact-HEAD Phase A regression run, include `tests/unit/test_orm_models.py` in the following focused commands:

```bash
ruff check \
  src/learning_platform/api/routes/courses.py \
  src/learning_platform/api/routes/learning_resources.py \
  src/learning_platform/services/course_service.py \
  src/learning_platform/services/learning_resource_service.py \
  src/learning_platform/services/course_learning_resource_service.py \
  src/learning_platform/infrastructure/persistence/repositories/course_learning_resource.py \
  tests/unit/test_course_organization_scope.py \
  tests/unit/test_document_ownership_authorization.py \
  tests/unit/test_learning_resource_authorized_reads.py \
  tests/unit/test_learning_resource_negative_paths.py \
  tests/unit/test_learning_resource_persistence.py \
  tests/unit/test_lp017_migration_rehearsal.py \
  tests/unit/test_lp_migration_chain.py \
  tests/unit/test_orm_models.py \
  tests/unit/test_organization_scoped_api_transactions.py

pytest -q \
  tests/unit/test_lp_authorization_catalog.py \
  tests/unit/test_lp_group_authorization.py \
  tests/unit/test_lp_organization_membership.py \
  tests/unit/test_course_organization_scope.py \
  tests/unit/test_document_ownership_authorization.py \
  tests/unit/test_learning_resource_authorized_reads.py \
  tests/unit/test_learning_resource_domain.py \
  tests/unit/test_learning_resource_negative_paths.py \
  tests/unit/test_learning_resource_persistence.py \
  tests/unit/test_lp_migration_chain.py \
  tests/unit/test_lp017_migration_rehearsal.py \
  tests/unit/test_orm_models.py \
  tests/unit/test_organization_scoped_api_transactions.py \
  tests/unit/test_api.py
```

The SQLite migration rehearsal is not a substitute for PostgreSQL migration validation. **PostgreSQL validation completed** against PostgreSQL 16.15 in Docker using the isolated database `lp_migration_evidence_20261204` on `localhost:5433`, at local HEAD `53fb394`. The evidence sequence was:

```text
DATABASE_URL=postgresql+asyncpg://postgres_user:***@localhost:5433/lp_migration_evidence_20261204 \
  .venv/bin/alembic -c alembic.lp.ini upgrade lp026
-- Seeded one legacy Course (owner_id=42), Learning Resource, and Course–Resource association.
DATABASE_URL=... .venv/bin/alembic -c alembic.lp.ini upgrade head
-- lp026 -> lp027 -> lp028 -> lp029 succeeded; version lp029.
DATABASE_URL=... .venv/bin/alembic -c alembic.lp.ini downgrade lp026
-- lp029 -> lp028 -> lp027 -> lp026 succeeded; version lp026.
DATABASE_URL=... .venv/bin/alembic -c alembic.lp.ini upgrade head
-- lp026 -> lp027 -> lp028 -> lp029 succeeded; version lp029.
```

At `lp029`, `lp_courses.owner_id` was absent; the `organization_id` columns and three organization indexes were present, and the seeded Learning Resource and association remained. At `lp026` after downgrade, `owner_id` was restored as nullable, organization/provenance columns were removed, the seeded Learning Resource and association remained, and the original `owner_id=42` value was not recoverable by design. Final re-upgrade returned the database to `lp029` successfully.

## 4. Remaining gates before Phase A certification

1. **Luna execution:** **PARTIALLY VALIDATED** — the owner-removal regression subset passed (`48 passed, 1 warning`) and Ruff passed, based on the working tree at `53fb394` with the ORM test correction subsequently committed as `a72a425`. The earlier `102 passed` result was against `f0de6f2`, not the current branch. A complete focused Phase A run against exact HEAD `a72a425` remains required before certification.
2. **PostgreSQL migration evidence:** **PASSED** — PostgreSQL 16.15 Docker validation completed on isolated database `lp_migration_evidence_20261204` at local HEAD `53fb394`. The complete `lp027/lp028/lp029` upgrade, downgrade to `lp026`, re-upgrade to `lp029`, schema transitions, and legacy Learning Resource/association preservation were verified. `lp029` downgrade restored nullable `owner_id`, but the pre-upgrade value was not recoverable after the destructive upgrade, as documented.
3. **Course owner compatibility decision:** **RESOLVED — OWNER DECISION.** Remove `lp_courses.owner_id`; organization ownership is represented exclusively by `organization_id`, and authorization remains role/permission based. No creator replacement field is added.
4. **Broader integrated acceptance:** **PARTIAL / EXACT-HEAD RUN OUTSTANDING** — the earlier `102 passed` report provides historical evidence for the pre-`lp029` state. The later `48 passed` run validates the owner-removal ORM/migration/persistence subset. Do not infer that all authorization, Course/Resource API, association transaction, and legacy-document regression tests were rerun against `a72a425`; obtain the exact-HEAD focused Phase A run before certification.
5. **No Phase B work:** Resource-parented source upload, processing/reprocessing orchestration, publication, and ResourceRevision writes remain out of scope. Revision read APIs are authorization-protected and do not implement publication.

Phase A must not be marked complete until these gates have evidence. No merge, deployment, or production data migration was performed.
