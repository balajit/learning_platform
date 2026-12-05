# Learning Objective Object Model — Design v1.0

**Date:** 2026-12-05  
**Target:** `intg/main_with_content_model`  
**Status:** Owner-approved design direction; implementation authorization remains pending pipeline integration verification and a separate implementation approval.  
**Owner decision:** Design direction approved on 2026-12-05. This approval does not authorize implementation.
**Implementation status:** Not implemented. No repository files, migrations, or runtime behavior changed.

## 1. Decision summary

Introduce first-class, run-versioned Learning Objectives using the smallest model that preserves identity, provenance, and publication correctness:

1. One new `LearningObjectiveVersion` entity/table. Its `id` identifies an immutable version; its `objective_id` identifies the logical objective across runs.
2. One `LearningUnitObjective` association table linking exact LearningUnit versions to exact Objective versions.
3. Reuse existing `ObjectiveAnnotation` / `AnnotationRow` as extraction evidence. Do not create a separate objective-source-evidence table in this increment.
4. Reuse `DocumentProcessingRunRow.expected_current_run_id` to define the predecessor run and `DocumentCurrentRunRow` to define published visibility.
5. Do not add an objective identity table, lineage table, run-selection table, or objective publication pointer.

This is an additive object-model increment. It does not replace the existing document, processing-run, source-snapshot, LearningUnit, Concept, Book, or StudyPlan models.

## 2. Verified current-state facts

The target branch currently has:

- `ObjectiveAnnotation` with `objective_text`, `node_id`, `confidence`, `detector`, and metadata (`src/learning_platform/models/annotation.py`).
- `AnnotationRow` with run-scoped storage identity, `semantic_id`, `node_id`, `confidence`, `detector`, and payload. `AnnotationRepository` persists annotations append-only and reads the current published run by `DocumentCurrentRunRow` (`infrastructure/persistence/models/annotation.py`, `repositories/annotation.py`).
- `LearningUnit.learning_objectives: list[str]` and `LearningUnitRow.learning_objectives` JSON storage (`models/learning_unit.py`, `infrastructure/persistence/models/learning_unit.py`).
- `LearningUnitRow.id` as version/storage ID, `identity_id` as logical identity, `processing_run_id` as run ownership, and same-run parent-version FK.
- `DocumentProcessingRunRow.expected_current_run_id`, set when a run is created from the current published pointer.
- `CanonicalSourceSnapshotRow`, scoped to a document and processing run, with canonical nodes retained in `nodes_json`.
- `DocumentProcessingRunArtifactRow`, which selects the run's canonical source snapshot and downstream artifacts.
- `ProcessingRunRepository.publish_run`, which requires a completed run and selected artifact, checks `expected_current_run_id`, supersedes stale runs, and atomically advances `DocumentCurrentRunRow` in the caller-owned transaction.
- LP Alembic chain `alembic.lp`, current head `lp033`; the next additive revision is expected to be `lp034` after confirming the branch head immediately before implementation.

## 3. Domain model

### 3.1 LearningObjectiveVersion

Proposed fields:

| Field | Meaning |
|---|---|
| `id` | Immutable version/storage UUID |
| `objective_id` | Stable logical objective UUID across processing runs |
| `document_id` | Owning document |
| `processing_run_id` | Run that produced this version |
| `source_annotation_id` | Domain annotation semantic ID, resolved by the repository to the run-specific `AnnotationRow.id` |
| `source_snapshot_id` | Exact canonical source snapshot used for extraction |
| `statement` | Required, non-empty outcome statement |
| `description` | Optional elaboration |
| `action_verb` | Optional normalized action verb |
| `taxonomy_level` | Optional taxonomy classification |
| `success_criterion` | Optional criterion; structured JSON only if a concrete schema is agreed |
| `origin` | Initially `pipeline`; reserve `author` / `imported` only if required by current requirements |
| `predecessor_version_id` | Nullable version ID from the expected current published run |
| `change_type` | `created`, `unchanged`, `revised`, or `unresolved` |
| `change_evidence` | Optional structured explanation for continuity/revision decision |
| `created_at` | Persistence timestamp |

`objective_id` is a logical identifier scoped to its document and carried by each version row; it is not a text hash. No `LearningObjectiveIdentityRow` is required for the first increment. If an objective disappears from a published run and later reappears, v1 treats it as a new identity unless an explicit continuity policy is added; removal/resurrection lineage is deferred.

### 3.2 Identity decision contract

The repository must not infer semantic identity from statement text, title, array position, or UUID collision behavior. The upstream objective-resolution step supplies an explicit decision for each candidate:

- `created`: allocate a new logical `objective_id`; no predecessor.
- `unchanged`: reuse the predecessor's `objective_id`, reference its version, and provide evidence.
- `revised`: reuse the predecessor's `objective_id`, reference its version, and provide evidence.
- `unresolved`: allocate a distinct provisional logical ID and preserve the unresolved decision; do not merge it with another objective.

For v1, exact normalized statement equality may support an automatic `unchanged` proposal, but it is not sufficient to authorize a `revised` match. Revised continuity requires an explicit upstream decision with evidence. Ambiguous candidates remain separate/unresolved; they are never silently merged.

The repository validates and persists the supplied decision. It does not make the decision.

### 3.3 LearningUnitObjective

A normalized association between a LearningUnit version and an Objective version:

| Field | Meaning |
|---|---|
| `learning_unit_version_id` | Exact LearningUnit version row ID |
| `objective_version_id` | Exact Objective version row ID |
| `processing_run_id` | Shared owning run |
| `display_order` | Stable order within the LearningUnit |

No `association_role` is introduced until primary/supporting semantics are defined by an actual consumer.

## 4. Persistence constraints

### 4.1 Objective version row

The new `lp_learning_objective_versions` table should enforce:

- FK `(document_id, processing_run_id)` to the processing run's document ownership.
- FK `(processing_run_id, source_snapshot_id)` to the exact source snapshot in that run.
- FK `(source_annotation_row_id, processing_run_id)` to the run-specific `lp_annotations(id, processing_run_id)` row. The repository resolves `source_annotation_id` (semantic ID) to this storage row and requires annotation type `objective`.
- Unique `(document_id, objective_id, processing_run_id)` — at most one version of a logical objective per run.
- Composite self-FK `(document_id, objective_id, predecessor_version_id)` to `(document_id, objective_id, id)` — predecessor must be the same logical objective and document.
- Check constraints coupling `change_type` and predecessor presence: `created` / `unresolved` have no predecessor; `unchanged` / `revised` require one.
- Non-empty normalized statement.
- Unique root version per `(document_id, objective_id)` using a partial unique index where `predecessor_version_id IS NULL`, if supported consistently by the project's SQLite and PostgreSQL targets.

The repository additionally requires a non-null predecessor to belong to `run.expected_current_run_id`. Do not use wall-clock timestamps or `run_sequence` as the predecessor authority. The expected-current-run relationship is the concurrency-safe branch point already captured when the run is created.

### 4.2 LearningUnitObjective association

The new `lp_learning_unit_objective` table should enforce:

- FK `(learning_unit_version_id, processing_run_id)` to `lp_learning_units(id, processing_run_id)`.
- FK `(objective_version_id, processing_run_id)` to `lp_learning_objective_versions(id, processing_run_id)`.
- Unique `(learning_unit_version_id, objective_version_id)`.
- Unique `(learning_unit_version_id, display_order)`.
- Non-negative `display_order`.

Because both endpoints are constrained to the same processing run, and each endpoint is itself constrained to that run's document, cross-document associations are rejected without adding a separate document column to the association.

An objective may have zero or more LearningUnit associations. A LearningUnit may have zero or more objective associations. Every association is version-to-version, not logical-identity-to-logical-identity.

## 5. Source provenance

Each v1 Objective version maps to one persisted `ObjectiveAnnotation` from the same processing run. The annotation already carries the source node, detector, confidence, and annotation payload. The Objective row references the run-specific annotation storage row and exact source snapshot; the repository verifies:

1. the annotation belongs to the same document and processing run;
2. the annotation type is `objective`;
3. the annotation's `node_id` exists in the referenced snapshot's canonical `nodes_json`;
4. the referenced snapshot is the snapshot selected for that run's processing artifact.

This avoids duplicating detector evidence or adding a third evidence table. V1 intentionally supports one source annotation per Objective version. Combining multiple annotation nodes into one objective is deferred; if that becomes a real requirement, add a normalized evidence association rather than a JSON list.

The artifact snapshot must be selected before Objective persistence. The pipeline may stage `DocumentProcessingRunArtifactRow` with the source snapshot first and fill Book/StudyPlan selections later; this matches the repository's staged artifact-selection contract. Before implementation, verify the actual pipeline call order and adjust only that order if necessary.

## 6. Lifecycle and publication

- Objective versions are written only while the owning run is `queued` or `running`.
- Replays of an identical `(document_id, objective_id, processing_run_id)` payload are idempotent; conflicting replay payloads fail.
- Completed, failed, published, and superseded runs cannot receive new objective versions or associations.
- Objective versions are immutable after insertion. A changed statement creates a new version in a later run.
- No objective-specific current pointer is added.
- The current objective set for a document is obtained by joining Objective versions to `DocumentCurrentRunRow.processing_run_id`.
- Failed and superseded candidate runs remain historical and are not current.
- Processing-run publication makes a run's objective versions current; it does **not** constitute editorial approval or learner-readiness approval.
- No objective review/approval workflow is introduced in v1. Learner-facing consumption of the new normalized model remains out of scope until its review policy is separately designed.

## 7. Compatibility with LearningUnit.learning_objectives

Keep the existing JSON field and public domain list during this increment. For objective-aware runs:

- normalized `LearningObjectiveVersion` + `LearningUnitObjective` is the structured representation;
- the existing `learning_objectives` list remains a compatibility projection;
- write both in the same caller-owned transaction, deriving the JSON list from the ordered association statements;
- add a consistency test proving the projection equals the normalized associations;
- legacy runs without normalized Objective rows continue to read the existing JSON value.

Do not drop, backfill, reinterpret, or make the old JSON column nullable as part of this increment.

## 8. Pipeline and repository integration

The intended write order is:

1. Create processing run; capture its `expected_current_run_id`.
2. Create immutable canonical source snapshot.
3. Stage the run artifact selection with that source snapshot.
4. Persist ObjectiveAnnotations using the existing `AnnotationRepository`.
5. Build and explicitly resolve Objective candidates against the expected current published run.
6. Persist LearningUnit versions using the existing `LearningUnitRepository`.
7. Persist Objective versions and exact LearningUnit associations using a new `ObjectiveRepository` in the same transaction.
8. Derive/update the legacy LearningUnit objective-string projection in that same transaction.
9. Complete the run and use the existing artifact-selection freeze and publication workflow.

The new repository must validate the run/document/snapshot/annotation/unit ownership, predecessor policy, unique ordering, idempotent replay, and immutable-write behavior. It must not create identities implicitly.

Before implementation, trace the real pipeline orchestration and confirm the ordering above is feasible. If current order differs, the smallest necessary orchestration change must be specified in the implementation plan.

## 9. Migration and package boundary

Expected additive migration: `alembic.lp/versions/lp034_learning_objectives.py`, with `down_revision = "lp033"` after rechecking the current head.

Expected code additions/changes:

- `src/learning_platform/models/objective.py` — domain Objective version and explicit identity decision types.
- `src/learning_platform/models/__init__.py` — public exports.
- `src/learning_platform/infrastructure/persistence/models/objective.py` — Objective and association ORM rows.
- `src/learning_platform/infrastructure/persistence/models/__init__.py` — ORM exports.
- `src/learning_platform/infrastructure/persistence/repositories/objective.py` — persistence and validation.
- `src/learning_platform/infrastructure/persistence/repositories/__init__.py` — repository export.
- Narrow pipeline integration at the verified ObjectiveAnnotation/LearningUnit orchestration seam.
- Focused migration, repository, domain, and pipeline tests.

No feature-branch migration IDs or `DocumentRevisionRow` / `active_revision_id` architecture are to be copied.

## 10. Explicit exclusions

- Separate objective identity table.
- Separate objective lineage table.
- Separate run-objective selection table.
- Separate objective publication pointer.
- Multi-annotation evidence association.
- Split/merge lineage.
- Editorial review/approval workflow and learner-facing Objective API.
- LearningUnit hierarchy/prerequisite/source-node redesign.
- Concept association redesign.
- Book, StudyPlan, course, or authorization changes.

## 11. Acceptance criteria

1. Migration upgrades from lp033 on SQLite and PostgreSQL and creates only the two new tables/indexes/constraints.
2. Domain validation rejects missing statement, invalid change-type/predecessor combinations, duplicate IDs, and malformed identity decisions.
3. Repository rejects cross-document/run snapshot, annotation, predecessor, and LearningUnit references.
4. Repository rejects predecessor versions not belonging to `expected_current_run_id`.
5. New objectives persist with a caller-supplied new logical ID; unchanged/revised objectives retain only explicitly supplied IDs.
6. Ambiguous/unresolved candidates are not merged.
7. Replaying identical input is idempotent; conflicting replay fails without destructive replacement.
8. Multiple concurrent candidate runs may persist independently; only a run whose expected predecessor is still current can publish.
9. Published Objective reads follow `DocumentCurrentRunRow`; failed and superseded runs are excluded.
10. Objective publication does not set editorial approval or change learner-facing approval semantics.
11. LearningUnit associations enforce same-run version endpoints, uniqueness, and deterministic order.
12. Legacy JSON projection matches normalized association statements for new objective-aware runs; old runs remain readable.
13. Invalid Objective persistence rolls back Objective rows, associations, and compatibility projection atomically.
14. Existing Annotation, LearningUnit, processing-run, Book, and StudyPlan regression tests pass.

## 12. Approval boundary

The owner approved this design direction on 2026-12-05, including the one-source-annotation-per-objective v1 boundary. This authorizes completion of the pipeline integration investigation and preparation of a bounded implementation plan. It does not authorize implementation; implementation requires separate explicit owner approval.