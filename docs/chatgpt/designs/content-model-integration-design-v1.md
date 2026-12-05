# Content Model Integration Design v1.0 — Adopt selected `lp_content_model` capabilities on `intg`

**Date:** 2026-12-05  
**Status:** Proposed canonical design; requires owner approval before implementation.  
**Target:** `intg/main_with_content_model`  
**Baseline:** `main` at `cc5cd26ed70ff31c24036f0b66110ea27b93a4ec`  
**Source material:** `feat/lp_content_model` requirements, technical architecture, gap analysis and implementation plan; current `main` source; Book/StudyPlan owner decisions and design.  
**Implementation status:** Not implemented. This document changes no runtime behavior.

## 1. Purpose and decision summary

This design defines how selected entities from `feat/lp_content_model` should be incorporated without replacing the target branch's existing processing and versioning architecture.

**Decisions**
1. Adopt Learning Objectives as first-class, addressable content.
2. Adopt explicit LearningUnit prerequisite edges and normalized source provenance.
3. Adopt normalized Concept-to-LearningUnit and Concept-to-source associations.
4. Preserve current LearningUnit stable identity/run-version/lineage and Concept semantic identity/run-scoped persistence.
5. Preserve Book as presentation and StudyPlan as sequence projections.
6. Do not adopt feature DocumentRevision or feature Course/auth persistence changes.
7. Defer LearningActivity to a separate design and approval.

The target's processing run is the version boundary. The exact canonical source snapshot for that run is the provenance boundary. Book revision is a separate downstream presentation revision and must not be used as a substitute for either.

## 2. Current-state architecture and source of truth

### 2.1 Document and processing lifecycle

The target contains:
- `CanonicalDocumentRow` (`lp_documents`) as the long-lived source document record;
- `DocumentProcessingRunRow` and related current-run/publication records;
- `CanonicalSourceSnapshotRow` as the immutable canonical source snapshot for a processing run;
- processing-run artifact records for run-specific outputs.

A successful processing run and its canonical snapshot are the authoritative content version. The feature branch's separate `DocumentRevisionRow` and `active_revision_id` would duplicate this lifecycle and create competing notions of current content. They are rejected.

### 2.2 LearningUnit identity and version

The target's `LearningUnitRow` uses:
- row `id`: immutable version/storage ID;
- `identity_id`: stable logical LearningUnit ID;
- `processing_run_id`: owning processing run;
- `parent_id`: parent version ID;
- composite same-run parent FK to `(parent_id, processing_run_id)`;
- append-only `LearningUnitIdentityRow`, `LearningUnitLineageRow` and run selection records.

This model is authoritative. New associations must reference version-row IDs and carry the same processing run, while domain-facing APIs may continue to expose stable identity IDs where the repository resolves them unambiguously within a selected run.

### 2.3 Concept identity and version

The target's `ConceptRow.semantic_id` is the stable semantic identity. `ConceptRow.id` is the run-specific storage identity; `processing_run_id` scopes the persisted concept instance. Existing ConceptRepository validates replay payloads and rejects conflicts. Concept relationships already reference run-specific concept storage rows with same-run constraints.

Do not replace this model with a new concept identity table or destructive replacement lifecycle.

### 2.4 Objectives

The target has `ObjectiveAnnotation` and `ObjectiveDetector`. An annotation has objective text, source node ID, confidence and detector provenance. LearningUnit currently projects objective strings into `learning_objectives`. There is no first-class objective persistence model on the target branch.

The new model must preserve annotations as extraction evidence and promote them into stable/versioned objective domain records through an explicit mapping step.

### 2.5 Book and StudyPlan

Book is already a revisioned presentation structure assembled from the exact processing-run source snapshot and LearningUnit versions. StudyPlan is a separate sequence over eligible LearningUnits. The design must not change existing unit eligibility, boundary precedence, mapping diagnostics, prerequisite ordering or readiness rules.

## 3. Domain model

### 3.1 LearningObjectiveIdentity

Stable identity for an outcome across processing runs.

Proposed fields:
- `id: UUID` — primary key;
- `document_id: UUID` — owning source document;
- `created_processing_run_id: UUID` — run that introduced the identity;
- `created_at`, optional audit metadata.

Invariants:
- identity belongs to one LP document;
- identity is not a text hash and is not derived solely from statement text;
- identity is never reused for a different outcome;
- identity continuity across runs requires explicit matching evidence/policy;
- unresolved identity matching must not silently merge two outcomes.

### 3.2 LearningObjectiveVersion

Immutable representation of one objective in one processing run.

Proposed fields:
- `id: UUID` — objective version/storage ID;
- `objective_identity_id: UUID` — stable identity FK;
- `document_id: UUID`;
- `processing_run_id: UUID`;
- `statement: TEXT NOT NULL`;
- `description: TEXT NULL`;
- `action_verb: VARCHAR NULL`;
- `taxonomy_level: VARCHAR NULL`;
- `success_criterion_json: JSON NULL`;
- `status: VARCHAR NOT NULL` (initial default `draft`);
- `origin: VARCHAR NOT NULL` (pipeline/author/imported);
- `metadata_json: JSON NULL`;
- optional content digest and timestamps.

Constraints:
- unique objective identity per processing run (unless a later explicit model supports multiple variants);
- composite FK `(document_id, processing_run_id)` to processing-run document identity;
- composite FK `(objective_identity_id, document_id)` to objective identity ownership;
- valid status/origin check constraints;
- statement non-empty after normalization;
- immutable after insertion; changed content creates a new version in a later run or an explicitly designed authoring revision, not an in-place overwrite.

**Status lifecycle:** extracted objectives begin as `draft`. Promotion to `reviewed` or `published` requires an explicit policy/action and audit evidence. A pipeline rerun must not silently publish an objective. Exact allowed transitions and actor requirements remain a pre-implementation decision.

### 3.3 ObjectiveSourceEvidence

A source anchor must identify the exact canonical snapshot, not merely a document-level node UUID.

Proposed fields:
- `objective_version_id`;
- `processing_run_id`;
- `source_snapshot_id`;
- `node_id`;
- `evidence_role` (e.g. explicit_objective_statement, inferred_outcome);
- `confidence`;
- `detector_name` and optional detector/version metadata.

An objective may have multiple source anchors; use a separate association table rather than a single `source_node_id` column if multiple evidence nodes are required. The first increment should support multiple anchors because extraction can span headings and statement nodes.

Validation:
- objective version, source snapshot and node must all belong to the same document/run;
- `node_id` must exist in the exact snapshot;
- confidence must be within the supported range;
- unknown node references fail validation.

### 3.4 LearningUnitObjectiveAssociation

Ordered many-to-many association between a LearningUnit version and an Objective version.

Fields:
- `unit_version_id`;
- `objective_version_id`;
- `processing_run_id`;
- `display_order`;
- `association_role` (primary/supporting, vocabulary to be finalized);
- optional association provenance/confidence.

Constraints:
- composite PK or unique constraint on unit/objective pair;
- unique `(unit_version_id, display_order)`;
- composite FKs ensure unit and objective endpoints belong to the same processing run;
- both endpoints belong to the same document;
- association role is constrained to known values.

A single objective may be associated with multiple units only if the extraction/mapping policy supports it. Duplicate links are rejected; order is deterministic.

### 3.5 LearningUnit containment and ordering

Keep `LearningUnitRow.parent_id` as the sole containment edge. It already points to a version row and uses a composite FK to enforce same-run parent membership.

Do not introduce the feature's `lp_learning_unit_children` association table: it duplicates the parent relation and can drift from `parent_id`.

Add explicit order to the child version (recommended: `sibling_order` on `LearningUnitRow`) and enforce uniqueness within `(processing_run_id, parent_id, sibling_order)`. Root ordering uses a defined root scope. If the existing migration/database constraints make nullable-parent uniqueness nonportable, use an explicit normalized ordering table keyed by parent/version instead; choose one representation, not both.

Domain `children_ids` remains a compatibility projection derived from parent links ordered by `sibling_order`. The writer must reject contradictory parent/children declarations rather than persisting two inconsistent graphs.

Hierarchy validation:
- one root COURSE where that is the current pipeline contract;
- no self-parent;
- no containment cycles;
- allowed parent/child type transitions are explicit;
- do not enforce strict adjacent type transitions until current generated data confirms skipped levels are invalid;
- all parent/child endpoints are in the same processing run.

### 3.6 LearningUnitPrerequisiteAssociation

Directed edge: a unit version requires another unit version before it.

Fields:
- `unit_version_id`;
- `prerequisite_unit_version_id`;
- `processing_run_id`;
- `relationship_type` (required/recommended; exact vocabulary to finalize);
- `weight` (optional, bounded);
- `origin` and metadata/provenance as needed.

Constraints:
- unique directed endpoint pair;
- no self-edge;
- same document and processing run for both endpoints;
- both endpoints are LearningUnit version rows;
- check constraints for valid relationship type and weight range.

Validation:
- detect cycles over required prerequisite edges before transaction commit;
- recommended edges may have separate cycle semantics; do not silently conflate them with required prerequisites;
- invalid/missing/cross-run endpoints fail the complete write;
- no unknown edge is silently dropped.

Domain `prerequisite_ids` can continue to use stable unit identity IDs at the API boundary only when resolved to exactly one unit version within the selected run. Persistence always records exact version IDs.

### 3.7 LearningUnitSourceNodeAssociation

Normalized source-node membership and typed references.

Fields:
- `unit_version_id`;
- `processing_run_id`;
- `source_snapshot_id`;
- `node_id`;
- `reference_role` (content/definition/example/figure/table/equation/exercise/other);
- `display_order`.

Constraints:
- unique association per unit/snapshot/node/role;
- unit and snapshot must belong to the same document/run;
- valid role and non-negative order.

Initially, verify node membership in the immutable snapshot in repository/service code. Do not create a second relational document-node tree merely to obtain a node FK unless later query/performance or DB-integrity evidence justifies it. If a normalized node index is approved later, it must be a snapshot-scoped index of canonical nodes, not a competing content authority.

Existing typed `NodeRef` arrays and `source_node_ids` JSON remain read-compatible projections. Migrate consumers to association queries before removing or changing the JSON fields.

### 3.8 Concept associations

Add:
- `ConceptSourceNodeAssociation`: run-specific Concept storage row to source snapshot/node, role/order optional.
- `LearningUnitConceptAssociation`: run-specific Concept storage row to LearningUnit version, relation role/weight/provenance optional.

Invariants:
- Concept endpoint is `ConceptRow.id` (storage ID), never `semantic_id` alone;
- Concept, unit and source snapshot share document and processing run;
- exact source node exists in that snapshot;
- existing `ConceptRow.semantic_id` and ConceptRelationship semantic IDs remain stable;
- existing append-only, replay-safe repository semantics are preserved;
- no destructive `delete_map_by_document` implementation.

The feature's `ConceptNodeRow` and `LearningUnitConceptRow` are capability references only; their current constraints are insufficient to enforce same-run consistency and should not be copied verbatim.

## 4. Persistence relationship overview

Conceptual target (names illustrative; final names follow repository conventions):

```text
lp_documents
  └── lp_document_processing_run (document_id, id)
        ├── lp_canonical_source_snapshot (snapshot_id, document_id, processing_run_id)
        │     └── canonical nodes remain authoritative in snapshot JSON initially
        ├── lp_learning_units (id=unit_version_id, identity_id, processing_run_id, parent_id, sibling_order)
        │     ├── lp_learning_unit_prerequisites (unit_version_id, prerequisite_unit_version_id, processing_run_id)
        │     ├── lp_learning_unit_source_nodes (unit_version_id, snapshot_id, node_id, role, order)
        │     ├── lp_learning_unit_objectives (unit_version_id, objective_version_id, order, role)
        │     └── lp_learning_unit_concepts (unit_version_id, concept_storage_id, role, weight)
        ├── lp_learning_objective_versions (id, objective_identity_id, processing_run_id, statement, ...)
        │     └── lp_learning_objective_source_evidence (objective_version_id, snapshot_id, node_id, ...)
        └── lp_concepts (id=concept_storage_id, semantic_id, processing_run_id)
              ├── lp_concept_source_nodes (concept_storage_id, snapshot_id, node_id, ...)
              └── lp_concept_relationships (existing run-scoped graph)
```

All newly versioned association rows carry enough run/document context to enforce or validate run coherence. Prefer composite FK constraints where the existing schema exposes matching unique keys. Where a source-node FK cannot be enforced because nodes are JSON, perform explicit repository validation against the exact snapshot and document the limitation.

## 5. Pipeline and service integration

### 5.1 Objective extraction

Current producer: `ObjectiveDetector.detect(CanonicalDocument) -> list[ObjectiveAnnotation]`.

Target flow:
1. Run objective detector as part of existing enrichment pipeline.
2. Preserve each annotation's source node, confidence and detector identity.
3. Map annotations into objective candidates; normalize statement and derive optional action verb/taxonomy only when evidence supports it.
4. Resolve candidate identity against prior run using an explicit objective-lineage strategy. Never match solely on title/text or array position.
5. Persist objective identity/version and source evidence in the same transaction boundary as associated run artifacts.
6. Associate objective versions to LearningUnit versions after LearningUnit lineage/version resolution.
7. Project ordered objective statements into legacy LearningUnit string field during compatibility period.
8. Keep extracted objectives draft until review/auto-publication policy is explicitly approved.

### 5.2 LearningUnit persistence

The LearningUnit writer must:
- validate the run exists and belongs to document;
- validate all proposed unit version IDs and logical identities;
- resolve parent and prerequisite identities to exact same-run version IDs;
- validate source node IDs against exact source snapshot;
- validate objective association endpoints;
- validate containment/prerequisite graph acyclicity;
- write unit versions and association rows atomically;
- reject missing or foreign references rather than filtering them;
- preserve current lineage resolution behavior and append-only semantics.

### 5.3 Concept persistence

Extend ConceptRepository or add a dedicated association repository. Do not weaken its current replay/conflict behavior. Persist Concept associations only after run-scoped Concept storage IDs and LearningUnit version IDs are known. Validate all endpoints before inserting any association rows.

### 5.4 Book and StudyPlan projections

BookPipeline already loads the exact run snapshot and LearningUnit versions. It may load objective associations and include objective IDs/version IDs in projection metadata or diagnostics. It must not treat objectives as a replacement for the LearningUnit boundary.

StudyPlan generation should continue to use the shared eligibility function and prerequisite-aware ordering. If objective metadata is added to plan lessons, treat copied title/statement fields as snapshots and retain source objective IDs/version IDs.

Integrity validation should report:
- missing objective association for a unit only where policy says one is required;
- objective/unit run mismatch;
- source-node anchors missing from the snapshot;
- duplicate or unordered association rows;
- stale projection references to non-current versions;
- concept associations pointing outside the selected run.

These checks must not silently mutate Book or StudyPlan content.

## 6. API and authorization boundary

First increment is persistence/domain integration, not a broad API redesign.

- Preserve existing authenticated principal resolution.
- Preserve organization-scoped course and resource authorization.
- New objective reads/writes must be authorized through the owning document/course aggregate using existing policy boundaries.
- Never trust caller-supplied document, run, unit or objective IDs without checking aggregate ownership and run membership.
- Do not add backend-specific identity claims or external course IDs.
- Do not add learner/student IDs, enrollments, attempts, answers, scores, progress, mastery, notes, personal flashcards or FSRS state.
- If authoring APIs are later added, separate protected authoring fields from student-facing projection schemas.

## 7. Transaction, concurrency and idempotency

- Objective identity/version writes and their source/unit associations must be atomic.
- Association writes are all-or-nothing; validate the full graph before adding rows.
- Use database uniqueness constraints as the final concurrency guard.
- Do not allocate version numbers with unprotected `MAX()+1`; use existing processing-run identity or a database-safe allocator.
- Exact replay of the same run/objective/association payload is a no-op.
- Same identity/version with a different payload is a conflict, not an update.
- Concurrent duplicate writes must converge through unique constraints and deterministic conflict handling.
- Reprocessing creates new run-scoped versions/links and leaves old run evidence queryable.
- A failed processing run must not change current published content or Book/StudyPlan readiness.

## 8. Migration and compatibility strategy

1. Add new tables/columns additively on the target migration head; use the actual current head at implementation time. Do not reuse `lp010`–`lp012`.
2. Add indexes for run, document, unit version, objective identity/version and source snapshot lookup patterns.
3. Backfill only where a reliable source exists. Legacy objective strings without source provenance must be marked legacy/unverified; do not fabricate node IDs or objective identities by text-only matching.
4. Keep JSON fields as compatibility projections while dual-read/dual-write or read-through adapters are validated.
5. Add repository-level parity checks comparing normalized associations with legacy JSON projections.
6. Switch consumers one at a time; record compatibility coverage.
7. Remove legacy fields only in a later explicitly approved migration after no reader/writer remains.
8. Qualify both SQLite and PostgreSQL behavior, including composite FKs, partial indexes if used, nullable-parent ordering uniqueness, and migration downgrade policy.

## 9. Security, privacy and ownership

- LP owns reusable, learner-independent content.
- Content-owner attribution is permitted; learner identity/profile storage is not.
- Objective statements, source evidence, concept links and activities are content metadata, not learner state.
- If activity answer keys/rubrics are introduced later, ensure student-facing responses cannot expose them before submission.
- Preserve the one-way service dependency and current organization boundary.

## 10. Adversarial review and design risks

| Risk | Why it matters | Mitigation / design response |
|---|---|---|
| Objective identity inferred from text only | Similar outcomes can be distinct; wording changes can be same outcome | Explicit lineage evidence and unresolved state; text normalization only a candidate signal |
| Duplicate hierarchy edges | Parent FK and child table can drift | Keep parent_id as authority; sibling order only |
| Cross-run association | Mixes incompatible content versions | Composite FKs and repository validation |
| JSON node references are not FK-enforceable | Dangling references can persist | Exact-snapshot validation; later node index only if justified |
| Domain IDs differ from storage IDs | Association may bind wrong version | Persistence uses version/storage IDs; resolve stable IDs inside explicit run |
| Objective status ambiguity | Pipeline could accidentally publish unreviewed outcomes | Draft default and explicit transition policy |
| Feature course/auth port | Could bypass tenant authorization | Preserve main course/principal contracts |
| Duplicate document revision lifecycle | Competing current pointers and rollback semantics | ProcessingRun + source snapshot remains sole source version |
| Legacy JSON dual-write drift | Readers can observe inconsistent models | One write authority, projection parity tests, staged reader migration |
| Reprocessing and concurrent writes | Duplicate versions/edges or race conditions | Unique constraints, idempotent replay, conflict detection |
| Book/StudyPlan semantic drift | New graph may change lesson eligibility or mapping | Preserve existing owner decisions; add diagnostics before behavior changes |
| Activity scope expansion | Payload security and lifecycle are substantial | Separate design and explicit approval |

## 11. Proposed implementation boundary

Recommended first implementation increment after approval:
- add objective identity/version domain and persistence models;
- add objective source evidence and LearningUnit-objective association;
- map existing ObjectiveAnnotation output into draft objective candidates;
- associate objective versions with same-run LearningUnit versions;
- provide legacy objective-string projection;
- add unit/repository/migration tests and a Book/StudyPlan regression slice.

Do not include in that first increment:
- LearningActivity;
- course API/auth changes;
- DocumentRevision or DocumentNode duplicate tree;
- full Concept association migration unless it is approved as a separate bounded increment;
- broad Book/StudyPlan refactoring;
- learner-state integration.

Rationale: objective persistence is the largest clear semantic gap and can be introduced without destabilizing the current run/identity foundation. The prerequisite and normalized Concept association work should follow as separate bounded increments once exact source snapshot anchoring and same-run association helpers are proven.

## 12. Acceptance criteria and verification evidence

### Domain and persistence
- objective identity stable and version immutable;
- no text-only identity merge;
- objective/unit/source endpoints share document and processing run;
- all source nodes exist in exact canonical snapshot;
- exact replay is idempotent; conflicting replay rejected;
- failed writes roll back all aggregate and association rows;
- LearningUnit identity/lineage behavior unchanged;
- Concept semantic identity and append-only behavior unchanged.

### Graph correctness
- parent/child same-run constraints hold;
- sibling order deterministic and unique;
- self-parent and containment cycles rejected;
- prerequisite self-edge, duplicate edge, cross-run endpoint and cycle rejected;
- no invalid child/prerequisite/source/objective references silently ignored.

### Compatibility
- legacy LearningUnit objective strings remain correct during migration;
- Book chapter/lesson mappings unchanged;
- StudyPlan eligible units and ordering unchanged;
- readiness diagnostics and revision mapping digests remain deterministic;
- organization authorization and tenant isolation unchanged.

### Migration and operational
- Alembic upgrade/downgrade behavior documented for supported databases;
- SQLite and PostgreSQL migration tests pass;
- concurrency tests cover duplicate objective/association writes;
- reprocessing leaves prior run records queryable;
- no learner state appears in LP schema or API.

### Evidence reporting
Report separately:
- tests actually executed by the implementation environment;
- static code inspection;
- agent-reported test output;
- tests not run and unsupported database/runtime assumptions.

## 13. Open decisions required before implementation

1. **Objective identity continuity:** which evidence is sufficient to carry an objective identity across processing runs (source-node lineage, semantic matching, explicit lineage adjudication), and when should identity become unresolved?
2. **Objective publication lifecycle:** who/what can transition draft → reviewed → published, and is any auto-publish policy allowed?
3. **Hierarchy shape:** are strict COURSE→MODULE→LESSON→TOPIC adjacent transitions mandatory, or are skipped levels allowed for real documents?
4. **Prerequisite semantics:** are all prerequisite edges hard requirements, or are recommended/advisory relationships needed?
5. **Initial implementation scope:** approve objectives only first, or include prerequisite and Concept association persistence in the same release?
6. **Source-node relational index:** start with exact snapshot application validation (recommended), or require a normalized canonical node index in the first migration?

No code changes or tests are authorized by this design itself. Owner approval is required before implementation.
