# Book and Study Plan — Owner Decisions for Luna

**Status:** Recommended decisions for implementation planning  
**Basis:** `docs/chatgpt/ideas/book_studyplan_discussion.md`, `docs/chatgpt/designs/book_studyplan_requirements_design.md`, and inspection of the current `main` branch.  
**Audience:** Luna / implementation agent

## Direction

Use these decisions as the working product/architecture direction. They resolve the seven questions raised during design review. If current code or tests reveal a contradiction, report it before changing behavior; do not silently reinterpret these decisions.

## 1. Eligible LearningUnit types

**Decision**
- `LESSON` and `TOPIC` are the normal teachable units and are expected to have a corresponding Book lesson and Study Plan lesson.
- `MODULE` and `COURSE` are structural by default: they organize the hierarchy and normally map to Book chapters, not Study Plan lessons.
- Do not add a `MODULE` or `COURSE` to the Study Plan merely because a lower-level unit is missing.

**Fallback**
- Preserve the existing module-only sequencing fallback only as an explicit degraded mode for documents that genuinely contain no `LESSON` or `TOPIC` units.
- Before using that fallback, verify that the module is content-bearing (for example, it has meaningful source-node/content references) and has no eligible teachable descendants.
- If this fallback is used, represent and report it explicitly. Do not silently treat the module as an ordinary lesson or fail the strict one-to-one `LESSON`/`TOPIC` integrity rule.
- A `COURSE` unit is not eligible by default, even if it has content. Any future exception requires an explicit product rule and tests.

**Rationale:** The current LearningUnit hierarchy is `COURSE → MODULE → LESSON → TOPIC`; Book chapter mapping already targets COURSE/MODULE and Book lesson mapping targets LESSON/TOPIC. This keeps the two structures aligned without conflating structural containers with learning activities.

## 2. Heading / LearningUnit boundary conflicts

**Decision**
- A reliable LearningUnit boundary takes precedence over a heading-derived boundary.
- Headings remain valuable for titles, labels, and supporting evidence, but a heading alone must not override a reliable unit boundary.
- Split content at document-node boundaries where a page crosses a unit boundary. Preserve original page numbers; a source page may therefore contribute page slices to more than one Book lesson if needed.
- Never assign an entire ambiguous page or segment to the unit with the largest raw overlap as an unquestioned fact. If the boundary cannot be resolved confidently, preserve content and emit an unresolved/ambiguous mapping diagnostic.

**Reliability criteria**
Treat a LearningUnit boundary as reliable only when evidence is coherent:
1. Its `source_node_ids` resolve to nodes in the current canonical document.
2. The referenced nodes form a coherent, ordered span or coherent set of spans in document reading order.
3. Coverage is meaningful relative to the candidate Book segment; a single incidental matching node is not sufficient.
4. Competing units do not claim the same nodes in a way that makes assignment ambiguous.
5. Parent/child hierarchy and sibling order do not contradict the proposed chapter/lesson placement.

Use normalized overlap/coverage and ordering diagnostics rather than the current greedy raw intersection count alone. Do not invent a universal numeric threshold without testing representative documents; make thresholds explicit/configurable if needed.

**Resolution order**
1. Reliable LearningUnit source-node membership and hierarchy.
2. Usable heading anchors as supporting structure/title evidence.
3. Deterministic page-count heuristic only where reliable unit structure is unavailable.
4. Order-based unit association only as a low-confidence fallback, always reported as a warning.

For unresolved cases, do not guess. Emit diagnostics with document ID, unit IDs, node/page ranges, candidate assignments, and reason. Whether a particular unresolved case blocks finalization follows the severity policy below.

## 3. Existing duplicate Study Plans

**Decision**
- The project is in active development; preserving or migrating disposable development Study Plan rows is not a release requirement.
- For local/dev databases, it is acceptable to reset the affected development data or database and reprocess documents after the invariant is implemented.
- Do not write a complicated archival/version-retention migration solely to preserve temporary development duplicates.
- The long-term invariant is one current Study Plan per document, enforced by a unique constraint on `lp_study_plans.document_id`.

If a shared/staging/production-like database with valuable data is encountered, stop and report the duplicates before applying the unique constraint. Do not arbitrarily choose the first row or delete records. Obtain an explicit cleanup decision for that environment. Historical plan retention is a separate future feature requiring explicit version/current semantics.

## 4. Validation severity and processing behavior

Use structured diagnostics with stable codes and severity. Keep validation distinct from mutation.

| Condition | Severity | Behavior |
|---|---|---|
| Eligible LESSON/TOPIC has no Book lesson mapping | Error | Mark Book/Plan consistency invalid; do not silently publish as valid |
| Eligible LESSON/TOPIC has no Study Plan lesson | Error | Mark consistency invalid |
| Study Plan lesson points to a unit not represented by an eligible Book lesson | Error | Mark consistency invalid |
| Duplicate mapping of an eligible unit | Error | Require correction; do not choose one silently |
| Ambiguous source-node mapping for an eligible unit | Error | Leave unresolved and report candidates |
| Structural COURSE/MODULE omitted from Study Plan | Informational | Expected by default |
| Structural unit omitted from Book chapter mapping | Informational or warning when chapter representation was expected | Do not treat as a missing teachable lesson |
| Order-based fallback association | Warning | Continue, but expose low confidence |
| Null Book lesson unit_id for a lesson expected to map | Error | Consistency invalid |
| Null/unmatched mapping for non-eligible structural content | Informational or warning | Preserve content and report |

**Processing policy:** An integrity error should prevent the result from being labelled fully consistent/ready for learner-facing use. It should not necessarily abort all document processing or discard the generated Book, source content, and diagnostics. Keep the artifacts available for inspection and make the invalid state explicit. Only fail the pipeline stage outright when downstream operations cannot safely proceed.

## 5. API empty-value convention

**Decision:** Serialize absent `learning_objectives` and `prerequisites` as empty arrays (`[]`), never `null`.

- This matches the domain model's list defaults and the API schema's use of `Field(default_factory=list)`.
- It gives clients a stable collection contract and avoids null checks.
- Preserve stored order.
- Prerequisites should serialize using the existing UUID representation.
- Reserve `null` for genuinely optional scalar/object fields, not absent collections.

## 6. Persistence ownership

**Decision:** The StudyPlanRepository owns the semantic invariant that saving a plan for a document replaces that document's current plan.

Prefer an explicit method name such as `replace_for_document(plan, document_id)`; if retaining `save_plan`, its documented behavior must clearly be replacement/upsert rather than append.

Repository responsibilities:
1. Replace the existing plan for the document.
2. Ensure all associated lessons, milestones, and checkpoints are replaced consistently.
3. Flush in the caller's transaction.
4. Never leave multiple current plans or orphaned child rows.

Transaction ownership:
- The repository must not independently commit the session.
- The surrounding Unit of Work / request or pipeline transaction owns commit and rollback.
- A failure during any parent/child write must roll back the entire replacement.
- Add tests for repeated saves, injected child-write failure, rollback, and retrieval.

This prevents direct repository callers from bypassing the invariant while preserving transaction composition at the application boundary.

## 7. Schema initialization and upgrades

**Decision:** Continue using the existing Alembic-based migration mechanism. Do not introduce a second migration framework.

**Repository evidence:** Current `main` contains:
- `alembic.lp.ini`
- `alembic.lp/env.py`
- `alembic.lp/versions/lp001_...` through `lp007_...`
- a separate `alembic_version_lp` version table
- accepted `docs/adr/ADR-0002-persistence-and-schema-governance.md`, which explicitly standardizes Alembic revisions and migration validation.

**Requirements**
- Add schema changes as new forward Alembic revisions in the LP migration chain.
- Keep SQLAlchemy ORM models and migration revisions aligned.
- Use controlled database initialization/upgrade commands that apply migrations to head; do not rely on ad-hoc `create_all` behavior as the long-term schema upgrade mechanism.
- Keep migration validation/smoke checks as part of the workflow.
- Development databases may be reset when data is disposable; shared or valuable environments require a deliberate migration/cleanup plan.
- Before adding the unique constraint, verify the target environment's duplicate count. For disposable local data, reset/reprocess. For valuable data, stop for owner-approved reconciliation.

## Implementation guidance for Luna

1. Update the requirements/design document to reflect these decisions and remove them from unresolved owner questions.
2. Inspect current sequence-builder behavior and tests, especially module-only fallback, before changing eligibility.
3. Implement diagnostics before changing Book segmentation so boundary changes are observable.
4. Design matching around source-node membership, coverage, hierarchy, and reading order; avoid greedy raw-overlap-only matching.
5. Implement repository-level replacement without committing inside the repository.
6. Add an Alembic LP revision for the unique document constraint and any required schema changes.
7. Extend API schema and route with objectives/prerequisites using empty arrays.
8. Add unit, integration, persistence, migration, and API tests.
9. Report any mismatch between these decisions and current architecture before coding; do not invent product exceptions.

## Current repository references

- [LearningUnit model](../../../../src/learning_platform/models/learning_unit.py)
- [Book model](../../../../src/learning_platform/models/book.py)
- [BookAssembler](../../../../src/learning_platform/stages/book_assembler/assembler.py)
- [Study Plan repository](../../../../src/learning_platform/infrastructure/persistence/repositories/sequence.py)
- [Study Plan ORM model](../../../../src/learning_platform/infrastructure/persistence/models/sequence.py)
- [Study Plan API schemas](../../../../src/learning_platform/api/schemas.py)
- [Study Plan read route](../../../../src/learning_platform/api/routes/documents_read.py)
- [LP Alembic configuration](../../../../alembic.lp.ini)
- [Schema governance ADR](../../../adr/ADR-0002-persistence-and-schema-governance.md)

## Owner direction addendum — Book redesign (2026-12-01)

The owner authorizes redesigning the semantic Book domain, confirms one external platform consumer, authorizes the PostgreSQL Docker instance for server-test work, and states that legacy Book data does not need migration. StudyPlan remains an independent structure. The new Book domain must not use a physical page or StudyPlan lesson as Book identity; its target contract is recorded in [`../designs/canonical-book-domain-and-assembly-architecture.md` §13](../designs/canonical-book-domain-and-assembly-architecture.md).

For Book learning readiness, order-only matching is diagnostic/display evidence at most and never authoritative or sufficient for readiness. This narrows the earlier warning-only fallback rule; the old decision remains historical evidence and continues to govern the prior Phase 5 result only.

Server tests must use an isolated database in the authorized Docker instance. The populated `learning_platform_testing` database is not the Book redesign test target and was left untouched. No production/shared database migration, deployment, commit, or push is approved by this addendum.

## Owner direction addendum — append-only full reprocessing (2026-12-01)

This addendum supersedes §3's “plan history is a future feature” boundary and any prior permission to delete/reset StudyPlan, LearningUnit, or agent history during full reprocessing. Full reprocessing is append-only with respect to processing runs, LearningUnit identities/lineage, StudyPlan versions, readiness assessments, and agent executions. It creates a new immutable processing-run identity; it never deletes or mutates historical StudyPlan versions or assessments. Historical StudyPlan references retain their original LearningUnit identity/version, and replacement, split, merge, or removal must be represented by explicit lineage rather than order/title inference. A new StudyPlan version is required for content, membership, or semantically significant order changes.

Readiness is reevaluated for the exact new current ProcessingRun, BookRevision, and StudyPlan version. Because semantic Book/StudyPlan artifacts may be reused across runs, include `processing_run_id` in new assessment identity in addition to the original revision, plan, unit-set digest, and rules fields. A historical READY assessment cannot authorize work for another run, revision, or plan. Historical assessments preserve their original run (where known), revision, plan version, unit-set digest, and rules identity; historical agent executions retain their pinned artifact identities. Historical records remain queryable and referentially valid after LearningUnits cease to be current. Current-run/version selection and publication must be explicit and atomic so failure or concurrency cannot expose partial state. Do not introduce cascade deletion or cleanup of historical learning artifacts as part of reprocessing.

Required qualification covers unchanged and changed-unit reprocessing; explicit replacement/split/merge/removal lineage; historical StudyPlan and assessment retrieval; rejection of old READY tuples; failure rollback preserving the previous current version; concurrent reprocessing and duplicate-publication arbitration; and historical referential integrity. Inspect the existing contracts and document schema/FK, migration, retention, and concurrency design before implementation. This addendum authorizes the in-repository implementation and isolated forward migrations only; it does not authorize production/shared migration, deployment, commit, or push.
