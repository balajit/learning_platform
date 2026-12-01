# Content Model Phase 0 — Baseline and Inventory

- **Date:** 2026-12-01
- **Branch:** `feat/lp_content_model`
- **Baseline scope:** Source-based development baseline using SQLAlchemy persistence metadata, the `alembic.lp` chain, an in-memory SQLite migration run, and automated tests. No physical database is an authoritative data source for this development task.
- **Status:** Phase 0 complete within the authorized source/persistence scope; persisted row counts are not applicable because development has no authoritative physical database.

## Summary

- The repository-declared LP Alembic head is `lp009`; the static migration-chain check passes.
- An Alembic upgrade from empty schema to `head` passed on ephemeral SQLite (`:memory:`), applying `lp001` through `lp009`. No physical database migration was run.
- `Base.metadata` registers 39 LP ORM tables, as asserted by `tests/unit/test_orm_models.py`. The legacy `lp_flashcards` table is migration-defined but absent from the ORM registry and current LP routes.
- Persisted row counts and row-level orphan audits are **not applicable**: this development task has no authoritative physical database.
- The host course-ID transform is source-verified, but the current LP model/schema has no explicit external-course mapping fields. No physical rows are available for a value-level comparison.
- Targeted regression tests passed: **176 passed, 1 warning**. No application data or persistent schema was modified.

The earlier read-only query reached the local `learning_platform_testing` fallback endpoint and returned empty tables. Per the owner's clarification, that endpoint is not an authoritative physical database for this development task; its counts and duplicate-plan result are withdrawn as baseline evidence. No writes were performed against it.

## Migration baseline

| Check | Result | Evidence / limitation |
|---|---|---|
| Static chain/head | Pass, `lp009` | `uv run --no-sync python scripts/check_lp_migrations.py` → `lp_migration_chain=valid head=lp009`. |
| In-memory Alembic upgrade | Pass, `lp009` | `env DATABASE_URL='sqlite+aiosqlite:///:memory:' uv run --no-sync alembic -c alembic.lp.ini upgrade head`; all revisions `lp001`–`lp009` applied to the ephemeral database. |
| ORM persistence inventory | Pass, 39 mapped tables | `tests/unit/test_orm_models.py::TestBase.test_all_tables_registered` and `test_total_table_count` assert registered names and count. |
| Persistent database head / row counts | Not applicable | Owner confirms there is no physical database for this development task. The earlier local fallback query is excluded as non-authoritative. |
| PostgreSQL migration smoke test | Deferred / N/A for current Phase 0 | Owner confirmed there is no physical development database and directed use of the persistence layer and Alembic. The documented `scripts/migration_smoke_test.py` is absent; PostgreSQL qualification remains an environment-specific deployment gate. |

No persistent schema or application data was changed. The in-memory upgrade qualifies migration execution on SQLite only.

## Persistence schema inventory

Persisted row counts are **N/A** because development has no authoritative physical database. The ORM's 39 mapped LP tables are asserted in `tests/unit/test_orm_models.py:45–91`. The Alembic baseline also defines legacy tables not registered in the current ORM, including `lp_flashcards`, `lp_practices`, `lp_quizzes`, `lp_user_practice_progress`, and `lp_user_quiz_progress`. This report treats schema definitions and actual data counts separately.

The legacy table definitions in Alembic do not establish whether those tables have persisted rows in any other environment.

## Reference-integrity audit

No persisted data source is available in the development scope to audit, so parent/child/prerequisite, node/unit, Book, StudyPlan, concept, and generated-artifact orphan/duplicate counts are **N/A**, not zero. Existing tests exercise synthetic persistence and integrity cases, but those do not establish live-data cleanliness.

## Course identity and ownership

The host backend defines its `CourseModel.id` as an auto-incrementing integer and exposes the course API ID as an integer. Its current integration derives the LP UUID using `UUID(f"00000000-0000-0000-0000-{course_id:012d}")`, with accepted input range 0–999999999999; the derived UUID is used when provisioning the LP-owned course row and bookshelf. Existing route tests assert representative IDs. This is a deterministic compatibility mapping, not a persisted external namespace/ID mapping: the LP `CourseRow` remains the canonical LP entity with a UUID primary key and no external mapping columns. No physical course rows exist in this development task to compare or backfill.

The host backend commits its integer-ID course first, then requests provisioning of the LP-owned course/shelf in a separate best-effort operation. Failures are reflected in host provisioning status and there is a retry endpoint, but the two stores are not transactionally atomic. Phase 1 must preserve current UUIDs and the provisioning/retry contract while introducing explicit external mapping metadata; LP remains backend-to-backend and does not point back to host persistence.

The owner confirmed that `lp_flashcards` is LP-owned. The LP migration defines 11 columns, including non-null `student_id` and its FK to `users.id`; the table has no ORM model in the LP persistence registry and no LP route was found for it. The host backend still declares a legacy ORM mapping for this same table with `student_id` and FSRS scheduling fields, but source search found no operational call sites beyond model registration/export. Active user-owned flashcards use a separate table. This is a schema-compatibility dependency for the requested column removal, not an ownership issue; coordinate the stale ORM expectation and any external readers before applying the migration.

## Legacy JSON relationship readers and writers

The source inventory found active paths that must be adapted before compatibility fields can be removed:

- LearningUnit JSON fields are mapped by `src/learning_platform/infrastructure/persistence/models/learning_unit.py` and read/written by `src/learning_platform/infrastructure/persistence/repositories/learning_unit.py`.
- Unit construction writes child and source-node IDs in `src/learning_platform/stages/unit_builder/builder.py`; sequencing reads prerequisite relationships in `src/learning_platform/stages/sequence_builder/sequencer.py` and `src/learning_platform/stages/graph_builder/graph.py`.
- Book assembly and integrity code consume source-node and child IDs in `src/learning_platform/stages/book_assembler/assembler.py` and `src/learning_platform/services/book_studyplan_integrity.py`.
- Concept extraction/repository code reads and writes JSON `source_node_ids` and `source_unit_ids` in `src/learning_platform/stages/concept_extractor/` and `src/learning_platform/infrastructure/persistence/repositories/concept.py`.
- StudyPlan lesson objectives and prerequisites are persisted/reconstructed in `src/learning_platform/infrastructure/persistence/repositories/sequence.py`; the sequence builder derives these values in `src/learning_platform/stages/sequence_builder/sequencer.py`.
- Presentation readers include `src/learning_platform/presentation/mappers/learning_experience_navigation_pages.py`, `learning_experience_indices.py`, `learning_experience.py`, and `learning_experience_content.py`.
- Read routes expose current unit, concept, and StudyPlan data in `src/learning_platform/api/routes/documents_read.py`.

This inventory is static source inspection; it does not include telemetry or prove which paths are exercised by external consumers.

## Endpoint and regression baseline

Executed:

```text
uv run --no-sync pytest tests/unit/test_lp_migration_chain.py tests/unit/test_api.py tests/unit/test_repositories.py tests/unit/test_orm_models.py tests/unit/test_sequence_builder.py tests/unit/test_book_assembler_boundaries.py tests/unit/test_book_studyplan_integrity.py
176 passed, 1 warning in 9.65s
```

`tests/unit/test_api.py` covers existing document upload/process/read/export, units, concepts, StudyPlan serialization and course listing. The tests verify additive StudyPlan objectives/prerequisites, empty-array defaults, deterministic ordering, and missing-plan behavior. This is an automated regression baseline, not a capture of live consumer traffic or production response fixtures.

The existing endpoint assertions are accepted as the current Phase 0 compatibility evidence. No separate live-response fixture capture is applicable without a physical service/database environment.

Additional completion verification on 2026-12-01:

```text
uv run --no-sync ruff check src tests scripts alembic.lp
All checks passed!

uv run --no-sync pytest -q ../master-it-backend/src/tests/test_courses.py -k 'course_id_to_uuid or create_lp_course_writes_both_rows'
2 passed, 16 deselected, 4 warnings in 1.86s
```

`uv run --no-sync mypy src` was also executed. It exited 1 with pre-existing repository-wide typing errors in unrelated modules including `plugins/base.py`, `pipeline/document/profile.py`, `analytics.py`, `inferred_grid.py`, `problem_graph.py`, and `table_contracts.py`. No Phase 0 documentation or persistence-layer change caused or repaired those errors; they remain an open repository quality item.

## Findings, risks, and unresolved items

1. **No persistent data baseline:** row counts and data-integrity findings cannot be produced in a development environment without an authoritative database; do not treat the earlier local test endpoint as the application's data source.
2. **Course identity contract:** the existing deterministic int-to-UUID bridge is source-verified; existing host tests assert representative IDs, but were not run here. LP does not persist its namespace/external ID. Preserve derived UUIDs and backfill explicit mapping metadata; there are no physical rows to audit in this development scope.
3. **Flashcard schema compatibility:** `lp_flashcards.student_id` is migration-defined and absent from the LP ORM/API, but the host backend retains a legacy ORM mapping for the same table. No operational call sites were found beyond registration/export, and active user-owned flashcards use a separate table. The owner-directed column-removal decision is documented in `docs/chatgpt/architecture/content-model-technical-architecture.md:163`; reconcile schema checks/readers before applying it. Implementation remains out of scope.
4. **PostgreSQL migration qualification:** in-memory SQLite upgrade passed. PostgreSQL behavior and the absent smoke-test script remain deferred to an environment-specific deployment gate, outside this database-free Phase 0 closure.
5. **Compatibility surface:** JSON relationship fields have multiple active code readers/writers; normalization must remain additive until each path is adapted and verified.

## Proposed Phase 1 plan

After the owner accepts this baseline, Phase 1 should introduce an explicit namespaced external course mapping while preserving the established integer-to-UUID results for existing courses. Add idempotent resolution/conflict tests, retain `owner_id` compatibility, and keep LP authorization self-contained without importing, calling, or querying the integrating backend. The host backend's provisioning-status/retry behavior remains an upstream orchestration concern. The `lp_flashcards.student_id` schema decision is recorded in the technical architecture, not placed in Phase 1 execution tasks. No Phase 1 code or schema work was started.

## Evidence and disposition

- Static migration check: passed; repository head `lp009`.
- In-memory Alembic upgrade: passed through `lp009` on SQLite.
- ORM metadata: 39 LP tables registered and asserted by tests.
- Persisted row counts and orphan audits: N/A; no authoritative physical database in this development task.
- Regression command above: 176 passed, 1 warning.
- Ruff: passed for `src`, `tests`, `scripts`, and `alembic.lp`.
- Sibling course-contract tests: 2 passed, 16 deselected, 4 warnings.
- Mypy: failed on pre-existing unrelated repository typing errors; not a Phase 0 content-model acceptance criterion and remains open in the recommendations ledger.
- Persistent data/schema mutation: none; migration DDL ran only in ephemeral SQLite memory.
- Overall Phase 0 status: **COMPLETE within authorized scope**. The persistence/Alembic source baseline, source-level relationship audit, host course-ID derivation, cross-repository flashcard compatibility review, endpoint regression evidence, and no-mutation boundary are verified. PostgreSQL qualification is explicitly deferred as an environment-specific gate.
