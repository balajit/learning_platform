# Adversarial Review: Book Creation in `learning_platform`

**Review date:** 2026-12-02
**Repository:** `balajit/learning_platform`
**Review scope:** Book creation processing logic, structural assembly, book domain shape, persistence, lifecycle, and downstream readiness.
**Disposition:** `REQUIRES ARCHITECTURAL REMEDIATION`
**Evidence qualification:** This is a code-informed architectural review of the main production path and relevant domain/persistence/integrity implementations. It is not a claim that every runtime failure has been reproduced or that every assembler test, renderer, and consumer has been exhaustively audited.

---

## 1. Executive assessment

The implementation has a reasonable foundation for converting extracted documents into a hierarchical content representation. Book creation is separated into an asynchronous pipeline, which is architecturally useful because book assembly can be rerun without repeating document extraction.

The central concern is that the current implementation does not sufficiently separate:

1. **Source-document structure** — physical pages, extracted nodes, coordinates, and original ordering.
2. **Book structure** — parts, chapters, sections, subsections, topics, and content organization.
3. **Learning structure** — learning units, objectives, concepts, prerequisites, and study-plan progression.

The current `CanonicalBook` is positioned between these responsibilities. The assembler uses page and heading heuristics to create chapter/lesson/page hierarchy and maps the resulting lessons to learning units. This can produce a technically valid book record whose semantic structure, educational meaning, or learning readiness is incorrect.

Do not respond to these issues by simply adding more heuristics to `BookAssembler`. Establish the target book model and source-to-book mapping contract first.

## 2. Production path reviewed

The observed high-level flow is:

### Pipeline 1 — Document processing

Source document → parser → `CanonicalDocument` → normalization/page grouping/enrichment → learning-unit generation → concept extraction → graph generation → sequencing → `DocumentPersister`.

The document persister saves canonical document and learning artifacts and creates book-processing work.

### Pipeline 2 — Book creation

`BookProcessPoller` → `BookPipeline` → load canonical document, learning units, and figure images → `BookAssembler` → book/study-plan integrity validation → `BookRepository` persistence → downstream agent-process enqueue.

Relevant implementation files identified during the review:

| Responsibility | Source path |
|---|---|
| Book domain model | `src/learning_platform/models/book.py` |
| Book assembly | `src/learning_platform/stages/book_assembler/assembler.py` |
| Book orchestration | `src/learning_platform/pipeline/book_pipeline.py` |
| Background polling | `src/learning_platform/poller.py` |
| Book persistence | `src/learning_platform/infrastructure/persistence/repositories/book.py` |
| Book database schema | `src/learning_platform/infrastructure/persistence/models/book.py` |
| Book/study-plan validation | `src/learning_platform/services/book_studyplan_integrity.py` |
| Document persistence/job creation | `src/learning_platform/services/document_persister.py` |
| Book process persistence | `src/learning_platform/infrastructure/persistence/repositories/book_process.py` |

The separation is useful, but it introduces a second consistency boundary: a successfully processed document does not necessarily imply a successfully created, structurally correct, or learning-ready book.

---

## 3. Processing-logic findings

### P1 — Page-first assembly is used as a proxy for semantic structure

**Severity:** P0 / Critical correctness concern
**Component:** `stages/book_assembler/assembler.py`

The assembler groups document nodes by page, detects heading anchors, constructs lessons from page groups, constructs chapters from lessons, and associates generated structures with learning units.

When headings are absent, fixed/adaptive page grouping is used. The reviewed implementation uses a target of five pages per lesson, minimum four, maximum six, and a target of five lessons per chapter.

Physical page boundaries are not educational boundaries. A chapter may span 35 pages; a lesson may span two pages or eleven pages; a lesson may begin at the bottom of one page and continue on the next. Page chunking cannot reliably reconstruct the author's educational organization.

**Recommendation:** Use semantic structure as the primary source of truth. Treat page boundaries as source-location/presentation boundaries, not the default determinant of chapter and lesson identity. Any fallback segmentation must be explicitly classified as inferred and carry confidence/provenance.

### P2 — Heading classification depends too heavily on textual conventions

**Severity:** P0 / Critical correctness concern
**Component:** `stages/book_assembler/assembler.py`

Heading classification uses keywords such as `chapter`, `unit`, `module`, `part`, `lesson`, `section`, `topic`, and `lab`, together with heading levels.

Failure modes include:
- “Introduction” can be a chapter or lesson.
- “Part II” may be a major part rather than a chapter.
- Numbered headings may contain no recognized keyword.
- PDF heading levels can be absent or incorrect.
- A subsection may be mistaken for a lesson.

`_extract_heading_signals()` retains only the first chapter and first lesson heading found on a page. A page containing multiple lesson headings can therefore lose structural transitions.

**Recommendation:** Heading detection should emit structural candidates with evidence, source location, proposed level, and confidence. Do not immediately convert a text match into a definitive chapter/lesson boundary. Preserve multiple candidate headings on a page.

### P3 — Source-node ownership boundary qualification is overly restrictive

**Severity:** P1 / High
**Component:** `stages/book_assembler/assembler.py`

The assembler analyzes `LearningUnit.source_node_ids` and checks source-node resolution, minimum node count, contiguity, overlapping claims, and sibling-order consistency.

This is a sound direction, but requiring at least two source nodes can classify a valid short lesson represented by one node as unreliable. A single-node lesson can be valid when ownership and hierarchy are otherwise established.

**Recommendation:** Base boundary reliability on evidence quality, ownership, and structural relationships, not a minimum node count alone. Distinguish “single-node but unambiguous” from “insufficient evidence.”

### P4 — Partial unit coverage can produce structurally incomplete lessons

**Severity:** P0 / Critical correctness concern
**Component:** `stages/book_assembler/assembler.py`

Reliable unit boundaries are used to create lesson slices, while remaining unclaimed nodes are segmented separately. If one unit in a contiguous sequence has unreliable boundaries, reliable neighboring units may be assembled independently and the residual unit segmented as a separate fallback. This can create artificial lessons, break continuity, and alter chapter grouping.

**Recommendation:** Build and validate a complete source-node ownership/disposition partition before generating the final hierarchy. Reconcile residual content with neighboring units. Every source node must have exactly one documented disposition unless an explicit multi-reference relationship is intended.

### P5 — Ambiguous unit mappings can be followed by order-based fallback mappings

**Severity:** P0 / Critical correctness concern
**Component:** `stages/book_assembler/assembler.py`

The assembler uses source-node overlap and then order-based fallback. Equal normalized overlap can produce an ambiguity diagnostic and initially leave a segment unmatched, but remaining unmatched segments can subsequently be paired with remaining units by order.

An order correspondence does not establish semantic correspondence. Recording `ORDER_BASED_FALLBACK` as a warning does not make the mapping correct.

**Recommendation:** Ambiguous mappings must remain unresolved until reconciled. If a fallback mapping is retained for degraded display, preserve an explicit unresolved/degraded status and prevent it from being treated as an authoritative learning-unit mapping.

### P6 — Content conversion loses source semantics

**Severity:** P0 / Critical correctness concern
**Component:** `stages/book_assembler/assembler.py`, `_node_to_item()`

The assembler supports headings, paragraphs, figures, tables, equations, code blocks, lists, questions, form areas, notes, definitions, references, and callouts. However, some canonical semantic types are converted to generic `TextItem` representations.

Examples:
- Exercise → `TextItem`
- Note → `TextItem`
- Definition → `TextItem`
- Callout → `TextItem`
- Reference → `TextItem`

A `Question` can become `QuestionItem`, so exercises and questions do not retain consistent semantic distinction. An exercise requiring student interaction may become indistinguishable from explanatory prose.

Tables are also flattened in ways that may lose cell spans, alignments, and cell-level styles. Lists use metadata for nesting rather than a fully explicit nested content model.

**Recommendation:** Preserve semantic types throughout the book domain. Do not require downstream consumers to reconstruct source meaning from metadata. Define explicit mappings for every canonical content type and classify unsupported/lossy conversions.

### P7 — Image representation can create incomplete and expensive books

**Severity:** P1 / High
**Component:** `BookPipeline`, `BookAssembler`

The pipeline hydrates image bytes from `lp_document_images`; the assembler base64-encodes bytes into `ImageItem.data`.

Risks:
- An `ImageItem` can be created with empty data when bytes are unavailable.
- Base64 image payloads embedded in JSON-backed book content can significantly increase database size and read payloads.
- Reassembly can duplicate image bytes even though canonical document image storage already exists.

**Recommendation:** Store a stable asset identifier/storage reference in book content. Keep image bytes in asset storage. Missing assets should create explicit incomplete/degraded status, not a visually valid-looking empty image item.

### P8 — Page and structural ordering lack a general relationship contract

**Severity:** P1 / High
**Component:** `BookAssembler`

The assembler sorts nodes by `seq` and pages by page number. Specialized handling exists for some continuation patterns, but there is no general relationship model for content spanning multiple nodes/pages.

Examples include questions spanning nodes, figure captions separated from figures, table child nodes, sections spanning pages, and pages containing multiple sections.

**Recommendation:** Preserve source-node identity and explicit parent/child/continuation relationships for every generated item. This is necessary for traceability, correction, and deterministic reassembly.

### P9 — Page-chrome removal is document-specific

**Severity:** P1 / High
**Component:** `BookAssembler`

Hardcoded patterns include “Study Guide for Content Mastery,” “Chemistry: Matter and Change,” Glencoe/McGraw-Hill copyright text, and name/date/class fields.

These rules may remove legitimate content in other documents or fail to remove headers/footers from other publishers.

**Recommendation:** Move page-chrome detection to a configurable, evidence-based normalization component using repeated text, positional patterns, page frequency, and document-level evidence. Preserve the removal decision and evidence.

---

## 4. Book-assembly and domain-shape findings

### S1 — The book has no first-class sections

**Severity:** P0 / Critical domain-model limitation
**Component:** `models/book.py`

The current hierarchy is effectively:

`Book → Chapter → Lesson → Page → ContentItem`

There is no explicit `BookSection` or equivalent intermediate structural entity. Educational books can contain parts, chapters, sections, subsections, lessons, topics, appendices, and review sections.

The learning-unit hierarchy is richer (`COURSE → MODULE → LESSON → TOPIC`) than the book hierarchy. The book cannot faithfully represent the richer hierarchy without forcing intermediate structures into lessons.

**Recommendation:** Introduce an extensible structural node or explicit part/section/subsection entities. Do not force every intermediate educational structure into `BookLesson`.

### S2 — BookLesson conflates book structure with study-plan structure

**Severity:** P0 / Critical domain-boundary concern
**Components:** `BookAssembler`, `book_studyplan_integrity.py`

A book lesson represents a structural portion of source material. A study-plan lesson represents a learning activity or planned session. One section may span multiple sessions; one session may cover multiple sections.

The current integrity contract expects eligible `LESSON` and `TOPIC` learning units to correspond to book lessons and study-plan lessons. This can be useful for a particular learning experience, but should not be an invariant of the underlying book.

**Recommendation:** Separate book structure, learning structure, and study plan. Connect them through explicit mappings rather than shared structural identity.

### S3 — Physical pages are structural children of lessons

**Severity:** P0 / Critical domain-model limitation
**Component:** `models/book.py`

A physical PDF page may contain the end of one section and the beginning of another, a chapter heading, an exercise related to prior content, or a figure supporting multiple sections. Requiring each page to belong to one lesson forces an assignment that may not reflect source semantics.

**Recommendation:** Separate `SourcePage` from book structure. Use content blocks with source locations and references from semantic sections/lessons. One physical page must be able to contribute content to multiple semantic sections without duplicating source identity.

### S4 — Missing first-class content relationships and learning components

**Severity:** P1 / High
**Component:** `models/book.py`

The current content-item model is predominantly leaf-oriented. First-class representation is missing or not established for worked examples, learning objectives, key takeaways, prerequisite concepts, glossary entries, exercise groups, answer keys, further reading, review sections, and learning activities.

**Recommendation:** Define reusable typed content components and relationships. The same source should support faithful textbook, study guide, revision guide, lesson-based, and assessment-oriented projections.

### S5 — Structural validation is too weak

**Severity:** P0 / Critical correctness concern
**Components:** book Pydantic models, `BookPipeline`

Defaults permit incomplete structures: empty titles/content, page number zero, order zero, optional unit IDs, and empty collections. The pipeline checks for at least one chapter, but that is not sufficient.

Required invariants include:
- Resolved title or explicit unavailable status.
- Deterministic chapter/section/lesson ordering.
- Valid structural parent/child relationships.
- Valid source references.
- Meaningful content-item payloads.
- Explicit disposition for every source node.
- No unintended duplication or loss.

**Recommendation:** Add separate model-level, structural, source-coverage, and learning-mapping validation. Do not rely on model construction defaults as evidence of validity.

---

## 5. Persistence and lifecycle findings

### D1 — Reassembly replaces the entire book hierarchy

**Severity:** P1 / High
**Component:** `BookRepository.save_book()`

The repository replaces existing chapter hierarchy and descendants through cascade deletion. This is acceptable for an initial implementation but will break stable references if student annotations, bookmarks, instructor notes, user-created content, or external section references are later attached to transient assembly UUIDs.

**Recommendation:** Introduce book revisions and stable structural identities. Student-facing references must not depend on transient assembly-generated identifiers.

### D2 — Unknown content types are silently discarded during hydration

**Severity:** P0 / Critical correctness concern
**Component:** `BookRepository._row_to_item()`

Unknown `item_type` returns `None` after a warning. A consumer can receive an apparently valid book with missing content.

**Recommendation:** Raise an explicit hydration error or preserve an `UnknownContentItem`. Never silently omit content.

### D3 — Persistence performs excessive flushes

**Severity:** P2 / Medium
**Component:** `BookRepository.save_book()`

Repeated flushes while inserting chapters, lessons, and pages can cause unnecessary round trips for large books.

**Recommendation:** Batch inserts and flush at meaningful transaction boundaries while preserving referential integrity.

### D4 — Read paths risk query amplification

**Severity:** P2 / Medium
**Component:** `BookRepository`

Some retrieval methods load descendants through repeated queries, including chapter-by-document and page-by-lesson paths. Standardize batched hierarchy loading and explicit projections for outline, chapter, lesson, and full-book retrieval.

### D5 — Multi-worker job claiming lacks demonstrated database-level exclusivity

**Severity:** P1 / High
**Components:** `poller.py`, `BookProcessRepository`

A process-local `asyncio.Lock` does not coordinate multiple application instances. The reviewed selection/claim path did not establish an atomic database claim using row locking or conditional state transition.

**Recommendation:** Implement atomic claim, lease ownership, bounded retry, and stale-lease recovery using database concurrency control. Verify behavior with concurrent worker tests.

### D6 — Book existence, assembly success, structural validity, and learning readiness are conflated

**Severity:** P0 / Critical lifecycle concern
**Components:** `BookPipeline`, `book_studyplan_integrity.py`

The integrity validator can return `ready`, `blocked`, or `unavailable`, while the generated book is retained. Retaining a degraded artifact can be appropriate, but existence is not proof of readiness.

**Recommendation:** Represent lifecycle and quality independently. Candidate states:
- `ASSEMBLING`
- `ASSEMBLED`
- `STRUCTURALLY_VALID`
- `LEARNING_READY`
- `DEGRADED`
- `FAILED`
- `SUPERSEDED`

Do not treat the existence of an `lp_books` row as proof of readiness.

---

## 6. Additional architectural findings

### A1 — No first-class generated table of contents

**Severity:** P2 / Medium

The assembler skips `table_of_contents` source nodes, while `CanonicalBook` does not establish a dedicated generated TOC contract.

Generate TOC from the final hierarchy, with numbering, anchors, page/source references, and cross-references.

### A2 — Incomplete versioned provenance

**Severity:** P1 / High

The book does not establish a complete reproducibility contract. Record source document revision/hash, extraction version, normalization version, assembler version, assembly timestamp, structural mapping version, content transformation version, and validation results.

### A3 — Downstream agent processing is enqueued without an explicit readiness gate

**Severity:** P1 / High

The pipeline enqueues an agent-process entry after saving, even when integrity may be `blocked` or `unavailable`. Downstream eligibility must be explicit. Enqueue validation/remediation separately from learning agents, or gate learning-agent processing on required readiness.

### A4 — Source fidelity and educational transformation are not separated

**Severity:** P0 / Critical domain-boundary concern

Faithful reproduction of source material and educational enrichment/reorganization are different operations. The current `CanonicalBook` is positioned between them.

**Recommendation:** Distinguish:
- `SourceDocumentModel`: faithful source representation.
- `CanonicalBook`: semantically organized book.
- `LearningBook`: pedagogically enriched learning artifact.

This permits multiple learning products to derive from one preserved source.

---

## 7. Target book shape

The recommended conceptual structure is:

```text
Book
  identity, title, edition, revision, source, provenance
  Parts / Major Sections
    Chapters
      Sections / Subsections
        Topics / Learning Units (mapping, not forced identity)
          Content Blocks
            Explanations
            Definitions
            Worked Examples
            Figures
            Tables
            Equations
            Code
          Learning Activities
            Exercises
            Questions
            Practice
            Assessments
          Learning Components
            Objectives
            Key Takeaways
            Prerequisites
            References
            Glossary entries

Cross-cutting relationships:
  SourcePage and source location references
  SourceNode and content-block lineage
  Concept/prerequisite graph
  Study-plan mappings
  Asset references
  Navigation/TOC anchors
```

A chapter should have an educational purpose, not merely contain a sequence of pages. A well-formed chapter may include an introduction, learning objectives, sections, explanations, definitions, diagrams, worked examples, practice, review, summary, assessment, answer references, and further reading.

These are target capabilities, not claims that all are currently implemented.

## 8. Recommended target architecture

1. **Source content preparation:** canonical nodes, page/coordinate information, figures/tables/equations, source identity, extraction provenance.
2. **Structural analysis:** TOC analysis, heading candidates, numbering, boundaries, section/subsection relationships, confidence and ambiguity.
3. **Semantic assembly:** parts, chapters, sections, subsections, topics, content relationships.
4. **Learning-content mapping:** learning units, objectives, concepts, prerequisites, study-plan lessons, exercises/assessments.
5. **Book enrichment:** optional introductions, summaries, examples, explanations, practice, knowledge checks.
6. **Validation and publication:** structural correctness, content completeness, source traceability, learning mapping integrity, navigation, revision management.

Each responsibility should have independently testable input/output contracts.

## 9. Priority summary

| Finding group | Priority | Rationale |
|---|---|---|
| P1, P2, P4, P5, P6 | P0 | Can create incorrect hierarchy, mapping, or lose educational meaning |
| S1, S2, S3, S5 | P0 | Domain model cannot faithfully represent structure or validity |
| D2, D6, A4 | P0 | Silent loss, false readiness, and conflated domain responsibilities |
| P3, P7, P8, P9 | P1 | Ownership, assets, traceability, and source normalization |
| S4, D1, D5, A2, A3 | P1 | Learning semantics, revisions, concurrency, provenance, and readiness |
| D3, D4, A1 | P2 | Persistence performance and navigation |

P0 indicates a correctness/domain-model issue, not merely performance.

## 10. Acceptance criteria

### Structural correctness
- [ ] Correct chapter, section, subsection, and topic hierarchy.
- [ ] No artificial chapter creation without explicit fallback classification.
- [ ] Correct lesson boundaries.
- [ ] Deterministic ordering.
- [ ] No unintended duplicate/overlapping assignments.
- [ ] Every source node has a documented disposition.

### Content preservation
- [ ] Every supported canonical content type has a loss-aware mapping.
- [ ] Exercises remain exercises.
- [ ] Tables preserve cell relationships, spans, and supported styling.
- [ ] Figures retain stable asset references and captions.
- [ ] Equations preserve mathematical representation.
- [ ] Cross-page relationships are preserved.
- [ ] Unknown content types cannot silently disappear.

### Learning integrity
- [ ] Book structure is independent of study-plan structure.
- [ ] Learning units have explicit structural mappings.
- [ ] Ambiguous mappings are not silently accepted.
- [ ] Learning objectives remain associated with intended content.
- [ ] Concepts and prerequisites are navigable.

### Operational integrity
- [ ] Book revisions are reproducible.
- [ ] Assembly is idempotent.
- [ ] Multi-worker processing is safe.
- [ ] Readiness is distinct from existence.
- [ ] Failed validation is visible to consumers.
- [ ] Reassembly does not destroy student-facing references.

## 11. Review limitations and next investigation

This review covers the main production path and identified domain, assembler, repository, and integrity components. The following remain to be completed before implementation authorization:
- Exhaustive audit of all assembler tests and fixtures.
- Full inspection of downstream book renderers and API consumers.
- Runtime reproduction of mapping, missing-image, hydration, and concurrent-worker edge cases.
- Exact schema and migration impact analysis.
- Confirmation of all existing consumer assumptions about `CanonicalBook`, `BookLesson`, `BookPage`, and item identifiers.

The review findings are architectural findings and hypotheses grounded in the inspected code paths; runtime reproduction is still required for findings whose effects depend on actual data or concurrency.

## 12. Current-head Phase 0 verification — 2026-12-01

The initial findings were rechecked against branch `feat/book-redesign` at `4cba83718706c08e3b255ccb355f7f95c92ee512`. The current-head inventory is recorded in [`../validation/book-creation-phase0-current-head-inventory-20261201.md`](../validation/book-creation-phase0-current-head-inventory-20261201.md). This additive record preserves the original review and does not change its historical assessment.

The repository-local static audit classifies 19 findings as confirmed and five as partially confirmed: P1, P2, P8, D4, and D6. No finding was classified as not reproduced, already resolved, or superseded. The partial findings reflect real mitigations or limited evidence, not closure: reliable LearningUnit boundaries coexist with page fallback; heading behavior remains heuristic; page-level source IDs are not item lineage; query amplification is present only in some helpers with no production caller found; and readiness is persisted but inconsistently enforced.

The configured non-server test baseline completed with 1,818 passed, 6 skipped, 79 deselected, 14 warnings, and one failure. `tests/unit/test_render_pins.py::test_render_pins_match` reproducibly fails because `a2_p06` emits one `form_area` where the committed pin expects one `paragraph`. The same run attempted an unavailable RapidOCR model download; causal relation to the pin mismatch is not established. No source or test changes were made during Phase 0, and the pin was not changed.

The audit identifies two book-creation paths and confirms inconsistent readiness enforcement, hierarchy replacement with unstable generated IDs, and missing distributed BookProcess claiming. Live server/database tests and external student/client consumers were not qualified. The current prompt explicitly requires degraded order-only mappings not to satisfy readiness, superseding the earlier warning-only readiness treatment; this requirement is not yet implemented. The remaining owner decisions and risks are listed in the Phase 0 inventory. No schema, API, or student-reference change is authorized by this verification record.

### Owner scope update and server-test baseline — 2026-12-01

The owner confirmed one external consumer, authorized use of the PostgreSQL Docker instance for server tests, and stated that Book data does not require migration. The `tests/server/` population passed 12 tests in 6.25 seconds against a newly created, empty `book_redesign_test` database. The existing `learning_platform_testing` database, which contained 16 live tuples, was left untouched because the server fixture drops ORM tables. This is server-test baseline evidence only; it does not qualify multi-worker exclusivity or B1–B6.

The first TCP authentication attempt failed before test setup and emitted local test credential material in the driver traceback. The successful retry used a separate test role; no value is recorded here. An OPEN engineering recommendation tracks rotation of the exposed test-only credential before reuse. No existing database credential was changed.

The successful test connection is persisted in ignored `.env.book_redesign` (mode `0600`) for later runs; its values are intentionally not included in review or validation output. The project does not automatically load that nonstandard env filename, so the test process must opt into it.

The server suite also passed 12 tests in 6.05 seconds when rerun through the persisted env configuration. The Phase 1 domain contract is documented in `docs/chatgpt/designs/canonical-book-domain-and-assembly-architecture.md` §13; implementation and B1–B6 qualification remain outstanding.

## 13. Additional architectural guidance — learning resources, optional TOC, PART, and residuals — 2026-12-02

This addendum responds to the additional owner guidance without rewriting the historical review findings or authorizing production changes. The governing rule is: **the platform adapts structural interpretation to the learning material; learning material is not distorted to fit an assumed book structure.**

### 13.1 Repository evidence and concept boundaries

The current `CanonicalDocument` and `DocumentMetadata` are generic source models: they retain title/file metadata, canonical nodes, typed content, source locations, reading order, page geometry, and extraction provenance. No `LearningResource`, `learning_resource`, or `resource_type` model/classifier was found in the inspected source tree. `DocumentMetadata.file_type` is file-format metadata, not educational-role classification.

The current `LearningUnit` holds direct canonical-source references; `StudyPlan` separately describes planned activities. `Book`/`BookRevision` are Book-only projections, `BookRevision` requires a `BOOK` root, `BookLearningUnitMapping` targets Book structure/content, and `BookReadinessAssessment` is tied to an exact Book revision and StudyPlan context. The inspected `BookPipeline` and pagewise attach path create Book revisions for those Book workflows, but this does not establish that all platform documents are books. A generic resource identity, document-collection relation, resource classifier, and resource-level readiness assessment are not currently present.

| Concept | Meaning | Review disposition |
|---|---|---|
| Learning resource | Educational material being processed, potentially represented by one or more source documents. | Keep conceptual until an owner-approved identity/collection decision; do not add a speculative enum or model. |
| Document structure | Source elements and their physical/logical relationships. | Continue to use the canonical source document/tree and extraction evidence. |
| Book structure | Optional semantic hierarchy that may be projected when resource classification and structural evidence justify it. | Never require a Book revision for generic source processing. |
| Learning structure | What a learner studies and in what relation/order. | Keep LearningUnits and StudyPlans independent of Book structure. |
| Readiness | Suitability of an exact revision for a particular workflow. | Separate source processing/fidelity, Book structural validity, Book learning readiness, and downstream eligibility; current Book assessment does not certify non-Book resources. |

This distinction allows successful, source-faithful learning material without a Book, and a recognized Book whose structure or readiness remains degraded/blocked. The examples of textbooks, notes, handouts, workbooks, exercise sheets, tutorials, technical documentation, articles, research papers, and presentations are illustrative input variety, not a closed type system.

### 13.2 TOC is optional evidence

No TOC is required to process a learning resource or construct a supported Book structure. TOC absence does not itself indicate non-book material, conflict, or failure. With no TOC, source-anchored headings, consistent numbering, relative typography/layout, reading order, page continuity, and context may support candidates; insufficient evidence remains explicitly unresolved and content is preserved. Incomplete TOCs do not authorize invented entries or exclusions. Disagreement remains a recorded conflict unless independent evidence resolves it. Headings without numbering and inconsistent typography require combined evidence; keywords alone remain non-authoritative. Collections and flat resources need not receive a book hierarchy.

Current Phase 2 tests cover missing TOC, TOC disagreement, weak headings, and front/back matter. Incomplete TOC and independent multi-document resources are specified as future acceptance cases, not claimed as runtime-qualified.

### 13.3 PART semantics and P2-05 status

`PART` is a semantic type, not a numeric heading depth. Its valid detection/materialization must not require or fabricate a numeric heading level. The target minimum is a Book-rooted PART that can group source-supported chapters; chapters may exist directly under Book when no parts exist. Sibling order follows source/TOC evidence, not a fabricated level. Non-book resources do not receive PART nodes. Whether nested PARTs or direct PART-level content are legal remains an owner decision.

Front/back matter, nested-section, and exercise-preservation cases pass. The strict xfail `tests/unit/test_book_structure_phase2.py::test_exact_toc_part_heading_materializes_without_a_numeric_heading_level` remains because exact-TOC `Part I` planning still raises `AssertionError`. **P2-05 is BLOCKED, not fixed.** Production code may change only after explicit authorization for the semantic-level/parentage correction and its tests; the xfail must not be weakened or removed first.

### 13.4 Residual reconciliation and P2-12 status

After candidate resolution, a distinct reconciliation pass must account for the complete source-node universe and inspect structural ownership, content lineage, dispositions, and proposed LearningUnit mappings. It must report missing, duplicate, overlapping, orphaned, invalid, foreign, unexplained-exclusion, and unresolved assignments; preserve legitimate standalone/non-content material; and prevent unresolved mappings from becoming authoritative to satisfy cardinality. A source may be outside chapter/section/lesson hierarchy without being lost: a Book may preserve it as evidenced Book-root or unstructured content, while a non-Book resource remains in canonical source representation without a Book revision. Page groups are never owners. Multi-owner content requires explicit sharing evidence.

The current partial-residual test demonstrates preservation and non-authoritative mapping but not the missing pass. **P2-12 remains BLOCKED.** Production implementation requires explicit authorization for a separate post-candidate reconciliation/cardinality stage and its negative/positive tests.

### 13.5 Impacts, persistence, decisions, and qualification

- **Classification and assembly:** Existing Book-specific pipeline paths construct Book revisions but no general resource classification gate exists. Whether/where to make Book projection optional requires an owner decision; do not infer it from format, title, pages, headings, or TOC.
- **Mapping:** LearningUnits already reference canonical source nodes; a Book mapping is an additional relation, not a prerequisite for source-based learning structure.
- **Persistence:** `lp_books` and `lp_book_revision` persist Book aggregates, not generic resource identity. One-resource-to-many-documents identity/collection semantics require separate design and migration authorization; no schema work is part of this addendum.
- **Readiness:** The current Book assessment cannot express generic resource readiness without a Book revision. The need and key for a distinct general assessment are unresolved; do not conflate source fidelity with Book structural readiness.
- **Required tests:** no/incomplete/conflicting TOC; heading-only/no-number and inconsistent-formatting cases; flat and independent-material resources; no-parts Book; exact-TOC PART without a numeric level; approved PART ordering/parentage; standalone and residual conservation; assignment cardinality/overlap/orphans; non-authoritative ambiguous mappings; source-ready-without-Book and Book-present-but-not-ready outcomes.
- **Authorization:** This addendum authorizes documentation only. No production assembler, pipeline, domain/ORM, persistence, classifier, readiness, schema, or migration edits are authorized. P2-05 and P2-12 stay BLOCKED; later gates remain out of scope.

External vocabulary is advisory only: Schema.org describes `LearningResource` as educational orientation used alongside a primary work type, and DCMI describes LRMI as used with broader resource-description vocabularies. Neither is adopted as a local classifier or implementation requirement. References: [Schema.org LearningResource](https://schema.org/LearningResource); [DCMI About LRMI](https://www.dublincore.org/about/lrmi/). The detailed contract and open decisions are in the architecture addendum §14.

## 14. D1–D6 owner decision brief — PROPOSED, pending confirmation — 2026-12-02

This section records recommendations, not approved decisions. The owner's preferred directions in the current request are treated as preferences pending explicit confirmation. No production authorization is inferred. Detailed proposed contracts are in architecture §15.

| Decision | Current evidence | Proposed recommendation | Owner confirmation / consequences |
|---|---|---|---|
| **D1 — Resource identity and document membership** | `lp_documents`, ProcessingRuns/snapshots, LearningUnit identities, StudyPlans, Book rows, and Book manifests are document-scoped. `BookRow.document_id` is unique; `BookRevisionManifest` contains one source document. `DocumentEnvelope` is transient; BookShelf is a course document grouping, not a resource identity or ordered collection. | Conceptual M:N resource-revision membership pins exact source snapshots. One resource revision may contain multiple snapshots; one snapshot may be explicitly reused. Initial membership uses whole snapshots only; defer source ranges and collections. | Confirm M:N and shared-snapshot policy, whole-snapshot initial scope, explicit composition order (if any), and collection need. New identity/membership persistence and resource APIs require separate approval. |
| **D2 — Classification authority** | `file_type` and source types describe file/transport formats; no educational classifier/provenance exists. | Independently version trusted authoritative decisions and automated candidates; accept candidates only through authorized actor; preserve conflict and open vocabulary. | Confirm trusted sources, acceptance/override roles, vocabulary governance, conflict process, D3 trigger, and classification-version association. No inference from format/title/pages/TOC/headings. |
| **D3 — Optional Book projection** | `DocumentPersister._persist_outputs()` queues BookProcess for every complete document. BookProcessPoller invokes BookPipeline. The direct `structure.attach_book()` and pagewise `attach_completed_units()` paths also call BookAssembler. Run-artifact storage permits no Book. Agents require a current exact Book/StudyPlan/readiness tuple. | Source snapshot publication is independent. Optional published Book projection uses accepted Book classification only if configured by owner, or explicit request. Unknown/conflicting/non-Book do not auto-project; provisional diagnostics cannot authorize agents. | Confirm accepted-Book auto-trigger, explicit request, provisional behavior, and whether source publication survives Book failure. Routing/worker/API changes are not authorized. |
| **D4 — Minimal resource-neutral StudyPlan attachments** | Current StudyPlan Lessons are ordered and reference a LearningUnit; StudyPlan is document-keyed. No material attachment API exists. Exact immutable CanonicalSourceSnapshots and BookRevisions are available. Canonical document nodes include typed Notes, Paragraphs, Exercises, and Figures, but no teacher-authoring subsystem exists. | Keep current StudyPlan/LearningUnit/API anchor. Add a small immutable attachment relation targeting whole exact Book revisions or source snapshots, or stable Book keys/source-node UUIDs where available. Reuse canonical document snapshots for teacher notes. Do not add a resource framework, new plan owner, external/media framework, or generalized readiness. | Confirm supported target/selector set, note authoring path, multiple attachments/reuse, versioning, order/role, status presentation, and same-owner access. |
| **D5 — PART semantics** | `_TYPE_DEPTH[PART] == 0`, but accepted candidates require numeric `reliable_level`; `BookRevision.validate_revision_contract()` has no parent/child matrix. | Non-nested PART under BOOK with CHAPTER children; direct BOOK chapters valid; mixed structures only with evidence; direct content only via explicit typed source-backed references; childless PART stays unresolved/degraded. | Confirm non-nesting, direct content, minimum child cardinality, and mixed siblings. The existing strict xfail has no Chapter/content child; after authorization, preserve the no-level oracle with a supported Chapter and add an empty-PART unresolved case. |
| **D6 — Separate P2 authorizations** | P2-05 and P2-12 have distinct root causes/tests and are BLOCKED. | Authorize each independently: semantic PART parent planning/domain validation versus a distinct post-candidate reconciliation/cardinality pass. Neither depends on D1–D4. | Explicit approval must identify exact source/test scope for each. No broad rewrite, schema change, or code/test edit is authorized now. |

### D4.1 — Minimal StudyMaterialAttachment design proposal

`StudyPlanRepository.replace_for_document()` appends/reuses immutable plan versions keyed by `document_id`; `_semantic_fingerprint()` currently covers plan/lesson/milestone/checkpoint meaning but no material. `LessonRow.unit_id` references an existing LearningUnit identity, and `Lesson.order` provides sequence. Keep the document key as a compatibility/provenance anchor for the initial attachment slice; it is not the identity of every attachment target.

The recommended attachment targets only existing revision identities: (a) entire exact `BookRevision`; (b) a selected Book structure/content item by exact `BookRevision` plus `stable_key`; (c) entire exact `CanonicalSourceSnapshot`; or (d) one canonical source node present in that exact snapshot. This covers complete Books, Book chapters/sections/excerpts, PDFs/documents, worksheets, figures/diagrams, and source-backed teacher notes without a universal selection language. Do not support time ranges, arbitrary page ranges, external resources, or broad media/resource frameworks in the initial scope.

Use the existing typed canonical `Note`/`Paragraph` content and immutable source-snapshot mechanism for teacher notes. No teacher-authored content endpoint was found; do not create a new teacher material model unless a later implementation review proves existing owned-document/snapshot creation cannot preserve identity, revision, owner, and provenance. Attachments are ordered within a plan occurrence; add a role only if the learner presentation needs it. Target/selector edits and source reprocessing never mutate prior attachments. Include attachment meaning in the plan semantic fingerprint and create a new StudyPlanVersion for changes.

Preserve `StudyPlanRow.document_id`, current run-artifact selection, and `/documents/{doc_id}/study-plan` initially. Present only plan title/description, ordered units, and attachments; derive published/current status from the run pointer rather than adding an independent mutable status. Validate exact target/selector and target ownership for every attachment. Initial access is same-owner only; no cross-owner sharing, resource collection access, generalized readiness, or workflow-assessment infrastructure is proposed. `DocumentRepository.delete_document_cascade()` deletes StudyPlan history, but source inspection found no current caller; do not use it for reprocessing while attachments are historical. See architecture §15 D4 and §16 for data, security, migration, and test consequences.

### P2-05 remediation finding

`BookAssembler._analyze_heading()` can accept an exact source-node TOC anchor when the heading level is absent. `_plan_heading_candidates()` then asserts that every accepted candidate has a numeric `reliable_level` before assigning its parent. The defect is therefore a mismatch between semantic type (`PART`) and numeric layout depth, compounded by no domain parent/child validation. Proposed narrow correction: keep heading level optional evidence, resolve PART parentage from explicit PART semantics, and validate the approved non-nested BOOK→PART→CHAPTER matrix in the domain contract. Exact files/symbols and positive/negative tests are in architecture §15 and remediation-plan §P2-05 proposal. **No code change; strict xfail retained.**

### P2-12 remediation finding

`BookAssembler.assemble()` calls `_preflight_source_inventory()` before tree construction, but the preflight combines disposition and active-owner assignment in one reading-order loop. `_ordered_nodes()`/`_collect()` deduplicate by UUID before preflight. `_validate_source_disposition_inventory()` checks inventory IDs and exclusions, while `BookRevision.validate_revision_contract()` checks one disposition per manifest node and valid references; neither provides a distinct post-candidate check that every content block/owner/disposition has complete, non-duplicated source representation. Readiness reports unresolved and unrepresented included nodes but is not that reconciliation pass. Proposed correction: inspect source occurrences before deduplication, then run an independent post-candidate reconciliation against canonical inventory, materialized structures, content lineage, dispositions, and mappings; record conservation and unresolved findings in the existing validation-report path unless an approved requirement proves new persistence is necessary. **No code change; P2-12 remains BLOCKED.**

### Baseline and authorization

At HEAD `d17594b1ba7f75a0b5284bb750332704ee1821dd`, the focused Phase 2 command passed **70 tests with 1 strict xfail and 1 warning**. The xfail is the P2-05 defect; this focused result does not qualify P2-12 or overall B1–B6. The current task verified no full default suite. The owner authorization in the earlier Book redesign addendum remains subject to this task's narrower prohibition: no production changes now. The two P2 fixes can be authorized independently; D1–D4 do not block those scoped Book-specific fixes.

## 15. D1–D6 current-head adversarial review — 2026-12-02

**Status:** Documentation/decision preparation only. HEAD remains `d17594b1ba7f75a0b5284bb750332704ee1821dd`, matching `origin/feat/book-redesign`. At task start, seven documentation files already had uncommitted changes from the preceding decision brief; those were treated as existing work and updated in place. No production code, tests, ORM/schema, migration, API behavior, or database was changed. No decision is owner-approved.

### 15.1 Verified implementation path findings

| Area | Verified source path | Adversarial consequence |
|---|---|---|
| Document/run/snapshot identity | `core/source_identity.py:document_id_for_path()` hashes the source path/URL into a stable document ID; `infrastructure/persistence/models/processing_run.py:DocumentProcessingRunRow` and `CanonicalSourceSnapshotRow` are per-document/per-run; `repositories/document.py:stage_source_snapshot()` is append-only for each run. | A document path is not a resource identity. Membership must reference exact snapshots; a re-run must never redirect old references. |
| Multi-document parsing and grouping | `models/document.py:DocumentEnvelope` is explicitly transient; `DocumentPersister._persist_outputs()` persists outputs separately. `BookRepository.propagate_shelf_links()` copies shelf membership to secondary docs. `BookShelfDocumentRow` has only shelf/document IDs; `CourseRow.owner_id` is nullable. | Neither envelope nor shelf means one multi-document educational work, defines order/continuity, or establishes a reliable ACL. D1 collection/resource membership must be explicit. |
| Current classification | `DocumentMetadata.file_type`; `CanonicalDocumentRow.source_type`; `core/source_identity.py:detect_source_type()` returns transport/source categories. | No educational classification or provenance exists. D2 must not repurpose these fields or infer Book from parser/layout evidence. |
| Automatic Book routing | `DocumentPersister._persist_outputs()` queues `BookProcess` for every complete document. `BookProcessPoller` calls `BookPipeline.run()`. Separately, `pipeline/document/runner.py` calls `structure.attach_book()` and `pipeline/pagewise/attach.py:attach_completed_units()` directly invokes `BookAssembler`. | D3 must cover both queue-driven and direct/pagewise paths; changing only `DocumentPersister` would leave automatic Book assembly elsewhere. |
| Downstream Book agents | `book_studyplan_integrity.validate_and_record_book_study_plan()` enqueues only for READY/current matching assessment; `AgentProcessRepository.create_entry()` validates run/revision/plan/assessment IDs; `documents_write._enqueue_agents_only()` rejects absent/mismatched Book readiness; `AgentProcessPoller` executes the agent job. | A Book projection cannot by itself authorize agents. Keep exact current revision/readiness checks even for explicit/provisional projection. |
| StudyPlan and LearningUnit | `models/sequence.py:StudyPlan/Lesson`; persistence `StudyPlanRow.document_id`, `LessonRow.unit_id/order`; `repositories/sequence.py:_semantic_fingerprint()` omits materials and `replace_for_document()` appends/reuses versions per document; `documents_read.view_study_plan()` authorizes `doc_id` and emits no attachments/status. | D4 needs a versioned attachment per plan occurrence, attachment-aware fingerprint, and response changes while preserving existing document-key lookup. Cross-resource access must validate every material target. |
| Teacher-authored material | Canonical document content supports typed `Note`, `Paragraph`, `Exercise`, and `Figure`; snapshots preserve typed nodes and digest; `CanonicalDocument` metadata `author` is source metadata, not necessarily the authenticated teacher. No teacher-authored resource API was found. | Reuse canonical typed documents/snapshots where possible, but preserve authenticated owner/actor in existing owner/run provenance. Do not equate imported author metadata with teacher identity or create a large authoring subsystem. |
| Plan history deletion | `DocumentRepository.delete_document_cascade()` deletes StudyPlan, Lesson, Milestone, and Checkpoint rows. Scoped `rg` found this method definition but no production caller. | It is a history risk, not evidence that normal reprocessing currently invokes it. D4 must keep it out of reprocessing and define deletion/purge separately before attachments are introduced. |
| PART hierarchy | `BookAssembler._plan_heading_candidates()` asserts non-null numeric `reliable_level` for accepted candidates; `_analyze_heading()` already recognizes an exact source-node TOC anchor; `BookRevision.validate_revision_contract()` validates references/inventory but not parent/child types. | D5/P2-05 needs semantic parent resolution and application-level type validation; no invented numeric level. |
| Residual reconciliation | `assemble()` calls `_ordered_nodes()` before preflight; `_ordered_nodes()`/`_collect()` deduplicate by UUID; `_preflight_source_inventory()` assigns dispositions/active owners in a single pass. | P2-12 requires source-occurrence validation before deduplication plus a distinct post-candidate reconciliation, not merely another preflight check or readiness calculation. |

### 15.2 Cross-decision contradiction resolutions

1. **D1 and D4 identity:** D4's first implementation may target existing immutable snapshots and Book revisions directly. It does not conflate an attachment with resource membership and does not wait for a new D1 ResourceRevision table.
2. **D2 and D3 routing:** an automated candidate cannot trigger Book work. The accepted-Book auto-trigger is a separate owner choice; explicit requests remain authorized, visible operations.
3. **D3 and D4 usability:** a canonical source snapshot can be attached without Book projection. Book structure selectors require an exact Book revision; projection status is not a StudyPlan requirement.
4. **D4 scope:** do not carry forward the earlier broad proposal for external resources, media time ranges, arbitrary selection unions, new plan owner/context, role systems, generalized readiness, or workflow-assessment infrastructure. The scoped minimum is current StudyPlan/LearningUnit plus exact snapshot/Book-revision attachment.
5. **D5/P2-05 test cardinality:** the current strict-xfail fixture has an exact-TOC PART but no Chapter/content child. The recommended valid content-bearing PART requires a source-supported child or approved direct content. After explicit P2-05 authorization, preserve the no-numeric-level oracle with a supported Chapter and add a separate childless/unresolved case; do not silently weaken/remove the strict xfail now.
6. **D6 boundary:** P2-05 and P2-12 remain actionable as separate single-document Book fixes. No D1–D4 architecture is a prerequisite.

### 15.3 Current authorization and outstanding owner decisions

D1–D5 remain **PROPOSED**. Owner confirmation is required for the exact questions in architecture §15 and register §16.7. P2-05 and P2-12 remain **BLOCKED** pending separate production authorization. The current task authorizes this decision package and validation only; it does not authorize implementation of any decision, tests, route behavior, ORM/schema, migration, or database operation.

The focused Phase 2 suite must be rerun on the current working tree before final package closure. Expected scope is the existing structural population only; it does not qualify the proposed D1–D5 behavior, P2-12 reconciliation, the full default suite, or overall B1–B6.

## 10. Owner disposition and final decision record — 2026-12-02

The owner reviewed Luna's proposals. These dispositions supersede outstanding confirmation questions; original findings and review limitations remain.

| Decision | Owner disposition | Review interpretation |
|---|---|---|
| D1 | APPROVED. Distinct resource/revision, source document, run, snapshot, optional Book identities; explicit many-to-many membership pins exact whole snapshots initially; reuse allowed; order only for ordered composition; defer ranges/collections. | Architecture target; current persistence does not implement it. |
| D2 | APPROVED. Owner assertion authoritative; upstream only under explicit trust policy; automated candidates until accepted; preserve provenance/conflicts/history. | No classification from file/TOC inference; implementation outstanding. |
| D3 | APPROVED. Optional projection only after accepted authoritative BOOK classification or authorized request; unknown/conflicting/non-Book/candidate-only do not auto-project; source snapshot survives Book failure; all paths share policy. | Book existence is not readiness; Book-specific readiness gates agents. |
| D4 | APPROVED. Minimal resource-neutral StudyPlan with multiple attachments/reuse, exact immutable snapshot/BookRevision pins, whole target first, stable existing selection only, teacher notes through canonical document path, document_id anchor, same-owner access. | No LMS, authoring/media/external-resource framework, generalized selectors/readiness, or ResourceReady. Implementation not authorized. |
| D5 | APPROVED. Non-nested PART under BOOK with one or more CHAPTER children; direct BOOK chapters valid; mixed siblings only with evidence; no numeric depth; childless unresolved/degraded; no direct PART content initially. | Production correction authorized only through P2-05. |
| D6 | BOTH AUTHORIZED INDEPENDENTLY. P2-05 and P2-12 within architecture/remediation scopes. | Separate implementation and evidence required. |

D1–D5 approval is architecture, not implementation/migration/deployment/test evidence. Only P2-05 and P2-12 are authorized production work items. D4 remains minimal; BookReadinessAssessment remains Book-specific; no ResourceReady. P2-05 retains strict no-numeric-level xfail oracle and separately tests childless PART. P2-12 inspects occurrences before UUID deduplication and reconciles dispositions/lineage/ownership/mappings. No new persistence schema without renewed approval. Neither P2 item closes the other.

Code inspection confirmed _ordered_nodes() collects through _collect() into a UUID-keyed dictionary and _collect() returns when an ID already exists; disposition preflight therefore sees deduplicated inventory, motivating P2-12. BookStructureNode validates child order and prevents nested BOOK roots, but inspected BookRevision.validate_revision_contract() does not enforce the approved PART parent/child matrix. StudyPlan persistence/API remains document-keyed and its semantic fingerprint has no attachment input. These are code-inspection findings, not runtime reproduction. No tests were run for this review. Prior Phase 2 evidence remains historical and does not qualify P2-05/P2-12 or D1–D5 implementation. Preserve outstanding consumer audit, runtime reproduction, broader regression, and rollout evidence; overall Book redesign remains unqualified.

## 16. Phase 6 adversarial validation addendum — 2026-12-02

This addendum preserves the original review disposition and findings. The owner separately authorized Phase 6, including the 15-fixture corpus, required test layers, worker-safety validation, and independent B1–B6 reporting. Evidence is recorded in `docs/chatgpt/validation/book-creation-validation-plan.md` §9.19 and the live inventory in `docs/chatgpt/implementation/book-creation-remediation-plan.md`.

The golden fixtures now exercise all 15 requested archetypes with fixed source identities/digests, source-node inventory, dispositions, semantic hierarchy/order, content/assets, mappings, readiness, repeated-assembly determinism, and normalized persistence/hydration. The one-node fixture supports readiness only when explicit structural evidence exists; this is evidence against using node count alone as a readiness rule, not blanket closure of P3. The appendices/back-matter fixture pins same-level TOC entries and explicitly preserves the expected sibling hierarchy. Synthetic fixtures do not establish educational usability.

The existing conditional atomic claim and exact-tuple idempotency behavior are covered by two-independent-SQLite-session claim contention and duplicate-delivery tests. The READY validation-only path now proves assessment publication without agent enqueue. In-repository readiness enqueue, explicit agents-only API, repository, poller, and pipeline consumers were audited and tested. No external consumer audit is claimed.

Independent gate dispositions are B1 PASS, B2 PASS, B3 PASS, B4 PASS, B5 BLOCKED, and B6 BLOCKED. B5 remains blocked because persisted lease ownership/expiry and at-most-one-active-job-per-revision require separately approved P6 schema changes. B6 requires owner-designated human educational review. A broader fixture/resource-scale performance sweep remains outstanding. The scoped Book/worker regression population reports 412 passed, 1 skipped, 1 deselected; the deselected existing boundary test supplies non-empty configuration that the current persisted-replay contract rejects before its determinism assertions. No implementation behavior was modified for that failure. No README appendix instructions were present, so README remains unchanged. After separate explicit owner approval, LP001–LP015 were applied only to the dedicated Docker `book_redesign_agent_test` database, and a guarded PostgreSQL ProcessingRun publication-CAS test passed. The test did not reset or clean the database; its synthetic rows remain. No production/shared database, P6 lease/index schema change, commit, push, or overall qualification claim was part of this addendum.
