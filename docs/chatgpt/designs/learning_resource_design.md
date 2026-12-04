# Learning Resource and Course Aggregation — Detailed Implementation Design

**Status:** Phase 1 foundation authorized; Phase 2 authentication, authorization, API, and host integration remain separately gated  
**Date:** 2026-12-02  
**Repository:** `balajit/learning_platform`  
**Branch:** `feat/learning_resource_design`  
**Scope boundary:** Learning Resource and Course aggregation only. Book processing is a downstream integration and is deliberately excluded from this design.  
**Related architecture:** `docs/chatgpt/designs/canonical-book-domain-and-assembly-architecture.md` (context only; not a dependency)

> **Supersession note (2026-12-04):** This document records the Phase 1 domain baseline. Its earlier Phase 2 authorization/ownership gating is superseded by `docs/chatgpt/designs/organization-based-authorization-design.md` and the owner-approved Increment A plan. Organization ownership, canonical principal identity, role/group permissions, and no-backfill quarantine rules in the new design are authoritative. The Learning Resource → source document → CanonicalDocument → ResourceRevision lifecycle remains Increment B.

## 1. Purpose and domain definition

A **LearningResource** is one independently identifiable educational material. A **Course** is the instructional context that may aggregate multiple Learning Resources. The Learning Resource domain must be useful and internally complete without Book creation, Book classification, Book readiness, or Book processing being available.

Examples of distinct Learning Resources associated with one Course: University Physics; Instructor Notes — Mechanics; MIT Mechanics Notes; AP Physics 1 Course Syllabus. Each item is a separate LearningResource with its own identity, metadata, source-document association, and source-processing revision history. A Course combines them through an explicit association; it does not combine their source content.

### 1.1 Domain relationship

```text
Course
  +-- CourseLearningResource [PRIMARY_TEXTBOOK]
  |      +-- LearningResource: University Physics
  |             +-- CanonicalDocument (at most one in v1)
  |             +-- DocumentProcessingRun(s)
  |             +-- CanonicalSourceSnapshot(s)
  |             +-- ResourceRevision(s), one exact snapshot per revision
  +-- CourseLearningResource [INSTRUCTOR_NOTES]
  |      +-- LearningResource: Instructor Notes — Mechanics
  +-- CourseLearningResource [SUPPLEMENTAL_READING]
         +-- LearningResource: MIT Mechanics Notes
```

There is intentionally no Book entity, Book projection, Book process, or Book readiness object in this domain model.

### 1.2 Cardinality rules

| Relationship | v1 contract |
|---|---|
| Course → LearningResource | Many-to-many through CourseLearningResource |
| LearningResource → Course | Zero or more Courses; a resource may exist independently |
| LearningResource → CanonicalDocument | Zero or one while draft; at most one after attachment |
| CanonicalDocument → LearningResource | At most one LearningResource |
| LearningResource → ResourceRevision | One-to-many |
| ResourceRevision → CanonicalSourceSnapshot | Exactly one exact snapshot |
| CourseLearningResource → source role | One role per Course/resource association |

One LearningResource represents one independently identifiable source material and is associated with at most one CanonicalDocument in v1. A second independent document is a second LearningResource. A ResourceRevision pins one exact immutable snapshot of the resource's document and its exact processing run. It never groups unrelated materials. Multi-file composition requires a separate owner-approved design.

### 1.3 Course-specific association

A source role is contextual to a Course, not intrinsic to a LearningResource. University Physics may be the primary textbook in one Course and supplemental reading in another. Roles and ordering therefore belong on CourseLearningResource.

### 1.4 Relationship to earlier D1–D3 decisions

The corrected one-document-per-resource model supersedes the earlier D1 interpretation that allowed one ResourceRevision to contain multiple independent canonical source snapshots. That multi-snapshot membership model must not coexist with this v1 design.

The earlier D1 optional BookRevision linkage is not intrinsic to LearningResource and is deferred. The earlier D2/D3 Book-classification and projection policy is deferred in full. Learning Resource v1 does not determine whether a resource is a Book, authorize Book processing, or create Book projections. Any future Book-specific classification or routing must consume the completed Learning Resource contract.

These are architecture-scope corrections, not compatibility modes. Historical D1–D3 records remain in the decision history but are not implementation instructions for this design.

## 2. Verified repository facts and current gaps

These facts were checked against the repository branch at the stated base. The coding agent must revalidate them at implementation HEAD.

### 2.1 Course

**Existing file:** `src/learning_platform/infrastructure/persistence/models/course.py`

`CourseRow` maps to `lp_courses`. Current fields are:

- `id` UUID primary key
- `title` VARCHAR(512), required
- `description`, required
- `number_of_credits` INTEGER
- `difficulty` VARCHAR(32)
- `status` VARCHAR(32)
- `owner_id` INTEGER nullable
- `created_at` and `updated_at`

There is no `subject` or academic `level` field. Do not overload `difficulty` to mean academic level. Add distinct `subject` and `level` fields.

The ORM model is registered in `src/learning_platform/infrastructure/persistence/models/__init__.py`.

**Existing route:** `src/learning_platform/api/routes/courses.py`

`GET /lp/api/courses/` uses raw SQL and currently ignores the authenticated user. There is no dedicated Course repository or Course domain model in the inspected LP package. This route is not an adequate authorization implementation for Course association writes.

### 2.2 Canonical document and processing history

**Existing files:**

- `src/learning_platform/infrastructure/persistence/models/document.py`
- `src/learning_platform/infrastructure/persistence/models/processing_run.py`
- `src/learning_platform/infrastructure/persistence/repositories/document.py`

Existing persistence identities:

- `CanonicalDocumentRow` → `lp_documents`
- `DocumentProcessingRunRow` → `lp_document_processing_run`
- `DocumentCurrentRunRow` → `lp_document_current_run`
- `CanonicalSourceSnapshotRow` → `lp_canonical_source_snapshot`
- `DocumentProcessingRunArtifactRow` → `lp_document_processing_run_artifact`

`lp_documents` is a mutable document projection. `CanonicalSourceSnapshotRow` is the immutable canonical payload for an exact processing run. The run artifact selects the exact snapshot. A ResourceRevision must reference that exact snapshot; it must not copy canonical nodes or rely on a mutable current pointer.

Relevant existing DocumentRepository methods include `save_document`, `find_document`, `find_document_by_run`, `stage_source_snapshot`, `find_source_snapshot_by_run`, and `find_owner_sub`.

### 2.3 Upload ID versus canonical document ID

**Existing files:**

- `src/learning_platform/api/routes/documents_write.py`
- `src/learning_platform/core/source_identity.py`

The upload route creates a random UUID directory. `document_id_for_path(file_path)` derives the canonical document UUID from the resolved absolute file path (or URL string). These are different identities.

- `upload_id` identifies the upload directory and is used by the existing document process route.
- `document_id` identifies the canonical document and is derived from the source path.

The new API must return and persist these separately. Never store the upload-directory ID in `lp_learning_resource.document_id`.

The existing upload contract has mandatory Course fields and is deprecated. A Learning Resource must be creatable without a Course. Add a new resource-scoped upload route; do not silently change the legacy endpoint.

### 2.4 Downstream Book processing boundary

Book processing is outside the Learning Resource v1 dependency graph. Existing Book pipeline facts may inform a later integration design, but they do not constrain the Learning Resource entity, schema, lifecycle, service, API, or implementation sequence.

Learning Resource implementation must not invoke/enqueue Book processing; create/update/require BookProcess, BookRevision, or BookReadinessAssessment rows; add Learning Resource fields or authorization columns to Book tables; add Book-specific classification; alter Book readiness/publication/downstream agent eligibility; or require Book success before a source revision is recorded.

After Learning Resource v1 is independently implemented and verified, a separate Learning Resource–Book Integration Design may define the handoff. It must consume the completed resource contract rather than feed Book assumptions back into it.

### 2.5 Authorization gaps that affect the design

**Existing files:**

- `src/learning_platform/api/auth.py`
- `src/learning_platform/api/routes/documents_common.py`

`user_subject(user)` returns JWT `sub` when present, otherwise stringifies `id`. The existing persisted-document authorization helper returns without denial if the document row is absent or has no owner subject. That permissive behavior is not sufficient for new Learning Resource operations.

There is an identity type mismatch:

- `lp_documents.owner_sub` is nullable string.
- `lp_courses.owner_id` is nullable integer.

Never compare these values directly or assume JWT `sub` is the numeric Course owner ID. Course association writes require a canonical mapping from authenticated claims to the numeric host-user ID. If no numeric `id` claim or authoritative host identity resolver exists, fail closed and report the missing identity bridge. Do not invent a user table or mapping.

### 2.6 BookShelf is not CourseLearningResource

`BookShelfRow` and `BookShelfDocumentRow` associate a shelf with a Course and documents. They are not LearningResource identities and do not provide resource metadata, CourseLearningResource role/order, or ResourceRevision pinning. Do not rename or reuse them for this design.

### 2.7 Migration configuration

`docs/architecture-notes.md` describes Alembic schema governance from a repository-root `alembic/` directory and references migration scripts under `scripts/`. The exact `alembic/env.py` and migration wrapper paths were not retrievable at the inspected branch reference. Before implementation, locate the actual `alembic.ini`, `script_location`, versions directory, and wrapper in the current checkout. Do not invent a second migration chain.

---

## 3. Scope

### 3.1 Goals

1. Reuse existing `lp_courses` identity.
2. Allow Courses to aggregate multiple independent Learning Resources.
3. Allow one Learning Resource to be reused in multiple Courses, subject to v1 ownership policy.
4. Keep resource metadata mutable and separate from source-content revision history.
5. Associate each Learning Resource with at most one CanonicalDocument in v1.
6. Make each ResourceRevision pin one exact canonical source snapshot and processing run.
7. Store Course-specific role/order on CourseLearningResource.
8. Preserve source owner, processing-run, snapshot, and publication provenance.
9. Provide resource creation, metadata management, source ingestion, revision history, Course association, authorization, and inventory APIs.
10. Verify the Learning Resource lifecycle independently of Book processing.

### 3.2 Non-goals

- Book classification, Book projection, BookProcess, BookRevision linkage, or Book readiness.
- Changes to Book pipeline, hierarchy, persistence, poller, pagewise attachment, or downstream agent routing.
- Generalized LMS, enrollment, attendance, learner progress, grading, or adaptive curriculum.
- Course CRUD or enrollment; generic plugin/resource-type framework.
- One Learning Resource composed of multiple independent documents; multi-source Book concatenation.
- Page/chapter/range membership across documents; new parser or canonical document format.
- StudyPlan redesign; general resource readiness framework.
- DOI/ISBN/catalog integrations, licensing, or rights management.
- New user identity store or parallel Course table.

## 4. Detailed domain contract

### 4.1 Course

Course is the instructional context that aggregates Learning Resources. Reuse existing `CourseRow` and extend it with:

- `subject`: nullable VARCHAR(128), e.g. Physics.
- `level`: nullable VARCHAR(64), e.g. High school, undergraduate, graduate.

Do not repurpose existing `difficulty`, `status`, `number_of_credits`, or `owner_id`.

| Field | Type | Required | Notes |
|---|---|---:|---|
| `id` | UUID | Yes | Existing Course identity |
| `title` | VARCHAR(512) | Yes | Existing |
| `description` | TEXT/VARCHAR | Yes | Existing |
| `subject` | VARCHAR(128) | No | New |
| `level` | VARCHAR(64) | No | New academic level |
| `number_of_credits` | INTEGER | Yes | Existing |
| `difficulty` | VARCHAR(32) | Yes | Existing difficulty |
| `status` | VARCHAR(32) | Yes | Existing |
| `owner_id` | INTEGER nullable | No | Existing host owner key |
| `created_at` | TIMESTAMPTZ | Yes | Existing |
| `updated_at` | TIMESTAMPTZ nullable | No | Existing |

Do not store resource IDs in a JSON array on Course. Use the association table.

Course.subject and Course.level describe the instructional context. LearningResource.subject and LearningResource.intended_level describe the individual material. They are separate owner-maintained values: do not automatically copy, inherit, or synchronize one from the other.

### 4.2 LearningResource

LearningResource is the stable identity of one educational material, for example University Physics, Instructor Notes — Mechanics Unit, MIT Mechanics Notes, or AP Physics 1 Course Syllabus.

Fields:

| Field | Type | Required | Meaning |
|---|---|---:|---|
| `id` | UUID | Yes | Stable identity |
| `owner_sub` | VARCHAR(255) | Yes | Server-derived authenticated owner |
| `document_id` | UUID nullable | No | One CanonicalDocument; null only for draft |
| `title` | VARCHAR(512) | Yes | Owner-maintained resource title |
| `description` | TEXT nullable | No | Short description |
| `subject` | VARCHAR(128) nullable | No | Resource subject/domain |
| `intended_level` | VARCHAR(64) nullable | No | Intended audience/level |
| `tags` | JSON array of strings | Yes | Default empty array |
| `owner_notes` | TEXT nullable | No | Optional owner context |
| `created_at` | TIMESTAMPTZ | Yes | Creation time |
| `updated_at` | TIMESTAMPTZ | Yes | Last metadata/source update |

`document_id` is unique when non-null. A canonical document cannot be attached to two Learning Resources in v1.

Metadata updates modify this row and `updated_at` only. They do not create ResourceRevision rows. Do not copy parser-extracted author/title/page count into owner-maintained resource metadata. Tags are bounded strings, not arbitrary JSON objects: trim, remove empty values, deduplicate case-insensitively, max 30 tags, max 64 characters each.

### 4.3 ResourceRevision

ResourceRevision is an immutable content-version record for one LearningResource. It is not a metadata version and not a container for multiple resources.

Each row pins exactly one tuple:

- `document_id`
- `processing_run_id`
- `canonical_source_snapshot_id`

Fields:

| Field | Type | Required |
|---|---|---:|
| `id` | UUID | Yes |
| `resource_id` | UUID | Yes |
| `revision_number` | positive INTEGER | Yes |
| `document_id` | UUID | Yes |
| `processing_run_id` | UUID | Yes |
| `canonical_source_snapshot_id` | UUID | Yes |
| `created_at` | TIMESTAMPTZ | Yes |
| `created_by_sub` | VARCHAR(255) | Yes |

Invariants:

1. Exactly one snapshot per ResourceRevision.
2. Snapshot, run, and document IDs must agree.
3. Document ID must equal the LearningResource's attached document ID.
4. Create a ResourceRevision only after successful source snapshot publication.
5. Reprocessing that publishes a new snapshot creates a new ResourceRevision.
6. Repeating an idempotent run/snapshot does not create a duplicate.
7. Metadata edits and Course association edits do not create ResourceRevisions.
8. Existing ResourceRevisions are immutable.
9. Current revision is derived by highest revision_number; no mutable latest-snapshot pointer.

### 4.4 CourseLearningResource

This is the Course/resource association. It owns Course-specific role and ordering.

Fields:

| Field | Type | Required | Meaning |
|---|---|---:|---|
| `course_id` | UUID | Yes | Existing `lp_courses.id` |
| `learning_resource_id` | UUID | Yes | LearningResource |
| `source_role` | VARCHAR(32) | Yes | Role in this Course |
| `position` | INTEGER nullable | No | Explicit display order |
| `notes` | TEXT nullable | No | Course-specific note |
| `created_by_sub` | VARCHAR(255) | Yes | Creator |
| `created_at` | TIMESTAMPTZ | Yes | Creation time |
| `updated_by_sub` | VARCHAR(255) nullable | No | Last updater |
| `updated_at` | TIMESTAMPTZ | Yes | Last update |

Primary key: `(course_id, learning_resource_id)`.

Roles:

- `PRIMARY_TEXTBOOK`
- `REFERENCE_MATERIAL`
- `INSTRUCTOR_NOTES`
- `COURSE_SYLLABUS`
- `LECTURE_MATERIAL`
- `STUDY_GUIDE`
- `ASSESSMENT_EXAMINATION`
- `SUPPLEMENTAL_READING`
- `OTHER`

One role per Course/resource pair. The same resource can have different roles in different Courses. Role updates change only the association. Position is nullable and non-negative; do not infer order from upload time, UUID, or insertion order.

### 4.5 Resource metadata and inventory

LearningResource v1 uses owner-maintained descriptive metadata and CourseLearningResource associations to support inventory. It does not introduce an authority-bearing classification system.

Resource metadata includes owner-maintained `title`, `description`, `subject`, `intended_level`, bounded descriptive `tags`, and private `owner_notes`. Tags do not authorize processing, select a pipeline, determine Book eligibility, or imply a controlled taxonomy. Do not infer an authoritative resource kind from file extension, title, transport, page count, TOC, heading patterns, parser success, or automated model output.

The Course inventory is the set of CourseLearningResource rows and their roles/order, enriched with LearningResource metadata and current source-processing status. This satisfies the v1 inventory requirement. A controlled classification vocabulary, provenance-bearing classification assertions, or automated classification workflow requires a separate domain decision and is deferred.

## 5. Database schema

Use SQLAlchemy models and Alembic migrations following repository conventions. DDL below is PostgreSQL-oriented; use repository `JsonType` / SQLAlchemy JSON types so SQLite unit-test schema remains portable.

### 5.1 Extend lp_courses

~~~sql
ALTER TABLE lp_courses
    ADD COLUMN subject VARCHAR(128) NULL,
    ADD COLUMN level VARCHAR(64) NULL;
~~~

Do not rename or repurpose `difficulty`. If `lp_courses` is synchronized from another authoritative Course table, update that source schema and synchronization path too. Identify the canonical Course source before migration.

### 5.2 lp_learning_resource

~~~sql
CREATE TABLE lp_learning_resource (
    id UUID PRIMARY KEY,
    owner_sub VARCHAR(255) NOT NULL,
    document_id UUID NULL,
    title VARCHAR(512) NOT NULL,
    description TEXT NULL,
    subject VARCHAR(128) NULL,
    intended_level VARCHAR(64) NULL,
    tags JSON NOT NULL DEFAULT '[]',
    owner_notes TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_lp_learning_resource_document UNIQUE (document_id),
    CONSTRAINT uq_lp_learning_resource_id_document UNIQUE (id, document_id),
    CONSTRAINT ck_lp_learning_resource_title_nonempty
        CHECK (length(trim(title)) > 0),
    CONSTRAINT fk_lp_learning_resource_document_owner
        FOREIGN KEY (document_id, owner_sub)
        REFERENCES lp_documents (id, owner_sub)
        ON DELETE RESTRICT
);
~~~

Add the supporting unique constraint to `lp_documents`:

~~~sql
ALTER TABLE lp_documents
    ADD CONSTRAINT uq_lp_documents_id_owner_sub UNIQUE (id, owner_sub);
~~~

The composite FK ensures resource/document owner equality. Draft resources may have null document_id. Once attached, document_id is immutable in v1. The unique document_id constraint allows multiple null draft rows but prevents one document from being attached to multiple resources.

Indexes:

~~~sql
CREATE INDEX ix_lp_learning_resource_owner_updated
    ON lp_learning_resource (owner_sub, updated_at DESC);
CREATE INDEX ix_lp_learning_resource_subject
    ON lp_learning_resource (subject);
~~~

The subject index is optional if query plans show no benefit. Validate tags as a JSON array of strings in the domain/API layer. Do not depend on JSON key indexing; `JsonType` in `models/base.py` is portable JSON.

### 5.3 lp_resource_revision

~~~sql
CREATE TABLE lp_resource_revision (
    id UUID PRIMARY KEY,
    resource_id UUID NOT NULL,
    revision_number INTEGER NOT NULL,
    document_id UUID NOT NULL,
    processing_run_id UUID NOT NULL,
    canonical_source_snapshot_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by_sub VARCHAR(255) NOT NULL,
    CONSTRAINT ck_lp_resource_revision_number_positive CHECK (revision_number > 0),
    CONSTRAINT uq_lp_resource_revision_number UNIQUE (resource_id, revision_number),
    CONSTRAINT uq_lp_resource_revision_id_resource UNIQUE (id, resource_id),
    CONSTRAINT uq_lp_resource_revision_run UNIQUE (resource_id, processing_run_id),
    CONSTRAINT uq_lp_resource_revision_exact_snapshot
        UNIQUE (resource_id, canonical_source_snapshot_id),
    CONSTRAINT uq_lp_resource_revision_id_run UNIQUE (id, processing_run_id),
    CONSTRAINT uq_lp_resource_revision_id_document_run
        UNIQUE (id, document_id, processing_run_id),
    CONSTRAINT fk_lp_resource_revision_resource_document
        FOREIGN KEY (resource_id, document_id)
        REFERENCES lp_learning_resource (id, document_id)
        ON DELETE RESTRICT,
    CONSTRAINT fk_lp_resource_revision_run_document
        FOREIGN KEY (document_id, processing_run_id)
        REFERENCES lp_document_processing_run (document_id, id)
        ON DELETE RESTRICT,
    CONSTRAINT fk_lp_resource_revision_snapshot_run
        FOREIGN KEY (processing_run_id, canonical_source_snapshot_id)
        REFERENCES lp_canonical_source_snapshot (processing_run_id, id)
        ON DELETE RESTRICT
);
~~~

Indexes:

~~~sql
CREATE INDEX ix_lp_resource_revision_resource_created
    ON lp_resource_revision (resource_id, revision_number DESC);
CREATE INDEX ix_lp_resource_revision_document_run
    ON lp_resource_revision (document_id, processing_run_id);
~~~

Verify exact unique constraints and tuple order on the existing processing-run/snapshot tables before creating composite FKs. Do not add a ResourceRevisionSourceSnapshot join table. Do not add metadata fields to ResourceRevision.

### 5.4 lp_course_learning_resource

~~~sql
CREATE TABLE lp_course_learning_resource (
    course_id UUID NOT NULL,
    learning_resource_id UUID NOT NULL,
    source_role VARCHAR(32) NOT NULL,
    position INTEGER NULL,
    notes TEXT NULL,
    created_by_sub VARCHAR(255) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_by_sub VARCHAR(255) NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_lp_course_learning_resource
        PRIMARY KEY (course_id, learning_resource_id),
    CONSTRAINT fk_lp_course_learning_resource_course
        FOREIGN KEY (course_id) REFERENCES lp_courses (id) ON DELETE CASCADE,
    CONSTRAINT fk_lp_course_learning_resource_resource
        FOREIGN KEY (learning_resource_id)
        REFERENCES lp_learning_resource (id) ON DELETE RESTRICT,
    CONSTRAINT ck_lp_course_learning_resource_role
        CHECK (source_role IN (
            'PRIMARY_TEXTBOOK', 'REFERENCE_MATERIAL', 'INSTRUCTOR_NOTES',
            'COURSE_SYLLABUS', 'LECTURE_MATERIAL', 'STUDY_GUIDE',
            'ASSESSMENT_EXAMINATION', 'SUPPLEMENTAL_READING', 'OTHER'
        )),
    CONSTRAINT ck_lp_course_learning_resource_position
        CHECK (position IS NULL OR position >= 0)
);
~~~

Indexes:

~~~sql
CREATE INDEX ix_lp_course_learning_resource_resource
    ON lp_course_learning_resource (learning_resource_id);
CREATE INDEX ix_lp_course_learning_resource_course_position
    ON lp_course_learning_resource (course_id, position);
~~~

This is the only place for Course-specific role/order. Removing an association deletes only this row; it must not delete the resource or its source history.

### 5.5 Deletion and ownership

- Resource owner is server-derived.
- The resource/document composite FK enforces matching owner_sub.
- Course ownership uses CourseAccessPolicy because Course owner_id is numeric.
- Course deletion may cascade association rows only if that matches existing Course deletion semantics; never cascade into LearningResource or source data.
- No LearningResource delete API in v1.
- Source documents, processing runs, snapshots, and ResourceRevisions use RESTRICT semantics.



## 6. SQLAlchemy models and files

### 6.1 Existing Course model

**Update:** `src/learning_platform/infrastructure/persistence/models/course.py`

Add:

- `subject: Mapped[str | None] = mapped_column(String(128), nullable=True)`
- `level: Mapped[str | None] = mapped_column(String(64), nullable=True)`

Keep all existing fields and semantics.

### 6.2 New persistence models

**New:** `src/learning_platform/infrastructure/persistence/models/learning_resource.py`

Define only `LearningResourceRow`, `ResourceRevisionRow`, and `CourseLearningResourceRow`. Use SQLAlchemy 2 typed mappings, existing `Base` and `JsonType`, named constraints, timezone-aware timestamps, and explicit composite foreign keys.

Update `src/learning_platform/infrastructure/persistence/models/__init__.py` to import/export these three rows for metadata discovery and test schema creation.

Do not modify BookProcess, BookRevision, BookReadinessAssessment, or any Book persistence model for Learning Resource v1. Do not add classification assertion or Book projection ORM models.

### 6.3 Domain model

**New:** `src/learning_platform/models/learning_resource.py`

Define `LearningResource`, `ResourceRevision`, `CourseLearningResource`, and `SourceRole`.

Validation: title trimmed/non-empty/max 512; description/owner_notes nullable/max 4,000; subject max 128; intended_level max 64; at most 30 tags, each trimmed/non-empty/max 64 and case-insensitively deduplicated; owner_sub non-empty and never client-supplied; revision_number positive; revision pins exactly one document/run/snapshot tuple; Course role belongs to the fixed list; position null or non-negative; metadata edits do not create ResourceRevision; persisted ResourceRevision records are immutable.

Do not add ResourceType, BookClassification, ClassificationOrigin, ClassificationStatus, or BookProjectionAuthorization types.

## 7. Repository layer

### 7.1 LearningResourceRepository

**New:** `src/learning_platform/infrastructure/persistence/repositories/learning_resource.py`

Class: `LearningResourceRepository(BaseRepository[LearningResourceRow])`.

Required methods:

~~~python
async def create(self, *, owner_sub: str, title: str,
    description: str | None, subject: str | None,
    intended_level: str | None, tags: list[str],
    owner_notes: str | None) -> LearningResourceRow: ...

async def find_by_id_for_owner(
    self, resource_id: UUID, owner_sub: str
) -> LearningResourceRow | None: ...

async def find_by_document_id(
    self, document_id: UUID
) -> LearningResourceRow | None: ...

async def list_for_owner(
    self, owner_sub: str, *, subject: str | None = None,
    search: str | None = None, limit: int = 50, offset: int = 0
) -> list[LearningResourceRow]: ...

async def update_metadata(
    self, resource_id: UUID, owner_sub: str,
    changes: ResourceMetadataPatch
) -> LearningResourceRow: ...

async def attach_document(
    self, resource_id: UUID, owner_sub: str, document_id: UUID
) -> LearningResourceRow: ...

async def lock_for_revision(self, resource_id: UUID) -> LearningResourceRow: ...

async def get_current_revision(
    self, resource_id: UUID
) -> ResourceRevisionRow | None: ...

async def list_revisions(
    self, resource_id: UUID
) -> list[ResourceRevisionRow]: ...

async def create_revision_for_snapshot(
    self, resource_id: UUID, document_id: UUID,
    processing_run_id: UUID, snapshot_id: UUID,
    created_by_sub: str
) -> ResourceRevisionRow: ...

async def find_revision(
    self, resource_revision_id: UUID
) -> ResourceRevisionRow | None: ...
~~~

Rules: no commits in repositories; flush only. Owner-scoped queries include owner_sub in SQL. Metadata update changes only LearningResource and updated_at. attach_document locks the resource and rejects replacement. create_revision_for_snapshot locks the resource, validates document/run/snapshot, returns an existing idempotent row if present, and allocates max(revision_number)+1. Unique constraints are the final concurrency guard.

### 7.2 CourseRepository

**New:** `src/learning_platform/infrastructure/persistence/repositories/course.py`

Class: `CourseRepository(BaseRepository[CourseRow])`.

Methods:

~~~python
async def find_by_id(self, course_id: UUID) -> CourseRow | None: ...
async def find_accessible_for_actor(
    self, course_id: UUID, actor: CourseActor
) -> CourseRow | None: ...
async def list_accessible_for_actor(
    self, actor: CourseActor, *, subject: str | None = None
) -> list[CourseRow]: ...
~~~

Do not add Course CRUD.

### 7.3 CourseLearningResourceRepository

**New:** `src/learning_platform/infrastructure/persistence/repositories/course_learning_resource.py`

Class: `CourseLearningResourceRepository`.

Methods:

~~~python
async def add(self, course_id: UUID, learning_resource_id: UUID,
    source_role: SourceRole, position: int | None, notes: str | None,
    actor_sub: str) -> CourseLearningResourceRow: ...
async def find(self, course_id: UUID,
    learning_resource_id: UUID) -> CourseLearningResourceRow | None: ...
async def update(self, course_id: UUID, learning_resource_id: UUID,
    source_role: SourceRole | None, position: int | None,
    notes: str | None, actor_sub: str) -> CourseLearningResourceRow: ...
async def remove(self, course_id: UUID,
    learning_resource_id: UUID) -> bool: ...
async def list_for_course(
    self, course_id: UUID
) -> list[CourseLearningResourceRow]: ...
async def list_for_resource(
    self, learning_resource_id: UUID
) -> list[CourseLearningResourceRow]: ...
~~~

Duplicate add returns conflict unless an explicit idempotent option is requested. Do not silently overwrite role.

## 8. Services and methods

### 8.1 LearningResourceService

**New:** `src/learning_platform/services/learning_resource_service.py`

Methods:

~~~python
async def create_resource(
    self, actor: ResourceActor, request: LearningResourceCreate
) -> LearningResource: ...
async def get_resource(
    self, actor: ResourceActor, resource_id: UUID
) -> LearningResourceDetail: ...
async def list_resources(
    self, actor: ResourceActor, filters: LearningResourceFilters
) -> LearningResourcePage: ...
async def update_metadata(
    self, actor: ResourceActor, resource_id: UUID,
    patch: LearningResourceMetadataPatch
) -> LearningResource: ...
async def attach_document(
    self, actor: ResourceActor, resource_id: UUID,
    document_id: UUID
) -> LearningResource: ...
async def record_published_snapshot(
    self, document_id: UUID, processing_run_id: UUID,
    snapshot_id: UUID, actor_sub: str
) -> ResourceRevision | None: ...
async def get_revision(
    self, actor: ResourceActor, resource_revision_id: UUID
) -> ResourceRevisionDetail: ...
~~~

Behavior: create resource metadata with server-derived owner; allow draft with no Course/document; attach one document only; metadata update never creates ResourceRevision; record_published_snapshot is called only after exact snapshot publication; if no resource is attached, preserve legacy source processing; failed/partial/unpublished output creates no revision; same run/snapshot is idempotent; this service does not create Books.

### 8.2 CourseAccessPolicy

**New:** `src/learning_platform/services/course_access_policy.py`

Define `CourseActor` and `CourseAccessPolicy`.

Methods:

~~~python
def resolve_actor(user_claims: dict[str, object]) -> CourseActor: ...
async def require_course_read(
    self, actor: CourseActor, course: CourseRow
) -> None: ...
async def require_course_manage(
    self, actor: CourseActor, course: CourseRow
) -> None: ...
async def require_resource_attachable(
    self, actor: CourseActor, course: CourseRow,
    resource: LearningResourceRow
) -> None: ...
~~~

ResourceActor.owner_sub derives from `user_subject`. Course owner checks use the canonical numeric host-user identity corresponding to CourseRow.owner_id. Never compare owner_sub to owner_id. If no numeric id claim or authoritative identity resolver exists, deny Course writes and report the missing identity bridge. Null owner_id does not automatically grant write permission; allow shared Course writes only if an existing host policy explicitly grants it. Resource ownership is checked independently.

### 8.3 CourseLearningResourceService

**New:** `src/learning_platform/services/course_learning_resource_service.py`

Methods:

~~~python
async def add_resource_to_course(
    self, actor: CourseActor, course_id: UUID,
    resource_id: UUID, source_role: SourceRole,
    position: int | None, notes: str | None
) -> CourseLearningResource: ...
async def update_course_resource(
    self, actor: CourseActor, course_id: UUID,
    resource_id: UUID, patch: CourseLearningResourcePatch
) -> CourseLearningResource: ...
async def remove_resource_from_course(
    self, actor: CourseActor, course_id: UUID, resource_id: UUID
) -> None: ...
async def list_course_resources(
    self, actor: CourseActor, course_id: UUID
) -> list[CourseLearningResourceDetail]: ...
async def list_resource_courses(
    self, actor: ResourceActor, resource_id: UUID
) -> list[CourseSummary]: ...
~~~

Validate Course manage access and LearningResource ownership before association insert. Adding/removing/updating association does not copy, delete, or revise the resource.



## 9. Source upload and processing integration

### 9.1 New upload route

**New:** `src/learning_platform/api/routes/learning_resources.py`

Add `POST /lp/api/learning-resources/{resource_id}/source` with multipart file upload. Do not require Course fields.

Response:

~~~json
{
  "resource_id": "uuid",
  "upload_id": "uuid",
  "document_id": "uuid",
  "filename": "university-physics.pdf",
  "message": "Source uploaded; processing can now be queued"
}
~~~

upload_id is the random upload-directory identity. document_id is the canonical identity from document_id_for_path(absolute_source_path).

### 9.2 LearningResourceIngestionService

**New:** `src/learning_platform/services/learning_resource_ingestion_service.py`

Methods:

~~~python
async def upload_file(
    self, actor: ResourceActor, resource_id: UUID,
    upload: UploadFile
) -> LearningResourceUploadResult: ...
async def validate_source_attachment(
    self, actor: ResourceActor, resource_id: UUID
) -> LearningResourceRow: ...
async def register_document_identity(
    self, actor: ResourceActor, resource_id: UUID,
    absolute_path: str, filename: str
) -> UUID: ...
~~~

Upload sequence:

1. Owner-scope load resource; reject if a different document is attached.
2. Sanitize filename with existing sanitize_filename.
3. Create random upload directory ID and store file using existing safe path conventions.
4. Write .owner_sub marker from authenticated owner.
5. Resolve absolute stored path.
6. Derive canonical document_id using document_id_for_path(absolute_path).
7. Register a placeholder CanonicalDocumentRow with canonical ID, absolute source, source_type=file, provisional filename title, owner_sub, empty metadata object, and empty nodes list.
8. Attach canonical document_id to LearningResource in the same DB transaction.
9. Return both IDs.

The placeholder row is source identity registration, not a canonical snapshot. The first successful run updates the mutable document projection and publishes an immutable snapshot.

Add a safe `register_source_identity(...)` method to `src/learning_platform/infrastructure/persistence/repositories/document.py` if needed. Prove that find_document handles an unprocessed placeholder as empty/unprocessed. Do not write raw SQL from the route.

File storage and DB are not one transaction. If DB registration fails after file write, remove the just-created upload directory best-effort; if cleanup fails, log upload_id for bounded cleanup. Never return success if the document identity/resource link did not persist.

### 9.3 Existing process route

The Learning Resource upload flow uses the existing canonical document-processing capability with `upload_id` (not canonical `document_id`) to obtain a published source snapshot. Verify the actual route and worker behavior at implementation HEAD. The route resolves the upload directory, authorizes `.owner_sub`, resolves the file path, and the canonical pipeline derives the same `document_id` from that path.

The Learning Resource contract depends only on successful canonical source processing and snapshot publication. It must not consume, await, or require any BookProcess/BookRevision result. If the current generic document-processing path has an incidental Book side effect, record it as existing behavior; do not make Learning Resource success depend on it or redesign Book routing in this workstream. Any change needed to separate generic source publication from Book side effects belongs in the later integration design, not as an implicit Learning Resource prerequisite.

Add tests proving the upload response's canonical document_id equals the ID persisted by the pipeline and that ResourceRevision publication succeeds based solely on the exact published source snapshot/run. Do not change the legacy upload endpoint's mandatory Course fields; the new route is the Course-independent upload path.

### 9.4 ResourceRevision publication hook

**Existing integration point:** `src/learning_platform/services/document_persister.py`; verify exact method names at implementation.

Call `LearningResourceService.record_published_snapshot(...)` only after:

1. exact CanonicalSourceSnapshotRow exists;
2. DocumentProcessingRunArtifactRow selects that snapshot;
3. processing run is in the published state;
4. DocumentCurrentRunRow selects the published run where required by the existing publication contract.

Create ResourceRevision in the same transaction as publication where practical. Otherwise use a durable, idempotent post-commit mechanism, not an in-memory callback that can be lost.

Reprocessing with a new published snapshot appends a new ResourceRevision. Prior revisions remain immutable. Failed or partial runs create no revision and do not replace the last successful revision.

---

## 10. Downstream integration boundary

There is no Learning Resource–Book integration implementation in this design. Do not add BookProjectionService, BookProjectionAuthorizationPolicy, projection tables, BookProcess resource columns, Book readiness keys, or Book-specific routes.

After Learning Resource v1 has been implemented and independently verified, create a separate design artifact under `docs/chatgpt/designs/`. It must specify exact identity/provenance handoff, transaction and failure semantics, authorization ownership, all Book entry points, and compatibility with existing Book processing. It is not a prerequisite for Learning Resource v1.

## 11. API contracts and route files

All endpoints mount under /lp/api.

### 11.1 Schemas

**New:** `src/learning_platform/api/schemas/learning_resource.py`

Define `LearningResourceCreateRequest`, `LearningResourceMetadataPatchRequest`, `LearningResourceResponse`, `LearningResourceDetailResponse`, `LearningResourceListResponse`, `ResourceRevisionResponse`, and `LearningResourceUploadResponse`.

**New:** `src/learning_platform/api/schemas/course_learning_resource.py`

Define `CourseLearningResourceCreateRequest`, `CourseLearningResourcePatchRequest`, `CourseLearningResourceResponse`, `CourseLearningResourceListResponse`, and `CourseWithLearningResourcesResponse`.

Use Pydantic v2 and UUID types. Do not expose owner_sub, owner_id, or local storage paths unless an existing API contract requires it.

### 11.2 Learning Resource routes

**New:** `src/learning_platform/api/routes/learning_resources.py`

- `POST /lp/api/learning-resources` — create metadata only; 201; no Course/document required.
- `GET /lp/api/learning-resources` — owner-scoped list with optional subject/search/limit/offset.
- `GET /lp/api/learning-resources/{resource_id}` — metadata, source summary, latest published ResourceRevision, processing state, and associated Courses/roles.
- `PATCH /lp/api/learning-resources/{resource_id}` — metadata only. Omitted field means unchanged; explicit null clears nullable fields; tags [] clears tags. Never create ResourceRevision.
- `POST /lp/api/learning-resources/{resource_id}/source` — multipart upload; returns upload_id and canonical document_id.
- `GET /lp/api/learning-resources/{resource_id}/revisions` — immutable history with exact source/run/snapshot IDs.

Create request example:

~~~json
{
  "title": "University Physics",
  "description": "University-level mechanics textbook.",
  "subject": "Physics",
  "intended_level": "Undergraduate",
  "tags": ["mechanics", "physics", "textbook"],
  "owner_notes": null
}
~~~

### 11.3 Course-resource routes

**New:** `src/learning_platform/api/routes/course_learning_resources.py`

- `GET /lp/api/courses/{course_id}/learning-resources` — list resources and association role/order; require Course read access.
- `POST /lp/api/courses/{course_id}/learning-resources` — add association.
- `PATCH /lp/api/courses/{course_id}/learning-resources/{resource_id}` — change role/position/notes only.
- `DELETE /lp/api/courses/{course_id}/learning-resources/{resource_id}` — remove association only.

Add request:

~~~json
{
  "learning_resource_id": "resource-uuid",
  "source_role": "PRIMARY_TEXTBOOK",
  "position": 1,
  "notes": "Required text for the mechanics unit."
}
~~~

Validate Course existence/manage permission, resource ownership, role/position, and duplicate association. Return 201 for add; duplicate returns 409.

### 11.4 Existing Course route and app registration

**Update:** `src/learning_platform/api/routes/courses.py`

Extend CourseResponse with subject and level. Prefer CourseRepository over raw SQL where practical. Do not add Course CRUD. The current route ignores user; never use its unfiltered result as proof of Course manage permission.

**Update:** `src/learning_platform/api/app.py`

Register learning_resources router under /lp/api/learning-resources and course_learning_resources router under /lp/api/courses with appropriate tags.

---

## 12. Authorization, transactions, and errors

### 12.1 CourseAccessPolicy

**New:** `src/learning_platform/services/course_access_policy.py`

Methods:

~~~python
def resolve_actor(user_claims: dict[str, object]) -> CourseActor: ...
async def require_course_read(
    self, actor: CourseActor, course: CourseRow
) -> None: ...
async def require_course_manage(
    self, actor: CourseActor, course: CourseRow
) -> None: ...
async def require_resource_attachable(
    self, actor: CourseActor, course: CourseRow,
    resource: LearningResourceRow
) -> None: ...
~~~

Use owner_sub for LearningResource ownership. Resolve CourseRow.owner_id through the canonical host-user identity mapping. If there is no valid numeric ID claim/resolver, deny Course writes. Null owner_id is not automatically writable; shared Course write access requires an explicit existing host policy. Do not create a user table or identity bridge by assumption.

### 12.2 Transaction boundaries

Resource create: one DB transaction; derive owner, validate, insert, flush.

Source upload: write file/owner marker, derive canonical document ID, register placeholder document row, attach document to resource, commit. Compensate by removing upload directory if DB work fails. Never return success unless document identity and resource link persist.

ResourceRevision publication: insert in the same transaction as successful snapshot publication where possible. Otherwise use durable idempotent retry.

Course association: one transaction; authorize Course, owner-scope resource, insert/update/delete association, commit.

Metadata update: one transaction; validate and persist only owner-maintained descriptive fields. It does not create or alter a ResourceRevision.

### 12.3 Error mapping

| Condition | HTTP |
|---|---:|
| Resource missing/not owned | 404 |
| Course missing/not accessible | 404 |
| Invalid metadata/tag/role/position | 422 |
| Resource already linked to a different document | 409 |
| Duplicate Course/resource association | 409 |
| Missing numeric Course owner identity | 403 |
| No published ResourceRevision yet | 409 |
| Internal persistence failure | 500 with correlation ID; no SQL/path leakage |

---

## 13. Migration plan

Proposed migration filename: `<configured-alembic-versions-dir>/<revision>_learning_resource_course_associations.py`.

Resolve the directory from actual Alembic configuration first. Repository notes mention root alembic/, but the exact path was not confirmed at this branch reference. Do not create another migration tree.

Migration operations:
1. Add subject and level to lp_courses.
2. Add unique (id, owner_sub) to lp_documents.
3. Create lp_learning_resource, including unique (id, document_id).
4. Create lp_resource_revision, including unique (id, document_id, processing_run_id).
5. Create lp_course_learning_resource.
6. Add remaining indexes and validate the complete Learning Resource FK graph.

No inferred backfill. Do not automatically create LearningResources for every existing lp_documents row. Existing docs may lack owner_sub; titles do not prove resource identity; BookShelf/document membership is not CourseLearningResource; roles cannot be inferred reliably. Existing documents remain legacy until explicitly registered or separately approved deterministic backfill.

Use the isolated test DB and repository migration wrapper. Do not apply migrations to production/shared DBs. Do not rewrite documents/snapshots or delete existing Book, BookShelf, StudyPlan, or Course rows. Downgrade must document that it drops new Learning Resource data.

## 14. UI behavior

The inspected repository is the FastAPI LP backend. No frontend source path was established, so this section defines screen/API behavior without inventing frontend filenames.

### 14.1 Course detail

Show Course title, subject, level, description, and associated resources.

| Column | Value |
|---|---|
| Resource | LearningResource.title |
| Subject | LearningResource.subject |
| Level | LearningResource.intended_level |
| Course role | CourseLearningResource.source_role |
| Source status | latest published ResourceRevision/run state |
| Actions | open, change role/order, remove association |

### 14.2 Learning Resource detail

Show resource identity and owner metadata, source document identity and filename/source label, processing history and ResourceRevisions, and Courses using the resource with each Course-specific role. Keep parser-observed metadata separate; never overwrite the owner-maintained resource title. Book state is not part of this detail contract.

### 14.3 Registration flow

1. Create LearningResource with title and optional metadata.
2. Upload one source document.
3. Register canonical document identity and queue existing source processing.
4. Processing publishes canonical snapshot.
5. Append ResourceRevision.
6. Associate resource with one or more Courses independently.

A resource may exist without a Course. The flow completes at source publication and ResourceRevision creation; it does not wait for or invoke Book processing.

## 15. Tests and acceptance criteria

Create tests that prove domain boundaries, not merely successful HTTP responses.

### 15.1 Proposed test files

Domain:
- `tests/unit/test_learning_resource_models.py`
- `tests/unit/test_course_learning_resource_models.py`

Persistence:
- `tests/unit/test_learning_resource_repository.py`
- `tests/unit/test_course_repository.py`
- `tests/unit/test_course_learning_resource_repository.py`
- `tests/unit/test_learning_resource_schema.py`

Services:
- `tests/unit/test_learning_resource_service.py`
- `tests/unit/test_course_access_policy.py`
- `tests/unit/test_course_learning_resource_service.py`
- `tests/unit/test_learning_resource_ingestion_service.py`

API:
- `tests/api/test_learning_resources_api.py`
- `tests/api/test_course_learning_resources_api.py`
- `tests/api/test_course_resource_authorization.py`

Integration:
- `tests/integration/test_resource_revision_publication.py`
- `tests/integration/test_learning_resource_legacy_document_isolation.py`

If repository conventions use different test directories, follow those conventions while retaining these test groups. Do not create duplicate packages just to match illustrative paths.

### 15.2 Course and association tests

1. Course may have zero resources.
2. Course may associate University Physics, Instructor Notes, and MIT Mechanics Notes as three distinct resources, each with its own CanonicalDocument and ResourceRevision history.
3. One resource may be associated with two Courses.
4. Same resource may have different roles in different Courses.
5. Duplicate association rejected.
6. Removing association does not delete the resource, source document, snapshots, or ResourceRevision history.
7. Association add/remove/role/order changes do not create ResourceRevision.
8. Position is persisted only when explicit and must be non-negative.
9. Course subject/level differ from difficulty.
10. Course API returns subject and level.

### 15.3 LearningResource identity tests

1. Create title-only and fully populated resource.
2. Reject blank title.
3. owner_sub is server-derived.
4. Duplicate titles can have different IDs.
5. Resource may exist without Course or document while draft.
6. Document cannot be attached to two resources.
7. Foreign-owner document cannot be attached.
8. A resource cannot replace its attached document with a different independent source in v1.
9. A second independent document must be a second LearningResource.
10. Parser title does not overwrite resource title.
11. Metadata update changes updated_at and creates no ResourceRevision.
12. Tags are normalized and bounded.
13. Detail shows Course associations and roles.

### 15.4 ResourceRevision tests

1. Published snapshot creates exactly one revision.
2. Revision pins exact document/run/snapshot tuple.
3. Mismatched tuple rejected.
4. Failed/partial/unpublished processing creates no revision.
5. New snapshot on reprocessing creates new revision.
6. Same idempotent snapshot does not duplicate.
7. Old revision remains unchanged.
8. Metadata/Course edits create no revision.
9. Reprocessing creates a new ResourceRevision without mutating or retargeting prior revisions.
10. Current revision derived by revision_number.
11. Concurrent publication cannot duplicate revision numbers.

### 15.5 Upload tests

1. Resource upload route requires no Course fields.
2. Upload requires resource owner.
3. Reject if resource already has a different document.
4. Filename/path sanitized.
5. Owner marker records authenticated owner_sub.
6. upload_id and canonical document_id returned separately.
7. canonical document_id equals document_id_for_path(absolute_path).
8. Placeholder CanonicalDocumentRow has empty metadata/nodes and correct owner.
9. Processing updates same canonical identity.
10. DB failure triggers best-effort upload directory cleanup.
11. Cleanup failure logged and not reported as successful registration.

### 15.6 Resource metadata and inventory tests

1. Tags are descriptive only and never trigger processing.
2. Tag normalization trims, deduplicates case-insensitively, and enforces count/length limits.
3. No parser/model output silently overwrites owner-maintained metadata.
4. Course inventory shows each independent resource with its own metadata and Course-specific role.
5. A resource can appear in multiple Course inventories with different roles.
6. Inventory remains available when no Book exists or Book processing is unavailable.

### 15.7 Authorization and migration tests

- Owner can read/update; another owner cannot.
- Foreign-owner document cannot be attached.
- Course owner can manage association; non-owner cannot.
- owner_sub is never compared directly to numeric CourseRow.owner_id.
- Missing numeric identity bridge fails closed.
- Null Course owner does not silently grant writes.
- UUID guessing does not reveal foreign existence.
- Resource/document owner mismatch is blocked in service and DB.
- Composite FK target (lp_learning_resource.id, document_id) is declared unique and rejects mismatched pairs.
- ResourceRevision-to-snapshot/run/document composite FKs reject cross-document or cross-run tuples.
- Migration creates tables/constraints/indexes; existing rows remain readable; no inferred backfill.
- SQLite schema creation works with repository JSON conventions.
- PostgreSQL verifies composite FKs and migration.
- Downgrade is documented and never applied to production/shared DB.

### 15.8 Completion gate

Implementation is complete only when Course aggregates independent Learning Resources; CourseLearningResource is the sole Course association; each resource has at most one document in v1; each ResourceRevision pins one exact snapshot; database composite FKs enforce same-resource/document/run/snapshot identity; metadata and Course edits create no ResourceRevision; roles are association-specific; source publication and revision history work independently of Book processing; existing processing history is preserved; focused tests/regressions pass; migration evidence is recorded; no StudyPlan/generalized LMS/multi-source-resource scope is introduced. No Book behavior is part of this completion gate.

## 16. Implementation sequence and file inventory

### Phase 0 — Read-only preflight

Read AGENTS.md and inspect:

- `src/learning_platform/infrastructure/persistence/models/course.py`
- `src/learning_platform/infrastructure/persistence/models/document.py`
- `src/learning_platform/infrastructure/persistence/models/processing_run.py`
- `src/learning_platform/infrastructure/persistence/repositories/document.py`
- `src/learning_platform/api/routes/courses.py`
- `src/learning_platform/api/routes/documents_write.py`
- `src/learning_platform/api/routes/documents_common.py`
- `src/learning_platform/core/source_identity.py`
- `src/learning_platform/api/app.py`
- actual Alembic config/migrations
- host Course ownership and JWT identity mapping

Record migration head and confirm whether lp_courses mirrors another canonical Course table.

Stop and ask owner before schema implementation if Course source-of-truth, numeric identity bridge, publication transaction seam, or one-document-per-resource assumption cannot be verified.

### Phase 1 — Persistence and migration

Update:
- `src/learning_platform/infrastructure/persistence/models/course.py`
- `src/learning_platform/infrastructure/persistence/models/document.py` only if needed for owner composite uniqueness
- `src/learning_platform/infrastructure/persistence/models/__init__.py`

Add:
- `src/learning_platform/infrastructure/persistence/models/learning_resource.py`
- configured Alembic migration

### Phase 2 — Domain and repositories

Add:
- `src/learning_platform/models/learning_resource.py`
- `src/learning_platform/infrastructure/persistence/repositories/learning_resource.py`
- `src/learning_platform/infrastructure/persistence/repositories/course.py`
- `src/learning_platform/infrastructure/persistence/repositories/course_learning_resource.py`

Update repository __init__.py exports.

### Phase 3 — Services

Add:
- `src/learning_platform/services/learning_resource_service.py`
- `src/learning_platform/services/course_access_policy.py`
- `src/learning_platform/services/course_learning_resource_service.py`

### Phase 4 — Ingestion

Add:
- `src/learning_platform/services/learning_resource_ingestion_service.py`
- `src/learning_platform/api/routes/learning_resources.py`

Update `src/learning_platform/infrastructure/persistence/repositories/document.py` with safe source identity registration if required.

### Phase 5 — API

Add:
- `src/learning_platform/api/schemas/learning_resource.py`
- `src/learning_platform/api/schemas/course_learning_resource.py`
- `src/learning_platform/api/routes/course_learning_resources.py`

Update:
- `src/learning_platform/api/routes/courses.py`
- `src/learning_platform/api/app.py`



### Phase 6 — Verification

Run focused Learning Resource domain, schema, repository, service, API, authorization, and source-publication tests; relevant document/processing regressions; applicable non-server suite; and isolated PostgreSQL migration/server tests. Record exact commands, counts, skipped/xfail, environment, migration revision, and commit SHA. Collected-only tests are not passing evidence.

---

## 17. Coding-agent constraints

This document is a detailed Learning Resource v1 design proposal, not production implementation authorization.

Before editing: read AGENTS.md, confirm branch/clean tree, verify each repository fact, confirm Alembic path and Course identity mapping, compare current code with named methods/routes, and report mismatches.

During implementation:
- Do not create a second Course table or model Course as LearningResource.
- Do not place multiple independent documents in one LearningResource or add ResourceRevisionSourceSnapshot M:N.
- Do not put source role on LearningResource or ResourceRevision.
- Do not create ResourceRevision for metadata or Course association edits.
- Do not overwrite owner metadata with parser metadata.
- Do not infer owner or Course access; never compare numeric owner_id with JWT sub.
- Do not introduce Book classification, Book projection, or Book authorization.
- Do not invoke, enqueue, or wait for Book processing.
- Do not modify BookProcess, BookRevision, BookReadinessAssessment, Book poller, Book assembler, pagewise Book attachment, or downstream agent routing.
- Do not concatenate Course resources into one source document or Book.
- Do not change StudyPlan semantics.
- Do not weaken tests or add unrelated cleanup/dependencies.
- Do not apply production/shared migrations.
- Do not commit/push implementation without separate owner approval.

Final report must include baseline branch/commit, files changed, schema/migration revision, Course identity bridge evidence, upload_id/document_id proof, exact ResourceRevision snapshot proof, metadata/association no-revision proof, tests, migration environment, deviations and risks. Explicitly confirm that Book processing was not invoked or changed.

## 18. Decisions and deferred questions

### Fixed by this design

1. Course aggregates independent Learning Resources.
2. LearningResource is one independent educational material, not a bundle.
3. The earlier ResourceRevision-to-many-snapshots interpretation of D1 is superseded by one exact snapshot per ResourceRevision.
4. Course-to-resource is many-to-many through CourseLearningResource.
5. Course-specific role/order lives on CourseLearningResource.
6. One LearningResource has at most one CanonicalDocument in v1.
7. One ResourceRevision pins exactly one CanonicalSourceSnapshot and its processing run.
8. Resource metadata is mutable and does not create ResourceRevision.
9. Course association changes do not create ResourceRevision.
10. A newly published source snapshot creates a new ResourceRevision.
11. Learning Resource v1 has descriptive tags, not an authority-bearing classification workflow.
12. Learning Resource lifecycle completion does not depend on Book processing.

### Deferred; coding agent must not invent

1. Multi-file composition of one LearningResource.
2. Reusing one source document across LearningResources.
3. Cross-owner/shared LearningResource access.
4. Public/shared Course write permissions.
5. Enrollment/progress.
6. Controlled Course level or resource intended-level vocabulary.
7. Multiple roles for one Course/resource association.
8. Course-specific visibility beyond owner access.
9. External URL ingestion without an existing safe contract.
10. Classification vocabulary, assertion provenance, authority, and carry-forward rules.
11. LearningResource deletion/retention.
12. Course revision history.
13. Learning Resource–Book integration, including Book classification, projection triggers, BookProcess/BookRevision linkage, Book readiness, and downstream agent gating.

### Required next design, after v1 completion

Create a separate Learning Resource–Book integration design only after Learning Resource v1 has been implemented and independently verified. It may consume resource ID, ResourceRevision ID, document ID, processing-run ID, and exact canonical snapshot ID. It must not redefine Learning Resource ownership, metadata, lifecycle, or revision semantics.

These boundaries keep v1 focused on independent Learning Resource identity, source provenance, Course aggregation, and inventory. Learning Resource remains valid and useful if Book processing does not exist, is unavailable, fails, or is replaced.


## 13. Implementation phasing and authorization boundary

The owner authorized a two-phase implementation on `feat/learning_resource_design`.

### Phase 1 — Independent domain and persistence foundation

Phase 1 implements domain contracts, SQLAlchemy mappings, migration, repositories, and internal application services for Learning Resource metadata, exact source revisions, and Course associations. It reuses `lp_courses`, `lp_documents`, `lp_document_processing_run`, and `lp_canonical_source_snapshot`.

Phase 1 does not expose HTTP routes, accept untrusted actor claims, or treat `owner_sub` / `created_by_sub` values as proof of authorization. Internal services accept actor identity values only from trusted callers. No Course access policy is implemented.

Migration filename and revision are `alembic.lp/versions/lp015_learning_resources.py`, revision `lp015`, parent `lp013`. The migration is additive and performs no inferred data backfill. Course subject/level are nullable additions. Existing Book tables and behavior remain unchanged.

### Phase 2 — Authentication, authorization, and platform integration

Phase 2 requires a separately approved design and implementation for the authoritative identity bridge, ResourceActor resolution, CourseAccessPolicy, Course ownership checks, authenticated API routes, source upload/processing integration, and transactional publication integration. Numeric `CourseRow.owner_id` must not be compared with string `owner_sub`; absence of a canonical identity mapping must fail closed.

The HTTP route and upload contracts described in Sections 9 and 11 are target-state design only and are deferred from Phase 1. Phase 1 does not implement the ingestion route, route registration, auth dependency wiring, or document-processing publication hook.

### Phase 1 acceptance boundary

- Learning Resource can exist independently of a Course and a document.
- A resource can attach at most one canonical document.
- Resource metadata changes do not create ResourceRevision rows.
- Each ResourceRevision references one exact document/run/snapshot tuple.
- Revision creation requires the run to be published, the current-run pointer to select it, and its artifact to select the exact snapshot.
- Course-specific role and ordering exist only on CourseLearningResource.
- Course association operations are internal-only until Phase 2 supplies authorization.
- No Book projection, classification, readiness, routing, or publication dependency is introduced.
