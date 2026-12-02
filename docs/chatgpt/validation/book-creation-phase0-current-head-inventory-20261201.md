# Book Creation Phase 0 — Current-Head Inventory

**Status:** Repository-local read-only discovery completed; consequential architecture and database qualification remain blocked on owner direction.  
**Date:** 2026-12-01  
**Branch / HEAD:** `feat/book-redesign` / `4cba83718706c08e3b255ccb355f7f95c92ee512`  
**Scope:** Verify the 2026-12-02 book-creation review against the current code, trace both in-repository production paths, establish a test baseline, and identify consumer, persistence, and approval boundaries.  
**Implementation:** None. No source or test files were changed during Phase 0.

## 1. Executive result

The current implementation contains material improvements from the earlier Book/Study Plan work: it prefers sufficiently reliable LearningUnit boundaries when available, records Book/Study Plan integrity diagnostics, and persists a `ready`/`blocked`/`unavailable` result. Those changes do not establish the target source-faithful book architecture. The semantic hierarchy remains `CanonicalBook → BookChapter → BookLesson → BookPage → ContentItem`; page/heading fallback, lossy conversions, missing source-node dispositions, unstable reassembly identities, and inconsistent downstream readiness checks remain.

The default non-server test suite is not green at this baseline: 1,818 passed, 6 skipped, 79 deselected, 14 warnings, and one reproducible render-pin failure. The server-marked test module was not run because its fixture creates and drops all ORM tables in the configured database and deletes from `lp_document_process`; the intended target and its disposability have not been confirmed. No server migration or data operation was performed.

The repository-local static audit supports the finding dispositions below. It does not establish behavior in external student applications, deployment orchestration, shared databases, or third-party API clients. A major domain redesign would require an additive schema/data strategy and explicit handling for persisted outputs keyed by transient `BookLesson.id`. Phase 1 implementation should not begin until the owner resolves the decisions in §6.

## 2. Repository and execution baseline

| Item | Observed state |
|---|---|
| Branch and revision | `feat/book-redesign`, `4cba83718706c08e3b255ccb355f7f95c92ee512` (`docs: add book redesign documentation`) |
| Initial working tree | No tracked modifications; one untracked attached input, `docs/chatgpt/prompts/book_redesign_prompt.md`. It was read and left untouched. |
| Applicable agent instructions | Only repository-root `AGENTS.md` was found. It requires phase/requirement accounting, evidence-based closure, explicit owner approval for commits, migrations and other restricted actions, and preserving user work. |
| Python | 3.13.15; project declares `requires-python = ">=3.12"`. |
| Relevant installed packages | Pydantic 2.13.4, SQLAlchemy 2.0.51, FastAPI 0.139.2, Alembic 1.20.1, pytest 9.1.1, pytest-asyncio 1.4.0, pytest-xdist 3.8.0. |
| LP persistence chain | Separate Alembic chain/version table; inspected revisions run through `lp009`, whose schema adds one integrity result per document, not book revisions. Static migration-chain test passed. No live `current`, upgrade, or downgrade command was run. |
| Database access | `alembic.lp.ini` obtains `DATABASE_URL` from runtime settings. No value was inspected or printed. Server tests create/drop ORM schema and mutate `lp_document_process`; they were run only against isolated `book_redesign_test`. |
| Migration prerequisites | `lp001` declares foreign keys to core `users.id` and `sections.id`, but this checkout contains no core migration/model for those parent tables. A fresh isolated LP migration test requires a minimal test-only parent-table bootstrap before `lp001`; no production/core schema was changed. |
| Lock/dependency policy | `pyproject.toml` and `uv.lock` are present. No dependency or lockfile changes were made. |

### 2.1 Commands executed

| Exact command | Result |
|---|---|
| `snip pytest -q tests/unit/test_book_studyplan_integrity.py tests/unit/test_book_assembler_boundaries.py tests/unit/test_book_assembler_form_area.py tests/integration/test_pipeline_e2e_book_order.py` | Exit 0; 15 passed, 2 skipped, 1 warning in 28.47s. |
| `snip pytest -q tests/unit/test_repositories.py tests/unit/test_agent_pipeline.py tests/unit/test_reviewer_render_service.py` | Exit 0; 55 passed, 6 warnings in 9.01s. |
| `snip pytest -q tests/unit/test_pipeline_document.py -k book` | Exit 0; 3 passed, 156 deselected, 6 warnings in 1.82s. |
| `snip pytest -q tests/unit/test_lp_migration_chain.py` | Exit 0; 1 passed, 1 warning in 0.18s. This is static migration-chain coverage, not a live database migration. |
| `snip pytest -q` | Exit 1; 1,818 passed, 6 skipped, 79 deselected, 14 warnings in 149.24s; `tests/unit/test_render_pins.py::test_render_pins_match` failed for `a2_p06`. Pytest’s configured defaults exclude `slow` and `server` markers. |
| `snip pytest -q -vv tests/unit/test_render_pins.py::test_render_pins_match` | Exit 1; repeated the same `a2_p06` failure, 1 failed, 6 warnings in 11.70s. Actual kinds contain `form_area: 1`; committed pin expects `paragraph: 1`. The same execution logged failed RapidOCR model resolution. Causality between OCR unavailability and the pin mismatch is not established. The pin is a behavior lock, not source ground truth; it was not rewritten. |

The current suite failure predates any Phase 0 source changes: no source or test changes were made. Do not attribute it to the book-remediation work. The previous Book/Study Plan plan’s recorded full-suite result is historical evidence for a different execution; it does not supersede this current-head run.

## 3. Production-path trace

There are two distinct in-repository routes to book creation. They must be treated independently until callers and runtime activation are reconciled.

```mermaid
flowchart TD
    API[Document process request] --> FP[FilePoller]
    FP --> DR[Document pipeline runner]
    DR --> AB[structure.attach_book]
    AB --> DOC[Persist canonical document and learning units]
    DOC --> ASM1[BookAssembler]
    ASM1 --> INT1[Book / Study Plan integrity record]
    INT1 --> BR1[BookRepository save]
    BR1 --> RUN{run_agents requested?}
    RUN -->|yes| APQ[Agent process enqueue]

    SVC[LearningPlatformService] --> DP[DocumentPersister]
    DP --> ART[Persist document, units, and related artifacts]
    ART --> BPQ[lp_book_process entry]
    BPQ --> BPP[BookProcessPoller]
    BPP --> PIPE[BookPipeline]
    PIPE --> LOAD[Load canonical document, units, and hydrate image bytes]
    LOAD --> ASM2[BookAssembler]
    ASM2 --> INT2[Book / Study Plan integrity record]
    INT2 --> BR2[BookRepository replacement save]
    BR2 --> APQ2[Agent process enqueue]
    APQ --> AGP[AgentProcessPoller]
    APQ2 --> AGP
    AGP --> AGENT[AgentPipeline / Curator]
    AGENT --> CONSUMERS[Curator lesson reader and reviewer page renderer]
```

### 3.1 File-poller route

The document processing endpoint queues a document-process row. `FilePoller` runs the document runner, whose `structure.attach_book()` path creates the book directly from the assembled canonical document and learning units. The path persists extraction evidence and Book/Study Plan integrity results before calling `BookRepository.save_book()`. It can enqueue agent work when `run_agents` is enabled, but that branch checks the flag rather than an explicit source/structural/readiness eligibility contract. The file-poller completion path is not consistently derived from book readiness.

### 3.2 Service / BookProcess route

`LearningPlatformService.process` delegates persistence to `DocumentPersister`, which persists outputs and calls `ensure_entries_for_documents` to create book-process work. The `BookProcessPoller` selects pending jobs, then re-fetches and changes state in separate operations. The claim is not an atomic conditional database transition and has no lease owner/expiry contract. The process-local lock is used for startup recovery, not cross-instance exclusivity.

`BookPipeline.run()` loads the canonical document, restores image bytes from document-image storage, loads LearningUnits, runs `BookAssembler`, rejects only an empty chapter collection, persists Book/Study Plan integrity, replaces the existing book hierarchy, then enqueues agent work unconditionally. The integrity result does not gate that enqueue.

`pipeline.pagewise.attach.attach_completed_units` is also exported from `pipeline.pagewise.__init__` and directly calls `BookAssembler`/`BookRepository`. Repository search found only `tests/unit/test_pagewise_stages.py::test_attach_completed_units` as a caller, so it is not counted as a third active production route; it must still be updated or explicitly removed from the exported module during migration.

### 3.3 Downstream and failure behavior

`AgentProcessPoller` processes agent jobs, and `AgentPipeline` loads the book by document ID and runs the curator; neither consistently validates readiness before consumption. The `agents_only` API route checks for book existence and active document processing, not the integrity record. The BookProcess retry limit is three; exceptions requeue or mark terminal failure, but no lease-based crash recovery or distributed exactly-once claim is demonstrated. A missing integrity row is treated as ready in one reconciliation path.

`start_book_poller()` and `start_agent_poller()` are defined, but no in-repository startup callsites were found in the inspected code. Actual runtime activation depends on the host process and must be confirmed before operational conclusions are generalized.

## 4. Finding-to-code traceability matrix

The confirmation column describes the current code evidence, not implementation completion. Existing tests cited below are coverage inspected or run as listed in §2; they are not proof that the architectural contract is satisfied. All implementation work is `NOT_STARTED` pending the Phase 1 owner decisions in §6.

| ID / severity | Source evidence and current confirmation | Root cause and proposed remediation | Dependencies and required evidence | Implementation status |
|---|---|---|---|---|
| **P1 / P0** Page-first assembly | **Partially confirmed.** `BookAssembler.assemble`, `_build_page_slices`, `_segment_lessons`, `_segment_chapters` in `src/learning_platform/stages/book_assembler/assembler.py:161-201,265-292,654-696,748-784`. Reliable LearningUnit boundaries take precedence when accepted; heading/page segmentation remains the fallback. | Fallback page count and page grouping remain proxies for semantics. Define evidence-backed structural candidates and explicit inferred/degraded fallback; avoid representing page chunks as authorial hierarchy. | Depends on Phase 1 hierarchy and source-location contract. Test explicit TOC, no TOC, missing/inconsistent headings, cross-page sections, page split boundaries, and deterministic reassembly. Existing tests exercise both unit override and fallback but not semantic correctness. | NOT_STARTED |
| **P2 / P0** Heading classification | **Partially confirmed.** `_classify_heading` and `_extract_heading_signals` in `assembler.py:608-652` still use keywords/heading levels and retain at most first chapter/lesson signals for a supplied node collection. | Heading evidence is collapsed into early classification; multiple same-page transitions and false keyword signals are not represented as candidate decisions. Preserve all candidates, evidence, conflicts, and resolution status. | Depends on the candidate contract (Phase 1) and hierarchy resolution (P1). Add multiple-heading-per-page, false-positive, numbering, TOC disagreement, and typography tests. No such adversarial assembler tests were found. | NOT_STARTED |
| **P3 / P1** Single-node unit rejection | **Confirmed for the default configuration.** `BookAssembler.__init__` and `_analyze_unit_boundaries` in `assembler.py:151-157,308-329` default to `min_reliable_boundary_nodes=2`; a threshold of one is configurable. | Minimum cardinality is used as a proxy for boundary evidence. Permit a single-node boundary when ownership and ordering are unambiguous; retain unresolved status only when evidence is insufficient. | Depends on disposition/mapping contracts. Add positive one-node exact-boundary test plus missing/competing-owner negative tests. Current test covers incidental one-node overlap, not a valid one-node unit. | NOT_STARTED |
| **P4 / P0** Partial unit coverage creates residual structure | **Confirmed.** `_segment_lessons_by_units` and `_pages_for_unclaimed_nodes` in `assembler.py:422-481,552-558` assign reliable units, then independently segment unclaimed nodes. No complete source-node disposition validator runs before hierarchy creation. | Assembly begins before proving a total source-node partition. Inventory each canonical node and disposition first, then reconcile residual nodes and validate missing/duplicate/overlap/orphan/exclusion cases. | Depends on source identity and disposition contract (Phase 1). Add source-partition adversarial tests and golden oracles for partial coverage and residual content. | NOT_STARTED |
| **P5 / P0** Ambiguity followed by positional mapping | **Confirmed.** `_match_units_to_segments` in `assembler.py:853-925` can leave equal-overlap segments unassigned in one pass and then pair remaining segments/units by order. `book_studyplan_integrity.py:173-180,251-293` records fallback as a warning path. | The order fallback can erase ambiguity for later consumers; validator validity is not a sufficient “learning-ready” contract for inferred/order-only mappings. Preserve `AMBIGUOUS`/`INFERRED`, block readiness when evidence is insufficient, and never present order as authoritative. | The current prompt explicitly requires that degraded order-only fallback cannot satisfy learning readiness; this supersedes the earlier warning-only treatment for readiness. Test equal overlaps, later fallback, persisted degraded status, and downstream refusal. | NOT_STARTED — required behavior is authorized, implementation pending |
| **P6 / P0** Semantic content conversion loss | **Confirmed.** `_node_to_item` in `assembler.py:1193-1582`; canonical `ContentBlock` definitions in `models/document.py:770-793`; book item union in `models/book.py:24-157`. Exercise, Note, and Callout can become generic `TextItem`; Definition/Reference do not fit the assumed `.text` shape; table cell spans/styles and MathML are incomplete; unsupported branches can return `None`. | Conversion maps by partial shape rather than an exhaustive loss-aware contract. Define typed mappings or explicit unsupported-preserved outcomes; make serialization/hydration total for supported and unknown types. | Depends on approved hierarchy/content schema and internal renderer/curator updates. Add per-source-type mapping, serialization/hydration round-trip, unknown-type, table, equation, and nested-list tests. Current coverage does not exercise most lossy branches. | NOT_STARTED |
| **P7 / P1** Image bytes and missing assets | **Confirmed.** `BookPipeline.run` in `pipeline/book_pipeline.py:66-84`; Figure branch in `assembler.py:1549-1580`; repository stores `ImageItem.data` in JSON at `repositories/book.py:413-425`. Missing bytes produce empty image data; present bytes are base64-embedded. | Book content lacks a stable asset-reference contract and missing/corrupt state. Prefer asset identity plus explicit hydration/availability result; ensure missing required assets prevent readiness. | Depends on source asset identity/storage authorization and migration/renderer design. Test missing/corrupt/shared/repeated assets, captions/alt text, round-trip reference integrity, and readiness. Existing image tests verify current empty-data behavior. | NOT_STARTED |
| **P8 / P1** Cross-node/page relationships | **Partially confirmed.** `BookPage.metadata.source_node_ids` is retained (`assembler.py:948-952,1709-1747`), but `ContentItem` has no general source reference/parent/continuation fields; `_join_question_continuations` exists but is not in the normal normalization chain (`1047-1071`). | Page-level ID lists do not establish per-item ownership or continuation, and specialized helpers do not define a general relationship graph. Add content lineage and explicit parent/continuation/association relations where evidence supports them. | Depends on source identity/disposition and content model decisions. Test question continuation, captions, table children, cross-page sections, and per-item lineage through persistence. | NOT_STARTED |
| **P9 / P1** Document-specific page chrome | **Confirmed.** `_PAGE_CHROME_FRAGMENT_PATTERNS`, `_strip_page_chrome`, `_strip_page_chrome_fragments`, `_looks_like_page_chrome_text` in `assembler.py:78-89,954-980,1085-1123`. | Hard-coded text/geometry rules are not document-evidence-based and do not retain a decision/evidence record. Use document-scoped repetition/position evidence and explicit removal dispositions. | Depends on page geometry/source evidence and disposition model. Add adversarial repeated/nonrepeated-header, body-text collision, publisher variation, and audit-evidence tests. | NOT_STARTED |
| **S1 / P0** No first-class semantic sections | **Confirmed.** `models/book.py:164-204` declares only book/chapter/lesson/page nesting. | Current model cannot express parts, sections, subsections, topics, appendices, or review sections without overloading lessons. Select an extensible structural-node or explicit-type model after consumer/schema review. | Consequential schema/model decision; depends on owner approval and ID migration strategy. Add domain invariants and serialization/API consumer tests. | BLOCKED — owner decision required |
| **S2 / P0** Book and Study Plan share structural identity | **Confirmed.** `BookLesson.unit_id` in `models/book.py:174-184`; validator compares those IDs to Study Plan IDs in `services/book_studyplan_integrity.py:77-180`. | A one-to-one eligible-unit check is the current cross-representation contract, not many-to-many mappings between independent semantic structures. Preserve separate identities and model explicit mappings; decide how existing strict consistency behavior evolves. | Depends on owner decision about the existing accepted Study Plan contract and on the target mapping model. Test many-to-many mapping and independent book/plan shapes. | BLOCKED — owner decision required |
| **S3 / P0** Physical pages are lesson children | **Confirmed.** `BookLesson.pages`/`BookPage` in `models/book.py:164-182`; page slices assembled under lessons in `assembler.py:203-230,532-550`; ORM `BookPageRow` is keyed to `lesson_id` in persistence model. | A physical source page and a semantic content slice are the same child entity. Separate immutable `SourcePage`/location identity from semantic references; do not duplicate source identity when content spans sections. | Requires schema/data and reviewer consumer compatibility analysis. Test same source page referenced by multiple sections and stable page-number navigation. | BLOCKED — owner decision required |
| **S4 / P1** Incomplete content/learning relationships | **Confirmed.** `models/book.py:24-157` has leaf-oriented item types; `LearningUnit` holds some learning metadata separately, without book-content relationships. | The book model lacks first-class examples, objectives, takeaways, glossary entries, exercise groups, answer keys, and activities. Define only the relationships required by source evidence/product use; avoid speculative duplication. | Depends on content contract, consumer inventory, and whether enrichment is in scope. Add type/relationship round-trip and consumer tests. | NOT_STARTED |
| **S5 / P0** Weak structural validation | **Confirmed.** Model defaults in `models/book.py:24-204` permit empty/default structures; `BookPipeline.run` checks only `not book.chapters` before persisting (`pipeline/book_pipeline.py:99-122`). The current integrity service checks Book/Study Plan mapping, not total source coverage or structural validity. | Model construction and chapter existence are treated as structural evidence. Add independent structural, content, asset, source-coverage, mapping, provenance, and readiness validation. | Depends on domain invariants and lifecycle dimensions. Add invalid-title/empty-payload/source-reference/order/partition tests and prove failed states persist without falsely publishing readiness. | NOT_STARTED |
| **D1 / P1** Reassembly replaces hierarchy | **Confirmed.** `BookRepository.save_book` in `repositories/book.py:53-132` deletes/replaces chapters and descendants; generated model IDs default to random UUIDs. Outputs/progress/completion rows store `BookLesson.id` without an FK (`agent_pipeline_outputs.py`, `agent_lesson_progress.py`, `agent_lesson_completions.py`). | Destructive hierarchy replacement invalidates transient IDs while downstream rows can retain them. Define immutable revisions and stable logical identity/remapping before changing save semantics. | Consequential persistence/student-reference decision. Requires migration/backfill, transaction/failure tests, reassembly determinism, and stale-reference handling. | BLOCKED — owner decision required |
| **D2 / P0** Unknown item types silently disappear | **Confirmed.** `_row_to_item` in `repositories/book.py:478-599` logs and returns `None`; `find_by_document` omits `None` items (`201-228`). | Hydration treats an unknown discriminator as optional absence rather than data loss. Fail explicitly or preserve a round-trippable `UnknownContentItem` with validation status. | Depends on serialization contract and all item consumers. Test unknown row read, round-trip, and downstream refusal or explicit unsupported handling. | NOT_STARTED |
| **D3 / P2** Excessive persistence flushes | **Confirmed.** `save_book` flushes after book creation/deletion and in chapter/lesson/page loops in `repositories/book.py:62-132`. | Persistence synchronizes repeatedly at intermediate levels even though the caller owns the transaction. Batch writes at referentially safe transaction boundaries; preserve failure rollback. | Depends on chosen schema/relationship strategy. Add SQL statement/flush-count and large-book performance evidence before optimizing. | NOT_STARTED |
| **D4 / P2** Query amplification | **Partially confirmed; impact unproven.** Full `find_by_document` batches by hierarchy level (`repositories/book.py:201-268`); `find_chapters_by_document`/`find_pages_by_lesson` and `_load_lessons` can issue per-parent/per-page queries (`270-314,384-410`). No production callers of the projection helpers were found in the static search. | Optional repository APIs contain N+1 patterns, but current production impact is not established. Confirm real callers, then batch/projection-load only where needed. | Depends on caller inventory. Add query-count tests for production-used paths and representative book sizes. | NOT_STARTED — caller scope to verify |
| **D5 / P1** Multi-worker BookProcess claim | **Confirmed for BookProcess route.** `BookProcessRepository.find_pending`/`mark_processing` in `book_process.py:44-51,91-95`; `BookProcessPoller` selection and claim are separate operations (`poller.py:448-529,604-624`). The lock guards startup recovery, not claim exclusivity. The direct FilePoller path is distinct. | No database-atomic claim, lease ownership, or stale lease contract. Introduce a database-coordinated claim/recovery model only after deployment/database semantics are confirmed. | Requires supported DB/concurrency semantics and likely schema change; no live multi-worker test run. Add race, crash/lease-expiry, retry-limit, and idempotency tests in an explicitly disposable DB. | BLOCKED — database/deployment approval required |
| **D6 / P0** Existence/validity/readiness conflated | **Partially confirmed; mitigated in part.** A separate document-level integrity record stores ready/blocked/unavailable. However `BookPipeline` does not gate enqueue (`book_pipeline.py:109-138`), direct `attach_book` checks `run_agents` rather than readiness, and reconciliation treats a missing record as ready (`poller.py:759-805`). `AgentPipeline` checks book existence (`agent_pipeline.py:51-93`). | The existing integrity status covers Book/Study Plan consistency only and is not an authoritative structural/source-fidelity readiness contract across all paths. Define lifecycle dimensions and central eligibility predicate consumed by every enqueue and worker. | Depends on owner severity/readiness policy and on stable revision IDs. Test both creation paths, agents-only route, missing/blocked/unavailable records, and downstream consumer refusal. | NOT_STARTED — owner decision required |
| **A1 / P2** No generated TOC/navigation | **Confirmed.** `table_of_contents` is skipped (`assembler.py:56-58`); `CanonicalBook` has no TOC/navigation field (`models/book.py:196-204`). | Navigation is neither a first-class generated projection nor sourced from a resolved semantic hierarchy. Generate navigation from the final hierarchy with stable anchors/source references. | Depends on approved hierarchy and identity contract. Add persisted outline/TOC parity, anchor stability, and cross-reference tests. | NOT_STARTED |
| **A2 / P1** Incomplete revision provenance | **Confirmed.** Source-document extraction fields exist, but Book has generic metadata rather than a revision manifest; integrity row is unique per document (`lp009_book_studyplan_integrity.py:23-50`). | There is no immutable book revision binding source/configuration/algorithm versions and validation evidence. Define a reproducible manifest under repository metadata/version conventions. | Depends on revision model and migration/identity owner decision. Test equivalent-run determinism and changed-algorithm revision lineage. | BLOCKED — owner decision required |
| **A3 / P1** Downstream agent readiness gate missing | **Confirmed.** Unconditional enqueue after Book save in `book_pipeline.py:122-132`; direct path and `agents_only` route also lack consistent readiness checks (`structure.py:557-775`, `documents_write.py:135-172`). | Eligibility is not a single enforced contract at enqueue and consumption; diagnostics do not prevent all consumers from running. Centralize and enforce revision-specific readiness. | Depends on D6 readiness contract and revision identity. Add enqueue refusal and worker-side defense tests for both creation paths and missing integrity evidence. | NOT_STARTED — owner decision required |
| **A4 / P0** Source fidelity and educational transformation conflated | **Confirmed.** `BookAssembler` builds semantic output using learning-unit, heading, and page-fallback rules while `CanonicalDocument` is the source representation (`assembler.py:1-16,161-253`). There is no separate faithful source-book vs enriched learning projection. | One Book abstraction currently serves source-derived content, semantic structure, and learning projection. Define ownership boundaries and explicitly separate source preservation from optional pedagogical enrichment. | Depends on owner-approved domain and consumer model (S1/S2). Test source round-trip, semantic projection lineage, and no enrichment in source-faithful output. | BLOCKED — owner decision required |

### 4.1 Disposition totals

Across the 24 original review findings, 19 are confirmed and 5 are partially confirmed. None is classified as not reproduced, already resolved, or superseded by this current-head audit. Partial findings are P1, P2, P8, D4, and D6. These are review dispositions only; no implementation finding is closed.

## 5. Consumer, persistence, and test-impact inventory

### 5.1 In-repository consumers found

- `src/learning_platform/agents/curator/orchestrator.py` traverses `CanonicalBook → chapters → lessons → pages → items` and extracts lesson text.
- `src/learning_platform/agents/reviewer.py` retrieves pages by physical page number; a dict keyed by that number can overwrite multiple page slices sharing the same original page number.
- `src/learning_platform/capabilities/reviewer_render/service.py` renders a `BookPage` and its current item union.
- `src/learning_platform/pipeline/agent_pipeline.py` loads a full book and starts the curator based on existence.
- `src/learning_platform/api/routes/documents_write.py` has an agents-only path that checks book existence/active processing but not current readiness.
- `BookRepository` exposes full-book and projection methods. Full-book reads batch rows by hierarchy level; some unused projection/helper routes perform per-parent/per-page reads.
- No general public CanonicalBook response schema or Book retrieval endpoint was found in the inspected API. External clients, host startup configuration, and student-facing applications are outside this checkout and remain unaudited.

### 5.2 Persistence contract

The ORM hierarchy is `lp_books → lp_book_chapter → lp_book_lesson → lp_book_page → lp_book_item`; item type and content are stored in string/JSON columns. The initial LP baseline defines the hierarchy, cascading children, and indexes. `lp_books.document_id` is unique. `unit_id` values are nullable UUID columns without database foreign keys. `lp009` adds one Book/Study Plan integrity row per document; this is not revision history.

`BookRepository.save_book()` does not commit; the caller owns the transaction. Its current replacement delete/insert behavior is transactionally grouped by the caller, but it does not preserve generated child IDs. Agent output, lesson progress, and completion data store those IDs as plain UUID values, so reassembly can leave references to previous lesson identities. Image bytes are hydrated from document-image storage and then embedded in book JSON; no stable Book-item-to-asset reference is established.

### 5.3 Existing test coverage and gaps

The current focused tests cover reliable unit-boundary overrides, deterministic page fallback, diagnostics, Study Plan integrity, image-byte encoding/missing-data behavior, some form-area/list conversion, repository Book-shelf behavior, and document-to-book item ordering. The persistence tests inspected do not establish a full BookRepository round-trip across every item type. No existing evidence was found for complete source-node partition validation, valid one-node ownership, multi-heading structural resolution, unknown-item preservation/refusal, stable revision identity, page/item lineage round-trip, migration of student-facing references, cross-process BookProcess claiming, or readiness-gated enqueue for all paths.

## 6. Proposed dependency sequence and owner decisions

### 6.1 Proposed sequence

1. **Phase 0 — Current-head inventory:** repository-local code/test/persistence audit recorded here. External consumer and live database evidence remain explicitly blocked.
2. **Phase 1 — Domain decisions:** decide whether to evolve the existing hierarchy additively or replace it with a revisioned semantic model; define identity, source-page/reference, mapping, readiness, and unknown-type contracts. No schema/API implementation before review.
3. **Phase 2 — Structural/source contracts:** evidence-backed candidates, complete source dispositions, ambiguity preservation, one-node unit qualification, and deterministic fixtures.
4. **Phase 3 — Typed content/assets:** exhaustive source-to-book type mapping, stable asset identities, unsupported-content visibility, and full round-trip.
5. **Phase 4 — Persistence/revision/consumers:** only after approved schema and ID transition; implement transactional persistence, unknown-type behavior, and consumer migration.
6. **Phase 5 — Lifecycle/workers/readiness:** one readiness contract enforced in both Book creation paths, all job enqueue points, and the consuming worker; implement database claim/lease only after supported deployment semantics are approved.
7. **Phase 6 — Qualification:** source-backed fixture corpus, persistence and consumer contracts, server/concurrency tests in an approved disposable test database, performance evidence, and separate B1–B6 gate reports.

This sequencing keeps domain and identity decisions ahead of assembly and persistence work. Existing repository decisions already govern Alembic as the only LP migration mechanism, but they do not choose the new Book revision/data model.

### 6.2 Owner decisions required before consequential work

1. **Canonical hierarchy direction:** the prior Book/Study Plan plan records the existing `CanonicalBook → Chapter → Lesson → Page → Item` as the first-release contract. The new prompt and conceptual architecture require Parts/Sections/Subsections/Topics/Appendices and independent source pages. Approve an additive revisioned domain model, or select a different transition approach; identify what current Book consumers must continue receiving.
2. **Student/agent reference migration:** outputs, progress, and completion data are keyed by generated `BookLesson.id`. Choose stable logical identity, explicit old-to-new remapping, or regeneration/invalidation policy. The production/shared data inventory is not available in Phase 0.
3. **Readiness dimensions:** current persisted status means Book/Study Plan unit consistency, not source fidelity or structural validity. Define how the prompt’s independent dimensions combine into `ready`, `blocked`, `unavailable`, and publication eligibility; missing/invalid assets and unresolved source dispositions must not be silently treated as ready.
4. **Server test database:** `tests/server/test_poller_db_state.py` creates and drops ORM tables and deletes from `lp_document_process` on the configured database. Provide/confirm a disposable isolated test target or authorize a safe test setup before server/migration/concurrency runs.
5. **External consumer scope:** no general Book API schema or client exists in this checkout, and host poller startup callsites were not found. Identify external clients/host orchestration to audit, or explicitly bound compatibility review to this repository.

### 6.3 Risks and unresolved questions

- The BookProcess path and FilePoller path have different enqueue/completion/readiness behavior; fixing one alone would leave another bypass.
- A semantic hierarchy/data migration can invalidate lesson IDs referenced by agent outputs and learner progress; choosing new schema before data and consumer policy risks orphaning records.
- `lp009` readiness is per document, not per immutable revision. Concurrent reprocessing can make the status refer to a different Book than a queued agent job unless revision identity is added.
- Existing source page slices repeat a physical page number; reviewer lookup by page number can lose slices today. A new source-page reference contract must preserve consumer navigation rather than merely normalize storage.
- Full default qualification is blocked by the reproducible `a2_p06` render-pin mismatch. OCR model resolution failed in this environment; the relationship between that failure and the mismatch is unproven. Do not rewrite the pin without authorization and source-evidence review.
- The isolated server test suite passed, but the LP Alembic chain requires pre-existing core `users` and `sections` tables that are outside this checkout. Add a minimal, isolated migration-test bootstrap and verify it; do not create or alter these tables in any shared database.
- No production/shared database migration or deployment was run; `book_redesign_test` is the only authorized database target.

## 7. Phase 0 closure inventory

| Criterion | Status | Evidence / outstanding action |
|---|---|---|
| Read governing instructions and locate nested instructions | VERIFIED | Repository `AGENTS.md` read; glob found no nested `AGENTS.md`. |
| Record branch, revision, and initial worktree | VERIFIED | Branch `feat/book-redesign`; HEAD `4cba837`; only the attached untracked prompt was present and left unchanged. |
| Trace all production paths, failure/retry, and downstream triggers in this checkout | VERIFIED | Both FilePoller/direct-attach and service/BookProcess paths are traced in §3; host startup activation remains external. |
| Verify all original review findings | VERIFIED for repository source inspection | All 24 findings receive explicit current-code dispositions and evidence in §4; none is silently omitted. |
| Inventory in-repository API, render, agent, persistence, and ID consumers | VERIFIED for repository-local source | §5; external API clients/student applications are not visible. |
| Record current interpreter/dependency and static persistence constraints | VERIFIED | §2 and §5.2; live schema state is not queried. |
| Execute relevant safe test baseline | VERIFIED | Focused and configured default suite commands/results in §2.1; one reproducible unrelated render-pin baseline failure. |
| Execute live server/migration/concurrency tests | BLOCKED | Server fixture creates/drops tables and clears a configured database. Requires an explicitly disposable test target/owner direction. |
| Complete external-client and host-startup audit | BLOCKED | External applications and deployment configuration are not in this checkout. Requires supplied scope or explicit repository-only boundary. |
| Approve target domain, identity, migration, and readiness contracts | BLOCKED | Owner decisions required in §6.2 before Phase 1 implementation. |

**Phase disposition: PARTIAL/BLOCKED at the approval boundary.** Repository-local discovery and non-server baseline evidence are complete. Remaining items are not treated as verified: live database/concurrency qualification and external consumers require environment/scope authorization; the hierarchy transition and identity/data migration require explicit owner approval. The order-only fallback readiness restriction is authorized by the current prompt but remains unimplemented. No source implementation was started.

## 8. Owner direction and Phase 0 closure update — 2026-12-01

After the initial audit, the owner confirmed that the platform has one external consumer, authorized use of the PostgreSQL Docker instance for server tests, and stated that existing Book data does not need migration. This authorizes a redesign without a legacy Book-data backfill. The in-repository Curator and Reviewer paths remain implementation consumers and must both be updated or deliberately adapted.

The named `learning_platform_testing` database contained 16 live tuples across its existing tables. The server-test fixture’s `Base.metadata.create_all/drop_all` lifecycle could remove unrelated seeded rows there, so it was left untouched. A new empty `book_redesign_test` database was created in the authorized Docker instance and verified to have zero public tables before use. The initial TCP test connection failed before test setup because the container's configured password did not authenticate the existing database role; no schema was changed by that attempt. A separate generated test role was used in memory for the retry, with credentials omitted from output.

| Exact test invocation | Result | Environment and evidence |
|---|---|---|
| `pytest -o addopts= -m server -q tests/server/` | 12 passed in 6.25s | Executed through an in-memory connection bootstrap against the isolated `book_redesign_test` database using the `learning-platform-postgres-test` Docker container. No migration was run. The server fixture created and dropped its ORM tables. The populated `learning_platform_testing` database was not modified. |

The owner scope resolves the former external-consumer and test-target blockers. Phase 0 is now **COMPLETE for the approved repository and single-consumer scope**: all in-repository paths/findings are inventoried and the default plus server test baselines are recorded. The `a2_p06` render-pin failure remains a pre-existing, reproducible non-server baseline failure. Phase 1 may proceed with a revisioned semantic redesign and no old Book-data backfill; schema shape, lifecycle contracts, and internal-consumer changes remain to be designed and verified in Phase 1 before implementation increments.

The Phase 1 physical domain contract is now recorded in `docs/chatgpt/designs/canonical-book-domain-and-assembly-architecture.md` §13. It selects a revisioned semantic hierarchy that references existing canonical source nodes and maps LearningUnits independently; old Book child rows are not backfilled, and the forward migration will fail closed if its child-table preflight finds rows.

## 9. Sensitive test-setup incident

The first host-to-container connection attempt used the container’s configured credential, which did not authenticate the existing database role. The resulting driver traceback emitted credential material. No credential value is reproduced in this report, and no existing credential/configuration was changed. The retry used a separate test role for the isolated database; its credential was held in memory and filtered from command output. An OPEN engineering recommendation records that the exposed test-only credential should be rotated before reuse. This incident did not alter the pre-existing `learning_platform_testing` database.

## 10. Persistent local test configuration

`.env.book_redesign` now contains `ENVIRONMENT`, `DB_ENV`, and `DATABASE_URL` for the isolated `book_redesign_test` database. The file is matched by the existing `.env.*` Git ignore rule and has mode `0600`; values are intentionally not reproduced here. The application does not automatically load this filename, so subsequent test runs must explicitly export/source it or load it through the caller’s process. No standard `.env` file was modified.

The server suite was rerun through this persisted configuration and again passed: `pytest -o addopts= -m server -q tests/server/`, 12 passed in 6.05s. The role password is held only in the ignored env file; output remained redacted.
