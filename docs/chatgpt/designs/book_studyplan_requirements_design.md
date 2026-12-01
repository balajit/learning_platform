# Book and Study Plan — Requirements and Design

**Status:** Proposed design with owner decisions applied
**Date:** 2026-12-01  
**Source:** [Book hierarchy and Study Plan discussion](../ideas/book_studyplan_discussion.md)  
**Target:** `balajit/learning_platform`

## 1. Purpose

Define requirements and an implementation design for keeping the generated Book and Study Plan structurally coherent, reliably persisted, and useful to API consumers.

This design expands the source discussion into actionable requirements. It does not claim that the proposed behavior is already implemented.

## 2. Scope

### In scope

1. Preserve and improve the Book hierarchy:
   `CanonicalBook → Chapter → Lesson → Page → Item`.
2. Align Book chapters/lessons with LearningUnits where reliable.
3. Preserve the Study Plan as a separate learning-sequence representation.
4. Enforce a validated relationship between Book lessons and Study Plan lessons through LearningUnit IDs.
5. Make Study Plan persistence deterministic across repeated processing.
6. Expose existing learning objectives and prerequisites through the Study Plan read API.
7. Define tests and acceptance criteria for the above.

### Out of scope

- Replacing the Book and Study Plan with a single hierarchy.
- Redesigning the LearningUnit model itself.
- Defining a new learner progress, enrollment, or personalization model.
- Replacing the current prerequisite-aware sequencing algorithm.
- Requiring every Book chapter to become exactly one milestone.
- Introducing plan history/versioning in the first implementation, unless product requirements demand historical plans.

## 3. Current model and design principles

### 3.1 Book

The Book is the content and navigation representation of a processed document.

```text
CanonicalBook
└── Chapter
    └── Lesson
        └── Page
            └── Item
```

Approximate LearningUnit mapping described in the source discussion:

- Chapter ≈ LearningUnit MODULE / COURSE
- Lesson ≈ LearningUnit LESSON / TOPIC
- Page = page-number slice of lesson document nodes
- Item = typed content block

Supported content item categories include text, heading, image, table, equation, code, list, form area, and question. Question data can include options, blanks, statements, solution, explanation, and points.

### 3.2 Study Plan

The Study Plan is the ordered learning-sequence representation, not a second content tree.

```text
StudyPlan
├── Lessons
├── Milestones
└── Checkpoints
```

A Study Plan lesson references a LearningUnit and carries sequencing/learning metadata such as order, objectives, difficulty, estimated minutes, milestone association, prerequisites, and metadata. Milestones group lessons; checkpoints are associated with milestones.

### 3.3 Governing principles

1. **Separate responsibilities:** Book answers “where is the content?”; Study Plan answers “what should be learned, and in what order?”
2. **Shared identity:** LearningUnit IDs are the linking contract between the representations.
3. **Stable ordering:** Preserve explicit document/sequence order where applicable; never depend on incidental database row order.
4. **Prefer evidence over heuristics:** Use reliable LearningUnit and heading anchors before page-count fallback.
5. **Graceful fallback:** Documents without useful structural anchors must still be processable.
6. **Validate, do not silently guess:** Ambiguous or missing mappings must be visible as validation results.
7. **Idempotent processing:** Reprocessing a document must not leave multiple indistinguishable current Study Plans.

## 4. Requirements

Requirement IDs are intended to be referenced by implementation tasks and tests.

### 4.1 Book structure and assembly

| ID | Requirement | Priority |
|---|---|---|
| BOOK-001 | The system shall preserve the canonical hierarchy Book → Chapter → Lesson → Page → Item. | Must |
| BOOK-002 | Each page shall preserve its page number/order and ordered content items. | Must |
| BOOK-003 | The assembler shall use explicit chapter and lesson heading anchors when those anchors are available and usable. | Must |
| BOOK-004 | Where reliable LearningUnits exist, the assembler shall use their hierarchy/boundaries as the primary structural signal for chapters and lessons. | Must |
| BOOK-005 | Page segmentation shall organize document content within the selected chapter/lesson structure; it shall not independently redefine reliable LearningUnit boundaries. | Must |
| BOOK-006 | If structural anchors are absent or unusable, the assembler shall retain a deterministic heuristic fallback. | Must |
| BOOK-007 | The fallback shall retain the currently discussed approximate defaults (4–6 pages per lesson and approximately five lessons per chapter) unless configuration or later evidence justifies changing them. | Should |
| BOOK-008 | The assembler shall associate Book lessons with LearningUnits using source-node overlap before any order-based fallback. | Must |
| BOOK-009 | An order-based match shall be treated as lower-confidence than a source-node-overlap match and shall be detectable in diagnostics. | Should |
| BOOK-010 | Unmatched Book lessons may retain a null `unit_id`; the system shall report these cases rather than silently presenting them as validated mappings. | Must |
| BOOK-011 | Mixed-quality headings, missing anchors, cross-page lessons, and unmatched units shall have explicit automated test coverage. | Must |

### 4.2 Study Plan sequencing

| ID | Requirement | Priority |
|---|---|---|
| PLAN-001 | The Study Plan shall remain a representation separate from the Book. | Must |
| PLAN-002 | Each planned lesson shall retain its LearningUnit reference and its existing sequence metadata. | Must |
| PLAN-003 | Sequencing shall respect prerequisite relationships using topological ordering. | Must |
| PLAN-004 | When multiple lessons are eligible, difficulty balancing may be used, with document order as the tie-breaker as described in the current behavior. | Must |
| PLAN-005 | Prerequisite cycles shall be detected and reported explicitly; lessons shall not be silently discarded. | Must |
| PLAN-006 | Existing milestone grouping defaults (batch size four, difficulty-aware splits, minimum group size two) shall remain the baseline during this work. | Should |
| PLAN-007 | Checkpoint type selection based on difficulty shall remain supported (basic/self-test, intermediate/quiz, advanced/practice as described in the source discussion). | Should |
| PLAN-008 | Milestone grouping shall not violate prerequisite ordering. | Must |
| PLAN-009 | Chapter-aware or objective-aware milestone grouping may be introduced as a later enhancement, but shall not be required for the initial consistency/persistence work. | Later |

### 4.3 Book ↔ Study Plan integrity

| ID | Requirement | Priority |
|---|---|---|
| LINK-001 | Book lessons and Study Plan lessons shall be related through LearningUnit IDs, not by title text or array position. | Must |
| LINK-002 | The system shall provide a consistency validation comparing Book lesson unit IDs and Study Plan lesson unit IDs for a document. | Must |
| LINK-003 | Validation shall identify Study Plan lessons whose LearningUnit is not represented by an eligible Book lesson. | Must |
| LINK-004 | Validation shall identify eligible Book lessons that have no corresponding Study Plan lesson. | Must |
| LINK-005 | Validation shall identify duplicate or ambiguous unit mappings. | Must |
| LINK-006 | Validation shall identify Book lessons with null/missing `unit_id`. | Must |
| LINK-007 | Validation shall distinguish expected omissions (for example, structural or non-teachable units) from defects. | Must |
| LINK-008 | Validation output shall be structured and actionable, including issue category and relevant unit/lesson identifiers. | Should |
| LINK-009 | The integrity check shall not silently mutate Book or Study Plan data to make the sets appear consistent. | Must |

**Eligibility rule:** The source discussion notes that structural or non-teachable units may legitimately be omitted from the Study Plan. The implementation must use an explicit eligibility rule based on available LearningUnit/type information. It must not infer eligibility from titles or ordering. The exact set of eligible unit types must be confirmed against the current LearningUnit model before implementation.

### 4.4 Persistence and retrieval

| ID | Requirement | Priority |
|---|---|---|
| PERSIST-001 | The system shall define one unambiguous current Study Plan for each document. | Must |
| PERSIST-002 | Reprocessing a document shall not create multiple indistinguishable current plans. | Must |
| PERSIST-003 | Saving a replacement plan and its child rows shall be atomic. | Must |
| PERSIST-004 | Replacing a plan shall handle its lessons, milestones, and checkpoints consistently, without orphaned child records. | Must |
| PERSIST-005 | `find_by_document(document_id)` shall return the current plan deterministically. | Must |
| PERSIST-006 | The database shall enforce the chosen one-current-plan-per-document invariant. | Must |
| PERSIST-007 | Persistence tests shall cover first save, repeated save, rollback/failure, and retrieval after replacement. | Must |

**Proposed first-release policy:** one current plan per document, implemented with a unique constraint on `lp_study_plans.document_id` and transactional replacement of the existing plan and dependent rows. This is the simplest policy aligned with the source discussion's recommendation.

If product requirements later require historical plan access, replace this policy with explicit versioning and a deterministic current-plan pointer. Do not mix both policies implicitly.

### 4.5 Read API

| ID | Requirement | Priority |
|---|---|---|
| API-001 | The Study Plan read endpoint shall continue returning the existing Study Plan and lesson information. | Must |
| API-002 | The lesson response shall expose learning objectives stored on the Study Plan lesson. | Must |
| API-003 | The lesson response shall expose prerequisites stored on the Study Plan lesson. | Must |
| API-004 | New fields shall be additive where possible to preserve existing API consumers. | Must |
| API-005 | Response ordering shall be deterministic and reflect the stored Study Plan order. | Must |
| API-006 | API tests shall verify objectives, prerequisites, ordering, and behavior when either collection is empty. | Must |

The source discussion identifies `GET /{doc_id}/study-plan` as the relevant read path. Exact route schemas and serialization details must be checked in the current code before implementation.

## 5. Proposed architecture

### 5.1 Component responsibilities

| Component | Responsibility |
|---|---|
| LearningUnit model/data | Canonical structural/learning identity and hierarchy |
| BookAssembler | Build Book chapters, lessons, pages, and items; associate lessons with LearningUnits |
| SequenceBuilder | Build prerequisite-respecting Study Plan lessons, milestones, and checkpoints |
| Book/Plan integrity validator | Compare the two representations using LearningUnit IDs and report mismatches |
| StudyPlanRepository | Persist and retrieve one current plan per document atomically |
| Study Plan read API | Serialize the plan, including objectives and prerequisites |

The validator should be a focused domain/service component callable after Book and Study Plan generation and from tests or diagnostics. Its precise package location should follow existing project layering conventions.

### 5.2 Data relationship

```text
                    Processed Document
                     /              \
                    /                \
             CanonicalBook         StudyPlan
                  |                    |
               Chapter              Lesson*
                  |                    |
                Lesson*             Milestone
                  |                    |
                Page                Checkpoint
                  |
                 Item

        * Book Lesson.unit_id ↔ StudyPlan Lesson.unit_id
                    LearningUnit identity
```

A Book lesson and a Study Plan lesson are not required to have identical titles or positions. The stable join key is the LearningUnit ID.

### 5.3 Book assembly flow

1. Load document nodes and available LearningUnits.
2. Determine whether usable chapter/lesson heading anchors exist.
3. Prefer reliable LearningUnit hierarchy/boundaries for structural grouping.
4. Use explicit heading anchors to refine or support structure where appropriate.
5. Fall back to deterministic page-count heuristics when reliable structural information is unavailable.
6. Segment pages and preserve ordered typed content items.
7. Associate each Book lesson with a LearningUnit using source-node overlap.
8. Use order-based association only as a fallback.
9. Record null, ambiguous, or lower-confidence associations for validation/diagnostics.
10. Run Book structural and mapping checks.

**Important implementation constraint:** The source discussion does not specify conflict-resolution rules when heading anchors and LearningUnit boundaries disagree. Do not invent precedence beyond the principle that reliable LearningUnits are the primary structural signal. Define and test explicit conflict behavior before implementing that edge case.

### 5.4 Study Plan generation flow

1. Obtain the candidate LearningUnits and prerequisite relationships.
2. Build the prerequisite dependency graph.
3. Detect cycles and report them explicitly.
4. Topologically order eligible units.
5. Among currently eligible units, balance difficulty and use document order as tie-breaker.
6. Create Study Plan lesson records with unit IDs and existing learning metadata.
7. Group lessons into milestones using current defaults.
8. Create checkpoints using the current difficulty-based mapping.
9. Validate ordering and references.
10. Persist the resulting plan atomically.

### 5.5 Cross-representation validation flow

Inputs:
- Book lesson collection, including each lesson's `unit_id`.
- Study Plan lesson collection, including each lesson's `unit_id`.
- LearningUnit metadata needed to determine whether a unit is eligible/teachable.

Validation categories:
- `BOOK_LESSON_MISSING_UNIT`
- `PLAN_UNIT_NOT_IN_BOOK`
- `BOOK_UNIT_NOT_IN_PLAN`
- `DUPLICATE_BOOK_UNIT_MAPPING`
- `DUPLICATE_PLAN_UNIT_MAPPING`
- `AMBIGUOUS_UNIT_MAPPING`

These are proposed stable diagnostic codes. Exact names may be adjusted to existing error/diagnostic conventions.

The validator should return a result rather than silently changing data. A caller may decide whether a particular issue is warning-level or processing-blocking. The initial implementation should at minimum make all mismatches observable and testable.

## 6. Persistence design

### 6.1 Current-plan invariant

For the initial implementation:

```text
UNIQUE(lp_study_plans.document_id)
```

Saving a plan should occur in one database transaction:

1. Validate the incoming plan sufficiently to avoid persisting an invalid structure.
2. Locate the existing current plan for the document.
3. Replace it and its dependent lesson/milestone/checkpoint rows, or use an equivalent upsert strategy consistent with ORM relationships.
4. Commit only after all parent and child writes succeed.
5. Roll back the entire replacement on failure.

The implementation must verify actual foreign-key and cascade behavior before choosing delete order. Do not rely on ORM cascade assumptions without tests.

### 6.2 Migration considerations

- Before adding a unique constraint, inspect existing data for documents with multiple plan rows.
- Define a deterministic cleanup/retention policy for duplicates; do not arbitrarily delete rows.
- If existing duplicate plans must be preserved, use a deliberate migration decision (for example, select a current row and archive/remove the others only with an approved policy).
- Add the unique constraint after the data is reconciled.
- Ensure the migration is safe for the project's supported database engine(s).

### 6.3 Historical plans

Historical plan versioning is not part of this first design. If needed later, introduce explicit version fields and a deterministic current-version marker or pointer. A query that returns the first row is not an acceptable version-selection policy.

## 7. API design

Extend the existing Study Plan lesson response with:

- `learning_objectives`
- `prerequisites`

Use the field names/types already defined in the domain model and existing API conventions. Preserve current fields and response shape as much as possible.

Expected behavior:
- Objectives are returned in their stored order.
- Prerequisites are returned in their stored order and use the existing identifier representation.
- Empty values serialize consistently with current API conventions (confirm whether the project uses empty arrays or null before implementation).
- Missing optional metadata must not cause the endpoint to fail.
- No new endpoint is required by this design.

The exact response schema, serialization model, and compatibility constraints must be verified in the current route implementation before code changes.

## 8. Error handling and observability

- Prerequisite cycles must remain explicit errors/diagnostics.
- Missing or ambiguous Book-to-LearningUnit associations must be reported.
- Integrity validation should provide document ID, relevant LearningUnit IDs, and affected Book/Plan lesson identifiers where available.
- Persistence failures must roll back the complete plan replacement.
- Deterministic retrieval must not depend on unspecified database ordering.
- Avoid logging full document content or question/solution payloads when reporting structural validation failures.

Severity policy (proposed):
- Missing mapping for a teachable unit: error.
- Missing mapping for a non-teachable/structural unit: informational or ignored according to explicit eligibility rules.
- Duplicate mapping: error unless a documented one-to-many relationship is intentionally supported.
- Order-based fallback: warning/diagnostic, not automatically a failure.
- Null Book lesson unit ID: warning or error based on whether the lesson is expected to map.

## 9. Testing strategy

### 9.1 BookAssembler tests

- Explicit chapter and lesson anchors.
- No anchors: heuristic fallback.
- Chapter anchors missing but lesson anchors present.
- Mixed-quality or repeated headings.
- Lessons spanning multiple pages.
- Pages before the first anchor and after the last anchor.
- Source-node-overlap unit matching.
- Order-based fallback matching.
- No matching unit (null `unit_id`).
- Ambiguous matches and diagnostic output.
- Stable page/item order.

### 9.2 SequenceBuilder tests

- Prerequisite-respecting topological order.
- Difficulty balancing among currently available lessons.
- Document-order tie-breaking.
- Cycle detection and error reporting.
- Existing milestone batch-size and minimum-size behavior.
- Difficulty-boundary milestone splits.
- Difficulty-based checkpoint type.
- No prerequisite violation across milestone boundaries.
- Empty and module-only input behavior consistent with current supported behavior.

### 9.3 Integrity validator tests

- Exact one-to-one Book/Plan unit match.
- Plan unit absent from Book.
- Eligible Book unit absent from Plan.
- Null Book lesson unit ID.
- Duplicate Book mapping.
- Duplicate Plan mapping.
- Structural/non-teachable unit exclusion.
- Multiple simultaneous defects.
- Stable diagnostic codes and identifiers.
- Validator does not mutate either input.

### 9.4 Repository tests

- First plan save.
- Second save for same document replaces current plan.
- Parent and all child collections reflect the replacement.
- No orphan child records.
- Injected failure rolls back parent and child writes.
- Retrieval returns exactly one deterministic current plan.
- Unique constraint rejects duplicate current plans.
- Migration handles pre-existing duplicate rows according to the approved policy.

### 9.5 API tests

- Existing response fields remain present.
- Learning objectives are included.
- Prerequisites are included.
- Empty objectives/prerequisites serialize consistently.
- Lesson ordering is deterministic.
- Missing plan behavior remains compatible with existing API semantics.

## 10. Acceptance criteria

The work is complete when all of the following are true:

1. Book structure remains Chapter → Lesson → Page → Item.
2. Reliable LearningUnit structure is preferred over arbitrary page-count segmentation.
3. Heuristic fallback continues to support documents without usable anchors.
4. Book lesson unit associations use source-node overlap first and expose fallback/unmatched cases.
5. A validator reports all required Book/Study Plan mapping discrepancies.
6. Eligibility rules distinguish structural/non-teachable units from teachable units.
7. Reprocessing a document leaves exactly one current Study Plan.
8. Study Plan replacement is atomic, including all child records.
9. Retrieval is deterministic and enforced by the database invariant.
10. The Study Plan API returns learning objectives and prerequisites without breaking existing fields.
11. Automated tests cover the Book, sequence, integrity, persistence, and API cases above.

## 11. Implementation sequence

| Phase | Deliverable | Depends on |
|---|---|---|
| 0 | Inspect current models, route schemas, ORM relationships, migrations, and tests; confirm unit eligibility rules | None |
| 1 | Study Plan persistence invariant, migration, transactional replacement, deterministic retrieval | Phase 0 |
| 2 | Book ↔ Study Plan integrity validator and diagnostics | Phase 0 |
| 3 | BookAssembler alignment with LearningUnit structure and fallback diagnostics | Phase 0, Phase 2 |
| 4 | Add objectives and prerequisites to Study Plan API response | Phase 0 |
| 5 | Evaluate chapter/objective-aware milestone grouping | Phases 2–4; optional |

Phases 1, 2, and 4 can proceed largely independently after the initial code inspection. Phase 3 should use the validator as a regression guard. Phase 5 is a later enhancement, not a blocker for the core requirements.

## 12. Resolved owner decisions

The implementation direction is defined by
`docs/chatgpt/decisions/book_studyplan_owner_decisions.md`. The previously open
decisions are resolved as follows:

1. `LESSON` and `TOPIC` are normal teachable units expected in both Book and Study Plan. `MODULE` and `COURSE` are structural by default. Module-only sequencing is an explicit degraded mode only when no eligible lesson/topic units exist; `COURSE` is never eligible by default.
2. Reliable LearningUnit source-node boundaries take precedence over headings. Ambiguous boundaries remain unresolved and produce diagnostics; page slices may preserve the same source page number across multiple lessons.
3. The long-term invariant is one current Study Plan per document enforced by a unique `lp_study_plans.document_id` constraint. Disposable development duplicates may be reset; valuable shared-environment duplicates require inspection and owner-approved cleanup before migration.
4. Integrity severity follows the owner decision table: eligible mapping defects, duplicate mappings, and ambiguous eligible mappings are errors; structural omissions are informational or warnings; order fallback is a warning.
5. Missing `learning_objectives` and `prerequisites` serialize as empty arrays, never `null`.
6. Chapter-aware milestone grouping remains a later enhancement and is not part of the initial consistency/persistence work.

The implementation must still verify environment-specific duplicate data,
database behavior, and current consumer compatibility before changing runtime
behavior. No product decision should be inferred beyond the owner decision
document.

## 13. Source basis and limitations

This design is grounded in the discussion document and its recorded source-review observations:

- [Book hierarchy and Study Plan discussion](../ideas/book_studyplan_discussion.md)
- [Book model](https://github.com/balajit/learning_platform/blob/main/src/learning_platform/models/book.py)
- [BookAssembler](https://github.com/balajit/learning_platform/blob/main/src/learning_platform/stages/book_assembler/assembler.py)
- [Sequence builder](https://github.com/balajit/learning_platform/blob/main/src/learning_platform/stages/sequence_builder/sequencer.py)
- [Study Plan repository](https://github.com/balajit/learning_platform/blob/main/src/learning_platform/infrastructure/persistence/repositories/sequence.py)
- [Study Plan ORM models](https://github.com/balajit/learning_platform/blob/main/src/learning_platform/infrastructure/persistence/models/sequence.py)
- [Study Plan read route](https://github.com/balajit/learning_platform/blob/main/src/learning_platform/api/routes/documents_read.py)

The discussion was based on source inspection, not runtime validation. This document is a proposed requirements/design specification, not evidence that the requirements have been implemented or tested. Verify current code and database behavior before implementation, especially migration compatibility, cascade behavior, API schemas, and LearningUnit eligibility.
