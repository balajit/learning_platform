# Book and Study Plan Implementation Plan

**Status:** Phase 5 functional qualification complete; repository-wide static gates remain blocked by pre-existing baseline violations
**Date:** 2026-12-01
**Branch:** `feat/book_study_plan_imprvmnt`
**Primary requirements:** `docs/chatgpt/designs/book_studyplan_requirements_design.md`
**Owner decisions:** `docs/chatgpt/decisions/book_studyplan_owner_decisions.md`

## Scope precedence update — 2026-12-01

The Phase 5 results and decisions below remain historical evidence for Book/Study Plan consistency, Study Plan persistence, and its read API. The owner’s later Book-redesign direction supersedes the initial `CanonicalBook → Chapter → Lesson → Page → Item` physical Book contract for new implementation; it does not merge the StudyPlan hierarchy into Book. The current target Book contract is `docs/chatgpt/designs/canonical-book-domain-and-assembly-architecture.md` §13. The current prompt also supersedes the prior warning-only treatment of order fallback for learning readiness: degraded order-only mappings may be shown but cannot satisfy readiness. No historical qualification result in this plan is rewritten or extended to the new Book architecture.

The owner’s 2026-12-01 append-only reprocessing direction further supersedes this historical plan’s “no plan history” exclusion and its original delete-and-replace persistence policy for all new work. Those Phase 5 results remain historical only; new processing must preserve run, LearningUnit, StudyPlan, readiness, and agent-execution history under the current Book architecture and remediation plan.

## 1. Objective

Make the Book and Study Plan dependable, separately represented, linked through validated LearningUnit IDs, deterministically persisted, and complete through the existing Study Plan read API.

The implementation must preserve the distinction:

```text
Book:       CanonicalBook → Chapter → Lesson → Page → Item
Study Plan: StudyPlan → Lessons → Milestones → Checkpoints
Link:       BookLesson.unit_id ↔ StudyPlan Lesson.unit_id
```

This plan does not merge the two representations, redesign LearningUnit itself, add learner progress, add plan history, or introduce chapter-aware milestone grouping into the initial implementation.

## 2. Resolved decisions governing execution

- `LESSON` and `TOPIC` are the normal teachable units expected in both Book lessons and Study Plan lessons.
- `MODULE` and `COURSE` are structural by default and normally map to Book chapters.
- Module-only sequencing remains only as an explicit degraded mode when no `LESSON` or `TOPIC` units exist, the module is content-bearing, and it has no eligible teachable descendants.
- Reliable LearningUnit source-node boundaries take precedence over heading boundaries.
- Ambiguous boundaries and low-confidence mappings produce diagnostics; they are not silently resolved by raw overlap or title/order assumptions.
- Integrity errors make the result invalid for learner-facing readiness without necessarily discarding generated artifacts.
- `StudyPlanRepository` owns replacement semantics but never commits; the caller owns the transaction.
- The first-release persistence invariant is one current plan per document, enforced by a unique constraint on `lp_study_plans.document_id`.
- Existing development duplicates may be reset. Shared or valuable environments require duplicate inspection and owner-approved cleanup before the constraint is applied.
- API `learning_objectives` and `prerequisites` serialize as empty arrays when absent.
- Schema changes use the existing LP Alembic chain only.

## 3. Scope and exclusions

### Included

- Book/ LearningUnit structural alignment.
- Explicit Book ↔ Study Plan integrity diagnostics.
- Repository-level current-plan replacement.
- Alembic uniqueness migration and migration validation.
- Deterministic plan and child-row retrieval.
- Study Plan API objectives/prerequisites fields.
- Unit, integration, persistence, migration, and API tests.
- Documentation and traceability updates.

### Excluded

- Combining Book and Study Plan into one hierarchy.
- Replacing or redesigning the LearningUnit model.
- Learner progress, enrollment, personalization, or plan history.
- Chapter-aware milestone grouping in the initial release.
- Silent migration or deletion of valuable duplicate production/staging plans.
- Unrelated equation/M6 work.

## 4. Completion ledger

| ID | Phase | Requirement source | Acceptance condition | Status |
|---|---|---|---|---|
| BSP-P0-01 | 0 | EXISTING_DECISION | Current code paths, migrations, tests, and consumers are inventoried | VERIFIED |
| BSP-P0-02 | 0 | EXISTING_DECISION | Eligibility and degraded module-only behavior are explicitly mapped | VERIFIED |
| BSP-P0-03 | 0 | EXISTING_DECISION | Duplicate-data and migration safety decision is recorded per environment | VERIFIED — no target database configured; current checkout is disposable/local |
| BSP-P0-04 | 0 | DERIVED_REQUIREMENT | Boundary conflict and diagnostic contracts are specified before implementation | VERIFIED |
| BSP-P1-01 | 1 | PERSIST-001/006 | One current Study Plan per document is represented in ORM and migration | VERIFIED — ORM, PostgreSQL migration, and named unique constraint verified at `lp008` |
| BSP-P1-02 | 1 | PERSIST-002/003/004 | Repository replacement is atomic and replaces all child rows | VERIFIED — SQLite replacement, dependency-safe cleanup, and rollback tests pass |
| BSP-P1-03 | 1 | PERSIST-005/API-005 | Plan, lesson, milestone, and checkpoint retrieval is explicitly ordered | VERIFIED — SQLite retrieval tests pass with stored order and ID tie-breakers |
| BSP-P1-04 | 1 | PERSIST-007 | Save, replace, rollback, orphan, duplicate, and retrieval tests pass | VERIFIED — SQLite suite and PostgreSQL replacement smoke test pass |
| BSP-P2-01 | 2 | LINK-001/002 | Pure validator compares Book, Plan, and eligible unit IDs | VERIFIED |
| BSP-P2-02 | 2 | LINK-003–007 | All required mismatch, null, duplicate, ambiguity, and structural cases are reported | VERIFIED |
| BSP-P2-03 | 2 | LINK-008/009 | Diagnostics are structured, stable, actionable, and non-mutating | VERIFIED |
| BSP-P2-04 | 2 | DERIVED_REQUIREMENT | Validator is integrated into the relevant processing/readiness path | VERIFIED — both Book assembly paths persist readiness/diagnostics and block invalid learner-facing readiness |
| BSP-P3-01 | 3 | BOOK-003/004/005 | Reliable unit boundaries control Book structure before heuristic fallback | VERIFIED — boundary evidence drives node-level lesson/page and module/chapter grouping |
| BSP-P3-02 | 3 | BOOK-008/009/010 | Matching records overlap, fallback, ambiguity, and null outcomes | VERIFIED — normalized overlap, low-coverage, competing ownership, order fallback, unresolved, and null diagnostics are emitted |
| BSP-P3-03 | 3 | BOOK-006/007/011 | Fallback remains deterministic and required edge cases are tested | VERIFIED — configurable reliability floor and deterministic page-count/order fallback are covered |
| BSP-P4-01 | 4 | API-001/004 | Existing Study Plan API fields and compatibility remain intact | VERIFIED — fields are additive and existing response behavior remains covered |
| BSP-P4-02 | 4 | API-002/003 | Objectives and prerequisites are returned as ordered arrays | VERIFIED — domain values map directly with UUID JSON serialization |
| BSP-P4-03 | 4 | API-005/006 | API ordering, empty values, missing metadata, and missing-plan behavior are tested | VERIFIED — cached/repository compatibility and OpenAPI coverage pass |
| BSP-P5-01 | 5 | PLAN-001–008 | Existing sequence behavior remains valid under the new eligibility/diagnostic contracts | VERIFIED — full default suite and scoped sequence/Book/API populations pass |
| BSP-P5-02 | 5 | ALL | Full unit, integration, persistence, migration, and API qualification passes | BLOCKED — functional, PostgreSQL, Ruff check, and Ruff format gates pass; repository-wide mypy reports pre-existing unrelated violations |
| BSP-P5-03 | 5 | ALL | Documentation, evidence, and recommendation ledger are reconciled | VERIFIED — plan and ledger record commands, results, warnings, skips, and static-gate blocker |

## 5. Phase 0 — Current-state inventory and contract confirmation

**Goal:** Establish an implementation baseline and remove ambiguity before code changes.

### Tasks / todos

- [x] Read and inventory the live `BookAssembler`, Book models, Book persistence path, and Book tests.
- [x] Read and inventory both Study Plan generation paths: `TopologicalSequenceBuilder` and `pipeline.document.plan.build_plan()`.
- [x] Trace LearningUnit creation, ID stabilization, module conversion, parent/child references, and prerequisite references.
- [x] Confirm every call site of `StudyPlanRepository.save_plan()`, `find_by_document()`, and `delete_by_document()`.
- [x] Inventory all Study Plan API consumers and response-shape tests.
- [x] Inventory LP Alembic revisions and current head (`lp008` after Phase 1 migration addition). The referenced governance scripts were not present in this checkout.
- [x] Add a database-free static LP migration-chain check at `scripts/check_lp_migrations.py` and cover it with `tests/unit/test_lp_migration_chain.py`.
- [x] Inspect and qualify the local target: `localhost:5433/learning_platform_testing` was repaired by removing only LP-prefixed tables and the LP version marker, then rebuilt through `lp008`; unrelated tables were preserved.
- [x] Classify the available environment as local/disposable under the owner decision; shared/valuable target status is not claimed.
- [x] Record the exact eligible-unit rule: `LESSON`/`TOPIC` normal path; explicit module-only degraded path; `COURSE` excluded.
- [x] Define the data needed to identify content-bearing module fallback and absence of eligible descendants.
- [x] Define reliable boundary evidence: resolvable nodes, coherent ordered spans, meaningful coverage, non-conflicting ownership, and compatible hierarchy.
- [x] Define diagnostic payload fields: document ID, unit IDs, Book/Plan lesson IDs, node/page ranges, candidates, reason, severity, and mapping method.
- [x] Define heading/unit conflict behavior using the owner resolution order.
- [x] Confirm API collection serialization convention as `[]` for absent objectives/prerequisites.
- [x] Record findings in the implementation plan and requirements/design documentation before implementation.

### Phase 0 exit criteria

- [x] No unresolved product decision is being silently guessed.
- [x] Duplicate-data handling is explicitly disposed for the available environment: no configured target exists; any future shared/valuable target requires preflight inspection and owner approval.
- [x] Validator and mapping contracts are written and reviewable.
- [x] Baseline tests and known failures are recorded: `120 passed, 2 skipped, 1 warning` for the prior focused population; the Phase 1 population reached `125 passed, 2 skipped, 1 warning`, and the static migration-chain check passed with head `lp008`.

## 6. Phase 1 — Study Plan persistence invariant

**Goal:** Make repository saves replace one current plan atomically and make all retrieval deterministic.

### Tasks / todos

- [x] Retain `save_plan()` with explicit replacement semantics and expose `replace_for_document()` as the implementation method.
- [x] Implement repository-level replacement without committing inside the repository.
- [x] Delete the current plan's checkpoints, lessons, and milestones in dependency-safe order.
- [x] Insert the replacement parent and all child rows in the caller's transaction.
- [x] Ensure parent and child-write failures roll back the complete replacement.
- [x] Add explicit `ORDER BY` clauses for current plan selection and all ordered child collections.
- [x] Verify persisted objectives and prerequisites round-trip through domain conversion.
- [x] Add the `lp008` unique constraint on `lp_study_plans.document_id`.
- [x] Add the read-only duplicate preflight at `scripts/check_lp_study_plan_duplicates.py`.
- [x] Preserve valuable duplicate rows: preflight is read-only and future shared/valuable targets require owner-approved cleanup.
- [x] Update ORM declarations and migration revision together.
- [x] Verify PostgreSQL behavior and online Alembic upgrade/current/smoke checks — duplicate preflight passed, `current` reported `lp008`, downgrade to `lp007` passed, re-upgrade to `lp008` passed, and the PostgreSQL repository smoke test passed.

### Required tests

- [x] First plan save and retrieval.
- [x] Repeated save for the same document replaces the current plan.
- [x] Replacement removes old lessons, milestones, and checkpoints.
- [x] Replacement does not orphan child rows.
- [x] Injected parent-write failure rolls back.
- [x] Injected lesson/milestone/checkpoint failure rolls back.
- [x] Retrieval returns exactly one plan under the SQLite invariant.
- [x] Retrieval ordering follows stored `order` values.
- [x] Unique constraint rejects a second current plan.
- [x] Migration upgrade, downgrade policy, current, and head checks pass — static and online checks pass at `lp008`; downgrade/re-upgrade also passed.

### Phase 1 exit criteria

- [x] PERSIST-001 through PERSIST-007 are fully verified through SQLite and the repaired local PostgreSQL target.
- [x] Migration `lp008` is present in the LP Alembic chain and static head validation passes.
- [x] No repository method commits independently; repository source contains no commit call.

## 7. Phase 2 — Book ↔ Study Plan integrity validator

**Goal:** Make shared LearningUnit identity an explicit, observable, non-mutating contract.

### Tasks / todos

- [x] Define validator input types for Book lessons, Study Plan lessons, and LearningUnit metadata.
- [x] Define stable diagnostic codes from the design, with owner severity policy applied.
- [x] Implement eligible-unit selection using type fields, never titles or array position.
- [x] Report eligible `LESSON`/`TOPIC` units missing from the Book.
- [x] Report eligible `LESSON`/`TOPIC` units missing from the Study Plan.
- [x] Report Study Plan lessons pointing to units absent from eligible Book lessons.
- [x] Report duplicate Book mappings.
- [x] Report duplicate Study Plan mappings.
- [x] Report ambiguous mappings.
- [x] Report Book lessons with null unit IDs when a mapping is expected.
- [x] Report structural `COURSE`/`MODULE` omissions as informational or warning according to the decision table.
- [x] Include document, unit, lesson, node/page, candidates, reason, severity, and fallback method where available.
- [x] Guarantee that validation does not mutate Book, Plan, or LearningUnit inputs.
- [x] Integrate validation after Book generation in both `BookPipeline.run()` and `pipeline.document.structure.attach_book()` before learner-facing readiness is labelled valid.
- [x] Keep generated artifacts available when integrity errors occur; persist blocked readiness and diagnostics without discarding the Book or Study Plan.
- [x] Persist structured readiness and diagnostics in Book metadata and `lp_book_studyplan_integrity`.
- [x] Emit a structured application log and `book_integrity` pipeline event for every validation attempt.

### Required tests

- [x] Exact one-to-one match.
- [x] Plan unit absent from Book.
- [x] Eligible Book unit absent from Plan.
- [x] Null Book lesson unit ID.
- [x] Duplicate Book mapping.
- [x] Duplicate Plan mapping.
- [x] Ambiguous mapping.
- [x] Structural-unit omission.
- [x] Multiple simultaneous defects.
- [x] Stable codes and identifiers.
- [x] Input immutability.
- [x] Processing integration, readiness blocking, durable diagnostics, artifact retention, and always-on log/event emission.

### Phase 2 exit criteria

- [x] LINK-001 through LINK-009 are verified — pure validator, both Book assembly integrations, durable readiness, artifact retention, and event/log emission are covered.
- [x] Validator output is suitable for logs, tests, and readiness reporting.

**Phase 2 qualification evidence:** `128 passed, 2 skipped, 1 warning` across the focused validator, repository, migration, sequence, API, and Book integration population. PostgreSQL `lp009` upgrade/current checks, zero-duplicate preflight, valid/blocked integrity smoke cases, and log-event persistence passed. The PostgreSQL server poller suite passes `12 passed` after its fixture explicitly drops the Alembic-created `v_document_health` view before dropping dependent tables.

## 8. Phase 3 — BookAssembler alignment

**Goal:** Prefer reliable LearningUnit structure while retaining deterministic fallback behavior.

### Tasks / todos

- [x] Add a configurable reliable unit-boundary analysis step before final Book segmentation.
- [x] Resolve `source_node_ids` to current canonical document nodes.
- [x] Verify coherent ordered spans and meaningful candidate coverage.
- [x] Detect competing unit ownership and parent/child hierarchy conflicts.
- [x] Use reliable unit hierarchy for chapter and lesson structure when available.
- [x] Use heading anchors for titles and supporting evidence, not to override reliable boundaries.
- [x] Split content at document-node boundaries when a page crosses unit boundaries.
- [x] Preserve original page numbers when creating multiple page slices from one source page.
- [x] Retain page-count fallback only when reliable unit structure is unavailable.
- [x] Retain current 4–6 page lesson and five-lesson chapter defaults.
- [x] Replace greedy raw-overlap-only matching with normalized coverage/order diagnostics.
- [x] Make the reliability floor explicit/configurable; no universal threshold is silently assumed.
- [x] Record overlap, order fallback, ambiguity, unresolved cases, and null mappings.
- [x] Keep module/course structure out of teachable lesson mapping; Phase 2 reports explicit module-only degraded mode.
- [x] Run the Phase 2 validator against assembled output through both existing Book assembly paths.

### Required tests

- [x] Reliable LearningUnit boundaries override conflicting headings.
- [x] Heading titles are preserved as supporting labels.
- [x] A page crossing a unit boundary produces correct page slices.
- [x] Cross-page lessons retain page numbers and order.
- [x] Mixed-quality headings.
- [x] Missing anchors with reliable units.
- [x] No reliable units with heuristic fallback.
- [x] Source-node overlap mapping.
- [x] Low-coverage incidental overlap does not become an unquestioned match.
- [x] Ambiguous competing units produce diagnostics.
- [x] Order fallback produces a warning.
- [x] Unmatched lessons retain content and expose null mappings.
- [x] Structural module/course omissions are not reported as teachable defects.

### Phase 3 exit criteria

- [x] BOOK-001 through BOOK-011 are verified.
- [x] Book output remains structurally compatible with existing consumers.
- [x] Validator diagnostics cover all mapping outcomes.

**Phase 3 qualification evidence:** The scoped Phase 3 population, Phase 2 regression tests, API compatibility tests, Book integration tests, and configured PostgreSQL server poller suite passed with `145 passed, 2 skipped, 1 warning`. No Phase 4 API expansion or Phase 5 full-qualification work was included.

## 9. Phase 4 — Study Plan read API

**Goal:** Expose stored learning metadata additively and deterministically.

### Tasks / todos

- [x] Add `learning_objectives: list[str]` to `LessonResponse`.
- [x] Add `prerequisites: list[UUID]` to `LessonResponse`.
- [x] Map domain values in `documents_read.py` without changing existing fields.
- [x] Serialize absent collections as `[]`.
- [x] Preserve stored objective and prerequisite order.
- [x] Ensure repository retrieval ordering is applied before route serialization and cached plans are ordered deterministically.
- [x] Confirm OpenAPI schema and existing consumer compatibility.
- [x] Update route documentation only where necessary; the existing description remains accurate.

### Required tests

- [x] Existing fields remain present.
- [x] Objectives are returned.
- [x] Prerequisites are returned with existing UUID representation.
- [x] Empty objectives serialize as `[]`.
- [x] Empty prerequisites serialize as `[]`.
- [x] Missing optional metadata does not fail the endpoint.
- [x] Lesson order is deterministic.
- [x] Missing-plan behavior remains compatible, including cached missing plans.

### Phase 4 exit criteria

- [x] API-001 through API-006 are verified.
- [x] No breaking response-field removal or type change occurs.

**Phase 4 qualification evidence:** `32 passed, 1 warning` in the API population, including additive response compatibility, ordered objectives/prerequisites, empty-array serialization, cached ordering, missing-plan behavior, and OpenAPI schema assertions. No Phase 5 full qualification was included.

## 10. Phase 5 — Sequence behavior regression and qualification

**Goal:** Verify that persistence, validation, Book changes, and API changes preserve existing sequence behavior.

### Tasks / todos

- [x] Reconfirm Study Plan remains separate from Book.
- [x] Reconfirm `LESSON`/`TOPIC` normal eligibility.
- [x] Reconfirm explicit degraded module-only behavior.
- [x] Reconfirm prerequisite topological ordering.
- [x] Reconfirm difficulty balancing and document-order tie-breaking.
- [x] Reconfirm cycle detection and reporting behavior.
- [x] Reconfirm milestone batch size four and minimum group size two baseline.
- [x] Reconfirm difficulty-based checkpoint selection.
- [x] Verify no prerequisite violation crosses milestone boundaries.
- [x] Verify plan/Book diagnostics do not mutate generated artifacts.
- [x] Run unit, integration, persistence, migration, and API test populations.
- [ ] Run repository-wide static checks and formatting — Ruff check and format pass across all requested roots; mypy remains blocked by pre-existing unrelated violations.
- [x] Run migration smoke checks and supported SQLite/PostgreSQL qualification separately where applicable.
- [x] Record actual commands, results, warnings, skips, and environment limitations.

### Phase 5 exit criteria

- [x] PLAN-001 through PLAN-008 are verified.
- [ ] All required acceptance criteria have evidence — repository-wide static quality gates remain blocked by pre-existing violations.
- [x] Any environment- or baseline-blocked qualification is explicitly reported, not marked passed.

**Phase 5 qualification evidence:** The full default suite passed with `1,817 passed, 6 skipped, 79 deselected, 14 warnings`. The configured PostgreSQL server population passed `12 passed`; Alembic reported `lp009 (head)` and duplicate preflight reported `duplicate_documents=0`. The static migration-chain check passed with head `lp009`; repository-wide Ruff check and format checks passed across `src`, `tests`, `scripts`, and `alembic.lp`; and `git diff --check` passed. The P1/P2 review regressions were fixed and the broader relevant population passed `137 passed, 2 skipped, 1 warning`. `mypy src` remains blocked by pre-existing unrelated typing and third-party-stub violations.

## 11. Cross-cutting documentation and rollout tasks

- [x] Update the requirements/design document to reflect resolved owner decisions.
- [x] Keep the owner decision document unchanged as the controlling product direction unless a new decision supersedes it.
- [x] Update API/schema documentation for objectives and prerequisites.
- [x] Document validator codes, severity, and readiness behavior.
- [x] Document migration preflight and duplicate-data policy.
- [x] Document the module-only degraded mode and its diagnostics.
- [x] Record backward-compatibility considerations for existing API consumers.
- [x] Add or update migration validation evidence.
- [x] Update the implementation plan status after each phase.
- [x] Update the recommendations ledger before implementing recommendations and reconcile statuses at closure.
- [ ] Do not commit or push without explicit owner approval for the relevant change set.

## 12. Dependencies and ordering

```text
Phase 0: inventory and contracts
    ├── Phase 1: persistence invariant
    ├── Phase 2: integrity validator
    └── Phase 4: API fields

Phase 2 validator
    └── Phase 3: BookAssembler alignment

Phases 1–4
    └── Phase 5: integrated qualification
```

Phases 1, 2, and 4 can proceed independently after Phase 0. Phase 3 depends on the validator contract so that boundary changes are observable. Phase 5 depends on all required core phases.

## 13. Closure gate

The work may be reported **COMPLETE** only when:

- [ ] Every original requirement is accounted for.
- [ ] Every applicable owner decision is implemented or explicitly documented as blocked.
- [ ] All persistence, validator, Book, sequence, and API tests execute successfully.
- [ ] Migration upgrade/head/smoke checks execute successfully.
- [ ] No duplicate current-plan invariant remains unresolved in the target environment.
- [ ] Diagnostics are structured, stable, and non-mutating.
- [ ] Documentation and evidence references are current.
- [ ] The recommendations ledger has no unaccounted-for task item.

If any actionable item remains, report **PARTIAL**, **BLOCKED**, or **DEFERRED** with the exact outstanding task and next action.

## 14. D4 — Minimal resource-neutral StudyPlan attachments (PROPOSED; owner confirmation pending)

This proposal is deliberately limited to the requested first slice. It does not create an LMS, a resource-readiness system, an external-media framework, a generalized selector language, or a teacher-authoring subsystem. Existing historical implementation/qualification records in §§1–13 are unchanged.

### Verified current boundary

- `StudyPlan` has ordered Lessons with `unit_id`, title, description, and order. The current Lesson is the plan occurrence of a LearningUnit, not a BookLesson.
- `StudyPlanRow.document_id` is the current compatibility/provenance anchor and current-plan key. `StudyPlanRepository.replace_for_document()` versions plans and `_semantic_fingerprint()` currently excludes materials.
- `LearningUnitIdentity` is document-scoped. Existing exact targets include immutable `CanonicalSourceSnapshotRow` and `BookRevision` identities.
- `StudyPlanResponse` is returned from `/documents/{doc_id}/study-plan` and exposes no attachment list or status. The route checks access to the anchor document only.
- Canonical source content supports typed Note, Paragraph, Exercise, and Figure nodes. No teacher-authored content endpoint was found.
- `BookReadinessAssessment` is Book-specific. No `StudyMaterialAttachment` exists.
- `DocumentRepository.delete_document_cascade()` deletes StudyPlan history, but source inspection found no production call site. It must not be used for reprocessing or retention while attachment history is required.

### Minimum proposed domain contract

Retain the existing StudyPlan and LearningUnit concepts and add one immutable `StudyMaterialAttachment` relation for each StudyPlanVersion/LearningUnit occurrence. A plan may attach material from multiple source documents/resources; one LearningUnit may have multiple attachments; an exact target may be reused across LearningUnits. Keep `StudyPlanRow.document_id` and the current lookup route as compatibility/provenance anchor for the initial slice.

| Attachment field | Minimum contract |
|---|---|
| Plan occurrence | Exact StudyPlan version and existing plan item/LearningUnit reference; not a BookLesson ID. |
| Target | One exact `CanonicalSourceSnapshot` or exact `BookRevision`; do not require D1's future LearningResource table. |
| Selection | Whole target, or a stable key/identity already supported by that exact revision: Book `stable_key` for a structure/content item, or canonical node UUID present in the exact source snapshot. No arbitrary ranges or universal selector syntax. |
| Order | Explicit order within the LearningUnit's attachment list. Add a role only if the product needs it; do not predefine a role taxonomy. |
| Provenance/access | Exact pinned revision identity and creating actor/system; check access to the target, not only the StudyPlan anchor. Initial access is same-owner only. |

**Initial materials:** complete Books via exact BookRevision; Book chapters/sections/excerpts via exact BookRevision plus stable structure/content key; PDFs/documents and worksheets via exact source snapshot, whole or selected canonical node; images/diagrams via a typed Figure node in that snapshot; teacher notes via `CanonicalDocument` typed Note/Paragraph content and an exact snapshot. Reuse existing canonical document identity, typed payloads, immutable snapshots, owner and processing provenance. Do not add media time ranges, external integrations, arbitrary page ranges, or a separate teacher-resource model in this slice.

Attachment changes, target revision changes, or teacher-note changes create a new StudyPlanVersion; source reprocessing cannot redirect an existing attachment. Add attachment meaning to `_semantic_fingerprint()`. Expose the current plan's status as read-only `published`, derived from the current-run/run-artifact selection; do not add a competing mutable status field or draft workflow. Preserve the existing Book-based StudyPlan/BookReadinessAssessment behavior. Attachment integrity is target existence, selector-in-target validation, immutable identity, and owner authorization only; it is not generalized readiness.

### Persistence, API, and security impact

Expected after approval: attachment child persistence under StudyPlan version and plan item; target-specific referential checks; attachment-aware semantic fingerprints; `Lesson`/StudyPlan domain projection; and attachment fields plus read-only derived `published` status in the current StudyPlan API response. The D4 learner presentation includes plan title/description, ordered LearningUnits, and associated materials; preserve existing milestones/checkpoints unchanged for compatibility. The learner can open an attached material through the existing document or Book presentation path. Existing StudyPlan IDs, document-keyed API, BookReadinessAssessment tuple, and legacy plans without attachments remain valid. No attachment is guessed/backfilled for an old plan.

For every attachment, validate the target snapshot/Book revision and selected node/key. Require the target's owning document to match the StudyPlan anchor's `owner_sub` for the first slice; reject absent/unknown owner or cross-owner target unless an existing authorization policy explicitly grants access. Do not treat BookShelf, course membership, or matching titles as access. `authorize_persisted_document_owner()` currently authorizes only the StudyPlan route's document; the implementation must add target-level checks before exposing attachment metadata or content.

### Owner decisions

Confirm: StudyPlans may span resources; multiple attachments per LearningUnit; resource reuse; the listed initial types; exact node selection for non-Book documents versus whole-only; reuse of canonical snapshots for teacher notes; all attachment edits produce a new StudyPlanVersion; status is derived from the run pointer; simple attachment ordering and whether role is needed; same-owner access; and keeping `document_id` as the compatibility/API anchor. No course owner/context, general ResourceRevision, cross-owner sharing, generic readiness, LMS, or teacher-authoring subsystem is proposed.

### D4 acceptance criteria / planned tests

1. StudyPlan exists and is served without a Book.
2. One LearningUnit attaches a Book section and teacher notes together.
3. One LearningUnit attaches multiple non-Book snapshots, including PDF/document, worksheet, and image/diagram material where canonical typed nodes exist.
4. The same exact target can be reused by multiple LearningUnits; each occurrence keeps its own explicit attachment order.
5. Book selection resolves by exact BookRevision and stable structure/content key; source selection resolves by exact snapshot and node UUID.
6. Invalid, stale, absent, foreign, or wrong-type target/selector references are rejected.
7. Teacher-note edits and source reprocessing preserve old target IDs; the updated attachment is in a new StudyPlanVersion.
8. Existing Book-based plans remain loadable without attachments; BookReadinessAssessment remains Book-specific.
9. Target-owner mismatch is rejected even when the plan anchor is authorized.
10. No ResourceReady, workflow assessment, media/external-resource framework, learning objectives/activities, enrollment/progress, adaptation, or comprehensive authoring feature is introduced.

**Status:** PROPOSED / NOT IMPLEMENTED / NOT TESTED. No D4 tests currently exist or are claimed executed. Production, ORM, migration, API behavior, and teacher authoring remain unauthorized until the owner confirms the D4 choices and grants separate implementation authorization.

## Owner scope correction — D4 minimal resource-neutral StudyPlan (2026-12-02)

**Precedence:** This owner-approved direction supersedes broader proposed StudyPlan/resource-management scope in earlier sections. Preserve earlier material as historical exploration, not current implementation authorization. Governing principle: **make StudyPlan resource-neutral, not feature-complete**.

Initial contract: StudyPlan has title, description, status, and ordered LearningUnits. Each LearningUnit has title, description, explicit sequence, and attached materials. A StudyMaterialAttachment identifies an exact target, whole-target reference or stable selection supported by existing source identity, and explicit order within the unit.

A unit may have multiple attachments; material may be reused across units. Materials may include Book/Book section or excerpt where supported, PDF/document, teacher notes, worksheet, image/diagram. Teacher notes use existing canonical document/snapshot ingestion. Do not create teacher-authoring infrastructure unless repository evidence proves the existing path cannot provide identity, revision, provenance, and access; seek owner approval before expanding.

Attachments pin an immutable source snapshot or exact BookRevision; reprocessing/editing cannot redirect historical references. Retain document_id as initial API/provenance anchor, not identity of every attachment. Initial access is same-owner only. Whole-target is default; stable existing source keys only where durable/verifiable. No generalized selector language or role taxonomy.

Learner view: plan title/description, ordered units with title/description, attached materials. Read-only status may derive from current published run/artifact pointer; no second mutable publication lifecycle. Target, pinned revision, selection, and order enter semantic fingerprint/version identity when attachments are implemented. Preserve existing Book-based plans.

Out of scope: generalized LMS, enrollment, progress, adaptive learning, mastery/competency, objectives, activity/assessment frameworks, AI sequencing, external-resource/media-library framework, generalized teacher authoring, generalized selectors, universal readiness, ResourceReady. BookReadinessAssessment remains Book-specific.

Repository baseline: StudyPlan persistence/API is document-keyed (StudyPlanRow.document_id, StudyPlanResponse.doc_id, view_study_plan(doc_id, ...)); semantic fingerprint has no attachment data. The approved attachment model/resource-neutral API does not yet exist.

**Authorization:** D4 architecture is approved. D4 production implementation, schema migration, and API changes are not authorized by this package. P2-05 and P2-12 are the only production implementation items authorized in D1–D6.
