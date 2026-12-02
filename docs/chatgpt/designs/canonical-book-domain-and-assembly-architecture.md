# Canonical Book Domain and Assembly Architecture

**Status:** Proposed design direction — not implementation authorization
**Date:** 2026-12-02
**Related review:** `docs/chatgpt/reviews/book-creation-adversarial-review-20261202.md`

## 1. Design objective

Define a book domain that can represent source-derived educational material without conflating:
- Physical source-document layout.
- Semantic book organization.
- Learning-unit organization.
- Study-plan progression.
- Optional pedagogical enrichment.

The design must preserve source traceability, allow deterministic reassembly, support multiple learning-product projections, and make ambiguity and degraded outcomes explicit.

## 2. Architectural invariants

1. **Source identity is immutable.** A source page/node/asset keeps its source identity across book revisions.
2. **Page is not section.** A physical source page is not required to belong to exactly one semantic book section.
3. **Semantic structure is explicit.** Parts, chapters, sections, subsections, and topics are represented without overloading `BookLesson`.
4. **Learning mappings are relationships.** A book section does not acquire identity from a learning unit or study-plan lesson.
5. **Ambiguity is preserved.** Unresolved structural or unit mapping ambiguity cannot be converted into authoritative mapping by positional coincidence.
6. **Every source node has a disposition.** Included, intentionally excluded, duplicate/alias, non-content, unsupported, or unresolved must be explicit.
7. **Content semantics survive conversion.** Exercise, question, definition, note, callout, reference, table, equation, figure, and code remain typed or are explicitly marked as a lossy projection.
8. **Assets are referenced, not copied by default.** Book content references stable asset identity; binary payloads remain in asset storage.
9. **Readiness is explicit.** Existence, assembly completion, structural validity, learning readiness, degraded state, and failure are distinct.
10. **Revisions are reproducible.** Each revision records source/configuration/algorithm versions and validation evidence.
11. **Reassembly is deterministic and idempotent.** Equivalent source and configuration produce equivalent semantic structure and stable identity where the identity contract permits.
12. **Publication is gated.** Downstream learning-agent work consumes an explicitly eligible revision, not merely a persisted book row.

## 3. Conceptual domain model

```text
SourceDocument
  ├── SourcePage (physical page; geometry; page index)
  ├── SourceNode (canonical extracted node; stable source ref)
  ├── SourceAsset (image/resource; stable asset identity)
  └── ExtractionProvenance

Book
  ├── BookRevision
  │    ├── provenance/configuration/version pins
  │    ├── validation report
  │    ├── readiness state
  │    └── BookStructuralNode (typed, ordered hierarchy)
  │          ├── PART
  │          ├── CHAPTER
  │          ├── SECTION
  │          ├── SUBSECTION
  │          ├── TOPIC
  │          ├── APPENDIX
  │          └── REVIEW_SECTION
  │
  ├── ContentBlock (typed content, source lineage)
  ├── ContentReference (structural node ↔ content block)
  ├── SourceLocation (source page, node, bbox, reading order)
  ├── AssetReference
  ├── LearningUnitMapping
  ├── ConceptRelationship
  └── NavigationEntry / generated TOC

LearningBook (optional derived projection)
  ├── learning objectives
  ├── explanations and worked examples
  ├── activities and assessments
  ├── summaries and key takeaways
  └── links back to source/book revision
```

This is a conceptual target, not a prescribed physical schema. Whether to use a typed structural-node table or explicit tables for each hierarchy type should be decided after reviewing current database conventions and consumer requirements.

## 4. Separate the three core structures

### 4.1 Source-document model

Represents what was extracted:
- Original physical page and page geometry.
- Canonical node identity and source order.
- Bounding boxes and coordinate systems.
- Parent/child/continuation relationships.
- Figures, tables, equations, links, annotations, and other assets.
- Extraction and transformation provenance.

It should not encode generated chapter/lesson assumptions.

### 4.2 Canonical book model

Represents semantic organization of the source:
- Parts, chapters, sections, subsections, topics, appendices.
- Explicit content references and ordering.
- Generated TOC/navigation.
- Source-node and source-page traceability.
- Structural analysis evidence and unresolved ambiguity.

It should not require one-to-one identity with a learning unit or study-plan lesson.

### 4.3 Learning structure and study plan

Learning units represent educational organization; study-plan lessons represent planned learning activities/sessions. Both map to book structures/content through explicit, potentially many-to-many relationships.

A learning session can cover multiple sections; one section can be divided across multiple sessions. A topic can have multiple content blocks and assessments.

## 5. Structural analysis contract

Structural analysis should produce candidates rather than mutate the book directly.

A candidate boundary should carry:
- Candidate identifier.
- Proposed structural level.
- Source node/page anchor.
- Heading text and numbering evidence.
- Typography/layout evidence where available.
- TOC evidence where available.
- Neighboring hierarchy context.
- Confidence or evidence grade.
- Conflict/ambiguity list.
- Decision status: accepted, rejected, unresolved, inferred.

Do not classify by keyword alone. A page may contain multiple heading candidates. “Introduction,” “Part II,” numbered headings, and publisher-specific headings must be classified in context.

## 6. Source ownership and coverage contract

Before final assembly, create a source disposition inventory.

For every canonical source node:
- Assign exactly one primary disposition.
- Permit multiple references only when explicitly modeled as aliases/shared content.
- Record source page and reading order.
- Record owning structural node(s) where known.
- Record exclusion reason if intentionally omitted.
- Record unresolved status when ownership is ambiguous.

Suggested dispositions:
- `INCLUDED`
- `INTENTIONALLY_EXCLUDED`
- `NON_CONTENT`
- `DUPLICATE_OR_ALIAS`
- `UNSUPPORTED_PRESERVED`
- `UNRESOLVED`

The partition validator must detect missing, duplicate, overlapping, orphaned, and invalid references. A single-node learning unit is not invalid merely because it has one source node.

## 7. Learning-unit mapping contract

Mapping should be an explicit relationship with:
- Book structural node/content reference.
- LearningUnit ID.
- Mapping method.
- Evidence references.
- Confidence/evidence grade.
- Mapping status.
- Candidate alternatives.
- Validator findings.

Suggested statuses:
- `EXACT`
- `SUPPORTED`
- `INFERRED`
- `AMBIGUOUS`
- `UNMATCHED`
- `INVALID`

Order-only fallback must never be represented as exact or authoritative. If temporarily used for display, retain degraded status and prevent it from satisfying learning readiness.

## 8. Content model and asset contract

Preserve semantic content types. At minimum, review and define explicit book-domain representations for:
- Paragraph and heading.
- Definition, note, callout, reference.
- Exercise and question (distinct types).
- Worked example.
- Figure/image reference.
- Table with row/cell relationships and supported spans/styles.
- Equation with LaTeX/MathML provenance.
- Code block.
- List with explicit nesting/continuation.
- Form/interactive region.

Every content block should carry source lineage and optional transformation lineage.

Binary image content should be stored in asset storage and referenced through a stable asset ID/storage key. Missing assets must be represented as missing/degraded and validated before publication.

## 9. Lifecycle, revision, and provenance

Suggested lifecycle dimensions (can be separate fields rather than one overloaded state):

**Assembly state**
- `PENDING`, `ASSEMBLING`, `ASSEMBLED`, `FAILED`

**Structural validation**
- `NOT_VALIDATED`, `VALID`, `INVALID`, `DEGRADED`

**Learning readiness**
- `NOT_EVALUATED`, `READY`, `BLOCKED`, `UNAVAILABLE`

**Publication**
- `DRAFT`, `PUBLISHED`, `SUPERSEDED`

A revision manifest should include:
- Source document ID and immutable source digest/revision.
- Canonical extraction/archive identity.
- Parser/extractor version.
- Normalization version.
- Structural analyzer version.
- Assembler version.
- Mapping version.
- Content transformation/enrichment version.
- Configuration digest.
- Validation report identity and results.
- Creation timestamp as operational metadata.

Stable structural IDs should be derived from a documented identity policy, not random assembly UUIDs alone. Revision-specific content may still have revision IDs; student-facing anchors require stable logical identity or an explicit remapping strategy.

## 10. Assembly stages and contracts

1. **Load and verify source:** load canonical document, source nodes, assets, learning units; verify source revision/digest.
2. **Inventory:** build node/page/asset inventory and validate source references.
3. **Analyze structure:** generate TOC/heading/numbering/layout candidates with evidence.
4. **Resolve hierarchy:** accept supported candidates; preserve unresolved ambiguity; construct typed structural tree.
5. **Build content blocks:** preserve semantic types and source lineage.
6. **Establish source disposition:** prove complete source-node accounting.
7. **Map learning units:** explicit mapping with evidence; no silent order-based promotion.
8. **Generate navigation:** build TOC, anchors, numbering, page/source references from final hierarchy.
9. **Validate:** structural, content, source-coverage, asset, mapping, and provenance checks.
10. **Persist immutable revision:** write revision and report atomically or with explicit publication transaction.
11. **Publish/enqueue:** enqueue downstream learning processing only when the revision meets the relevant readiness contract.

Each stage should have a versioned input/output model and deterministic tests.

## 11. Migration and compatibility considerations

No migration or implementation is authorized by this design artifact.

Before selecting a physical schema:
- Inventory all API and renderer consumers of current book entities.
- Identify references to current chapter/lesson/page/item UUIDs.
- Determine whether existing books must remain readable.
- Define revision identity and student annotation remapping.
- Identify database constraints, cascade semantics, and indexing.
- Decide whether a typed structural-node table or explicit hierarchy tables best fit current patterns.
- Define a versioned serialization contract and unknown-item behavior.

Do not silently introduce legacy compatibility branches. Any versioned behavior must be explicit and governed by the project’s existing metadata/versioning conventions.

## 12. Design acceptance criteria

- [ ] Source pages are not forced into one semantic lesson.
- [ ] Structural hierarchy supports parts, chapters, sections, subsections, topics, appendices.
- [ ] Book structure is independent of study-plan structure.
- [ ] Every source node has explicit disposition.
- [ ] Structural candidates retain evidence and ambiguity.
- [ ] Multiple headings per page are supported.
- [ ] One-node valid units are supported.
- [ ] Ambiguous mappings remain unresolved.
- [ ] All supported content semantics survive conversion.
- [ ] Assets are stable references with explicit missing-asset behavior.
- [ ] Revision provenance is reproducible.
- [ ] Readiness is explicit and gates publication/downstream processing.
- [ ] Unknown content types cannot silently disappear.
- [ ] Reassembly and stable identity policy are documented.
