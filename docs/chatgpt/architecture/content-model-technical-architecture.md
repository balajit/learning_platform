# Learning Platform Content Model — Technical Architecture

**Date:** 2026-12-01  
**Status:** Proposed target architecture for coding-agent implementation planning.  
**Runtime:** Existing FastAPI / Pydantic v2 / SQLAlchemy / Alembic LP service.  
**Database:** Existing LP database and `alembic.lp` chain.  
**Service boundary:** LP is an LP-owned backend-to-backend service. `lp_courses` and reusable content are canonical LP entities. The component dependency is one-way: `master-it-backend → learning_platform`. Student/user identity, enrollment, attempts, progress and personalization remain in the separate host backend; LP has no code, runtime, persistence, or authentication dependency on that backend.

## 1. Architectural decisions

1. Keep LP as the system of record for reusable learning content.
2. Keep the existing CanonicalDocument pipeline as the source-ingestion and structural-normalization path.
3. Add a first-class immutable DocumentRevision boundary. A source document is a long-lived identity; each successful processing publication is a revision.
4. Make LearningUnit the canonical pedagogical hierarchy.
5. Normalize unit relationships, objectives, concept mappings and source-node references.
6. Keep Book as a reading/presentation projection and StudyPlan as a sequence projection. Neither defines a second canonical content identity.
7. Add a common LearningActivity envelope for reusable learning interactions and question definitions.
8. Do not persist student-specific state in LP.
9. Preserve existing endpoint contracts while adding versioned content APIs.
10. Use the existing `alembic.lp` chain and ADR-0002 rules.

## 2. Component architecture

```mermaid
flowchart TD
  MB[master-it-backend] -->|backend-to-backend content requests| API[Learning Platform API]
  UI[Admin / authoring UI] --> API
  API --> AUTH[JWT + content authorization]
  AUTH --> APP[Content application services]
  APP --> COURSE[Course / curriculum service]
  APP --> DOC[Document + revision service]
  APP --> UNIT[LearningUnit service]
  APP --> OBJ[Objective / concept service]
  APP --> ACT[Activity authoring service]
  APP --> PROJ[Book / StudyPlan projection service]
  DOC --> PIPE[Existing document pipeline]
  PIPE --> DOC
  COURSE --> DB[(LP database)]
  DOC --> DB
  UNIT --> DB
  OBJ --> DB
  ACT --> DB
  PROJ --> DB
  MB -->|learner state remains host-owned| MBDB[(Host backend DB)]
```

### 2.1 Layer responsibilities

| Layer | Modules (proposed) | Responsibility |
|---|---|---|
| API | `api/routes/content_courses.py`, `content_documents.py`, `content_units.py`, `content_objectives.py`, `content_concepts.py`, `content_activities.py` | HTTP validation, auth dependency, response mapping |
| Application | `application/content/*` | Transaction orchestration, authorization policy, lifecycle rules |
| Domain | Existing `models/document.py`, `learning_unit.py`, `concept.py`, `book.py`, `sequence.py`; new `objective.py`, `activity.py` | Typed domain objects and invariants |
| Persistence | Existing repositories plus `document_revision`, `objective`, `activity` repositories | SQLAlchemy persistence, association queries, transactions |
| Pipeline | Existing `pipeline/document`, stages, BookAssembler, SequenceBuilder | Extract/normalize/enrich/build projections |
| Integration | Inbound API contract | Accept caller-supplied authorization and opaque external references as protocol data; do not import, call, query, or authenticate against `master-it-backend` |
| Presentation | Existing mappers | Build student-safe content projections; never include private answer keys |

Dependency direction: API → application → domain/repository interfaces. Pipeline stages produce domain objects and call application/repository ports; domain modules do not import FastAPI or SQLAlchemy.

## 3. Aggregate and identity rules

### 3.1 Aggregate roots

- **Course:** owns course metadata and ordered curriculum membership.
- **SourceDocument:** owns source metadata and revisions.
- **DocumentRevision:** immutable canonical extraction result.
- **LearningUnit:** stable pedagogical identity within a revision.
- **LearningObjective:** reusable measurable outcome.
- **Concept:** knowledge identity within a course/document scope.
- **LearningActivity:** reusable activity definition with a typed payload.
- **Book:** presentation projection generated from a revision.
- **StudyPlan:** sequence projection generated from units and prerequisite graph.

All cross-aggregate references use UUIDs. Database FKs are required for same-database relationships. Cross-service course references use explicit opaque external identifiers and no cross-service FK; LP treats them as caller-supplied protocol data and does not resolve host-backend records.

### 3.2 Course identity

The host backend currently uses integer `courses.id`; LP uses UUID `lp_courses.id`. These are distinct service identities. Do not cast or reinterpret one as the other.

Proposed LP columns:
- `lp_courses.id UUID`: LP primary key generated and owned by LP.
- Keep legacy ownership columns only where required for compatibility; do not add backend-owned identifiers to LP entities.

**Existing compatibility behavior:** a host application may already derive or store references to LP UUIDs, but that mapping belongs entirely to the caller. LP does not persist or interpret the caller's course identifiers and must not re-key its own UUIDs.

### 3.3 Canonical document revision

- `lp_documents` remains source identity and current metadata.
- `lp_document_revisions` stores immutable processing outputs.
- `lp_document_nodes` stores normalized node identity/index and typed content per revision. The revision's full canonical tree may remain in JSON initially for pipeline compatibility; node rows are the relational reference/index layer.
- `lp_documents.active_revision_id` points to the current published revision.
- Failed processing runs remain process records and do not change active revision.

Node ID uniqueness: (`revision_id`, `node_id`). Source node references always include revision identity.

## 4. Proposed relational schema

The following is a logical target schema, not a ready-to-run migration. Existing tables are marked **existing**; new tables/columns are marked **proposed**. Use UUID PKs, timezone-aware timestamps, named constraints and JSON only for flexible typed payloads/metadata.

### 4.1 Course and source

| Table | Columns | Constraints / notes |
|---|---|---|
| `lp_courses` (existing + extend) | `id UUID PK`, `title`, `description`, `difficulty`, `status`, legacy ownership compatibility columns where required, timestamps | LP-owned canonical course aggregate; no backend-specific external-ID columns. |
| `lp_course_units` (proposed) | `course_id UUID FK`, `unit_id UUID FK`, `display_order INT`, `is_required BOOL`, timestamps | PK (`course_id`, `unit_id`); unique (`course_id`, `display_order`). |
| `lp_book_shelf` (existing) | `id UUID PK`, `course_id UUID FK`, `name`, timestamps | Existing course grouping. |
| `lp_book_shelf_documents` (existing) | `book_shelf_id UUID FK`, `document_id UUID FK` | Composite PK. |
| `lp_documents` (existing + extend) | `id UUID PK`, `source`, `source_type`, `title`, `owner_sub`, `metadata JSON`, `nodes JSON` (legacy/current cache), `active_revision_id UUID NULL`, timestamps | Keep source identity; active revision FK added after revision table exists. |
| `lp_document_revisions` (proposed) | `id UUID PK`, `document_id UUID FK`, `revision_no INT`, `process_id UUID NULL`, `status VARCHAR(24)`, `source_checksum VARCHAR(128)`, `content_checksum VARCHAR(128)`, `pipeline_version VARCHAR(64)`, `canonical_document JSON`, `created_at`, `published_at NULL` | Unique (`document_id`, `revision_no`); immutable after published. |
| `lp_document_nodes` (proposed) | `revision_id UUID FK`, `node_id UUID`, `parent_node_id UUID NULL`, `node_type VARCHAR(64)`, `order_index INT`, `page_no INT`, `source_location JSON`, `bbox JSON NULL`, `style JSON NULL`, `content JSON` | PK (`revision_id`, `node_id`); same-revision composite self-FK to parent; index revision/page/type. |

### 4.2 Units, objectives and concepts

| Table | Columns | Constraints / notes |
|---|---|---|
| `lp_learning_units` (existing + revise) | `id UUID PK`, `revision_id UUID FK`, `unit_type`, `title`, `description`, `difficulty`, `estimated_study_time_minutes`, `status`, `origin`, `metadata JSON` | Replace document_id with revision_id only after backfill; keep document_id compatibility during transition. |
| `lp_learning_unit_children` (proposed) | `parent_unit_id UUID FK`, `child_unit_id UUID FK`, `display_order INT` | PK(parent, child); unique(parent, display_order); parent != child; service validates type and cycles. |
| `lp_learning_unit_nodes` (proposed) | `unit_id UUID FK`, `revision_id UUID`, `node_id UUID`, `reference_role VARCHAR(32)`, `display_order INT` | Composite FK (revision_id,node_id) → document nodes; PK(unit_id, revision_id, node_id, reference_role). |
| `lp_learning_unit_prerequisites` (proposed) | `unit_id UUID FK`, `prerequisite_unit_id UUID FK`, `relationship_type VARCHAR(32)`, `weight FLOAT` | PK(unit_id, prerequisite_unit_id); no self-edge; cycle check in domain service. |
| `lp_learning_objectives` (proposed) | `id UUID PK`, `revision_id UUID FK`, `statement TEXT`, `description TEXT NULL`, `action_verb VARCHAR(64) NULL`, `taxonomy_level VARCHAR(32) NULL`, `success_criterion JSON NULL`, `status VARCHAR(24)`, `origin VARCHAR(24)`, `source_node_id UUID NULL`, `metadata JSON` | Source node composite FK to revision/node. |
| `lp_learning_unit_objectives` (proposed) | `unit_id UUID FK`, `objective_id UUID FK`, `display_order INT`, `association_role VARCHAR(32)` | Composite PK; unique order per unit. |
| `lp_concepts` (existing + revise) | `id UUID PK`, `revision_id UUID FK`, `name`, `category`, `description TEXT NULL`, `importance FLOAT`, `extraction_confidence FLOAT NULL`, `aliases JSON`, `metadata JSON` | Keep existing document_id/source arrays temporarily for compatibility. |
| `lp_concept_nodes` (proposed) | `concept_id UUID FK`, `revision_id UUID`, `node_id UUID`, `association_role VARCHAR(32)` | Composite FK to document nodes. |
| `lp_learning_unit_concepts` (proposed) | `unit_id UUID FK`, `concept_id UUID FK`, `relevance FLOAT NULL`, `display_order INT NULL` | Composite PK. |
| `lp_concept_relationships` (existing) | `id UUID PK`, `document_id`, `source_concept_id FK`, `target_concept_id FK`, `relation_type`, `weight`, `metadata JSON` | Add same-revision/course validation and unique edge constraint; migrate document_id to revision scope. |

### 4.3 Activities and projections

| Table | Columns | Constraints / notes |
|---|---|---|
| `lp_learning_activities` (proposed) | `id UUID PK`, `revision_id UUID NULL FK`, `activity_type VARCHAR(32)`, `title VARCHAR(512)`, `instructions TEXT`, `difficulty VARCHAR(24)`, `estimated_minutes INT`, `status VARCHAR(24)`, `origin VARCHAR(24)`, `payload JSON`, `answer_key JSON NULL`, `rubric JSON NULL`, `generator_metadata JSON NULL`, timestamps | Payload validated by Pydantic discriminated union. Private answer_key/rubric omitted from student-safe DTOs. revision_id null only for reusable course-level authored content. |
| `lp_activity_units` (proposed) | `activity_id UUID FK`, `unit_id UUID FK`, `display_order INT` | Composite PK. |
| `lp_activity_objectives` (proposed) | `activity_id UUID FK`, `objective_id UUID FK`, `coverage_role VARCHAR(32)` | Composite PK. |
| `lp_activity_concepts` (proposed) | `activity_id UUID FK`, `concept_id UUID FK`, `coverage_role VARCHAR(32)` | Composite PK. |
| `lp_activity_nodes` (proposed) | `activity_id UUID FK`, `revision_id UUID`, `node_id UUID`, `reference_role VARCHAR(32)` | Composite FK to source node. |
| `lp_books` (existing) | `id UUID PK`, `document_id UUID FK UNIQUE`, `book_shelf_id`, `title`, `metadata JSON` | Add `revision_id UUID FK`; one current Book projection per revision/document policy to be defined. |
| `lp_book_chapter` (existing) | `id UUID PK`, `document_id`, `book_id`, `unit_id`, `title`, `order`, `metadata JSON` | Add FKs to book/unit; make unit nullable only for explicitly structural/unmapped chapters. |
| `lp_book_lesson` (existing) | `id UUID PK`, `chapter_id FK`, `unit_id`, `title`, `order`, `metadata JSON` | Add FK to unit; validate unit revision matches Book revision. |
| `lp_book_page` (existing) | `id UUID PK`, `lesson_id FK`, `page_number`, `order`, `metadata JSON` | Unique lesson/page_number and lesson/order. |
| `lp_book_item` (existing) | `id UUID PK`, `page_id FK`, `type`, `order`, `level`, `content JSON`, `bbox JSON`, `style JSON`, `metadata JSON` | Add typed payload validation and source-node association. |
| `lp_study_plans` (existing) | `id UUID PK`, `document_id UUID FK UNIQUE`, `title`, `description`, totals, metadata | Add revision_id and optionally course_id; retain one-current-plan rule for initial rollout. |
| `lp_lessons` (existing) | `id UUID PK`, `study_plan_id FK`, `unit_id FK`, `order`, sequence snapshot fields, objectives/prerequisites JSON | Keep as sequence entry; prerequisites should be derived from normalized unit edges or persisted as a plan snapshot. |
| `lp_milestones`, `lp_checkpoints` (existing) | Existing StudyPlan grouping and checkpoint columns | Keep sequence projection semantics; do not add student results here. |

### 4.4 Learner-state exclusion list

Do not add LP tables/columns for:
- student/user profile or student ID,
- enrollment or cohort membership,
- answer submissions or attempt history,
- score, grade, completion, progress or mastery estimates,
- learner notes,
- student-owned flashcards,
- FSRS state, due dates or review history,
- personalized recommendation history.

The integrating backend may refer to LP content using UUIDs and receive content DTOs. LP does not own learner records and does not point back to or query the integrating backend's learner database. This integration is an inbound contract at LP's API boundary, not a component dependency from LP to the integrating backend.

**Owner-directed legacy schema decision:** `lp_flashcards` remains an LP-owned table, but its existing `student_id` column is to be removed in a new forward Alembic migration. Do not edit the historical `lp001` migration. Include a code comment in the new migration documenting this decision. Before applying the migration, inventory existing `student_id` values and readers and record the data-loss and downgrade/recovery implications. This decision applies only to `student_id`; it does not authorize removing `lp_flashcards` or changing its other columns.

**Cross-repository compatibility note:** the host backend still declares a legacy ORM mapping for `lp_flashcards` with `student_id` and FSRS scheduling fields. Source search found no operational call sites for that model beyond its registration/export; active user-owned flashcards use a separate table. Before applying the column migration, reconcile the stale ORM/schema expectation and any external readers. This is a compatibility requirement, not a change to LP table ownership.

## 5. Relationship diagram

```mermaid
erDiagram
  LP_COURSE ||--o{ LP_COURSE_UNIT : contains
  LP_COURSE ||--o{ LP_BOOK_SHELF : groups
  LP_BOOK_SHELF ||--o{ LP_BOOK_SHELF_DOCUMENT : includes
  LP_DOCUMENT ||--o{ LP_DOCUMENT_REVISION : revisions
  LP_DOCUMENT_REVISION ||--o{ LP_DOCUMENT_NODE : contains
  LP_DOCUMENT_REVISION ||--o{ LP_LEARNING_UNIT : defines
  LP_LEARNING_UNIT ||--o{ LP_LEARNING_UNIT_CHILD : parent
  LP_LEARNING_UNIT ||--o{ LP_LEARNING_UNIT_NODE : references
  LP_LEARNING_UNIT ||--o{ LP_LEARNING_UNIT_OBJECTIVE : maps
  LP_LEARNING_OBJECTIVE ||--o{ LP_LEARNING_UNIT_OBJECTIVE : mapped
  LP_CONCEPT ||--o{ LP_LEARNING_UNIT_CONCEPT : maps
  LP_LEARNING_UNIT ||--o{ LP_LEARNING_UNIT_CONCEPT : contains
  LP_LEARNING_ACTIVITY ||--o{ LP_ACTIVITY_UNIT : targets
  LP_LEARNING_UNIT ||--o{ LP_ACTIVITY_UNIT : used_by
  LP_LEARNING_ACTIVITY ||--o{ LP_ACTIVITY_OBJECTIVE : assesses
  LP_LEARNING_OBJECTIVE ||--o{ LP_ACTIVITY_OBJECTIVE : assessed_by
  LP_BOOK ||--o{ LP_BOOK_CHAPTER : presents
  LP_BOOK_CHAPTER ||--o{ LP_BOOK_LESSON : contains
  LP_BOOK_LESSON ||--o{ LP_BOOK_PAGE : contains
  LP_BOOK_PAGE ||--o{ LP_BOOK_ITEM : contains
  LP_STUDY_PLAN ||--o{ LP_PLAN_LESSON : sequences
  LP_LEARNING_UNIT ||--o{ LP_PLAN_LESSON : identity
```

## 6. API conventions

Base path: `/lp/api`. Existing document routes remain at `/lp/api/documents`.

- Authentication: caller-supplied authorization data may be accepted at the API boundary, but LP's authorization implementation must remain self-contained and must not call or depend on `master-it-backend` for token validation.
- Identity: use `sub` as stable principal when present; retain legacy `id` fallback only where existing compatibility requires it.
- LP resource IDs: UUID strings.
- External course IDs: opaque strings plus namespace; do not assume UUID.
- Content mutations: `If-Match: "<etag>"` or `expected_version`; return 412 on stale update.
- Lists: `limit`, `cursor`, `sort`; deterministic ordering by explicit `display_order`, then ID.
- Errors: RFC 7807-like body `{ "code", "message", "details", "trace_id" }`.
- Student-safe read: omit `answer_key`, private rubric scoring notes, internal generation prompts and private metadata.
- Authoring endpoints require content-owner/editor permission; read endpoints require course/document visibility.

## 7. API contracts

These are proposed contracts. Existing `/documents/{id}/tree`, `/units`, `/concepts`, `/study-plan`, upload and process routes remain available during additive migration.

### 7.1 Courses

#### POST `/lp/api/courses`

Request:
```json
{
  "title": "Introductory Chemistry",
  "description": "Foundational chemistry",
  "difficulty": "beginner",
  "status": "draft",
  "external_ref": {
    "system": "master-it-backend",
    "id": "42"
  }
}
```

Response 201:
```json
{
  "id": "c3b7b79d-cc3b-4b8e-a7c2-bc2c2a0f32c1",
  "title": "Introductory Chemistry",
  "description": "Foundational chemistry",
  "difficulty": "beginner",
  "status": "draft",
  "external_ref": {"system": "master-it-backend", "id": "42"},
  "version": 1
}
```

#### GET `/lp/api/courses/{course_id}/content`

Returns course metadata, ordered units, source documents, and shelves. It does not return learner progress.

#### PUT `/lp/api/courses/{course_id}/curriculum`

Request:
```json
{
  "expected_version": 3,
  "units": [
    {"unit_id": "d9f7d6b8-1a2f-4b89-9b14-1a6d70c6a001", "display_order": 0, "is_required": true}
  ]
}
```

Response 200: updated curriculum aggregate and version.

### 7.2 Documents and revisions

#### POST `/lp/api/documents`

Multipart upload or source-reference JSON. Return `doc_id`, source metadata, and initial status. Existing upload endpoint remains supported.

#### POST `/lp/api/documents/{doc_id}/process`

Existing pipeline enqueue behavior. Return 202 with `process_id`, status URL and current active revision ID (if any). Processing does not publish automatically until validation passes.

#### GET `/lp/api/documents/{doc_id}/revisions`

Returns revision number, status, pipeline version, checksums, timestamps and active flag.

#### POST `/lp/api/documents/{doc_id}/revisions/{revision_id}/publish`

Request:
```json
{"expected_active_revision_id": "b47a0000-0000-4000-8000-000000000001"}
```

Response 200: new active revision and publication timestamp. Return 409 if revision validation fails or active revision changed.

### 7.3 Learning units

#### GET `/lp/api/revisions/{revision_id}/units`

Response:
```json
{
  "revision_id": "b47a0000-0000-4000-8000-000000000002",
  "units": [
    {
      "id": "d9f7d6b8-1a2f-4b89-9b14-1a6d70c6a001",
      "unit_type": "lesson",
      "title": "Atomic Structure",
      "description": "Structure of atoms",
      "parent_id": "d9f7d6b8-1a2f-4b89-9b14-1a6d70c6a000",
      "display_order": 1,
      "difficulty": "basic",
      "estimated_study_time_minutes": 25,
      "objective_ids": ["e9f7d6b8-1a2f-4b89-9b14-1a6d70c6a001"],
      "concept_ids": ["f9f7d6b8-1a2f-4b89-9b14-1a6d70c6a001"],
      "prerequisite_unit_ids": []
    }
  ],
  "count": 1
}
```

#### POST `/lp/api/units`

Request:
```json
{
  "revision_id": "b47a0000-0000-4000-8000-000000000002",
  "unit_type": "lesson",
  "title": "Atomic Structure",
  "description": "Structure of atoms",
  "parent_id": "d9f7d6b8-1a2f-4b89-9b14-1a6d70c6a000",
  "display_order": 1,
  "source_nodes": [
    {"node_id": "a47a0000-0000-4000-8000-000000000001", "role": "primary"}
  ]
}
```

Response 201: unit DTO including version, relationships and validation status.

#### PUT `/lp/api/units/{unit_id}/relationships`

Request:
```json
{
  "expected_version": 2,
  "children": [
    {"unit_id": "d9f7d6b8-1a2f-4b89-9b14-1a6d70c6a002", "display_order": 0}
  ],
  "prerequisites": [
    {"unit_id": "d9f7d6b8-1a2f-4b89-9b14-1a6d70c6a003", "relationship_type": "required"}
  ]
}
```

Reject self-edges, duplicate edges, invalid hierarchy types, cross-revision links and prerequisite cycles.

### 7.4 Objectives

#### POST `/lp/api/objectives`

Request:
```json
{
  "revision_id": "b47a0000-0000-4000-8000-000000000002",
  "statement": "Explain how atomic number identifies an element",
  "action_verb": "explain",
  "taxonomy_level": "understand",
  "success_criterion": {"type": "rubric", "criteria": ["identifies proton count", "connects proton count to element identity"]},
  "source_node_id": "a47a0000-0000-4000-8000-000000000001"
}
```

Response 201: objective UUID, status, origin, source references and version.

#### PUT `/lp/api/units/{unit_id}/objectives`

Request contains ordered objective IDs and association roles. All objectives must be compatible with the unit's revision or explicitly reusable.

### 7.5 Concepts

#### POST `/lp/api/concepts`

Request:
```json
{
  "revision_id": "b47a0000-0000-4000-8000-000000000002",
  "name": "Atomic number",
  "category": "concept",
  "description": "Number of protons in an atom's nucleus",
  "aliases": ["proton number"],
  "source_node_ids": ["a47a0000-0000-4000-8000-000000000001"]
}
```

#### PUT `/lp/api/concepts/{concept_id}/relationships`

Request: typed relationship list with target concept IDs, relation type, weight and provenance. Validate endpoint existence, scope and cycle rules for prerequisite edges.

### 7.6 Learning activities

#### POST `/lp/api/activities`

Request:
```json
{
  "activity_type": "practice",
  "title": "Atomic number recall",
  "instructions": "Recall what determines an element's atomic number.",
  "difficulty": "basic",
  "estimated_minutes": 3,
  "status": "draft",
  "origin": "author",
  "payload": {
    "type": "short_answer",
    "prompt": "What determines an element's atomic number?",
    "reference_answer": "The number of protons in its nucleus."
  },
  "objective_ids": ["e9f7d6b8-1a2f-4b89-9b14-1a6d70c6a001"],
  "concept_ids": ["f9f7d6b8-1a2f-4b89-9b14-1a6d70c6a001"],
  "unit_ids": ["d9f7d6b8-1a2f-4b89-9b14-1a6d70c6a001"]
}
```

Response 201 is authoring DTO. Student-safe response:
```json
{
  "id": "a9f7d6b8-1a2f-4b89-9b14-1a6d70c6a001",
  "activity_type": "practice",
  "title": "Atomic number recall",
  "instructions": "Recall what determines an element's atomic number.",
  "payload": {
    "type": "short_answer",
    "prompt": "What determines an element's atomic number?"
  }
}
```

The student-safe contract must never include reference answer, correct answer, rubric private notes or generator prompt. Main backend records submission and score.

#### GET `/lp/api/activities/{activity_id}`

Returns authoring or student-safe DTO based on explicit permission/scope. Never infer student identity from content identifiers.

#### POST `/lp/api/activities/{activity_id}/publish`

Request includes `expected_version`; validates all unit/objective/concept/node associations and payload schema before status becomes published.

### 7.7 Book and StudyPlan projections

- `GET /lp/api/documents/{doc_id}/book`: ordered Book tree, page and item content, source node references and revision.
- `GET /lp/api/documents/{doc_id}/study-plan`: existing StudyPlan response plus revision, stable unit IDs and explicit prerequisite references.
- `POST /lp/api/documents/{doc_id}/validate-content`: returns structured integrity diagnostics; no implicit mutation.

## 8. Pydantic domain contracts

Illustrative interfaces; implementation should align with project naming/style and avoid introducing duplicate models.

```python
from datetime import datetime
from enum import StrEnum
from typing import Any, Protocol
from uuid import UUID
from pydantic import BaseModel, Field


class ContentStatus(StrEnum):
    DRAFT = "draft"
    REVIEWED = "reviewed"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class LearningObjective(BaseModel):
    id: UUID
    revision_id: UUID
    statement: str = Field(min_length=1)
    description: str = ""
    action_verb: str | None = None
    taxonomy_level: str | None = None
    success_criterion: dict[str, Any] | None = None
    source_node_id: UUID | None = None
    status: ContentStatus = ContentStatus.DRAFT
    origin: str = "pipeline"
    version: int = 1


class UnitNodeReference(BaseModel):
    revision_id: UUID
    node_id: UUID
    role: str = "primary"
    display_order: int = 0


class UnitPrerequisite(BaseModel):
    prerequisite_unit_id: UUID
    relationship_type: str = "required"
    weight: float = 1.0


class LearningUnitContent(BaseModel):
    id: UUID
    revision_id: UUID
    unit_type: str
    title: str
    description: str = ""
    parent_id: UUID | None = None
    display_order: int = 0
    objective_ids: list[UUID] = Field(default_factory=list)
    concept_ids: list[UUID] = Field(default_factory=list)
    source_nodes: list[UnitNodeReference] = Field(default_factory=list)
    prerequisites: list[UnitPrerequisite] = Field(default_factory=list)
    difficulty: str = "basic"
    estimated_study_time_minutes: int = 0
    status: ContentStatus = ContentStatus.DRAFT
    version: int = 1


class ContentRepository(Protocol):
    async def get_unit(self, unit_id: UUID) -> LearningUnitContent | None: ...
    async def save_unit(self, unit: LearningUnitContent, *, expected_version: int | None) -> LearningUnitContent: ...


class ContentValidator(Protocol):
    async def validate_revision(self, revision_id: UUID) -> list["ContentIssue"]: ...
    async def validate_unit_graph(self, revision_id: UUID) -> list["ContentIssue"]: ...


class ContentIssue(BaseModel):
    code: str
    severity: str
    resource_type: str
    resource_id: UUID | None = None
    path: str = ""
    message: str
    related_ids: list[UUID] = Field(default_factory=list)


class ActivityPayload(Protocol):
    """Pydantic discriminated-union payload variants; each type validates itself."""


class LearningActivity(BaseModel):
    id: UUID
    activity_type: str
    title: str
    instructions: str = ""
    payload: dict[str, Any]
    unit_ids: list[UUID] = Field(default_factory=list)
    objective_ids: list[UUID] = Field(default_factory=list)
    concept_ids: list[UUID] = Field(default_factory=list)
    source_nodes: list[UnitNodeReference] = Field(default_factory=list)
    status: ContentStatus = ContentStatus.DRAFT
    origin: str = "author"
    version: int = 1
```

Production implementation should use concrete typed payload classes and `Annotated[Union[..., ...], Field(discriminator="type")]`, not the illustrative generic payload dictionary.

## 9. Application component interfaces

| Interface | Key operations | Transaction / invariant |
|---|---|---|
| `CourseContentService` | create_course, get_course_content, set_curriculum, map_external_course | external mapping unique; course-unit order unique |
| `DocumentRevisionService` | create_revision, stage_pipeline_result, validate_revision, publish_revision, list_revisions | published revision immutable; failed run cannot switch active revision |
| `LearningUnitService` | create/update unit, set_parent, set_children, set_prerequisites, list_tree | same revision, valid type hierarchy, acyclic prerequisite graph |
| `ObjectiveService` | create/update objective, attach_to_unit, detach_from_unit | stable IDs; source-node provenance valid |
| `ConceptService` | create/update concept, attach_to_unit, add_relationship, merge_alias | unique scoped identity; valid endpoints and typed edge |
| `LearningActivityService` | create/update activity, validate_payload, map_objectives, publish, get_student_safe | private answer fields never leak; references resolve |
| `BookProjectionService` | build_book, get_book, validate_book | Book lesson/unit and item/node mappings are valid |
| `StudyPlanProjectionService` | build_plan, get_plan, validate_plan | order and prerequisite constraints; no learner outcomes |
| `ContentAuthorizationService` | can_read, can_edit, assert_owner | uses JWT principal/course rights; does not query learner profile |

Repositories should be narrow and persistence-specific:
- `CourseRepository`
- `DocumentRepository`, `DocumentRevisionRepository`, `DocumentNodeRepository`
- `LearningUnitRepository`
- `LearningObjectiveRepository`
- `ConceptRepository`
- `LearningActivityRepository`
- Existing Book and StudyPlan repositories

## 10. Validation rules

1. Every unit belongs to one revision; parent and child must belong to the same revision.
2. Parent unit type must be a valid predecessor of child unit type. Define compatibility matrix in domain code.
3. No unit may parent itself; parent graph must be acyclic.
4. Prerequisite graph must be acyclic. A unit cannot be its own prerequisite.
5. Every source-node reference must resolve by (`revision_id`, `node_id`).
6. Objective source nodes must resolve within objective revision.
7. Activity source nodes, units, objectives and concepts must resolve and be scope-compatible.
8. A concept relationship must reference two valid concepts in an allowed scope; prerequisite edges must be acyclic.
9. A Book lesson's unit must belong to the Book revision; any null mapping must be explicitly classified as structural/unmapped.
10. StudyPlan lesson unit IDs must exist in the plan revision; prerequisite IDs must be present or explicitly represented as external prerequisites.
11. Published activities require a valid payload and required answer/rubric fields for the question type.
12. Student-safe DTOs must be tested to ensure private fields are absent.

## 11. Migration and compatibility strategy

Use additive, backfill-first migrations. Do not alter legacy behavior in one step.

1. Add new tables: revisions, node index, course-unit mapping, normalized unit edges, objectives, associations, and activities.
2. Add nullable revision and external mapping columns to existing tables.
3. Backfill each current document as revision 1 and node index rows from canonical document JSON.
4. Backfill unit parent/children/prerequisite associations and node references from current JSON arrays.
5. Backfill objectives from unit string lists and ObjectiveAnnotations. Generate stable UUIDs and retain source provenance when known; mark provenance unknown where unavailable.
6. Backfill concept-to-unit/node associations from source_unit_ids/source_node_ids JSON.
7. Backfill Book and StudyPlan revision links and unit mappings. Report orphan/ambiguous rows; do not fabricate relationships.
8. Add FKs, unique constraints and non-null constraints only after audit passes.
9. Add new APIs; preserve existing route response fields.
10. Deprecate legacy JSON relationship fields only after all readers/writers are migrated and telemetry confirms no usage.
11. Keep learner-state tables in main backend. No learner table migration is included in LP.
12. Add a compatibility test proving old document upload/process/read routes still work.

## 12. Security and privacy

- LP may accept a compatible signed-token format at its API boundary, with verification keys and policy configured locally; it does not call the integrating backend to validate tokens.
- The token subject identifies the actor/content owner; it is not a student record.
- No student profile lookup is required for content APIs.
- Authoring endpoints require edit permission.
- Correct answers, answer keys and private rubrics are server-only until the main backend's submission flow explicitly requests post-submission feedback.
- Do not trust course IDs supplied by a client without verifying external mapping and caller authorization.
- Avoid logging answer keys or sensitive learner payloads.
- Content API must not return learner progress because LP does not own it.

## 13. Test architecture

- Domain tests: hierarchy, relationship cycles, typed activity payloads, objective semantics.
- Repository tests: FK behavior, composite node references, order uniqueness, optimistic concurrency.
- Application tests: revision publish transaction, failed publish rollback, authorization.
- API tests: contract schemas, status codes, pagination, student-safe answer-key exclusion.
- Migration tests: upgrade from current LP head, backfill correctness, FK integrity, SQLite/PostgreSQL behavior.
- Compatibility tests: existing document tree/units/concepts/StudyPlan endpoints and pipeline output.
- Integration test: an integrating backend's opaque course reference resolves to the LP course contract without any host-backend persistence lookup.

## 14. Open design decisions requiring owner confirmation

The following are intentionally surfaced rather than silently assumed:
1. Can a single LP course be mapped to exactly one integrating-system course reference, or must LP support multiple external aliases?
2. Can a LearningUnit be reused across multiple course curricula, or should curriculum membership be the only reuse mechanism?
3. Are documents allowed to be shared across courses and owners?
4. Should objective/concept identities be revision-scoped or stable across document revisions with explicit supersession?
5. Should one active Book/StudyPlan exist per document or per document revision?
6. Which activity types are authorable by humans in the first release versus pipeline-generated only?
7. Does LP need a public/student-safe content API directly, or will an integrating backend proxy all student-facing reads?

Until confirmed, the implementation should use the conservative defaults in the requirements: LP-generated course and content UUIDs, revision-scoped extraction artifacts, stable unit UUIDs within a revision, and the integrating backend as the student-facing orchestration boundary. LP does not persist the integrating backend's course mappings.


## 12. Authoritative service-boundary clarification (2026-12-02)

This section supersedes any earlier wording in this document that suggests LP stores, validates, or depends on identifiers owned by `master-it-backend`.

**LP is an independent component. Its domain, schema, APIs, and runtime must not reference or depend on entities or identifiers owned by another application.** In particular:

- No backend course IDs, user IDs, student IDs, tenant IDs, or other backend-owned identifiers in LP entities or tables.
- No cross-service foreign keys, backend-specific external-ID mapping columns, or backend-specific domain concepts.
- No requirement for LP to validate a JWT issued by `master-it-backend` or understand its claims. Authentication at an integration boundary must not introduce a backend dependency into LP's domain. Any future transport/security adapter must remain generic and independently replaceable.
- LP owns and exposes its own UUID entities and stable content APIs. It knows only LP identities and content.
- `master-it-backend` is the dependent application. It may store LP UUIDs as references, call LP APIs, and map its own learner/course context to LP content. That mapping and orchestration belong entirely to the backend.

**Dependency direction:** `master-it-backend → LP`; never `LP → master-it-backend`.

### Course identity

An LP Course is a native LP content aggregate with an LP-generated UUID. Remove the proposed `external_system` / `external_course_id` mapping from LP's target model. The backend maintains any mapping between its course records and LP Course UUIDs.

### Flashcards

- LP owns reusable flashcard content/seeds as ordinary LP content, independent of any learner.
- LP flashcard entities must not contain `student_id`, backend user references, FSRS scheduling fields, review history, or other learner state.
- The backend owns student-created/personal flashcards, learner edits, assignment/deck state, FSRS scheduling, due dates and review history. It may copy or reference LP flashcard content using LP identifiers.
- Do not remove the LP flashcard-content concept. Inspect the current runtime model and data before designing any migration from the legacy convenience table.

### Integration contract

The backend calls LP using LP resource identifiers and LP-defined API contracts. Backend-specific authorization, learner resolution, course mapping, progress and personalization are handled by the backend. LP must remain usable by another client without adopting backend-specific entities or claims.
