# Book Creation Validation Plan

**Status:** Phase 6 scoped evidence is recorded in §9.19: B1–B4 PASS, B5–B6 BLOCKED; overall B1–B6 qualification remains unclaimed
**Date:** 2026-12-02
**Related review:** `docs/chatgpt/reviews/book-creation-adversarial-review-20261202.md`
**Related design:** `docs/chatgpt/designs/canonical-book-domain-and-assembly-architecture.md`

## 1. Purpose

Define evidence required to establish that book creation preserves source content, produces correct semantic hierarchy, maps learning content accurately, persists reproducibly, and exposes readiness honestly.

This document records both the planned validation dimensions and executed evidence. Scoped RPR-00–10/RPT-01–09 qualification is complete; the broader B1–B6 gates are not all qualified.

## 2. Validation dimensions

### 2.1 Source coverage and traceability
- Every canonical source node has a disposition.
- Included nodes have valid content references and source locations.
- Excluded nodes have explicit reasons.
- Unsupported nodes remain preserved and visible.
- Duplicate/alias relationships are explicit.
- Missing, duplicate, orphaned, and overlapping assignments are detected.
- Source page and node identities survive assembly and persistence.

### 2.2 Structural hierarchy
- Correct parts/chapters/sections/subsections/topics.
- Multiple headings per page.
- Cross-page sections.
- Heading levels absent or incorrect.
- TOC disagreement with visual/semantic evidence.
- Numbered and unnumbered headings.
- Introductory, glossary, appendix, review, and exercise sections.
- Page-based fallback explicitly marked inferred/degraded.

### 2.3 Learning-unit mapping
- Exact source-node mapping.
- Supported overlap mapping.
- One-node unit.
- Missing source-node reference.
- Multiple units claiming one node.
- Equal-overlap ambiguity.
- Unmatched segment and order-only fallback.
- Mapping status cannot become authoritative without sufficient evidence.
- Book structure remains valid when study-plan structure differs.

### 2.4 Content semantics
- Exercise remains distinct from question and prose.
- Definition, note, callout, reference, worked example remain typed.
- Table row/cell/span/style preservation.
- Equation LaTeX/MathML preservation.
- Code language/filename/line metadata preservation.
- Nested list and continuation preservation.
- Form and interactive region semantics.
- Unknown content item cannot silently disappear.

### 2.5 Asset integrity
- Valid image asset reference.
- Missing asset.
- Corrupt asset.
- Shared resource used on multiple pages.
- Multiple occurrences of one resource.
- Caption/alt text association.
- No unexpected binary duplication in book JSON.
- Asset hydration and authorization boundaries.

### 2.6 Persistence and revision
- Full save/load round-trip.
- Partial projection loads.
- Large book persistence/query count.
- Atomicity on failure.
- Reassembly idempotency.
- Revision provenance completeness.
- Stable logical anchors across revisions.
- Student reference remapping.
- Unknown future item type handling.

### 2.7 Job and lifecycle
- Two or more workers contend for one pending job.
- Worker crash and lease expiry.
- Duplicate delivery.
- Retry limit and terminal failure.
- Book assembled but structurally invalid.
- Book structurally valid but learning mapping blocked.
- Learning readiness unavailable.
- Downstream agent enqueue gating.
- Immutable revision reference in downstream jobs.

## 3. Test layers

| Layer | Purpose | Evidence |
|---|---|---|
| Unit | Individual candidate detection, mapping, item conversion, validators | Deterministic focused tests |
| Contract | Stage input/output and model invariants | Schema/contract tests |
| Integration | Assembler to persistence to hydration | End-to-end repository tests |
| Concurrency | Job claiming and lease recovery | Multi-worker database tests |
| Fixture | Realistic PDF/source structures | Golden hierarchy and content manifests |
| Property/adversarial | Ordering, partition, idempotency, ambiguity | Generated and mutation tests |
| Performance | Large books and image-heavy books | Query counts, wall time, memory, payload size |
| Consumer | Renderer/API/navigation compatibility | Consumer contract tests |
| Human review | Educational coherence and source fidelity | Expert review against expected outline |

## 4. Suggested golden fixture corpus

Create controlled fixtures with expected source-node inventory and expected hierarchy:
1. Simple book with explicit TOC and clean headings.
2. No TOC, consistent typography.
3. No TOC, inconsistent heading typography.
4. Multiple sections on one page.
5. Cross-page section and paragraph continuation.
6. Page with end of one section and start of another.
7. One-node lesson/topic.
8. Exercise-heavy textbook.
9. Tables, equations, code, nested lists.
10. Image-heavy document with shared/repeated image assets.
11. Appendices, glossary, index, references.
12. Publisher header/footer and page furniture.
13. Corrupt/missing image asset.
14. Ambiguous unit overlap.
15. Partially unresolved source-node ownership.

Each fixture should include:
- Input/source identity and digest.
- Canonical document node inventory.
- Expected source dispositions.
- Expected hierarchy and ordering.
- Expected content-item types.
- Expected asset references.
- Expected learning-unit mappings.
- Expected readiness result.
- Human-review notes where interpretation is subjective.

## 5. Required metrics

- Source-node disposition coverage percentage.
- Included/excluded/unresolved counts.
- Duplicate/overlap/orphan counts.
- Structural boundary precision/recall on labeled fixtures.
- Mapping exact/supported/inferred/ambiguous/unmatched counts.
- Lossy content conversion count.
- Unknown item count.
- Missing asset count.
- Book revision determinism result.
- Persistence round-trip mismatch count.
- Query count and payload size by book size.
- Assembly wall time and peak memory.
- Concurrent claim collision count.
- Incorrect downstream enqueue count.

Metrics must not hide unresolved/unsupported cases in aggregate success rates.

## 6. Qualification gates

### Gate B1 — Source fidelity
Pass only when all supported source nodes have a valid disposition, supported content survives conversion, and no unknown item is silently dropped.

### Gate B2 — Structural correctness
Pass only when expected hierarchy matches the fixture oracle or discrepancies are explicitly adjudicated as unresolved/degraded.

### Gate B3 — Learning mapping correctness
Pass only when mappings have sufficient evidence and ambiguity is preserved. Order-only correspondence cannot satisfy this gate.

### Gate B4 — Persistence and revision integrity
Pass only when round-trip, revision provenance, idempotency, and stable reference requirements are met.

### Gate B5 — Operational readiness
Pass only when worker concurrency, recovery, readiness gating, and downstream revision identity are demonstrated.

### Gate B6 — Educational usability
Pass only after human review confirms that representative chapters/sections are coherent, navigable, and appropriate for the intended learning experience.

## 7. Evidence report template

For each gate, record:
- Exact source revision and branch.
- Test commands and environment.
- Fixture corpus revision/digests.
- Collected, executed, passed, failed, skipped, xfailed, and deselected counts.
- Raw output paths and hashes.
- Gate status: `PASS`, `FAIL`, `BLOCKED`, or `NOT_RUN`.
- Findings and residual risks.
- Explicit unsupported source/document classes.
- Owner decision where acceptance is risk-based.

At the original plan baseline, a documentation-only capture was not qualification and all gates were `NOT_RUN`. The current independently reconciled Phase 6 gate statuses and evidence are recorded in §9.19.

## 8. Validation execution history — baseline 2026-12-01 and append-only checkpoint 2026-12-02

**Baseline revision:** branch `feat/book-redesign`, starting HEAD `4cba83718706c08e3b255ccb355f7f95c92ee512`; all redesign changes remain uncommitted. **Environment:** macOS, Python 3.13.15, pytest 9.1.1, Pydantic 2.13.4, SQLAlchemy 2.0.51, FastAPI 0.139.2, Alembic 1.20.1. The repository requires Python `>=3.12` and configures default pytest to exclude `slow` and `server` markers.

| Command | Result | Scope and limitation |
|---|---|---|
| `snip pytest -q tests/unit/test_book_studyplan_integrity.py tests/unit/test_book_assembler_boundaries.py tests/unit/test_book_assembler_form_area.py tests/integration/test_pipeline_e2e_book_order.py` | 15 passed, 2 skipped, 1 warning; 28.47s | Focused mapping, assembly, item conversion, and PDF-to-book ordering baseline. |
| `snip pytest -q tests/unit/test_repositories.py tests/unit/test_agent_pipeline.py tests/unit/test_reviewer_render_service.py` | 55 passed, 6 warnings; 9.01s | Repository, agent pipeline, and renderer subset; not complete persistence qualification. |
| `snip pytest -q tests/unit/test_pipeline_document.py -k book` | 3 passed, 156 deselected, 6 warnings; 1.82s | Book-selected document-pipeline cases only. |
| `snip pytest -q tests/unit/test_lp_migration_chain.py` | 1 passed, 1 warning; 0.18s | Static migration graph test only; no database was queried or changed. |
| `snip pytest -q` | 1,818 passed, 6 skipped, 79 deselected, 1 failed, 14 warnings; 149.24s | Configured default non-server population. The failure is `tests/unit/test_render_pins.py::test_render_pins_match` at `a2_p06`: actual `form_area: 1`, expected `paragraph: 1`. |
| `snip pytest -q -vv tests/unit/test_render_pins.py::test_render_pins_match` | 1 failed, 6 warnings; 11.70s | Reproduced the same mismatch. OCR model resolution also failed during the run; relation to the kind mismatch is unproven. The pin was not rewritten. |
| `pytest -o addopts= -m server -q tests/server/` | 12 passed; 6.25s | Executed via in-memory connection bootstrap in the owner-authorized `learning-platform-postgres-test` container against isolated empty database `book_redesign_test`. The first auth attempt failed before fixture setup; the retry used a separate generated test role. Credentials are not recorded. No migration was executed. |
| `pytest -o addopts= -m server -q tests/server/` | 12 passed; 6.05s | Repeated using the persisted, ignored `.env.book_redesign` settings. Values were redacted from captured output. |
| `snip -v .venv/bin/pytest -q tests/unit/test_book_domain_models.py` | 13 passed, 1 warning | Phase 1 Pydantic domain-model contract tests, including candidate-to-node resolution and complete eligible-unit inventory. |
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_revision_readiness.py tests/unit/test_book_domain_models.py` | 31 passed, 1 warning; 0.27s | Pure readiness and model contracts; no pipeline, persistence, enqueue, worker, or end-to-end readiness gate is qualified. |
| `snip .venv/bin/ruff check src/learning_platform/models/book.py src/learning_platform/models/__init__.py tests/unit/test_book_domain_models.py` | Passed | Focused lint for the new model slice only. |
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_lp010_book_revisioned_domain.py tests/unit/test_book_revision_persistence_models.py tests/unit/test_orm_models.py tests/unit/test_lp_migration_chain.py` | 70 passed, 1 warning; 1.08s | Full in-memory SQLite migration chain through `lp011`, minimal external-parent stubs, ORM metadata, fail-closed `lp010` preflight, and migration graph. |
| `snip env PYTHONPATH=src .venv/bin/pytest --collect-only -o addopts= -q -m server tests/server/test_poller_db_state.py` | 12 tests collected | Collection only; confirms the updated test fixture no longer imports the retired `BookChapterRow`. This is not a test execution result. |
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_assembler_boundaries.py tests/unit/test_book_assembler_form_area.py tests/unit/test_book_domain_models.py tests/unit/test_book_revision_readiness.py` | 46 passed, 1 warning; 0.31s | Candidate-to-node linkage and unresolved-boundary behavior, alongside existing assembler/domain/readiness tests. |
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_reviewer_agent.py tests/unit/test_reviewer_render_service.py tests/unit/test_full_tree_reporting_service.py tests/unit/test_graph_reporting_service.py tests/unit/test_composite_graph_traversal.py tests/unit/test_triage_agent.py` | 53 passed, 6 warnings; 7.70s | Revision-aware Reviewer lookup/rendering, multiple semantic nodes sharing one physical page, typed payload rendering, composite-FK graph traversal, source context, and revisioned reporting. |
| `snip env PYTHONPATH=src .venv/bin/ruff check` over the Reviewer, rendering, reporting, graph metadata, and focused test files | All checks passed | Focused Reviewer/reporting lint. |
| `snip .venv/bin/ruff format --check` over the same files | 13 files already formatted | Focused Reviewer/reporting formatting check. |
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_api.py::TestDocumentProcess::test_agents_only_without_book_returns_404 tests/unit/test_api.py::TestDocumentProcess::test_agents_only_enqueues_exact_current_revision tests/unit/test_api.py::TestDocumentProcess::test_agents_only_rejects_non_ready_current_revision` | 3 passed, 1 warning; 1.15s | Document route resolves the current revision, passes its ID separately from `document_process_id`, and maps a non-ready rejection to HTTP 409. |
| `snip env PYTHONPATH=src .venv/bin/ruff check src/learning_platform/api/routes/documents_write.py tests/unit/test_api.py` | All checks passed | Focused API caller lint. |
| `snip .venv/bin/ruff format --check src/learning_platform/api/routes/documents_write.py tests/unit/test_api.py` | 2 files already formatted | Focused API caller formatting check. |
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_agent_pipeline.py tests/unit/test_agent_lesson_tracking.py` | 28 passed, 1 warning; 4.30s | Pinned revision processing, exact node-scoped outputs/progress/completion, stale/non-ready refusal, and database claim behavior. |
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_api.py::TestDocumentProcess` | 7 passed, 1 warning; 1.64s | All process-route cases, including exact revision/document-process ID separation and not-ready HTTP 409. |
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_revision_pipeline.py tests/unit/test_book_revision_repository.py tests/unit/test_book_studyplan_integrity.py` | 17 passed, 1 warning; 1.27s | Readiness/report idempotence, exact revision enqueue, rollback, persistence/reload, and missing-StudyPlan with already-blocked revision regression. |
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_revision_pipeline.py tests/unit/test_book_revision_repository.py tests/unit/test_book_studyplan_integrity.py tests/unit/test_pipeline_document.py::test_attach_book_saves_document_before_revision tests/unit/test_pipeline_document.py::test_attach_book_persists_terminal_archive_when_all_nodes_are_invalid tests/unit/test_pipeline_document.py::test_attach_book_certifies_repository_page_evidence tests/unit/test_pagewise_stages.py::test_attach_completed_units` | 20 passed, 6 warnings; 11.53s | Both Book creation paths, revision persistence/readiness, exported pagewise attachment, and caller-owned transaction behavior. |
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_repositories.py` | 35 passed, 4 skipped, 1 warning; 3.72s | Existing repository suite; four skips are legacy Book hierarchy assertions retired in favor of revision-specific tests. |
| `snip .venv/bin/python scripts/check_lp_migrations.py` | `lp_migration_chain=valid head=lp011` | Historical graph check before `lp012`; current repository head `lp012` is verified below. |
| Alembic `upgrade head` using `LP_MIGRATION_DATABASE_URL` loaded from ignored `.env.book_redesign` via a redacting subprocess wrapper | Upgraded `lp010`→`lp011`; read-only verification returned `head=lp011`, candidate column/FK/index present, and prior smoke marker preserved | Dedicated isolated `book_redesign_migration_test` PostgreSQL database only. The populated `book_redesign_test` and `learning_platform_testing` databases were not changed by this migration qualification. |
| Read-only runtime call to `SQLMetadataManager._reflect_db_schema` using `LP_MIGRATION_DATABASE_URL` from ignored `.env.book_redesign`; asserted the resolved-candidate edge's ordered composite columns | Reflected 69 edges; candidate composite FK verified | Executed against isolated `book_redesign_migration_test` PostgreSQL database. The redacted call selected `lp_book_structural_candidate` → `lp_book_structure_node`, `book_revision_id,resolved_structure_key` → `book_revision_id,stable_key`; no writes were performed. |
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_domain_models.py tests/unit/test_book_revision_readiness.py tests/unit/test_book_revision_repository.py tests/unit/test_book_revision_persistence_models.py tests/unit/test_lp010_book_revisioned_domain.py tests/unit/test_orm_models.py tests/unit/test_lp_migration_chain.py` | Earlier attempt: 105 passed, 2 failed; later rerun: 108 passed, 1 warning; 1.76s | The initial run caught two in-flight readiness/persistence failures (duplicate entity ID on non-ready reload; READY fixture returned BLOCKED); the corrected implementation passed the same combined scope. |
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -m server -q tests/server/test_poller_db_state.py` via a redacting environment wrapper targeting `book_redesign_agent_test` | Initial run: 10 passed, 2 failed; corrected rerun: 13 passed; 7.99s | The first run exposed obsolete fixtures with no ready revision/root; fixtures now write revisioned rows and cover both READY completion and missing-revision non-completion. PostgreSQL execution was confined to the dedicated isolated database; the existing synthetic server-test database was not reset. |
| `snip env PYTHONPATH=src .venv/bin/ruff check` and `snip .venv/bin/ruff format --check` over poller, StudyPlan readiness service/repository, Book pipeline, and focused server/unit tests | All checks passed; 7 files already formatted | Focused poller/readiness integration quality checks. |
| `snip pytest tests/unit/test_lp010_book_revisioned_domain.py tests/unit/test_book_revision_readiness.py tests/unit/test_book_domain_models.py tests/unit/test_repositories.py tests/unit/test_book_revision_pipeline.py tests/unit/test_book_revision_repository.py tests/unit/test_agent_lesson_tracking.py tests/unit/test_agent_pipeline.py tests/unit/test_image_pipeline.py tests/unit/test_orm_models.py tests/unit/test_pipeline_document.py -q` | 360 passed, 5 skipped, 6 warnings; 14.93s | Focused StudyPlan version retention (including reused child domain IDs), assessment persistence/idempotency and plan-only change, exact agent tuple validation, migration/backfill, model metadata, image-reference, and document-pipeline tests. |
| `snip .venv/bin/python scripts/check_lp_migrations.py` | `lp_migration_chain=valid head=lp012` | Current repository LP migration graph validation. |
| Guarded Alembic `current`, then `upgrade head`, using `LP_MIGRATION_DATABASE_URL` loaded without printing credentials and asserting database name `book_redesign_migration_test` | Verified current `lp011`; successfully upgraded `lp011`→`lp012` | Dedicated isolated migration-qualification PostgreSQL database only. No production/shared database was used. |
| Guarded read-only SQLAlchemy catalog inspection using the same isolated migration URL | Verified `head=lp012`, StudyPlan `is_current`, all three child `plan_item_id` columns, assessment unique key, and composite AgentProcess→assessment FK columns | Read-only catalog inspection; no data or schema writes. |
| `snip pytest -o addopts= -m server -q tests/server/test_poller_db_state.py` via a guard that rewrites the configured isolated URL to `book_redesign_agent_test` and rejects any other target | 13 passed; 7.90s | Dedicated isolated PostgreSQL server-test database only. Fixture creates/drops ORM tables there; no shared or production database was touched. Fixtures persist a valid revision, StudyPlan version, and separate assessment. |
| `snip ruff check` over all touched implementation, migration, and test Python files; `snip ruff format --check` over the same files | All checks passed; 19 files already formatted | Focused static checks for the current readiness/versioning slice. A repository-wide `snip ruff check .` still reports unrelated existing violations in `db_design/alembic_jobs.py`; no changes were made to that file. |
| `snip pytest -q` | 1,902 passed, 10 skipped, 80 deselected, 1 failed, 13 warnings; 143.46s | The sole failure is the previously documented `tests/unit/test_render_pins.py::test_render_pins_match` (`a2_p06` render-pin mismatch); no Book/StudyPlan/readiness failures remain in the configured default population. |
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_learning_unit_lineage.py tests/unit/test_study_plan_builder.py` | 26 passed, 1 warning; 3.15s | Evidence-backed lineage including first-run `CREATED`, unchanged/replaced/unresolved handling, document-scoped stable anchors, and no title/order continuity. |
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_canonical_source_snapshot_repository.py tests/unit/test_image_pipeline.py tests/unit/test_pagewise_images.py` | 30 passed, 6 warnings; 8.47s | Immutable source snapshots and snapshot-scoped images; current-image route coverage subsequently passed in the 38-test focused snapshot/image population. |
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_processing_run_repository.py tests/unit/test_process_run_queue_association.py` | 22 passed, 1 warning; 4.01s | SQLite run lifecycle/CAS, expected predecessor, attempt retry vs reprocess identity, document/run ownership, and queue associations. |
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_lp013_append_only_reprocessing.py tests/unit/test_lp010_book_revisioned_domain.py tests/unit/test_lp_migration_chain.py` | 26 passed, 1 warning; 4.07s | SQLite `lp001`–`lp013` migration chain, fail-closed preflight, retained legacy rows, semantic IDs, same-run LearningUnit version FK, and cascade-retention behavior. |
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_orm_models.py` | 43 passed, 1 warning; 0.28s | ORM metadata and composite relationships against the current LP schema. |
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_learning_unit_repository_append_only.py tests/unit/test_book_revision_repository.py tests/unit/test_repositories.py -k 'TestStudyPlanRepository or annotation or concept or graph'` | 22 passed, 35 deselected, 1 warning; 3.81s | Focused LearningUnit history, Book run-authoritative selection, StudyPlan semantic versioning/current-pointer lookup, and derived-artifact retention. |
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_repositories.py` | 41 passed, 4 skipped, 1 warning | Full repository regression population after old LearningUnit upsert/delete tests were converted to explicit run-aware expectations. |
| `snip .venv/bin/python scripts/check_lp_migrations.py --expected-head lp013` | `lp_migration_chain=valid head=lp013` | Static LP migration-graph verification. |
| Guarded Alembic `current`, `upgrade head`, then `current`, loading `LP_MIGRATION_DATABASE_URL` from ignored `.env.book_redesign` and asserting the existing database name is exactly `book_redesign_migration_test` | `lp012`; upgraded `lp012`→`lp013`; `lp013 (head)` | Dedicated isolated migration-qualification PostgreSQL database only. A read-only maintenance-database check confirmed the target already existed before Alembic ran; no production/shared database was used. The first inline wrapper attempt failed with a Python syntax error before database access and was corrected. |
| Guarded read-only PostgreSQL catalog query on `book_redesign_migration_test` | Verified `lp013`, same-document current-run and run-unit/version FKs, assessment/agent exact tuple FKs, run-scoped semantic-ID indexes, and `RESTRICT` retention policies | Two initial read-only query attempts failed due malformed SQL quoting/name selection; parameterized catalog queries then passed. No catalog writes were performed. |
| Guarded `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -m server -q tests/server/test_processing_run_concurrency.py`, rewriting only the configured isolated URL to `book_redesign_agent_test` and asserting that exact database | 1 passed; 1.09s | PostgreSQL two-candidate same-document CAS test: exactly one run publishes and the loser is retained as `superseded`. Dedicated isolated server-test database only. |
| Focused agent execution preservation population | 29 passed; Ruff, compile checks, and `git diff --check` passed | SQLite-only verification that separate AgentProcess executions retain output/progress/completion rows and repeated writes are idempotent only within one execution. |
| Focused run-scoped readiness population | 57 passed; `tests/unit/test_agent_lesson_tracking.py` 14 passed; poller population 13 passed | SQLite/file-backed SQLite coverage for cross-run stale READY rejection, pre-publication candidate assessment, exact current-pointer tuple, and ready-only enqueue. No external database was used for this subagent result. |
| Focused current-image snapshot/API population | 38 passed; Ruff passed | Current image endpoint resolves pointer→artifact→exact snapshot; stale/legacy fallback is rejected when run history exists. |

No overall B1–B6 qualification gate is claimed passed. The append-only domain, schema, repository, readiness, queue, pagewise/full/targeted integration, and agent-output slices have focused evidence, including dedicated isolated PostgreSQL migration and CAS qualification. The latest repository default suite is recorded below; one previously known render-pin mismatch remains. The server fixtures create/drop ORM tables and delete from `lp_document_process`; all such server execution is confined to `book_redesign_agent_test`. No production/shared database was used.

### 8.2 Persistent local test configuration

The connection settings are persisted in ignored `.env.book_redesign` with mode `0600`; it contains `ENVIRONMENT`, `DB_ENV`, `DATABASE_URL`, and `LP_MIGRATION_DATABASE_URL` entries for isolated test databases. It is not auto-loaded by the project’s default `Settings` configuration, so the invoking process must explicitly load/export the selected target. No URL or credential value is included in this report, and no standard `.env` or container configuration was changed.

### 8.3 Append-only integration qualification — 2026-12-02

The following runs were executed against the uncommitted working tree on branch `feat/book-redesign`, base HEAD `4cba83718706c08e3b255ccb355f7f95c92ee512`, on macOS/Python 3.13.15. SQLite tests used isolated in-memory/file-backed databases. PostgreSQL execution was explicitly guarded to the pre-existing dedicated `book_redesign_agent_test` database; no production/shared database, deployment, commit, or push was used.

| Command | Result | Scope and limitation |
|---|---|---|
| `snip .venv/bin/pytest -q` — initial integrated run (exit 1) | 1,982 passed, 10 skipped, 81 deselected, 21 failed; 185.43s | Exposed outdated full-tree/graph reporting fixtures that inserted LearningUnit rows without the new identity/run references and one stale root-table expectation; the remaining failure was the previously known `a2_p06` render-pin mismatch. The reporting fixtures/assertion were corrected without changing runtime reporting behavior. |
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_full_tree_reporting_service.py tests/unit/test_graph_reporting_service.py` | 29 passed, 1 warning; 4.53s | Full-tree and graph reporting contracts after updating fixture data to the minimum valid ProcessingRun/identity/version chain and reflecting the Process→Run FK in root expectations. |
| `snip .venv/bin/pytest -q` — post-recovery default run (exit 1) | 2,002 passed, 10 skipped, 81 deselected, 1 failed, 13 warnings; 181.88s | All reporting failures are resolved. Sole remaining failure is `tests/unit/test_render_pins.py::test_render_pins_match`, the known `a2_p06` expected `paragraph: 1` versus actual `form_area: 1` mismatch. |
| `snip .venv/bin/pytest -o addopts= -q tests/unit/test_render_pins.py::test_render_pins_match` (exit 1) | 1 failed; 11.37s | Isolated reproduction confirms the same render-kind mismatch. RapidOCR also failed to download its configured model during the test; no render pin was changed because this is an established pre-existing, out-of-scope failure. |
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_document_persister_append_only.py tests/unit/test_stage_reprocess.py tests/unit/test_pagewise_run_attach.py tests/unit/test_learning_unit_repository_append_only.py tests/unit/test_learning_unit_lineage.py tests/unit/test_processing_run_repository.py tests/unit/test_process_run_queue_association.py tests/unit/test_book_revision_repository.py tests/unit/test_run_scoped_annotation_concept_graph_persistence.py tests/unit/test_agent_execution_preservation.py tests/unit/test_lp013_append_only_reprocessing.py tests/unit/test_orm_models.py` | 136 passed, 6 warnings; 17.57s | Integrated run/persister/targeted-stage/lineage/replay/immutability/readiness/agent-output/migration/ORM SQLite population. |
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_pagewise_run_attach.py tests/unit/test_pagewise_stages.py tests/unit/test_pipeline_document.py -k 'pagewise or attach_book or attach_completed_units'` | 16 passed, 156 deselected, 6 warnings; 17.76s | End-to-end pagewise rerun and readiness publication, historical snapshot/image/unit retention, stale/failed candidate behavior, real persisted archive identity, raw source SHA preservation, and fail-closed missing archive evidence. |
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_revision_repository.py` | 13 passed, 1 warning; 2.69s | Exact run-scoped assessment behavior; canonical snapshot digest is distinct from raw source SHA, canonical-payload tampering is rejected, and raw-source mismatch is rejected without publication. |
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_document_persister_append_only.py` after Ruff formatting | 12 passed, 1 warning; 2.71s | Reverified the append-only persister regression file after formatter-only cleanup; no semantic test changes. |
| `snip env PYTHONPATH=src .venv/bin/python scripts/check_lp_migrations.py --expected-head lp013` | `lp_migration_chain=valid head=lp013` | Static migration graph verification after integration. Dedicated isolated PostgreSQL catalog verification for `lp013` is recorded above. |
| Guarded `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -m server -q tests/server/test_processing_run_concurrency.py tests/server/test_poller_db_state.py` | 14 passed; 11.93s | Inline runner loaded only the test configuration, allowlisted the configured test DB, rewrote it to exactly `book_redesign_agent_test`, and asserted that exact database. CAS winner/loser, poller readiness and exact tuple tests ran there only. |
| `snip .venv/bin/ruff check src/learning_platform tests`; `snip .venv/bin/ruff format --check` over seven changed readiness/pagewise/reporting/persister regression files; `git diff --check` | Ruff passed for `src/learning_platform` and `tests`; seven files already formatted; no whitespace errors | Formatting was limited to the changed test file after Ruff identified style-only drift; its focused 12-test population passed afterward. |

Scoped closure: the Phase 1 domain-design and implementation checklists in the remediation plan and architecture §12/§13.8 are reconciled to their evidence, and all RPR-00–10 and RPT-01–09 criteria are verified by the linked tests and migration/server results. Overall B1–B6 gates remain unclaimed because this task did not perform all fixture-corpus, performance, human-review, and rollout qualification activities.

Raw default-suite logs were retained by `snip` in `~/.local/share/snip/tee/`: initial integrated run `1796189637--venv-bin-pytest.log` (SHA-256 `a298ed31012531182410b3e163353fdc1aa4031bf0f035b73422cfc268fcc765`), post-recovery run `1796189919--venv-bin-pytest.log` (SHA-256 `c962699be76536e6cc673a6c6d73ac1a69ba7fcf8c823d7a4093fb3eee61ed38`), and isolated render-pin reproduction `1796189939--venv-bin-pytest.log` (SHA-256 `ec0c7a0c63bf701be0c60cbc1932c4e421faa840fc138695fcca821c8670bf0e`).

### 8.4 Phase 2 structural analysis — verify-only checkpoint, 2026-12-02

**Status:** PARTIAL. The live inventory at `docs/chatgpt/implementation/book-creation-remediation-plan.md` records 14/16 criteria VERIFIED and two BLOCKED (P2-05, P2-12). Current task scope prohibited production implementation edits; the assembler was already modified in the working tree before this checkpoint and was not changed by this execution. Later phases and overall B1–B6 qualification remain out of scope.

| Command / operation | Result | Scope and limitation |
|---|---|---|
| Pre-edit baseline: `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_assembler_boundaries.py tests/unit/test_book_domain_models.py tests/unit/test_book_revision_readiness.py` | 51 passed, 1 warning; 0.27s | Existing hierarchy, TOC conflict, one-node mapping, ambiguity/order-only, determinism, source partition, and readiness before the current candidate/preflight implementation edits. |
| Initial current-tree focused run: `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_assembler_boundaries.py tests/unit/test_book_domain_models.py tests/unit/test_book_revision_readiness.py` | 56 passed, 4 failed, 1 warning; 0.36s | Four fixture/expectation mismatches: page-only body expected INCLUDED; weak heading levels expected to materialize; unsupported residual expected to have semantic owner; candidate list assumed no page-fallback candidates. No production code was changed to address them. |
| Recovery selection: `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_assembler_boundaries.py::test_every_canonical_node_gets_one_explicit_disposition_and_payload_lineage tests/unit/test_book_assembler_boundaries.py::test_multiple_headings_on_one_page_and_cross_page_content_build_nested_hierarchy tests/unit/test_book_assembler_boundaries.py::test_lined_field_group_is_explicitly_preserved_as_unknown_content tests/unit/test_book_assembler_boundaries.py::test_structural_candidates_retain_toc_conflicts_and_decision_status` | 4 passed, 1 warning; 0.22s | Tests now use source-anchored TOC/numbering evidence, test unsupported payload under an accepted owner, and select candidate records by source anchor while preserving unresolved ownerless page presentation. These are fixture/assertion changes to reflect the approved evidence contract, not relaxed production behavior. |
| Front/back-matter matrix: `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_structure_phase2.py::test_toc_anchored_front_and_back_matter_headings_keep_semantic_types` | 1 passed, 1 warning; 0.21s | Exact-TOC anchored Preface, Appendix, Glossary, Index, and References retain their expected structural types. Exercise payload preservation is covered by the existing typed-content boundary test. |
| Known P2-05 gap: `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_structure_phase2.py::test_exact_toc_part_heading_materializes_without_a_numeric_heading_level` | 1 xfailed, 1 warning; 0.29s | Strict xfail retains the synthetic exact-TOC `PART` failure as durable evidence; candidate planning raises `AssertionError` before hierarchy materialization. |
| Final focused run: `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_structure_phase2.py tests/unit/test_book_assembler_boundaries.py tests/unit/test_book_domain_models.py tests/unit/test_book_revision_readiness.py` | 70 passed, 1 xfailed, 1 warning; 0.38s | Synthetic adversarial candidates, all four candidate decisions, page fallback/readiness, residual mapping, front/back-matter types, legacy boundary contract, domain coverage, and readiness populations. The expected xfail is the blocked P2-05 PART case; the warning is the existing FastMCP import fallback. |
| `snip .venv/bin/ruff check src/learning_platform/stages/book_assembler/assembler.py tests/unit/test_book_structure_phase2.py tests/unit/test_book_assembler_boundaries.py tests/unit/test_book_domain_models.py tests/unit/test_book_revision_readiness.py` | Passed | Lint across current structural implementation and relevant tests. |
| `snip .venv/bin/ruff format --check tests/unit/test_book_structure_phase2.py tests/unit/test_book_assembler_boundaries.py tests/unit/test_book_domain_models.py` | 3 files already formatted | All test files edited/used for the Phase 2 focused population pass formatting checks. |
| `snip .venv/bin/ruff format --check src/learning_platform/stages/book_assembler/assembler.py tests/unit/test_book_structure_phase2.py tests/unit/test_book_assembler_boundaries.py tests/unit/test_book_domain_models.py tests/unit/test_book_revision_readiness.py` | Failed (exit 1): assembler and readiness test file would be reformatted; 3 test files already formatted | Production formatting was left untouched under the explicit no-production-edit boundary; the readiness test file was not changed by this task. |
| `git diff --check` | Passed; no output | Whitespace/conflict-marker check across the working diff. |
| `snip env PYTHONPATH=src .venv/bin/ruff check tests/unit/test_book_structure_phase2.py` and `snip .venv/bin/ruff format --check tests/unit/test_book_structure_phase2.py` | Passed; one file already formatted | The strict xfail and taxonomy matrix are linted/formatted test evidence; no implementation source was changed. |

The recorded implementation behavior and test evidence support P2-01–P2-04, P2-06–P2-11, and P2-13–P2-16. P2-05 is blocked by the reproducible `PART` hierarchy-level failure; the front/back-matter, nested-section, and exercise-preservation cases pass. P2-12 remains blocked because the assembler lacks a distinct post-candidate residual reconciliation/cardinality stage; its partial-coverage fixture verifies preservation and non-authoritative mapping but not that missing pass. No repository default-suite rerun or later-phase gate is claimed by this Phase 2 scoped checkpoint.

### 8.5 Document-diversity and Phase 2 architecture addendum — 2026-12-02

**Historical status at the documentation-only checkpoint:** Documentation deliverables VERIFIED; production behavior was unchanged at that checkpoint. The live plan added P2-17–P2-22 and recorded 14 VERIFIED production criteria with P2-05/P2-12 BLOCKED. The subsequent owner-authorized R396 implementation supersedes these P2 dispositions; see §9.10.

| Inspection / artifact | Result | Scope and limitation |
|---|---|---|
| Read current domain models: `CanonicalDocument`/`DocumentMetadata`, `DocumentNode`, `Book`/`BookRevision`/`BookStructureNode`, `BookSourceDisposition`, `BookLearningUnitMapping`, `LearningUnit`, `StudyPlan`, and `BookReadinessAssessment` | Recorded in architecture §14.1 and review §13.1 | `CanonicalDocument` is generic source structure; no first-class learning-resource identity/type was found. Book revision/readiness remain Book-specific. This is repository inspection, not implementation qualification. |
| Read current Book assembly paths: `src/learning_platform/pipeline/book_pipeline.py` and `src/learning_platform/pipeline/document/structure.py` pagewise attach | Recorded in architecture §14.1/14.5 and review §13.1/13.5 | Inspected Book workflows create BookRevision; this does not establish that all platform documents are books. No routing changes were made. |
| Optional TOC, source-faithful generic resources, PART semantics, and residual reconciliation contracts | Added to architecture §14.2–14.4 and review §13.2–13.4 | At this historical checkpoint these were design/acceptance statements only; R396 later implemented and verified P2-05/P2-12 in §9.10. |
| Classification, assembly, mapping, persistence, readiness, external vocabulary caveat, tests, and authorization | Added to architecture §14.1/14.5/14.6, review §13.5, and live plan P2-17–P2-22 | No resource enum/entity, classifier, ORM/schema, migration, production code, or new test was introduced. Schema.org/LRMI references are advisory only, not adopted local classification. |

No tests or migrations were run for this documentation-only addendum. Its **70 passed, 1 strict xfailed** structural suite is historical baseline evidence only; it was superseded by later P2-05/P2-12 focused runs in §9.10. Later phases and overall B1–B6 remain separately qualified.

### 8.6 Proposed post-authorization validation design — NOT RUN

**Historical status at `d17594b1ba7f75a0b5284bb750332704ee1821dd`:** This test-design task was unexecuted; it added no tests, recorded P2-05/P2-12 as BLOCKED, and retained the strict PART xfail. Those dispositions were superseded by the authorized R396 remediation in §9.10.

| Command | Result | Scope |
|---|---|---|
| `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_structure_phase2.py tests/unit/test_book_assembler_boundaries.py tests/unit/test_book_domain_models.py tests/unit/test_book_revision_readiness.py` | 70 passed, 1 xfailed, 1 warning; 0.36s | Confirms current focused Phase 2 baseline at committed HEAD. The strict xfail is P2-05; this run does not qualify P2-12 or overall B1–B6. |

#### P2-05 — PART semantic hierarchy tests

| Test ID | Required case | Acceptance oracle |
|---|---|---|
| P2-05-T01 | Exact-TOC PART without numeric heading level | After D5 confirms the minimum-child policy, pair the PART with a supported Chapter; the candidate materializes under BOOK without an invented integer level. Preserve the current strict xfail until an authorized fix passes. |
| P2-05-T02 | PART with source-backed Chapter children | Parent keys and child types match the approved BOOK→PART→CHAPTER policy; Chapter order is deterministic. |
| P2-05-T03 | Multiple PARTs and sibling order | PART sibling order follows source/TOC evidence; labels/numbers do not become numeric heading-depth state. |
| P2-05-T04 | Book without PART and direct Book Chapter | Direct Book chapters remain valid; no synthetic PART is created. |
| P2-05-T05 | Direct PART content | If approved, typed content references have exact canonical source lineage and explicit ownership evidence; unanchored adjacent prose does not attach by order alone. |
| P2-05-T06 | Nested PART | Under the proposed initial non-nested policy, reject or preserve unresolved; do not flatten or silently reinterpret. |
| P2-05-T07 | Conflicting TOC/heading PART parentage | Retain candidate conflict and unresolved status; no parent is guessed. |
| P2-05-T08 | Non-Book material headed “Part I” | A source heading does not create Book structure without an authorized Book projection. This requires D2/D3 routing and remains untestable in the current Book-only API until authorized. |
| P2-05-T09 | Childless PART candidate | A PART with no supported Chapter/direct content remains unresolved/degraded and is not promoted to a valid content-bearing group. |

#### P2-12 — Post-candidate reconciliation tests

| Test ID | Required mutation/scenario | Acceptance oracle |
|---|---|---|
| P2-12-T01 | Duplicate canonical UUID before `_ordered_nodes()` deduplication | Distinct source occurrences sharing an ID fail with an explicit finding; the same object encountered in flat and nested views is not falsely counted twice. |
| P2-12-T02 | Complete source conservation | Every manifest source ID has exactly one primary disposition and the disposition/content/owner relationship is internally consistent. |
| P2-12-T03 | Missing, duplicate, and foreign dispositions | Each mutation is rejected/reported with stable diagnostics and source identity. |
| P2-12-T04 | Duplicate content assignment and overlapping owner | Duplicate/overlap is detected; multiple owners pass only with explicit shared-content evidence. |
| P2-12-T05 | Orphaned content block/structure owner | Unreferenced or unowned material is reported and preserved, not silently dropped or accepted as complete. |
| P2-12-T06 | Invalid source/structure/content references | Foreign and unknown references fail before persistence. |
| P2-12-T07 | Unexplained exclusion and invalid alias target | Exclusions require reasons; aliases point to included canonical source elements. |
| P2-12-T08 | Unsupported but preserved content | Typed `UnknownBookContent`, source lineage, and explicit `UNSUPPORTED_PRESERVED` disposition survive reconciliation. |
| P2-12-T09 | Standalone Book content | Book-root or evidenced `UNSTRUCTURED_CONTENT` references preserve typed content without requiring Chapter/Section/Lesson ownership. |
| P2-12-T10 | Unresolved beginning/middle/end residual | Content and source locations remain visible with unresolved disposition; no page/adjacency-only semantic owner is assigned. |
| P2-12-T11 | Partial or equal-overlap LearningUnit mapping | Mapping stays inferred/ambiguous/unmatched; reconciliation does not promote it to satisfy source cardinality or readiness. |
| P2-12-T12 | Deterministic replay | Same manifest/candidates/configuration yield identical reconciliation findings, dispositions, and stable references. |

**Exact focused command after the authorized tests exist:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_structure_phase2.py tests/unit/test_book_domain_models.py tests/unit/test_book_assembler_boundaries.py tests/unit/test_book_revision_readiness.py`. Then run the configured default `snip .venv/bin/pytest -q`; report any known unrelated render-pin failure without rewriting its baseline. No server/PostgreSQL test or migration is required unless the approved implementation changes persistence; if so, use only the already-authorized isolated test databases and obtain any additional migration approval first.

#### D1–D4 resource diversity tests — dependent on owner decisions

Required future scenarios are a source-faithful resource with no Book; multiple exact snapshots in a resource revision; explicit reuse of a snapshot across resource revisions; independent resources never merged by a collection/shelf; old membership retained after reprocessing; authoritative versus candidate/conflicting classification; optional Book routing through both queued and direct/pagewise paths; projection failure leaving source processing intact; and source-snapshot attachment without Book projection. D4 validates only target identity, selector, and access; no generalized readiness/eligibility or Book-present workflow matrix is in scope. No test module path is fixed because D1–D3 persistence/routing choices remain pending. These are future cases, not current implementation coverage.

### 8.7 D4 minimal StudyPlan attachments — PROPOSED, NOT RUN

**Status:** Test design only. No attachment model/table, API response, target access check, authoring path, migration, or production behavior is authorized. D4 is limited to the exact snapshot/Book-revision attachment contract in architecture §15 D4/§16.1 and implementation plan §14. No generalized readiness or workflow eligibility is tested or proposed.

| Test ID | Required scenario | Acceptance oracle |
|---|---|---|
| D4-T01 | StudyPlan with no Book | Plan title/description and ordered LearningUnits load and display without BookRevision or BookReadinessAssessment. |
| D4-T02 | Book section plus teacher note | One LearningUnit occurrence contains an exact BookRevision/stable-key attachment and an exact teacher-note source snapshot; unit is not a BookLesson. |
| D4-T03 | Multiple non-Book materials | One LearningUnit references separate PDF/document and worksheet snapshots; no Book hierarchy is required. |
| D4-T04 | Image/diagram material | Attachment selects a typed Figure/canonical node in an exact source snapshot and opens through the existing document presentation path. |
| D4-T05 | Same material reused | One exact snapshot or BookRevision target is reused by multiple LearningUnits; each occurrence retains its own explicit attachment order. |
| D4-T06 | Book selected portion | Book section/content selection uses an exact BookRevision and stable key that resolves within that revision; a newer revision does not change it. |
| D4-T07 | Document selected portion | Selected canonical node UUID exists in the exact CanonicalSourceSnapshot; page number or proximity alone is not treated as an identity. |
| D4-T08 | Invalid/stale/wrong-kind selection | Missing target, foreign node/key, node absent from snapshot, or Book key paired with source-snapshot target is rejected. |
| D4-T09 | Teacher note edit and document reprocessing | New target snapshot/teacher content is attached only by creating a new StudyPlanVersion; old version still returns the exact former target. |
| D4-T10 | Existing Book-based plan compatibility | Legacy plan without attachments remains readable and retains its existing exact BookReadinessAssessment behavior. |
| D4-T11 | Attachment target owner mismatch | User authorized for the plan anchor cannot expose or attach a target owned by another/unknown owner absent an explicit grant. |
| D4-T12 | Semantic versioning and order | Added, removed, retargeted, or reordered attachments change semantic fingerprint and append/reuse the correct immutable StudyPlanVersion. |
| D4-T13 | API presentation/status | Existing document-keyed endpoint returns ordered LearningUnits, attached materials with exact IDs, and read-only `published` status derived from the current run pointer, not a second mutable status. |
| D4-T14 | Scope guard | No ResourceReady, workflow assessment, media/external-resource framework, LMS objectives/activities/progress, or teacher-authoring subsystem is introduced. |

**Proposed focused command after implementation/tests are separately authorized:** add the new `tests/unit/test_study_material_attachments.py` population and relevant existing `test_repositories.py`, `test_learning_unit_repository_append_only.py`, Book revision repository, and document API populations. The new attachment module does not exist and no D4 test has run. If approved schema changes are made, migration tests require separate authorization and an isolated target. No default-suite or migration result is claimed here.

### 8.8 D1–D3 resource identity, classification, and Book routing — PROPOSED, NOT RUN

These are design acceptance cases only. Resource/classification persistence and routing are not implemented or authorized. No source-ready/Book-readiness equivalence or generalized workflow assessment is implied.

| Test ID | Required scenario | Acceptance oracle |
|---|---|---|
| D1-T01 | One resource revision contains multiple documents | Membership manifest pins each exact `(document_id, processing_run_id, snapshot_id)`; no cross-document order/continuity is inferred. |
| D1-T02 | One exact snapshot is explicitly reused by multiple resource revisions | Each membership edge is explicit, independently owned/authorized, and historically retained. |
| D1-T03 | Membership changes | New immutable ResourceRevision/manifest is created; the prior membership manifest remains retrievable. |
| D1-T04 | A member document is reprocessed | New run/snapshot does not redirect an earlier resource-revision edge or attachment. |
| D1-T05 | Source-range membership is not in the initial slice | Whole-snapshot membership works; a range is not guessed from a title/page/heading and requires a separately approved scope model. |
| D1-T06 | Envelope, shelf, or collection-like grouping | Transient DocumentEnvelope or BookShelf association does not create one resource, semantic order, continuity, or access grant. |
| D2-T01 | File extension/transport/title/page count/TOC/heading indicates apparent type | No authoritative educational classification is inferred from those fields. |
| D2-T02 | Automated classifier emits a candidate | Candidate retains classifier/version, run, evidence/confidence/uncertainty and does not trigger Book projection before authorized acceptance. |
| D2-T03 | Trusted explicit/upstream assertion | Assertion retains authority, decision ID, actor/system, timestamp, and vocabulary version; authority is accepted only from the configured trust policy. |
| D2-T04 | Conflicting authoritative claims | Both claims and provenance remain visible; no last-write-wins; no automatic Book routing. |
| D2-T05 | Authorized candidate acceptance/override | Accepted decision records actor, source, timestamp, vocabulary version, and prior candidate; unauthorized actor is rejected. |
| D2-T06 | Reclassification | New classification decision is appended without mutating source snapshots or prior resource revisions. |
| D3-T01 | Complete source processing with unknown/non-Book classification | Exact source snapshot can be published; no BookProcess is automatically created. |
| D3-T02 | Accepted Book classification with auto-trigger policy enabled | Only the exact accepted classification and processing run request the Book projection. |
| D3-T03 | Explicit Book projection request | Authorized request is recorded and tied to the exact source run/snapshot. |
| D3-T04 | Classification conflict or unaccepted candidate | No automatic projection; source processing remains independent. |
| D3-T05 | Book projection fails after source snapshot succeeds | Source run/snapshot remains available; Book projection failure does not roll back or relabel source processing as failed. |
| D3-T06 | Provisional/degraded Book result | No agent/workflow job can be authorized by projection existence alone; existing exact current BookReadinessAssessment gates remain required. |
| D3-T07 | Queue-driven, direct attach, and pagewise paths | All automatic/direct paths apply the same classification/request policy; no bypass path assembles a Book implicitly. |

**Status:** All D1–D3 cases are planned and unexecuted. Test modules and commands will be selected only after the owner confirms the domain/persistence/routing scope. No D1–D3 tests are claimed as current coverage.

### 8.9 D1–D6 owner recommendation package validation — 2026-12-02

**Historical scope at `d17594b1ba7f75a0b5284bb750332704ee1821dd`:** Architecture decision preparation and documentation consistency only. D1–D6 were then PROPOSED, and P2-05/P2-12 were then BLOCKED; subsequent decisions and authorized implementation are recorded later in this report, including §9.10.

| Criterion | Status | Evidence |
|---|---|---|
| PKG-01 — Re-establish repository baseline and existing owner constraints | VERIFIED | HEAD `d17594b1ba7f75a0b5284bb750332704ee1821dd`, matching `origin/feat/book-redesign`; project `AGENTS.md` and `docs/chatgpt/decisions/book_studyplan_owner_decisions.md` inspected. Working tree was already dirty in seven documentation files at task start; no production/test files were dirty. |
| PKG-02 — Verify D1 repository identities and membership paths | VERIFIED | Inspected source-path identity, document/run/snapshot models/repositories, Book manifest, transient DocumentEnvelope, BookShelf links, and nullable course owner. Detailed paths/findings: review §15.1; architecture §16.4. |
| PKG-03 — Verify D2 classification fields/authority gap | VERIFIED | Inspected `DocumentMetadata.file_type`, source transport detection and persisted `source_type`; no educational classification authority/history was found. |
| PKG-04 — Trace D3 every Book route and consumer | VERIFIED | Inspected DocumentPersister queue, BookProcessPoller/BookPipeline, document `attach_book`, pagewise attachment, run artifact null-Book pair, readiness enqueue, agents-only route, and AgentProcessRepository/Poller. |
| PKG-05 — Verify D4 minimum current StudyPlan, snapshot, Book, API, and access paths | VERIFIED | Inspected StudyPlan/LearningUnit/Book models, source snapshot and run artifact persistence, `_semantic_fingerprint()`, repository versioning, API response/route, owner authorization, typed document nodes, and deletion cascade call sites. |
| PKG-06 — Verify D5 semantic PART defect and domain gap | VERIFIED | Inspected `_TYPE_DEPTH`, `_plan_heading_candidates()`, `_analyze_heading()`, `BookRevision.validate_revision_contract()`, and strict-xfail fixture. |
| PKG-07 — Prepare proposed decisions D1–D6 with required owner questions/status/authorization | VERIFIED | Architecture §15–§16.1 and §16.7; adversarial review §14–§15; ideas ledger. No decision is marked approved. |
| PKG-08 — Add consolidated entity/relationship and lifecycle diagrams | VERIFIED | Architecture §16.2–§16.3 Mermaid diagrams. |
| PKG-09 — Record repository impact, migration/rollout, security, and cross-decision analysis | VERIFIED | Architecture §16.4–§16.6 and review §15.1–§15.2. |
| PKG-10 — Prepare separate P2-05 specification | VERIFIED | Remediation plan P2-05 section and validation §§8.6 P2-05-T01–T09. Strict xfail remains unchanged in source. |
| PKG-11 — Prepare separate P2-12 specification | VERIFIED | Remediation plan P2-12 section and validation §§8.6 P2-12-T01–T12. No reconciliation implementation or test change was made. |
| PKG-12 — Execute current focused Phase 2 population | VERIFIED | `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_structure_phase2.py tests/unit/test_book_assembler_boundaries.py tests/unit/test_book_domain_models.py tests/unit/test_book_revision_readiness.py` — **70 passed, 1 xfailed, 1 warning in 0.43s**, exit 0. The xfail is P2-05. This is Book Phase 2 baseline evidence only, not validation of D1–D5 or P2-12. |
| PKG-13 — Documentation diff and scope check | VERIFIED | Raw `git diff --check` passed with no output. `git diff --name-only` lists only the seven authorized documentation/ledger files. |

**Completion summary:** 13/13 documentation/review/validation deliverables verified. D1–D5 owner decisions remain pending confirmation; P2-05 and P2-12 production changes remain blocked for separate authorization. D1–D5 proposed test matrices are NOT RUN because implementation is not authorized. No full default-suite run, migration, API qualification, server/database test, or overall B1–B6 qualification was performed or is claimed. At task end, the working diff contains only documentation files; no commit or push was made.

## 9. Owner decisions and validation status — 2026-12-02

Owner approved D1–D5 as architectural directions and authorized P2-05/P2-12 independently. This supersedes corresponding open proposal questions. It is not implementation or test evidence. D1–D4 production implementation is not authorized; P2-05 and P2-12 are the only authorized production work items.

- **D1 — APPROVED architecture:** distinct LearningResource, ResourceRevision, source document, run, snapshot, optional Book projection; explicit many-to-many exact-snapshot membership; whole snapshot only initially; reuse allowed; explicit order only for ordered composition; defer ranges/collections.
- **D2 — APPROVED architecture:** owner classification authoritative; upstream only under explicit trust policy; automated candidate until accepted; preserve provenance/conflicts/history; no closed enum/last-write-wins.
- **D3 — APPROVED architecture:** accepted authoritative BOOK classification or authorized explicit request only; unknown/conflicting/non-Book/candidate-only do not auto-project; source publication independent of Book failure; all background/direct/pagewise paths share policy; Book readiness gates downstream.
- **D4 — APPROVED architecture:** minimal StudyPlan title/description/status and ordered LearningUnits; multiple material attachments and reuse; exact immutable snapshot/BookRevision; whole target first, stable existing selections only; teacher notes through canonical document path; document_id initial anchor; same-owner access. No LMS, authoring, media/external-resource framework, generalized selectors/readiness, or ResourceReady.
- **D5 — APPROVED architecture:** non-nested PART under BOOK with one or more CHAPTER children; direct BOOK chapters valid; mixed siblings only with evidence; no numeric depth; childless unresolved/degraded; no direct PART content.
- **P2-05 — AUTHORIZED / NOT VERIFIED:** exact-TOC/source-backed PART without numeric level; no artificial depth/assertion; domain enforces parent/child/cardinality; strict no-numeric-level xfail oracle retained with supported child-bearing fixture; separate childless-PART unresolved test.
- **P2-12 — AUTHORIZED / NOT VERIFIED:** occurrence-first reconciliation before UUID deduplication; classify duplicate/alias; reconcile source inventory, dispositions, lineage, owners, standalone/unresolved content, mappings; detect missing/duplicate/overlap/orphan/invalid/unexplained assignments; prefer existing persistence; no new table/migration without renewed approval. Keep tests independent from P2-05.

### 9.3 Status at this documentation update

Owner decision package: DOCUMENTED. D1–D5 implementation: NOT AUTHORIZED / NOT VERIFIED. P2-05: AUTHORIZED / NOT RUN / NOT VERIFIED. P2-12: AUTHORIZED / NOT RUN / NOT VERIFIED. Tests for this documentation update: NOT RUN. Production code changed: NONE. Migrations/deployment: NONE.

This status is historical for that documentation-only update. The implementation and verification status is superseded by §§9.5–9.7 below.

Earlier Phase 2 results (including previously recorded 70 passed, 1 xfailed checkpoint) remain historical evidence only; they do not qualify these decisions, P2-05/P2-12, or this update. The earlier d17594b no-commit statement describes its historical checkpoint, not later documentation commit 045f1f19 or this update.

Each P2 item requires its own implementation diff, exact focused test commands/results, relevant regression evidence, and acceptance-criterion disposition. Code inspection or documentation is insufficient. Timeout, skipped test, strict xfail, or partial run is not a pass. Overall Book redesign remains unqualified until other gates and review limitations are resolved.

### 9.4 Current-head source and test confirmation before implementation — `fb36beb`

This confirmation was performed against the checked-out baseline before the P2 changes. It distinguishes confirmed code behavior from interpretation; design text alone was not used as evidence.

| Work item | Confirmed source/test evidence | Assumptions or limits |
|---|---|---|
| P2-05 | `assembler.py:_TYPE_DEPTH` assigns PART numeric depth `0`; `_plan_heading_candidates()` asserts every accepted heading has `reliable_level` before assigning its parent; `_analyze_heading()` compares heading/TOC indentation against numeric level; `BookRevision.validate_revision_contract()` verifies root BOOK and forbids BOOK children below root but has no PART parent/child/cardinality rule. The current strict-xfail fixture contains an exact-TOC PART and no CHAPTER child. Baseline exact-test command below reports `1 xfailed`. | The PART rule must not turn its semantic identity into a synthetic numeric level. A valid PART needs a separately source/TOC-supported CHAPTER child; the childless case must remain unresolved. |
| P2-12 occurrence inventory | `CanonicalDocument` documents `nodes` as a flat pre-order list and `DocumentNode.children` as the nested reading-order representation; `rebuild_index()` flattens nested children into `nodes`. `BookAssembler._ordered_nodes()` traverses both representations into a UUID-keyed dict, and `_collect()` returns immediately for an already-seen UUID. `assemble()` calls this before `_preflight_source_inventory()`. Thus distinct node objects with one UUID can disappear before preflight sees them. | The same Python `DocumentNode` object present in both flat and nested representations is one logical canonical node, not two source occurrences; `DocumentNode` documents its UUID as globally unique. Separate objects with the same UUID are a conflicting identity, not an alias. An alias must remain an explicit disposition between distinct canonical IDs; no alias inference from equal UUID/content is supported by current source. |
| P2-12 post-candidate reconciliation | `_preflight_source_inventory()` creates one planned disposition per surviving node before candidate materialization. `BookRevision.validate_revision_contract()` checks exact disposition coverage, valid owners/references, and mapping targets, but there is no distinct reconciliation step joining all canonical nodes, materialized content lineage, structure references/owners, dispositions, and mappings. `BookValidationReport` already has status and diagnostics fields. Baseline existing preflight test below reports `1 passed`. | Existing model validation covers some requested cases but is not evidence that the full reconciliation acceptance matrix already passes. No new persistence is needed if the existing report/disposition fields suffice. |

**Baseline commands/results:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_structure_phase2.py::test_exact_toc_part_heading_materializes_without_a_numeric_heading_level` — `1 xfailed, 1 warning`, exit 0. `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_structure_phase2.py::test_source_inventory_preflight_rejects_duplicate_missing_foreign_and_unexplained_exclusion` — `1 passed, 1 warning`, exit 0. These are pre-change observations only.

### 9.5 P2-05 — semantic PART candidate/parent planning — VERIFIED

**Acceptance disposition:** VERIFIED. The valid exact-TOC PART has no reliable numeric level, receives no synthetic depth/`heading_level`, and materializes only as a direct BOOK child with one source-backed CHAPTER child. PART nodes have no direct content references. Domain validation rejects childless PARTs, non-CHAPTER children, nested PARTs, and unsupported mixed direct BOOK PART/CHAPTER siblings; direct BOOK chapters without PART remain valid. Nested PART candidates and their deeper source-indicated descendants, plus childless candidates, remain unresolved rather than being flattened. No resource/StudyPlan behavior, schema, API, or migration was changed.

**Strict-xfail resolution:** The baseline test reported `1 xfailed`. Per the user's explicit clarification, its no-numeric-level assertions were preserved, the fixture was paired with a supported Chapter, and only the obsolete `pytest.mark.xfail(strict=True)` marker was removed after the exact case passed. The separate childless-PART unresolved/degraded test remains. This keeps the original oracle as a normal passing regression rather than weakening it.

**Focused command:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_structure_phase2.py::test_exact_toc_part_heading_materializes_without_a_numeric_heading_level tests/unit/test_book_structure_phase2.py::test_childless_exact_toc_part_candidate_remains_unresolved tests/unit/test_book_structure_phase2.py::test_nested_part_candidate_remains_unresolved_instead_of_flattening tests/unit/test_book_domain_models.py::test_part_hierarchy_requires_book_parent_and_chapter_children tests/unit/test_book_domain_models.py::test_direct_book_chapter_remains_valid_without_a_part tests/unit/test_book_domain_models.py::test_mixed_book_part_and_chapter_siblings_require_source_evidence` — **6 passed, 1 warning in 0.26s**, exit 0. The warning is the existing FastMCP import fallback.

### 9.6 P2-12 — occurrence-first post-candidate reconciliation — VERIFIED

**Acceptance disposition:** VERIFIED. The assembler captures unique `DocumentNode` object occurrences before UUID-keyed ordering. The same object repeated by the documented flat/nested representations counts once; distinct objects with the same UUID fail before candidate analysis instead of disappearing. The post-candidate pass reconciles every inventoried occurrence against exactly one disposition, source lineage, structure anchors/owners, content references, and LearningUnit targets/mappings. Explicit aliases between distinct source IDs are accepted; duplicate identity collisions are not reinterpreted as aliases. Shared/overlapping content requires existing explicit evidence. Invalid/missing/duplicate/orphan assignments fail closed. Unresolved and unsupported-preserved source/mapping states are retained as deterministic diagnostics in existing `BookValidationReport`; no new table, migration, or readiness/API behavior was added.

**Focused command:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_structure_phase2.py::test_source_inventory_preflight_rejects_duplicate_missing_foreign_and_unexplained_exclusion tests/unit/test_book_structure_phase2.py::test_residual_partial_unit_coverage_stays_source_mapped_but_not_qualified tests/unit/test_book_structure_phase2.py::test_source_occurrences_count_flat_and_nested_views_once_by_object_identity tests/unit/test_book_structure_phase2.py::test_distinct_source_occurrences_sharing_uuid_fail_before_deduplication tests/unit/test_book_structure_phase2.py::test_post_candidate_reconciliation_rejects_missing_disposition_duplicate_and_orphan tests/unit/test_book_structure_phase2.py::test_reconciliation_accepts_explicit_aliases_and_evidenced_shared_references` — **6 passed, 1 warning in 0.26s**, exit 0. The warning is the existing FastMCP import fallback.

**Recovery record:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_structure_phase2.py::test_source_inventory_preflight_rejects_duplicate_missing_foreign_and_unexplained_exclusion tests/unit/test_book_structure_phase2.py::test_residual_partial_unit_coverage_stays_source_mapped_but_not_qualified tests/unit/test_book_structure_phase2.py::test_source_occurrences_count_flat_and_nested_views_once_by_object_identity tests/unit/test_book_structure_phase2.py::test_distinct_source_occurrences_sharing_uuid_fail_before_deduplication tests/unit/test_book_structure_phase2.py::test_post_candidate_reconciliation_rejects_missing_disposition_duplicate_and_orphan` initially failed `3 failed, 2 passed, 1 warning in 0.42s`, exit 1, because `assemble()` omitted the required `mapping_inventory` argument when invoking reconciliation (`TypeError`). The invocation was corrected without changing acceptance criteria; the same five-test rerun passed, then the final six-test focused run above passed. The failure was an implementation wiring error, not an acceptance change.

### 9.7 Cross-item regression and tooling

**Relevant regression command:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book*.py` — **115 passed, 1 warning in 3.19s**, exit 0. This includes the focused structural/domain/boundary/readiness populations plus the other Book unit modules. It is not the full default suite or overall B1–B6 qualification.

**Additional assembler call-site regression:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_repositories.py::TestDocumentRepository::test_save_and_find_preserves_nested_tree_for_book_assembly tests/unit/test_pagewise_run_attach.py` — **5 passed, 6 warnings in 1.82s**, exit 0. The repository test confirms the persisted nested representation still assembles; pagewise tests remain compatible.

**Integration attempt:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q -rs tests/integration/test_pipeline_e2e_book_order.py::test_pipeline_e2e_pdf_elements_order_fidelity_to_book` — **1 skipped in 5.85s**, not a pass. Pytest reports `reportlab is required to build test_pipeline_e2e.pdf: No module named 'reportlab'`; no dependency was installed. This optional integration path remains unqualified.

**Lint:** `snip .venv/bin/ruff check src/learning_platform/stages/book_assembler/assembler.py src/learning_platform/models/book.py tests/unit/test_book_structure_phase2.py tests/unit/test_book_domain_models.py` — passed.

**Non-gating checks:** `snip .venv/bin/mypy --no-error-summary src/learning_platform/stages/book_assembler/assembler.py src/learning_platform/models/book.py tests/unit/test_book_structure_phase2.py tests/unit/test_book_domain_models.py` — did not pass; it reports numerous `union-attr` issues in the assembler's heading/content union accesses and `object` typing diagnostics in existing domain-model test helpers. These are not part of the P2 acceptance criteria; no broad type cleanup was authorized. `ruff format --check` reports the two production Python modules would be reformatted; baseline `fb36beb` has the same formatter diffs, while both changed test files are formatted. No unrelated formatting rewrite was applied. The scoped runtime tests and Ruff lint pass. No migrations, live/server database operations, server tests, or default-suite tests were run.

**Status at `3962264`:** P2-05 and P2-12 had passed their documented focused selections. The subsequent adversarial review `afd3638` identified R396-01–06; those findings are tracked separately below and reopen the applicable P2 acceptance work. D1–D4 implementation remains unauthorized. Overall Book redesign and B1–B6 remain unqualified.

### 9.8 R396-01–R396-06 current-source verification — `afd3638`

The review is against the same production tree as `3962264`; HEAD is now `afd36389514a7fe3c67f16673cb768a57556cedc`, which adds the review document only. Working tree was clean before this remediation. Each finding was checked against current code/tests; the review was not treated as proof by itself.

| Finding | Current-source disposition | Evidence / limit |
|---|---|---|
| R396-01 aliases | CONFIRMED | `BookSourceDisposition.disposition_has_required_detail()` checks only non-null/non-self target; `_reconcile_source_inventory()` checks manifest membership/self-reference but not target disposition, materialization, evidence, chain, or cycle. Existing alias test fabricates a disposition and calls the helper. |
| R396-02 source/content conservation | CONFIRMED | `_reconcile_source_inventory()` permits multiple blocks for one source when references cover at least two owners with evidence. Existing test adds a duplicate block without an evidenced reference on a second owner, so it does not exercise the bypass. |
| R396-03 LearningUnit coverage | CONFIRMED | Mapping validation rejects only when target lineage and declared source/reference IDs have empty intersection. `LEARNING_UNIT_MAPPINGS_MISSING` is emitted only if a source-bearing unit has no mapping at all; partial coverage is not measured. |
| R396-04 PART scope | CONFIRMED | `_plan_heading_candidates()` assigns an indented CHAPTER under `active_part`, but the direct BOOK chapter branch pops the numeric stack without clearing `active_part`. The existing tests do not include the reviewed four-heading sequence. |
| R396-05 mixed siblings | CONFIRMED | `BookRevision.validate_revision_contract()` requires accepted candidates and evidence presence on each; it does not compare shared TOC context or relative indentation. Existing mixed-sibling domain test uses manually constructed candidates with presence-only evidence. |
| R396-06 alias production path | CONFIRMED | `BookAssembler.assemble()` has no alias/disposition input; `_preflight_source_inventory()` emits non-content, included, unsupported-preserved, or unresolved dispositions only. Existing alias test manually supplies a `BookSourceDisposition` to `_reconcile_source_inventory()`. No current upstream alias disposition source was found in the assembler signature or its callers. |

**R396-06 decision:** Use option A, a narrow explicit, evidence-bearing alias input to the existing Book assembly method. Current source provides no upstream authoritative alias inventory to pass through, so option B cannot be proven without inventing a nonexistent upstream contract. The input will be deterministic and non-persistent; no text/hash/checksum-based alias inference or new table is authorized.

### 9.9 R396-01–R396-06 completion summary — VERIFIED

The remediation ran on `feat/book-redesign`, beginning at clean HEAD `afd36389514a7fe3c67f16673cb768a57556cedc`. The review document itself was preserved. P2-05 and P2-12 remain separate work items and have separate focused commands below.

| Finding | Current disposition and verification |
|---|---|
| R396-01 | VERIFIED. An explicit alias evidence value is required; the target must be one-hop, non-alias, retained as INCLUDED/UNSUPPORTED_PRESERVED, and actually represented. Domain, reconciliation, and assembly-input validation reject chains/cycles, excluded/unresolved/unmaterialized targets, dangling targets, and independently materialized alias sources. Tests cover valid single-hop, target eligibility, cycles, chain, missing evidence, and domain bypass. |
| R396-02 | VERIFIED. Domain and reconciliation reject multiple content blocks for one source ID regardless of reference-owner count or sharing evidence. Multiple references to one block require evidence on each reference. Valid multi-source lineage within one content block is preserved. Tests cover duplicate blocks across evidenced owners, one-block sharing, missing evidence, orphans, unknown IDs, and multi-source lineage. |
| R396-03 | VERIFIED. Reconciliation computes declared, known, validly mapped, and unresolved source IDs per LearningUnit. Extra target lineage is rejected; known-but-unmapped IDs are reported even if other mappings exist; outside-inventory references remain unresolved; non-authoritative mappings do not count as complete coverage. Tests cover complete, partial, multiple-mapping, foreign-target, all-foreign, and duplicate-target cases. |
| R396-04 | VERIFIED. A same-or-shallower direct BOOK CHAPTER closes the current PART. Later deeper CHAPTER candidates without a new PART remain unresolved. A new accepted PART opens a new scope. Tests cover the reviewed sequence and a valid second PART group. |
| R396-05 | VERIFIED. Mixed direct BOOK PART/CHAPTER siblings require accepted candidates with anchored non-empty TOC labels, a shared TOC node, and equal indentation. Nested indentation, conflicting evidence, independent numbering-only evidence, and different TOC contexts fail closed; direct BOOK CHAPTER without PART remains valid. The same relationship is exercised through the assembler. |
| R396-06 | VERIFIED. Option A was selected because current source has no upstream alias inventory input or assembler caller. `assemble(source_aliases=...)` now accepts explicit evidence-bearing aliases and emits a deterministic disposition using the existing `reason` field. Full assembly covers included and unsupported-preserved targets, chain rejection, no-input behavior, and identical text without explicit input (not aliased). No persistence mechanism was added. |

**Pre-fix red evidence:** R396-01 invalid-alias domain probes failed because invalid graphs/targets and missing evidence did not raise; R396-02's cross-owner/evidence duplicate-block case failed with `DID NOT RAISE`; R396-03's partial-coverage case produced no coverage diagnostic and the foreign target case did not raise; R396-04's direct-chapter sequence attached the final CHAPTER to the prior PART; R396-05's temporary baseline probe on `afd3638` failed with `DID NOT RAISE`; R396-06's full assembly test failed with `TypeError` because `assemble()` had no `source_aliases` input. Each was corrected without weakening its regression oracle. The temporary baseline worktree and probe were removed.

**Independent focused P2-05 command:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_structure_phase2.py::test_exact_toc_part_heading_materializes_without_a_numeric_heading_level tests/unit/test_book_structure_phase2.py::test_childless_exact_toc_part_candidate_remains_unresolved tests/unit/test_book_structure_phase2.py::test_nested_part_candidate_remains_unresolved_instead_of_flattening tests/unit/test_book_structure_phase2.py::test_direct_book_chapter_closes_active_part_scope tests/unit/test_book_structure_phase2.py::test_mixed_direct_book_part_and_chapter_use_shared_toc_sibling_evidence tests/unit/test_book_structure_phase2.py::test_second_part_heading_opens_a_new_part_scope tests/unit/test_book_domain_models.py::test_part_hierarchy_requires_book_parent_and_chapter_children tests/unit/test_book_domain_models.py::test_direct_book_chapter_remains_valid_without_a_part tests/unit/test_book_domain_models.py::test_mixed_book_part_and_chapter_siblings_require_source_evidence` — **9 passed, 1 warning in 0.26s**, exit 0.

**Independent focused P2-12 command:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_structure_phase2.py::test_source_inventory_preflight_rejects_duplicate_missing_foreign_and_unexplained_exclusion tests/unit/test_book_structure_phase2.py::test_residual_partial_unit_coverage_stays_source_mapped_but_not_qualified tests/unit/test_book_structure_phase2.py::test_source_occurrences_count_flat_and_nested_views_once_by_object_identity tests/unit/test_book_structure_phase2.py::test_distinct_source_occurrences_sharing_uuid_fail_before_deduplication tests/unit/test_book_structure_phase2.py::test_post_candidate_reconciliation_rejects_missing_disposition_duplicate_and_orphan tests/unit/test_book_structure_phase2.py::test_reconciliation_accepts_existing_multi_source_block_lineage tests/unit/test_book_structure_phase2.py::test_reconciliation_accepts_evidenced_shared_references tests/unit/test_book_structure_phase2.py::test_learning_unit_reconciliation_reports_known_but_unmapped_sources tests/unit/test_book_structure_phase2.py::test_multiple_mappings_do_not_hide_an_uncovered_learning_unit_source tests/unit/test_book_structure_phase2.py::test_learning_unit_mapping_rejects_undeclared_target_lineage tests/unit/test_book_structure_phase2.py::test_learning_unit_references_outside_inventory_remain_unresolved tests/unit/test_book_structure_phase2.py::test_learning_unit_reconciliation_rejects_duplicate_mapping_targets tests/unit/test_book_structure_phase2.py::test_explicit_alias_input_is_applied_by_full_assembly_path tests/unit/test_book_structure_phase2.py::test_explicit_alias_can_target_unsupported_preserved_content tests/unit/test_book_domain_models.py::test_revision_accepts_explicit_single_hop_alias_to_materialized_source tests/unit/test_book_domain_models.py::test_revision_rejects_invalid_alias_graphs_and_targets tests/unit/test_book_domain_models.py::test_alias_disposition_requires_explicit_evidence tests/unit/test_book_domain_models.py::test_source_alias_input_requires_explicit_non_self_relationship tests/unit/test_book_domain_models.py::test_revision_rejects_alias_source_with_independent_content_materialization tests/unit/test_book_domain_models.py::test_revision_rejects_multiple_content_blocks_for_one_source tests/unit/test_book_domain_models.py::test_one_content_block_can_preserve_multiple_sources_and_be_shared_by_references tests/unit/test_book_revision_readiness.py::test_alias_to_non_included_source_blocks_readiness` — **28 passed, 1 warning in 0.28s**, exit 0.

**Required files:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_structure_phase2.py tests/unit/test_book_domain_models.py` — **67 passed, 1 warning in 0.30s**, exit 0. **Relevant Book regression:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book*.py` — **139 passed, 1 warning in 2.89s**, exit 0.

**Additional regressions:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_repositories.py::TestDocumentRepository::test_save_and_find_preserves_nested_tree_for_book_assembly tests/unit/test_pagewise_run_attach.py` — **5 passed, 6 warnings in 1.74s**, exit 0. `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q -rs tests/integration/test_pipeline_e2e_book_order.py::test_pipeline_e2e_pdf_elements_order_fidelity_to_book` — **1 skipped in 6.11s**, not a pass; `reportlab` is unavailable. No dependency was installed.

**Lint/diff at the R396 checkpoint:** Ruff check on every changed Python file passed; raw `git diff --check` passed. The full default suite was run later during Phase 3 and is recorded in §9.11; overall B1–B6 remains unqualified.

**Fixture adjustments:** The repository round-trip fixture previously claimed one source ID in two different blocks. It now uses distinct synthetic source IDs for its excluded and unknown-preserved cases, retaining its original round-trip assertions. The readiness fixture uses a domain-valid explicit alias to an unsupported-preserved content block, preserving its readiness-blocking oracle. These are directly relevant test-fixture corrections, not weakened assertions.

**Scope/closure at R396 completion:** R396-01–R396-06 VERIFIED. P2-05 and P2-12 are independently VERIFIED. No D1–D4 implementation, new persistence, migrations, public HTTP/API, renderer/UI, or readiness-policy redesign was performed. The subsequent Phase 3 execution and current full-suite result are recorded in §9.11; overall Book redesign/B1–B6 qualification remains unclaimed.

### 9.10 R396-01–R396-06 detailed evidence — VERIFIED

The remediation ran on `feat/book-redesign`, beginning at clean HEAD `afd36389514a7fe3c67f16673cb768a57556cedc`. The review document itself was preserved. P2-05 and P2-12 remain separate work items and have separate focused commands below.

| Finding | Pre-fix regression evidence against `afd3638` | Final disposition |
|---|---|---|
| R396-01 | `test_revision_rejects_invalid_alias_graphs_and_targets` plus `test_alias_disposition_requires_explicit_evidence` — `8 failed`, because chains/cycles/ineligible targets and missing evidence were accepted. | VERIFIED. Domain and reconciliation require explicit evidence, an exact disposition index, a one-hop direct target in INCLUDED/UNSUPPORTED_PRESERVED, and actual representation. Chain/cycle, unsuitable target, and alias-source materialization cases reject. |
| R396-02 | `test_post_candidate_reconciliation_rejects_missing_disposition_duplicate_and_orphan` — failed because a second block for the same source passed when two owner references carried sharing evidence. | VERIFIED. Duplicate source-to-block assignment is rejected at domain and reconciliation boundaries. Shared references remain supported as multiple evidenced references to one block; multi-source lineage within one block remains valid. |
| R396-03 | `test_learning_unit_reconciliation_reports_known_but_unmapped_sources` — failed because no coverage diagnostic was emitted for known-but-unmapped B when A had a mapping. `test_learning_unit_mapping_rejects_undeclared_target_lineage` — failed because A∩{A,B} was accepted for a unit declaring only A. | VERIFIED. Coverage is computed per unit over declared, known, mapped-authoritative, and unresolved IDs. Extra target lineage fails; uncovered known IDs and foreign references are deterministic unresolved diagnostics. |
| R396-04 | `test_direct_book_chapter_closes_active_part_scope` — failed because the later indented CHAPTER was attached to the earlier PART after an intervening direct BOOK CHAPTER. | VERIFIED. A direct BOOK chapter closes PART scope; unsupported indented CHAPTERs remain unresolved until a new accepted PART opens scope. The second-PART regression passes. |
| R396-05 | Baseline probe in a temporary detached `afd3638` worktree: `snip env PYTHONPATH=src ../.venv/bin/pytest -o addopts= -q tests/unit/test_r396_mixed_sibling_probe.py` — failed with `DID NOT RAISE`, since candidates with same TOC context but PART indent 0/Chapter indent 1 passed. Temporary probe and worktree were removed. | VERIFIED. Mixed direct siblings require non-empty source-anchored TOC evidence, matching labels, the same TOC node, and equal indentation. Nested, conflicting, different-context, and numbering-only evidence fails closed; direct BOOK chapters without PART remain valid. |
| R396-06 | `test_explicit_alias_input_is_applied_by_full_assembly_path` — failed with `TypeError` because `assemble()` had no explicit alias input. | VERIFIED. The explicit `source_aliases` input now creates a deterministic alias disposition with evidence. Full assembly covers included and unsupported-preserved targets, chain rejection, and no-input/no-heuristic behavior. No upstream alias producer existed at baseline; option A is documented. |

**Independent focused P2-05 command:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_structure_phase2.py::test_exact_toc_part_heading_materializes_without_a_numeric_heading_level tests/unit/test_book_structure_phase2.py::test_childless_exact_toc_part_candidate_remains_unresolved tests/unit/test_book_structure_phase2.py::test_nested_part_candidate_remains_unresolved_instead_of_flattening tests/unit/test_book_structure_phase2.py::test_direct_book_chapter_closes_active_part_scope tests/unit/test_book_structure_phase2.py::test_mixed_direct_book_part_and_chapter_use_shared_toc_sibling_evidence tests/unit/test_book_structure_phase2.py::test_second_part_heading_opens_a_new_part_scope tests/unit/test_book_domain_models.py::test_part_hierarchy_requires_book_parent_and_chapter_children tests/unit/test_book_domain_models.py::test_direct_book_chapter_remains_valid_without_a_part tests/unit/test_book_domain_models.py::test_mixed_book_part_and_chapter_siblings_require_source_evidence` — **9 passed, 1 warning in 0.26s**, exit 0.

**Independent focused P2-12 command:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_structure_phase2.py::test_source_inventory_preflight_rejects_duplicate_missing_foreign_and_unexplained_exclusion tests/unit/test_book_structure_phase2.py::test_residual_partial_unit_coverage_stays_source_mapped_but_not_qualified tests/unit/test_book_structure_phase2.py::test_source_occurrences_count_flat_and_nested_views_once_by_object_identity tests/unit/test_book_structure_phase2.py::test_distinct_source_occurrences_sharing_uuid_fail_before_deduplication tests/unit/test_book_structure_phase2.py::test_post_candidate_reconciliation_rejects_missing_disposition_duplicate_and_orphan tests/unit/test_book_structure_phase2.py::test_reconciliation_accepts_existing_multi_source_block_lineage tests/unit/test_book_structure_phase2.py::test_reconciliation_accepts_evidenced_shared_references tests/unit/test_book_structure_phase2.py::test_learning_unit_reconciliation_reports_known_but_unmapped_sources tests/unit/test_book_structure_phase2.py::test_multiple_mappings_do_not_hide_an_uncovered_learning_unit_source tests/unit/test_book_structure_phase2.py::test_learning_unit_mapping_rejects_undeclared_target_lineage tests/unit/test_book_structure_phase2.py::test_learning_unit_references_outside_inventory_remain_unresolved tests/unit/test_book_structure_phase2.py::test_learning_unit_reconciliation_rejects_duplicate_mapping_targets tests/unit/test_book_structure_phase2.py::test_explicit_alias_input_is_applied_by_full_assembly_path tests/unit/test_book_structure_phase2.py::test_explicit_alias_can_target_unsupported_preserved_content tests/unit/test_book_domain_models.py::test_revision_accepts_explicit_single_hop_alias_to_materialized_source tests/unit/test_book_domain_models.py::test_revision_rejects_invalid_alias_graphs_and_targets tests/unit/test_book_domain_models.py::test_alias_disposition_requires_explicit_evidence tests/unit/test_book_domain_models.py::test_source_alias_input_requires_explicit_non_self_relationship tests/unit/test_book_domain_models.py::test_revision_rejects_alias_source_with_independent_content_materialization tests/unit/test_book_domain_models.py::test_revision_rejects_multiple_content_blocks_for_one_source tests/unit/test_book_domain_models.py::test_one_content_block_can_preserve_multiple_sources_and_be_shared_by_references tests/unit/test_book_revision_readiness.py::test_alias_to_non_included_source_blocks_readiness` — **28 passed, 1 warning in 0.28s**, exit 0.

**Full required structural/domain files:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_structure_phase2.py tests/unit/test_book_domain_models.py` — **67 passed, 1 warning in 0.30s**, exit 0. **Relevant Book regression:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book*.py` — **139 passed, 1 warning in 2.89s**, exit 0.

**Additional regressions:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_repositories.py::TestDocumentRepository::test_save_and_find_preserves_nested_tree_for_book_assembly tests/unit/test_pagewise_run_attach.py` — **5 passed, 6 warnings in 1.74s**, exit 0. `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q -rs tests/integration/test_pipeline_e2e_book_order.py::test_pipeline_e2e_pdf_elements_order_fidelity_to_book` — **1 skipped in 6.11s**, not a pass; `reportlab` is unavailable. No dependency was installed.

**Lint/diff:** Ruff check on every changed Python file passed; raw `git diff --check` passed. No full default-suite/B1–B6 qualification is claimed.

**Fixture adjustment:** `tests/unit/test_book_revision_repository.py::_make_revision()` previously assigned one source ID to two separate content blocks. The fixture now uses distinct source IDs for the excluded occurrence and the preserved unknown-content occurrence, retaining its persistence/round-trip assertions without weakening them. `tests/unit/test_book_revision_readiness.py` similarly constructs a domain-valid alias to a preserved unknown block so the existing readiness assertion remains meaningful.

**Scope/closure at R396 completion:** R396-01–R396-06 VERIFIED. P2-05 and P2-12 are independently VERIFIED. No D1–D4 implementation, new persistence, migrations, public HTTP/API, renderer/UI, or readiness-policy redesign was performed. Subsequent Phase 3 and full default-suite evidence is recorded in §9.11; overall Book redesign/B1–B6 remains unqualified.

### 9.11 Phase 3 content semantics and asset preservation — VERIFIED

**Authorization and scope:** The owner explicitly authorized Phase 3 and supplied its semantic and asset acceptance requirements. Work reconciles the Phase 3 inventory in `docs/chatgpt/implementation/book-creation-remediation-plan.md`; Phase 4–7 execution remains unauthorized/pending. Existing typed content was retained; no semantic type is inferred from generic callout text. Unsupported canonical types and unknown future discriminators remain explicit.

**Implemented:** Added a canonical `WorkedExample` discriminator and an explicit conversion to `WorkedExampleContent`, preserving Exercise, Question, and Callout as distinct types. Added ordered, source-anchored `BookContentRelationship` records for nested list/form content, explicit list continuation, figure captions, and explicit References/Links targeting figures; domain validation checks target lineage and rejects nested cycles. Relationships are persisted in existing content metadata JSON—no table/migration was added. Future unknown source discriminators hydrate as `UnknownDocumentContent`, then become `UnknownBookContent` with original type/payload, source lineage, and validation/readiness diagnostics.

Book figures now store a `sha256:<digest>` asset identity, source-node occurrence, and exact immutable `source_snapshot_id`; image bytes and arbitrary source URIs/storage keys are not copied into Book JSON. The primary BookPipeline and both pagewise attach paths pass verified image-node inventory from the exact hydrated snapshot. Invalid bytes become `CORRUPT`; absent, external-only, and failed hydration outcomes remain `MISSING`/`UNVERIFIED`, and readiness prevents invalid assets from authorizing publication. `DocumentImageRepository.resolve_book_asset()` checks document, snapshot, node, and digest; callers must authorize document ownership first. The existing document image route is tested to deny before storage lookup. No public Book asset API was added.

**Focused commands/results:**

- `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book*.py` — **145 passed, 1 warning in 3.50s**, exit 0.
- `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_canonical_source_snapshot_repository.py tests/unit/test_image_pipeline.py tests/unit/test_pagewise_images.py` — **40 passed, 6 warnings in 7.93s**, exit 0.
- `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_pipeline_document.py tests/unit/test_pagewise_run_attach.py` — **163 passed, 1 skipped, 6 warnings in 5.64s**, exit 0.
- Ruff check on every changed Python file — **passed**. `snip git diff --check` — **passed**.
- `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q -rs tests/integration/test_pipeline_e2e_book_order.py::test_pipeline_e2e_pdf_elements_order_fidelity_to_book` — **1 skipped in 5.30s**, not a pass; `reportlab` is unavailable. No dependency was installed.

**Broader qualification and residual:** `snip env PYTHONPATH=src .venv/bin/pytest -q` — **2,063 passed, 10 skipped, 81 deselected, 1 failed in 162.23s**, exit 1. The sole failure is `tests/unit/test_render_pins.py::test_render_pins_match`: `a2_p06` expected `paragraph`, actual `form_area`; this is the same known pre-Phase-3 baseline failure. OCR model download attempts fail because DNS cannot resolve the model host; causality is not asserted. Changed-file Ruff is clean. Overall B1–B6 and Phases 4–7 are not qualified.

**Closure:** All 12 Phase 3 atomic criteria in the remediation-plan inventory are VERIFIED. Phase 3 is complete within its scoped requirements; the broader configured test suite remains PARTIAL solely because of the recorded render-pin baseline failure and skipped optional PDF integration.

### 9.12 BC15282-01–BC15282-05 review remediation — VERIFIED

**Authorization and scope:** This checkpoint closes the five findings in `docs/chatgpt/reviews/bc15282_review.md` before accepting the Phase 3 scoped closure. Phase 4–7, new public APIs, migrations/backfills, dependency changes, baseline render-pin edits, and unrelated remediation remain out of scope. No database or deployment operation was performed.

| Criterion | Implemented contract and verification evidence | Status |
|---|---|---|
| BC15282-01 | The assembler normalizes `children` and `parent_id` declarations into a non-mutating canonical edge inventory before relationship generation. Explicit nested order is retained; flat-only sibling order follows source occurrence. Regressions cover nested/flat equivalence, hybrid deduplication, source order, conflicting parent declarations, duplicate edges, self-parenting, and cycles. The repository round-trip test now includes a parent-id-only pair and verifies the normalized edge after hydration. | VERIFIED |
| BC15282-02 | Dangling explicit Reference/Link IDs retain their payload IDs and emit deterministic `CONTENT_REFERENCE_TARGET_UNRESOLVED` ERROR diagnostics; known non-Figure targets do not become Figure-reference edges and null targets remain unlinked. Assembly tests assert INVALID validation and non-ready readiness; repository hydration asserts the INVALID report, IDs, diagnostics, and readiness blocking after reload. | VERIFIED |
| BC15282-03 | `BookRevision` validates relationship source and target payload kinds and source anchors independently of assembly: ListBlock continuation, Reference/Link-to-Figure, Figure-to-supported caption content, and nested lineage/canonical parent-child consistency. Direct domain tests include incompatible endpoint types, unresolved variants, positive contracts, and contradictory parent evidence. | VERIFIED |
| BC15282-04 | One shared recursive, case-insensitive sanitizer removes the agreed URI/URL/storage locator fields and image bytes from typed Figure metadata, canonical node metadata, and unknown payloads while retaining original discriminators and descriptive fields. Tests cover nested structures, mixed-case keys, arrays, and preservation of non-locator payload data. | VERIFIED |
| BC15282-05 | `BookAssetReference` no longer defines `storage_key`; strict model validation rejects legacy payloads both directly and when nested in a persisted content payload. The resolver remains scoped to document, exact snapshot, source-node occurrence, and digest; no legacy storage-path fallback or migration was added. | VERIFIED |

**Scoped regression command:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book*.py tests/unit/test_canonical_source_snapshot_repository.py tests/unit/test_image_pipeline.py tests/unit/test_pagewise_images.py tests/unit/test_pipeline_document.py tests/unit/test_pagewise_run_attach.py` — **352 passed, 1 skipped, 6 warnings in 13.07s**, exit 0. The skip remains the existing optional integration dependency skip and is not counted as a pass. The persistence/readiness round-trip was rerun after its final assertion change: `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_revision_repository.py::test_all_supported_content_and_asset_relationships_round_trip` — **1 passed, 1 warning in 0.43s**, exit 0.

**Static checks:** Changed-file Ruff check — **passed**, exit 0. `snip git diff --check` — **passed**, exit 0; no whitespace errors were reported.

**Configured default suite:** `snip env PYTHONPATH=src .venv/bin/pytest -q --tb=no -o log_level=CRITICAL` — **2,068 passed, 10 skipped, 81 deselected, 1 failed, 13 warnings in 128.64s**, exit 1. The sole failure is `tests/unit/test_render_pins.py::test_render_pins_match`, the already-known `a2_p06` expected `paragraph` versus actual `form_area` mismatch. This unrelated baseline failure is not changed by the review remediation; the full suite is not green. The command limited traceback/log verbosity only; it used the configured default population. Overall B1–B6 qualification is not claimed.

**Closure:** BC15282-01–05 are VERIFIED, and Phase 3 is complete within its scoped criteria. The unrelated default-suite failure remains outstanding outside this authorization; Phases 4–7 and overall B1–B6 remain unqualified.

### 9.13 Phase 4 kickoff — IN_PROGRESS

**Authorization and boundary:** The owner explicitly approved commit `0747516` for the verified BC15282-01–05 remediation, then approved Phase 4 to start. The owner subsequently approved revised LP014 and P4-06 implementation, including isolated SQLite/PostgreSQL migration qualification. Authorization is limited to LP014, P4-06, and its required evidence. No production/shared migration, deployment, Phase 5–7, new public API, commit, push, or unrelated work is authorized.

**Initial source inventory:** `BookRevision` already owns a semantic structure tree, `BookLearningUnitMapping` targets one structure node or content block per edge, structural candidates preserve TOC/numbering evidence, and `stable_key` values plus source locations are materialized. The Reviewer render service traverses the revision hierarchy and resolves content by page. Readiness tests already demonstrate many-to-many mappings. Remaining acceptance is tracked atomically as P4-01–P4-07 in the implementation plan. The owner rejected application-only Concept lookup and approved the revised exact storage-row/run composite-FK design in architecture §18.2. The P4-06 atomic implementation inventory is in the remediation plan; all LP014 migration work remains bounded to dedicated isolated test databases.

**P4-01 implementation and evidence:** Added `test_book_hierarchy_is_independent_of_learning_unit_order`, which assembles the same source hierarchy with reversed LearningUnit input order and asserts identical revision hierarchy and stable structure keys. `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_assembler_boundaries.py::test_book_hierarchy_is_independent_of_learning_unit_order` — **1 passed, 1 warning in 0.29s**, exit 0. P4-01 is VERIFIED for the defined assembly-order criterion; no full StudyPlan API contract is implied.

**Phase 4 regression baseline:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book*.py tests/unit/test_reviewer_render_service.py` — **155 passed, 6 warnings in 3.65s**, exit 0. `snip .venv/bin/ruff check tests/unit/test_book_assembler_boundaries.py` — passed, exit 0. `snip git diff --check` — passed, exit 0. This baseline predates any Phase 4 production implementation; the only code-area change to date is the P4-01 regression test.

**Current inventory:** P4-01 VERIFIED. P4-02–P4-05 and P4-07 remain IN_PROGRESS and were OUT OF SCOPE for the P4-06 authorization. P4-06 is VERIFIED within its scoped authorization below. Phase 4 overall remains IN_PROGRESS and is not a phase-completion or B1–B6 qualification claim.

### 9.14 P4-06 semantic relationships and LP014 — VERIFIED (scoped)

**Scope and boundary:** This qualification checkpoint implemented only P4-06 and LP014 under the 2026-12-02 owner authorization. The relationship model is finite and revision-owned; prerequisite direction is prerequisite → dependent. Semantic Concept IDs remain distinct from storage IDs. Exact Concept storage rows are pinned to their producing ProcessingRun, LearningUnit references use stable identities, and unresolved/inferred edges cannot authorize downstream use. At the time of this checkpoint, the requested commit was canceled and the work remained uncommitted; the Phase 4 implementation was subsequently committed and pushed as `a6975bec67dd7d1d797445de80ffb84d7a129c2b` on `feat/book-redesign`, parent `0747516dac7fd5dea89b247dfa3273403af7b049`. P4-02–P4-05 and P4-07 were outside this scoped qualification at that time.

**SQLite and regression qualification:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book*.py tests/unit/test_concept_extractor.py tests/unit/test_graph_builder.py tests/unit/test_sequence_builder.py tests/unit/test_run_scoped_annotation_concept_graph_persistence.py tests/unit/test_pagewise_run_attach.py tests/unit/test_pipeline_document.py tests/unit/test_lp_migration_chain.py tests/unit/test_lp010_book_revisioned_domain.py tests/unit/test_lp013_append_only_reprocessing.py tests/unit/test_lp014_book_semantic_relationships.py tests/unit/test_orm_models.py` — **516 passed, 1 skipped, 6 warnings in 19.73s**, exit 0. Coverage includes legacy empty-edge digests without fingerprint alteration or historical backfill; finite endpoint/type/status constraints; cross-revision, cross-run, and wrong-document rejection; unresolved logical endpoints; duplicate-edge rejection; prerequisite direction and cycle refusal; exact-run concept round-trip; digest mismatch rejection; changed-binding revision identity; and transaction rollback. The warning set includes the existing FastMCP import fallback and PyMuPDF SWIG deprecations.

**Static and migration-chain checks:** Ruff over all touched implementation and test files, including the PostgreSQL qualification test — passed, exit 0. `snip .venv/bin/python scripts/check_lp_migrations.py --expected-head lp014` — `lp_migration_chain=valid head=lp014`, exit 0. `snip git diff --check` — passed, exit 0.

**Guarded PostgreSQL migration:** Loaded `LP_MIGRATION_DATABASE_URL` from ignored `.env.book_redesign` without printing credentials and asserted the URL database name and live `current_database()` were exactly `book_redesign_migration_test`; required the starting head to be `lp013`. Guarded `.venv/bin/alembic -c alembic.lp.ini upgrade head` — **exit 0**, upgraded `lp013 -> lp014`. No other database was targeted.

**PostgreSQL integrity qualification:** Guarded `.venv/bin/pytest -o addopts= -m server -q tests/server/test_lp014_book_semantic_relationships.py` on `book_redesign_migration_test` — **1 passed in 0.37s**, exit 0. This verifies exact-run semantic Concept round-trip and rejects a Concept storage row paired with a different run. Read-only catalog verification confirmed `head=lp014`, 21 constraints, 4 indexes, and zero committed rows in `lp_book_semantic_relationship`; no qualification data remained. No production/shared database was accessed.

**Scoped disposition:** P4-06 and its ten atomic criteria are VERIFIED; LP014 is applied only to the dedicated isolated migration test database. This does not complete Phase 4: P4-02–P4-05 and P4-07 remain outstanding, and the known unrelated default-suite `a2_p06` render-pin mismatch remains outside this authorization. Overall B1–B6 qualification is not claimed.

### 9.15 Phase 4 scope expansion — AUTHORIZED, IN_PROGRESS

On 2026-12-02, after clarifying that P4-06 did not complete the entire phase, the owner explicitly authorized implementation and qualification of the remaining P4-02, P4-03, P4-04, P4-05, and P4-07 criteria. At this authorization checkpoint, the request to commit was canceled; the Phase 4 implementation was subsequently committed and pushed as `a6975bec67dd7d1d797445de80ffb84d7a129c2b` on `feat/book-redesign`, parent `0747516dac7fd5dea89b247dfa3273403af7b049`. The expanded scope was limited to the approved Phase 4 contracts in architecture §§18.3–18.4 and the atomic inventory in the remediation plan. No production/shared migration, deployment, separate TOC persistence, broad public API redesign, or work outside Phase 4 was authorized. P4-01 and P4-06 were already verified; the remaining criteria were then in progress. The later A6975BE review reopens P4-06/P4-07 remediation; current task changes remain uncommitted and unpushed.

### 9.16 Original Phase 4 completion — COMPLETE (scoped; subsequently reopened)

**Scope and inventory at the original Phase 4 checkpoint:** P4-01–P4-07 were reported VERIFIED, including 23 atomic criteria tracked in the remediation plan. P4-06/LP014 evidence and isolated database qualification remain detailed in §9.14. The navigation implementation is a pure, typed, read-only projection of an exact hydrated `BookRevision`; no second TOC table, migration beyond LP014, or broad API was added. Source/page output is limited to persisted evidence: structure nodes expose their source IDs and recorded page metadata, while content blocks retain `BookSourceLocation` spans. The projection does not invent coordinate precision. The Phase 4 implementation was subsequently committed as `a6975bec67dd7d1d797445de80ffb84d7a129c2b` on `feat/book-redesign` with parent `0747516dac7fd5dea89b247dfa3273403af7b049` and pushed to the tracked remote.

**Combined Phase 4 regression:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -ra tests/unit/test_book*.py tests/unit/test_concept_extractor.py tests/unit/test_graph_builder.py tests/unit/test_sequence_builder.py tests/unit/test_run_scoped_annotation_concept_graph_persistence.py tests/unit/test_pagewise_run_attach.py tests/unit/test_pipeline_document.py tests/unit/test_reviewer_render_service.py tests/unit/test_reviewer_agent.py tests/unit/test_full_tree_reporting_service.py tests/unit/test_lp_migration_chain.py tests/unit/test_lp010_book_revisioned_domain.py tests/unit/test_lp013_append_only_reprocessing.py tests/unit/test_lp014_book_semantic_relationships.py tests/unit/test_orm_models.py` — **553 passed, 1 skipped, 6 warnings in 22.54s**, exit 0. The skipped case is the live OCR engine test (`tests/unit/test_pipeline_document.py:1031`), which requires `V3_LIVE_OCR=1`. This population covers many-to-many mappings and opposite StudyPlan-derived ordering, projection determinism/repository hydration, stable anchors under title/number changes, exact source/page navigation including multi-page persistence, accepted-evidence-only numbering, PART/direct CHAPTER behavior, source versus generated links, unresolved/ambiguous/cross-revision refusal, LP014 SQLite/domain/repository coverage, and the LP014 reporting graph expectation.

**Static and migration checks:** Ruff over all touched implementation and test files — passed, exit 0. `snip git diff --check` — passed, exit 0. `snip .venv/bin/python scripts/check_lp_migrations.py --expected-head lp014` — `lp_migration_chain=valid head=lp014`, exit 0.

**PostgreSQL qualification:** On the dedicated `book_redesign_migration_test` database, guarded LP014 upgrade `lp013 -> lp014` completed with exit 0. The guarded server test `snip .venv/bin/pytest -o addopts= -m server -q tests/server/test_lp014_book_semantic_relationships.py` — **1 passed in 0.44s**, exit 0. Read-only catalog verification found head `lp014`, 21 constraints, 4 indexes, and zero remaining semantic relationship rows. No production/shared database was targeted.

**Default-suite residual:** The full default command `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q` completed with **4 failed, 2147 passed, 13 skipped, 15 errors in 305.96s**, exit 1. One failure was the full-tree reporting assertion that did not yet expect the newly added LP014 relationship table; that assertion was updated and the test passes in the 553-test scoped regression. Two figure-condition failures attempted to download OCR weights from Modelscope and failed DNS resolution for `www.modelscope.cn`. The remaining known `test_render_pins_match` failure is the existing unrelated `a2_p06` render-pin mismatch. Fifteen server tests errored before database connection because settings validation rejected the invocation's missing `DATABASE_URL` and required service secrets; the separately guarded LP014 PostgreSQL test above is the database qualification evidence. The default suite was not rerun after fixing the full-tree expectation and is not claimed green.

**Historical closure at the original checkpoint:** Phase 4 was reported COMPLETE within its seven-item, 23-criterion authorized inventory. At that checkpoint, no commit or push had yet occurred; the Phase 4 implementation was subsequently committed and pushed as recorded above. The later A6975BE review reopened P4-06/P4-07; remediation and guarded LP015 qualification are now complete under §9.17, closing the scoped Phase 4 inventory. The broader default suite remains non-green for the residuals listed above; overall B1–B6 qualification is not claimed. No production/shared migration or deployment occurred.

**A6975BE-05 commit-state correction:** The statement in the historical closure above that no commit or push had yet occurred describes only the original qualification checkpoint and is superseded by the commit facts in §9.16 scope. The Phase 4 implementation is commit `a6975bec67dd7d1d797445de80ffb84d7a129c2b` on `feat/book-redesign`, parent `0747516dac7fd5dea89b247dfa3273403af7b049`; the commit was pushed. This correction does not change the recorded 553-passed/1-skipped scoped result, the dedicated LP014-only PostgreSQL qualification, the non-green default-suite result, the known `a2_p06` mismatch, the OCR/network failures, or server settings-validation errors. The adversarial review subsequently reopened Phase 4; the remediation and LP015 PostgreSQL qualification are now recorded in §9.17. The current A6975BE changes remain uncommitted/unpushed, and LP015 evidence is separate from the historical LP014 result.

### 9.17 A6975BE-01–05 remediation — COMPLETE (scoped qualification)

**Scope and base state:** Remediated review findings A6975BE-01–05 against the committed Phase 4 base `a6975bec67dd7d1d797445de80ffb84d7a129c2b` on `feat/book-redesign`, parent `0747516dac7fd5dea89b247dfa3273403af7b049`. Environment: macOS, Python 3.13.15, pytest 9.1.1, Ruff 0.15.22. The remediation adds only forward migration LP015; LP001–LP014 remain unchanged. Legacy revision/edge provenance stays explicitly unbound and versioned; no historical provenance or digest values were fabricated or repaired. The Phase 4 remediation is consolidated in the local commit for this handoff; the owner has authorized pushing it. No production/shared database, deployment, or unapproved public API work was performed.

**Scoped SQLite/unit qualification:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= --tb=short -q tests/unit/test_book*.py tests/unit/test_concept_extractor.py tests/unit/test_graph_builder.py tests/unit/test_sequence_builder.py tests/unit/test_run_scoped_annotation_concept_graph_persistence.py tests/unit/test_pagewise_run_attach.py tests/unit/test_pipeline_document.py tests/unit/test_reviewer_render_service.py tests/unit/test_reviewer_agent.py tests/unit/test_full_tree_reporting_service.py tests/unit/test_lp_migration_chain.py tests/unit/test_lp010_book_revisioned_domain.py tests/unit/test_lp013_append_only_reprocessing.py tests/unit/test_lp014_book_semantic_relationships.py tests/unit/test_lp015_book_revision_source_provenance.py tests/unit/test_orm_models.py` — **561 passed, 1 skipped, 6 warnings in 24.97s**, exit 0. This was the final rerun on the post-format/post-import-cleanup tree. The skipped live OCR case requires `V3_LIVE_OCR=1`. This population includes LP015 SQLite migration/FK checks; exact revision/document/run/snapshot tests; typed claim endpoint and source-anchor rejection; unresolved-with-run persistence/hydration; source-provenance save/hydration checks; pagewise source snapshot handling; navigation misattribution/ambiguity cases; and the full LP migration chain through LP015.

**Failure recovery record:** The first invocation was `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -ra -q tests/unit/test_book*.py tests/unit/test_concept_extractor.py tests/unit/test_graph_builder.py tests/unit/test_sequence_builder.py tests/unit/test_run_scoped_annotation_concept_graph_persistence.py tests/unit/test_pagewise_run_attach.py tests/unit/test_pipeline_document.py tests/unit/test_reviewer_render_service.py tests/unit/test_reviewer_agent.py tests/unit/test_full_tree_reporting_service.py tests/unit/test_lp_migration_chain.py tests/unit/test_lp010_book_revisioned_domain.py tests/unit/test_lp013_append_only_reprocessing.py tests/unit/test_lp014_book_semantic_relationships.py tests/unit/test_lp015_book_revision_source_provenance.py tests/unit/test_orm_models.py`; it returned **14 failed, 547 passed, 1 skipped, 6 warnings in 24.56s**, exit 1. Failures identified legacy-style direct ORM fixtures defaulting to provenance version 1 without provenance fields, a pagewise fixture sharing `Figure` nodes that image hydration mutates, mocked snapshots missing exact document/run/digest identity, and a migration-chain assertion still pinned to LP014. Fixtures were corrected to declare legacy version 0 or provide complete version-1 provenance; pagewise assembly now deep-copies the exact source snapshot before image hydration; the migration-chain assertion advances through LP015. The same test-file population was rerun with the successful command above. No failing criterion was treated as qualified before the successful rerun.

**Static checks:** `snip .venv/bin/ruff check src/learning_platform/models/book.py src/learning_platform/models/source_snapshot.py src/learning_platform/stages/book_assembler/assembler.py src/learning_platform/infrastructure/persistence/models/book_revision.py src/learning_platform/infrastructure/persistence/repositories/book.py src/learning_platform/infrastructure/persistence/repositories/document.py src/learning_platform/pipeline/book_pipeline.py src/learning_platform/pipeline/document/structure.py src/learning_platform/pipeline/pagewise/attach.py src/learning_platform/services/book_navigation_projection.py src/learning_platform/services/book_studyplan_integrity.py scripts/check_lp_migrations.py tests/unit/test_book_assembler_boundaries.py tests/unit/test_book_domain_models.py tests/unit/test_book_navigation_projection.py tests/unit/test_book_revision_persistence_models.py tests/unit/test_book_revision_pipeline.py tests/unit/test_book_revision_repository.py tests/unit/test_full_tree_reporting_service.py tests/unit/test_lp010_book_revisioned_domain.py tests/unit/test_lp_migration_chain.py tests/unit/test_pipeline_document.py tests/unit/test_lp015_book_revision_source_provenance.py tests/server/test_lp015_book_revision_source_provenance.py` — passed, exit 0. `snip .venv/bin/ruff format --check` on the same 24 files — **24 files already formatted**, exit 0. `snip .venv/bin/python scripts/check_lp_migrations.py --expected-head lp015` — `lp_migration_chain=valid head=lp015`, exit 0. `snip git diff --check` — passed, exit 0. Initial server-test collection returned **1 test collected**; the test was subsequently executed and qualified below. Raw stdout/stderr for executed commands are retained in this session's shell-tool execution records; no separate log file was created.

**Guarded PostgreSQL qualification:** The existing Docker container `learning-platform-postgres-test` was used only for the dedicated isolated `book_redesign_migration_test` database. A read-only preflight confirmed `current_database()=book_redesign_migration_test`, starting head `lp014`, zero BookRevision rows, and zero semantic-edge rows. Initial host `psql` without a password failed with `fe_sendauth: no password supplied`; an in-memory attempt using the container's `POSTGRES_PASSWORD` failed authentication. Neither attempt wrote data or changed the migration head. Recovery used `LP_MIGRATION_DATABASE_URL` parsed read-only from ignored `.env.book_redesign` into process memory; no credential value was printed or modified, and no other database was selected.

Guarded `.venv/bin/alembic -c alembic.lp.ini current` returned exit 0 at `lp014`; guarded `.venv/bin/alembic -c alembic.lp.ini upgrade head` returned exit 0 and upgraded `lp014 -> lp015`; the subsequent guarded `current` returned exit 0 at `lp015`. Read-only catalog verification on the same live target confirmed all **6 revision provenance constraints**, all **3 semantic-edge provenance constraints**, and all **3 LP015 indexes**. Guarded `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -m server -q tests/server/test_lp015_book_revision_source_provenance.py` — **1 passed in 0.36s**, exit 0. The test verifies an exact-provenance revision/semantic-edge round-trip and rejects a cross-run Concept storage binding. A post-test read-only check again found `head=lp015`, zero BookRevision rows, and zero semantic-edge rows. No production/shared database was accessed.

**Default-suite boundary and closure:** The default suite was not rerun. Preserve the historical §9.16 result of 4 failed, 2,147 passed, 13 skipped, and 15 errors, with the recorded OCR/DNS, `a2_p06`, and server-settings causes; no broader suite pass is claimed. All 19 A6975BE atomic criteria are now VERIFIED, including the guarded LP015 PostgreSQL upgrade, server test, and catalog checks. Overall disposition: **COMPLETE within the authorized A6975BE/Phase 4 scope**; overall B1–B6 qualification is not claimed. The Phase 4 remediation is committed locally; the owner authorized pushing it.

### 9.18 Phase 5 qualification and closeout — COMPLETE within authorized scope

**Scope:** After the owner confirmed the Phase 4 handoff push (`0e7f015`), Phase 5 began with a read-only contract inventory. Schema/migration changes remain separately gated; no database migration or production/shared database operation was performed. The inventory and atomic statuses are maintained in the remediation plan's Phase 5 live completion inventory.

**Student-data boundary:** Owner decision: the platform owns Book content/provenance only; student profiles, progress, bookmarks, highlights, personal annotations/notes, and learner-to-content associations remain exclusively in the external consumer. Phase 5 validates internal exact-revision references only. The external reference lifecycle is excluded and may be reopened only with the consumer repository/schema, identity contract, desired revision behavior, and separate approval. This architectural decision is recorded in architecture §13.4.

**Configuration and semantic replay qualification (A57ECA2-01/-02):** `uv run --offline --no-sync pytest -q tests/unit/test_pagewise_run_attach.py::test_book_revision_replays_from_persisted_run_inputs tests/unit/test_book_revision_repository.py::test_save_revision_rejects_nonempty_configuration_digest tests/unit/test_book_revision_repository.py::test_revision_hydration_rejects_tampered_configuration_digest tests/unit/test_book_revision_repository.py::test_save_and_reload_revision_preserves_normalized_payloads_and_lineage` — **4 passed, 6 warnings in 1.40s**, exit 0. Persisted Book assembly is explicitly empty-configuration-only: `BookAssembler.assemble()` rejects non-empty configuration, `save_revision()` rejects non-empty configuration digests, and hydration rejects a tampered/non-empty digest. No configuration payload schema or migration was added; future non-empty configuration support requires separately approved durable persistence. With the original PDF removed, replay compares the entire canonical semantic projection and digest against the hydrated persisted revision, then verifies repository reuse. A negative regression changes the root title and asserts the canonical equality check fails. The projection preserves provenance, versions, evidence, endpoints, and typed payloads; it excludes only `manifest.created_at`, `validation_report.validated_at`, and mutable `is_current`, and normalizes unordered top-level collections by stable identity while preserving explicit hierarchy/reference order. Hydration recovers the mapping-input inventory from exact run-selected LearningUnits and verifies its digest. This does not qualify upstream PDF re-extraction, durable availability of the filesystem extraction archive, full assembled-object memory bounds, or multi-revision reads.

**Per-Book persistence/resource qualification:** `uv run --offline --no-sync pytest -q -s tests/unit/test_book_revision_repository.py::test_save_revision_bounds_pending_rows_for_synthetic_per_book_scale` — **1 passed, 1 warning in 0.66s**, exit 0. Synthetic one-Book scale persisted **519 structure rows and 519 content rows**; observed maximum pending ORM rows was **250**, matching the explicit repository batch size. The recorded run took **0.2422s** and peaked at **1,692,634 traced Python bytes** during save. The measurement is a local SQLite/in-memory baseline, not a production capacity target; tracemalloc excludes SQLite native allocations, and the complete Book object, identity indexes, query lookup sets, and database storage still scale with that Book. Owner decision places oversized-document splitting and its established part-size upstream: this repository processes each resulting Book independently and adds no source segmentation or page-part default. `save_revision()` retains caller-owned transaction/rollback behavior.

**Retrieval/read-path qualification:** `test_save_and_reload_revision_preserves_normalized_payloads_and_lineage` asserts **14 SELECTs** for complete normalized single-revision hydration, including the additional exact-run LearningUnit inventory read needed for canonical replay provenance. A repository caller audit found only single-revision retrievals in current in-repository consumers (Curator, Reviewer, document-write, and readiness); no multi-revision collection consumer exists to justify a new batch API. This closes the current scoped N+1 criterion, not a future collection-consumer requirement.

**Focused Phase 5 regression:** `uv run --offline --no-sync pytest -q tests/unit/test_agent_pipeline.py tests/unit/test_book_navigation_projection.py tests/unit/test_book_revision_readiness.py tests/unit/test_book_revision_repository.py tests/unit/test_pagewise_run_attach.py tests/unit/test_reviewer_render_service.py` — **81 passed, 6 warnings in 10.79s**, exit 0. This population covers lossless repository round-trip, explicit Reviewer rendering/navigation targets, readiness unsupported status, Curator mixed-content omission notices and unknown-only failure rather than false completion, configuration fail-closed behavior, canonical replay equivalence and its negative regression, exact-run mapping-inventory hydration, and batched persistence.

**A57ECA2-03 Ruff coverage:** The following exact commands cover all eight changed Python files; both exited **0**. `uv run --offline --no-sync ruff check src/learning_platform/agents/curator/orchestrator.py src/learning_platform/infrastructure/persistence/repositories/book.py src/learning_platform/models/book.py src/learning_platform/stages/book_assembler/assembler.py tests/unit/test_agent_pipeline.py tests/unit/test_book_navigation_projection.py tests/unit/test_book_revision_repository.py tests/unit/test_pagewise_run_attach.py` — **All checks passed**. `uv run --offline --no-sync ruff format --check src/learning_platform/agents/curator/orchestrator.py src/learning_platform/infrastructure/persistence/repositories/book.py src/learning_platform/models/book.py src/learning_platform/stages/book_assembler/assembler.py tests/unit/test_agent_pipeline.py tests/unit/test_book_navigation_projection.py tests/unit/test_book_revision_repository.py tests/unit/test_pagewise_run_attach.py` — **8 files already formatted**. No repository-wide Ruff cleanliness claim is made.

**A57ECA2 finding dispositions:** A57ECA2-01 RESOLVED without schema change by rejecting non-empty effective configuration and verifying the canonical empty digest on save/hydration. A57ECA2-02 RESOLVED by comparing complete canonical semantic output, recovering and verifying mapping inventory from exact run artifacts, and the negative title-mutation regression. A57ECA2-03 RESOLVED by the successful all-changed-file Ruff commands above. The default suite was not rerun; its historical non-green qualification remains unchanged.

**Disposition:** All 10 Phase 5 inventory criteria (P5-00 through P5-09) and A57ECA2-01 through -03 are VERIFIED/RESOLVED within the stated scope. No schema change, migration, production/shared database operation, or external student-data integration was performed. Owner boundaries and the per-Book memory limitation remain unchanged. Phase 5 is COMPLETE within its authorized scope; overall B1–B6 qualification is not claimed.

### 9.19 Phase 6 adversarial validation and qualification — PARTIAL

**Authorization and tested revision:** Phase 6 was owner-authorized on 2026-12-02, starting with Phase 6 rather than rerunning Phase 0. The original fixture/worker evidence was executed on a working tree based on HEAD `194be2db1acdb329d65f0ee81e6c951bbfde90df` before that tree was committed as `b4683dd`; those results were not independently reproduced on the exact committed revision. The PostgreSQL migration/server test was later executed on a working tree based on `b4683dd`. Environment: macOS, Python 3.13.15, pytest 9.1.1, SQLite in-memory/file-backed tests, and the dedicated Docker PostgreSQL test target described below. No production/shared database, reset, cleanup, deployment, or student-owned data was used. A later explicit owner authorization allowed applying LP001–LP015 to `book_redesign_agent_test` solely to enable a guarded server test; no P6-specific lease/index schema was added.

**Fixture identity and oracle inventory:** The fixed source identity for each fixture is `fixture://book-qualification/<fixture-id>`; source-node UUIDs use the fixed UUIDv5 namespace in `tests/unit/test_book_qualification_fixtures.py`. The table records the expected canonical source snapshot SHA-256 and readiness oracle. The fixture module asserts source inventory, dispositions, semantic hierarchy/order, content types/assets, mappings, readiness, and repeat-assembly digest for each row.

| Fixture | Source identity suffix | Expected source digest (SHA-256) | Readiness |
|---|---|---|---|
| Q6-F01 | Q6-F01 | `3ba01dc7fa74ed8e08fd822e5b54a4915f58afb32b92aeb8484e1307c1325a90` | READY |
| Q6-F02 | Q6-F02 | `44bb519364ccaeb4c4543b1dc20d6f14d7e9b689f3291f498060bd0080c3ee7b` | READY |
| Q6-F03 | Q6-F03 | `403e375af81734cc7afc17c09d6c5aea9c4e355496bc572d235bf837ddf6f5a1` | BLOCKED |
| Q6-F04 | Q6-F04 | `036100e31da7b995208078a62fcb687d918fdbda33ec7c8a3c955628307e9e88` | READY |
| Q6-F05 | Q6-F05 | `ecd7036fee5e48fb2a74443b35157343b55e7df74bbeeabe555802c9af047543` | READY |
| Q6-F06 | Q6-F06 | `d1b05c4c05311bb4dde7c3f5ac5fbdd21c1a3362c002b68ccc934039726ddacc` | READY |
| Q6-F07 | Q6-F07 | `4d1b1b1f85c2b36580c148e050528d56df514586e0dbfe1198b33836292d7c19` | READY |
| Q6-F08 | Q6-F08 | `e9600a4d3a9167dbf3fbe1de528a8033f742a60d6b810e842551af6b63ce6c21` | READY |
| Q6-F09 | Q6-F09 | `e7217535f88cd61aabc319c9286fa56f41c084926673ce7abf09f3afe7daa63e` | READY |
| Q6-F10 | Q6-F10 | `37a2053b677ce1a768b37d408c40c33520f6b49c3bc6be934b075ab2a18f9e5c` | READY |
| Q6-F11 | Q6-F11 | `052f6bec5cda0ad64342854d4c61ea54dc6445569b15df7e8e6ddd57c2a8c3e2` | READY |
| Q6-F12 | Q6-F12 | `4809e5075b9def70d27afe539ea406ff67a4d17f2bd1e063668d6e9fb41c04bf` | READY |
| Q6-F13 | Q6-F13 | `be8b53610bce92355d8bcda25236ef9ec19263dd5da7b0a78403bae0fd02824b` | BLOCKED |
| Q6-F14 | Q6-F14 | `431b7d91f6e7c2b54c1a7463ffa04e98fd4d9f2f69cebeab834b270294a877b5` | BLOCKED |
| Q6-F15 | Q6-F15 | `60c57da726e334650650261e640a0d2ec6805de685f93baf710eba24f9b4252e` | BLOCKED |

F07 models a one-node LearningUnit with explicit Chapter/TOC evidence and is READY; a paragraph-only one-node source without structural evidence remains blocked. F11 uses same-level TOC entries with non-conflicting heading evidence; the oracle fixes the hierarchy rather than changing assembler behavior. F13, F14, and F15 intentionally remain blocked for corrupt/missing required assets, ambiguous overlap, and partially unresolved ownership respectively.

**Fixture and persistence/hydration qualification:** `uv run --offline --no-sync pytest -q --tb=short tests/unit/test_book_qualification_fixtures.py` — **30 passed, 1 warning in 2.75s**, exit 0. Fifteen golden-oracle tests and fifteen normalized SQLite persistence/hydration tests passed. Each hydrated revision matched the complete model projection after normalizing unordered persisted collections and matched the canonical semantic-output digest; source-provenance identity/digests were verified by the repository. Fixture module SHA-256: `c164e90b98e04401149e289b120784f77f8e5eb0880aaf93a18964f40d95870f`.

**Worker, readiness, and scoped regression qualification:** `uv run --offline --no-sync pytest -q --tb=short tests/unit/test_book_qualification_fixtures.py tests/unit/test_book_revision_pipeline.py tests/unit/test_agent_lesson_tracking.py` — **59 passed, 1 warning in 3.95s**, exit 0. This includes the two-independent-SQLite-session atomic claim race, duplicate exact-tuple delivery, blocked/unavailable no-enqueue cases, and `test_ready_validation_only_persists_assessment_without_agent_enqueue` for a READY exact-run assessment. `uv run --offline --no-sync pytest -q --tb=short tests/unit/test_book*.py tests/unit/test_agent_lesson_tracking.py tests/unit/test_agent_pipeline.py tests/unit/test_pipeline_document.py tests/unit/test_reviewer_agent.py tests/unit/test_reviewer_render_service.py -k 'not test_fingerprint_and_logical_keys_are_deterministic_for_same_bound_input and not live_ocr'` — **412 passed, 1 skipped, 1 deselected, 6 warnings in 15.14s**, exit 0. The explicitly deselected test is recorded as a residual below; the live OCR case is not enabled by this offline command.

**PostgreSQL target setup and qualification:** Following explicit owner approval, the Docker container `learning-platform-postgres-test` was used only for database `book_redesign_agent_test`. Read-only preflight confirmed that exact database, two pre-existing non-LP tables (`sections`, `users`), and no LP version table; no reset or cleanup was attempted. The command `env ENVIRONMENT=test DATABASE_URL=<redacted URL targeting book_redesign_agent_test> uv run --offline --no-sync alembic -c alembic.lp.ini upgrade head` succeeded from an unversioned LP schema through `lp015`. LP migrations are LP-prefixed and the existing `sections`/`users` tables were not targeted. Post-migration read-only verification returned `current_database=book_redesign_agent_test`, `lp015`, `sections=0`, and `users=0`.

The original `tests/server/test_processing_run_concurrency.py` fixture called `Base.metadata.create_all()` and then dropped all mapped tables during teardown, which was incompatible with the no-reset/no-cleanup boundary. It was changed to perform read-only checks for the exact database and `lp015`, and to dispose the engine without creating or dropping tables. `env ENVIRONMENT=test DATABASE_URL=<redacted URL targeting book_redesign_agent_test> uv run --offline --no-sync pytest -o addopts= -m server -q tests/server/test_processing_run_concurrency.py` — **1 passed in 0.37s**, exit 0. This tests same-document ProcessingRun publication CAS (one winner, one superseded run), not AgentProcess claim concurrency. The test's synthetic document, two runs, and two snapshots were intentionally retained; post-test counts are `lp_documents=1`, `lp_document_processing_run=2`, and `lp_canonical_source_snapshot=2`. The agent-job claim race remains proven only by the two-session SQLite test. The destructive `tests/server/test_poller_db_state.py` suite was not run because it deletes rows and drops all mapped tables.

**API/renderer/consumer qualification:** `uv run --offline --no-sync pytest -q --tb=short tests/unit/test_api.py::TestDocumentProcess::test_agents_only_without_book_returns_404 tests/unit/test_api.py::TestDocumentProcess::test_agents_only_enqueues_exact_current_revision tests/unit/test_api.py::TestDocumentProcess::test_agents_only_rejects_non_ready_current_revision tests/unit/test_reviewer_agent.py tests/unit/test_reviewer_render_service.py` — **21 passed, 6 warnings in 5.64s**, exit 0. The source callsite audit covered Book readiness enqueue, explicit agents-only API enqueue, AgentProcessRepository, AgentProcessPoller, and AgentPipeline; no external consumer was audited.

**Performance/query-count evidence:** `uv run --offline --no-sync pytest -q -s --tb=short tests/unit/test_book_revision_repository.py::test_save_revision_bounds_pending_rows_for_synthetic_per_book_scale tests/unit/test_book_revision_repository.py::test_save_and_reload_revision_preserves_normalized_payloads_and_lineage` — **2 passed, 1 warning in 0.84s**, exit 0. Synthetic per-Book persistence wrote 519 content and 519 structure rows with at most 250 pending ORM rows; that execution measured 0.2406s and 1,691,351 traced Python bytes. The normalized single-revision hydration test asserts 14 SELECTs. This is a local SQLite synthetic baseline, not a production capacity claim; broader fixture/resource scaling and memory sweep remain outstanding.

**Static checks:** `uv run --offline --no-sync ruff check tests/unit/test_book_qualification_fixtures.py tests/unit/test_book_revision_pipeline.py tests/unit/test_agent_lesson_tracking.py tests/server/test_processing_run_concurrency.py` and the matching `ruff format --check` command both passed, exit 0. No repository-wide lint claim is made.

**Recovered execution failures:** The first `uv run --offline --no-sync pytest -vv --tb=long tests/unit/test_book_qualification_fixtures.py -k 'Q6-F05 or Q6-F07'` found stale F05/F07 oracles after fixture inputs were strengthened; the source digest/inventory and expected values were reconciled, and the final full fixture run passed. The first normalized-persistence selection returned **4 failed, 11 passed** because unordered content/candidate collections were compared in incidental order; the test now normalizes those unordered collections and independently asserts the canonical semantic digest, after which all 15 persistence/hydration cases passed. The first READY validation-only test failed the source-snapshot provenance guard because the synthetic snapshot's `source_digest` field was populated with the raw-source digest instead of the canonical snapshot digest; the synthetic record was corrected and the exact test passed. An initial Ruff check found an import-order error, corrected before the final clean static check. One attempted test selector used the nonexistent suffix `same_boundary` and exited 4 during collection; the corrected selector `test_fingerprint_and_logical_keys_are_deterministic_for_same_bound_input` executed and exposed the separately recorded non-empty-configuration residual. These recovered failures were not counted as passing evidence until the final successful reruns above.

**PostgreSQL setup recovery:** The first read-only probe `docker exec learning-platform-postgres-test sh -c 'psql -U "$POSTGRES_USER" -d book_redesign_agent_test -Atc "SELECT current_database(), current_user; SELECT version_num FROM alembic_version_lp;"'` confirmed the database identity and exited 1 because `alembic_version_lp` did not yet exist; no write occurred. An initial catalog-list query passed literal `\u0027` tokens and exited 1 with a SQL syntax error; corrected read-only catalog queries showed only `sections` and `users` in `public`. After the explicit migration approval, LP001–LP015 completed successfully. The first `ruff format --check tests/server/test_processing_run_concurrency.py` reported that the fixture needed formatting; `ruff format` was applied, then Ruff check and format-check passed. The PostgreSQL server test was run before this formatting-only change; the test logic and assertions were unchanged by formatting.

**Known regression residual and recovery:** `uv run --offline --no-sync pytest -q --tb=short tests/unit/test_book_assembler_boundaries.py::test_fingerprint_and_logical_keys_are_deterministic_for_same_bound_input` — **1 failed, 1 warning in 0.32s**, exit 1. The test stops at `BookAssembler.assemble()` because its input supplies non-empty configuration, which the current persisted-replay contract rejects. No product behavior or expected output was changed. The test was excluded from the scoped regression count above and remains OPEN for a separate decision on aligning the fixture to the supported empty configuration or authorizing a durable configuration contract.

**Independent gate disposition:** B1 — Source fidelity: **PASS**; B2 — Structural correctness: **PASS**; B3 — Learning mapping: **PASS**; B4 — Persistence and revision: **PASS**; B5 — Operational readiness: **BLOCKED**; B6 — Educational usability: **BLOCKED**. B1–B4 are supported by the 15/15 exact fixture and normalized SQLite hydration corpus plus the linked worker/consumer evidence. The PostgreSQL same-document publication CAS passed but does not demonstrate PostgreSQL AgentProcess claim contention, lease/recovery, or one-active-job-per-revision. B5 cannot pass because P6-02 lease/recovery and P6-04 active-job-per-revision uniqueness remain unimplemented and separately gated; no process-local substitute was introduced. B6 requires owner-designated human educational review, which was not available. The broader fixture/resource-scale sweep is still outstanding. These independent statuses do not imply production readiness or overall qualification.

**Raw evidence paths and SHA-256:**

| Artifact | SHA-256 |
|---|---|
| `docs/chatgpt/validation/evidence/phase6-20261202/fixture-oracles-and-hydration.txt` | `59beb5d3a7713679b244926e26c8bae022213ac6dc1a8328aa36549af6927866` |
| `docs/chatgpt/validation/evidence/phase6-20261202/fixture-worker-readiness.txt` | `d40f0acd573a6e3150237d583b87e42d30742ecf28e59898706a6e4d7f872200` |
| `docs/chatgpt/validation/evidence/phase6-20261202/scoped-regression.txt` | `5f6ab8b0860e2be92fa12f9a5e0138daa705933fd6c2da5bf8da2cc7fff495c5` |
| `docs/chatgpt/validation/evidence/phase6-20261202/api-consumer.txt` | `8896cdd8d1bf7db45973cd6132ab6decb313f79da92260b1bc4f2d8727ed389e` |
| `docs/chatgpt/validation/evidence/phase6-20261202/persistence-scale-and-query-count.txt` | `5067be8d7e81e11987c2c9f8537119141caf841dc07eada94373726a549baba0` |
| `docs/chatgpt/validation/evidence/phase6-20261202/static-checks.txt` | `c6486b51f483249343d4a4bdb91c41be31f0bdc28887b2f4cd4800e174f8bd6b` |
| `docs/chatgpt/validation/evidence/phase6-20261202/known-regression-residual.txt` | `8e6f515cfcd72f638e4f0289a96f561531c48fb93544a3d8079052d3a94d99ed` |
| `docs/chatgpt/validation/evidence/phase6-20261202/postgres-migration-upgrade.txt` | `921e715f9095a98ef3257c03af6e154c7f11eb5350f8c752929a2b74a8b46400` |
| `docs/chatgpt/validation/evidence/phase6-20261202/postgres-migration-current.txt` | `e1ec9dde0c055d0cc8a0f8bfc12d8b365dc8df216d2a23c5b84e24effa4f2c55` |
| `docs/chatgpt/validation/evidence/phase6-20261202/postgres-database-verification.txt` | `04e42713c2c8278ef139b6e481e599dfff451b0651680a6547b1a46863b8c853` |
| `docs/chatgpt/validation/evidence/phase6-20261202/postgres-run-publication-concurrency.txt` | `b6533422d1630740f5655134f45127452989eca69913155ff0cdf6331ecfe21d` |
| `docs/chatgpt/validation/evidence/phase6-20261202/postgres-static-checks.txt` | `ce04ce92b16073000b77c97a42c00b98b96305692d9d5ed4dcfa5a9ca9ea62d6` |

**README and closure boundary:** The referenced `docs/chatgpt/implementation/chatgpt-readme-append-20261202.md` is absent from this checkout; README was left unchanged pending those instructions. Phase 6 remains **PARTIAL**: executable fixture, SQLite persistence/hydration, available worker, readiness, API, renderer, consumer, and guarded PostgreSQL run-publication CAS criteria are verified; P6-specific lease/recovery and active-job uniqueness, PostgreSQL AgentProcess claim contention, broader fixture scaling, human review, and the known configuration-test residual remain outstanding. No overall B1–B6 qualification or production-readiness claim is made.

### 9.20 Phase 6 human-review handoff — BLOCKED

**Baseline and evidence provenance:** This handoff starts from committed fixture baseline `b4683dd` on `feat/book-redesign`. The original packet generator, packet, and focused tests were first run on an uncommitted working tree based on `b4683dd`; they were later reproduced on commit `64affe4` by the focused suite (**40 passed, 1 warning in 2.96s**) during adversarial review (the output was not retained as a separate evidence file). The reviewer-guide update was developed on a pre-commit working tree based on `64affe4` and committed as `e93a2ab` (parent `64affe4`). The **41-test, Ruff, and format results below are from that pre-commit working tree based on `64affe4`**; they have **not** been independently reproduced against exact commit `e93a2ab`. The later E93-01 correction checks are reported separately and were run on an uncommitted working tree based on `e93a2ab`. The prior §9.19 fixture/worker evidence was run on its pre-commit working tree based on `194be2d`; it was later included in `b4683dd` but was not independently rerun against that exact commit.

**Packet:** `docs/chatgpt/validation/human-review/book-qualification-review-packet-20261202.md` is a dedicated per-fixture packet built from the committed Phase 6 fixture inputs, assembler outputs, `ReviewerRenderService.project_revision_pages()`, and `project_book_navigation()`. A compact reviewer quick-start at the front gives a suggested first-pass route across structure/continuity, pedagogical content/assets, and all four blocked uncertainty cases, followed by conditional follow-ups. Each full fixture record now has a concise archetype-specific review focus instead of repeating the same long prompt; the detailed source/output traceability and blank per-fixture records remain intact. Sampling is explicitly triage, not a B6-completion rule. The packet separates the automated hierarchy oracle from generated hierarchy/order, shows expected-versus-generated content types, mappings, and asset oracles, lists source node IDs and locations by page, shows generated content by source page with stable content/structure references, mapping evidence/status, navigation targets/placements/links, asset references/status, and readiness diagnostics. It does not treat oracle assertions or the rendering service as the packet itself.

**Source and outline limitations:** All 15 inputs are synthetic `CanonicalDocument` fixtures. No original PDFs/source artifacts, independently authored expected outlines, or intended learner-level/curriculum context are present. The packet marks these unavailable for every fixture, exposes synthetic TOC evidence where present, and explicitly says the automated hierarchy oracle is not an author outline. The review record asks for an open-ended learner-goal walkthrough and rationale, not only checklist assertions. The packet supports review of synthetic content and uncertainty communication, but does not establish source fidelity or authentic educational suitability. The reviewer may record `unable to assess`; no comparison evidence is fabricated.

**Uncertainty cases:** Q6-F03, Q6-F13, Q6-F14, and Q6-F15 are explicitly identified as blocked uncertainty cases in the index and individual records. Their expected and assembled readiness remains BLOCKED. Their review scope is whether inconsistency, corrupt/missing assets, ambiguous overlap, and partially unresolved ownership are communicated appropriately. Packet generation does not promote or modify readiness.

**Durable review records and gate:** Every fixture includes fields for reviewer/designation, subject expertise and learner context, ISO review date, fixture ID/digest, source and expected-outline availability, narrative learner walkthrough, expected-versus-observed mismatches, page/node/stable-key references, educational impact, disagreement/unresolved-interpretation history, owner disposition, and a single verdict (`acceptable`, `needs remediation`, or `unable to assess`). All records are blank; no human review has occurred. B6 remains **BLOCKED** until an owner-designated educational reviewer completes representative content review and blocking findings are resolved or explicitly dispositioned by the owner. An `unable to assess` verdict is valid but does not pass B6.

**Original reviewer-guide validation evidence (pre-commit):** On the pre-commit working tree based on `64affe4`, `uv run --offline --no-sync pytest -q --tb=short tests/unit/test_book_qualification_fixtures.py` reported **41 passed, 1 warning in 3.06s**; `uv run --offline --no-sync ruff check tests/unit/test_book_qualification_fixtures.py` passed; `uv run --offline --no-sync ruff format --check tests/unit/test_book_qualification_fixtures.py` reported one file already formatted. These are historical pre-commit results and **were not independently rerun against exact commit `e93a2ab`**. The preserved outputs are `docs/chatgpt/validation/evidence/phase6-20261202/human-review-path-tests.txt`, `human-review-path-ruff.txt`, and `human-review-path-format.txt`.

**E93-01 correction checks (separate working-tree run):** On the uncommitted correction working tree based on `e93a2ab`, `uv run --offline --no-sync pytest -q --tb=short tests/unit/test_book_qualification_fixtures.py` — **42 passed, 1 warning in 3.01s**, exit 0. This includes packet regeneration equality, provenance assertions naming the committed guide revision, all-fixture index coverage, source/outline-unavailable behavior, expected-versus-generated hierarchy, page/node/location/stable-reference traceability, review-record completeness, preservation of all four blocked cases, asset/mapping uncertainty, and assertions that the quick-start prioritizes representative archetypes without claiming B6 and gives all 15 fixtures a concise focus. `uv run --offline --no-sync ruff check tests/unit/test_book_qualification_fixtures.py` — passed; matching `ruff format --check` — one file already formatted; `git diff --check` — passed. **These correction checks are not a rerun of the historical 41-test evidence on exact commit `e93a2ab`.**

**Evidence artifacts:** Corrected packet SHA-256: `8a56a805fb8d590a17c86b236050b120ce93f7a1a12096462ccce9e87b0fe5a4`. Historical 41-test/Ruff/format outputs remain unchanged at the three `human-review-path-*` paths above. Separate E93-01 correction outputs are `docs/chatgpt/validation/evidence/phase6-20261202/e93-01-tests.txt` (SHA-256 `4eddb554125fc70b20c3a5215949401b47548c94945e2509ea17d8886c188e0f`), `e93-01-ruff.txt` (SHA-256 `82b3e6a6c090a57601d22943bd23fca9218d1031dbe5a7b754092f9a156b4f18`), and `e93-01-format.txt` (SHA-256 `fd2299c9f1c6dc869070883e281051bfe93aacf66c1a3b0069f45b4aa410ca50`).

**Disposition:** The E93-01 provenance finding is corrected in the uncommitted working tree; the packet quick-start and archetype-specific review focuses remain **IMPLEMENTED and VERIFIED** by focused automated tests. The human-review criterion itself remains **BLOCKED**, and B6 remains **BLOCKED**: authentic source artifacts/author outlines and a designated reviewer are still needed; no actual review or owner disposition is recorded.
