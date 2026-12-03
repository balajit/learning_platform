# Book Creation Remediation Plan

**Status:** Phases 0–6 are complete within their scoped criteria; Phase 7 is COMPLETE under the owner's explicit 2026-12-03 deferral of its remaining source-grounded, independent-outline, human-review, and rollout evidence items; no production-capacity, educational-suitability, authentic-source-fidelity, or overall B1–B6 claim is made

**Review remediation status (2026-12-03):** Agent poller shutdown now explicitly cancels and awaits both operation and heartbeat tasks. Lease transitions use the database UTC clock when no deterministic test clock is supplied. The B1 status below is limited to synthetic source accounting; authentic source fidelity remains not assessed.
**Date:** 2026-12-03
**Review:** `docs/chatgpt/reviews/book-creation-adversarial-review-20261202.md`
**Design:** `docs/chatgpt/designs/canonical-book-domain-and-assembly-architecture.md`

## 1. Objective

Remediate book creation so that source fidelity, semantic book structure, learning-unit mappings, study-plan progression, content semantics, and publication readiness are distinct and independently verifiable.

This plan tracks the owner-authorized Book redesign. Database changes and server tests are limited to dedicated isolated PostgreSQL databases (`book_redesign_test`, `book_redesign_migration_test`, and `book_redesign_agent_test`); no production/shared database migration or deployment is authorized. The owner approved commit `0747516` for the BC15282 fix set; no further commit or push is authorized without separate approval.

## 2. Scope and boundaries

### Included in proposed scope
- Main book processing and assembly path.
- Book domain model and persistence.
- Structural analysis and source-node disposition.
- Learning-unit mapping.
- Content type preservation.
- Asset references.
- Book lifecycle, revision, provenance, and readiness.
- Job claiming and downstream enqueue gating.
- Tests, fixtures, validation reports, and documentation.

### Explicit boundaries
- No migration/backfill of legacy Book hierarchy data; the owner states no existing Book data needs migration.
- No production/shared database migration or deployment.
- No new public Book API endpoint is in scope; update in-repository Curator/Reviewer consumers directly.
- Student-owned data (profiles, progress, bookmarks, highlights, personal annotations/notes, and learner-to-content associations) stays exclusively in the external consumer; do not add student models, persistence, APIs, integrations, or lifecycle management. Validate internal exact-revision references only; external reference preservation/remapping/invalidation is a separate future integration decision requiring the consumer's repository/schema and identity contract plus explicit approval.
- No compatibility branch or legacy Book read/write behavior.
- No new dependency or content enrichment/LLM generation feature without separate approval.
- No commit or push without explicit approval for that specific change set.

## Current execution checkpoint — 2026-12-02

Phase 0 is complete for the owner-bounded repository/single-consumer scope; see [`../validation/book-creation-phase0-current-head-inventory-20261201.md`](../validation/book-creation-phase0-current-head-inventory-20261201.md). Phases 1–3 are complete at their scoped criteria, including the BC15282 review remediation documented in validation §9.12. Phase 4 was approved to start after commit `0747516`; the kickoff, P4-01 test, and owner-approved design constraints are recorded in validation §9.13 and architecture §18. Historical Phase 4 baseline evidence recorded 2,068 passed, 10 skipped, 81 deselected, and 1 failed in 128.64s; the failure was `tests/unit/test_render_pins.py::test_render_pins_match` (`a2_p06`, expected `paragraph`, actual `form_area`). Repository-wide Ruff then reported unrelated `db_design/` findings while changed-file Ruff passed. Those execution-state notes predate the final Phase 4 implementation commit. The Phase 4 implementation was committed and pushed as `a6975bec67dd7d1d797445de80ffb84d7a129c2b` on `feat/book-redesign`, parent `0747516dac7fd5dea89b247dfa3273403af7b049`; the reviewed default-suite result and residual classifications are preserved in validation §9.16. The A6975BE remediation and LP015 qualification are complete in commit `0e7f015` (`fix(book): close Phase 4 provenance review findings`), which is now at `origin/feat/book-redesign`. The owner subsequently authorized Phase 5; its schema/migration and external-consumer boundaries remain separate approval gates. No production/shared database operation or deployment is authorized.

The Phase 1 physical domain contract is recorded in `docs/chatgpt/designs/canonical-book-domain-and-assembly-architecture.md` §13. Full and targeted reprocessing now retain immutable ProcessingRuns, canonical source snapshots/images, LearningUnit versions and lineage, semantic StudyPlan versions, run-scoped assessments, and agent execution/output provenance. Book readiness verifies the canonical snapshot payload digest separately from the raw source-file SHA-256 and archive identity. Complete candidates publish through expected-predecessor CAS only after exact artifact selection; incomplete, failed, and losing candidates do not replace the current pointer. The migration head is `lp013`. RPR-00–10 and RPT-01–09 are verified by the focused and isolated database evidence below. No overall B1–B6 gate is claimed passed; the broader source-fidelity, structure, usability, and human-review gates remain separately qualified.

### Phase 1 live completion inventory

| ID | Requirement source | Acceptance condition | Status | Evidence / next action |
|---|---|---|---|---|
| B1-P1-01 | ORIGINAL_REQUIREMENT | Pydantic domain models represent immutable Book revisions, typed semantic hierarchy, source lineage/dispositions, mappings, unsupported content, and a separate immutable BookReadinessAssessment. | VERIFIED | `BookRevision` no longer embeds readiness; the separate assessment owns readiness/report diagnostics. Domain, pure validator, repository, idempotency, and plan-only-change tests pass in the focused 360-test population. |
| B1-P1-02 | EXISTING_DECISION / DERIVED_REQUIREMENT | LP ORM metadata and forward Alembic migration match the revisioned hierarchy, exclude retired Book mappings, and fail closed if legacy Book child rows exist. | VERIFIED | Retired child/integrity ORM mappings are absent; SQLite `lp001`–`lp013` chain and ORM metadata tests pass; the dedicated isolated PostgreSQL migration database upgraded `lp012` to `lp013` and read-only catalog verification confirmed run/current-pointer/unit-version, assessment/agent tuple, semantic-ID, and retention constraints. |
| B1-P1-03 | ORIGINAL_REQUIREMENT | Source, Book, and LearningUnit/StudyPlan are separate; structure/mapping/content invariants have executable tests. | VERIFIED | Revisioned domain, assembly, round-trip persistence, StudyPlan-only assessment, source-disposition, asset, and readiness tests pass in focused suites. Full reprocessing history is separately tracked in RPR. |
| B1-P1-04 | ORIGINAL_REQUIREMENT | Curator, Reviewer, agent jobs, and outputs use revision-specific structure/source locations; jobs pin and validate the full readiness tuple. | VERIFIED | Reviewer/reporting, agent/API, exact tuple worker validation, rollback, and output-preservation suites pass; the isolated PostgreSQL poller/CAS population passes 14 tests. Run/output provenance is also verified under RPR-10/RPT-08. |
| B1-P1-05 | DERIVED_REQUIREMENT | Deterministic Book identity/fingerprint includes source and LearningUnit mapping inputs; save/load/idempotency behavior is tested without including StudyPlan identity. | VERIFIED | Assembler deterministic fingerprint tests cover same/equivalent inputs and changed mapping inputs; repository tests cover normalized round-trip and idempotent fingerprint reuse. StudyPlan-only invalidation is tracked independently in B1-P1-09. |
| B1-P1-06 | DERIVED_REQUIREMENT | Structural candidate decisions explicitly identify their materialized node, and unresolved/rejected candidates cannot masquerade as resolved hierarchy. | VERIFIED | Domain/assembler tests cover required/valid/invalid resolution links and unresolved-boundary placement; repository round-trip and lp011 composite FK are verified. |
| B1-P1-07 | ORIGINAL_REQUIREMENT | StudyPlan replacement creates an immutable version, preserves prior rows, and explicitly selects one current version without mutating/deleting history. | VERIFIED | Semantic-fingerprint reuse, exact per-run plan selection, changed-membership versioning, and historical child/reference retention pass repository, persister, and run-selection tests in the 136-test integrated focused population. |
| B1-P1-08 | ORIGINAL_REQUIREMENT | BookReadinessAssessment is immutable and keyed by exact run, BookRevision, StudyPlan version, unit-set digest, and readiness-rules version; it owns readiness/report diagnostics. | VERIFIED | `lp013` run-scoped assessment key/FKs and immutable repository behavior pass; cross-run stale READY rejection and canonical-vs-raw digest integrity/matching tests pass in the integrated focused populations. |
| B1-P1-09 | ORIGINAL_REQUIREMENT | A StudyPlan-only change creates/reuses an assessment without creating a BookRevision; exact matching tuples are idempotent and prior READY assessments are never reused for another version/digest. | VERIFIED | SQLite persistence test proves changed plan version creates a new BLOCKED assessment without a new BookRevision, the old assessment remains unchanged, and the same tuple reuses its assessment/job. Cross-run re-evaluation is RPR-05–07. |
| B1-P1-10 | ORIGINAL_REQUIREMENT | AgentProcess pins `(processing_run_id, book_revision_id, study_plan_version_id, readiness_assessment_id)` and enqueue/worker reject missing, mismatched, non-current, or non-READY tuples. | VERIFIED | Run plus exact artifact tuple is checked at enqueue/worker start; isolated poller/server tests pass, and SQLite agent execution preservation verifies distinct executions retain outputs/progress/completion. |
| B1-P1-11 | DERIVED_REQUIREMENT | Forward migration adds immutable assessment/version storage and exact agent tuple constraints without guessing legacy job identities. | VERIFIED | SQLite migration chain through `lp013`, fail-closed preflight, legacy-row retention, and dedicated isolated PostgreSQL `lp012`→`lp013` catalog qualification all pass. |
| B1-P5-01 | DERIVED_REQUIREMENT | Pure assessment validation requires complete eligible LearningUnit coverage and exact StudyPlan unit-set equality without mutating BookRevision. | VERIFIED | Pure validator produces a separate assessment; complete inventory, duplicate-preserving digest, missing-plan, mapping, source, and asset cases pass focused tests. |

### Readiness-assessment contract audit and risk controls

The owner selected **separate immutable readiness assessments**: `BookRevision` remains the semantic Book artifact; a StudyPlan-only change creates a new assessment, never a new BookRevision. The initial key `(book_revision_id, study_plan_version_id, unit_set_digest, rules_version)` is extended by the append-only reprocessing decision to `(processing_run_id, book_revision_id, study_plan_version_id, unit_set_digest, rules_version)`, because an identical revision/plan pair in a new run must receive a fresh assessment. New agent jobs pin `(processing_run_id, book_revision_id, study_plan_version_id, readiness_assessment_id)` and reject stale tuples.

| Risk | Existing condition | Required control / acceptance evidence |
|---|---|---|
| StudyPlan history loss | `DocumentPersister._persist_outputs()` and unit-stage reprocessing call destructive document/unit deletes; StudyPlan replacement also mutates `is_current`. | Stage all artifacts under an immutable ProcessingRun and select the current StudyPlan through the published-run artifact pointer. No reprocessing path may delete plan children or update an historical plan row. |
| Reused child IDs across versions | Lesson/Milestone/Checkpoint domain IDs can repeat while storage row IDs are global; these relationships must remain queryable. | Retain version-scoped `plan_item_id` and distinct storage IDs; additionally pin logical LearningUnit identity and exact version from each historical lesson. Keep the existing same-child-ID test and add cross-run FK tests. |
| Stale READY reuse | Existing assessment key excludes ProcessingRun, so identical BookRevision/StudyPlan/digest/rules can reuse old READY across full reprocessing. | Add `processing_run_id` to assessment identity and require the current published run at enqueue/worker; a new run always gets a new assessment even when semantic artifacts are reused. |
| Duplicate assessments under concurrency | Assessment storage has a unique key but no run identity or full publication arbitration. | Enforce unique `(processing_run_id, book_revision_id, study_plan_version_id, unit_set_digest, rules_version)` keys and serialize same-document run sequence/publication; test race recovery and single winner. |
| Stale jobs after plan replacement | Jobs pin the three artifact IDs but not the ProcessingRun; outputs are revision/node-scoped and can be deleted/replaced for another execution. | Pin run plus exact artifact tuple; preserve execution/output rows and make output writes idempotent only within one agent execution. |
| Unsafe legacy job migration | Existing agent rows have no ProcessingRun ID; old assessments likewise have no run identity. | Preserve legacy rows unchanged with null run provenance; they cannot authorize work in a new run. New migration preflights inconsistent references and never fabricates lineage or deletes jobs. |
| Missing StudyPlan identity | A non-ready assessment may exist without a StudyPlan. | Keep nullable StudyPlan identity only for non-READY assessments, but require a ProcessingRun ID for all newly created assessments and never enqueue a no-plan assessment. |

### Authorized full-reprocessing append-only extension — scoped implementation complete

The owner requires full and targeted document reprocessing to create new history rather than rewrite it. Contract, schema/FK, migration, retention, and publication design is recorded in `docs/chatgpt/designs/canonical-book-domain-and-assembly-architecture.md` §13.9–13.11. The `lp013` migration, run/lineage repositories, complete and targeted persistence paths, Book readiness, agent provenance, and pagewise archive identity are implemented and qualified at scoped levels. The earlier recommendation to clarify this lifecycle is superseded by the owner's explicit retain-history decision. The default-suite render-pin failure is unrelated to these criteria and remains explicitly recorded as a residual baseline failure.

| ID | Requirement source | Atomic acceptance condition | Status | Evidence / next action |
|---|---|---|---|---|
| RPR-00 | ORIGINAL_REQUIREMENT | Inspect document/run, BookRevision, StudyPlan, LearningUnit, readiness, agent-output, FK, transaction, and reprocessing contracts; record schema, migration, retention, and concurrency design before implementation. | VERIFIED | Contract review and selected run/snapshot/identity/version/lineage/published-pointer design are recorded in architecture §13.9–13.11; implementation evidence is below. |
| RPR-01 | ORIGINAL_REQUIREMENT | Every full or targeted document reprocessing operation has a new immutable ProcessingRun identity distinct from mutable queue/retry state. | VERIFIED | `lp013`, queue/run association, retry identity, direct runs, partition runs, and append-only persistence tests pass; operational retries reuse their run while a new reprocess operation receives a new identity. |
| RPR-02 | ORIGINAL_REQUIREMENT | All historical StudyPlan versions and their original logical LearningUnit references survive reprocessing unchanged. | VERIFIED | Full rerun, membership-change, pagewise rerun, semantic plan version, and historical-selection tests preserve prior plan and child references. |
| RPR-03 | ORIGINAL_REQUIREMENT | Historical LearningUnit identities/versions remain queryable; unchanged/replaced/split/merged/removed/created transitions have explicit lineage, never title/order-only continuity. | VERIFIED | Pure lineage tests cover all specified relations and unresolved cases; run-version persistence/retrieval, exact replay, conflict rejection, and pagewise source-anchor lineage pass. |
| RPR-04 | ORIGINAL_REQUIREMENT | Reprocessing reuses a StudyPlan version only for an identical semantic fingerprint; content, membership, or semantic-order change creates a new version. | VERIFIED | StudyPlan semantic fingerprint/reuse and changed-membership persistence regressions pass; historical versions remain immutable and run-selected. |
| RPR-05 | ORIGINAL_REQUIREMENT | Historical assessments remain immutable and retain run, BookRevision, StudyPlan version, unit-set digest, and rules identity. | VERIFIED | `lp013` exact run/revision/plan/digest/rules identity, retention FKs, and assessment immutability pass SQLite and PostgreSQL migration/catalog qualification. |
| RPR-06 | ORIGINAL_REQUIREMENT | A historical READY assessment cannot authorize any different processing run, even if BookRevision and StudyPlan version are reused. | VERIFIED | Same revision/plan across two run IDs creates distinct assessments; stale run tuple is rejected by current-pointer/enqueue/worker validation tests. |
| RPR-07 | ORIGINAL_REQUIREMENT | Readiness is reevaluated for the exact new run’s selected BookRevision and StudyPlan version before publication/authorization. | VERIFIED | New pagewise runs publish successfully only after exact snapshot, raw digest/archive, BookRevision, plan, and readiness selection; canonical snapshot integrity is checked independently. |
| RPR-08 | ORIGINAL_REQUIREMENT | Historical StudyPlans, LearningUnits, Book mappings, assessments, and agent executions remain referentially valid/queryable when units are no longer current. | VERIFIED | `lp013` RESTRICT/composite FK migration tests, two-run unit/plan retrieval, changed membership, and agent-output preservation tests pass. |
| RPR-09 | ORIGINAL_REQUIREMENT | Current-run/version selection and publication are explicit and atomic; failed or losing concurrent runs cannot expose partial state, roll back a newer publication, or publish duplicates. | VERIFIED | SQLite failure/stale candidate and pointer-preservation regressions pass; isolated PostgreSQL concurrent CAS test has exactly one published winner and a retained superseded loser. |
| RPR-10 | ORIGINAL_REQUIREMENT | Historical agent executions, outputs, progress, completion, and all pinned artifact identities remain preserved across reprocessing. | VERIFIED | Agent execution preservation tests retain outputs/progress/completion across executions; exact run/artifact tuple validation and isolated PostgreSQL poller tests pass. |

| Test ID | Atomic test acceptance condition | Status | Evidence / next action |
|---|---|---|---|
| RPT-01 | Full reprocessing with unchanged units preserves logical IDs, creates run-scoped immutable versions/lineage, and reuses an identical StudyPlan version without reusing a prior assessment. | VERIFIED | Full persister/pagewise rerun and run-scoped readiness tests pass; each run retains its own immutable versions and receives a fresh assessment. |
| RPT-02 | Changed LearningUnit membership creates explicit new/removed identities and a new StudyPlan version while preserving prior references. | VERIFIED | `test_unit_membership_change_versions_new_plan_and_retains_old_selection` verifies exact new-run identity selection and retained prior plan/unit references. |
| RPT-03 | Replacement, split, merge, and removal produce explicit evidence-backed lineage; title/order-only coincidence never establishes continuity. | VERIFIED | `test_learning_unit_lineage.py` covers explicit replacement/split/merge/removal/created/unchanged and unresolved/title-order cases; repository tests round-trip run lineage. |
| RPT-04 | Historical StudyPlan versions, child rows, source/unit references, and readiness assessments can be retrieved unchanged by exact IDs/run. | VERIFIED | Run-scoped LearningUnit/plan repositories and the full-rerun/membership tests retrieve exact historical run versions unchanged. |
| RPT-05 | A prior READY assessment is rejected for a new ProcessingRun even when BookRevision, StudyPlanVersion, unit digest, and rules are otherwise identical. | VERIFIED | `test_same_revision_and_plan_are_run_scoped_and_stale_ready_run_is_rejected` verifies distinct assessment identity and stale worker rejection. |
| RPT-06 | Failed/incomplete reprocessing leaves the prior published run and every current artifact pointer unchanged. | VERIFIED | Persistence failure, direct-service failure, incomplete candidate, stale pagewise candidate, and missing-archive tests preserve the current pointer. |
| RPT-07 | Concurrent same-document processing has one publication winner; losing/duplicate publication cannot duplicate or roll back current state. | VERIFIED | `tests/server/test_processing_run_concurrency.py` passes on isolated `book_redesign_agent_test`: one CAS winner; loser remains superseded. |
| RPT-08 | Historical FKs remain valid across unit replacement and agent execution/output/progress/completion rows retain their exact run/artifact provenance. | VERIFIED | SQLite `lp013` FK/retention tests, repository run-selection tests, and agent execution preservation population pass; PostgreSQL catalog confirms retention constraints. |
| RPT-09 | Targeted stage reprocessing appends run-scoped outputs and cannot delete/replace historical LearningUnit, StudyPlan, assessment, Book mapping, or agent artifacts. | VERIFIED | `test_stage_reprocess.py` and targeted persister regressions pass; incomplete targeted runs fail closed and do not publish. |


## 3. Phase plan

### Current phase inventory — 2026-12-03

| Phase | Status after this task | Pending items |
|---|---|---|
| 0 — Read-only inventory and baseline | COMPLETE within the owner-bounded repository/single-consumer scope. | None in the scoped inventory; external B1–B6 qualification is not implied. |
| 1 — Domain contracts and structural invariants | COMPLETE for its approved domain, append-only, provenance, migration, consumer, and readiness criteria. | No Phase 1 item is reopened by Phase 3. |
| 2 — Structural analysis and semantic assembly | COMPLETE for P2-01–P2-16 and the P2-17–P2-22 documentation criteria. R396-01–06/P2-05/P2-12 are independently verified in validation §9.10. | No Phase 2 item remains pending in this scoped plan. |
| 3 — Typed content preservation and asset references | COMPLETE within scoped criteria; baseline P3-01–P3-12 and review criteria BC15282-01–05 are VERIFIED. | The historical OCR-dependent render-pin mismatch is reconciled in validation §9.22 using owner-approved local OCR models; no pin expectation change remains in the final tree. |
| 4 — Book structure, learning mappings, and navigation | COMPLETE within the authorized P4-01–P4-07 inventory after A6975BE-01–05 remediation and guarded LP015 SQLite/PostgreSQL qualification; handoff commit `0e7f015` is pushed. | No remaining Phase 4 acceptance criteria. Phase 6–7, production/shared migration, deployment, new commits/pushes, and unrelated work remain separate scopes. Overall B1–B6 qualification is not implied. |
| 5 — Persistence, revision, and lifecycle | COMPLETE within the 10-item Phase 5 inventory and owner-approved repository/upstream boundaries. | No remaining Phase 5 acceptance criteria. Future schema/migrations and external-consumer changes remain separately gated; neither was required for this phase. |
| 6 — Worker safety and adversarial validation/qualification | COMPLETE within the owner-revised B6 platform-behavior scope; P6-01–P6-06, all 15 fixture oracles, and all required platform layers are verified; B6 PASS in validation §9.22. | No outstanding B6 platform-behavior criterion. Human educational review is deferred and outside B6; Phase 7 remains pending. |
| 7 — Adversarial qualification and rollout | COMPLETE within repository-local qualification scope; remaining items DEFERRED by owner. | Repository-local fixture, structural/content/mapping/asset/revision/persistence/concurrency/consumer, scale/memory, determinism, and unsupported/degraded behavior evidence is recorded in `docs/chatgpt/validation/phase7-qualification-progress-20261203.md`, `docs/chatgpt/validation/phase7-unsupported-source-classes-20261203.md`, and validation §9.23. Authentic source artifacts, independent outlines, human educational review, and broader rollout/production-capacity evidence are explicitly deferred and not claimed complete. |

The original Phase 4–7 bullets below remain the controlling task inventory, extended for Phase 6 by the owner-supplied qualification requirements in `docs/chatgpt/prompts/book_redesign_prompt.md` §10. The owner separately authorized P6-02/P6-04 additive schema changes and migration application only to `book_redesign_agent_test`; no production/shared database operations, deployment, new public APIs, external-consumer changes, commits/pushes, or student-owned data work are authorized. The Phase 0 inventory and prior Phase 5/Phase 6 source audits remain historical evidence; this execution starts at Phase 6 as directed.

### Phase 0 — Read-only inventory and baseline

**Purpose:** Establish exact current contracts before design/implementation.

Tasks:
1. Read `AGENTS.md` and repository-specific instructions.
2. Inventory book models, schema, repository, pipeline, poller, assembler, integrity validator, document persister, APIs, renderers, and all consumers.
3. Inventory all tests/fixtures touching book creation and hydration.
4. Record current schema, indexes, cascade behavior, and serialization.
5. Trace all consumers of book/chapter/lesson/page/item IDs.
6. Capture current test baseline and known failures.
7. Identify branch/revision and preserve working-tree/commit discipline.

Acceptance:
- [ ] Every production path and consumer is listed.
- [ ] Every book entity and content-item type is inventoried.
- [ ] Existing API/renderer contracts and identifier dependencies are documented.
- [ ] Tests and fixtures are mapped to behaviors.
- [ ] Baseline commands/results are reproducible.
- [ ] No source changes are made.

### Phase 1 — Domain contracts and structural invariants

**Purpose:** Approve target domain shape before changing implementation.

Tasks:
- [x] Define source-document, canonical-book, and learning/study-plan boundaries.
- [x] Choose the explicit structural-node hierarchy model.
- [x] Define source page, source node, content block, source location, asset reference, and content lineage contracts.
- [x] Define source-node disposition and complete partition rules.
- [x] Define structural candidate/evidence/confidence/status contract.
- [x] Define learning-unit mapping contract and mapping statuses.
- [x] Define readiness/lifecycle dimensions and revision manifest.
- [x] Define stable structural identity and reassembly behavior.
- [x] Define unknown content-item behavior.

Acceptance:
- [x] Domain model can represent parts, chapters, sections, subsections, topics, appendices, and review sections.
- [x] Physical pages are independent of semantic hierarchy.
- [x] Study-plan lessons do not define book identity.
- [x] Every source node has one primary disposition.
- [x] Ambiguity is represented, not hidden.
- [x] Content types and asset references are explicit.
- [x] Lifecycle/provenance/revision contracts are approved.
- [x] Consumer impact and migration strategy are documented.
- [x] Owner approval is obtained before implementation.

**Phase 1 evidence:** The selected contract and owner scope are recorded in architecture §13.1–13.8; schema, migration, consumer, and retention effects are in §13.3 and §13.7–13.11. Domain/disposition/mapping/candidate/content tests are listed under B1-P1-01–06 and B1-P5-01. Implementation acceptance and append-only evidence are cross-referenced in architecture §13.8 and RPR-00–10/RPT-01–09 below. The owner authorization precedes the implementation in §13.1 and the controlling decision/review record. The overall B1–B6 gates remain unclaimed separately.

### Phase 2 — Structural analysis and semantic assembly

**Purpose:** Replace page-first heuristics as the authoritative structure source.

This phase qualifies the optional semantic **Book projection** only. It does not classify every `CanonicalDocument` as a book or authorize a generic resource type, resource aggregate, or non-Book readiness model. A resource without a defensible book-like hierarchy must remain source-faithful and usable outside Book-specific structure; absence of a TOC alone is not a reason to block processing or to synthesize chapters.

Tasks:
1. Produce structural candidates from TOC, headings, numbering, typography/layout, and context.
2. Support multiple candidate headings per page.
3. Preserve candidate evidence and conflicts.
4. Resolve hierarchy deterministically.
5. Keep page-based fallback explicitly inferred/degraded.
6. Build complete source-node disposition before final assembly.
7. Support valid one-node unit boundaries.
8. Reconcile residual content with neighboring structure.
9. Prevent ambiguous mappings from being promoted by order-only fallback.

Acceptance:
- [ ] Heading classification is contextual and evidence-based.
- [ ] Multiple headings on one page are preserved.
- [ ] Page grouping is not silently represented as authorial structure.
- [ ] Source coverage validator detects missing, duplicate, orphaned, and overlapping assignments.
- [ ] One-node valid units are accepted when ownership is unambiguous.
- [ ] Ambiguous unit mappings remain unresolved.
- [ ] Assembly is deterministic on fixed inputs/configuration.
- [ ] Adversarial fixtures cover missing TOC, false headings, multiple headings/page, cross-page sections, short lessons, and partial unit coverage.

#### Phase 2 live completion inventory

The following inventory decomposes the owner-approved Phase 2 scope and the additional acceptance details supplied on 2026-12-02. `ORIGINAL_REQUIREMENT` items come from this plan and the user's Phase 2 direction; `DERIVED_REQUIREMENT` items are needed to prove those conditions.

| ID | Requirement source | Atomic acceptance condition | Status | Evidence / next action |
|---|---|---|---|---|
| P2-01 | ORIGINAL_REQUIREMENT | Structural analysis emits evidence-backed candidates before final hierarchy materialization, with applicable identity, level, source/page anchors, heading, numbering, layout, TOC, context, confidence, conflicts, and decision fields. | VERIFIED | Candidate discovery/resolution and source-disposition preflight execute before `_StructureDraft` construction; candidate evidence/status fields and page anchors are exercised in `tests/unit/test_book_structure_phase2.py`; the final focused population passes 70 tests with one explicit blocked-case xfail. |
| P2-02 | ORIGINAL_REQUIREMENT | Candidate contract supports `ACCEPTED`, `REJECTED`, `INFERRED`, and `UNRESOLVED`; classification uses combined evidence and keyword matching alone cannot make structure authoritative. | VERIFIED | `test_keyword_only_heading_is_inferred_and_never_materializes_chapter`, the exact-TOC/numbering and conflict tests, and `test_empty_heading_is_rejected_without_discarding_its_source_content` exercise all four statuses; focused population passes. |
| P2-03 | ORIGINAL_REQUIREMENT | Multiple headings on a page, cross-page sections, and a page that ends one section and begins another preserve source order and ownership. | VERIFIED | `tests/unit/test_book_assembler_boundaries.py::test_multiple_headings_on_one_page_and_cross_page_content_build_nested_hierarchy` now supplies an exact source-node TOC anchor plus explicit hierarchical numbering; the multi-page hierarchy/source-order assertions pass. |
| P2-04 | ORIGINAL_REQUIREMENT | Missing/unreliable heading levels and numbered/unnumbered headings are represented deterministically without inferring unsupported hierarchy. | VERIFIED | `test_missing_level_repeated_margin_text_and_typed_furniture_stay_non_authoritative`, the numbered multi-heading fixture, and relative-layout corroboration exercise missing, numbered, and unnumbered evidence; no weak heading-only candidate materializes. |
| P2-05 | ORIGINAL_REQUIREMENT | Hierarchy supports parts/nested sections, introductory material, appendices, glossary, index, references, and exercises without forcing physical-page semantics; PART semantic identity does not require numeric heading depth. | VERIFIED | Exact TOC PART headings materialize without a numeric level; a PART requires CHAPTER children, direct BOOK chapters remain valid, direct chapters close stale PART scope, and mixed direct siblings require matching shared-context TOC evidence. Focused P2-05 selection passed 9 tests; full evidence is validation §9.10. |
| P2-06 | ORIGINAL_REQUIREMENT | TOC disagreement and inconsistent typography are retained as conflicting evidence and cannot silently override stronger or contradictory source evidence. | VERIFIED | `test_toc_disagreement_and_same_level_typography_conflict_remain_unresolved` asserts retained TOC/layout conflicts and unresolved decisions; the focused population passes. |
| P2-07 | ORIGINAL_REQUIREMENT | Publisher headers, footers, and page furniture cannot become authoritative semantic headings without evidence; disposition remains explicit. | VERIFIED | `test_missing_level_repeated_margin_text_and_typed_furniture_stay_non_authoritative` verifies repeated edge text remains unresolved and typed headers/footers receive explicit `NON_CONTENT` dispositions. |
| P2-08 | ORIGINAL_REQUIREMENT | Page grouping is never treated as proof of semantic ownership; any display fallback is explicitly inferred/degraded and cannot establish learning readiness. | VERIFIED | `test_page_buckets_are_inferred_presentation_only_and_readiness_stays_blocked` verifies only `UNSTRUCTURED_CONTENT` page presentation, inferred evidence, unresolved ownerless dispositions, and blocked/degraded readiness. |
| P2-09 | ORIGINAL_REQUIREMENT | A complete source-node disposition inventory is classified and validated before final tree/content assembly. | VERIFIED | `_preflight_source_inventory()` validates the full canonical source set before `_StructureDraft` creation; `test_source_inventory_preflight_rejects_duplicate_missing_foreign_and_unexplained_exclusion` verifies cardinality and exclusion failures, with post-assembly model checks retained. |
| P2-10 | DERIVED_REQUIREMENT | Coverage validation detects missing, duplicate, overlapping, orphaned, invalid, unexplained-exclusion, and unresolved source assignments. | VERIFIED | `tests/unit/test_book_domain_models.py` now has direct missing/duplicate/foreign/invalid-owner/shared-owner/exclusion/alias/unresolved mutation coverage; the file passes 23 tests. P2-09 separately tracks validating the inventory before hierarchy materialization. |
| P2-11 | ORIGINAL_REQUIREMENT | A one-node LearningUnit is accepted when source ownership is unambiguous. | VERIFIED | `tests/unit/test_book_assembler_boundaries.py::test_one_node_mapping_is_source_evidenced_and_revision_is_not_learning_ready` passes. |
| P2-12 | ORIGINAL_REQUIREMENT | A distinct post-candidate reconciliation pass accounts for every source element, detects missing/duplicate/overlap/orphan/invalid/excluded/unresolved assignments, preserves legitimate standalone/non-content material, and never promotes ambiguous mappings to satisfy cardinality. | VERIFIED | Occurrence-first inventory and post-candidate reconciliation validate source disposition, lineage, structure, and per-LearningUnit coverage; aliases, shared references, and residuals remain explicit. Focused P2-12 selection passed 28 tests; full evidence is validation §9.10. |
| P2-13 | ORIGINAL_REQUIREMENT | LearningUnit mapping records identity, structure/content reference, method, evidence, confidence, status, alternatives, and findings; order-only mapping is never authoritative. | VERIFIED | Domain and readiness validators enforce explicit targets/status/evidence and reject order-only eligibility; assembler ambiguity/order-only regression passes. |
| P2-14 | DERIVED_REQUIREMENT | Hierarchy and revision identity are deterministic for fixed source and configuration. | VERIFIED | `tests/unit/test_book_assembler_boundaries.py::test_fingerprint_and_logical_keys_are_deterministic_for_same_bound_input` verifies stable fingerprints, logical keys, and IDs. |
| P2-15 | ORIGINAL_REQUIREMENT | Deterministic fixtures cover missing TOC, false headings, multiple headings/page, cross-page sections, short lessons, and partial unit coverage. | VERIFIED | `tests/unit/test_book_structure_phase2.py` provides deterministic synthetic source IDs and explicit oracles for missing-TOC/false-heading, multi-heading/cross-page, one-node/short, and partial-unit cases; the final focused population has 70 passes and the explicit P2-05 xfail. |
| P2-16 | ORIGINAL_REQUIREMENT | Unsupported content is preserved as an explicit typed payload and disposition, never silently dropped during structural assembly. | VERIFIED | The corrected owner-anchored `test_lined_field_group_is_explicitly_preserved_as_unknown_content`, `test_every_canonical_node_gets_one_explicit_disposition_and_payload_lineage`, and unknown-payload round-trip tests verify typed payload and disposition conservation. |
| P2-17 | ORIGINAL_REQUIREMENT | Design documentation distinguishes learning-resource identity, source-document structure, optional Book structure, learning-unit/StudyPlan structure, and readiness; it records current model boundaries without inventing a classifier or schema. | VERIFIED | Architecture §14.1 maps these concepts to inspected models and explicitly records that a generic resource identity/type is not currently modeled. |
| P2-18 | ORIGINAL_REQUIREMENT | Design documentation treats TOC as optional evidence and specifies no-TOC, incomplete-TOC, disagreement, unnumbered/inconsistently formatted headings, and independent/flat material behavior without requiring book structure for resource utility. | VERIFIED | Architecture §14.2 documents each case and says uncertain content stays preserved; this is a design-contract verification, not new production behavior. |
| P2-19 | ORIGINAL_REQUIREMENT | Design documentation separates semantic PART type from numeric heading depth and records parent/child, ordering, no-parts/non-book behavior, the original strict-xfail defect, and unresolved PART choices. | VERIFIED | Architecture §14.3 records the intended contract and original failure; direct-chapter/no-PART behavior and focused regressions now pass under the separately authorized P2-05 correction. |
| P2-20 | ORIGINAL_REQUIREMENT | Design documentation specifies a separate post-candidate residual reconciliation pass, explicit source dispositions, conservation/cardinality findings, standalone content, and non-authoritative unresolved mappings. | VERIFIED | Architecture §14.4 defines the pass; the separately authorized P2-12 implementation now verifies it with focused source-conservation and LearningUnit coverage tests. |
| P2-21 | ORIGINAL_REQUIREMENT | Design/review records classify current impacts to resource classification, assembly, mapping, persistence, and readiness, and preserve owner decisions required before any model/schema implementation. | VERIFIED | Architecture §14.1 and §14.5 and review §13 document existing model/pipeline/persistence facts and unresolved resource identity, routing, and general-readiness decisions. |
| P2-22 | ORIGINAL_REQUIREMENT | Required diversity/optional-TOC/PART/residual tests and the authorization boundary applicable at the time are explicit; no later-phase gate is implied. | VERIFIED | Architecture §14.6 and review §13 enumerate future qualification. Phase 3 was subsequently authorized explicitly on 2026-12-02; Phase 4–7 remain outside that authorization. |

**Phase 2 checkpoint:** All 16 production/behavior criteria P2-01–P2-16 are VERIFIED, including the formerly blocked P2-05 and P2-12 findings closed by the separately authorized R396 remediation. All six architecture-documentation criteria P2-17–P2-22 are VERIFIED as documentation deliverables. Phase 2 is complete for its scoped implementation and evidence; this does not claim overall B1–B6 qualification. Current focused evidence for R396/P2-05/P2-12 is in validation §9.10, and the broader configured default suite remains subject to its known unrelated render-pin failure.

#### Previous P2-05 production remediation proposal — SUPERSEDED; implementation VERIFIED

**Root cause:** `BookAssembler._analyze_heading()` can accept an exact-TOC PART candidate without a reliable numeric heading level, but `_plan_heading_candidates()` later asserts that every accepted candidate has `reliable_level`. `_TYPE_DEPTH[PART] == 0` conflates semantic PART type with numeric heading depth. `BookStructureNode` permits generic children and `BookRevision.validate_revision_contract()` does not enforce a PART parent/child matrix.

**Proposed sequence after authorization:**

1. Confirm D5: initial non-nested PART, direct child of BOOK, semantic children CHAPTER; direct Book CHAPTER remains valid, and mixed direct Chapter/PART siblings require evidence. Confirm direct Part content is allowed only as typed, source-backed content references. No arbitrary numeric heading level is assigned. The current strict-xfail fixture has no Chapter or direct content; if the owner confirms the recommended minimum child cardinality, preserve its exact-TOC/no-level oracle by adding a source-supported Chapter to the positive fixture and add a separate childless-PART unresolved test.
2. Refactor candidate parent planning so `BookStructureType.PART` and numeric heading/layout depth are separate inputs. An exact source-node TOC anchor can accept PART with a null/unreliable heading level; parent assignment follows the semantic parent policy, not `_TYPE_DEPTH[PART]`.
3. Add domain validation for allowed parents/children and sibling ordering in `BookRevision.validate_revision_contract()` or a focused helper. Preserve unresolved status for conflicting/unsupported nesting rather than flattening.
4. Keep PART source anchors and any direct content lineage explicit; preserve Book stable-key/determinism behavior. Do not introduce a schema column unless tests prove an existing field cannot encode the approved contract.
5. Keep the existing strict xfail unchanged until production correction is authorized. After authorization, the positive exact-TOC/no-level case (with the approved minimum child evidence), empty/childless candidate behavior, parent/child mutation cases, and focused regressions must pass before removing the xfail. Do not weaken its semantic assertion or silently treat an empty PART as a valid content-bearing group.

**Proposed files/symbols:** `src/learning_platform/stages/book_assembler/assembler.py` (`_TYPE_DEPTH`, `_HeadingAnalysis`, `_plan_heading_candidates`, `_analyze_heading`, semantic parent resolution); `src/learning_platform/models/book.py` (`BookStructureNode`/`BookRevision.validate_revision_contract`); `tests/unit/test_book_structure_phase2.py`, `tests/unit/test_book_domain_models.py`, and existing `tests/unit/test_book_assembler_boundaries.py`.

**Acceptance:** exact-TOC PART without numeric level and with the owner-approved minimum child evidence materializes as PART; Parts are direct BOOK children and Chapters are their semantic children; direct BOOK Chapter and no-PART books remain valid; mixed direct Chapter/PART siblings require evidence; sibling order is deterministic; direct content (if approved) is typed and source-backed; childless PART stays unresolved/degraded; nested PART is rejected/unresolved initially; conflicting TOC/heading parentage remains unresolved; non-Book routing never creates PART; strict xfail becomes a passing assertion only after implementation and the separate childless case passes.

**Risks/impact:** Parent/child validation is currently application-level; the normalized table has a generic same-revision parent FK, not a parent-type constraint. No ORM/schema migration is expected for the proposed rule, but any request for DB-level type constraints requires separate schema/governance approval. D1–D4 resource decisions are not prerequisites.

#### Previous P2-12 production remediation proposal — SUPERSEDED; implementation VERIFIED

**Root cause:** `BookAssembler.assemble()` calls `_preflight_source_inventory()` before tree materialization, but that one-pass scan combines active-owner assignment and page residual grouping. `_validate_source_disposition_inventory()` checks IDs/cardinality/exclusion reason only. `BookRevision.validate_revision_contract()` checks one disposition per manifest ID and valid references/shared-reference evidence, but it does not prove that every included/unsupported source node has the expected number of content blocks/references or that every block/owner has exactly one reconciliation outcome. `validate_book_revision_readiness()` detects some unresolved/unrepresented cases but is a readiness evaluator, not a separate reconciliation stage. `_ordered_nodes()`/`_collect()` deduplicate on UUID before preflight, so distinct node objects reusing an ID must be detected before that deduplication while normal repeated references to the same object are handled correctly.

**Proposed sequence after authorization:**

1. Keep the existing preflight inventory, but validate source-node identity occurrences before `_ordered_nodes()` silently deduplicates them. Distinguish the same object appearing in flat and nested document views from separate source objects with a duplicate UUID; invalid duplicate source identity fails closed with a diagnostic.
2. Keep candidate discovery/resolution and hierarchy materialization unchanged for this work package. After content blocks, structural references, dispositions, and proposed mappings exist, invoke a distinct reconciliation function before constructing/persisting the final `BookRevision`.
3. Reconcile source universe, disposition plan, content-block source lineage, structural owners/references, alias/shared-content evidence, and LearningUnit mappings as separate relations. Do not treat unit-mapping cardinality as source-content cardinality.
4. Enforce one primary disposition per source node. `INCLUDED` must have a valid Book-root/structural owner and preserved content lineage; `NON_CONTENT` and explained exclusions have no content requirement; `UNSUPPORTED_PRESERVED` retains an explicit typed unknown payload; `DUPLICATE_OR_ALIAS` targets an included canonical node; unresolved content remains inspectable with no authoritative owner/mapping. Legitimate standalone content may be explicitly owned at BOOK root or a justified `UNSTRUCTURED_CONTENT` node without being forced into a Chapter/Section/Lesson.
5. Detect and report missing, duplicate, overlapping, orphaned, foreign/invalid, unexplained-exclusion, unsupported, standalone, and unresolved assignments. Multiple owners require shared-content evidence. Preserve residuals when ownership is unresolved; never use page, adjacency, order-only, or mapping cardinality to fabricate semantic ownership.
6. Store reconciliation findings/status in the existing `BookValidationReport`/diagnostic and source-disposition structures where sufficient. Do not add a competing coverage model/table unless an approved acceptance fact cannot be represented in existing persistence.

**Proposed files/symbols:** `src/learning_platform/stages/book_assembler/assembler.py` (`assemble`, `_ordered_nodes`, `_collect`, `_preflight_source_inventory`, new post-candidate reconciliation function); `src/learning_platform/models/book.py` (`BookSourceDisposition`, `BookRevision.validate_revision_contract`, `BookValidationReport`); `src/learning_platform/services/book_revision_readiness.py` only for consuming persisted reconciliation findings, not as the reconciliation implementation; tests in `tests/unit/test_book_structure_phase2.py`, `tests/unit/test_book_domain_models.py`, and `tests/unit/test_book_revision_readiness.py`.

**Acceptance:** every raw canonical source occurrence is either a unique validated source identity or an explicit duplicate-identity failure; all manifest IDs have exactly one disposition; included/unsupported content lineage and owner/reference cardinality are conserved; shared owners have evidence; exclusions have reasons; aliases point to included canonical nodes; residual standalone content is preserved without Chapter/Section/Lesson ownership; unresolved assignments remain unresolved and readiness cannot accept them; failed reconciliation prevents final persistence/publication but does not erase source evidence; fixed inputs produce deterministic findings.

**Risks/impact:** This is the boundary between Book source fidelity and Book structural validity. Existing `BookValidationReport`, `BookSourceDisposition`, content lineage, and normalized owner/reference tables appear sufficient for an initial application-level implementation; schema change is not presumed. D1–D4 resource identity/classification/routing/readiness decisions are not prerequisites for this single-document Book-specific pass.

**Historical status:** This authorization text predates the owner's subsequent P2-05/P2-12 authorizations and R396 implementation. It is retained as decision history only; both production items are now VERIFIED in the Phase 2 inventory above and validation §9.10. No ORM/schema migration was part of the R396 fixes.

### Phase 3 — Typed content preservation and asset references

**Purpose:** Preserve the educational meaning of canonical content.

Tasks:
1. Inventory every canonical node/content type and its current book conversion.
2. Define lossless typed mapping or explicit unsupported/degraded outcome.
3. Keep Exercise distinct from Question and ordinary Text.
4. Preserve Definition, Note, Callout, Reference, Worked Example, and other semantic types.
5. Preserve table row/cell relationships, supported spans, and styles.
6. Preserve equation representation and provenance.
7. Preserve list nesting and continuation structurally.
8. Replace embedded base64 image payloads with stable asset references where approved.
9. Define missing-asset behavior and hydration behavior.
10. Make unknown item types fail explicitly or round-trip as an unknown typed item.

Acceptance:
- [x] Every canonical type has an explicit mapping decision.
- [x] No semantic type is silently downgraded to generic text.
- [x] No unknown type is silently dropped during hydration.
- [x] Tables, equations, code, lists, and forms retain required semantics.
- [x] Image bytes are not duplicated in book JSON by default.
- [x] Missing images are visible as degraded/incomplete.
- [x] Round-trip serialization/hydration preserves all supported content.

#### Phase 3 live completion inventory — authorized 2026-12-02

The original scope is the user's Phase 3 authorization and prompt §7; criteria below separate already-present behavior from remaining implementation and qualification. Do not expand into Phase 4 navigation, Phase 5 schema changes, or generalized API/storage infrastructure.

| ID | Requirement source | Atomic acceptance condition | Status | Evidence / next action |
|---|---|---|---|---|
| P3-01 | ORIGINAL_REQUIREMENT | Inventory every canonical content discriminator and document whether it is typed, explicit non-content, or unsupported-preserved. | VERIFIED | Mapping matrix below covers the complete canonical union, the new unknown-source preservation fallback, and explicit unsupported/content/non-content outcomes. |
| P3-02 | ORIGINAL_REQUIREMENT | Paragraph, heading, definition, note, callout, reference, exercise, question, worked example, figure, table, equation, code, list, and form semantics have explicit Book representations or explicit unsupported outcomes. | VERIFIED | `test_semantic_payloads_keep_types_topology_math_forms_nested_lists_and_asset_references` and `test_all_supported_content_and_asset_relationships_round_trip` cover the required type set. |
| P3-03 | DERIVED_REQUIREMENT | Exercise and Question remain distinct; WorkedExample is source-typed and is never inferred from generic callout/example text. | VERIFIED | Added canonical `WorkedExample` and explicit Book mapping; tests assert separate discriminators and preserve generic Callout as Callout. |
| P3-04 | DERIVED_REQUIREMENT | Tables retain row/cell order, supported spans/styles and captions; equations retain LaTeX/MathML/labels and source provenance; code retains language/filename/line/source metadata. | VERIFIED | Representative table spans/styles, equation LaTeX/MathML, code metadata, canonical node metadata, and source locations compare equal after repository reload. |
| P3-05 | DERIVED_REQUIREMENT | Nested list and form child content is linked by ordered, source-anchored content references and survives persistence/hydration; available continuation relationships remain preserved. | VERIFIED | `BookContentRelationship` records canonical parent→child, continuation, and order evidence; domain cycle checks and full BookRepository round-trip pass. |
| P3-06 | DERIVED_REQUIREMENT | Figure caption text, alt text, and explicit source-node caption and figure-reference relationships survive round-trip and are validated without guessing targets. | VERIFIED | Figure captions and explicit Reference/Link targets to Figures become typed content relationships; missing caption targets remain unresolved with an ERROR finding; caption/alt fields round-trip. |
| P3-07 | ORIGINAL_REQUIREMENT | Unknown persisted discriminators hydrate as explicit UnknownBookContent with original type/payload, source lineage, and a validation finding; they are never silently dropped. | VERIFIED | Canonical hydration converts future discriminators to `UnknownDocumentContent`; Book assembly and repository hydration retain exact original type/payload/lineage and `UNKNOWN_CONTENT_UNSUPPORTED` findings. |
| P3-08 | ORIGINAL_REQUIREMENT | Book stores stable content-addressed asset identity/reference and source occurrence lineage, never image bytes or arbitrary external URI as a storage locator. | VERIFIED | `asset_id` is `sha256:<digest>`; source-node occurrence and exact immutable snapshot IDs are separate; Book payloads store no bytes or source URI/storage path. |
| P3-09 | ORIGINAL_REQUIREMENT | Missing, corrupt, unverified, and failed hydration outcomes are explicit; required missing/corrupt assets block publication and unverified assets cannot authorize readiness. | VERIFIED | Valid image bytes are decoder-verified; missing/corrupt/unverified/hydration-failed outcomes have explicit status and readiness tests; storage hydration errors abort assembly. |
| P3-10 | ORIGINAL_REQUIREMENT | Shared resources and repeated occurrences retain one stable asset identity where bytes match while preserving each source occurrence, caption, and alt text. | VERIFIED | Repeated occurrences with matching bytes share the content digest while retaining distinct source-node IDs and per-occurrence alt/caption data. |
| P3-11 | DERIVED_REQUIREMENT | Asset byte access remains behind document-owner authorization and exact snapshot-scoped storage lookup; unknown/missing references fail closed. | VERIFIED | `resolve_book_asset` checks document+snapshot+node+digest; existing image route authorizes before lookup; tests cover historical snapshot selection, digest mismatch, and denial-before-storage. No public Book asset endpoint was added. |
| P3-12 | ORIGINAL_REQUIREMENT | Representative supported and unsupported content plus asset references round-trip through BookRepository serialization/hydration with exact payload and lineage equality. | VERIFIED | `test_all_supported_content_and_asset_relationships_round_trip` compares typed payloads, relationships, source lineage/locations, transformation lineage, metadata, unknown items, and asset references. |

#### Phase 3 source-content mapping matrix

| Canonical discriminator | Book outcome | Decision/evidence |
|---|---|---|
| `paragraph`, `text_item`, `heading`, `definition`, `note`, `callout`, `reference`, `exercise`, `question`, `table`, `equation`, `code_block`, `list`, `form_area`, `link` | Typed source payload in a `BookContentBlock` | Preserved directly; exercise/question stay distinct; references/links targeting Figure nodes retain explicit figure-reference edges; table topology, equation representations, code metadata, list continuation, and form/list children retain explicit fields/relationships. |
| `worked_example` | `WorkedExampleContent` | Added an explicit canonical `WorkedExample`; no classification from Callout text or keyword heuristics. |
| `figure` | `BookFigureContent` plus `BookAssetReference` | Inline bytes/URI are excluded; digest, source occurrence, exact source snapshot, MIME/dimensions, alt/caption, and caption relation are retained. |
| `metadata_block`, `lined_field_group` | `UnknownBookContent` with `UNSUPPORTED_PRESERVED` when structurally owned, otherwise unresolved ownership plus typed unknown payload | Explicit unsupported outcome with original type/payload and validation/readiness finding; no silent drop. |
| `page_break`, `page_header`, `page_footer` | `NON_CONTENT` disposition | Not rendered as teaching content; source inventory still accounts for each occurrence. |
| `table_of_contents` | `NON_CONTENT` disposition plus structural evidence | TOC entries remain available to candidate analysis; the source TOC itself is not duplicated as content. |
| Any future unknown discriminator | `UnknownDocumentContent` → `UnknownBookContent` | Before-validation hydration preserves the complete original payload; source lineage and `UNKNOWN_CONTENT_UNSUPPORTED` finding remain explicit. |

**Phase 3 verification:** `tests/unit/test_book*.py` — **145 passed, 1 warning**; canonical snapshot/image tests — **40 passed, 6 warnings**; pagewise/document attach tests — **163 passed, 1 skipped, 6 warnings**. Changed-file Ruff and `git diff --check` pass. The configured default suite result and the known `a2_p06` render-pin failure are recorded in the current execution checkpoint; optional PDF integration is skipped because `reportlab` is unavailable. No dependency, schema, migration, public endpoint, or database change was made.

The original Phase 3 gate had 12/12 criteria VERIFIED. Adversarial review `docs/chatgpt/reviews/bc15282_review.md` reopens the phase as **IN_PROGRESS** until every review criterion below is VERIFIED. No schema migration, public endpoint, broad extraction heuristic, or Phase 4–7 implementation is authorized by this follow-up.

#### BC15282 review remediation inventory — authorized 2026-12-02

| ID | Requirement source | Atomic acceptance condition | Status | Evidence / next action |
|---|---|---|---|---|
| BC15282-01 | REVIEW_RECOMMENDATION / DERIVED_REQUIREMENT | Normalize nested `children` and flat `parent_id` declarations once before content relationship construction; reconcile hybrid declarations; preserve explicit child order and use source-occurrence order for parent-id-only children; reject conflicting parents, duplicate edges, self-parenting, and cycles without mutating the caller document. | VERIFIED | Nested, flat, hybrid, source-order, conflict, duplicate, self, and cycle regressions pass; normalized flat and nested edges survive repository round-trip. Validation §9.12. |
| BC15282-02 | REVIEW_RECOMMENDATION / DERIVED_REQUIREMENT | Explicit dangling Reference/Link `target_id` values produce a deterministic unresolved ERROR finding and validation-report INVALID state; existing non-Figure targets do not produce a false Figure-reference edge; null targets remain unlinked; payload target IDs and diagnostics survive hydration and readiness blocks. | VERIFIED | Assembly and hydration preserve target IDs and diagnostics; invalid validation report and non-ready readiness are asserted; resolved Figure and non-Figure/null behavior remains covered. Validation §9.12. |
| BC15282-03 | REVIEW_RECOMMENDATION / DERIVED_REQUIREMENT | `BookRevision` validates relationship source and target payload semantics for every resolved/unresolved edge: ListBlock continuation, Reference/Link-to-Figure, Figure-to-allowed caption content, and nested edges consistent with canonical parent/child evidence. | VERIFIED | Direct domain-model positive/negative endpoint tests cover resolved/unresolved relationship variants and contradictory canonical parent evidence. Validation §9.12. |
| BC15282-04 | REVIEW_RECOMMENDATION / DERIVED_REQUIREMENT | One shared recursive, case-insensitive sanitizer removes asset locator and image-byte keys from typed Figure metadata, canonical node metadata, and unknown payloads while retaining original discriminator and all non-locator content. | VERIFIED | Shared sanitizer regressions cover nested mappings, mixed-case keys, arrays, typed Figure/canonical metadata, and unknown payload retention. Validation §9.12. |
| BC15282-05 | REVIEW_RECOMMENDATION / DERIVED_REQUIREMENT | BookAssetReference cannot accept or serialize caller-supplied storage locators; legacy `storage_key` payloads fail closed and cannot authorize asset resolution. | VERIFIED | `storage_key` is absent from the model and legacy direct/hydrated payloads are rejected; resolver remains snapshot/node/digest scoped. No migration or legacy fallback was added. Validation §9.12. |

**BC15282 closure:** All five review criteria are VERIFIED. The scoped regression population passes 352 tests with one existing skip; changed-file Ruff passes. The configured default suite is not green because of the one pre-existing `a2_p06` render-pin mismatch; see validation §9.12. This does not reopen any BC15282 criterion or qualify overall B1–B6.

### Phase 4 — Book structure, learning mappings, and navigation

**Purpose:** Establish book semantics independent of learning plan.

Tasks:
1. Implement approved structural hierarchy.
2. Add explicit many-to-many mapping from book structure/content to learning units.
3. Keep study-plan lesson mapping separate.
4. Generate TOC/navigation from final hierarchy.
5. Add stable anchors and source/page references.
6. Define objective/concept/prerequisite relationships.
7. Add chapter/section numbering and cross-reference strategy.

Acceptance:
- [x] Book hierarchy is independent of study-plan ordering at the assembler input boundary (P4-01; broader StudyPlan API behavior remains out of scope).
- [x] A learning session can map to multiple book sections and vice versa.
- [x] TOC matches the persisted hierarchy.
- [x] Navigation anchors are stable according to revision identity policy.
- [x] Source locations are navigable at persisted precision.
- [x] Concept/objective mappings are traceable.

#### Phase 4 live completion inventory — authorized 2026-12-02

| ID | Requirement source | Atomic acceptance condition | Status | Evidence / next action |
|---|---|---|---|---|
| P4-01 | ORIGINAL_REQUIREMENT | Reordering the supplied LearningUnit/session sequence cannot change the Book's source-evidenced hierarchy or stable structure keys. | VERIFIED | Added `test_book_hierarchy_is_independent_of_learning_unit_order`; exact test passes. This verifies hierarchy independence at assembly input, not a broader StudyPlan API contract. |
| P4-02 | ORIGINAL_REQUIREMENT | One LearningUnit can map to multiple Book structure/content targets and one target can map to multiple LearningUnits; Book mappings remain independent of StudyPlan lesson ordering and survive assembly/persistence. | VERIFIED | Many-to-many assembler→repository→hydration regression; mapping edges/fingerprint invariant under reversed StudyPlan-derived input order. Validation §9.16. |
| P4-03 | ORIGINAL_REQUIREMENT | A deterministic navigation/TOC projection derives only from the persisted resolved hierarchy and its ordering; unresolved candidates do not appear as authoritative entries. | VERIFIED | Pure typed projection over the hydrated exact revision; persisted hierarchy, placements, deterministic output, and unresolved-candidate diagnostics are covered. Validation §9.16. |
| P4-04 | ORIGINAL_REQUIREMENT | Navigation anchors follow the documented source-anchor/stable-key revision policy; when correspondence cannot be established, the result is explicitly unresolved rather than title/order matched. | VERIFIED | Stable keys survive changed title/number with exact source correspondence; missing, ambiguous, and foreign-revision anchors fail closed. Validation §9.16. |
| P4-05 | ORIGINAL_REQUIREMENT | Every navigable structure/content target resolves to exact source-node and page locations in the pinned BookRevision. | VERIFIED | Projection preserves exact revision/source anchors, structure page metadata, and content `BookSourceLocation`s, including multi-page round-trip; no absent coordinate precision is fabricated. Validation §9.16. |
| P4-06 | ORIGINAL_REQUIREMENT | Objective, concept, and prerequisite relationships are traceable through explicit typed endpoints/evidence without conflating Book structure, LearningUnit, StudyPlan, or generalized LMS concepts. | VERIFIED | A6975BE-01–03, LP015 SQLite/PostgreSQL qualification, typed-evidence tests, and exact run/snapshot checks pass under validation §§9.14 and 9.17. |
| P4-07 | DERIVED_REQUIREMENT | Chapter/section display numbering and structural cross-references preserve source evidence, resolve only to exact revision anchors, and retain deterministic unresolved outcomes for missing/ambiguous targets. | VERIFIED | A6975BE-04 candidate/source/structure attribution negatives, defensive projection diagnostics, conflicting-number ambiguity, and stable-anchor positives pass in the scoped suite; validation §9.17. |

##### Remaining Phase 4 atomic implementation and qualification inventory — authorized 2026-12-02

| ID | Requirement source | Atomic acceptance condition | Status | Evidence / next action |
|---|---|---|---|---|
| P4-02.1 | DERIVED_REQUIREMENT | Preserve many-to-many cardinality: a LearningUnit may map to multiple targets and a target may map to multiple LearningUnits. | VERIFIED | Domain test `test_learning_mappings_are_many_to_many_and_order_only_is_not_eligible` and repository fixture prove shared-target/multi-target edges; validation §9.16. |
| P4-02.2 | DERIVED_REQUIREMENT | Book mappings are invariant to StudyPlan lesson ordering; StudyPlan membership/order remains a separate contract. | VERIFIED | Repository regression derives assembler inputs from two oppositely ordered `StudyPlan`s and asserts mapping edges/fingerprint equality; validation §9.16. |
| P4-02.3 | DERIVED_REQUIREMENT | Source-evidenced many-to-many mappings survive assembly, repository persistence, and hydration without losing target/evidence identity. | VERIFIED | `test_many_to_many_assembler_mappings_are_order_independent_and_round_trip` persists/hydrates three edges and verifies stable identities/projection; validation §9.16. |
| P4-03.1 | DERIVED_REQUIREMENT | A read-only deterministic TOC/navigation projection uses one hydrated exact BookRevision and only its persisted resolved hierarchy/order. | VERIFIED | Pure typed `project_book_navigation()` is deterministic and the repository round-trip compares pre/post-hydration projections; validation §9.16. |
| P4-03.2 | DERIVED_REQUIREMENT | Every authoritative TOC target exists in that revision; unresolved/rejected hierarchy candidates are excluded from authoritative entries and remain diagnosable. | VERIFIED | Projection contract validates local targets/placements; unresolved candidates are excluded and preserved with findings; validation §9.16. |
| P4-04.1 | DERIVED_REQUIREMENT | Navigation anchors use revision-local stable structure/content keys and remain the same when titles or display numbering change while identity correspondence remains exact. | VERIFIED | Same source identity with changed title/number retains stable key and carries the correct new revision ID; validation §9.16. |
| P4-04.2 | DERIVED_REQUIREMENT | When exact correspondence is unavailable, remapping is explicitly unresolved; no title/order/proximity matching or cross-revision target resolution occurs. | VERIFIED | Cross-revision model targets are rejected; foreign/missing/ambiguous source anchors remain unresolved without matching fallback; validation §9.16. |
| P4-05.1 | DERIVED_REQUIREMENT | Each projected navigable target resolves source anchors and page locations only from the exact pinned BookRevision. | VERIFIED | Projection carries exact revision ID, source IDs, persisted structure pages/content locations; hydration equality and page assertions pass; validation §9.16. |
| P4-05.2 | DERIVED_REQUIREMENT | Multi-page and cross-page navigable content retains correct source/page locations through persistence and projection. | VERIFIED | One content target with page-2/page-3 source locations survives repository save/hydration unchanged; validation §9.16. |
| P4-07.1 | DERIVED_REQUIREMENT | Display numbering is emitted only from accepted numbering evidence plus resolved hierarchy; source and generated numbering are distinguishable; no ordinal is synthesized from order. PART remains semantic, with direct BOOK→CHAPTER supported. | VERIFIED | Accepted source numbers carry evidence; inferred/no-evidence numbers remain absent; PART/direct BOOK→CHAPTER placements pass; validation §9.16. |
| P4-07.2 | DERIVED_REQUIREMENT | Source-authored Reference/Link targets resolve only by exact same-revision source anchors to stable structure/content keys and remain distinct from generated parent/navigation links. | VERIFIED | Projection distinguishes source-authored cross/internal links from generated parent links and resolves only local anchors; validation §9.16. |
| P4-07.3 | DERIVED_REQUIREMENT | Missing, unsupported, ambiguous, and cross-revision references produce deterministic unresolved entries/findings and never resolve by title, display number, or proximity. | VERIFIED | Missing IDs, unsupported reference/link kinds, ambiguous anchors, and foreign-revision anchors have stable unresolved diagnostics; validation §9.16. |

##### P4-06 atomic implementation and qualification inventory — authorized 2026-12-02

| ID | Requirement source | Atomic acceptance condition | Status | Evidence / next action |
|---|---|---|---|---|
| P4-06.1 | EXISTING_DECISION / DERIVED_REQUIREMENT | Implement only the finite approved relationship types and their explicit endpoint matrix; preserve semantic Concept IDs separately from storage IDs. | VERIFIED | Typed relationships and endpoint validation are covered by domain, ORM, migration, and repository tests; validation §9.14. |
| P4-06.2 | EXISTING_DECISION | Persist exact Concept storage-row IDs with their producing ProcessingRun using composite database-enforced FKs; prove run and revision/source-document ownership and stable LearningUnitIdentity references. | VERIFIED | LP014 Concept-row/run qualification remains in §9.14; guarded LP015 PostgreSQL qualification verified revision/document, revision/run, revision/snapshot, and edge/revision-run constraints plus the exact Concept-row/run negative test. Validation §9.17. |
| P4-06.3 | DERIVED_REQUIREMENT | Objective/concept/prerequisite edges have directionally precise meaning; explicit evidence/provenance/confidence/status is retained; inferred/unresolved edges cannot authorize downstream use; prerequisite cycles fail closed. | VERIFIED | A6975BE-02–03 typed-claim, swapped-endpoint, exact mapping-anchor, ConceptRelationship source-anchor, unresolved round-trip, and cycle tests pass; validation §9.17. |
| P4-06.4 | EXISTING_DECISION | Semantic-edge and exact-binding digests use separate deterministic canonical payloads, include all respective fields, verify on hydration, and preserve equivalent-revision reuse without retargeting old Concept rows. | VERIFIED | Digest sensitivity, hydration mismatch rejection, same-semantic/different-binding revision creation, and unchanged old pins pass; validation §9.14. |
| P4-06.5 | ORIGINAL_REQUIREMENT / DERIVED_REQUIREMENT | LP014 is additive and forward-only; adds the typed edge table plus revision digest/version fields; existing revisions receive deterministic empty-edge values with no history backfill. | VERIFIED | SQLite legacy-row migration test confirms deterministic empty digests/version 0 with unchanged fingerprint and no edge backfill; downgrade intentionally refuses. PostgreSQL upgrade passed; validation §9.14. |
| P4-06.6 | DERIVED_REQUIREMENT | Repository save/hydration persists typed edges, exact Concept row/run bindings, diagnostics and digests; verifies endpoint-version digests and both edge digests; idempotent reuse leaves old bindings unchanged. | VERIFIED | Repository round-trip, endpoint-version and digest verification, transaction rollback, and exact-run reuse behavior pass; validation §9.14. |
| P4-06.7 | DERIVED_REQUIREMENT | Book and pagewise assembly paths use only exact-run Concept identities and explicit unit/Concept evidence; absent or ambiguous endpoints remain unresolved rather than guessed. | VERIFIED | Both assembly callers provide run-scoped Concept bindings; assembler and pagewise regressions pass; missing endpoints remain unresolved; validation §9.14. |
| P4-06.8 | ORIGINAL_REQUIREMENT | SQLite migration/domain/repository tests cover legacy empty edges, same/cross-revision endpoints, exact Concept row/run, missing rows, duplicate edges, statuses, cycles, semantic/binding digest mismatch, rollback and round-trip. | VERIFIED | The expanded LP015 scoped population passed 561 tests with 1 skip; it includes legacy LP014 and LP015 SQLite migration/integrity cases; validation §9.17. |
| P4-06.9 | ORIGINAL_REQUIREMENT | PostgreSQL FKs/checks/indexes and LP014 upgrade behavior pass only on dedicated isolated migration/test databases; no production/shared database is accessed. | VERIFIED | Guarded LP014 qualification is in §9.14; LP015 upgrade and server qualification passed on `book_redesign_migration_test`; catalog verification found all 9 provenance constraints, 3 indexes, and zero residual test rows; validation §9.17. |
| P4-06.10 | DERIVED_REQUIREMENT | Plan, architecture, validation, migration evidence and recommendations ledger agree on implementation status and residuals; no unauthorized commit/push occurs. | VERIFIED | A6975BE-01–05 inventories and evidence now agree; the Phase 4 handoff is committed locally under the owner's commit authorization and approved for push. Validation §9.17. |

**Phase 4 closure history:** P4-01–P4-07 and all 23 original atomic criteria were verified in the Phase 4 tree recorded by commit `a6975be`, as captured in validation §9.16. The subsequent adversarial review reopened P4-06/P4-07 and commit-state documentation; A6975BE-01–05 have now been independently implemented, tested, documented, and qualified on the dedicated SQLite/PostgreSQL targets. Phase 4 is COMPLETE within its scoped inventory. Overall B1–B6 qualification remains unclaimed.

##### A6975BE review remediation inventory — authorized by the review task

| ID | Requirement source | Atomic acceptance condition | Status | Evidence / next action |
|---|---|---|---|---|
| A6975BE-01.1 | REVIEW_REQUIREMENT | Persist revision `source_document_id`, exact `processing_run_id`, exact `source_snapshot_id`, and explicit provenance version; historical rows remain visibly unbound without fabricated provenance. | VERIFIED | LP015 adds versioned source document/run/snapshot/digest fields; the SQLite legacy migration test preserves null version-0 identities and LP014 edge provenance without backfill. Validation §9.17. |
| A6975BE-01.2 | REVIEW_REQUIREMENT | LP015 database constraints prove revision/document, revision/run, revision/snapshot, and semantic-edge/revision-run identity; LP001–LP014 remain unchanged. | VERIFIED | SQLite and guarded PostgreSQL LP015 enforcement pass. PostgreSQL catalog verification found all expected composite FKs/checks; LP001–LP014 are unchanged. Dedicated target and test evidence are in validation §9.17. |
| A6975BE-01.3 | REVIEW_REQUIREMENT | Assembler rejects source document/snapshot/run provenance mismatches before creating a revision. | VERIFIED | Assembler rejects source provenance from another document, mismatched source snapshots, and same-document Concept bindings from another run; matching source/run replay remains deterministic. Focused tests pass; validation §9.17. |
| A6975BE-01.4 | REVIEW_REQUIREMENT | Repository repeats source provenance validation on save and hydration; semantic edges use the revision's exact run. | VERIFIED | Repository save rejects foreign source runs/snapshots; hydration rejects tampered snapshot digest; LP015 SQLite constraints reject edge/revision run mismatch. Validation §9.17. |
| A6975BE-01.5 | REVIEW_REQUIREMENT | Revision fingerprint/reuse binds exact source run/snapshot and cannot retain stale Concept edge bindings; legacy revisions remain supported without backfill. | VERIFIED | Fingerprints vary with exact source snapshot/run and semantic binding; changed-run Concept versions create a separate revision, while legacy versions remain unbound. Assembly/repository/SQLite migration regressions pass; validation §9.17. |
| A6975BE-02.1 | REVIEW_REQUIREMENT | Every newly created semantic relationship requires a non-null ProcessingRun regardless of resolution status. | VERIFIED | The domain requires a run for unresolved and resolved relationships; missing-run construction fails while unresolved endpoint nullability remains independent. Validation §9.17. |
| A6975BE-02.2 | REVIEW_REQUIREMENT | Every relationship run equals its revision run in domain validation and database constraints. | VERIFIED | Domain mismatch tests and LP015 SQLite/PostgreSQL composite-FK/check rejection pass; PostgreSQL evidence is in validation §9.17. |
| A6975BE-02.3 | REVIEW_REQUIREMENT | Unresolved endpoints with an exact run persist/hydrate; unresolved relationships without a run fail domain validation. | VERIFIED | Domain rejection plus unresolved Concept-edge repository round-trip with exact run and nullable endpoints pass; validation §9.17. |
| A6975BE-03.1 | REVIEW_REQUIREMENT | Four finite typed evidence claim variants exist for SUPPORTS_OBJECTIVE, COVERS_CONCEPT, LEARNING_UNIT_PREREQUISITE_OF, and CONCEPT_PREREQUISITE_OF; no generalized graph/evidence framework. | VERIFIED | Schema-v2 uses the four finite discriminated claim types; no generalized predicate/evidence framework was added. Assembler/domain/repository tests pass; validation §9.17. |
| A6975BE-03.2 | REVIEW_REQUIREMENT | SUPPORTS_OBJECTIVE binds exact LearningUnit/objective and source anchors to the mapping evidence that selected the target. | VERIFIED | Domain validates exact unit/objective/target claim and exact mapping source anchors; swapped-anchor and swapped-endpoint tests reject; mapping IDs are excluded to avoid fingerprint cycles. Validation §9.17. |
| A6975BE-03.3 | REVIEW_REQUIREMENT | COVERS_CONCEPT binds exact semantic Concept ID/source anchors to target lineage and validates anchors against the exact persisted Concept version. | VERIFIED | Domain checks exact concept/target/lineage; repository checks exact persisted Concept source inventory and run-scoped ConceptRelationship anchors. Positive and adversarial repository tests pass; validation §9.17. |
| A6975BE-03.4 | REVIEW_REQUIREMENT | LearningUnit prerequisite evidence states exact dependent/prerequisite endpoints and records declaration from `LearningUnit.prerequisite_ids`. | VERIFIED | Typed claim retains the declaration source and exact prerequisite/dependent IDs; swapped unit endpoint evidence is rejected by domain validation. Validation §9.17. |
| A6975BE-03.5 | REVIEW_REQUIREMENT | Concept prerequisite evidence states exact prerequisite/dependent Concept IDs and run-scoped mention/source IDs. | VERIFIED | Typed claim checks exact semantic endpoints and repository verifies exact run-scoped ConceptRelationship source/target and mention anchors; swapped source-anchor regression passes. Validation §9.17. |
| A6975BE-03.6 | REVIEW_REQUIREMENT | Every relationship type has positive exact-evidence coverage and negative swapped-endpoint evidence rejection. | VERIFIED | Positive assembly/repository coverage for all four relationship types and negative swapped typed-claim/source-anchor cases pass in the 561-test scoped population; validation §9.17. |
| A6975BE-04.1 | REVIEW_REQUIREMENT | Candidate evidence source IDs are a subset of candidate anchors unless a named evidence kind explicitly documents multi-node comparison. | VERIFIED | Domain candidate contract restricts anchors to candidate source IDs or declared exact comparison anchors; focused mutation tests pass. Validation §9.17. |
| A6975BE-04.2 | REVIEW_REQUIREMENT | Heading-number evidence source IDs and `anchor_node_id` identify the exact candidate heading; accepted candidate anchors belong to its resolved structure. | VERIFIED | Domain rejects foreign heading evidence, mismatched `anchor_node_id`, canonical heading/number mismatch, and candidate-to-structure anchor mismatch. Validation §9.17. |
| A6975BE-04.3 | REVIEW_REQUIREMENT | Navigation projection defensively ignores/diagnoses misattributed evidence, enforces heading/number consistency, and never falls back to another candidate or nearby node. | VERIFIED | Defensive projection omits and diagnoses malformed evidence; it does not synthesize or borrow a number. Mismatch and conflict cases pass; validation §9.17. |
| A6975BE-04.4 | REVIEW_REQUIREMENT | Adversarial mismatched candidate/anchor/structure cases are rejected or diagnosed; conflicting valid numbers remain ambiguous; valid stable anchors still work. | VERIFIED | Candidate-source, anchor, structure attribution, conflicting accepted-number ambiguity, and existing stable title/number-change tests pass; validation §9.17. |
| A6975BE-05.1 | REVIEW_REQUIREMENT | Architecture, validation, remediation inventory, and ledger state commit `a6975be` on `feat/book-redesign`, parent `0747516`, while retaining exact qualification limitations. | VERIFIED | Architecture §18, validation §§9.16–9.17, this inventory, and the recommendations ledger identify the exact pushed commit and historical test/LP014/default-suite limitations. A6975BE remediation is included in the local Phase 4 handoff commit authorized for push; validation §9.17. |

### Phase 5 — Persistence, revision, and lifecycle

**Authorization checkpoint — 2026-12-02:** The owner authorized Phase 5 after the Phase 4 work was committed; the Phase 4 handoff is now pushed as `0e7f015`. Phase 5 work may proceed within the listed criteria. Per the existing Phase 5 task boundary, schema design and migrations require separate explicit approval. Phase 1 and Phase 4 revision, provenance, readiness, and append-only behaviors are inventoried below to avoid duplicating already-verified work.

**Purpose:** Make persistence safe for revision, scale, and consumers.

Tasks:
1. Design schema and migrations only after approval.
2. Add book revision/provenance manifest.
3. Establish stable logical identity across revisions.
4. Preserve student-facing references or define explicit remapping.
5. Batch persistence and reduce unnecessary flushes.
6. Standardize batched retrieval/projections.
7. Implement unknown-item handling.
8. Persist validation report and independent readiness dimensions.
9. Define atomic publication behavior.

Acceptance:
- [x] Revision provenance is sufficient to reproduce Book assembly from the persisted canonical snapshot and exact run-selected artifacts; this does not claim upstream source-document re-extraction.
- [x] Reassembly is idempotent — existing deterministic assembler/persistence-reuse tests and the persisted-input replay qualification are recorded below.
- [x] Internal references remain exact-revision scoped and resolve or remain explicitly unresolved; student-owned references and cross-revision remapping stay in the external consumer by owner decision.
- [x] Per-Book persistence stages child ORM rows in explicit bounded batches and is qualified with a synthetic multi-batch Book; upstream owns splitting oversized source documents into independent Book inputs.
- [x] Read paths avoid N+1 behavior in a representative single-revision hydration — the repository test asserts 14 SELECTs, including exact-run mapping-inventory hydration; no current in-repository collection consumer requires multi-revision batching.
- [x] Validation and run publication are transactionally consistent under the existing contract — see RPT-06/07; a published run with blocked readiness is not a learner-ready Book and is not enqueued to agents.
- [x] Book existence cannot be mistaken for readiness — readiness remains a separate exact-run assessment and eligibility gate.

#### Phase 5 live completion inventory

The following inventory distinguishes Phase 5 work from verified Phase 1/Phase 4 overlap. `VERIFIED` entries cite existing recorded tests/contracts or Phase 5 execution recorded in validation §9.18; cited historical tests were not rerun unless stated there. The phase is complete only within this explicit inventory and scope; this does not claim overall B1–B6 qualification.

| ID | Requirement source | Atomic acceptance condition | Status | Evidence / next action |
|---|---|---|---|---|
| P5-00 | EXISTING_DECISION | Any new schema design, migration, or backfill is separately approved before implementation or database execution. | VERIFIED | No schema change or migration was needed or performed for the Phase 5 replay, read-path, unknown-content, or per-Book persistence work. No production/shared database operation or legacy Book backfill occurred. The separate approval gate remains mandatory if future evidence makes schema work necessary. |
| P5-01 | ORIGINAL_REQUIREMENT | A persisted revision identifies enough exact source, run, mapping, algorithm, and effective-configuration inputs to reproduce Book assembly, and replay from those inputs is deterministic. | VERIFIED | LP015 binds source/run/snapshot provenance; mapping inventory is rehydrated from exact run-selected LearningUnits and checked against its persisted digest. Persisted Book assembly currently supports only the empty effective configuration `{}`: the assembler rejects non-empty configuration, and repository save/hydration reject any configuration digest other than the canonical empty digest. Future non-empty support requires a separately approved durable representation; no schema or migration was added. The persisted-input replay removes the original PDF and verifies exact canonical semantic output, revision identity, fingerprint, and idempotent reuse. Upstream PDF re-extraction and archival retention remain outside this criterion; see validation §9.18. |
| P5-02 | ORIGINAL_REQUIREMENT | Reassembling identical bound semantic inputs reuses the same fingerprint/revision and logical keys without mutating historical rows. | VERIFIED | Existing deterministic fingerprint, assembler, and append-only tests remain valid. `test_book_revision_replays_from_persisted_run_inputs` additionally compares the complete canonical semantic output and digest of replayed and hydrated revisions, then mutates a semantic title and proves equivalence fails; evidence and volatile-field exclusions are recorded in validation §9.18. |
| P5-03 | ORIGINAL_REQUIREMENT | Structure/content logical identity is stable across revisions when exact source anchors and parent/occurrence correspondence remain stable; uncertain correspondence fails closed. | VERIFIED | `_stable_key()` and Phase 4 P4-04.1/.2 tests cover stable anchors and unresolved/missing/ambiguous correspondence. This does not claim general identity across changed source-node IDs or parentage. |
| P5-04 | ORIGINAL_REQUIREMENT / EXISTING_DECISION | Internal BookRevision structure/content references and source anchors resolve within their exact revision, with missing/ambiguous correspondence preserved as unresolved diagnostics; student-owned references remain in the external consumer. | VERIFIED | Revision-scoped reference persistence/hydration and Phase 4 P4-04.1/.2 navigation tests verify exact revision identity and fail-closed unresolved behavior. Owner decision dated 2026-12-02 excludes student-owned data and external cross-revision remapping from this repository; architecture §13.4 records that ownership boundary. |
| P5-05 | ORIGINAL_REQUIREMENT / EXISTING_DECISION | Each independent Book input persists its child rows in explicit bounded ORM batches, with synthetic per-Book scale evidence; document splitting and its part-size threshold remain upstream-owned. | VERIFIED | `BookRepository.save_revision()` streams row creation into flush batches of at most 250 for structure, content, candidates, dispositions, references, lineage, mappings, owners, and semantic relationships; caller transaction ownership is unchanged. The synthetic qualification persists 519 structure rows and 519 content rows, observes at most 250 pending ORM rows, and records elapsed time/traced Python peak in validation §9.18. This bounds ORM row staging, not the already assembled Book/domain object, ID indexes, database footprint, or native SQLite allocations. Upstream splitting keeps oversized source documents as independent Books; no segmentation or page-part default was added here. |
| P5-06 | ORIGINAL_REQUIREMENT | In-scope revision retrieval/projection avoids per-item N+1 reads; any collection consumer present in the repository has an efficient batched path. | VERIFIED | `_load_revision()` uses grouped relation-wide queries and a fixed-query tree build; `test_save_and_reload_revision_preserves_normalized_payloads_and_lineage` asserts 14 SELECTs for one revision, including one exact-run LearningUnit inventory query required to rehydrate replay provenance. Caller audit found only single-revision lookups in Curator, Reviewer, document-write, and readiness paths, with no collection loop requiring multi-revision batching. The existing navigation projection operates on the hydrated revision; no collection API was added. |
| P5-07 | ORIGINAL_REQUIREMENT | Unknown persisted content remains lossless and every in-scope consumer handles it explicitly, never silently dropping or treating it as supported. | VERIFIED | Repository hydration round-trips the original unknown payload; Reviewer renders an explicit unknown marker; navigation emits an explicit unknown semantic target; readiness reports unsupported source fidelity; Curator omits unknown payload text, labels omissions for mixed content, and fails an unknown-only mapped node instead of marking it completed. The in-repository audit and focused qualification passed in validation §9.18; no external consumer is included. |
| P5-08 | ORIGINAL_REQUIREMENT | Validation reports and independent readiness dimensions are persisted immutably for the exact run/revision/plan/rules tuple; artifact existence alone does not imply readiness. | VERIFIED | Existing `BookReadinessAssessment` contract, B1-P1-08/09, RPR-05/07, and readiness repository tests establish separate immutable assessment and exact tuple lookup. |
| P5-09 | ORIGINAL_REQUIREMENT | Candidate persistence, validation, and current-run publication are transactionally consistent; failed or losing candidates cannot expose partial current state. | VERIFIED | Existing RPT-06/07 record rollback/pointer preservation and one-winner isolated PostgreSQL CAS. Contract distinguishes current run publication from learning readiness; blocked assessments do not authorize agent enqueue. |

**Inventory reconciliation:** 10 atomic items: 10 VERIFIED (P5-00 through P5-09). Current-session qualifications used in-memory/test fixtures; no migration or production/shared database operation occurred. The schema/migration approval gate remains in force for any future change, but no such change is required by this inventory. Phase 5 is COMPLETE within the authorized scope; this is not an overall B1–B6 completion claim.

**A57ECA2 review dispositions:** A57ECA2-01 RESOLVED by the documented empty-configuration-only contract and fail-closed assembly/save/hydration checks; no migration was necessary. A57ECA2-02 RESOLVED by full canonical semantic-output comparison, exact-run mapping-inventory rehydration/digest verification, and a negative semantic-field regression. A57ECA2-03 RESOLVED by successful Ruff check and format-check for all eight changed Python files, recorded in validation §9.18.

### Phase 6 — Worker safety and adversarial validation/qualification

**Authorization checkpoint — 2026-12-02:** The owner authorized Phase 6 and clarified that its scope includes prompt §10's 15 deterministic fixture archetypes, required test layers, and independent B1–B6 gate reports. Work is limited to repository-local Book behavior and synthetic/local test evidence. **Schema authorization — 2026-12-03:** The owner authorized additive P6-02/P6-04 changes and migration application only to `book_redesign_agent_test`; no production/shared database use, deployment, external student-data work, commit, or push is authorized. Final PostgreSQL evidence used an ephemeral local Docker scratch instance with that exact database name; it was stopped after verification.

**Purpose:** Ensure jobs cannot race and unready books are not treated as ready.

Tasks:
1. Implement database-atomic job claim.
2. Add lease owner/expiry and stale-lease recovery.
3. Define retry/idempotency behavior.
4. Prevent duplicate active processing for one book revision.
5. Separate validation/remediation enqueue from learning-agent enqueue.
6. Gate learning-agent processing on explicit readiness and revision identity.

Acceptance:
- [x] Concurrent worker test proves one active claim per job — two independent SQLite sessions contend on the conditional atomic update; exactly one succeeds.
- [x] Worker crash/lease expiry is recoverable — fenced claim/renew/terminal transitions and expired-only recovery pass the isolated PostgreSQL lease tests.
- [x] Duplicate delivery is idempotent for the same exact readiness tuple — repeated enqueue returns the existing row and leaves one persisted job.
- [x] Blocked/unavailable books do not enter learning-agent processing — the blocked/unavailable pipeline test persists the assessment without enqueue.
- [x] Degraded books follow explicit policy — order-only/ineligible mappings remain degraded and cannot satisfy readiness; readiness gating prevents enqueue.
- [x] Downstream work references immutable book revision — API and worker tests validate the exact run/revision/plan/assessment tuple.

#### Phase 6 live completion inventory

The inventory below combines the existing worker-safety contract with the owner-authorized Phase 6 adversarial qualification scope. `BLOCKED` is not counted as verified; unrun gates remain `NOT_RUN`.

| ID | Requirement source | Atomic acceptance condition | Status | Evidence / outstanding action |
|---|---|---|---|---|
| P6-01 | ORIGINAL_REQUIREMENT | Two workers cannot claim the same pending agent job. | VERIFIED | `AgentProcessRepository.claim_pending()` is a conditional database UPDATE on `status='pending'`. `test_concurrent_workers_claim_one_pending_job_once` uses two independent SQLite sessions synchronized before claim and observes exactly one winner. |
| P6-02 | ORIGINAL_REQUIREMENT / EXISTING_DECISION | Persist fenced lease ownership/expiry and reclaim only expired work; recover worker crashes without disturbing another live worker. | VERIFIED | LP016 adds nullable owner/token/expiry, lease-state validation, and expired-lease recovery. PostgreSQL lease/recovery tests pass on an ephemeral local scratch database named `book_redesign_agent_test`; the database was at `lp016`, read-only checks showed zero active rows before/after, and no existing/shared database was used. Final-candidate evidence: `b6-scratch-lp-migration-upgrade-qualified.txt`, `b6-postgres-worker-tests-qualified-final.txt`, `b6-scratch-postgres-pretest-qualified.txt`, and `b6-scratch-postgres-posttest-qualified.txt`. |
| P6-03 | ORIGINAL_REQUIREMENT | Retries are bounded and duplicate delivery is idempotent at the exact readiness tuple. | VERIFIED | `create_entry()` reuses an existing exact tuple, catches unique-tuple insertion races, and initializes bounded retries; partial-failure code preserves exact process/revision/node progress. `test_duplicate_delivery_reuses_same_readiness_job` verifies two deliveries yield one row. |
| P6-04 | ORIGINAL_REQUIREMENT | At most one pending/processing agent job exists per BookRevision. | VERIFIED | LP016 adds a fail-closed active-per-revision partial unique index. Migration preflight/index tests and PostgreSQL active-conflict/concurrency cases pass on the isolated scratch database; the post-test read-only check confirmed the index and lease constraint exist and zero active rows remain. Enqueue conflicts are explicit and preserve optional-readiness behavior. |
| P6-05 | ORIGINAL_REQUIREMENT | Readiness/validation persistence is independent from optional learning-agent enqueue; blocked or unavailable revisions are never enqueued. | VERIFIED | Blocked/unavailable tests pass; `test_ready_validation_only_persists_assessment_without_agent_enqueue` proves a READY exact-run assessment is saved/published with `enqueue_agent=False` and no job creation. The pagewise attach path passes `False`; the full document path forwards explicit `run_agents`. |
| P6-06 | ORIGINAL_REQUIREMENT | Every learning-agent consumer validates the exact immutable run/revision/plan/assessment tuple and current readiness. | VERIFIED for in-repository consumers | Callsite audit covered Book readiness enqueue, explicit agents-only API enqueue, AgentProcessRepository, AgentProcessPoller, and AgentPipeline. The focused Book/agent/API/Reviewer populations pass; external consumers are unaudited and out of scope. |

##### Deterministic qualification fixture inventory

Every fixture records source identity/digest, expected canonical source-node inventory, dispositions, semantic hierarchy/order, content types/assets, LearningUnit mappings, and expected readiness in `tests/unit/test_book_qualification_fixtures.py`. The corpus has fixed UUIDv5 source identities and golden oracles, repeated-assembly determinism checks, and normalized persistence/hydration round-trips. F07 is READY only with explicit Chapter evidence; paragraph-only one-node content remains blocked. F11's same-level TOC entries have matching non-conflicting heading evidence. All 15 oracle and hydration cases pass.

| ID | Fixture archetype | Status |
|---|---|---|
| Q6-F01 | Simple Book with explicit TOC | VERIFIED |
| Q6-F02 | No TOC, consistent headings | VERIFIED |
| Q6-F03 | No TOC, inconsistent heading typography | VERIFIED |
| Q6-F04 | Multiple sections on one physical page | VERIFIED |
| Q6-F05 | Cross-page section and paragraph continuation | VERIFIED |
| Q6-F06 | Page ending one section and starting another | VERIFIED |
| Q6-F07 | One-node LearningUnit | VERIFIED |
| Q6-F08 | Exercise-heavy textbook | VERIFIED |
| Q6-F09 | Tables, equations, code, and nested lists | VERIFIED |
| Q6-F10 | Image-heavy Book with shared assets | VERIFIED |
| Q6-F11 | Appendices, glossary, index, and references | VERIFIED |
| Q6-F12 | Publisher headers/footers and page furniture | VERIFIED |
| Q6-F13 | Corrupt and missing image assets | VERIFIED |
| Q6-F14 | Ambiguous LearningUnit overlap | VERIFIED |
| Q6-F15 | Partially unresolved source-node ownership | VERIFIED |

##### Test-layer and gate status

| Item | Status | Evidence / outstanding action |
|---|---|---|
| Unit tests | VERIFIED (B6 scope) | The configured default population passes 2,168 tests; the deterministic-boundary case now uses the supported empty configuration and is included. The default marker selection deselects slow/server tests, and the B6-relevant scale and PostgreSQL server cases were run explicitly. |
| Domain contract | VERIFIED (scoped) | All fixture disposition, hierarchy, content/asset, mapping, readiness, repeat-run, and normalized-hydration oracles pass. |
| Pipeline integration | VERIFIED (scoped) | Book pipeline, pagewise/document attach, and READY validation-only path pass. |
| Persistence/hydration | VERIFIED | All 15 fixtures persist and hydrate through normalized revision tables; complete revision model and canonical semantic digest round-trip match. |
| Multi-worker concurrency | VERIFIED within isolated test scope | Two independent SQLite agent-job claimers yield one winner; PostgreSQL lease/expiry, active-per-revision uniqueness, and same-document ProcessingRun publication CAS tests pass on isolated scratch databases. No production/shared database was used. |
| Golden fixture | VERIFIED | Q6-F01–F15 each assert source identity/digest, inventory, dispositions, hierarchy/order, content/assets, mappings, readiness, and repeat-run determinism. |
| Property/adversarial | VERIFIED (scoped) | Existing ownership, overlap, unresolved mapping/readiness, corrupt/missing asset, stale tuple, and unknown-content assertions pass in the scoped suite. |
| Performance/query-count | VERIFIED (scoped) | The Phase 6 synthetic per-Book sweep passes at 0/519/1519 content and structure rows, records elapsed time and traced peak memory, and bounds pending ORM rows at 250; normalized hydration remains 14 SELECTs. This is a local SQLite synthetic check, not a production-capacity claim; broader real-corpus/production capacity analysis remains outside B6. Evidence: `b6-scale-focused-final-candidate.txt` and `b6-performance-and-hydration-tests.txt`. |
| API/renderer/consumer | VERIFIED (in-repository scope) | Three exact agents-only API cases plus Reviewer rendering/agent tests pass; no external consumer was audited. |
| Human educational review | DEFERRED (owner decision; outside revised B6 gate) | The owner deferred this review to platform testing on 2026-12-03. No human review has occurred; the packet's fixture records remain blank. Synthetic fixtures still cannot establish source fidelity or pedagogy, and the revised B6 gate does not make those claims. |
| B1 — Synthetic source accounting | PASS within synthetic fixture scope; authentic source fidelity NOT ASSESSED | 15/15 synthetic fixtures assert total source disposition and content/assets; normalized persistence preserves the expected source-linked output. The corpus has no authentic source artifacts or independently authored outlines, so this does not establish source fidelity. |
| B2 — Structural correctness | PASS | 15/15 semantic hierarchy/order oracles match exactly; no discrepancy was hidden as a production change. |
| B3 — Learning mapping | PASS | Supported, exact, inferred, and ambiguous mapping cases match their oracles; ambiguous/unsupported cases remain non-ready. |
| B4 — Persistence and revision | PASS | All 15 fixtures round-trip through normalized SQLite persistence with exact source provenance and canonical semantic digest; existing idempotency/replay tests pass. |
| B5 — Operational readiness | PASS (in-repository/test scope) | Atomic claim, fenced lease/recovery, active-per-revision uniqueness, readiness gating, and immutable downstream revision identity are covered by focused SQLite/API tests and isolated PostgreSQL lease/concurrency qualification. This does not imply production readiness. |
| B6 — Full platform behavior | PASS (owner-revised gate) | The runtime candidate passed the configured full suite; a subsequent test-support-only packet-status sync produced one generated-document equality failure while 2,167 other tests passed. The owner directed that this not invalidate the prior behavior run or trigger another full suite; the packet generator/artifact and formatted repository-test changes then passed 59 targeted tests. B6-specific scale/concurrency, local OCR render pins, and live OCR smoke also passed. Validation §9.22 records the runs, hashes, and skip/deselection disposition. This does not certify educational suitability, pedagogy, source fidelity, production readiness, or external-consumer completeness. |

### Phase 7 — Adversarial qualification and rollout

**Purpose:** Demonstrate correctness and operational readiness.

Tasks:
1. Build deterministic fixture corpus with source truth and expected hierarchy.
2. Run structural, content, mapping, asset, revision, persistence, concurrency, and consumer tests.
3. Perform large-book performance and memory tests.
4. Run round-trip and reassembly determinism tests.
5. Compare generated books against human-authored expected outlines.
6. Document unsupported source classes and degraded behavior.
7. Produce final qualification report and residual-risk ledger.

Acceptance:
- [x] All repository-local P0 findings are closed with executable evidence; remaining source-grounded items are owner-deferred.
- [x] P1 findings are closed or explicitly accepted/deferred by owner.
- [x] P2 performance/navigation findings have measurable evidence or documented disposition within the synthetic/local scope.
- [x] No content silently disappears within the qualified repository-local corpus.
- [x] No incorrect mapping is marked authoritative within the qualified repository-local corpus.
- [x] Representative synthetic books are structurally reviewed; pedagogical and authentic-source review is explicitly deferred by owner.
- [x] Required repository-local suites and residual failures are explicitly accounted for; an interrupted broader command is not represented as a result.
- [x] Tested revision, commands, results, and evidence limitations are recorded; exact source-grounded evidence hashes are deferred with the source-grounded work.

**Owner closure decision — 2026-12-03:** The owner approved deferring the remaining Phase 7 items and closing Phase 7. The deferral covers authentic source artifacts/digests, independently authored expected outlines, human educational/pedagogical review, broader production-capacity/rollout qualification, and any final exact-candidate evidence that depends on those materials. This is a scope-qualified Phase 7 closure, not an authentic source-fidelity, educational-suitability, production-readiness, or aggregate B1–B6 claim.

## 4. Cross-phase regression scenarios

1. A chapter spans many physical pages.
2. A section starts mid-page and continues across several pages.
3. A page contains multiple chapter/section/lesson headings.
4. A valid lesson contains exactly one source node.
5. A unit has partially missing source-node references.
6. Two units claim the same source node.
7. Two mapping candidates have equal overlap.
8. A residual segment falls between two reliable units.
9. An exercise has instructions, prompts, choices, and expected response.
10. A figure has caption separate from image node.
11. A table contains merged cells and multi-page continuation.
12. An equation includes MathML and LaTeX.
13. A list has nested items and page continuation.
14. An image asset is missing or inaccessible.
15. An unknown content item is loaded from persisted storage.
16. Two workers attempt to claim the same job.
17. A worker dies while holding a lease.
18. A blocked book is saved but must not be sent to learning agents.
19. Reassembly occurs after assembler version changes.
20. Student bookmarks/annotations refer to an older book revision.

## 5. Required implementation handoff rules

- Follow `AGENTS.md` exactly.
- Do not modify code before Phase 0 and Phase 1 contracts are accepted.
- Keep source, tests, and docs uncommitted until explicit owner approval of a specific commit.
- Do not silently create compatibility branches.
- Do not treat warnings as proof of correctness.
- Do not downgrade ambiguous content/mappings to success.
- Every phase must update the engineering recommendations ledger, this plan, validation evidence, and the ChatGPT idea ledger as applicable.

## Owner authorization and final scope — 2026-12-02

The owner reviewed Luna's proposals and authorized P2-05 and P2-12 independently. Completion evidence is recorded separately below; passing one item does not close the other.

### P2-05 — semantic PART candidate and parent planning

**Status: AUTHORIZED / IN_PROGRESS (R396-04/R396-05 follow-up).** P2-05 was verified at `3962264`; the current adversarial review identifies additional PART scope/evidence gaps. Prior exact-TOC, childless, and nested-PART evidence remains valid and is not being weakened.

Root problem: PART is semantic, but candidate planning currently requires reliable numeric heading level. A valid exact-TOC/source-backed PART may fail or assert. The Book revision validator also needs the approved PART parent/child invariant.

Scope:
- src/learning_platform/stages/book_assembler/assembler.py: _TYPE_DEPTH, _HeadingAnalysis, _plan_heading_candidates, _analyze_heading, narrowly necessary PART parent planning.
- src/learning_platform/models/book.py: BookRevision.validate_revision_contract() and focused hierarchy validation if required.
- Tests: tests/unit/test_book_structure_phase2.py, tests/unit/test_book_domain_models.py, directly relevant boundary tests.

Acceptance: exact-TOC/source-backed PART accepted without reliable_level; no artificial numeric depth or numeric-level assertion; PART non-nested direct BOOK child with at least one CHAPTER; direct BOOK chapters valid; mixed siblings only with evidence; nested PART candidates remain unresolved; childless PART unresolved/degraded; no direct PART content. The original no-numeric-level oracle assertions are unchanged; the former strict-xfail marker was removed only after the valid child-bearing case passed, per the user's explicit resolution. A separate childless-PART unresolved test is present.

Verification: `tests/unit/test_book_structure_phase2.py::test_exact_toc_part_heading_materializes_without_a_numeric_heading_level`, `::test_childless_exact_toc_part_candidate_remains_unresolved`, `::test_nested_part_candidate_remains_unresolved_instead_of_flattening`, and the three focused domain tests — `6 passed, 1 warning`. Full relevant regression command `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book*.py` — `115 passed, 1 warning`.

Out of scope: direct PART content, generalized heading rewrite, resource routing, StudyPlan implementation, migrations, unrelated renderer/API/schema changes.

### P2-12 — post-candidate source reconciliation

**Status: AUTHORIZED / IN_PROGRESS (R396-01/R396-02/R396-03/R396-06 follow-up).** P2-12 occurrence-first inventory and the initial reconciliation were verified at `3962264`; the current adversarial review identifies alias, content conservation, LearningUnit coverage, and production alias-input gaps. Prior occurrence identity and report behavior remains in scope and must continue to pass.

Root problem: _ordered_nodes()/_collect() collects into a UUID-keyed dictionary and returns early for an already-seen ID. Current disposition preflight therefore sees the deduplicated inventory, potentially hiding repeated source occurrences.

Scope:
- assembler.py: assemble(), _ordered_nodes()/_collect(), _preflight_source_inventory(), distinct reconciliation pass after candidate analysis and before publication.
- book.py: BookSourceDisposition, BookRevision.validate_revision_contract(), BookValidationReport.
- book_revision_readiness.py only if findings must feed existing readiness.
- Focused source-coverage/domain/readiness tests, independent of P2-05.

Acceptance: inventory original occurrences before UUID deduplication; classify valid aliases/shared references versus conflicting duplicate identities; reconcile occurrence inventory, source identities, dispositions, content lineage, structural owners, and LearningUnit mappings; detect missing/duplicate/overlapping/orphaned/invalid/unexplained assignments; preserve standalone material without invented hierarchy; unresolved mappings remain non-authoritative; prefer existing disposition/report persistence. No new table or migration without renewed owner approval.

Out of scope: broad assembler rewrite, new tables/migrations, generic resource routing, StudyPlan attachments, renderer/API changes, unrelated extraction changes.

P2-05 and P2-12 were implemented and verified as separate work items with separate focused test commands and evidence. The overall Book regression run is additional evidence, not a substitute for either focused result. No migration or production/shared database operation was performed. D1–D4 implementation remains unauthorized; D5 correction is limited to P2-05.

## R396 follow-up — authorized P2-05/P2-12 completion work — VERIFIED

The R396-01–R396-06 review findings were verified against HEAD `afd36389514a7fe3c67f16673cb768a57556cedc`. These findings refine the existing P2 acceptance boundary; they do not authorize D1–D4 work or persistence changes.

- **R396-01 — VERIFIED:** Alias DTO and disposition require explicit evidence; aliases must point directly to an included/unsupported-preserved, actually represented, non-alias target. Domain and reconciliation checks reject cycles/chains, excluded/unresolved/unmaterialized targets, dangling targets, and independently materialized alias sources.
- **R396-02 — VERIFIED:** Domain and reconciliation reject multiple content blocks for one source ID regardless of cross-owner reference evidence. Reuse remains supported through multiple references to one block with evidence on every reference; valid multi-source lineage in one block remains covered.
- **R396-03 — VERIFIED:** Reconciliation rejects target lineage outside a LearningUnit's declaration and computes valid mapped source IDs per unit. Known-but-unmapped IDs are reported even when another ID has a successful mapping; outside-inventory references remain unresolved and non-authoritative.
- **R396-04 — VERIFIED:** Direct BOOK chapters close the active PART scope. Subsequent deeper chapters without a new PART remain unresolved. A new accepted PART opens a fresh scope.
- **R396-05 — VERIFIED:** Mixed direct BOOK PART/CHAPTER siblings require accepted candidates anchored to the same TOC node, matching non-empty heading labels, and equal indentation. Missing, contradictory, independent-numbering-only, or different-context evidence fails closed. Direct BOOK chapters without PART remain valid.
- **R396-06 — VERIFIED:** HEAD had no upstream alias inventory input or assembler caller, so option A was chosen. A narrow, deterministic, non-persistent `source_aliases` input now yields alias dispositions with preserved evidence; no alias is inferred from content similarity. Full assembly tests cover valid aliases, invalid chain input, unsupported-preserved targets, and no-input behavior.
- **Evidence discipline:** Each R396 item has a focused regression and P2-05/P2-12 remain independently tested. A temporary detached baseline worktree probe confirmed R396-05 failed against `afd3638` with “DID NOT RAISE”; the temporary worktree/probe was removed.
- **Out of scope:** No D1–D4 implementation, heuristics for alias inference, source fragments, new ORM/persistence, migrations, public HTTP/API changes, readiness redesign, renderer/UI work, or unrelated cleanup.

**Verification:** P2-05 focused selection: `9 passed, 1 warning`; P2-12 focused selection: `28 passed, 1 warning`; `tests/unit/test_book_structure_phase2.py` plus `tests/unit/test_book_domain_models.py`: `67 passed, 1 warning`; all `tests/unit/test_book*.py`: `139 passed, 1 warning`. Repository nested-tree/pagewise call-site selection: `5 passed, 6 warnings`. The PDF end-to-end attempt was skipped because `reportlab` is unavailable; see validation §9.10. Ruff lint and `git diff --check` passed. `tests/unit/test_book_revision_repository.py` and `tests/unit/test_book_revision_readiness.py` received only directly related fixture corrections to keep the repository/readiness assertions valid under one-source/one-block alias rules. No full default-suite/B1–B6 qualification is claimed.
