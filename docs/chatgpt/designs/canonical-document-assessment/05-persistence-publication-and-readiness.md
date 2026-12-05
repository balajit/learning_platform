# Part 05 — Persistence, Run Artifacts, Readiness, and Publication

## 1. Stage responsibility

This part traces how transient extraction/layout/domain outputs become durable, run-scoped artifacts and how a completed run becomes current.

Core types:
- DocumentProcessRow, DocumentUnitRow, DocumentPageRow, UnitStageStatusRow;
- DocumentProcessingRunRow, DocumentCurrentRunRow, CanonicalSourceSnapshotRow, DocumentProcessingRunArtifactRow;
- LearningUnitIdentityRow, LearningUnitRow, DocumentProcessingRunUnitRow, LearningUnitLineageRow;
- AnnotationRow, ConceptRow, ConceptRelationshipRow, KnowledgeGraph rows;
- StudyPlanRow, LessonRow, MilestoneRow, CheckpointRow;
- BookRow, BookRevisionRow and revision child rows;
- BookReadinessAssessmentRow.

## 2. Page-processing durability

The pagewise worker persists division plans and page signals before full page processing. The queued runner persists each page's layout and extraction evidence in DocumentPageRow.nodes_json under separate envelope keys.

DocumentUnitRow and UnitStageStatusRow provide per-unit lifecycle and retry state. The runner commits unit work independently and can reload completed unit layouts. This is operational durability; it is distinct from the immutable canonical source snapshot created during attachment.

## 3. Canonical source snapshot

During attachment:
1. DocumentRepository.stage_source_snapshot() verifies the CanonicalDocument exists and the ProcessingRun belongs to the same document.
2. It serializes DocumentMetadata and DocumentNodes.
3. It computes a deterministic digest over source, source type, title, metadata and nodes.
4. It appends one CanonicalSourceSnapshotRow for the document/run.
5. Replaying the same payload returns the existing snapshot; changing payload or archive identity for the same run raises an error.

The canonical snapshot is immutable run history. The long-lived CanonicalDocument row is the stable document identity; it is not the same thing as a particular run's canonical content.

The page evidence archive is separately persisted and referenced by ExtractionBinding and CanonicalSourceSnapshotRow.source_archive_id. Do not confuse the archive ID with the canonical snapshot ID.

## 4. Run artifact selection

_stage_pagewise_run() stages the canonical source snapshot and initially selects it in DocumentProcessingRunArtifactRow. It then persists LearningUnit versions and the exact run-unit selection. The StudyPlanRepository later adds the StudyPlan version to the same run artifact. Book readiness later seals the artifact with the Book identity and BookRevision.

This staged selection order is deliberate:
- source snapshot is selected first;
- downstream derived artifacts are added as they are persisted;
- after readiness assessment, artifact selection is frozen;
- the ProcessingRun publication operation requires the exact selected artifact tuple.

The artifact is the run's authoritative output manifest. Avoid creating independent current pointers for each derived domain.

## 5. LearningUnit persistence

LearningUnitRepository persists:
- stable logical identity rows;
- immutable LearningUnit version rows;
- exact DocumentProcessingRunUnitRow selection for each logical identity in the run;
- evidence-backed lineage rows.

The repository validates document/run ownership, version uniqueness, identity collisions, same-run parent versions, lineage endpoints and exact replay. It flushes but leaves commit ownership with the caller.

This is an existing, substantial versioning boundary. Do not copy the feature branch's DocumentRevision model or add a competing revision pointer.

## 6. StudyPlan persistence

StudyPlanRepository computes a semantic fingerprint. It reuses an equivalent historical plan or appends a new StudyPlanRow and child rows. When a ProcessingRun is supplied, it validates run/document ownership and source snapshot existence, then selects the exact StudyPlan version in the run artifact.

StudyPlanRow.is_current is a compatibility marker. Current reads join DocumentCurrentRunRow to the run artifact and selected StudyPlan version. The run pointer/artifact are authoritative.

LessonRow.unit_id points to LearningUnitIdentityRow. The exact LearningUnit version is selected by DocumentProcessingRunUnitRow for that run. This indirect linkage must be retained or deliberately strengthened only after all consumers are traced.

## 7. Book persistence and readiness

BookRepository.save_revision():
- locks the stable document/Book row;
- creates the Book row if absent;
- reuses an identical revision fingerprint;
- otherwise appends BookRevisionRow and normalized structure/content/candidate/disposition/mapping rows;
- does not publish the revision as current.

validate_and_record_book_study_plan() verifies the exact ProcessingRun artifact, source snapshot digest, raw source digest, archive identity, pipeline completeness, and selected StudyPlan version. It persists/reuses the Book revision, seals the run artifact with Book ID and revision ID, and creates/reuses a BookReadinessAssessment for that exact Book revision and StudyPlan version.

The readiness assessment is a separate immutable evaluation. Assembly does not equal learning readiness. Publication does not equal editorial approval.

## 8. Publication authority

The existing ProcessingRun lifecycle owns publication:
- run transitions queued → running → completed;
- publish_run() requires completed status and an exact selected artifact;
- expected_current_run_id is compared to the document's current pointer;
- a stale completed run is superseded instead of overwriting a newer publication;
- a successful compare-and-swap advances DocumentCurrentRunRow;
- Book and StudyPlan current flags are synchronized as compatibility markers.

Current Book and StudyPlan reads resolve through the published run pointer and its artifact. Do not add separate BookCurrentRevision, StudyPlanCurrentVersion, or ObjectiveCurrentVersion authorities.

The run pointer is the single publication authority for the run's selected source snapshot and downstream outputs.

## 9. Transaction boundaries

The repositories generally flush but do not commit. The caller-owned transaction coordinates:
- canonical snapshot;
- LearningUnit versions, selections and lineage;
- annotations and Concepts;
- graph;
- StudyPlan version and artifact selection;
- Book revision;
- readiness assessment;
- final ProcessingRun completion/publication.

This should remain explicit in the new architecture. A failure before commit must not leave a partially selected artifact or published pointer. A stale publication must not change current Book/StudyPlan visibility.

## 10. Confirmed risks and design constraints

1. Page durability and run artifact durability are separate. Page rows may be complete while canonical attachment has not happened. Terminal run outcome must make that distinction clear.
2. Empty versus not-run is important. Pagewise currently writes empty annotations and concepts. The pipeline outcome should distinguish a completed empty extraction from a stage that did not execute.
3. Indirect LearningUnit version references exist. Lesson and Book mapping use logical IDs while the run-unit selection resolves exact versions. This is coherent only if consumers always use the same run context.
4. Canonical source snapshots are durable. Changing CanonicalDocument internals requires schema/serialization compatibility or an explicit snapshot migration/reconstruction policy, even though the canonical model is not directly exposed as a public API.
5. Archive sidecar lifecycle needs operational ownership. The archive file is referenced by ID/path, while canonical snapshot and artifact are database rows. Retention, backup, integrity verification, and orphan cleanup need explicit policy.
6. Book readiness has exact source and plan checks. New canonical/evidence fields must be included in snapshot digest and revision fingerprint rules where they affect output.
7. Current markers are not authorities. Never infer current state from is_current alone when the run pointer/artifact is available.

## 11. Validation evidence required

- Migration and ORM constraints preserve document/run/snapshot/artifact ownership.
- Same-run version and lineage constraints are tested on supported databases.
- Artifact selection is idempotent and freezes after completion/readiness.
- Injected failures at each persistence boundary roll back the entire caller-owned transaction.
- Concurrent runs from the same expected current run cannot both publish.
- Historical Book and StudyPlan reads resolve exact artifact-selected versions.
- Snapshot digest and archive ID mismatch block readiness.
- Pagewise incomplete-unit failures withhold attachment/publication as designed.
- Sidecar archive missing/corrupt/mismatched behavior is explicit and observable.

No tests were executed as part of this assessment.


## 12. Resource publication branch — deferred learning/knowledge dependencies

The PDF runner also supports Resource-owned processing. attach_resource() uses the same capture, layout, canonical projection, archive and source-snapshot work but does not assemble a Book. It delegates publication to ResourceSnapshotPublicationService.

The current Resource publication validator requires:
- complete page/unit evidence and exact run-selected LearningUnit versions;
- a persisted KnowledgeGraph with nodes;
- a selected StudyPlan with lessons resolving to the run's selected LearningUnit identities and graph unit nodes;
- a canonical source snapshot with archive identity and source integrity;
- run detail declaring source snapshot, learning units, annotations, concepts, knowledge graph and study plan artifacts complete.

This is a material current coupling: even a Resource operation with no Book currently depends on learning-domain, graph and StudyPlan artifacts. The future knowledge-management and learning-intelligence designs must revisit this contract before any of those outputs can be removed or made optional.

This assessment records the dependency only. It does not preserve the old pipeline orchestration, define replacement Resource publication prerequisites, or authorize a change to Resource behavior.
