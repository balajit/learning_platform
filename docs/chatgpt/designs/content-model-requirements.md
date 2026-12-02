# Master-it Learning Platform — Content Model Requirements

**Date:** 2026-12-01  
**Status:** Proposed requirements; not implementation claims.  
**Owner:** `learning_platform`  
**Learner-state owner:** `master-it-backend`

**Service topology:** Learning Platform is an LP-owned backend-to-backend service. `lp_courses` is an LP-owned canonical entity. Component dependency is one-way: `master-it-backend → learning_platform`. References to the host backend are caller-supplied protocol metadata only; LP does not import, call, query, or depend on host-backend code, persistence, or authentication services.

## 1. Objective

Evolve the existing Learning Platform content model into a consistent, versionable, authorable and API-accessible representation of educational content. Preserve the existing document-processing pipeline and current Book/StudyPlan responsibilities while removing ambiguous identity and relationship contracts.

## 2. Scope

### In scope
- LP Course and external course mapping.
- Source Document and immutable content revision.
- Canonical document nodes and source provenance.
- LearningUnit hierarchy and relationships.
- Learning objectives/outcomes.
- Concepts, skills and relationships.
- Book as a presentation projection.
- StudyPlan as a sequence projection.
- Reusable learning activities and assessment content definitions.
- Content authoring/read APIs, validation, publication and lifecycle.
- Ownership boundary with main backend.

### Out of scope
- Student/user profile or identity storage.
- Enrollment and access entitlements.
- Learner attempts, answers, scores, progress, mastery estimates or notes.
- Student-specific flashcards and FSRS review state.
- Personalized recommendation decisions based on learner state.
- Moving or deleting legacy main-backend tables.
- Replacing document parsing, OCR, enrichment or agent pipelines.

## 3. Domain model and terminology

| Entity | Definition | Canonical responsibility |
|---|---|---|
| LP Course | LP-owned content container with optional external integration reference | Organize learning content |
| BookShelf | Optional named grouping of source documents within an LP course | Organize source material |
| Source Document | Uploaded/imported file and source metadata | Record origin |
| Document Revision | Immutable result of parsing/enrichment for a source document | Preserve versioned canonical content |
| Document Node | Typed source content block with provenance and stable ID | Canonical source content |
| LearningUnit | Pedagogical chunk: COURSE, MODULE, LESSON or TOPIC | Canonical learning hierarchy |
| LearningObjective | Stable, measurable outcome | State what learner should be able to do |
| Concept | Atomic knowledge item, including concept/skill/process/fact/rule/formula/vocabulary | Knowledge identity |
| LearningActivity | Reusable authored or generated activity definition | Define a learning interaction or assessment |
| Book | Ordered presentation view of a source document and units | Answer “where is the content?” |
| StudyPlan | Ordered learning sequence over units | Answer “what is learned and in what order?” |

**Identity rule:** LearningUnit IDs are the stable pedagogical identities. BookLesson and StudyPlanLesson are projections/associations to a LearningUnit, not alternative identities for the learning content. Do not use titles, names, or array positions as join keys.

**Content rule:** DocumentNode content is the source representation. BookItem is a presentation representation with explicit source references. Activity payloads are independently typed learning interactions and may reference one or more source nodes, units, objectives and concepts.

## 4. Functional requirements

Priority: **M** = Must for first usable content-model increment; **S** = Should; **L** = Later.

### 4.1 Course and curriculum

| ID | Priority | Requirement |
|---|---|---|
| CM-001 | M | LP shall maintain a UUID LP Course identity. |
| CM-002 | M | LP may store an opaque integrating-system course identifier as external metadata; it shall not assume that an external integer ID equals the LP UUID or require a host-backend lookup. |
| CM-003 | M | External course mapping shall be unique within the configured identity provider/system. |
| CM-004 | M | Course content shall be composed from ordered LearningUnits and source documents. |
| CM-005 | M | A source document may be associated with a course through a shelf or direct course-content association, without copying the source document. |
| CM-006 | S | Course metadata shall include title, description, status, difficulty, credits/estimated workload, locale and metadata. |
| CM-007 | M | Course APIs shall expose content metadata only; learner enrollments and progress remain in the main backend. |

### 4.2 Source documents and revisions

| ID | Priority | Requirement |
|---|---|---|
| CM-010 | M | A Source Document shall retain source URI/path, filename, media/source type, title, owner principal and timestamps. |
| CM-011 | M | Each successful processing publication shall create an immutable Document Revision. |
| CM-012 | M | A document shall expose one explicit active revision pointer. |
| CM-013 | M | A failed or partial processing run shall not replace the active published revision. |
| CM-014 | M | A revision shall identify its process/run, parser/pipeline version, source checksum, status and content checksum. |
| CM-015 | M | Document nodes shall have stable IDs within a revision and preserve type, order, parent, page, source location, bounding box, style and typed content. |
| CM-016 | M | Node IDs and all node references shall be validated against the same document revision. |
| CM-017 | S | Reprocessing shall preserve prior revisions and support comparison/rollback by changing the active revision pointer. |
| CM-018 | M | Document deletion/archive shall follow an explicit lifecycle and retention policy; no cascade may silently delete content still referenced by a course. |

### 4.3 LearningUnit hierarchy

| ID | Priority | Requirement |
|---|---|---|
| CM-020 | M | LearningUnit shall retain existing unit types COURSE, MODULE, LESSON and TOPIC for compatibility. |
| CM-021 | M | Every unit shall belong to one document revision and have a stable UUID. |
| CM-022 | M | Parent/child membership shall be stored relationally with explicit order and uniqueness. |
| CM-023 | M | Parent-child unit types shall be validated against allowed hierarchy rules. |
| CM-024 | M | A unit shall reference canonical source nodes through normalized node-reference rows. |
| CM-025 | M | A unit may be linked to multiple objectives and concepts. |
| CM-026 | M | Unit prerequisites shall be explicit directed edges with validation against self-reference and cycles. |
| CM-027 | M | Difficulty and estimated study time shall remain optional descriptive metadata, not learner mastery. |
| CM-028 | S | Units shall support status (draft, reviewed, published, archived) and origin (pipeline, author, imported). |
| CM-029 | M | A unit hierarchy shall have deterministic reading/display order. |

### 4.4 Learning objectives and outcomes

| ID | Priority | Requirement |
|---|---|---|
| CM-030 | M | Each objective shall have a stable UUID and canonical statement. |
| CM-031 | M | Objective shall support description, action verb, expected performance, optional condition/criterion, taxonomy level and metadata. |
| CM-032 | M | Objective-to-unit association shall be many-to-many with explicit order and provenance. |
| CM-033 | M | Objective-to-concept/skill and objective-to-activity associations shall be supported. |
| CM-034 | M | Objective source provenance shall link back to document revision and source node where extracted. |
| CM-035 | M | Extracted objectives shall be draft/unreviewed until validated or explicitly auto-published by configured policy. |
| CM-036 | S | Objectives shall support an optional measurable success criterion/rubric reference. |

### 4.5 Concepts and skills

| ID | Priority | Requirement |
|---|---|---|
| CM-040 | M | Concept shall have stable UUID, canonical name, category, description, aliases and metadata. |
| CM-041 | M | Existing categories shall remain supported: concept, skill, vocab, process, fact, rule, formula, definition. |
| CM-042 | M | Concept-to-unit and concept-to-source-node associations shall be normalized and revision-scoped. |
| CM-043 | M | Concept relationships shall have typed direction, weight, provenance and validation. |
| CM-044 | M | Prerequisite concept edges shall be checked for self-reference and cycles. |
| CM-045 | S | Concept merge/alias operations shall preserve historical IDs and association provenance. |
| CM-046 | S | Skills may gain optional domain, observable performance description and skill-family classification without changing current ConceptCategory.SKILL semantics. |

### 4.6 Learning activities and assessment content

| ID | Priority | Requirement |
|---|---|---|
| CM-050 | M | LP shall provide a common LearningActivity envelope for reusable content/activity definitions. |
| CM-051 | M | Activity shall have stable UUID, type, title, instructions, difficulty, estimated time, status, origin and revision. |
| CM-052 | M | Activity types shall include at minimum recall, explain, compare, predict, practice, quiz, flashcard seed, example, reflection, project and checkpoint. |
| CM-053 | M | Activity payload shall be a validated discriminated union; question variants shall support MCQ, true/false, fill-in-blank, short-answer, essay, matching and ordering where applicable. |
| CM-054 | M | Activity shall support many-to-many mappings to units, objectives, concepts and source nodes. |
| CM-055 | M | Correct answers, reference answers, rubric and explanations shall be stored as protected authoring fields and excluded from student-facing pre-submission responses. |
| CM-056 | M | AI-generated activities shall record generator/provider/model/prompt version and source references where available. |
| CM-057 | M | Generated activities shall be draft until validated/reviewed or a documented auto-publication policy is applied. |
| CM-058 | M | LP shall store definitions/seeds only; learner submissions, answers, scores, attempts and schedules remain in the main backend. |
| CM-059 | S | Activity variants shall support localization and accessibility metadata. |
| CM-060 | S | Content shall support reusable activities across units/courses without copying their payload. |

### 4.7 Book and StudyPlan projections

| ID | Priority | Requirement |
|---|---|---|
| CM-070 | M | Book shall remain the presentation projection: Book → Chapter → Lesson → Page → Item. |
| CM-071 | M | BookChapter and BookLesson unit references shall be validated against LearningUnit IDs and document revision. |
| CM-072 | M | BookItem shall preserve source node references and typed content validation. |
| CM-073 | M | StudyPlan shall remain a sequence projection, not a second content tree. |
| CM-074 | M | StudyPlanLesson shall reference LearningUnit and sequence metadata; copied title/objective fields shall be treated as generated snapshots. |
| CM-075 | M | StudyPlan prerequisites and milestone/checkpoint ordering shall be validated. |
| CM-076 | M | Book and StudyPlan integrity validation shall report missing, duplicate, stale and ambiguous mappings without silently rewriting content. |
| CM-077 | S | Book and StudyPlan shall identify the document revision from which they were generated. |

### 4.8 API, security and lifecycle

| ID | Priority | Requirement |
|---|---|---|
| CM-080 | M | APIs shall use UUIDs for LP resource identities and explicit opaque external IDs for integrating-system references. |
| CM-081 | M | All content APIs shall enforce LP-local authorization using caller-supplied signed-token data or equivalent credentials; LP shall not call or depend on the integrating backend for authentication. |
| CM-082 | M | LP shall authorize content ownership/edit rights using the authenticated principal and course/document ownership; no learner profile lookup is required. |
| CM-083 | M | Student-facing content responses shall omit answer keys and private authoring metadata. |
| CM-084 | M | Write APIs shall support optimistic concurrency via ETag/version or an explicit expected revision. |
| CM-085 | M | Lists shall have deterministic order, pagination and filters. |
| CM-086 | M | Validation errors shall identify the resource, field/path and violated rule. |
| CM-087 | M | Content mutations shall be transactional across aggregate and association rows. |
| CM-088 | M | Database changes shall use the existing `alembic.lp` migration chain and ADR-0002 persistence governance. |
| CM-089 | M | Existing read/upload/process endpoints shall remain compatible during additive rollout. |
| CM-090 | M | No new LP table may store learner IDs, student attempts, progress, grades, enrollment, notes, personal flashcards or FSRS review state. |

## 5. Non-functional requirements

- **Integrity:** enforce FK, uniqueness, ordering and same-revision references wherever possible.
- **Versioning:** published content revisions are immutable; update by creating a new revision.
- **Idempotency:** reprocessing the same source/run input must not create duplicate active content artifacts.
- **Performance:** paginate list endpoints; avoid unbounded document-tree responses for large documents; support aggregate reads.
- **Security:** answer keys and rubrics are not exposed before submission; authorize at aggregate boundary.
- **Auditability:** preserve actor, origin, timestamps, pipeline/model version and source provenance.
- **Compatibility:** additive migrations and additive API changes first; legacy data is backfilled before constraints are enforced.
- **Portability:** retain SQLite/PostgreSQL compatibility in line with LP's JsonType and ADR-0002 decisions.
- **Observability:** report pipeline-to-content validation failures and dangling references.

## 6. Acceptance criteria

1. Every content object has a stable UUID and explicit owning aggregate.
2. LP course IDs are not confused with main-backend integer course IDs.
3. A document revision can be published without mutating prior revision content.
4. All published unit node references resolve to nodes in that revision.
5. Unit parent/child and prerequisite relationships are deterministic and validated.
6. Objectives have stable IDs and map to units; objective text is not the only identifier.
7. Concepts map to units/source nodes through explicit associations.
8. Activities map to objectives/concepts/units and have validated typed payloads.
9. Book and StudyPlan are projections referencing LearningUnits.
10. APIs return documented schemas and do not leak answer keys.
11. No learner state is written to LP.
12. Migrations pass existing migration-chain and persistence smoke tests.
13. Existing document pipeline, Book/StudyPlan integrity tests and current read API tests remain green.

## 7. Traceability

The implementation gap evidence is in `../reviews/content-model-gap-analysis-20261201.md`. Technical schema, API contracts and interfaces are in `../architecture/content-model-technical-architecture.md`. Phased implementation is in `../implementation/content-model-implementation-plan.md`.


## 8. Authoritative service-boundary clarification (2026-12-02)

This section supersedes earlier requirements that call for LP to store a main-backend course identifier, external course mapping, or validate the main-backend JWT.

- LP is an independent component and must not reference entities or identifiers owned by `master-it-backend` or any other external application.
- LP Course IDs are LP-generated UUIDs. LP does not store backend course IDs or maintain backend-specific external-ID mappings.
- LP APIs and domain models use LP-owned entities and identifiers only. No backend user/student IDs, backend-specific claims, cross-service foreign keys, or backend-owned concepts may enter the LP schema.
- The backend depends on LP. It may store LP UUID references, call LP APIs, and maintain all mappings between backend context and LP content on its own side.
- Authentication/integration adapters must be generic and must not make LP depend on the identity model or token contract of a particular host application.
- LP owns reusable flashcard content/seeds. LP flashcard content is learner-independent and contains no student ID or scheduling state.
- The backend owns student-created/personal flashcards, learner-specific edits, decks/assignment, FSRS state, due dates and review history. The backend may reference or copy LP flashcard content by LP UUID.

When requirements elsewhere conflict with this section, this section is authoritative. In particular, revise CM-002/CM-003 and CM-080/CM-081 to conform to this one-way dependency rule before implementation.
