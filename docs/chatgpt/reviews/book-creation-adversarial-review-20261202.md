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
