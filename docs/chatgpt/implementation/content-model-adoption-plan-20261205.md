# Learning Content Model Adoption Plan — `feat/lp_content_model` into `intg/main_with_content_model`

**Date:** 2026-12-05  
**Status:** Proposed adoption plan; documentation only. No application code, schema, migrations, or runtime behavior changed by this plan.  
**Source branch:** `feat/lp_content_model`  
**Target baseline:** `intg/main_with_content_model`, created from `main` at `cc5cd26ed70ff31c24036f0b66110ea27b93a4ec`  
**Related branch:** `feat/book_study_plan_imprvmnt`; its tip `56a406d` is an ancestor of `main` and contributes no branch-exclusive changes.

## 1. Executive recommendation

Adopt the pedagogical capabilities from `feat/lp_content_model`, not its persistence architecture wholesale.

The target branch already has stronger lifecycle foundations than the feature branch: append-only processing runs, canonical source snapshots, stable LearningUnit identities with run-specific versions and lineage, and run-scoped Concept persistence. Those foundations remain authoritative.

The recommended adoption order is:

1. **First-class Learning Objectives** — replace unaddressable objective strings with stable, versioned outcome records and explicit associations to LearningUnit versions and source evidence.
2. **Validated LearningUnit graph and source provenance** — retain current same-run parent-version semantics, make sibling order explicit, normalize prerequisite edges, and validate source-node references against the exact canonical snapshot.
3. **Normalized Concept associations** — replace JSON-only concept-to-unit/source-node references with run-scoped relational associations while preserving semantic Concept identity and append-only history.
4. **Book/StudyPlan integration** — keep both as projections; add integrity checks against the canonical LearningUnit/objective graph without changing established eligibility, mapping, ordering, or readiness rules.
5. **LearningActivity definitions** — defer to a separately approved increment after objective and association semantics are stable.

Do not adopt the feature branch's `DocumentRevisionRow`, `active_revision_id`, `revision_id` columns, `lp010`–`lp012` migrations, course API/repository replacement, or destructive document/concept lifecycle behavior.

## 2. Evidence and baseline

### 2.1 Branch comparison

GitHub comparison of `main` to `feat/lp_content_model` reports 14 commits ahead, 733 behind, and 28 changed files. The feature changes include:
- three proposed migrations (`lp010_document_revisions.py`, `lp011_learning_unit_graph.py`, `lp012_objectives_concept_associations.py`);
- LearningUnit, Concept, Document and Course ORM/repository changes;
- a new Objective ORM model;
- course API/auth changes;
- content-model requirements, architecture, gap review and implementation-plan documents;
- targeted unit-test changes/additions.

The feature branch is divergent from current main. Its migrations reuse revision identifiers that collide with migrations already present in the target lineage. They must not be copied.

### 2.2 Target branch facts verified from source

- `CanonicalDocumentRow` stores canonical document metadata and canonical nodes JSON.
- `DocumentProcessingRunRow`, `DocumentCurrentRunRow`, `CanonicalSourceSnapshotRow` and processing-run artifact records already model processing lifecycle and source provenance.
- `LearningUnitRow` has stable `identity_id`, version-row primary key `id`, `processing_run_id`, a same-run parent-version composite FK, and append-only identity/lineage persistence.
- The LearningUnit domain model already has `children_ids`, `prerequisite_ids`, `source_node_ids`, typed `NodeRef` collections and plain-string `learning_objectives`.
- `ConceptRow` already has stable `semantic_id`, run-scoped storage rows, and append-only/idempotent ConceptRepository behavior. Concept relationships already have same-run composite endpoint constraints.
- `ObjectiveDetector` emits `ObjectiveAnnotation` objects anchored to a canonical node. There is no first-class objective persistence model in main.
- Book is already a revisioned presentation projection. `BookPipeline` loads an exact processing-run source snapshot and LearningUnit versions before assembly.
- StudyPlan eligibility and Book/StudyPlan integrity have explicit rules. Normal teachable units are LESSON/TOPIC; MODULE-only fallback is degraded and explicit; COURSE is not normally eligible.
- Course/auth in main is organization-scoped. The feature course route/repository changes do not preserve the target's organization-scoped authorization contract.

### 2.3 Evidence qualification

This is a source inspection and GitHub comparison, not a local execution of the test suite. No tests were run for this design task. The feature branch's reported test results are treated as branch-reported evidence, not independently verified results.

## 3. Entity adoption inventory

| Feature-branch entity/capability | Decision | Target representation |
|---|---|---|
| `LearningObjective` | **Adopt, redesign** | New LP-owned objective identity plus immutable run-specific objective version; preserve `ObjectiveAnnotation` as extraction evidence/input |
| `LearningUnitObjective` | **Adopt, redesign** | Ordered association from LearningUnit version to Objective version, same processing run |
| `LearningUnitChild` | **Do not copy as proposed** | Existing `parent_id` and same-run parent-version FK remain containment authority; add explicit sibling order if current ordering contract requires relational persistence |
| `LearningUnitPrerequisite` | **Adopt, redesign** | Run-scoped directed edge between LearningUnit versions; validate self-edge, endpoint existence, same-run scope and cycles |
| `LearningUnitNode` | **Adopt capability, redesign anchor** | Run/snapshot-scoped source-node association with typed role and order; no feature `DocumentRevision` dependency |
| `ConceptNode` | **Adopt capability, redesign anchor** | Normalized Concept-to-source-node association tied to Concept storage row/run and exact source snapshot |
| `LearningUnitConcept` | **Adopt, redesign** | Same-run association between Concept storage row and LearningUnit version; retain Concept semantic identity |
| Concept-to-Concept relationships | **Preserve and extend** | Existing `ConceptRelationshipRow` is already run-scoped; add missing semantic validation/typed constraints only where justified |
| `DocumentRevision` | **Reject** | Existing processing-run + canonical-source-snapshot + publication/current-run model is authoritative |
| `DocumentNode` relational index | **Conditional** | Do not duplicate canonical tree without demonstrated query/FK need; validate node membership against immutable snapshot in application layer initially |
| `LearningActivity` | **Defer** | Separate design increment after objectives, concept links and authorization/read projections are established |
| Feature `CourseRepository` / routes / auth changes | **Reject as port** | Preserve main organization-scoped CourseService and principal/authorization behavior |
| Feature `Book` / `StudyPlan` model changes | **No wholesale replacement** | Keep existing Book revision and StudyPlan sequence contracts; integrate via validation only |

## 4. Adoption phases

### Phase 0 — Baseline and contract freeze

**Goal:** record the target's actual source and persistence contracts before schema design is translated into code.

Tasks:
- Confirm current `intg/main_with_content_model` HEAD and Alembic LP head.
- Inventory all writers/readers of `LearningUnit.learning_objectives`, `children_ids`, `prerequisite_ids`, `source_node_ids`.
- Inventory ObjectiveAnnotation production, persistence (if any), and consumers.
- Inventory Concept source-node/source-unit JSON readers and writers.
- Confirm the exact canonical snapshot model fields and how snapshot IDs map to processing runs.
- Inventory Book and StudyPlan persistence/API consumers, including all integrity tests.
- Record supported databases and actual migration constraints (SQLite/PostgreSQL).
- Capture baseline test commands and results in a separate validation artifact; do not claim baseline green without execution.

Exit criteria:
- Each legacy JSON field has an identified writer, reader, and compatibility strategy.
- The source snapshot and processing-run keys used by each association are unambiguous.
- Existing Book/StudyPlan owner decisions are reflected in the design.
- No schema or source mutation occurs in this phase.

### Phase 1 — First-class Learning Objectives

**Goal:** make outcomes addressable, measurable, provenance-bearing, and reusable without losing extraction evidence.

Entities:
- `LearningObjectiveIdentity`: stable LP-owned UUID identity.
- `LearningObjectiveVersion`: immutable objective content for one processing run.
- `LearningUnitObjectiveAssociation`: ordered, role-bearing link between a LearningUnit version and an Objective version.
- `ObjectiveSourceEvidence`: source snapshot/node anchor and extraction metadata (may be represented as fields on objective version initially if one source anchor is sufficient; use a separate association when multiple anchors are required).

Fields to support in the first increment:
- canonical statement (required);
- description (optional);
- action verb (optional, normalized vocabulary);
- taxonomy level (optional, controlled vocabulary or explicitly open string pending taxonomy decision);
- measurable success criterion (optional structured JSON with schema validation);
- status (draft/reviewed/published/archived, with transition rules);
- origin (pipeline/author/imported);
- processing run and exact source snapshot/node evidence;
- metadata and audit timestamps where consistent with existing conventions.

Identity/version semantics:
- Never use objective statement text as the primary key.
- Never assume normalized text alone is sufficient to merge objectives.
- New extraction produces a proposed identity; continuity across runs requires explicit deterministic matching/lineage evidence. Unresolved matches create a new identity or remain unresolved; do not silently merge.
- An objective version is immutable and scoped to exactly one processing run.
- An association must connect objective and unit versions from the same document and processing run.

Compatibility:
- Keep `LearningUnit.learning_objectives: list[str]` as a read-compatibility projection during rollout.
- Write canonical objective records and associations first; derive legacy strings from ordered associated objective versions.
- Do not delete the JSON field until all readers are migrated and a later approved cleanup removes it.
- Existing ObjectiveAnnotation remains the extraction/detection contract; add a mapper/application service that turns annotations into objective candidates with source-node provenance.

Acceptance:
- stable identity/version behavior is deterministic and replay-safe;
- objective-to-unit associations are ordered and same-run;
- all source anchors resolve within the run's exact canonical snapshot;
- extraction replay is idempotent;
- conflicting payloads for an existing identity/version are rejected;
- draft status is not silently promoted to published;
- legacy readers still receive the expected objective strings.

### Phase 2 — LearningUnit graph and provenance

**Goal:** make containment order, prerequisites, and source-node provenance explicit while retaining existing version lineage.

Containment:
- Existing `LearningUnitRow.parent_id` references a parent version row, and the composite FK enforces same-run parent membership. Preserve this as the authoritative containment relationship.
- Do not add a second parent-child table unless source inspection proves a required relationship cannot be represented by `parent_id`.
- Add an explicit sibling-order value to each unit version (or an equivalent normalized ordering relation) if current JSON `children_ids` is the only persisted order contract. Enforce uniqueness within a parent/run and deterministic tie behavior.
- Derive children from parent links plus order. Keep `children_ids` JSON as a compatibility projection while readers/writers migrate.
- Validate allowed type transitions (COURSE→MODULE→LESSON→TOPIC) and root constraints. Confirm whether skipped levels are permitted before enforcing strict adjacency.

Prerequisites:
- Add a directed, run-scoped edge from a unit version to a prerequisite unit version.
- Keep prerequisite edges distinct from containment. A parent is not automatically a prerequisite.
- Validate endpoints are in the same document and processing run; reject self-edge, duplicate edge and cycles.
- Do not silently drop unknown references. Return a structured validation error naming the source unit and invalid endpoint.
- Preserve the current domain-level identity reference contract only if it can be unambiguously resolved to a version in the current run; persistence must reference exact version IDs.

Source provenance:
- Add normalized association rows for LearningUnit version → canonical source snapshot/node, with role and display order.
- Roles should cover the existing typed reference categories (content, definition, example, figure, table, equation, exercise) and generic source membership where needed.
- The association is anchored to the exact `CanonicalSourceSnapshotRow` for the processing run. It must not reference feature `DocumentRevisionRow`.
- Initially validate `node_id` membership against the loaded immutable snapshot in the repository/service layer. A relational node index is a later option only if DB-enforced node FKs or query performance justify the duplicated index.
- Reject references to nodes absent from the snapshot; do not ignore them.

Acceptance:
- same-run parent and prerequisite constraints hold;
- no cycles in containment or prerequisite graphs;
- deterministic sibling ordering;
- invalid source-node references fail closed;
- reprocessing creates new version-scoped links and does not mutate prior run evidence;
- lineage resolution for LearningUnit identities remains unchanged.

### Phase 3 — Normalized Concept associations

**Goal:** preserve the existing semantic Concept model while making run-scoped source/unit mappings queryable and enforceable.

Entities/associations:
- `ConceptSourceNodeAssociation`: Concept storage row + exact source snapshot/node + optional role/order.
- `LearningUnitConceptAssociation`: Concept storage row + LearningUnit version row + relation role/weight/provenance.
- Existing `ConceptRelationshipRow`: preserve as the concept graph edge, including its semantic relationship ID and run-scoped endpoint FKs.

Rules:
- `ConceptRow.semantic_id` remains the stable semantic identity; `ConceptRow.id` remains run-specific storage identity.
- Every association uses the run-specific Concept storage row, not a bare semantic ID.
- Concept and LearningUnit endpoints must belong to the same document and processing run.
- Concept-to-source-node anchors must resolve in the exact source snapshot for that run.
- Prerequisite concept relationships, if supported by `RelationType`, must reject self-edges and cycles. Do not apply cycle rules indiscriminately to non-prerequisite relation types.
- Existing JSON `source_node_ids` and `source_unit_ids` remain read-compatible projections until all consumers move.
- Do not add destructive replace/delete behavior. Concept history remains append-only; exact replay is a no-op and conflicting replay is rejected.

Acceptance:
- no cross-run concept/unit/source association;
- stable semantic IDs survive run-specific persistence;
- association replay is idempotent;
- old run mappings remain queryable;
- invalid endpoints and conflicting associations fail before commit.

### Phase 4 — Book and StudyPlan integration

**Goal:** consume the richer content model without changing the established projection semantics.

Book remains the presentation projection:
`Book → Chapter → Lesson → Page → Item`.

StudyPlan remains the sequence projection over teachable LearningUnits. Preserve:
- LESSON/TOPIC as normal eligible units;
- MODULE-only fallback only when no LESSON/TOPIC exists, only for content-bearing leaf modules, and explicitly marked degraded;
- COURSE excluded by default;
- reliable LearningUnit source-node boundary takes precedence over heading-derived boundaries;
- ambiguous mapping is diagnosed, not guessed;
- prerequisite-aware topological ordering and cycle diagnostics;
- Book/StudyPlan consistency checks and readiness semantics.

Integration opportunities:
- Book objective summaries may be derived from ordered objective associations.
- StudyPlan lesson objective snapshots may include objective IDs and objective version IDs, not only copied strings.
- Integrity validation should detect missing/stale/cross-run objective, concept and source-node links.
- Generated projection records must identify the exact processing run/source snapshot/objective versions used.
- Preserve Book revision identity and its existing mapping/readiness digest semantics; do not equate Book revision with document processing revision.

Acceptance:
- no change to Book hierarchy or StudyPlan's distinct sequence role;
- current mapping/readiness behavior remains unchanged absent explicit owner decision;
- generated projections reference exact LearningUnit versions and source run;
- stale or ambiguous references produce diagnostics;
- existing Book/StudyPlan regression suite remains green.

### Phase 5 — LearningActivity (separate approval)

The feature requirements propose a reusable `LearningActivity` envelope and typed payloads for recall, explain, compare, predict, practice, quiz, flashcard seed, example, reflection, project and checkpoint. This is a substantial new domain with answer-key security and authoring lifecycle implications.

Do not include it in the first adoption increment. A separate design must define:
- discriminated payload types and schema evolution;
- activity identity/versioning and reuse across units/courses;
- objective/concept/source associations;
- draft/review/publish lifecycle;
- answer key/rubric isolation from learner-facing responses;
- API authorization and projection behavior;
- strict boundary keeping attempts, answers, scores, progress, personalized flashcards and FSRS state outside LP.

## 5. Explicit exclusions

1. No `DocumentRevisionRow`, `active_revision_id`, or feature `revision_id` model. Processing runs and canonical source snapshots already own this lifecycle.
2. No copy of feature migrations `lp010`, `lp011`, or `lp012`. Their revision identifiers conflict with the target migration history, and their schema is based on the incompatible document-revision model.
3. No replacement of the main CourseService, organization scoping, principal resolution, or API authorization.
4. No destructive concept/document replacement or deletion semantics.
5. No student identity, enrollment, learner attempts, progress, grades, mastery, notes, personal flashcards or FSRS state.
6. No broad API redesign in the first persistence increment.
7. No Book or StudyPlan hierarchy redesign.
8. No LearningActivity implementation until separately designed and approved.

## 6. Cross-cutting invariants

- **Run coherence:** all new versioned associations resolve within one document + processing run.
- **Snapshot coherence:** every source-node reference resolves against the immutable canonical snapshot for that run.
- **Identity/version separation:** stable logical identity is distinct from immutable version/storage identity.
- **Append-only history:** new processing runs add versions and associations; prior runs are not rewritten.
- **Idempotency:** exact replay is a no-op; conflicting replay is rejected.
- **No silent truncation:** unknown, stale, cross-run or malformed references are validation errors, not skipped rows.
- **Projection ownership:** Book is presentation; StudyPlan is sequence; neither creates a second canonical LearningUnit identity.
- **Authorization:** preserve main's organization-scoped course/resource rules and current principal boundary.
- **No learner state in LP.**

## 7. Delivery and authorization gates

This plan authorizes design documentation only. It does not authorize implementation.

Before implementation:
1. Review and approve the detailed design in `docs/chatgpt/designs/content-model-integration-design-v1.md`.
2. Confirm objective identity continuity policy and objective status transitions.
3. Confirm whether skipped LearningUnit hierarchy levels are allowed.
4. Confirm source-node index strategy (application validation first is recommended).
5. Confirm the initial implementation boundary (recommended: Phase 1 objectives only, with minimal required association/provenance support).
6. Approve the migration/test scope and rollout compatibility period.

## 8. Validation evidence required before closure

Tests must be designed before code is written and must distinguish unit, repository, migration and integration evidence.

Required categories:
- objective identity/version and lineage;
- deterministic objective extraction mapping;
- objective association ordering and same-run constraints;
- source snapshot/node provenance;
- exact replay idempotency and conflicting replay rejection;
- LearningUnit parent/sibling/prerequisite graph validation;
- concept-to-unit and concept-to-node same-run isolation;
- append-only history across reprocessing;
- Book/StudyPlan compatibility and readiness regressions;
- organization authorization and tenant isolation;
- SQLite and PostgreSQL migration behavior;
- transaction rollback on invalid multi-row association writes.

No tests were executed while authoring this plan.
