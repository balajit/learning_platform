# Learning Resource and Course Aggregation — Detailed Implementation Design

**Status:** Detailed design proposal; owner review required before production implementation  
**Date:** 2026-12-02  
**Repository:** `balajit/learning_platform`  
**Branch:** `feat/learning_resource_design`  
**Branch base:** `feat/book-redesign` at `3962264b05824e8698bed27b1629759450321b07`  
**Branch ancestry note:** `feat/learning_resource_design` already existed when this task began. The current `feat/book-redesign` head is `afd36389514a7fe3c67f16673cb768a57556cedc`; this design branch is one documentation-only commit behind that head. No rebase or merge is performed by this design update.  
**Related architecture:** `docs/chatgpt/designs/canonical-book-domain-and-assembly-architecture.md`

---

## 1. Purpose and corrected domain definition

**A Course is the logical entity that combines Learning Resources. A Learning Resource represents one independently identifiable educational resource.**

A Course is not a Learning Resource. A Learning Resource is not a container for unrelated documents. A Course association does not merge source content or create a revision of any Learning Resource.

Example:

**Course:** AP Physics 1 — Mechanics  
**Subject:** Physics  
**Level:** High school

Its associated Learning Resources are separate entities:

1. University Physics
2. Instructor Notes
3. MIT Mechanics Notes
4. Course Syllabus

Each Learning Resource has its own source document, processing runs, canonical snapshots, ResourceRevisions, classification history, and optional Book projection. The Course aggregates the resources; it does not own or combine their content.

### 1.1 Domain relationship

~~~text
Course (AP Physics 1 — Mechanics)
  |
  +-- CourseLearningResource [PRIMARY_TEXTBOOK]
  |      +-- LearningResource: University Physics
  |             +-- CanonicalDocument
  |             +-- DocumentProcessingRun(s)
  |             +-- CanonicalSourceSnapshot(s)
  |             +-- ResourceRevision(s), one exact snapshot per revision
  |             +-- ClassificationAssertion(s)
  |             +-- Optional BookRevision projection(s)
  |
  +-- CourseLearningResource [INSTRUCTOR_NOTES]
  |      +-- LearningResource: Instructor Notes
  |             +-- its own document, runs, snapshots, revisions and Book
  |
  +-- CourseLearningResource [SUPPLEMENTAL_READING]
         +-- LearningResource: MIT Mechanics Notes
                +-- its own document, runs, snapshots, revisions and Book
~~~

### 1.2 Cardinality rules

| Relationship | Initial contract |
|---|---|
| Course → LearningResource | Many-to-many through CourseLearningResource |
| LearningResource → Course | Zero or more Courses; a resource can exist independently |
| LearningResource → CanonicalDocument | Zero or one while draft; exactly one after source attachment |
| CanonicalDocument → LearningResource | At most one LearningResource in v1 |
| LearningResource → ResourceRevision | One-to-many |
| ResourceRevision → CanonicalSourceSnapshot | Exactly one exact snapshot |
| ResourceRevision → ClassificationAssertion | One-to-many append-only assertions |
| ResourceRevision → BookRevision | Zero or more explicit projection links |
| CourseLearningResource → source role | One role per Course/resource association |

**One-document-per-resource rule:** In v1, one Learning Resource represents one independently identifiable source material and is associated with one CanonicalDocument. A second independent document (for example, Instructor Notes when University Physics is already registered) must be a second Learning Resource. A ResourceRevision pins one exact snapshot of its resource's document. It never groups unrelated materials.

This deliberately replaces the previous design's multi-source resource-container interpretation. If a future requirement needs one logical resource composed of multiple files that are demonstrably parts of the same work, that requires a separate owner-approved design. Do not silently reintroduce multi-document composition.

### 1.3 Why CourseLearningResource is a separate entity

A source role is contextual to a Course, not intrinsic to a Learning Resource. University Physics may be the primary textbook in one Course and supplemental reading in another. Therefore, roles such as PRIMARY_TEXTBOOK, REFERENCE_MATERIAL, and INSTRUCTOR_NOTES belong to CourseLearningResource, not to LearningResource, CanonicalDocument, or ResourceRevision.

### 1.4 Relationship to the earlier D1 decision

This corrected design intentionally supersedes the earlier interpretation of D1 that allowed one ResourceRevision to contain many independent canonical source snapshots. That interpretation encoded the incorrect resource-as-container model. The corrected ownership boundaries are:

- Course aggregates Learning Resources through CourseLearningResource.
- One LearningResource represents one independently identifiable educational material.
- In v1, one LearningResource attaches to at most one CanonicalDocument.
- One ResourceRevision pins exactly one immutable CanonicalSourceSnapshot from that document and its exact processing run.

The many-to-many aggregation relationship is Course-to-LearningResource, not ResourceRevision-to-snapshot. This is a deliberate domain correction, not a compatibility mode. The earlier D1 snapshot-membership rule must not be implemented alongside this model. Treat this design as the proposed superseding owner decision before production implementation; do not attempt to preserve both incompatible cardinalities.

---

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

### 2.4 Book pipeline

**Existing files:**

- `src/learning_platform/pipeline/book_pipeline.py`
- `src/learning_platform/infrastructure/persistence/models/book.py`
- `src/learning_platform/infrastructure/persistence/models/book_revision.py`
- `src/learning_platform/infrastructure/persistence/models/book_process.py`
- `src/learning_platform/infrastructure/persistence/models/book_readiness_assessment.py`
- `src/learning_platform/services/book_studyplan_integrity.py`

`BookPipeline.run(document_id, ..., processing_run_id=...)` requires an explicit processing run, validates the run/document relationship, requires a complete run, loads the exact canonical snapshot, and assembles one Book from one document/run. Preserve this single-document contract. A Course's multiple resources must never be concatenated into one Book.

`BookRevisionRow` is immutable and contains source/configuration/version/readiness information. `BookProcessRow` records document/run-scoped attempts. Link successful Book projections to the exact ResourceRevision without replacing BookRevision or BookReadinessAssessment.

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

`BookShelfRow` and `BookShelfDocumentRow` associate a shelf with a Course and documents. They are not LearningResource identities and do not provide resource metadata, classification authority, or ResourceRevision pinning. Do not rename or reuse them for this design.

### 2.7 Migration configuration

`docs/architecture-notes.md` describes Alembic schema governance from a repository-root `alembic/` directory and references migration scripts under `scripts/`. The exact `alembic/env.py` and migration wrapper paths were not retrievable at the inspected branch reference. Before implementation, locate the actual `alembic.ini`, `script_location`, versions directory, and wrapper in the current checkout. Do not invent a second migration chain.

---

## 3. Scope

### 3.1 Goals

1. Reuse existing `lp_courses` as the Course identity.
2. Allow Courses to aggregate multiple Learning Resources.
3. Allow one Learning Resource to be reused in multiple Courses.
4. Represent each independent educational source as its own Learning Resource.
5. Keep resource metadata mutable and separate from source-content revision history.
6. Tie each Learning Resource to at most one CanonicalDocument in v1.
7. Make each ResourceRevision pin one exact canonical source snapshot.
8. Store Course-specific role/order on CourseLearningResource.
9. Preserve owner, parser, classifier, and upstream provenance.
10. Enforce D3 Book projection authorization centrally.
11. Link a Book projection to the exact ResourceRevision.
12. Add focused schema, service, API, authorization, and pipeline tests.

### 3.2 Non-goals

- Generalized LMS, enrollment, attendance, learner progress, grading, or adaptive curriculum.
- Course CRUD or enrollment.
- Generic resource type/plugin taxonomy.
- One Learning Resource composed of multiple independent documents.
- Multi-source Book concatenation.
- Page/chapter/range membership across documents.
- New parser or canonical document format.
- Book assembler or Book hierarchy redesign.
- StudyPlan redesign.
- General resource readiness.
- DOI/ISBN/catalog integrations, licensing, or rights management.
- New user identity store or parallel Course table.

---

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

### 4.5 Classification

Classification applies to one exact ResourceRevision and answers whether that revision is eligible for Book projection. It is not the Course role or a general resource-kind taxonomy.

Values: `BOOK`, `NOT_BOOK`, `UNDETERMINED`.  
Origins: `OWNER`, `AUTOMATED`, `TRUSTED_UPSTREAM`.  
Persisted statuses: `CANDIDATE`, `ACCEPTED`. Superseded state is derived from later assertions that reference an assertion through `supersedes_id`; do not update an earlier assertion row to mark it superseded.

Confidence never grants authority. Automated classifications remain candidates until accepted by an authorized actor. Upstream classifications are authoritative only under an explicit owner-approved trusted-provider policy. Preserve classifier/provider name and version, actor/role, evidence, confidence, vocabulary identity/version, conflicts, and history. Assertions are append-only: an owner decision creates a new accepted assertion and may reference the candidate or previous decision it supersedes. Effective-state calculation excludes assertions superseded by a later assertion but retains the original row unchanged. Independent, contradictory accepted assertions that are not explicitly superseded remain a conflict; do not resolve them by timestamp or last-write-wins.

### 4.6 Book projection

A LearningResource is not itself a Book. A Book is an optional projection of one exact ResourceRevision. BookPipeline remains single-document/single-run. Course membership never causes source concatenation.

---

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

### 5.5 lp_resource_classification_assertion

~~~sql
CREATE TABLE lp_resource_classification_assertion (
    id UUID PRIMARY KEY,
    resource_revision_id UUID NOT NULL,
    classification VARCHAR(24) NOT NULL,
    origin VARCHAR(24) NOT NULL,
    status VARCHAR(16) NOT NULL,
    vocabulary_id VARCHAR(128) NOT NULL,
    vocabulary_version VARCHAR(64) NOT NULL,
    classifier_name VARCHAR(128) NULL,
    classifier_version VARCHAR(128) NULL,
    source_provider VARCHAR(128) NULL,
    confidence NUMERIC(5,4) NULL,
    rationale TEXT NULL,
    evidence JSON NOT NULL DEFAULT '{}',
    actor_sub VARCHAR(255) NOT NULL,
    actor_role VARCHAR(64) NOT NULL,
    accepted_by_sub VARCHAR(255) NULL,
    accepted_at TIMESTAMPTZ NULL,
    supersedes_id UUID NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_lp_resource_classification_revision
        FOREIGN KEY (resource_revision_id)
        REFERENCES lp_resource_revision (id) ON DELETE RESTRICT,
    CONSTRAINT uq_lp_resource_classification_id_revision
        UNIQUE (id, resource_revision_id),
    CONSTRAINT fk_lp_resource_classification_supersedes_same_revision
        FOREIGN KEY (supersedes_id, resource_revision_id)
        REFERENCES lp_resource_classification_assertion (id, resource_revision_id)
        ON DELETE RESTRICT,
    CONSTRAINT ck_lp_resource_classification_value
        CHECK (classification IN ('BOOK', 'NOT_BOOK', 'UNDETERMINED')),
    CONSTRAINT ck_lp_resource_classification_origin
        CHECK (origin IN ('OWNER', 'AUTOMATED', 'TRUSTED_UPSTREAM')),
    CONSTRAINT ck_lp_resource_classification_status
        CHECK (status IN ('CANDIDATE', 'ACCEPTED')),
    CONSTRAINT ck_lp_resource_classification_confidence
        CHECK (confidence IS NULL OR (confidence >= 0 AND confidence <= 1)),
    CONSTRAINT ck_lp_resource_classification_accepted_at
        CHECK (
            (status = 'ACCEPTED' AND accepted_at IS NOT NULL
             AND accepted_by_sub IS NOT NULL)
            OR status <> 'ACCEPTED'
        ),
    CONSTRAINT ck_lp_resource_classification_automated_candidate
        CHECK (origin <> 'AUTOMATED' OR status = 'CANDIDATE')
);
~~~

Index:

~~~sql
CREATE INDEX ix_lp_resource_classification_revision_created
    ON lp_resource_classification_assertion (resource_revision_id, created_at DESC);
~~~

The database enforces vocabulary shape, same-revision supersession, and basic invariants. The service enforces authority, trusted-provider policy, conflict detection, and actor authorization. Assertions are append-only: never update an existing row's classification, origin, status, actor, evidence, or timestamps. A new assertion may supersede a prior assertion by reference; the API derives a superseded indicator by checking whether a later assertion references the row.

### 5.6 lp_learning_resource_book_projection

This table records a successful projection, not an attempt. It must prove that the BookRevision, BookProcess, and ResourceRevision all refer to the same source document and processing run. **Migration ordering:** create this table only after applying the lp_book_process extension in §5.7, because its composite FK targets the unique key added there. Section order is conceptual, not executable migration order.

~~~sql
CREATE TABLE lp_learning_resource_book_projection (
    id UUID PRIMARY KEY,
    resource_revision_id UUID NOT NULL,
    document_id UUID NOT NULL,
    processing_run_id UUID NOT NULL,
    book_process_id UUID NOT NULL,
    book_id UUID NOT NULL,
    book_revision_id UUID NOT NULL,
    readiness_assessment_id UUID NOT NULL,
    authorization_basis VARCHAR(32) NOT NULL,
    classification_assertion_id UUID NULL,
    requested_by_sub VARCHAR(255) NULL,
    request_reason TEXT NULL,
    authorization_policy_version VARCHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_lp_resource_book_projection_revision_exact
        FOREIGN KEY (resource_revision_id, document_id, processing_run_id)
        REFERENCES lp_resource_revision (id, document_id, processing_run_id)
        ON DELETE RESTRICT,
    CONSTRAINT fk_lp_resource_book_projection_process_exact
        FOREIGN KEY (book_process_id, document_id, processing_run_id)
        REFERENCES lp_book_process (id, document_id, processing_run_id)
        ON DELETE RESTRICT,
    CONSTRAINT fk_lp_resource_book_projection_book_revision
        FOREIGN KEY (book_revision_id, book_id)
        REFERENCES lp_book_revision (id, book_id)
        ON DELETE RESTRICT,
    CONSTRAINT fk_lp_resource_book_projection_book_document
        FOREIGN KEY (document_id, book_id)
        REFERENCES lp_books (document_id, id)
        ON DELETE RESTRICT,
    CONSTRAINT fk_lp_resource_book_projection_exact_readiness
        FOREIGN KEY (readiness_assessment_id, book_revision_id, processing_run_id)
        REFERENCES lp_book_readiness_assessment (id, book_revision_id, processing_run_id)
        ON DELETE RESTRICT,
    CONSTRAINT fk_lp_resource_book_projection_classification_same_revision
        FOREIGN KEY (classification_assertion_id, resource_revision_id)
        REFERENCES lp_resource_classification_assertion (id, resource_revision_id)
        ON DELETE RESTRICT,
    CONSTRAINT ck_lp_resource_book_projection_basis
        CHECK (
            (authorization_basis = 'ACCEPTED_BOOK_CLASSIFICATION'
             AND classification_assertion_id IS NOT NULL)
            OR
            (authorization_basis = 'EXPLICIT_REQUEST'
             AND requested_by_sub IS NOT NULL)
        ),
    CONSTRAINT uq_lp_resource_book_projection_revision
        UNIQUE (resource_revision_id, book_revision_id)
);
~~~

Required supporting unique keys are already present in the inspected Book schema or are added in the adjacent table definitions: lp_book_revision(id, book_id), lp_books(document_id, id), lp_resource_revision(id, document_id, processing_run_id), lp_book_process(id, document_id, processing_run_id), lp_book_readiness_assessment(id, book_revision_id, processing_run_id), and lp_resource_classification_assertion(id, resource_revision_id). Verify exact names/order against the live ORM/migration chain before generating the migration.

Insert only after the exact BookProcess succeeds, the BookRevision is persisted, and the exact BookReadinessAssessment is recorded. The composite FKs tie the ResourceRevision, BookProcess, BookRevision, and readiness assessment to the same document/run and tie the classification assertion to the same ResourceRevision. Service validation still enforces that the referenced classification is authoritative BOOK when that authorization basis is used and that the readiness assessment satisfies the existing downstream eligibility policy.

### 5.7 Extend lp_book_readiness_assessment

The current readiness assessment already records book_revision_id and processing_run_id and has a unique key containing both, but its current key order does not support the projection FK. Add an explicit composite unique key:

~~~sql
ALTER TABLE lp_book_readiness_assessment
    ADD CONSTRAINT uq_lp_assessment_id_revision_run
        UNIQUE (id, book_revision_id, processing_run_id);
~~~

Resource-linked Book projections require a non-null processing_run_id. Legacy assessments with a null processing_run_id remain valid but cannot qualify a LearningResource projection.

### 5.8 Extend lp_book_process

Extend existing BookProcessRow / lp_book_process:

~~~sql
ALTER TABLE lp_book_process
    ADD COLUMN resource_revision_id UUID NULL,
    ADD COLUMN authorization_basis VARCHAR(32) NULL,
    ADD COLUMN classification_assertion_id UUID NULL,
    ADD COLUMN requested_by_sub VARCHAR(255) NULL,
    ADD COLUMN request_reason TEXT NULL,
    ADD COLUMN authorization_policy_version VARCHAR(64) NULL;

ALTER TABLE lp_book_process
    ADD CONSTRAINT uq_lp_book_process_id_document_run
        UNIQUE (id, document_id, processing_run_id),
    ADD CONSTRAINT fk_lp_book_process_resource_revision_exact
        FOREIGN KEY (resource_revision_id, document_id, processing_run_id)
        REFERENCES lp_resource_revision (id, document_id, processing_run_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT fk_lp_book_process_classification_same_revision
        FOREIGN KEY (classification_assertion_id, resource_revision_id)
        REFERENCES lp_resource_classification_assertion (id, resource_revision_id)
        ON DELETE RESTRICT,
    ADD CONSTRAINT ck_lp_book_process_authorization_basis
        CHECK (
            authorization_basis IS NULL
            OR (
                (authorization_basis = 'ACCEPTED_BOOK_CLASSIFICATION'
                 AND classification_assertion_id IS NOT NULL)
                OR
                (authorization_basis = 'EXPLICIT_REQUEST'
                 AND requested_by_sub IS NOT NULL)
            )
        ),
    ADD CONSTRAINT ck_lp_book_process_resource_authorization_tuple
        CHECK (
            (resource_revision_id IS NULL
             AND authorization_basis IS NULL
             AND classification_assertion_id IS NULL
             AND requested_by_sub IS NULL
             AND request_reason IS NULL
             AND authorization_policy_version IS NULL)
            OR
            (resource_revision_id IS NOT NULL
             AND processing_run_id IS NOT NULL
             AND authorization_basis IS NOT NULL
             AND authorization_policy_version IS NOT NULL)
        );
~~~

The composite unique key is required by the successful-projection table. New resource-triggered attempts populate resource_revision_id, authorization_basis, and authorization_policy_version. An accepted-classification attempt also records classification_assertion_id; an explicit request records requested_by_sub and optional request_reason. Legacy rows remain valid with all new authorization fields null. The existing nullable processing_run_id means the composite FK is inactive for legacy/unbound attempts; resource-triggered Book attempts must always have a non-null exact run.

Do not add a duplicate attempt table if existing BookProcess/BookReadinessAssessment already represent attempt status and diagnostics.

### 5.9 Deletion and ownership

- Resource owner is server-derived.
- The resource/document composite FK enforces matching owner_sub.
- Course ownership uses CourseAccessPolicy because Course owner_id is numeric.
- Course deletion may cascade association rows only if that matches existing Course deletion semantics; never cascade into LearningResource or source data.
- No LearningResource delete API in v1.
- Source documents, processing runs, snapshots, resource revisions, classification assertions, and Book revisions use RESTRICT semantics.

---

## 6. SQLAlchemy models and files

### 6.1 Existing Course model

**Update:** `src/learning_platform/infrastructure/persistence/models/course.py`

Add:

- `subject: Mapped[str | None] = mapped_column(String(128), nullable=True)`
- `level: Mapped[str | None] = mapped_column(String(64), nullable=True)`

Keep all existing fields and semantics.

### 6.2 New persistence models

**New:** `src/learning_platform/infrastructure/persistence/models/learning_resource.py`

Define:

1. `LearningResourceRow`
2. `ResourceRevisionRow`
3. `CourseLearningResourceRow`
4. `ResourceClassificationAssertionRow`
5. `LearningResourceBookProjectionRow`

Use SQLAlchemy 2 typed mappings, existing `Base` and `JsonType`, named constraints, timezone-aware timestamps, and explicit composite foreign keys. Do not place these models in `models/course.py`.

**Update:** `src/learning_platform/infrastructure/persistence/models/__init__.py`

Import/export all five rows for metadata discovery and test schema creation.

**Update:** `src/learning_platform/infrastructure/persistence/models/book_readiness_assessment.py`

Add `UniqueConstraint("id", "book_revision_id", "processing_run_id", name="uq_lp_assessment_id_revision_run")`.

**Update:** `src/learning_platform/infrastructure/persistence/models/book_process.py`

Add nullable `resource_revision_id`, `authorization_basis`, `classification_assertion_id`, `requested_by_sub`, `request_reason`, and `authorization_policy_version`, plus the exact composite FKs/unique key/check from §5.8.

Do not add a ResourceRevisionSourceSnapshot ORM model.

### 6.3 Domain model

**New:** `src/learning_platform/models/learning_resource.py`

Define:

- `LearningResource`
- `ResourceRevision`
- `CourseLearningResource`
- `ResourceClassificationAssertion`
- `BookProjectionAuthorization`
- `SourceRole`
- `BookClassification`
- `ClassificationOrigin`
- `ClassificationStatus`

Do not add a generic ResourceType enum.

Validation:

- title trimmed, non-empty, max 512;
- description/owner_notes nullable, max 4,000;
- subject max 128; intended_level max 64;
- at most 30 tags, each trimmed/non-empty/max 64 and case-insensitively deduplicated;
- owner_sub is non-empty and never client-supplied;
- revision_number positive;
- revision requires exactly one exact document/run/snapshot tuple;
- Course role belongs to the fixed list;
- position null or non-negative;
- automated assertion always CANDIDATE;
- accepted assertion requires actor and accepted timestamp;
- confidence null or in [0,1];
- supersedes reference must belong to the same ResourceRevision;
- persisted assertions are immutable; superseded is a derived response state, never an UPDATE to an earlier assertion.

---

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

### 7.4 ResourceClassificationRepository

**New:** `src/learning_platform/infrastructure/persistence/repositories/resource_classification.py`

Methods:

~~~python
async def append_assertion(
    self, assertion: ResourceClassificationAssertion
) -> ResourceClassificationAssertionRow: ...
async def list_for_revision(
    self, resource_revision_id: UUID
) -> list[ResourceClassificationAssertionRow]: ...
async def find_by_id(
    self, assertion_id: UUID
) -> ResourceClassificationAssertionRow | None: ...
async def get_authoritative_assertions(
    self, resource_revision_id: UUID
) -> list[ResourceClassificationAssertionRow]: ...
~~~

The repository persists assertions; the service decides authority/conflict. It must expose immutable append operations only; do not add update/delete methods for assertion rows. Export new repositories from `src/learning_platform/infrastructure/persistence/repositories/__init__.py` where consistent with existing conventions.

---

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

### 8.4 ResourceClassificationService

**New:** `src/learning_platform/services/resource_classification_service.py`

Methods:

~~~python
async def record_candidate(
    self, resource_revision_id: UUID, classification: BookClassification,
    classifier_name: str, classifier_version: str,
    confidence: float | None, rationale: str | None,
    evidence: dict[str, object]
) -> ResourceClassificationAssertion: ...
async def accept_owner_decision(
    self, actor: ResourceActor, resource_revision_id: UUID,
    classification: BookClassification
) -> ResourceClassificationAssertion: ...
async def record_trusted_upstream(
    self, source_provider: str, provider_version: str,
    resource_revision_id: UUID, classification: BookClassification,
    evidence: dict[str, object]
) -> ResourceClassificationAssertion: ...
async def get_effective_classification(
    self, resource_revision_id: UUID
) -> EffectiveClassification: ...
async def list_history(
    self, actor: ResourceActor, resource_revision_id: UUID
) -> list[ResourceClassificationAssertion]: ...
~~~

Owner decisions are authoritative for the exact revision. Automated claims remain candidates. Upstream claims are candidates unless provider trust is explicitly approved. Preserve all provenance and history. Classification assertions are append-only; a replacement decision appends a new assertion with supersedes_id and never mutates the prior row. Effective supersession is derived, not stored by updating status. Conflicting non-superseded authoritative assertions return CONFLICT; no last-write-wins. Classification does not carry forward to a new ResourceRevision automatically.

### 8.5 BookProjectionAuthorizationPolicy

**New:** `src/learning_platform/services/book_projection_authorization.py`

Methods:

~~~python
async def authorize_automatic_projection(
    self, resource_revision_id: UUID
) -> BookProjectionAuthorization: ...
async def authorize_explicit_projection(
    self, actor: ResourceActor, resource_revision_id: UUID,
    reason: str | None
) -> BookProjectionAuthorization: ...
async def verify_before_assembly(
    self, authorization: BookProjectionAuthorization
) -> None: ...
async def verify_before_downstream_enqueue(
    self, book_revision_id: UUID, processing_run_id: UUID
) -> None: ...
~~~

Automatic projection requires one accepted authoritative BOOK assertion for the exact ResourceRevision. It is prohibited for no classification, UNDETERMINED, NOT_BOOK, candidate-only, untrusted upstream, conflicting, or superseded-only states.

An explicit authorized request is an independent authorization basis. It does not change classification authority or bypass Book validation/readiness. Return a typed authorization containing resource revision, document, run, snapshot, basis, classification assertion where applicable, actor for explicit request, and policy version. Never accept a caller-supplied boolean is_book.

---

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

Client calls existing `POST /lp/api/documents/{upload_id}/process` using upload_id, not canonical document_id. The route resolves the upload directory, authorizes .owner_sub, resolves file path, and queues processing. The pipeline derives the same canonical document_id from the resolved path.

Add a test proving the new upload response's canonical document_id equals the ID persisted by the pipeline. Do not change the legacy upload endpoint's mandatory Course fields; the new route is the Course-independent upload path.

### 9.4 ResourceRevision publication hook

**Existing integration point:** `src/learning_platform/services/document_persister.py`; verify exact method names at implementation.

Call `LearningResourceService.record_published_snapshot(...)` only after:

1. exact CanonicalSourceSnapshotRow exists;
2. DocumentProcessingRunArtifactRow selects that snapshot;
3. processing run is in the published state;
4. DocumentCurrentRunRow selects the published run where required by the existing publication contract.

Create ResourceRevision in the same transaction as publication where practical. Otherwise use a durable, idempotent post-commit mechanism, not an in-memory callback that can be lost.

Reprocessing with a new published snapshot appends a new ResourceRevision. Old revisions/classifications remain unchanged. Failed or partial runs create no revision and do not replace the last successful revision.

---

## 10. Book projection integration

### 10.1 One-resource/one-document projection

Book projection is an optional projection of one ResourceRevision. It is not a Course operation. The BookPipeline continues to consume one exact document and processing run. Course siblings are never concatenated.

### 10.2 New BookProjectionService

**New:** `src/learning_platform/services/book_projection_service.py`

Methods:

~~~python
async def request_automatic_projection(
    self, resource_revision_id: UUID
) -> BookProjectionRequestResult: ...
async def request_explicit_projection(
    self, actor: ResourceActor, resource_revision_id: UUID,
    reason: str | None
) -> BookProjectionRequestResult: ...
async def execute_projection(
    self, book_process_id: UUID
) -> BookProjectionResult: ...
async def record_projection_success(
    self, resource_revision_id: UUID, book_revision_id: UUID,
    readiness_assessment_id: UUID,
    authorization: BookProjectionAuthorization
) -> None: ...
~~~

The service obtains authorization, resolves exact document/run/snapshot, creates BookProcess with resource_revision_id and authorization provenance, does not enqueue agents, executes through the existing poller, and records the successful ResourceRevision-to-BookRevision link together with the exact BookReadinessAssessment. Before insertion, verify assessment.book_revision_id equals the returned BookRevision and assessment.processing_run_id equals both ResourceRevision.processing_run_id and BookProcess.processing_run_id. Failure leaves source snapshot and ResourceRevision intact.

### 10.3 Gate every Book entry point

Review the actual current callers for:

- DocumentPersister._persist_outputs()
- BookProcessPoller / BookPipeline.run()
- direct structure.attach_book()
- pagewise attach_completed_units()
- run-artifact publication
- downstream agent enqueue

D3 behavior:

- source snapshot publication is independent of Book assembly;
- accepted authoritative BOOK may authorize automatic projection;
- explicit authorized request may authorize projection;
- unknown, candidate-only, conflicting, and accepted NOT_BOOK do not auto-trigger;
- PRIMARY_TEXTBOOK role alone is not authorization;
- Book failure does not invalidate source publication;
- failed/provisional/degraded/structurally invalid/not-ready Book cannot authorize downstream agents;
- consumers continue to require the exact BookRevision and BookReadinessAssessment tuple.

A legacy path with no LearningResource/ResourceRevision must not bypass D3. It remains source-only unless an explicit authorized Book request is recorded through the same policy. Do not grandfather automatic Book creation.

### 10.4 Integration files

Inspect and update only as required:

- `src/learning_platform/pipeline/book_pipeline.py`
- `src/learning_platform/poller.py` and actual BookProcessPoller implementation
- `src/learning_platform/infrastructure/persistence/models/book_process.py`
- `src/learning_platform/infrastructure/persistence/repositories/book_process.py`
- `src/learning_platform/infrastructure/persistence/models/book_revision.py`
- `src/learning_platform/infrastructure/persistence/repositories/book.py`
- `src/learning_platform/services/book_studyplan_integrity.py`
- `src/learning_platform/services/document_persister.py`
- `src/learning_platform/pipeline/document/structure.py`
- `src/learning_platform/pipeline/pagewise/attach.py`
- `src/learning_platform/infrastructure/persistence/repositories/agent_process.py`

These are integration points, not blanket permission to rewrite.

On successful projection verify BookRow.document_id == ResourceRevision.document_id, processing_run_id matches, run artifact selects the exact snapshot, and BookRevision belongs to that Book. Insert lp_learning_resource_book_projection. Do not add course_id to BookRevision.

---

## 11. API contracts and route files

All endpoints mount under /lp/api.

### 11.1 Schemas

**New:** `src/learning_platform/api/schemas/learning_resource.py`

Define LearningResourceCreateRequest, LearningResourceMetadataPatchRequest, LearningResourceResponse, LearningResourceDetailResponse, LearningResourceListResponse, ResourceRevisionResponse, ResourceClassificationDecisionRequest, ResourceClassificationAssertionResponse, and LearningResourceUploadResponse.

**New:** `src/learning_platform/api/schemas/course_learning_resource.py`

Define CourseLearningResourceCreateRequest, CourseLearningResourcePatchRequest, CourseLearningResourceResponse, CourseLearningResourceListResponse, and CourseWithLearningResourcesResponse.

Use Pydantic v2 and UUID types. Do not expose owner_sub, owner_id, internal classifier actor IDs, or local storage paths unless an existing API contract requires it.

### 11.2 Learning Resource routes

**New:** `src/learning_platform/api/routes/learning_resources.py`

- `POST /lp/api/learning-resources` — create metadata only; 201; no Course/document required.
- `GET /lp/api/learning-resources` — owner-scoped list with optional subject/search/limit/offset.
- `GET /lp/api/learning-resources/{resource_id}` — metadata, source summary, latest published ResourceRevision, processing state, classification summary, and associated Courses/roles.
- `PATCH /lp/api/learning-resources/{resource_id}` — update metadata only. Omitted field means unchanged; explicit null clears nullable fields; tags [] clears tags. Never create ResourceRevision.
- `POST /lp/api/learning-resources/{resource_id}/source` — multipart upload; returns upload_id and canonical document_id.
- `GET /lp/api/learning-resources/{resource_id}/revisions` — immutable history with exact source/run/snapshot IDs.
- `GET /lp/api/resource-revisions/{resource_revision_id}/classification` — assertion history and effective authority/conflict state.
- `POST /lp/api/resource-revisions/{resource_revision_id}/classification-decisions` — request contains classification only; server sets actor/origin/status/timestamps.
- `POST /lp/api/resource-revisions/{resource_revision_id}/book-projection` — explicit authorized projection request with optional reason.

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

Classification decision body:

~~~json
{ "classification": "BOOK" }
~~~

Explicit projection body:

~~~json
{ "reason": "Owner explicitly requests a Book projection." }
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

Classification decision: append assertion in one transaction. Preserve history; prefer append-only supersession links over mutating old rows. Resolve conflicts explicitly.

### 12.3 Error mapping

| Condition | HTTP |
|---|---:|
| Resource missing/not owned | 404 |
| Course missing/not accessible | 404 |
| Invalid metadata/tag/role/position | 422 |
| Resource already linked to a different document | 409 |
| Duplicate Course/resource association | 409 |
| Missing numeric Course owner identity | 403 |
| Classification conflict | 409 |
| Book projection unauthorized | 409 |
| No published ResourceRevision yet | 409 |
| Internal persistence failure | 500 with correlation ID; no SQL/path leakage |

---

## 13. Migration plan

Proposed migration filename:

`<configured-alembic-versions-dir>/<revision>_learning_resource_course_associations.py`

Resolve the directory from the actual Alembic configuration first. Repository notes mention root alembic/, but the exact path was not confirmed at this branch reference. Do not create another migration tree.

Migration operations (execute in this dependency order):

1. Add subject and level to lp_courses.
2. Add unique (id, owner_sub) to lp_documents.
3. Create lp_learning_resource, including unique (id, document_id).
4. Create lp_resource_revision, including unique (id, document_id, processing_run_id).
5. Create lp_course_learning_resource.
6. Create lp_resource_classification_assertion, including unique (id, resource_revision_id).
7. Add the composite unique key to lp_book_readiness_assessment for (id, book_revision_id, processing_run_id).
8. Extend lp_book_process with resource authorization columns, its composite unique key, and its composite FKs/checks.
9. Create lp_learning_resource_book_projection last, after every referenced composite unique key exists.
10. Add the remaining indexes and validate the complete FK graph.

**No inferred backfill.** Do not automatically create LearningResources for every existing lp_documents row. Existing docs may lack owner_sub; titles do not prove resource identity; BookShelf/document membership is not CourseLearningResource; existing Book presence does not prove accepted BOOK classification; roles cannot be inferred reliably. Existing documents remain legacy until explicitly registered or separately approved deterministic backfill.

Use the isolated test DB and repository migration wrapper. Do not apply migrations to production/shared DBs. Do not rewrite documents/snapshots or delete existing Book, BookShelf, StudyPlan, or Course rows. Downgrade must document that it drops new Learning Resource data.

---

## 14. UI behavior

The inspected repository is the FastAPI LP backend. No frontend source path was established, so this section defines screen/API behavior without inventing frontend filenames. Implement UI in the actual frontend repository once its path is identified.

### 14.1 Course detail

Show Course title, subject, level, description, and associated resources.

Inventory columns:

| Column | Value |
|---|---|
| Resource | LearningResource.title |
| Subject | LearningResource.subject |
| Level | LearningResource.intended_level |
| Course role | CourseLearningResource.source_role |
| Processing | exact latest published ResourceRevision/run |
| Book status | projection status for exact ResourceRevision |
| Actions | open, change role/order, remove association |

### 14.2 Learning Resource detail

Show resource metadata separately from parser-observed source metadata:

1. Resource identity and owner metadata.
2. Source document identity and filename/source label.
3. Processing history and ResourceRevisions.
4. Classification assertions and review state.
5. Optional Book projection and Book readiness.
6. Courses using this resource, with each Course-specific role.

Never overwrite resource title with parser-observed source title.

### 14.3 Registration flow

1. Create LearningResource with title and optional metadata.
2. Upload one source document.
3. Register canonical document identity and queue processing.
4. Processing publishes canonical snapshot.
5. Append ResourceRevision.
6. Classifier may create candidate.
7. Owner accepts or changes classification.
8. Book projection only under D3 authorization.
9. Associate resource with one or more Courses independently.

A resource may exist without a Course.

---

## 15. Tests and acceptance criteria

Create tests that prove domain boundaries, not merely successful HTTP responses.

### 15.1 Proposed test files

Domain:
- `tests/unit/test_learning_resource_models.py`
- `tests/unit/test_course_learning_resource_models.py`
- `tests/unit/test_resource_classification_models.py`

Persistence:
- `tests/unit/test_learning_resource_repository.py`
- `tests/unit/test_course_repository.py`
- `tests/unit/test_course_learning_resource_repository.py`
- `tests/unit/test_resource_classification_repository.py`
- `tests/unit/test_learning_resource_schema.py`

Services:
- `tests/unit/test_learning_resource_service.py`
- `tests/unit/test_course_access_policy.py`
- `tests/unit/test_course_learning_resource_service.py`
- `tests/unit/test_resource_classification_service.py`
- `tests/unit/test_book_projection_authorization.py`
- `tests/unit/test_learning_resource_ingestion_service.py`

API:
- `tests/api/test_learning_resources_api.py`
- `tests/api/test_course_learning_resources_api.py`
- `tests/api/test_course_resource_authorization.py`

Integration:
- `tests/integration/test_resource_revision_publication.py`
- `tests/integration/test_learning_resource_book_projection.py`
- `tests/integration/test_learning_resource_legacy_document_isolation.py`

If repository conventions use different test directories, follow those conventions while retaining these test groups. Do not create duplicate packages just to match illustrative paths.

### 15.2 Course and association tests

1. Course may have zero resources.
2. Course may associate University Physics, Instructor Notes, and MIT Mechanics Notes as three distinct resources, each with its own CanonicalDocument and ResourceRevision history.
3. One resource may be associated with two Courses.
4. Same resource may have different roles in different Courses.
5. Duplicate association rejected.
6. Removing association does not delete resource/document/snapshots/revisions/classifications/Book.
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
9. Classification on revision N does not authorize N+1.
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

### 15.6 Classification tests

1. Automated BOOK assertion is CANDIDATE.
2. Confidence 1.0 grants no authority.
3. Automated assertion requires classifier/version.
4. Owner accepts BOOK and accepted owner assertion is recorded.
5. NOT_BOOK does not delete source.
6. UNDETERMINED does not authorize Book.
7. Untrusted upstream remains candidate.
8. Trusted upstream authoritative only under approved policy.
9. Reclassification preserves history.
10. Conflicting authoritative assertions return conflict; no last-write-wins.
11. Classification applies only to exact ResourceRevision.
12. Client cannot self-assert origin/status/actor/timestamps.

### 15.7 Book projection tests

1. Accepted authoritative BOOK authorizes automatic projection.
2. Explicit authorized request authorizes independently.
3. Explicit request does not change classification.
4. Candidate-only BOOK, NOT_BOOK, UNDETERMINED, and conflict block automatic projection.
5. PRIMARY_TEXTBOOK role alone does not authorize.
6. BookPipeline receives exact ResourceRevision document/run.
7. Projection uses one document/snapshot only.
8. Course siblings are never concatenated.
9. Failure leaves source snapshot and ResourceRevision intact.
10. BookRevision linked to exact ResourceRevision.
11. Existing readiness remains tied to exact BookRevision.
12. Failed/degraded/ineligible Book cannot enqueue agents.
13. Direct, poller, pagewise, and downstream entry points cannot bypass policy.
14. Legacy document without LearningResource does not auto-trigger Book under D3; explicit authorization required.

### 15.8 Authorization and migration tests

- Owner can read/update; other owner cannot.
- Foreign owner cannot upload, classify, or associate resource.
- Course owner can manage association; non-owner cannot.
- owner_sub is never compared directly to numeric CourseRow.owner_id.
- Missing numeric identity bridge fails closed.
- Null Course owner does not silently grant writes.
- UUID guessing does not reveal foreign existence.
- Resource/document owner mismatch blocked in service and DB.
- Composite FK target `(lp_learning_resource.id, document_id)` is declared unique and rejects mismatched resource/document pairs.
- ResourceRevision-to-snapshot and BookProcess-to-ResourceRevision composite FKs reject cross-document or cross-run tuples.
- Classification supersedes FK rejects a target from another ResourceRevision.
- BookProcess resource authorization tuple check rejects resource-linked attempts missing an exact processing run, authorization basis, or policy version, while preserving legacy rows with all new fields null.
- Classification history is append-only; replacement creates a new row and leaves prior assertion bytes/status unchanged.
- Book projection composite FKs reject a BookRevision/BookProcess from a different document or processing run.
- Book projection requires a readiness assessment whose book_revision_id and processing_run_id match the exact projection BookRevision and ResourceRevision run.
- Migration creates tables/constraints/indexes.
- Existing rows remain readable; no inferred backfill.
- SQLite schema creation works with repository JSON conventions.
- PostgreSQL verifies composite FKs and migration.
- Downgrade documented and never applied to production/shared DB.

### 15.9 Completion gate

Implementation is complete only when Course aggregates independent Learning Resources; CourseLearningResource is the sole association; each resource has at most one document in v1; each ResourceRevision pins one exact snapshot; database composite FKs enforce same-resource/document/run/snapshot identity; metadata and Course edits create no ResourceRevision; roles are association-specific; classification is exact-revision/provenance-aware; D3 is enforced at all Book paths; Book projections are single-document and linked to exact ResourceRevision; existing processing history is preserved; focused tests/regressions pass; migration evidence is recorded; no StudyPlan/generalized LMS/multi-source Book scope is introduced.

---

## 16. Implementation sequence and file inventory

### Phase 0 — Read-only preflight

Read AGENTS.md and inspect:

- `src/learning_platform/infrastructure/persistence/models/course.py`
- `src/learning_platform/infrastructure/persistence/models/document.py`
- `src/learning_platform/infrastructure/persistence/models/processing_run.py`
- `src/learning_platform/infrastructure/persistence/models/book_process.py`
- `src/learning_platform/infrastructure/persistence/models/book_revision.py`
- `src/learning_platform/infrastructure/persistence/repositories/document.py`
- `src/learning_platform/api/routes/courses.py`
- `src/learning_platform/api/routes/documents_write.py`
- `src/learning_platform/api/routes/documents_common.py`
- `src/learning_platform/core/source_identity.py`
- `src/learning_platform/pipeline/book_pipeline.py`
- `src/learning_platform/api/app.py`
- actual Alembic config/migrations
- host Course ownership and JWT identity mapping

Record migration head and confirm whether lp_courses mirrors another canonical Course table.

Stop and ask owner before schema implementation if Course source-of-truth, numeric identity bridge, publication transaction seam, or one-document-per-resource assumption cannot be verified.

### Phase 1 — Persistence and migration

Update:
- `src/learning_platform/infrastructure/persistence/models/course.py`
- `src/learning_platform/infrastructure/persistence/models/book_process.py`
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
- `src/learning_platform/infrastructure/persistence/repositories/resource_classification.py`

Update repository __init__.py exports.

### Phase 3 — Services

Add:
- `src/learning_platform/services/learning_resource_service.py`
- `src/learning_platform/services/course_access_policy.py`
- `src/learning_platform/services/course_learning_resource_service.py`
- `src/learning_platform/services/resource_classification_service.py`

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

### Phase 6 — Book integration

Add:
- `src/learning_platform/services/book_projection_authorization.py`
- `src/learning_platform/services/book_projection_service.py`

Update only necessary seams in:
- `src/learning_platform/services/document_persister.py`
- `src/learning_platform/infrastructure/persistence/models/book_process.py`
- `src/learning_platform/infrastructure/persistence/repositories/book_process.py`
- `src/learning_platform/pipeline/book_pipeline.py`
- actual BookProcessPoller
- direct/pagewise Book attach paths
- downstream agent enqueue paths

### Phase 7 — Verification

Run focused domain, schema, repository, service, API, authorization, publication, and Book-policy tests; relevant document/processing/Book/poller regressions; applicable non-server suite; isolated PostgreSQL migration and server tests. Record exact commands, counts, skipped/xfail, environment, migration revision, and commit SHA. Collected-only tests are not passing evidence.

---

## 17. Coding-agent constraints

This document is a detailed design proposal, not production implementation authorization.

Before editing: read AGENTS.md, confirm branch/clean tree, verify each repository fact, confirm Alembic path and Course identity mapping, compare current code with named methods/routes, and report mismatches.

During implementation:

- Do not create a second Course table.
- Do not model Course as LearningResource.
- Do not place multiple independent documents in one LearningResource.
- Do not add ResourceRevisionSourceSnapshot M:N.
- Do not put source role on LearningResource or ResourceRevision.
- Do not create ResourceRevision for metadata or Course association edits.
- Do not overwrite owner metadata with parser metadata.
- Do not infer owner, Course access, or classification authority.
- Do not compare numeric owner_id with JWT sub.
- Do not bypass D3 through legacy/direct/poller/pagewise/downstream paths.
- Do not concatenate Course resources into one Book.
- Do not change StudyPlan semantics.
- Do not weaken tests or add unrelated cleanup/dependencies.
- Do not apply production/shared migrations.
- Do not commit/push implementation without separate owner approval.

Final report must include baseline branch/commit, files changed, schema/migration revision, Course identity bridge evidence, upload_id/document_id proof, exact ResourceRevision snapshot proof, metadata/association no-revision proof, classification/D3 evidence, tests, migration environment, deviations and risks.

---

## 18. Decisions and deferred questions

### Fixed by this design

1. Course is the logical entity that combines Learning Resources.
2. LearningResource is one independent educational material, not a bundle.
3. The earlier ResourceRevision-to-many-snapshots interpretation of D1 is superseded by this corrected one-snapshot-per-revision contract; CourseLearningResource is the aggregation relationship.
3. Course-to-resource is many-to-many through CourseLearningResource.
4. Course-specific role lives on CourseLearningResource.
5. One LearningResource has at most one CanonicalDocument in v1.
6. One ResourceRevision pins exactly one exact CanonicalSourceSnapshot.
7. Resource metadata is mutable and does not create ResourceRevision.
8. Course association changes do not create ResourceRevision.
9. New published source snapshot creates a new ResourceRevision.
10. Classification applies to exact ResourceRevision.
11. Book projection is optional and D3-authorized.
12. Course resources are never concatenated into one Book.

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
10. Classification carry-forward across revisions.
11. Resource deletion/retention.
12. Course revision history.

These boundaries keep the initial implementation focused on Course aggregation over independent Learning Resources, with exact source provenance and optional per-resource Book projection.
