# Content Model Phase 0 — Baseline and Inventory

- **Date:** 2026-12-01
- **Branch:** `feat/lp_content_model`
- **Baseline scope:** Local PostgreSQL database `learning_platform_testing` on `localhost:5433`, as selected by the repository's Alembic fallback configuration.
- **Status:** Partial baseline; this empty local test database does not establish the state of any populated/shared environment.

## Summary

- The repository-declared LP Alembic head is `lp009`; the configured database's applied LP version is also `lp009`.
- The static migration-chain check passes. No migration smoke test was run: the documented `scripts/migration_smoke_test.py` is absent, and Phase 0 does not apply schema changes.
- All 44 public `lp_*` tables in this database contain zero rows. Consequently, reference audits against this database have no rows to inspect; this does not establish integrity for populated data.
- The `lp_flashcards` table exists with a non-null `student_id` FK to `users.id`, but contains zero rows in this database. The user has confirmed the table belongs to LP and directed removal of that column; the schema decision is recorded in the technical architecture. No migration was run.
- The database has no LP course rows, so there are no LP UUIDs to compare here. Host-application course mapping evidence was not available in this repository/workspace and remains unresolved.
- Targeted regression tests passed: **176 passed, 1 warning**. No application data or schema was modified during this inventory.

## Migration baseline

| Check | Result | Evidence / limitation |
|---|---|---|
| Static chain/head | Pass, `lp009` | `uv run --no-sync python scripts/check_lp_migrations.py` → `lp_migration_chain=valid head=lp009`. |
| Applied database version | `lp009` | Read-only query of `alembic_version_lp` in the local test database. |
| Online migration smoke test | Not run | `scripts/migration_smoke_test.py` is referenced by README/ADR documentation but absent from `scripts/`; no upgrade/downgrade was run in Phase 0. |
| Database access | Available | Queries used the repository's local PostgreSQL fallback target and read-only transactions. No credentials are recorded in this report. |

The Alembic environment may create a missing non-SQLite database before running migrations (`alembic.lp/env.py:67–85, 122–135`). The target was confirmed to exist; online migration commands were not invoked.

## Row counts

Exact counts were collected in a read-only transaction from the public schema. Every listed LP table had **0 rows**:

| Area | Tables and counts |
|---|---|
| Courses and shelves | `lp_courses=0`, `lp_book_shelf=0`, `lp_book_shelf_documents=0` |
| Documents and processing | `lp_documents=0`, `lp_document_images=0`, `lp_document_pages=0`, `lp_document_units=0`, `lp_document_process=0`, `lp_book_process=0`, `lp_agent_process=0`, `lp_unit_stage_status=0` |
| Units, concepts, plans, and graph | `lp_learning_units=0`, `lp_concepts=0`, `lp_concept_relationships=0`, `lp_study_plans=0`, `lp_lessons=0`, `lp_milestones=0`, `lp_checkpoints=0`, `lp_knowledge_graphs=0`, `lp_graph_nodes=0`, `lp_graph_edges=0` |
| Book projections | `lp_books=0`, `lp_book_chapter=0`, `lp_book_lesson=0`, `lp_book_page=0`, `lp_book_item=0`, `lp_book_studyplan_integrity=0` |
| Generated artifacts | `lp_agent_flashcards=0`, `lp_agent_lesson_completions=0`, `lp_agent_lesson_progress=0`, `lp_annotations=0`, `lp_keywords=0`, `lp_summaries=0`, `lp_quiz_questions=0`, `lp_practice_questions=0`, `lp_practices=0`, `lp_quizzes=0` |
| Operational/reviewer tables | `lp_pipeline_logs=0`, `lp_reviewer_run=0`, `lp_reviewer_page_result=0`, `lp_roll_back_agent_action=0` |
| Legacy learner-oriented tables | `lp_flashcards=0`, `lp_user_practice_progress=0`, `lp_user_quiz_progress=0` |

The LP migration version table contains one row: `alembic_version_lp=lp009`.

## Reference-integrity audit

For this database, the following row-level reference audits are vacuous because all relevant source and target tables contain zero rows: LearningUnit parent/child/prerequisite references; LearningUnit and Concept source-node/unit references; Book chapter/lesson `unit_id` mappings; StudyPlan lesson/unit mappings; concept relationships; and generated-artifact document/lesson references. No orphan or duplicate content references were observed in this database. This result is **not** evidence that those relationships are valid in populated environments.

The existing duplicate-plan preflight is read-only and returned `duplicate_documents=0`; with `lp_study_plans=0`, this is an empty-dataset result, not a populated-data qualification.

## Course identity and ownership

`lp_courses=0`; the current LP schema has no external course mapping columns. Therefore, the local database contains no LP UUID/external-ID mappings to reconcile. The host application's course-ID inventory and any existing cross-service mapping records were not inspected, so the cross-system mapping audit remains outstanding. Do not infer LP UUIDs from host integer IDs.

The owner confirmed that `lp_flashcards` is LP-owned. The local schema has 11 columns; `student_id` is non-null and references `users.id`. The table has no ORM model in `src/learning_platform/infrastructure/persistence/models/` and no current LP API route was found for it. No rows exist in this local test database. This baseline does not claim that the table is empty in any other environment, nor does it validate external readers.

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

## Findings, risks, and unresolved items

1. **Empty-database limitation:** all local LP tables are empty. Counts and “no orphan” results must not be generalized to populated/shared environments.
2. **Course mapping unresolved:** no LP course rows exist locally, and host course IDs/mappings were not available for comparison.
3. **Flashcard column removal scope:** `lp_flashcards.student_id` is present in the local schema but has zero local rows. The user-directed design decision is documented in `docs/chatgpt/architecture/content-model-technical-architecture.md:161`; before applying a migration elsewhere, inspect that target's data and readers and document recovery implications.
4. **Migration smoke-test gap:** the documented smoke-test script is absent; the static chain check is not a substitute for online upgrade/current qualification.
5. **Compatibility surface:** JSON relationship fields have multiple active code readers/writers; normalization must remain additive until each path is adapted and verified.
6. **Out-of-scope destructive cleanup:** no legacy table or field was removed. The `student_id` migration is not implemented by this baseline.

## Proposed Phase 1 plan

After the owner accepts this baseline and the cross-system mapping evidence is available, Phase 1 should remain scoped to LP course identity and the ownership boundary: introduce an explicit namespaced external course mapping, retain the LP UUID as a separate identity, preserve `owner_id` compatibility while validating the host JWT subject contract, and add idempotent resolution/conflict tests. The `lp_flashcards.student_id` schema decision is recorded in the technical architecture, not placed in Phase 1 execution tasks. No Phase 1 code or schema work was started.

## Evidence and disposition

- Static migration check: passed; repository head `lp009`.
- Applied local test-database head: `lp009`.
- Read-only local LP row-count inventory: all 44 `lp_*` tables empty.
- Read-only duplicate StudyPlan preflight: `duplicate_documents=0`.
- Regression command above: 176 passed, 1 warning.
- Data/schema mutation: none.
- Overall Phase 0 status: **PARTIAL**. The report captures the local test database baseline, but the populated/shared-environment audit and host course-ID comparison remain unresolved.
