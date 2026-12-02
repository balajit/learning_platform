# Content Model — Implementation Plan for Coding Agents

**Date:** 2026-12-01  
**Status:** Proposed; no application code or database migrations changed by this task.  
**Target:** `balajit/learning_platform`

## Governing documents

1. Gap review: `../reviews/content-model-gap-analysis-20261201.md`
2. Requirements: `../designs/content-model-requirements.md`
3. Technical architecture/API/schema: `../architecture/content-model-technical-architecture.md`
4. Persistence governance: `../../adr/ADR-0002-persistence-and-schema-governance.md`
5. Existing Book/StudyPlan decisions: `../designs/book_studyplan_requirements_design.md`

## Ownership contract

- Learning Platform: reusable course content, source documents/revisions, canonical nodes, learning units, objectives, concepts, learning activity definitions, Book and StudyPlan projections.
- Master-it backend: user/student profiles, course enrollment, learner attempts/submissions, grades, progress, mastery state, notes, personalized flashcards and FSRS scheduling.
- LP exposes a backend-to-backend API and authorizes requests locally from caller-supplied protocol credentials; it has no code, runtime, persistence, or authentication dependency on the integrating backend.
- LP course UUID and integrating-system course IDs are distinct. Preserve the deterministic compatibility bridge while adding explicit external mapping metadata.

## Phase 0 — Baseline and data inventory

**Goal:** make current state measurable before schema changes.

Tasks:
- [x] Record the repository-declared Alembic LP head and migration smoke-test baseline using static checks and an ephemeral database; do not assume a physical development database exists.
- [x] Inventory SQLAlchemy persistence metadata and Alembic-defined tables; record persisted row counts as not applicable when no physical database is provided.
- [x] Audit relationship constraints/readers and available test coverage; record live orphan/duplicate counts as not applicable when no physical database is provided.
- [x] Inspect the host integer course ID and LP UUID derivation in source; document the current transform and report persisted row comparison as N/A when no physical database exists.
- [x] Identify all code paths reading/writing legacy JSON relationship fields.
- [x] Inventory `lp_flashcards` in Alembic, the persistence model registry, LP routes, and available host-backend sources; identify any remaining external consumers.
- [x] Inventory existing endpoint response assertions and record regression-test results; distinguish these from live traffic captures.

Acceptance:
- [x] Baseline report committed with row counts/orphan counts marked N/A where no physical database exists, plus source findings and unresolved mappings.
- [x] No persistent data or schema mutation performed by the inventory.

### Execution evidence (2026-12-01) — COMPLETE within authorized scope

- The static migration check passed at `lp009`; an ephemeral SQLite Alembic upgrade applied `lp001` through `lp009`. No physical database is an authoritative data source for this development task.
- SQLAlchemy persistence metadata registers 39 LP ORM tables. The migration-only legacy schemas, including `lp_flashcards`, are recorded in `docs/chatgpt/implementation/content-model-baseline-20261201.md`.
- Persisted row counts and live orphan/duplicate counts are N/A by owner-approved development-environment disposition. The earlier query against the local PostgreSQL fallback endpoint is explicitly excluded as non-authoritative; no writes were performed.
- Static inspection identified active legacy JSON readers/writers and the host course's deterministic integer-to-UUID compatibility mapping. Regression command/results, schema inventory, and the absence of persisted mapping rows are recorded in the baseline report.
- Targeted baseline command: `uv run --no-sync pytest tests/unit/test_lp_migration_chain.py tests/unit/test_api.py tests/unit/test_repositories.py tests/unit/test_orm_models.py tests/unit/test_sequence_builder.py tests/unit/test_book_assembler_boundaries.py tests/unit/test_book_studyplan_integrity.py` — 176 passed, 1 warning.
- Completion verification: `uv run --no-sync ruff check src tests scripts alembic.lp` passed; targeted sibling course-contract tests passed 2 with 16 deselected and 4 warnings; `uv run --no-sync mypy src` failed on pre-existing unrelated repository typing errors and remains tracked separately.
- Existing endpoint assertions are accepted as the compatibility evidence; separate live fixtures are N/A without a physical service/database environment.
- PostgreSQL migration qualification and the absent standalone smoke-test script are deferred to an environment-specific deployment gate, not required for this database-free Phase 0 closure.
- The legacy backend ORM mapping for `lp_flashcards` has no operational source call sites found beyond registration/export, but must be reconciled before the owner-directed column migration is applied.
- No persistent application data or schema was changed; DDL ran only in ephemeral SQLite memory. Phase 0 is complete within authorized scope; Phase 1 has not started.

## Phase 1 — Course identity and ownership boundary

**Goal:** establish the explicit cross-service course contract.

Tasks:
- [x] Add external course namespace and ID mapping to `lp_courses`.
- [x] Preserve the existing deterministic integer-to-UUID course identity; backfill explicit external namespace/ID data without re-keying current LP courses.
- [x] Add stable content-owner subject field where required; retain `owner_id` compatibility.
- [x] Implement create/get/update course and external mapping repository/service.
- [x] Validate course external mapping uniqueness.
- [x] Keep learner enrollment and permissions decisions in the host backend; LP authorizes its own content operations without importing, calling, or querying host-backend code or persistence.
- [x] Document legacy backend learning tables as migration/cleanup work outside this content-model increment.

Acceptance:
- [x] Same external course can be resolved idempotently to one LP UUID.
- [x] Conflicting external mapping returns a validation conflict.
- [x] No student/profile table or learner-state API is introduced in LP.

### Execution evidence (2026-12-01) — VERIFIED

- Added additive Alembic revision `lp010` for nullable `owner_sub`, `external_system`, and `external_course_id` columns plus named uniqueness/index constraints; historical migrations were not edited.
- Extended `CourseRow` with LP ownership and explicit external identity metadata. Added `CourseRepository` for LP-local CRUD/list and external-reference resolution.
- Extended the existing course API with LP-owned create/get/update and external-reference resolution routes. Existing list response behavior remains compatible while exposing additive course metadata.
- Authorization uses the self-contained LP token subject helper and owner checks; no host-backend import, call, persistence query, learner table, or learner-state API was added.
- Preserved the host integration's deterministic integer-to-UUID compatibility bridge in the architecture/plan; no UUID re-keying was introduced.
- Tests added for stable external-reference resolution. Full Phase 1 regression result: 177 passed, 1 warning; repository Ruff passed; static migration check passed at `lp010`; ephemeral SQLite Alembic upgrade passed through `lp010`.
- No downgrade/re-upgrade was run against a persistent database; PostgreSQL qualification remains the previously documented environment-specific deployment gate. The additive migration has a reversible downgrade definition and was statically/upgrade verified.
- Phase 1 acceptance criteria are verified. Phase 2 has not started.

## Phase 2 — Document revision and node reference integrity

**Goal:** version canonical pipeline output without breaking existing processing.

Tasks:
- [ ] Add `lp_document_revisions`.
- [ ] Add `lp_document_nodes` revision-scoped node index.
- [ ] Add nullable `active_revision_id` to `lp_documents`.
- [ ] Update document persistence to stage a revision from successful pipeline output.
- [ ] Add node-index persistence and validation.
- [ ] Publish only after canonical node validation and required downstream artifact checks.
- [ ] Keep the legacy `nodes` JSON and existing document read route during compatibility period.
- [ ] Ensure failed/partial runs do not change the active revision.
- [ ] Add immutable-revision tests and checksum/idempotency tests.

Acceptance:
- [ ] Revision 1 can be created/backfilled for existing documents.
- [ ] Each node ID resolves only inside its revision.
- [ ] Published revision cannot be mutated.
- [ ] Failed run leaves prior active revision unchanged.
- [ ] Existing pipeline tests remain green.

## Phase 3 — Normalize LearningUnit graph

**Goal:** make LearningUnit the canonical pedagogical identity.

Tasks:
- [ ] Add ordered unit-child association table.
- [ ] Add normalized unit-source-node association table.
- [ ] Add unit-prerequisite association table.
- [ ] Add revision association to units.
- [ ] Backfill from parent_id, children_ids_json, prerequisite_ids_json, content_references and source_node_ids_json.
- [ ] Add domain validation for allowed hierarchy and prerequisite cycles.
- [ ] Update repository reads/writes to associations.
- [ ] Retain JSON arrays as compatibility snapshots until all consumers migrate.

Acceptance:
- [ ] Unit tree order is deterministic.
- [ ] Parent-child references are same-revision and valid.
- [ ] Prerequisite graph is acyclic.
- [ ] No orphan unit/node references remain in published content.

## Phase 4 — Formalize objectives and concepts

**Goal:** convert strings and JSON mappings into stable knowledge identities.

Tasks:
- [ ] Add `lp_learning_objectives` and `lp_learning_unit_objectives`.
- [ ] Backfill objective strings and ObjectiveAnnotations; mark uncertain provenance.
- [ ] Add objective-to-concept/skill and objective-to-activity mappings as appropriate.
- [ ] Add normalized concept-node and unit-concept associations.
- [ ] Add revision identity to concepts/relationships.
- [ ] Preserve existing concept categories and names.
- [ ] Add duplicate/alias review workflow; do not auto-merge distinct concept IDs solely by normalized name.

Acceptance:
- [ ] Every published objective has a stable UUID and source/provenance state.
- [ ] Unit-objective and unit-concept relations resolve.
- [ ] Concept relationships validate their endpoints and edge semantics.
- [ ] Existing concept graph API can be maintained via mapper.

## Phase 5 — Unified learning activity content

**Goal:** normalize reusable practice and assessment definitions without adding learner state.

Tasks:
- [ ] Add `lp_learning_activities` and mapping tables to units, objectives, concepts and source nodes.
- [ ] Implement Pydantic discriminated unions for activity payloads.
- [ ] Adapt existing PracticeQuestion and Quiz question domain models into activity payload variants.
- [ ] Adapt agent output persistence (practice, quiz, flashcard seeds, summaries, keywords) through an explicit migration/adaptor strategy.
- [ ] Add origin/generator metadata, validation status and content publication lifecycle.
- [ ] Implement authoring and student-safe DTO mappers.
- [ ] Test that answer keys and private rubric data are never returned by student-safe endpoints.
- [ ] Do not migrate learner flashcard records, progress or FSRS state from main backend into LP.

Acceptance:
- [ ] Each activity has stable identity and typed validated payload.
- [ ] Activity-to-objective/concept/unit associations are explicit.
- [ ] Content definition is reusable across units when authorized.
- [ ] Learner submission/attempt/progress remains in main backend.

## Phase 6 — Book and StudyPlan alignment

**Goal:** retain existing projections while tying them to stable content identities and revisions.

Tasks:
- [ ] Add Book revision reference and enforce BookChapter/BookLesson unit FKs after orphan audit.
- [ ] Add source-node references for BookItems.
- [ ] Add StudyPlan revision reference and explicit prerequisite representation.
- [ ] Keep Book as presentation and StudyPlan as ordered sequence.
- [ ] Extend existing Book/StudyPlan integrity validator.
- [ ] Keep one-current-plan-per-document behavior until owner decides revision-specific history policy.

Acceptance:
- [ ] Every mapped Book lesson points to a valid unit in the same revision.
- [ ] Every StudyPlan lesson points to a valid unit in the same revision.
- [ ] Unmapped structural items are classified rather than silently coerced.
- [ ] Integrity validation reports issues without mutating source data.

## Phase 7 — Content API and compatibility rollout

**Goal:** provide stable content authoring and aggregate read contracts.

Tasks:
- [ ] Add course CRUD and external mapping endpoints.
- [ ] Add document revision list/publish endpoints.
- [ ] Add unit/objective/concept/activity authoring endpoints.
- [ ] Add course content aggregate endpoint.
- [ ] Add Book and StudyPlan revision-aware endpoints.
- [ ] Add ETag/expected-version concurrency checks.
- [ ] Add pagination and deterministic ordering.
- [ ] Preserve existing document tree/units/concepts/StudyPlan routes as adapters.
- [ ] Update OpenAPI contract snapshots and API tests.

Acceptance:
- [ ] All API contracts in architecture doc are implemented or explicitly marked deferred.
- [ ] Existing API consumers remain compatible through additive changes.
- [ ] Auth and authorization tests cover owner/editor and unauthorized access.
- [ ] Student-safe responses do not expose private answer keys.

## Phase 8 — Decommission compatibility fields (separate authorization)

Do not start this phase until:
- all readers/writers use normalized relations;
- telemetry shows no legacy JSON consumers;
- backfill and integrity checks pass;
- owner approves data migration/deprecation.

Potential cleanup:
- children_ids_json, prerequisite_ids_json, source_node_ids_json and source_unit_ids_json;
- duplicate string objective fields;
- legacy duplicated backend content structures after an independently approved migration.

No destructive cleanup is authorized by this plan.

## Cross-phase quality gates

- [ ] Add unit, repository, application, API and migration tests for every new requirement.
- [ ] Run `uv run ruff check .`, `uv run mypy` where configured, and relevant pytest suites.
- [ ] Run LP Alembic upgrade/current/head validation and migration smoke tests.
- [ ] Verify SQLite and PostgreSQL compatibility for constraints and JSON handling.
- [ ] Review security and data exposure for all content endpoints.
- [ ] Verify no student-state persistence has been added to LP.
- [ ] Update this plan and the requirements traceability table with actual implementation evidence.

## Out of scope for this plan

- Student profile and identity schema changes.
- Enrollment, attempt, progress, grade or mastery implementation.
- Personalized learning recommendation service.
- FSRS scheduling implementation.
- Migration/removal of legacy main-backend learner tables.
