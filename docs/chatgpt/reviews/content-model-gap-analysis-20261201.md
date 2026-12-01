# Learning Platform Content Model — Implementation Gap Review

**Date:** 2026-12-01  
**Status:** Review complete; requirements and target architecture are proposed separately.  
**Scope:** Content model and its APIs in `balajit/learning_platform`. Student identity and learner-specific state remain owned by `balajit/master-it-backend`.

## 1. Ownership boundary

### Master-it backend owns learner state

The main backend currently defines users, course enrollments, learner progress, notes, learner flashcards, practice/quiz progress, and related user-specific records. Examples in `src/database/models.py` include:

- `UserModel`, `CourseEnrollmentModel`
- `StudentProgressModel`, `UserLessonProgressModel`
- `UserPracticeProgressModel`, `UserQuizProgressModel`
- `UserNoteModel`, `UserFlashcardModel`, `FlashcardModel`
- `ItemProgressModel`

These are learner/application records. The content model must not create a second student, enrollment, learner-attempt, learner-progress, or per-student FSRS store in Learning Platform.

### Learning Platform owns reusable learning content

Learning Platform owns source documents and their parsed structure, learning units, objectives, concepts, prerequisite relationships, generated activities, book presentation structures, and reusable learning sequences.

LP may authenticate the caller and retain content-owner attribution. This is not a student profile. LP must not resolve or persist a learner profile.

### Current implementation has legacy overlap

The repositories currently contain overlapping learning-domain records. The backend has older `courses/units/sections/lessons/practices/quizzes` structures and learner progress. LP has `lp_courses`, `lp_learning_units`, `lp_study_plans`, book structures, and agent output tables. The backend also contains a learner-specific table named `lp_flashcards`, while LP migrations include a similarly named table. This is a boundary and naming risk.

**Design rule:** all new reusable learning-content behavior is implemented in LP. All learner-specific state is implemented in the main backend. Existing legacy tables are not silently dropped or migrated as part of this documentation task.

## 2. Existing LP content model

### 2.1 Canonical source document

Relevant code:

- `src/learning_platform/models/document.py`
- `src/learning_platform/infrastructure/persistence/models/document.py`
- `src/learning_platform/infrastructure/persistence/repositories/document.py`

The Pydantic canonical document is a tree of typed `DocumentNode` values. It preserves source locations, page positions, bounding boxes, style, and typed content blocks. The ORM stores `nodes` as JSON on `lp_documents`; images are stored separately.

Strengths:
- Typed content block variants and source fidelity.
- Stable UUID node IDs.
- Canonical tree and flat node lookup in the domain model.
- Document ownership via `owner_sub`.

Gaps:
- Node IDs are nested in JSON, so relational FKs cannot enforce `NodeRef` validity.
- Document reruns update the same document row in place; there is no first-class immutable content revision.
- Source metadata, extraction result, and current published content are not distinct versioned concepts.
- Content references embedded in other models cannot be validated by the database.

### 2.2 Learning units

Relevant code:

- `src/learning_platform/models/learning_unit.py`
- `src/learning_platform/infrastructure/persistence/models/learning_unit.py`
- `src/learning_platform/infrastructure/persistence/repositories/learning_unit.py`

Current hierarchy: `COURSE → MODULE → LESSON → TOPIC`. Units carry descriptions, string learning objectives, difficulty, estimated study time, source-node references, definitions, examples, figures, tables, equations, exercises, parent ID, children IDs, prerequisite IDs, and metadata.

Strengths:
- Useful pedagogical hierarchy.
- Explicit source references and content categories.
- Parent foreign key in the ORM.
- Reusable unit model consumed by downstream pipeline stages.

Gaps:
- `children_ids` and `prerequisite_ids` are JSON arrays, not relational relationships.
- The same hierarchy is also expressed by Book and StudyPlan.
- Objectives are strings, not stable, addressable learning outcomes.
- No explicit ordering/sequence relation table with uniqueness and cycle validation.
- No explicit publication/version association for the unit.
- `NodeRef.node_id` does not have an enforceable FK to a canonical node row.

### 2.3 Objectives, concepts, and skills

Relevant code:

- `src/learning_platform/models/annotation.py`
- `src/learning_platform/models/concept.py`
- `src/learning_platform/infrastructure/persistence/models/concept.py`

Objectives are detected as `ObjectiveAnnotation` and projected to string lists. Concepts have category, aliases, importance, mention count, source-node IDs, source-unit IDs, and metadata. Categories include concept, skill, vocabulary, process, fact, rule, formula, and definition.

Gaps:
- An objective has no stable ID, status, level, measurable criterion, or assessment mapping.
- A skill is only a category value on a Concept; it lacks independent skill metadata and proficiency-independent taxonomy.
- Concept-to-unit and concept-to-source-node links are partly stored in JSON.
- No explicit objective-to-concept, objective-to-skill, or activity-to-objective relationship.
- Relationship direction/semantics are not fully specified as a validated domain contract.

### 2.4 Book presentation structure

Relevant code:

- `src/learning_platform/models/book.py`
- `src/learning_platform/infrastructure/persistence/models/book.py`
- `docs/chatgpt/designs/book_studyplan_requirements_design.md`

Current hierarchy: `Book → Chapter → Lesson → Page → Item`. Item types include text, heading, image, table, equation, code, list, form area, and question.

Gaps:
- Book Chapter and Lesson `unit_id` columns are nullable and lack FKs to `lp_learning_units`.
- Item payload is generic JSON and its shape is not enforced by the relational schema.
- Book is a presentation projection but can look like a competing canonical content hierarchy.
- Stable source-node provenance is not a required relational contract for every item.
- The Book model's relationship to document revisions is not versioned.

### 2.5 Study Plan and sequencing

Relevant code:

- `src/learning_platform/models/sequence.py`
- `src/learning_platform/infrastructure/persistence/models/sequence.py`
- `docs/chatgpt/designs/book_studyplan_requirements_design.md`

Current hierarchy: `StudyPlan → Lesson → Milestone → Checkpoint`. A plan lesson references a LearningUnit and includes order, objectives, prerequisites, difficulty, and estimated time. One current plan per document is enforced by a unique constraint.

Strengths:
- Sequence is distinct from Book presentation.
- Lesson-to-unit FK exists.
- Prerequisite-aware sequencing is already a pipeline concern.
- Existing Book/StudyPlan integrity validation has dedicated design and implementation.

Gaps:
- The plan lesson repeats title, description, objectives, difficulty, and time from its LearningUnit.
- Prerequisites are JSON UUID arrays, so cross-plan/document validity and acyclicity are not DB-enforced.
- StudyPlan is document-scoped, not explicitly a reusable course curriculum composed from multiple source documents.
- Plan revision history is not modeled; replacement is current-state behavior.

### 2.6 Practice and generated learning artifacts

Relevant code:

- `src/learning_platform/models/practice.py`
- `src/learning_platform/models/quiz.py`
- `src/learning_platform/infrastructure/persistence/models/agent_pipeline_outputs.py`

LP has typed domain models for practice and quizzes, plus ORM tables for generated summaries, keywords, quiz questions, practice questions, and agent flashcard seeds. Agent outputs are tied to document and lesson UUIDs.

Gaps:
- Practice, quiz, flashcard seed, summary, and keyword records use separate output tables rather than one consistent reusable activity/content contract.
- Generated question rows have lesson IDs but no FK to a canonical unit/lesson identity.
- `PracticeQuestion.source_concept_names` uses names rather than stable concept IDs.
- Question/activity-to-objective mappings are missing.
- Assessment content and learner submissions/results need a formal ownership boundary; only the content definition belongs in LP.
- Some generated artifact rows are append-oriented and lack an explicit content status, revision, review/approval, or publication lifecycle.

### 2.7 Course and document organization

Relevant code:

- `src/learning_platform/infrastructure/persistence/models/course.py`
- `src/learning_platform/infrastructure/persistence/models/book.py`
- `src/learning_platform/api/routes/courses.py`
- `src/learning_platform/api/routes/documents_write.py`

LP has UUID `lp_courses`, a BookShelf associated with an LP course, and a many-to-many shelf/document join. `lp_courses.owner_id` is an integer without a declared FK. Main backend `courses.id` is an integer; LP course IDs are UUIDs.

Gaps:
- There is no explicit stable mapping contract between main-backend course IDs and LP course IDs.
- A document may be associated with shelves, but the course → curriculum → unit relationship is not modeled as one explicit content graph.
- The current upload request accepts `course_name` and UUID `course_id`; the deprecated upload endpoint is still present.
- LP course API currently exposes list behavior; a complete content-management API is not present.

## 3. API surface review

LP app mounts:
- `/lp/api/documents`
- `/lp/api/courses`

Document routes expose document upload/process plus read representations such as canonical tree, learning units, concepts, StudyPlan, and export. Course routes list LP courses. The write routes create BookShelves. This is a pipeline/read-oriented API, not yet a complete content authoring and lifecycle API.

Missing or incomplete content API capabilities:
- Course get/create/update/archive and explicit external-course mapping.
- Document metadata and revision lifecycle operations.
- LearningUnit hierarchy and relationship management.
- Objective CRUD and unit/objective association.
- Concept CRUD/merge and typed relationship management.
- Book retrieval with stable typed item schemas and source references.
- Activity/question authoring, validation, versioning, and publication.
- Curriculum composition across multiple documents.
- Consistent list pagination, filters, ETags/optimistic concurrency, and structured validation diagnostics.

## 4. Gap register

| ID | Gap | Severity | Required direction |
|---|---|---:|---|
| CM-G01 | Course identity mismatch between main backend integer IDs and LP UUID IDs | Critical | Explicit external-course mapping; no implicit ID coercion |
| CM-G02 | Multiple overlapping content hierarchies | High | LearningUnit is canonical pedagogical identity; Book is presentation; StudyPlan is sequence |
| CM-G03 | Objectives are unstructured strings | High | Stable LearningObjective entity and measurable criteria |
| CM-G04 | Parent/child/prerequisite relationships partly stored as JSON | High | Normalized, ordered relationship tables and cycle validation |
| CM-G05 | Canonical DocumentNode references are not FK-enforceable | High | Add normalized node index/projection keyed by document revision and node ID |
| CM-G06 | Unit/concept/source mappings partly JSON-based | High | Normalized association tables |
| CM-G07 | Activity/question model is fragmented | High | Common LearningActivity envelope with typed payloads |
| CM-G08 | Content and learner-state ownership is blurred by legacy overlap | Critical | Explicit backend/LP ownership and no new learner state in LP |
| CM-G09 | Book unit mappings lack FKs | High | Add FKs after orphan audit/backfill |
| CM-G10 | Document/content revision lifecycle is missing | High | Immutable content revision and active revision pointer |
| CM-G11 | Course curriculum composition across sources is incomplete | Medium | Course curriculum and ordered unit membership |
| CM-G12 | Content authoring/lifecycle API is incomplete | High | Versioned, validated CRUD/publish APIs |
| CM-G13 | Generated artifact provenance/review state is incomplete | Medium | Activity origin, source refs, generator/version, validation and publication state |
| CM-G14 | Content API lacks a stable aggregate contract | Medium | Course content aggregate and explicit API schemas |

## 5. Constraints and non-goals

1. Do not add user/student profile, enrollment, student attempt, progress, learner notes, learner flashcard scheduling, or mastery state tables to LP.
2. Do not rewrite the document extraction pipeline or replace the canonical document model.
3. Do not collapse Book and StudyPlan into one hierarchy.
4. Do not delete or destructively migrate legacy tables as part of the first content-model increment.
5. Do not treat a concept name or array position as an identity.
6. Do not treat an AI-generated artifact as published/approved content without validation.
7. Treat the existing ADR-0002 persistence rules and Alembic LP chain as governing constraints.

## 6. Evidence paths

- `src/learning_platform/models/document.py`
- `src/learning_platform/models/learning_unit.py`
- `src/learning_platform/models/concept.py`
- `src/learning_platform/models/annotation.py`
- `src/learning_platform/models/book.py`
- `src/learning_platform/models/sequence.py`
- `src/learning_platform/models/practice.py`
- `src/learning_platform/models/quiz.py`
- `src/learning_platform/infrastructure/persistence/models/`
- `src/learning_platform/infrastructure/persistence/repositories/`
- `src/learning_platform/api/routes/documents_read.py`
- `src/learning_platform/api/routes/documents_write.py`
- `src/learning_platform/api/routes/courses.py`
- `alembic.lp/versions/lp001_baseline_all_lp_tables.py`
- `docs/adr/ADR-0002-persistence-and-schema-governance.md`
- Main-backend comparison: `balajit/master-it-backend/src/database/models.py`, `src/routers/learning.py`, `src/schemas.py`
