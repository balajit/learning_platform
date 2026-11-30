# Book Hierarchy and Study Plan Discussion

**Date:** 2026-11-30  
**Repository reviewed:** [balajit/learning_platform](https://github.com/balajit/learning_platform)  
**Scope:** Book hierarchy, BookAssembler, Study Plan generation, and persistence/API observations.

## Context

Learning Platform was originally developed as a module inside `master-it-backend`. As it grew, it was extracted into the standalone `learning_platform` project. The embedded copy inside the backend has since been deleted, and the local integration was tested.

The intended architecture is for the standalone Learning Platform repository to be the single source of truth for its implementation.

This discussion reviews the Book hierarchy and Study Plan in that extracted project.

## 1. Book hierarchy

The current canonical structure is:

```text
CanonicalBook
└── Chapter
    └── Lesson
        └── Page
            └── Item
```

The model documentation describes the approximate relationship to LearningUnits:

- Chapter ≈ LearningUnit MODULE / COURSE
- Lesson ≈ LearningUnit LESSON / TOPIC
- Page = a page-number slice of the lesson's document nodes
- Item = a typed content block on the page

The Book is a content and navigation representation of the processed document. It preserves page structure and ordered content while organizing it into chapters and lessons.

The content item model supports typed blocks including:

- Text and headings
- Images
- Tables
- Equations
- Code
- Lists
- Form areas
- Questions, including options, blanks, statements, solutions, explanations, and points

### Assessment

The overall hierarchy is a good fit for representing document content. It should remain distinct from the Study Plan.

The main concern is how the hierarchy is assembled and aligned with LearningUnits:

- The assembler uses explicit chapter and lesson heading anchors when available.
- When chapter anchors are unavailable, it uses page-count heuristics (approximately 4–6 pages per lesson and approximately five lessons per chapter).
- When lesson anchors are present, the document switches to heading-driven lesson segmentation. Pages without anchors are absorbed into surrounding lessons.
- Unit matching is performed separately from segmentation. It uses source-node overlap first and an order-based fallback.
- A Book lesson can therefore have a null `unit_id`, or an order-based association that deserves validation.

### Recommendation

Keep the hierarchy, but strengthen the relationship between Book segmentation and LearningUnit boundaries.

Use LearningUnits as the primary structural anchors when they are reliable. Use page segmentation to organize the content under those units. Retain heuristic segmentation as a fallback for documents that do not produce useful LearningUnits.

Add tests for mixed-quality headings, missing anchors, lessons spanning pages, and Book lessons that cannot be matched to LearningUnits.

Implementation reference: [BookAssembler](https://github.com/balajit/learning_platform/blob/main/src/learning_platform/stages/book_assembler/assembler.py) and [Book models](https://github.com/balajit/learning_platform/blob/main/src/learning_platform/models/book.py).

## 2. Study Plan

The Study Plan represents a learning sequence rather than the document's content hierarchy.

Its structure is:

```text
StudyPlan
├── Lessons
├── Milestones
└── Checkpoints
```

- A Study Plan Lesson represents a learning activity and references a LearningUnit.
- A Milestone groups lessons and carries an estimated duration.
- A Checkpoint is associated with a milestone and represents an assessment point.

The sequence builder has several useful properties:

- Uses topological sorting to respect prerequisite relationships.
- Balances difficulty when multiple lessons are available.
- Uses document order as a tie-breaker.
- Detects prerequisite cycles rather than silently dropping them.
- Generates milestones and checkpoints.

The current milestone grouping uses a default batch size of four and also splits at difficulty changes, subject to a minimum batch size of two. Checkpoint type is selected based on difficulty (for example, self-test for basic, quiz for intermediate, and practice for advanced).

### Assessment

The Study Plan is conceptually separate from the Book, which is the right direction.

Difficulty-based grouping is not necessarily the same as pedagogical or conceptual grouping. For example, basic and intermediate lessons may belong to the same chapter or conceptual unit, but the current algorithm can split them into different milestones.

### Recommendation

Keep the current grouping as a baseline. Consider chapter-aware milestone grouping in a future iteration, using Book chapter membership and LearningUnit hierarchy as additional signals while preserving prerequisite constraints.

Implementation reference: [sequence builder](https://github.com/balajit/learning_platform/blob/main/src/learning_platform/stages/sequence_builder/sequencer.py).

## 3. Relationship between Book and Study Plan

The two representations serve different purposes:

- **Book:** Where is the content?
- **Study Plan:** What should the learner study, and in what order?

They are connected primarily through shared LearningUnit IDs. This is preferable to merging them into one hierarchy.

The desired conceptual relationship is:

```text
Canonical Document
├── Book
│   └── Chapter → Lesson → Page → Item
└── Study Plan
    └── Lesson → Milestone → Checkpoint

Book lessons and Study Plan lessons
             │
             └── Shared LearningUnit IDs
```

The shared LearningUnit identity should become an explicit contract between the two representations.

### Recommendation

Add a consistency check that compares Book lesson unit IDs with Study Plan lesson unit IDs. It should report:

- Study Plan lessons whose LearningUnits are absent from the Book.
- Book lessons that have no corresponding Study Plan lesson, where one is expected.
- Duplicate or ambiguous mappings.
- Book lessons with missing `unit_id` values.

The check should distinguish legitimate omissions (such as structural or non-teachable units) from actual mapping defects.

## 4. Issues identified in the code review

These are source-review findings and recommendations, not confirmed runtime failures.

### 4.1 Study Plan persistence and retrieval

**Priority: High**

In `StudyPlanRepository.save_plan()`, the repository inserts a Study Plan and its child records. It does not first replace or remove an existing plan for that document.

The `lp_study_plans.document_id` column is indexed but is not declared unique. `find_by_document()` returns the first matching row without an explicit ordering.

This creates a potential stale-plan problem when a document is processed more than once: multiple plans can exist, and retrieval is not deterministic.

**Recommendation:** Define an explicit one-current-plan-per-document policy. Implement transactional replacement, or introduce plan versioning with a deterministic current-plan lookup. Ensure child records are handled consistently when replacing a plan.

References:
- [Study Plan repository](https://github.com/balajit/learning_platform/blob/main/src/learning_platform/infrastructure/persistence/repositories/sequence.py)
- [Study Plan ORM models](https://github.com/balajit/learning_platform/blob/main/src/learning_platform/infrastructure/persistence/models/sequence.py)

### 4.2 Book-to-Study-Plan consistency

**Priority: High**

Both Book lessons and Study Plan lessons reference LearningUnits, but the review did not identify an explicit invariant ensuring that each planned lesson maps to the appropriate Book lesson.

Independent segmentation and unit matching can cause the two representations to diverge.

**Recommendation:** Add mapping-integrity validation and surface unmatched, missing, duplicate, and null unit references.

### 4.3 Study Plan API completeness

**Priority: Medium**

The Study Plan lesson model contains learning objectives and prerequisites. The reviewed `GET /{doc_id}/study-plan` response does not expose those fields in its lesson response.

As a result, API consumers cannot directly use all the sequencing and learning information generated by the builder.

**Recommendation:** Consider exposing learning objectives and prerequisites in the response, along with the existing lesson information.

Reference: [documents_read.py](https://github.com/balajit/learning_platform/blob/main/src/learning_platform/api/routes/documents_read.py).

### 4.4 Milestone semantics

**Priority: Design consideration**

Milestones are currently generated primarily from lesson count and difficulty changes, not from chapter boundaries or explicit learning objectives.

**Recommendation:** Consider Book chapter membership and LearningUnit hierarchy as grouping signals. Preserve prerequisite ordering and avoid assuming that every chapter must map to exactly one milestone.

## 5. Recommended order of work

| Priority | Work |
|---|---|
| 1 | Fix Study Plan replacement/versioning and deterministic retrieval |
| 2 | Add Book ↔ Study Plan mapping integrity checks |
| 3 | Improve Book segmentation using LearningUnit hierarchy |
| 4 | Expose prerequisites and learning objectives through the API |
| 5 | Consider chapter-aware milestone generation |

## 6. Overall conclusion

The conceptual architecture is sound. The Book and Study Plan should remain separate representations of the same learning material:

- The Book organizes and exposes the source content.
- The Study Plan organizes learning activities and their sequence.
- LearningUnit IDs connect the two.

The most important improvement is to make those shared LearningUnit references an explicitly validated contract. This will make the Book and Study Plan more dependable as the platform evolves.

The review was based on source code on the repository's `main` branch. It was not a runtime test; no test suite was executed and no source files were changed as part of the review.
