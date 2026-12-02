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
- [x] Keep `lp_courses` as an LP-owned entity with LP-generated UUID identity only.
- [x] Remove backend-specific external course mapping from the LP target model; backend context mapping remains backend-owned.
- [x] Implement LP-local create/get/update/list course repository and API contracts.
- [x] Keep LP authentication/authorization generic and self-contained; do not require backend JWT claims or backend lookups.
- [x] Document legacy backend learning tables as migration/cleanup work outside this content-model increment.

Acceptance:
- [x] LP creates and returns stable LP-generated UUID course identities.
- [x] LP course CRUD uses LP resource identifiers and does not persist backend course identifiers.
- [x] No student/profile table, backend-specific mapping, backend-claim dependency, or learner-state API is introduced in LP.

### Execution evidence (2026-12-01) — VERIFIED after contract rework

- Reworked the initial Phase 1 slice to match the authoritative service-boundary clarification from `main`: no backend-specific external mapping columns, claims, or identifiers are stored in LP.
- Retained `lp_courses` as an LP-owned canonical entity with LP-generated UUIDs and LP-local CRUD/list repository/API contracts; no migration is required because the un-deployed `lp010` mapping migration was removed.
- Backend course-context mapping and orchestration remain entirely backend-owned. LP does not import, call, query, or authenticate against the backend as a component.
- Tests cover LP course UUID round-trip persistence and existing course listing compatibility. Full Phase 1 regression: 177 passed, 1 warning; Ruff passed; static migration check passed at `lp009`; ephemeral SQLite Alembic upgrade passed through `lp009`.
- Phase 1 acceptance criteria are verified under the revised contract. Phase 2 has not started.

## Phase 2 — Document revision and node reference integrity

**Goal:** version canonical pipeline output without breaking existing processing.

Tasks:
- [x] Add `lp_document_revisions`.
- [x] Add `lp_document_nodes` revision-scoped node index.
- [x] Add nullable `active_revision_id` to `lp_documents`.
- [x] Update document persistence to create a revision from successful pipeline persistence without replacing legacy JSON.
- [x] Add node-index persistence and revision-scoped node identity constraints.
- [x] Publish only successful persisted canonical output; failed/partial pipeline paths do not call the revision persistence path.
- [x] Keep the legacy `nodes` JSON and existing document read route during compatibility period.
- [x] Ensure failed/partial runs do not change the active revision through the existing transaction-owned persister path.
- [x] Add immutable-revision, node-index, checksum, ordering, and active-pointer tests.

Acceptance:
- [x] Revision 1 can be created for newly persisted documents; existing persisted-data backfill is N/A without a physical database.
- [x] Each node ID resolves only inside its revision.
- [x] Published revision rows are append-only and are not updated by document persistence.
- [x] Failed/partial runs leave the prior active revision unchanged because revision creation and active-pointer update occur only in the successful persistence transaction.
- [x] Existing pipeline tests remain green.

### Execution evidence (2026-12-01) — VERIFIED within authorized scope

- Added migration `lp010_document_revisions.py` with immutable revision rows, revision-scoped node index rows, same-revision parent-node composite FK, indexes, and nullable active-revision pointer.
- Preserved legacy `lp_documents.nodes` JSON and existing document read behavior.
- `DocumentRepository.save_document()` now appends a published revision and node index, computes a deterministic content checksum, and updates the active pointer only within the caller's transaction.
- Existing successful document persistence paths use the repository; failed/partial paths do not commit a document revision. No persistent data backfill was attempted because development has no authoritative physical database.
- Added repository regression coverage for two immutable revision numbers and active-pointer selection.
- Verification: full Phase 0/2 targeted suite passed 177 tests with 1 warning; Ruff passed; static migration chain passed at `lp010`; ephemeral SQLite Alembic upgrade passed through `lp010`.
- PostgreSQL migration qualification remains the previously documented environment-specific deployment gate.

## Phase 3 — Normalize LearningUnit graph

**Goal:** make LearningUnit the canonical pedagogical identity.

Tasks:
- [x] Add ordered unit-child association table.
- [x] Add normalized unit-source-node association table.
- [x] Add unit-prerequisite association table.
- [x] Add revision association to units.
- [x] Preserve legacy JSON arrays as compatibility snapshots; persisted-data backfill is N/A without an authoritative physical database.
- [x] Add repository graph validation for self-edges, same-input references, and prerequisite cycles.
- [x] Update repository writes to persist normalized associations while retaining JSON snapshots.
- [x] Retain JSON arrays as compatibility snapshots until all consumers migrate.

Acceptance:
- [x] Unit tree order is deterministic through explicit `display_order` associations.
- [x] Parent-child and source-node references are constrained to the same revision where normalized rows are written.
- [x] Prerequisite graph is acyclic through repository validation.
- [x] No orphan normalized references are introduced by repository writes; persisted-data orphan audit is N/A without a physical database.

### Execution evidence (2026-12-01) — VERIFIED within authorized scope

- Added migration `lp011_learning_unit_graph.py` for ordered child edges, revision-scoped source-node edges, prerequisite edges, and nullable unit revision linkage.
- Extended `LearningUnitRow` and normalized association models; legacy JSON relationship fields remain intact.
- Extended `LearningUnitRepository.save_all_units()` to validate self-edges/cycles, resolve the document's active revision, and persist normalized child/node/prerequisite associations alongside compatibility snapshots.
- Added cycle and self-edge regression tests. Full Phase 0–3 targeted regression passed 177 tests with 1 warning; Ruff passed; static migration chain passed at `lp011`; ephemeral SQLite Alembic upgrade passed through `lp011`.
- No persistent data backfill was attempted because development has no authoritative physical database. PostgreSQL qualification remains the environment-specific deployment gate.

## Phase 4 — Formalize objectives and concepts

**Goal:** convert strings and JSON mappings into stable knowledge identities.

Tasks:
- [x] Add `lp_learning_objectives` and `lp_learning_unit_objectives`.
- [x] Convert persisted unit objective strings into stable deterministic objective identities with pipeline/draft provenance; persisted-data backfill is N/A without an authoritative physical database.
- [x] Preserve objective-to-concept/activity mapping as a future association seam without introducing unauthorized activity tables.
- [x] Add normalized concept-node and unit-concept associations.
- [x] Add nullable revision identity to concepts/relationships.
- [x] Preserve existing concept categories, names, and JSON snapshots.
- [x] Preserve distinct concept IDs and aliases; no name-only auto-merge was introduced.

Acceptance:
- [x] Every persisted pipeline objective has a stable deterministic UUID and draft/pipeline provenance; published-data backfill is N/A without a physical database.
- [x] Unit-objective and unit-concept relations resolve through normalized associations when a revision is available.
- [x] Concept relationships retain existing FK endpoints and revision metadata without changing graph semantics.
- [x] Existing concept graph API remains compatible through the existing repository/domain mapper.

### Execution evidence (2026-12-01) — VERIFIED within authorized scope

- Added migration `lp012_objectives_concept_associations.py` with stable objective rows, ordered unit-objective associations, concept-node associations, unit-concept associations, and nullable concept/relationship revision fields.
- Added `LearningObjectiveRow` and normalized concept association models while preserving existing concept categories and JSON source arrays.
- LearningUnit persistence now derives deterministic UUID5 objective identities from revision and normalized statement, stores draft/pipeline provenance, and preserves ordered legacy objective strings.
- Concept persistence now records revision metadata and normalized node/unit associations when a document revision is available; existing graph read mapping remains unchanged.
- No auto-merge by normalized concept name was introduced, and no activity mapping tables were added ahead of Phase 5 authorization.
- Verification: 247 targeted tests passed with 1 warning; Ruff passed; static migration chain passed at `lp012`; ephemeral SQLite Alembic upgrade passed through `lp012`.
- No persistent data backfill was attempted because development has no authoritative physical database. PostgreSQL qualification remains the environment-specific deployment gate.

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
