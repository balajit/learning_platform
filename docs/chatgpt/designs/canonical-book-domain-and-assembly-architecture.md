# Canonical Book Domain and Assembly Architecture

**Status:** Phase 1 implementation contract selected for the owner-authorized redesign; production deployment/migration execution remains unauthorized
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
LearningResource (conceptual educational identity; no current persisted entity/type)
  ├── SourceDocument(s) (collection/identity relationship is unresolved)
  │    ├── SourcePage (physical page; geometry; page index)
  │    ├── SourceNode (canonical extracted node; stable source ref)
  │    ├── SourceAsset (image/resource; stable asset identity)
  │    └── ExtractionProvenance
  ├── Optional Book projection (only when justified)
  │    └── BookRevision
  │         ├── provenance/configuration/version pins and validation report
  │         └── BookStructuralNode (typed, ordered semantic hierarchy)
  │              ├── PART / CHAPTER / SECTION / SUBSECTION / TOPIC
  │              ├── APPENDIX / REVIEW_SECTION / FRONT_MATTER / BACK_MATTER
  │              └── UNSTRUCTURED_CONTENT when needed
  ├── LearningUnit(s) (source-grounded learning organization)
  ├── Optional StudyPlanVersion (planned learning sequence)
  └── Workflow-specific readiness assessment
```

This is a conceptual distinction, not a prescribed physical schema or implemented resource-to-document relationship. The generic resource identity/type and the number of source documents it may group remain unresolved. Book content blocks, source locations, asset references, LearningUnit mappings, and generated TOC/navigation remain scoped to an optional Book revision. `BookReadinessAssessment` is the current Book-specific assessment; no general resource readiness model is implied by this diagram. Whether to use a typed structural-node table or explicit tables for each hierarchy type should be decided after reviewing current database conventions and consumer requirements.

## 4. Distinct resource identity and lifecycle concerns

### 4.1 Learning-resource identity (conceptual)

Answers “what educational material is being processed?” independently of its source file format or book-like structure. This concept is not currently a persisted domain entity or classifier. It may eventually identify one or more source documents, but collection cardinality and identity are unresolved. Do not equate every `CanonicalDocument` with a Book or add a speculative resource-kind enumeration.

### 4.2 Source-document model

Represents what was extracted:
- Original physical page and page geometry.
- Canonical node identity and source order.
- Bounding boxes and coordinate systems.
- Parent/child/continuation relationships.
- Figures, tables, equations, links, annotations, and other assets.
- Extraction and transformation provenance.

It should not encode generated chapter/lesson assumptions or educational classifications that were not present in the source.

### 4.3 Optional canonical Book projection

Represents justified semantic organization of a resource as a Book:
- Parts, chapters, sections, subsections, topics, appendices, or no hierarchy where evidence is insufficient.
- Explicit content references and ordering.
- Generated TOC/navigation only from the resolved hierarchy.
- Source-node and source-page traceability.
- Structural analysis evidence and unresolved ambiguity.

It is optional and must not require one-to-one identity with a source document, LearningUnit, or StudyPlan lesson. A generic resource remains usable without this projection.

### 4.4 Learning structure and study plan

Learning units represent educational organization; study-plan lessons represent planned learning activities/sessions. Both remain separate from Book identity and map to source content or optional Book structures through explicit relationships.

A learning session can cover multiple sections; one section can be divided across multiple sessions. A topic can have multiple content blocks and assessments. LearningUnit source references do not require a Book mapping.

### 4.5 Readiness is workflow-specific

Keep source processing/fidelity, Book structural validity, Book learning readiness, and downstream workflow eligibility independent. The current `BookReadinessAssessment` applies to an exact Book revision and StudyPlan context; it cannot certify a resource without a Book revision. A source-faithful resource may be suitable for a non-Book workflow, and a recognized Book may remain structurally degraded or blocked. Whether a generic resource-readiness assessment is needed is an unresolved design decision, not an implied extension of Book readiness.

## 5. Structural analysis contract

Structural analysis should produce candidates rather than mutate the book directly.

Run candidate discovery and resolution as a distinct, deterministic phase before building the final structural tree. Candidate discovery reads the canonical source tree and available extraction evidence; candidate resolution compares evidence, conflicts, and neighboring accepted context; only the resolved candidate set is consumed by hierarchy materialization. A rejected or unresolved candidate never mutates the authoritative hierarchy. The candidate's canonical source-node anchors are the source identity; page numbers and locations are resolved from those immutable source nodes.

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

Candidate decisions use the following evidence contract:

- `ACCEPTED`: an exact source-node TOC/outline anchor with no material conflict; explicit hierarchical numbering that agrees with a reliable heading level and has no contradictory TOC/layout evidence; or a reliable heading level supported by distinctive relative typography/layout and consistent neighboring hierarchy, with no material conflict. Relative style is compared to available same-page/document text evidence, not an absolute font-size threshold.
- `INFERRED`: a single plausible signal or incomplete corroboration supports a display-only candidate; it may not make an otherwise ambiguous mapping authoritative or satisfy learning readiness.
- `UNRESOLVED`: material signals disagree, competing candidates claim the same boundary, or the available evidence cannot establish the candidate's owner/level.
- `REJECTED`: explicit canonical role/source evidence establishes that a candidate-shaped record is non-structural (for example, typed page-header/page-footer content). The source still receives a disposition and is not silently discarded.

Keyword matching can suggest a type but cannot by itself produce an `ACCEPTED` candidate. Record the source of each applicable signal and all conflicts. A page may contain multiple heading candidates. “Introduction,” “Part II,” numbered headings, and publisher-specific headings must be classified in context; repeated/margin text without explicit or corroborating evidence remains inferred or unresolved, never rejected by publisher-specific literals.

Page boundaries alone are not semantic evidence. When semantic boundaries are unavailable, the page-based presentation fallback is restricted to inferred/degraded `UNSTRUCTURED_CONTENT` buckets; do not generate authoritative `CHAPTER`, `SECTION`, `SUBSECTION`, `TOPIC`, `APPENDIX`, or `REVIEW_SECTION` nodes from page counts, and do not let the fallback establish semantic ownership, learning-unit mappings, or readiness.

## 6. Source ownership and coverage contract

Before final assembly, create and validate a source disposition inventory over the canonical source-node set. Candidate analysis must not consume or discard source nodes. After hierarchy materialization, bind the prevalidated dispositions to known structural owners and validate those references before persistence.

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

The partition validator must detect missing, duplicate, overlapping, orphaned, invalid, unexplained-exclusion, and unresolved assignments. Multiple structural owners require explicit shared-content evidence; a page bucket or adjacent heading is not itself ownership evidence. Residual content whose owner cannot be established remains preserved with `UNRESOLVED` or an explicit degraded/unstructured disposition. A single-node learning unit is not invalid merely because it has one source node.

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

Binary image content remains in the existing snapshot-scoped document-image store. Book payloads carry a content-addressed SHA-256 asset ID, source-node occurrence ID, and exact immutable source-snapshot ID; they do not carry image bytes or copy source URIs/storage paths. Byte resolution must verify the snapshot/document/node tuple and content digest, and callers must perform document-owner authorization before reading. Missing, corrupt, unverified, or failed-hydration assets remain explicit and cannot authorize publication.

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

Schema changes must use the existing LP Alembic chain. The owner authorized a Book redesign and confirmed no legacy Book data needs a backfill; this does not authorize applying migrations to a production/shared database.

Before selecting a physical schema:
- Inventory all API and renderer consumers of current book entities.
- Identify references to current chapter/lesson/page/item UUIDs.
- Determine whether existing books must remain readable.
- Define revision identity and student annotation remapping.
- Identify database constraints, cascade semantics, and indexing.
- Decide whether a typed structural-node table or explicit hierarchy tables best fit current patterns.
- Define a versioned serialization contract and unknown-item behavior.

The implementation migration must preserve unrelated LP tables. It must check that obsolete Book hierarchy child tables contain no rows before dropping them; if rows are found, migration fails closed and the owner’s no-backfill direction must be reconfirmed for that database. The test migration is exercised only against the isolated `book_redesign_test` database.

Do not silently introduce legacy compatibility branches. Any versioned behavior must be explicit and governed by the project’s existing metadata/versioning conventions.

## 12. Design acceptance criteria

- [x] Source pages are not forced into one semantic lesson.
- [x] Structural hierarchy supports parts, chapters, sections, subsections, topics, appendices.
- [x] Book structure is independent of study-plan structure.
- [x] Every source node has explicit disposition.
- [x] Structural candidates retain evidence and ambiguity.
- [x] Multiple headings per page are supported.
- [x] One-node valid units are supported.
- [x] Ambiguous mappings remain unresolved.
- [x] All supported content semantics survive conversion.
- [x] Assets are stable references with explicit missing-asset behavior.
- [x] Revision provenance is reproducible.
- [x] Readiness is explicit and gates publication/downstream processing.
- [x] Unknown content types cannot silently disappear.
- [x] Reassembly and stable identity policy are documented.

**Phase 1 design acceptance evidence (2026-12-02):** Domain and candidate invariants are covered by `tests/unit/test_book_domain_models.py`, `tests/unit/test_book_assembler_boundaries.py`, and `tests/unit/test_book_assembler_form_area.py`; content/asset/readiness/persistence behavior is covered by `tests/unit/test_book_revision_readiness.py`, `tests/unit/test_book_revision_repository.py`, `tests/unit/test_image_pipeline.py`, and the focused pipeline populations. The integrated append-only qualification is recorded in `docs/chatgpt/validation/book-creation-validation-plan.md` §8.3. The known render-pin baseline failure is unrelated to these Phase 1 contract criteria; no overall B1–B6 gate is inferred from this checklist.

## 13. Phase 1 physical domain contract — 2026-12-01

### 13.1 Owner scope and decisions

The owner authorizes redesigning the Book domain, states that the platform has one external consumer, authorizes the PostgreSQL Docker instance for server tests, and confirms that legacy Book data does not need migration. This design therefore does not preserve the old persisted Chapter/Lesson/Page/Item hierarchy or add a legacy read/write compatibility branch. Existing in-repository consumers (Curator and Reviewer) are in scope for direct updates. No public Book response schema was found in the repository.

The source document remains the authoritative source representation. `CanonicalDocument` and document-image storage are not duplicated by a second “source book” hierarchy. The new Book revision references source-node IDs and derives source page/location data from the canonical document.

### 13.2 Selected responsibilities and relationships

| Entity | Responsibility and identity |
|---|---|
| `CanonicalDocument` | Existing source record: canonical node IDs/tree, page, sequence, source location, bbox, and extraction binding remain authoritative. |
| `DocumentProcessingRun` | Durable immutable run identity for one full or targeted reprocessing operation; operational `DocumentProcessRow` retry/claim state is not the run identity. Run state may transition, but the ID and input provenance are retained. |
| `CanonicalDocumentSnapshot` | Immutable canonical source tree and source/archive metadata produced by one run; historical Book source-node references resolve against the exact snapshot, not mutable `lp_documents.nodes_json`. |
| `DocumentImageRow` | Existing binary store; Book content refers to the source Figure node/image identity and never copies image bytes into Book JSON. |
| `LearningUnitIdentity` | Stable logical LearningUnit identity scoped to a document; it contains identity/provenance, not mutable lesson content. |
| `LearningUnitVersion` | Immutable content/hierarchy/source-node version for one logical LearningUnit in one ProcessingRun. A run selects exact versions; historical versions remain queryable. |
| `LearningUnitLineage` | Explicit, evidence-backed relationship between identities/versions across runs: unchanged, replaced, split, merged, removed, created, or unresolved. It never uses title/order coincidence as identity evidence. |
| `Book` (`lp_books`) | Stable per-document aggregate root and shelf association; does not encode a semantic lesson/page hierarchy. |
| `BookRevision` | Immutable semantic assembly artifact with deterministic fingerprint, revision number, source digest/archive identity, algorithm/configuration versions, and intrinsic assembly report. Identical semantic revisions may be referenced by multiple runs; the published run selects the current revision. |
| `BookStructureNode` | Revision-owned typed ordered hierarchy: `BOOK`, `PART`, `CHAPTER`, `SECTION`, `SUBSECTION`, `TOPIC`, `APPENDIX`, `REVIEW_SECTION`, plus explicit `FRONT_MATTER`, `BACK_MATTER`, and inferred `UNSTRUCTURED_CONTENT` where needed. A node may contain child nodes and content references; no structural level is mandatory except the revision root. |
| `BookContentBlock` | Revision-owned typed content envelope with stable logical key, source-node lineage, source locations, transformation lineage, and a discriminated semantic payload. |
| `BookContentReference` | Ordered structural-node-to-content relationship; supports shared content only when source alias/shared-content evidence is explicit. |
| `BookStructuralCandidate` | Evidence-backed candidate/decision record containing candidate key, proposed type, source anchors, heading/numbering/TOC/layout evidence, conflicts, decision status, resolved structure key when materialized, and resolution findings. Rejected/unresolved candidates cannot claim a resolved node. |
| `BookSourceDisposition` | Exactly one primary disposition per canonical source node and revision: `INCLUDED`, `INTENTIONALLY_EXCLUDED`, `NON_CONTENT`, `DUPLICATE_OR_ALIAS`, `UNSUPPORTED_PRESERVED`, or `UNRESOLVED`; exclusions require a reason and aliases identify their canonical target. |
| `BookLearningUnitMapping` | Explicit many-to-many relation between a revision’s structural node/content and a logical LearningUnit identity, with method, evidence, status, confidence, alternatives, and findings. The ProcessingRun’s unit-version selection supplies the exact source/content version for that run. |
| `StudyPlanVersion` | Immutable plan content/version. Its normalized semantic fingerprint covers content, logical LearningUnit membership, and semantically significant order; identical content can be reused by multiple runs, while any such change creates a new version. Current selection belongs to the published run, not a mutable marker on a historical version row. |
| `BookReadinessAssessment` | Immutable, run-scoped assessment of one exact `BookRevision` against one exact StudyPlan version and unit-set digest under a named rules version. Its identity adds `processing_run_id` to the previously selected revision/plan/digest/rules tuple so an identical artifact pair in a later run cannot reuse an old READY result. |
| `AgentProcess` | Immutable execution identity pinned to ProcessingRun, BookRevision, StudyPlanVersion, and BookReadinessAssessment; retries update operational attempt state but never redirect the execution to another run. Outputs retain their originating execution/run identity. |

### 13.3 Physical persistence and migration shape

The LP Alembic chain remains authoritative. Keep `lp_books` as the per-document aggregate root and shelf join. Add normalized revision, structural-node, content-block, structural-candidate, content-reference/source-lineage, source-disposition, and learning-unit-mapping tables. Use foreign keys within the LP revision/node/reference hierarchy; canonical source node IDs remain UUID references because nodes are persisted inside canonical document JSON. Use a partial unique current-revision index for supported PostgreSQL/SQLite test engines and validate that each Book has at most one current revision.

SQLAlchemy’s current 2.0 dialect contracts expose `postgresql_where` and `sqlite_where` on `Index`; implement the current-revision invariant as a named unique partial index using `op.create_index`/`op.drop_index`, not `UniqueConstraint`. Verify created/reflected indexes on both supported test dialects. See [PostgreSQL partial indexes](https://docs.sqlalchemy.org/en/20/dialects/postgresql.html#partial-indexes), [SQLite partial indexes](https://docs.sqlalchemy.org/en/20/dialects/sqlite.html#partial-indexes), and [Alembic create_index](https://alembic.sqlalchemy.org/en/latest/ops.html#alembic.operations.Operations.create_index).

The original forward-only LP migration added the revisioned hierarchy and removed the old `lp_book_chapter`, `lp_book_lesson`, `lp_book_page`, `lp_book_item`, and document-unique `lp_book_studyplan_integrity` tables only after row-count preflights proved them empty. It did not backfill old Book structures or document-level integrity results. The historical migration remains unchanged.

After the consumer transition, active SQLAlchemy metadata and model exports must represent only the supported schema. Retired child/integrity row mappings must not be reintroduced through metadata-removal workarounds; schema creation and reporting use only the revisioned Book tables.

The follow-up LP revision adds the nullable `resolved_structure_key` candidate-to-node FK, then the domain contract requires it for accepted/inferred candidates and forbids it for rejected/unresolved ones. This explicit link makes the evidence decision auditable against the final revision tree.

`lp012` adds StudyPlan-version retention, version-scoped plan-child storage IDs, and `lp_book_readiness_assessment`. `StudyPlanRow.id` is the plan-version identity; `plan_item_id` preserves logical child IDs while storage UUIDs are unique across versions. The current schema still has `is_current` and assessment keys without a run dimension; the follow-up migration must stop treating that mutable plan marker as authoritative and add run-scoped assessment identity without rewriting or deleting existing assessment rows. The unit-set digest remains the canonical sorted LearningUnit identity multiset with duplicates retained.

`lp012` makes `lp_agent_process` store the exact tuple `(book_revision_id, study_plan_version_id, readiness_assessment_id)` and adds a composite FK to the assessment. Its migration fails closed rather than guessing legacy tuple values. The follow-up run migration adds `processing_run_id` to new assessment/job authorization and constrains the exact four-artifact tuple; pre-existing rows retain null run provenance and cannot authorize a new run. Old readiness columns on `lp_book_revision` remain deprecated compatibility data and are not authoritative.

The squashed `lp001` baseline also has foreign keys to core `users` and `sections` tables that are outside this repository’s ORM/migration chain. Fresh migration qualification must create minimal compatible parent tables only inside `book_redesign_test` before running the LP chain; no host/core schema is added or changed by the Book migration.

Agent-process jobs must identify the exact immutable tuple `(BookRevision.id, StudyPlan.id, BookReadinessAssessment.id)` they consume. New enqueues require a current Book revision, current StudyPlan version, and exact matching READY assessment. Workers re-check that the assessment is READY, belongs to the pinned Book revision and StudyPlan version, and still matches the current StudyPlan version/digest; stale jobs are rejected, not redirected. Agent outputs/progress refer to stable structural-node logical keys plus the pinned Book revision identity, not transient lesson UUIDs.

### 13.4 Identity, determinism, and revision policy

`revision_fingerprint` is a deterministic SHA-256 over canonical source digest, extraction/archive identity, the complete deterministic LearningUnit mapping-input digest, domain schema version, structural analyzer/assembler/mapping versions, and canonicalized effective configuration. The manifest records both the mapping-input digest and the complete eligible LearningUnit ID inventory. StudyPlan identity and unit-set digest are explicitly excluded from the Book fingerprint. Repeating equivalent semantic inputs/configuration returns the same Book revision. A changed source, mapping input, or algorithm creates a new immutable revision.

**Configuration replay contract — owner-approved Phase 5 boundary:** Persisted Book assembly currently supports only the empty effective configuration `{}`. `BookAssembler.assemble()` rejects a non-empty configuration, and repository save/hydration accepts only the canonical digest of `{}`; a digest alone is not treated as a recoverable replay input. Effective behavior changes must be represented by persisted version fields. Supporting non-empty configuration later requires an approved durable configuration representation/resolver and separate schema approval; no migration or migration-history change is part of this contract.

**Canonical replay equivalence:** `BookRevision.canonical_semantic_output()` serializes the complete revision, retaining provenance, schema/algorithm versions, typed payloads, source anchors, evidence, mapping inputs, semantic endpoints, relationships, and diagnostics. It excludes only assembly/validation timestamps and the mutable `is_current` publication pointer, and sorts unordered top-level collections by stable identity while preserving explicit hierarchy/reference order. Hydration restores the full LearningUnit mapping-input inventory from the revision's exact ProcessingRun and verifies its digest, so replay comparison does not omit that provenance.

Readiness identity is run-scoped: `unit_set_digest` is SHA-256 over the canonical sorted StudyPlan logical LearningUnit identity multiset, and `readiness_rules_version` identifies the assessment policy. The complete assessment key is `(processing_run_id, book_revision_id, study_plan_version_id, unit_set_digest, rules_version)`, with an explicit no-plan branch allowed only for non-READY assessments. A StudyPlan-only change within a run retains the same BookRevision and creates a new assessment. A full reprocessing run always creates a new assessment even when the semantic BookRevision and StudyPlanVersion are reused, so a historical READY result cannot authorize new processing.

Each structural/content node has a deterministic `stable_key` derived from document identity, node/content kind, source-node anchors, and logical parent/occurrence. Database UUIDs identify stored rows within a revision; `stable_key` is the cross-revision logical anchor. If source anchors do not establish correspondence, the validator records unresolved remapping rather than guessing by title/order. The owner states no current Book data or student-reference migration is required; this policy protects future references and reassembly.

**Student-data ownership boundary — owner decision, 2026-12-02:** `learning_platform` owns Book content and its provenance, not student information or student-owned state. Student profiles, progress, bookmarks, highlights, personal annotations/notes, and associations between students and Book references remain exclusively in the external consumer's environment. This platform may expose stable Book, BookRevision, structural-node, content, and source-reference identities for external use, but it must not add learner-data models, persistence, APIs, integrations, or lifecycle management. The external consumer alone owns preserving, remapping, or invalidating its references when revisions change. Phase 5 validates only internal exact-revision references and their resolution here. External reference management is a separate future integration decision requiring the consumer's repository/schema, identity contract, desired revision behavior, and explicit owner approval.

**Upstream Book-segmentation boundary — owner decision, 2026-12-02:** When a source document exceeds the upstream processing part size, the upstream producer creates multiple independent Book inputs with distinct suffixed titles. The Book pipeline receives and processes each resulting input independently; it does not know the parent document's segmentation, combine sibling Books, or choose the upstream part-size threshold. Phase 5 measures persistence for each resulting Book and must not add document segmentation or a page-part default in this layer. `BookRepository.save_revision()` stages child ORM rows in explicit batches of at most 250 and leaves commit/rollback to its caller. This bounds pending ORM row objects, not the fully assembled Book/domain objects, identity indexes, or database footprint.

### 13.5 Content, asset, source, and mapping contracts

The content union preserves paragraphs, headings, definitions, notes, callouts, references, exercises, questions, worked examples, figures, tables/cells/spans/styles, equations including available LaTeX/MathML, code metadata, nested lists, forms, and links. Exercise and Question are distinct. A source-typed WorkedExample maps to its own Book payload; it is not inferred from generic callout text. Future canonical discriminators hydrate as `UnknownDocumentContent` and map to `UnknownBookContent` with original type/payload and a validation finding; they cannot return `None` or vanish.

Source variants that are not regular teaching content still receive a disposition. `LinedFieldGroupBlock` and visible `MetadataBlock` are unsupported-preserved until a typed payload is justified. `PageBreak`, repeated headers/footers, and source TOCs may be non-content only with an explicit reason/evidence; TOC entries remain available as structural-analysis evidence. Context-dependent blocks are not dropped based solely on discriminator.

Every content block links to one or more canonical source-node IDs and source locations. Typed `BookContentRelationship` edges preserve canonical parent-to-child nesting, explicit list continuation, figure-caption, and content-to-figure reference relationships. Edges retain source and target source-node anchors, deterministic order, and resolved/unresolved status. A missing explicit target remains unresolved with a validation error; nested cycles are invalid. Every canonical source node has exactly one primary disposition per revision. Structural or unit ambiguity remains `UNRESOLVED`/`AMBIGUOUS`; order-only mapping may be retained as `INFERRED` for presentation but, per the current prompt, never satisfies learning readiness.

Book image payloads contain a stable content digest, source-node occurrence, and exact source-snapshot reference only. Repeated occurrences with identical bytes share the content identity while retaining per-occurrence lineage, caption, and alt text. `DocumentImageRepository.resolve_book_asset()` accepts the manifest's source-document ID and an AVAILABLE reference; it verifies the exact snapshot/document/node tuple and content digest. Callers must authorize document ownership before resolution. Missing/corrupt references are explicit; missing/corrupt required assets block publication and unverified assets cannot authorize readiness. No public Book asset endpoint or separate asset table was added.

### 13.6 Lifecycle and readiness contract

Persist independent dimensions: `assembly_status` (`PENDING`, `ASSEMBLING`, `ASSEMBLED`, `FAILED`), `structural_status` (`NOT_VALIDATED`, `VALID`, `INVALID`, `DEGRADED`), `source_fidelity_status` (`NOT_EVALUATED`, `VALID`, `INCOMPLETE`, `UNSUPPORTED`), `learning_readiness` (`NOT_EVALUATED`, `READY`, `BLOCKED`, `UNAVAILABLE`), and `publication_status` (`DRAFT`, `PUBLISHED`, `SUPERSEDED`). A Book row or successful save is never readiness evidence.

`READY` requires a total valid source disposition, structurally valid hierarchy, no unresolved required source/content/assets, and at least one eligible LearningUnit with every expected eligible identity covered by one or more evidence-supported mappings, and exact equality between the eligible inventory and the StudyPlan unit multiset contract. Missing, extra, duplicate, ambiguous, unresolved, invalid, or order-only mappings prevent `READY`; order-only fallback remains display-only. A resolved evidence-supported inferred structural candidate may remain structurally valid with a non-blocking diagnostic. A document with no eligible LearningUnits or no StudyPlan version is not learning-ready and is `UNAVAILABLE`. Readiness is evaluated for the exact new run and its selected revision/plan; completion, enqueue, and worker checks all require that run to remain the document’s published current run.

### 13.7 Rejected alternatives and consumer impact

- Rejected: keep `Book → Chapter → Lesson → Page` and rename semantic sections as lessons; it cannot represent physical pages shared by multiple sections or arbitrary hierarchy depth.
- Rejected: make StudyPlan lesson position/title or one-to-one `LearningUnit` identity define Book structure; this defeats the required independent many-to-many relationship.
- Rejected: persist a second full copy of the source document or base64 image payloads in Book rows; canonical source and document-image stores already own those data.
- Rejected: store the whole revision as one opaque JSON blob; normalized revision/node/reference/disposition relations provide enforceable identity and queryable relationships while retaining typed JSON payloads for source-specific content.
- Transition: update in-repository Curator traversal, Reviewer page lookup/rendering, Book/agent pipelines, repositories, and their tests to consume `BookRevision`. The owner bounds external consumer scope to one client; because no Book read API is present, this redesign does not introduce a new public Book endpoint. Any future API must serialize revision identity, readiness, and stable anchors explicitly.

### 13.8 Phase 1 implementation acceptance

- [x] Pydantic domain contracts and ORM/migration schema match this section.
- [x] Source, semantic Book, and StudyPlan responsibilities remain separate.
- [x] Source-node disposition and candidate/mapping evidence are persisted and validated.
- [x] Every accepted/inferred structural candidate links to its materialized node; unresolved/rejected candidates remain unlinked.
- [x] Typed content/assets round-trip with explicit unknown/unsupported behavior.
- [x] Stable logical keys and deterministic revision fingerprint are covered by tests.
- [x] Existing Curator/Reviewer consumers use revisioned nodes/source locations.
- [x] The migration preflight fails closed on legacy child rows; the isolated test database migration is qualified.
- [x] Readiness gates both Book creation paths and all downstream agent processing by immutable revision.
- [x] Book-process completion/reconciliation reads current revision readiness and cannot treat a missing revision as READY.
- [x] StudyPlan versions remain immutable and replacement preserves prior versions.
- [x] Readiness assessments are immutable, separately persisted, and keyed by ProcessingRun, Book revision, StudyPlan version, unit-set digest, and rules version.
- [x] A StudyPlan-only change creates a new assessment but not a new BookRevision; repeating the exact same-run tuple is idempotent, while a new run always reassesses.
- [x] Agent jobs pin and validate `(processing_run_id, book_revision_id, study_plan_version_id, readiness_assessment_id)` at enqueue and consumption.
- [x] Forward migrations preserve legacy assessment/job rows without fabricating historical run identity or deleting artifacts; legacy null-run rows cannot authorize a new run.
- [x] Full and targeted reprocessing creates a new durable ProcessingRun without deleting historical document, LearningUnit, StudyPlan, assessment, Book, or agent artifacts.
- [x] LearningUnit logical identity is separate from immutable run-version content; all cross-run continuity/replacement/split/merge/removal relations are explicit and evidence-backed.
- [x] Current source, unit versions, BookRevision, StudyPlanVersion, and assessment are selected by one published-run pointer.
- [x] Readiness assessment identity includes `processing_run_id`; a prior READY assessment cannot authorize a different run even when BookRevision and StudyPlanVersion are reused.
- [x] Failed or losing concurrent runs leave the previous published run and all its artifact selections unchanged.
- [x] Agent executions and outputs retain run/process plus exact BookRevision/StudyPlanVersion/assessment provenance and are never overwritten by another run.

**Phase 1 implementation evidence (2026-12-02):** The corresponding B1-P1-01–11, RPR-00–10, and RPT-01–09 rows are individually reconciled in `docs/chatgpt/implementation/book-creation-remediation-plan.md`. Exact focused/default/PostgreSQL commands and results are in `docs/chatgpt/validation/book-creation-validation-plan.md` §8.3. The known render-pin baseline mismatch remains open and unrelated; this Phase 1 checklist does not claim overall B1–B6 qualification.

### 13.9 Authorized append-only reprocessing schema

The owner requires each full or targeted document reprocessing operation to have a durable `DocumentProcessingRun` identity distinct from mutable queue/retry rows such as `DocumentProcessRow`. A run records document identity, monotonic per-document sequence, input/source digest and archive identity, lifecycle state, provenance, and completion/failure detail. Operational process attempts may be retried or cleaned up independently; deleting an attempt or pipeline log must not delete the durable run identity or its artifacts.

Add an immutable canonical-document snapshot keyed by run and preserve `lp_documents` as the stable document identity/current projection. `DocumentRepository.save_document()` must stage snapshots rather than replace the source JSON used by historical Book revisions. Image bytes must likewise be versioned by snapshot and source node; the existing node-only `DocumentImageRepository` upsert must not overwrite an asset referenced by a historical BookRevision, and `BookAssetReference.asset_id` must identify the exact immutable asset version. A run has one candidate artifact-selection row. During `queued`/`running`, before any assessment references it, that row may be completed from source snapshot/StudyPlan selection to the final BookRevision selection; once the run reaches `completed` or an assessment references the final tuple, the selection is immutable. A ReadinessAssessment references that exact artifact tuple by composite FK and its unique run-scoped key makes the current assessment unambiguous without a cyclic artifact↔assessment FK. A separate `lp_document_current_run` row is the authoritative current pointer; its `document_id` is a PK/FK to `lp_documents`, and its `(document_id, processing_run_id)` composite FK must reference a run belonging to the same document. This avoids a cyclic FK between the document and its runs. Historical reads query by explicit run ID; current reads resolve through this pointer and its unique assessment.

Keep digest domains distinct. `CanonicalSourceSnapshotRow.source_digest` is SHA-256 over the canonical snapshot payload (`source`, inferred `source_type`, `title`, serialized metadata, and serialized nodes); verify it by recomputing that payload digest. `BookRevisionManifest.source_digest` is the raw source-file SHA-256 from the immutable extraction archive (`ExtractionBinding.source_sha256`), not the canonical snapshot digest. Readiness must validate both independently: snapshot payload integrity, then equality between the manifest digest and the snapshot's raw-source digest, as well as archive identity. Never copy the canonical snapshot digest into `metadata.checksum` or clear raw extraction SHA evidence to make these domains compare equal. A new run without provable raw-source digest/archive evidence cannot pass this provenance check.

Separate logical LearningUnit identity from content versions. Add `LearningUnitIdentity` rows keyed by stable logical ID and make each `lp_learning_units` row an immutable content/hierarchy/source-node version with its own storage UUID, logical identity FK, and producing `processing_run_id`; the domain `LearningUnit.id` is the logical identity and its version ID is separate. A repeated write within one run is idempotent only for an exact version payload; conflicting content for an already-selected run/identity is rejected. Deterministic identity candidates are namespaced by canonical document identity and use unit type plus exact stable source-node anchors; they never use titles or list positions. Preserve an unused proposed identity for a newly created unit, but reuse a predecessor identity only for an explicitly validated `UNCHANGED` relation; changed or unresolved collisions receive fresh identities and explicit lineage. When a run has no predecessor versions, its units receive one-sided `CREATED` lineage; a missing/ambiguous match against existing predecessors remains `UNRESOLVED` unless an explicit decision resolves it. A `lp_document_processing_run_unit` association selects exactly one version per logical identity in a run. StudyPlan lessons and Book mappings reference the logical identity; they do not pin a single version because an identical immutable StudyPlanVersion or BookRevision may be reused across runs. Historical reconstruction joins the plan/book identity references to that run’s exact unit-version association. All identity/version FKs use `RESTRICT`/no-delete semantics. `lp_learning_unit_lineage` stores explicit per-run `UNCHANGED`, `REPLACED`, `SPLIT`, `MERGED`, `REMOVED`, `CREATED`, or `UNRESOLVED` decisions with predecessor/successor identities or versions, evidence, and decision provenance. Split/merge are represented by multiple directed rows. Preserve an identity as `UNCHANGED` only when an exact prior/current unit-version fingerprint and stable canonical source-node anchor set establish continuity; record that relation explicitly. For changed spans, emit replacement/split/merge/removal relations only from explicit source-anchor or owner/operator decisions; otherwise create a new identity and record unresolved lineage. A missing or ambiguous match is never resolved by title similarity or ordering.

`StudyPlanVersion` content remains immutable. Compute a normalized semantic fingerprint over plan content, logical LearningUnit membership, and semantically significant order; reuse a prior immutable version only when that full semantic fingerprint matches, and create a new version when any included dimension changes. Remove `is_current` as the runtime source of truth: the published run selects one plan version without changing historical StudyPlan rows. The existing `plan_item_id`/separate storage IDs remain required for child identity across plan versions.

Extend ReadinessAssessment identity with `processing_run_id`, yielding `(processing_run_id, book_revision_id, study_plan_version_id, unit_set_digest, rules_version)`. This is a necessary refinement to the original four-part key: semantically identical BookRevision and StudyPlanVersion may be reused across runs, but a new run must receive a fresh assessment and must not reuse a historical READY result. Preserve the existing assessment fields and deterministic sorted-UUID multiset digest. AgentProcess stores the run ID plus the exact BookRevision/StudyPlanVersion/assessment tuple; composite FKs enforce that all belong to one run. Agent outputs, progress, and completion rows must retain the originating run/process identity. Remove delete-before-insert output replacement across different pinned executions; retries may be idempotent only within the same execution identity.

Run-versioned annotations, concepts/relationships, and knowledge-graph containers/nodes/edges must separate row-storage identity from semantic identity. Existing primary keys are also used as semantic IDs, so retaining those keys as the sole PK would collide when an unchanged entity is emitted by a later run. Give each persisted version a distinct storage UUID and retain the prior semantic UUID in an explicit `semantic_id`; scope semantic uniqueness and idempotent lookup by run. A repeated same-run write is idempotent only when the stored payload and endpoints are exactly equal; conflicting writes are rejected rather than updating an existing run artifact. Relationships and graph edges must reference the exact storage rows for their own run, while APIs and domain reconstruction expose semantic IDs. Legacy rows remain untouched and unscoped when provenance cannot be proven.

Reprocessing must stop using `DocumentRepository.delete_document_cascade()` and `LearningUnitRepository.delete_by_document()` as replacement mechanisms. Replace FK `ON DELETE CASCADE` policies on historical LearningUnit, plan-child, Book-mapping, assessment, run-artifact, and agent-execution references with `RESTRICT` or equivalent retention-safe constraints. In particular, rewire `lp_lessons.unit_id` and `lp_book_learning_unit_mapping.learning_unit_id` from mutable/version-row references to stable identity rows and add the `lp_document_processing_run_unit` FK set that resolves each run to unit versions. Run-versioned concept and graph edges must reference exact storage rows, not ambiguous semantic IDs. Audit nullable graph-node LearningUnit references and other `DocumentPersister._persist_outputs()` targets so current-only caches are distinguished from historical artifacts; no historical learning artifact is removed by a reprocessing path. Hard document deletion/retention purge is a separate operation and is not authorized by this redesign.

### 13.10 Current selection, atomic publication, and concurrency

All run artifacts are staged off-current. A run may persist snapshots, unit versions/lineage, derived artifacts, a candidate BookRevision, a candidate StudyPlanVersion, and a run-scoped assessment in caller-owned transactions, but current readers continue to use the previous published run. The single candidate artifact-selection row can be completed while the run is active and is frozen before assessment insertion/completion; publication seals the whole tuple. A complete run with BLOCKED/UNAVAILABLE readiness may be published as the current result with that status; an operationally failed/incomplete run may not be published.

Create each run with the then-current published run ID captured as its expected predecessor. Ensure a stable `lp_documents` identity row exists, lock that row, and allocate a monotonic `run_sequence` protected by a unique `(document_id, run_sequence)` constraint. Final publication locks the document row and atomically verifies that `lp_document_current_run.processing_run_id` still equals the expected predecessor (including `NULL` for the first publication), seals the run artifact selection, transitions the run state, and inserts/updates the pointer row. If another run has already published from the same predecessor, the losing candidate is retained as `SUPERSEDED` and cannot overwrite current state; it must be reprocessed from the new current run if its result is still required. A failed/incomplete run never switches the pointer. Duplicate publication of the already-current run is an idempotent no-op. The current pointer is the sole authority for selecting canonical source snapshot, LearningUnit versions, BookRevision, StudyPlanVersion, and readiness assessment; partial `is_current` flags are not independently advanced during staging. Any retained legacy Book `is_current` marker is updated only inside the same final publication transaction and is not used to authorize workers.

Queue uniqueness/claim remains separate from publication. HTTP active-path uniqueness and process-local poller locks are insufficient as the publication arbiter; rely on database row locking, the run-sequence uniqueness constraint, and expected-predecessor compare-and-swap behavior. Workers and enqueue revalidate that the pinned `processing_run_id` matches the document’s `lp_document_current_run` row and that its run-artifact row exactly matches the job tuple. A historical READY assessment, null/legacy run identity, or stale candidate cannot enqueue or start new work.

### 13.11 Forward migration, retention, and qualification risks

The next LP migration follows the currently qualified `lp012` head and is forward-only. It must not rewrite `lp010`–`lp012`, delete rows, or fabricate LearningUnit lineage. Backfill the currently persisted LearningUnits into stable identity/version records while preserving their existing UUIDs; create an explicitly labeled migration-snapshot run/current selection from known current document/Book/StudyPlan rows; preserve every historical plan, child, revision, assessment, job, output, and process row. Historical assessments and jobs that lack provable run provenance remain retained with nullable legacy run identity and are ineligible to authorize work in a newly created run; reevaluate readiness for the selected migration-snapshot run before allowing enqueue. Preflight inconsistent document ownership, duplicate-current markers, missing FK targets, or unsupported legacy relationships and fail closed without cleanup.

The migration must qualify both SQLite batch-alter behavior and PostgreSQL constraints/indexes on dedicated isolated targets only. FK conversion risks include existing `ON DELETE CASCADE` paths from LearningUnit to StudyPlan lessons and Book mappings, assessment to StudyPlan/BookRevision, and BookRevision/Book to document; output/progress rows also cascade from Book revisions/nodes. Retained rows increase storage, so this plan adopts no automatic history purge. Current API/repository queries must use the published pointer; historical lookups require explicit run/version IDs. The pipeline has separate extraction, persistence, Book, and poller transactions, so staging and publication boundaries need independent rollback tests rather than assuming one transaction spans the whole pipeline.

Required regression coverage is RPT-01–RPT-08 in the remediation plan: unchanged units, changed membership, explicit replace/split/merge/remove lineage, historical plan/assessment retrieval, stale READY rejection on a new run, failure preserving the prior current run, concurrent publication arbitration, and FK integrity across historical versions. Add targeted-stage reprocessing and output-provenance tests because those existing paths also delete or replace rows. PostgreSQL concurrency and FK-delete-policy tests run only on the dedicated isolated server-test database; migration qualification runs only on the dedicated migration database.

No production/shared database migration, deployment, commit, or push is authorized by this design update.

## 14. Document diversity, optional book projection, and Phase 2 gaps — 2026-12-02

**Scope:** This is a conceptual/documentation addendum. It does not add a resource-kind enum, a `LearningResource` ORM/domain entity, pipeline routing, schema, migration, or production behavior. The current restriction against production changes remains in force; P2-05 and P2-12 remain blocked.

### 14.1 Distinct concepts and current repository mapping

| Concept | Question answered | Current repository representation and boundary |
|---|---|---|
| Learning resource | What educational material is being processed? | No first-class `LearningResource` identity or resource-kind classifier was found. The term is conceptual here, not a proposed persisted type or closed classification enum. A future resource identity may need to group one or more source documents, but that relationship is not currently modeled. |
| Source document and document structure | What source artifact and source elements/relationships exist? | `CanonicalDocument` is the generic parser output, with `DocumentMetadata`, canonical `DocumentNode`s, reading order, page/source locations, geometry, styling, and typed payloads. Its current metadata includes file type, not an educational resource classification. |
| Optional book structure | Does this resource have a justified book-like semantic hierarchy? | `Book`/`BookRevision` are book-specific. `BookRevision` requires a `BOOK` root; `BookStructureNode` carries the semantic hierarchy. A Book revision is a projection, not the identity or mandatory destination of every educational document. |
| Learning structure | What should a learner study, and in what relationship or sequence? | `LearningUnit` points directly to canonical source nodes and has its own hierarchy/version. `StudyPlan`/`StudyPlanVersion` organize planned activities independently. `BookLearningUnitMapping` is only the optional relationship to a Book revision's structure/content. |
| Readiness | Is this exact revision suitable for a particular learning workflow? | `BookReadinessAssessment` is book-specific and keyed to an exact Book revision, run, StudyPlan context, unit-set digest, and rules version. It cannot certify a resource that has no Book revision. General resource/source-fidelity readiness is not currently represented by a separate resource assessment. |

The governing invariant is that source processing, source fidelity, optional book interpretation, learning-unit extraction, StudyPlan organization, and workflow readiness are separate outcomes. A resource may be fully processed and source-faithful, and may be usable in a learning workflow without a Book revision. Conversely, a resource may be recognized as a book while its structural interpretation is incomplete and its Book learning readiness remains blocked or unavailable. Do not infer a resource kind from filename, `file_type`, title keywords, page count, presence/absence of a TOC, or a successful parser run.

The inspected `BookPipeline` and pagewise attach path do call `BookAssembler` and create `BookRevision` artifacts for their book workflows; no general resource-kind decision gate is present in those paths. This is a current limitation, not authorization to change pipeline routing. `BookRow` is unique per source document, and `BookRevision` and its readiness assessment are book-specific persistence. Do not reuse those rows to imply that a non-book resource has book structure or Book readiness.

The examples in the user guidance—textbooks, reference books, lecture notes, handouts, study guides, workbooks, exercise sheets, tutorials, technical documentation, articles, research papers, presentations, slide decks, and other educational documents—illustrate diversity only. They are not an exhaustive taxonomy, a new enum, or a request for speculative classification. The source of any future classification, its confidence, and its consequences require a separate domain and processing decision.

### 14.2 Optional-TOC structural-analysis contract

A TOC is optional evidence, never a prerequisite for source processing, a usable learning resource, or a defensible Book structure. Absence of a TOC is not itself a conflict or a failure. When no TOC exists, candidate analysis may use source-anchored headings, consistent hierarchical numbering, relative typography/layout, reading order, page continuity, and neighboring accepted context under §5. Keyword-only evidence remains insufficient for an accepted semantic boundary. If the combined evidence remains insufficient, preserve the nodes and their uncertainty; do not manufacture a chapter hierarchy.

Apply the same conservative rules to these cases:

- **Incomplete TOC:** use only entries with valid source anchors or exact supported matches. Preserve unmatched entries as unresolved evidence; do not invent missing entries or assume omitted source material is excluded.
- **TOC disagreement:** retain the conflicting labels/levels and leave the affected candidate unresolved unless independent source evidence resolves the conflict.
- **Headings without numbering:** a reliable level plus distinctive relative layout and consistent hierarchy may support a candidate; a heading label or boldness alone cannot.
- **Inconsistent formatting:** preserve layout comparisons and conflicts; do not apply absolute font thresholds or let one outlier style override source anchors.
- **Independent learning materials or flat resources:** keep a flat canonical source sequence and typed content when no cross-document or book hierarchy is evidenced. Do not create a `BookRevision` merely to make every element belong to a chapter or lesson.

Current tests cover missing TOC, TOC disagreement, weak/false heading evidence, and front/back matter. They do not yet qualify every incomplete-TOC or independent-collection case. The required additional cases are listed in §14.6; this documentation does not claim their production behavior is implemented.

### 14.3 PART is semantic identity, not numeric heading depth

`PART` is an explicit semantic structural type in `BookStructureType`, not a synonym for heading level zero, a numeric chapter depth, or an ordering rank. The source heading level is optional evidence about layout; it must not be required to validate a semantically supported PART candidate, and the implementation must not assign an arbitrary numeric level as a workaround.

Minimum intended relationship contract:

- A `PART` is within a `BOOK` hierarchy. A book without parts may contain supported chapters/sections directly or preserve content as unstructured; no synthetic PART is required.
- A PART may group chapters when TOC/outline ancestry, numbering, or other source evidence supports that ownership. A chapter may be a direct child of the Book when the source has no part grouping.
- Candidate/source order is represented by sibling `order` and source reading order; a displayed part number is evidence/label data, not a substitute for parentage or an inferred numeric heading level.
- A TOC-anchored PART without numeric heading level must resolve without crashing. Conflicting or weak grouping remains unresolved; page ranges, proximity, and part/chapter keywords alone do not assign children.
- Non-book resources do not acquire PART nodes. A Book may have no PART nodes, and an ambiguous Book structure remains representable without pretending it is complete.

Two details remain open for owner resolution before implementation: whether nested PART nodes are legal, and whether a PART may carry direct content references without a child chapter. Until decided, no implementation should infer either relationship; preserve source content and unresolved ownership instead.

The strict xfail `tests/unit/test_book_structure_phase2.py::test_exact_toc_part_heading_materializes_without_a_numeric_heading_level` is durable evidence of the current production defect. It must remain strict and must not be removed or weakened. P2-05 stays BLOCKED until an authorized production change and a passing test demonstrate the semantic PART contract, including ordering and parent/child rules.

### 14.4 Post-candidate residual reconciliation contract

Candidate resolution and residual reconciliation are distinct operations. After the candidate set is resolved and before a Book revision is persisted, a reconciliation pass must receive the complete canonical source-element universe, resolved structural tree, content blocks/lineage, source dispositions, and any proposed LearningUnit mappings. It must not infer ownership from order or page grouping merely to make counts balance.

For Book assembly, the pass must:

1. Establish an exactly-once primary source-disposition record for every canonical source node in the Book revision, including unsupported, non-content, intentionally excluded, unstructured/standalone, and unresolved nodes. A non-Book resource remains in its canonical source representation and does not need a Book disposition inventory.
2. Detect missing source elements, duplicate assignments, overlapping structural owners, orphaned content blocks/owners, invalid or foreign references, unexplained exclusions, and unresolved ownership.
3. Distinguish disposition cardinality from structural-owner cardinality. Standalone content included in a Book still needs an explicit Book-root or evidenced `UNSTRUCTURED_CONTENT` owner; it need not belong to a chapter, section, or lesson. `NON_CONTENT` and intentionally excluded nodes need no content owner, while genuinely unresolved ownership stays `UNRESOLVED`. Multiple owners require explicit shared-content evidence.
4. Preserve source content and source locations when the owner cannot be established. A page bucket may be an inferred presentation only; it is not an authoritative owner or mapping.
5. Keep Book structure ownership separate from LearningUnit mapping. An unresolved or partial unit mapping stays inferred/ambiguous/unmatched and cannot become authoritative to satisfy source cardinality or readiness.
6. Permit legitimate Book content outside chapter/section/lesson hierarchy through an explicit Book-root or evidenced `UNSTRUCTURED_CONTENT` reference, and allow a flat or independent-material resource to remain useful without a Book projection.

The reconciliation result must state both conservation and unresolved coverage. “Every source element accounted for” does not mean “every source element belongs to a chapter,” and a successful source-fidelity result does not imply a valid Book hierarchy or READY assessment. P2-12 remains BLOCKED: current code preserves residuals and blocks unsupported readiness, but lacks the required distinct post-candidate reconciliation/cardinality pass. No production change was made; preserve the existing residual test behavior and implement only under explicit authorization.

### 14.5 Classification, assembly, mapping, persistence, and readiness impacts

- **Classification:** current `DocumentMetadata.file_type` describes the source encoding/type, not the educational role. Do not add a local resource-kind enum or auto-classify based on TOC/heading presence in this task. Decide classification authority and uncertainty semantics before adding a classifier.
- **Assembly:** distinguish source parsing from optional Book projection. Existing Book-specific assembly routes are not evidence that all platform documents should be books; a future routing decision must be explicit and preserve the canonical document even when the projection is skipped or unresolved.
- **Learning-unit mapping:** retain direct source-node references on LearningUnits. Apply Book mappings only when a Book revision exists; do not require a chapter/section target for a valid source-grounded unit.
- **Persistence:** existing `lp_books`/`lp_book_revision` tables persist Book aggregates, not generic learning-resource identity. Whether to persist a resource aggregate or a collection of source documents is unresolved and requires separate owner-approved design, schema impact analysis, and migration authorization. No schema or migration is authorized here.
- **Readiness:** keep source processing/fidelity, Book structural validity, Book learning readiness, and downstream workflow eligibility independent. Do not treat absence of a Book as failed source processing; do not reuse `BookReadinessAssessment` as generic resource readiness. Whether a distinct general-resource assessment is needed remains an owner decision.

### 14.6 Required acceptance tests and authorization boundary

Future qualification must include deterministic source-backed cases for:

- A generic learning resource that has no TOC and no chapter hierarchy, but retains source fidelity and usable typed content without a Book projection.
- A flat sequence of content, a collection of independent materials, and a resource containing multiple source documents, with no order-only merge or invented shared hierarchy.
- A Book with no PART nodes; a Book with an exact-TOC PART and no numeric heading level; PART/chapter sibling order; explicitly nested/ambiguous PART relationships; and direct PART content if that relationship is approved.
- No TOC, incomplete TOC, TOC disagreement, headings without numbering, inconsistent typography, multiple headings per page, cross-page sections, page furniture, exercises, and front/back matter.
- Post-candidate residual reconciliation with missing, duplicate, overlap, orphan, unsupported, standalone BOOK-root/`UNSTRUCTURED_CONTENT`, excluded, unresolved, shared-owner, and partial LearningUnit mapping mutations. Assert source conservation and assert that unresolved assignments never become authoritative to satisfy cardinality.
- Separate outcomes where source processing is successful/source-faithful but no Book exists, and where a Book exists but structure/readiness is degraded or blocked.

This addendum authorizes documentation and architectural analysis only. It does not authorize production assembler, pipeline, domain/ORM, migration, persistence, classification, or readiness changes. P2-05 and P2-12 remain BLOCKED; the strict PART xfail stays intact. The explicit authorizations needed are (a) production changes to implement the semantic PART depth/parentage contract and (b) production changes to add the distinct post-candidate residual reconciliation/cardinality pass, each with its listed tests. The generic resource identity, document-collection relation, classification authority, and non-Book readiness model also require separate owner decisions before implementation.

**Advisory vocabulary note:** Schema.org describes `LearningResource` as an educational orientation used in addition to a primary work type; DCMI describes LRMI as educational-resource vocabulary used alongside broader description vocabularies. These sources support keeping educational purpose distinct from work/media form, but they do not define this repository's classifier or authorize a local enum. See [Schema.org LearningResource](https://schema.org/LearningResource) and [DCMI About LRMI](https://www.dublincore.org/about/lrmi/). These links are advisory context only; repository contracts and owner decisions remain authoritative.

## 15. Owner decision brief and scoped Phase 2 remediation proposals — 2026-12-02

**Decision status: PROPOSED — PENDING EXPLICIT OWNER CONFIRMATION.** The owner-preferred directions in the current request inform these recommendations but are not treated as final approval. This section does not authorize implementation. P2-05 and P2-12 remain BLOCKED, the strict PART xfail remains, and the proposed generic-resource architecture must not become a dependency for either Book-specific fix.

### D1 — Learning-resource identity and document membership

**Repository facts:** `CanonicalDocument` and `lp_documents` identify one source document. `document_id_for_path()` is path-derived. `DocumentProcessingRun`, `CanonicalSourceSnapshot`, `LearningUnitIdentity`, `StudyPlanRow`, `BookRow`, and `BookRevisionManifest` are document-scoped; `BookRow.document_id` is unique and the manifest contains one `source_document_id`. `BookShelfDocumentRow` groups documents under a course shelf, but carries no learning-resource identity, document role, source scope, or semantic-continuity contract. `LearningUnit` node references are not qualified by a second document identifier.

**Alternatives:** (1) equate a resource with one document; (2) make a resource contain one or more documents with a one-to-many membership; (3) make a collection group independent resources; (4) use an explicit many-to-many resource/document membership capable of source-scope selection, with separate collections for independent resources.

**Recommendation:** Keep stable resource identity, immutable resource revision, source-document identity, document run/snapshot, and optional Book projection separate. Conceptually use an explicit many-to-many membership relation: one resource revision may contain multiple exact document snapshots, and one exact snapshot may be explicitly included in multiple resource revisions. For the smallest safe first membership phase, include whole snapshots only; do not add node-range membership until a concrete composition requirement and stable scope contract are approved. Membership does not imply continuity, instructional order, ownership, or hierarchy. Defer collections until a product requirement exists. If later approved, a collection needs its own identity, explicit membership lifecycle and owner/access policy; default it to unordered and do not version collection membership unless replay/history requirements demand it. No resource/document class or table name is approved yet.

**Consequences:** Membership changes create a new immutable resource-revision manifest; reprocessing creates a new document run/snapshot and never rewrites an existing edge. The aggregate revision pins exact `(document_id, processing_run_id, snapshot_id)` tuples. A multi-document Book projection would require a separately designed source manifest; current `BookRevisionManifest.source_document_id` cannot represent one. `DocumentEnvelope` is transient, and `BookShelfDocumentRow` groups documents under a course without membership role, lifecycle, or resource identity; neither is a substitute. `CourseRow.owner_id` is nullable and does not establish a safe resource ACL. Resource APIs, qualified source references, migration/backfill, and any collection API require separate approval.

**Owner confirmation required:** confirm the recommended many-to-many cardinality; whether one complete snapshot may be reused across multiple resources; whether whole-snapshot membership is sufficient initially (recommended) or selected-node scopes are required; whether any composite-resource order is explicit content or an independent property; whether collections are in scope (recommended defer); and how future cross-document LearningUnit source references are qualified. Independent documents must never be treated as continuous solely because they share a collection.

### D2 — Resource-classification authority

**Repository facts:** `DocumentMetadata.file_type` describes file format. `detect_source_type()` returns transport/source categories such as `file`, `url`, or `s3`; neither is an educational-resource classification. No resource-kind classifier or typed learning-resource field was found.

**Alternatives:** (1) explicit owner/user classification only; (2) trusted upstream classification with an explicit override; (3) automated classification accepted as authoritative; (4) a hybrid where trusted explicit/upstream assertions are authoritative and automated output is a reviewable candidate.

**Recommendation:** Option 4. Keep classification decisions versioned independently from source-content/resource-composition revisions. An authoritative assertion records value/term, upstream or explicit authority, decision ID, actor/responsible system, timestamp, and vocabulary version. Automated output is a versioned candidate with evidence, confidence when available, classifier/version, and processing-run ID; it remains non-authoritative until an authorized acceptance decision. Conflicting authoritative claims remain unresolved until an authorized resolution is recorded; never use last-write-wins. Reclassification appends a new classification decision and does not silently alter document snapshots, resource membership, or prior classification history. Do not define a closed local resource-type enum in this proposal.

**Owner confirmation required:** exact trusted upstream sources; which authenticated roles can accept automated candidates, classify explicitly, override, or resolve conflicts; vocabulary governance and extension rules; conflict-resolution workflow; whether accepted Book classification triggers D3 automatically; and whether a classification decision attaches to the resource identity, resource revision, or both (recommend independently versioned decision associated with the exact resource/revision context).

### D3 — Optional Book projection and routing

**Repository facts:** `DocumentPersister._persist_outputs()` creates a `BookProcess` for each operationally complete document; `BookPipeline.run()` assembles a Book revision, and pagewise `attach_completed_units()` also calls `BookAssembler`. `DocumentProcessingRunArtifactRow` permits a null Book/book-revision pair, but the inspected completion path does not use this as a general non-Book routing decision. The document process API is keyed by `doc_id`; the agents-only path requires a current Book revision and Book readiness.

**Alternatives:** (1) require a Book for every processed resource; (2) route only by accepted resource classification; (3) route only by explicit Book-projection request; (4) make Book projection an optional derived artifact triggered by accepted Book classification or explicit request.

**Recommendation:** Option 4. Source processing and exact snapshot preservation complete independently of Book assembly. Accepted authoritative Book classification may trigger a published Book projection only if the owner chooses that default; an explicit authorized request may trigger Book analysis. Accepted non-Book, unknown, and conflicting classification do not auto-enqueue Book work. An explicitly requested diagnostic/provisional Book analysis may be retained as provisional, but cannot publish as authoritative or enqueue agents until the normal exact Book readiness contract passes. Book projection failure/degradation does not invalidate source processing or unrelated StudyPlan attachment use.

**Consequences:** `DocumentPersister`, BookProcess enqueue/poller, `BookPipeline`, pagewise attach, run-artifact selection, and API/client contracts need a decision-specific routing design. For multiple documents, D1's resource revision is the input boundary; no Book hierarchy may be merged across independent members without explicit membership semantics.

**Owner confirmation required:** accepted-Book auto-trigger default (recommended yes only after trusted acceptance); explicit request policy/authorization; unknown/non-Book/conflict defaults (recommended no automatic Book); whether provisional diagnostics are stored and how publication is prevented; and whether BookProcess failure leaves a completed source run published. The recommended lifecycle is yes for the last question.

### D4 — Minimal resource-neutral StudyPlan material attachments

**Repository facts:** `StudyPlan` contains ordered `Lesson`s, each referring to one `LearningUnitIdentity`; `Lesson.order`, title, and description already provide the basic ordered instructional presentation. `StudyPlanRow.document_id` anchors the current document-scoped lookup/version and run-artifact selection. `StudyPlanResponse` is keyed by `doc_id` and has no material attachments or status field. `CanonicalSourceSnapshotRow` is immutable per document/run and stores typed canonical nodes. `BookRevision` is immutable and exposes revision-scoped stable structure/content keys. `CanonicalDocument` has typed `Note`, `Paragraph`, `Exercise`, `Figure`, and other content, but no teacher-authoring subsystem or explicit authored-content API was found. `BookReadinessAssessment` is Book-specific. No StudyMaterialAttachment exists.

**Alternatives:** (1) keep StudyPlan document-scoped and permit only its originating material; (2) keep the existing document key/API as a provenance and compatibility anchor while allowing explicitly attached material from other exact snapshots/Book revisions; (3) introduce a new course/instructional-context owner; (4) put attachment payloads in `Lesson.metadata`.

**Recommendation:** Option 2 and a small first-class `StudyMaterialAttachment` relation. Reuse existing StudyPlan and LearningUnit concepts; a plan occurrence is the current `Lesson`/`unit_id` relationship, not a BookLesson, Chapter, or Section. Keep `StudyPlanRow.document_id` as the current provenance/lookup/run-selection anchor for compatibility, but do not treat it as the identity of every attached material. A plan may span materials from multiple documents/resources, and each LearningUnit occurrence may have multiple ordered attachments; the same exact material may be reused by different LearningUnits. Keep the scope to existing source types: (a) whole exact `BookRevision`; (b) a Book section/excerpt by exact `BookRevision` plus a stable structure/content key; (c) whole exact `CanonicalSourceSnapshot`; (d) a source portion by exact snapshot plus a canonical node UUID present in that snapshot, only where the existing identity validates it. PDFs and worksheets use the document/snapshot path; images and diagrams use a typed canonical figure node in a snapshot. Do not add media time ranges, external-resource integration, arbitrary page/node ranges, or a universal selection language. Do not create an attachment role vocabulary unless product presentation requires it; attachment order is explicit within its LearningUnit.

For teacher notes, reuse `CanonicalDocument`/typed `Note` or `Paragraph` nodes and its exact `CanonicalSourceSnapshot` rather than adding a teacher-material entity. `owner_sub` and processing-run provenance provide the existing identity/access lineage; no dedicated teacher-authored content API exists, so any future authoring endpoint must be the smallest path that creates a normal owned document and immutable snapshot, not an authoring subsystem. An attachment pins the exact plan version, plan item/LearningUnit identity, and target snapshot or Book revision/selector. Attachment edits, target changes, or teacher-note revisions create a new StudyPlanVersion; source reprocessing never redirects an existing attachment. Include attachments in `_semantic_fingerprint()`.

Keep the current learner-facing StudyPlan route and document-keyed API initially. The D4 presentation requirement is plan title/description, ordered LearningUnits, and associated materials; preserve existing milestones/checkpoints for compatibility but do not expand them. Expose status as a read-only projection of the current run artifact/current-run pointer (`published` for the plan selected by the current published run); do not add a second mutable lifecycle status or draft workflow. Validate target existence, selector membership/type, exact revision identity, and access for every attachment. Initially permit attachments only when the target document owner matches the StudyPlan anchor owner; deny unknown/cross-owner targets unless an existing authorization policy explicitly grants access. No cross-tenant/resource sharing model is introduced. Preserve existing Book-based StudyPlans and their current integrity checks. Keep `BookReadinessAssessment` unchanged and Book-specific; add no generic readiness, workflow eligibility, assessment, learning objective/activity, enrollment, progress, adaptation, or LMS framework. A StudyPlan without a Book is valid when its material references are valid; no Book readiness test is required.

**Consequences:** Add attachment serialization and a read-only derived status to the existing StudyPlan API response; persist immutable attachment rows under the exact StudyPlan version and plan item. Include target-specific FKs and selector validation, and include attachment meaning in the plan semantic fingerprint. Reprocessing must preserve prior plan/attachment rows. `DocumentRepository.delete_document_cascade()` deletes StudyPlan history, but no production caller was found; do not use that cascade for reprocessing or retention while attachment history is required. Existing `StudyPlanRow.document_id`, `LessonRow.unit_id`, run-artifact composite FKs, and current response owner remain unchanged in the initial slice. Migration/API changes require explicit approval.

**Acceptance criteria:** (1) a StudyPlan exists and is served without a Book; (2) one LearningUnit can attach a Book section and teacher notes; (3) one LearningUnit can attach multiple non-Book source snapshots; (4) an exact material revision can be reused across LearningUnits; (5) exact Book structure/content keys and exact document node UUIDs can select portions where present; (6) edits and reprocessing do not redirect historical attachment targets; (7) existing Book-based plans remain loadable and valid; (8) BookReadinessAssessment remains Book-specific; (9) no `ResourceReady` or workflow-assessment model is added; (10) no generalized authoring/LMS/media/external-source capability is added.

**Owner confirmation required:** confirm a StudyPlan may span resources; multiple attachments per LearningUnit and reuse across LearningUnits; the initial target set above; exact-node selections versus whole-document-only for non-Book documents; reuse of `CanonicalDocument`/source snapshots for teacher notes; versioning attachments with StudyPlanVersion; deriving status from the current run pointer; simple attachment ordering and whether any role is needed; same-owner access restriction; and whether `document_id` remains the API/provenance anchor. These choices do not approve production work.

### D5 — PART parentage and direct content

**Repository facts:** `BookStructureType.PART` exists, but `BookStructureNode` permits generic child types and `BookRevision.validate_revision_contract()` validates root type, unique keys, source references, and ordering without a PART parent/child matrix. `_TYPE_DEPTH` assigns PART depth 0; `_plan_heading_candidates()` requires `reliable_level` for accepted stack insertion, so an exact-TOC PART with no numeric heading level reaches an assertion. The strict xfail records this defect.

**Alternatives:** (1) nested PARTs with arbitrary children/content; (2) non-nested PART containers with chapter children; (3) non-nested PARTs plus explicitly supported source-backed direct content.

**Recommendation:** Option 3, initially non-nested. A PART is a direct child of BOOK; its semantic children are CHAPTER nodes. Direct BOOK chapters are valid when no PART grouping is evidenced; mixed direct BOOK chapters and PARTs are permitted only when source/TOC evidence supports both. Direct PART content is allowed only as an explicit typed `BookContentReference` with exact source lineage and ownership evidence, never by proximity. A valid content-bearing PART needs at least one source-backed CHAPTER child or an approved direct-content reference. A childless PART may remain an unresolved candidate, but must not be promoted as a valid content-bearing group. A PART heading is a source anchor and receives no arbitrary numeric depth. Sibling order follows source/TOC evidence. Non-Book resources never acquire PART nodes; nested PARTs are out of initial scope.

**Owner confirmation required:** non-nested policy, direct content allowance, minimum valid child cardinality, and mixed BOOK→CHAPTER plus BOOK→PART siblings. The current strict-xfail fixture has an exact-TOC PART with no Chapter or direct content; after P2-05 is separately authorized, its test fixture must retain the no-numeric-level assertion while pairing it with a supported Chapter, and a separate empty-PART case must assert unresolved/degraded behavior. This decision is independent of D1–D4.

### D6 — Separate authorization for P2-05 and P2-12

**Recommendation:** Keep the two production remediations separate, with independent file scopes, acceptance tests, and explicit owner authorization. A decision to authorize one does not authorize the other. Neither requires resolution of D1–D4 to be corrected within the current single-document Book boundary.

| Work item | Narrow proposed scope | No scope expansion |
|---|---|---|
| P2-05 PART | `src/learning_platform/stages/book_assembler/assembler.py` (`_TYPE_DEPTH`, `_HeadingAnalysis`, `_plan_heading_candidates`, `_analyze_heading`); `src/learning_platform/models/book.py` (`BookRevision.validate_revision_contract` and, if needed, a type-parent validator); tests in `tests/unit/test_book_structure_phase2.py` and `tests/unit/test_book_domain_models.py`. | No arbitrary PART level, generic-resource router, ORM column, migration, or broad hierarchy rewrite. Existing schema already stores structural `node_type`, `parent_id`, and `order`; whether database-level parent-type constraints are needed is a separate review if the domain validator cannot enforce the accepted policy. |
| P2-12 reconciliation | `src/learning_platform/stages/book_assembler/assembler.py` (`assemble`, `_ordered_nodes`/`_collect`, `_preflight_source_inventory`, and a distinct post-candidate reconciliation function); `src/learning_platform/models/book.py` (`BookRevision.validate_revision_contract`, `BookSourceDisposition`, `BookValidationReport`); `src/learning_platform/services/book_revision_readiness.py` only if reconciliation findings must affect readiness. Tests in `tests/unit/test_book_structure_phase2.py`, `tests/unit/test_book_domain_models.py`, and `tests/unit/test_book_revision_readiness.py`. | No LearningResource schema, generic classification, order-only promotion, or new persistence table unless an approved acceptance fact cannot be represented in existing disposition/report JSON. Check duplicate canonical-node IDs before `_ordered_nodes()`/`_collect()` deduplication can hide them. |

**Authorization state:** this task permits specification and documentation only. P2-05 and P2-12 remain BLOCKED; the PART xfail is unchanged. The owner must separately authorize each source/test scope above before implementation.

## 16. Consolidated D1–D6 owner recommendation package — PROPOSED

All decisions below remain **PROPOSED**. The repository facts and recommendations are not owner decisions, implementation authorization, or claims of runtime qualification. D1–D5 owner confirmation and D6 P2 authorizations are independent.

### 16.1 Decision contracts

#### D1 — Resource identity and membership

| Field | Recommendation package |
|---|---|
| Status | PROPOSED. |
| Current implementation | `CanonicalDocument`/`lp_documents` are source-document identities; `document_id_for_path()` is path-derived. Runs and immutable snapshots are document-scoped. `BookRow.document_id` is unique. `BookRevisionManifest` pins one source document. `DocumentEnvelope` is transient. `BookShelfDocumentRow` groups documents under a course but is not a resource-membership model. |
| Gap | No stable LearningResource/ResourceRevision or immutable membership manifest; no explicit relation from a resource revision to exact source snapshots. |
| Recommendation | Conceptual many-to-many resource-revision ↔ exact source-snapshot membership. One revision can include multiple snapshots; one snapshot may be explicitly reused by multiple resource revisions. Begin with whole snapshots only. Separate independent-resource collections are deferred. |
| Alternatives | Resource equals one document (simple but conflates identity); one-resource-to-many-documents (cannot represent explicit sharing); add collections now (unnecessary until a product use exists); add source ranges now (unnecessary until a stable scope is required). |
| Invariants | Membership pins exact document/run/snapshot identities; changing membership creates a new resource revision; no membership implies continuity, order, owner, or Book structure. Reprocessing never retargets old memberships. |
| Impact | New resource and membership persistence, API/read models, ownership checks, qualified source references, migration/backfill, and a multi-document Book manifest if multi-document Book projection is ever required. |
| Security | Enforce resource and member-document access independently; do not infer access from a BookShelf or nullable course owner. Shared source membership is explicit and owner-authorized. |
| Acceptance | M:N identity cases; exact snapshots retained across reprocess; same snapshot deliberately reused; independent resources stay independent; no range membership or source continuity inferred; invalid/foreign snapshot rejected. |
| Owner decision | Confirm M:N, whole-snapshot-only initial scope, explicit reuse across resources, any explicit composition ordering requirement, whether collections are needed now, and cross-document source-reference rules. |
| Authorization | No resource schema, API, migration, or routing work authorized. |

#### D2 — Classification authority

| Field | Recommendation package |
|---|---|
| Status | PROPOSED. |
| Current implementation | `DocumentMetadata.file_type` is file-format metadata. `detect_source_type()` categorizes transport as file/URL/S3. Neither represents educational role. No classifier, classification provenance record, or resource-type field exists. |
| Gap | No distinction between an authoritative owner/upstream assertion and an automated candidate; no decision, authority, vocabulary, conflict, or acceptance history. |
| Recommendation | Version classification decisions independently of source-content and resource-composition revisions. Trusted explicit/upstream assertions may be authoritative under a defined trust policy. Automated results remain versioned candidates until an authorized actor accepts them. Preserve conflict rather than last-write-wins. |
| Alternatives | Explicit-only (slower, simple); trusted upstream plus owner override (usable where trust is clear); auto-authoritative classifier (rejected because it silently grants authority); hybrid candidate/acceptance model (recommended). |
| Invariants | Never infer authority from extension, filename, title, page count, TOC, heading/layout, or parser success. Preserve value, authority, decision ID, actor/system, timestamp, vocabulary version, classifier/version, run ID, evidence, confidence when available, uncertainty, and conflict history. No closed local enum is proposed. |
| Impact | Classification decision persistence/API, vocabulary extension policy, acceptance/override UI or endpoint, and an explicit D3 trigger contract. No source snapshot or resource membership is rewritten by reclassification. |
| Security | Only authenticated, authorized owner/upstream roles may assert, accept, override, or resolve conflicts; preserve identity and provenance of each action. |
| Acceptance | Explicit/upstream authority preserved; automation remains candidate; accept/reject/override is attributed; conflicts remain unresolved; reclassification appends history without changing prior source/resource revisions; vocabulary can extend without code enum expansion. |
| Owner decision | Trusted sources; accepting/override roles; vocabulary governance; conflict process; auto-trigger behavior; and classification decision's resource/revision association. |
| Authorization | No classifier, data model, endpoint, or migration authorized. |

#### D3 — Optional Book projection

| Field | Recommendation package |
|---|---|
| Status | PROPOSED. |
| Current implementation | `DocumentPersister._persist_outputs()` creates a `BookProcess` for every operationally complete candidate. The `BookProcessPoller` invokes `BookPipeline.run()`, which assembles and assesses a Book. `pipeline.document.structure.attach_book()` and `pipeline.pagewise.attach.attach_completed_units()` also call `BookAssembler` directly. `DocumentProcessingRunArtifactRow` permits a null Book tuple. Agent enqueue requires an exact Book revision, StudyPlan version, run, and READY `BookReadinessAssessment`; `_enqueue_agents_only()` refuses missing/unready Books. |
| Gap | Completion currently implies Book work on the primary persister path; pagewise attachment is also Book-specific. Source processing completion, Book projection, and downstream Book/agent eligibility are not yet independently routed across all paths. |
| Recommendation | Complete and preserve source snapshots independently. Queue a published Book projection only from accepted authoritative Book classification if the owner chooses that default, or an explicit authorized request. Unknown/conflicting/non-Book classifications do not auto-enqueue. An explicit diagnostic projection may be provisional only; it cannot publish or enqueue agents. Book failure does not invalidate source processing. |
| Alternatives | Book mandatory (rejected); classification-only trigger; explicit-request-only; optional derived projection with the two recommended triggers (recommended, with auto-trigger default awaiting owner). |
| Invariants | Book is a projection, not resource identity. No projection does not mean source failure. Projection existence alone is not downstream eligibility. Agent consumers continue requiring exact current Book/StudyPlan/readiness tuple. |
| Impact | `DocumentPersister`, BookProcess repository/poller, `BookPipeline`, direct `attach_book`, pagewise attachment, run artifact selection, run publication, agent enqueue/execution, process API options, and downstream response semantics. |
| Security | Explicit request requires authorization for the source and Book operation. Provisional output cannot bypass exact readiness and current-run checks. |
| Acceptance | Complete source run with no Book; accepted Book trigger; explicit request; no automatic Book for non-Book/unknown/conflict; projection failure leaves source snapshot published; provisional output cannot enqueue agents; current exact readiness remains required for agents. |
| Owner decision | Accepted Book auto-trigger default; explicit request role/route; unknown/non-Book/conflict default (recommend no Book); diagnostic/provisional retention and publication; source-run publication after projection failure. |
| Authorization | No queue/routing/API/worker changes authorized. |

#### D4 — Resource-neutral StudyPlan attachments

| Field | Recommendation package |
|---|---|
| Status | PROPOSED; deliberately limited to the minimum resource-neutral StudyPlan change. |
| Current implementation | `StudyPlan` has ordered Lessons, each with a `unit_id`; `StudyPlanRow.document_id` is its compatibility owner/current-plan key. The API returns plan/lesson/milestone/checkpoint data but no materials/status. Exact `CanonicalSourceSnapshot` and `BookRevision` identities already exist. Canonical source nodes support typed Notes, Paragraphs, Exercises, Figures, and other content. No attachment relation or teacher-authored resource API exists. |
| Gap | A LearningUnit/plan occurrence cannot attach multiple exact source/Book materials; current response presents no associated study materials. The current material path is not a Book-neutral attachment relation. |
| Recommendation | Retain StudyPlan, LearningUnit, and the existing plan Lesson association. Add a minimal immutable StudyMaterialAttachment per StudyPlanVersion and LearningUnit occurrence. Pin either an exact source snapshot, or an exact BookRevision plus stable Book structure/content key. Support whole references and only stable selected identities. Reuse CanonicalDocument typed content/snapshots for teacher notes; do not add a new teacher-content subsystem. |
| Alternatives | Keep Book-only material (fails scope); add a new plan/course owner and full resource framework (unnecessary for initial slice); arbitrary metadata payloads (weak integrity, rejected); reuse existing document snapshots/Book revisions with an attachment row (recommended). |
| Invariants | Multiple attachments per LearningUnit; material reused across LearningUnits; target revision never changes silently; attachment changes create a new StudyPlanVersion; exact-node selectors must exist in the exact snapshot; Book selectors must resolve inside the exact BookRevision; current document-keyed API remains initially; Book readiness remains Book-specific; no generic readiness/LMS/media/external-resource framework. |
| Impact | Attachment row/FKs, `StudyPlan`/Lesson domain serialization, attachment-aware semantic fingerprint, existing StudyPlan response, source-target access checks, and preservation of old plan/attachment rows. `DocumentRepository.delete_document_cascade()` removes plan history but has no current caller; it must not become a reprocessing path. |
| Security | Check access for every attachment target, not only the plan's `doc_id`. Initial policy: target document owner matches plan anchor owner; deny unknown or cross-owner targets absent an explicit existing grant. Do not infer access from BookShelf/course membership. |
| Acceptance | All ten acceptance criteria in D4 §15; additionally verify exact snapshot/Book revision selectors, reused material, owner denial, and historical attachment retrieval. No generalized readiness test or table. |
| Owner decision | Multi-resource plans; multiple attachments and reuse; initial supported types/selectors; teacher-note reuse; attachment/version rules; current-pointer status presentation; order/role need; same-owner access; document-key compatibility anchor. |
| Authorization | Documentation/specification only. No model, API, ORM, migration, teacher authoring, or Book behavior change authorized. |

#### D5 — PART semantics

| Field | Recommendation package |
|---|---|
| Status | PROPOSED; P2-05 remains BLOCKED. |
| Current implementation | PART is in `BookStructureType`; `_TYPE_DEPTH[PART]` is zero; `_plan_heading_candidates()` asserts accepted candidates have numeric `reliable_level`; `BookStructureNode` permits generic children; `BookRevision.validate_revision_contract()` has no parent/child matrix. The strict xfail reproduces the exact-TOC PART failure. |
| Gap | Semantic PART is incorrectly routed through numeric heading-depth state, and the domain accepts unsupported parent/child combinations. |
| Recommendation | Non-nested PART under BOOK, with CHAPTER children; direct BOOK chapters remain valid. Mixed direct chapters and PARTs only with source evidence. Direct PART content only via explicit typed source-backed reference. Childless candidate remains unresolved/degraded, not a valid content-bearing group. |
| Alternatives | Nested PARTs (defer); all content directly under PART by proximity (reject); non-nested PART with evidence-backed Chapter/direct content (recommend). |
| Invariants | PART never requires or receives fabricated numeric depth; sibling order follows source/TOC evidence; non-Book material never gets PART; empty/unresolved PART is not promoted into valid hierarchy. |
| Impact | `BookAssembler` candidate/parent planning, `BookRevision` domain validation, focused tests. Existing table has type/parent/order, so no migration is expected unless approved behavior proves otherwise. |
| Security | Source references and direct content must be in the exact BookRevision manifest and use valid source lineage; no cross-revision references. |
| Acceptance | Exact-TOC PART without numeric level; supported Chapter child; no-PART direct Book Chapter; sibling order; mixed direct/PART only with evidence; explicit direct content; empty candidate unresolved; conflicting parentage unresolved; strict xfail retained until authorized fix passes. |
| Owner decision | Non-nested; direct-content allowance; minimum valid child cardinality; mixed BOOK→CHAPTER and BOOK→PART. |
| Authorization | No assembler/model/test change authorized; strict xfail remains strict. |

#### D6 — Independent P2-05/P2-12 authorization

| Field | Recommendation package |
|---|---|
| Status | PROPOSED authorization decision; neither fix is authorized. |
| Current implementation | P2-05 has the strict xfail. P2-12 has preflight and domain checks but no distinct post-candidate reconciliation pass. Both findings are single-document Book-boundary work. |
| Gap | P2-05 cannot materialize exact-TOC PART without numeric level. P2-12 does not separately reconcile complete source occurrences, content lineage, owners, dispositions, standalone/unresolved coverage, and mapping cardinality after candidates. |
| Recommendation | Authorize separately. P2-05: semantic parent resolution and hierarchy validation only. P2-12: pre-dedup source occurrence checks plus a distinct post-candidate reconciliation using existing report/disposition structures where sufficient. |
| Alternatives | Bundle both into broad refactor (reject); wait for D1–D4 (unnecessary); separately authorize exact scopes (recommend). |
| Invariants | Preserve strict xfail until authorized production correction and passing tests; unresolved mappings never become authoritative to satisfy cardinality; no new schema unless required by approved acceptance. |
| Impact | Exact files/symbols and regression populations are in architecture §15. D1–D4 are not prerequisites; no generic resource code is in either scope. |
| Security | Validate foreign/unknown source and structure references; do not permit cross-revision lineage. |
| Acceptance | P2-05 and P2-12 acceptance matrices in validation plan §8.6; run independently and preserve all existing negative tests. |
| Owner decision | Explicitly authorize either, both, or neither by exact source/test scope; one authorization does not imply the other. |
| Authorization | Documentation only; both remain BLOCKED. |

### 16.2 Consolidated entity and relationship model

The diagram distinguishes current identities from proposed concepts. Dashed resource entities and membership are not present in the repository. D4 deliberately targets existing immutable snapshots and Book revisions and does not require the D1 resource tables first.

```mermaid
flowchart LR
    CD[CanonicalDocument identity<br/>existing] --> RUN[DocumentProcessingRun<br/>existing, per document]
    RUN --> SNAP[CanonicalSourceSnapshot<br/>immutable exact source version]
    RUN -. optional projection .-> BR[BookRevision<br/>immutable Book projection]

    LR[LearningResource<br/>conceptual, proposed] --> RR[ResourceRevision<br/>immutable composition, proposed]
    RR --> MEM[Resource-document membership<br/>exact snapshot/run, proposed]
    MEM --> SNAP
    COLLECTION[Collection<br/>deferred, independent grouping] -. groups, never merges .-> LR

    SP[StudyPlanVersion<br/>existing document-keyed version] --> OCC[Ordered plan occurrence<br/>existing Lesson + unit_id]
    OCC --> LU[LearningUnitIdentity<br/>existing, document-scoped]
    OCC --> ATT[StudyMaterialAttachment<br/>proposed immutable relation]
    ATT -->|whole source / exact node| SNAP
    ATT -->|whole Book / stable structure or content key| BR

    CLASS[Classification decision/candidate<br/>proposed, independently versioned] -. classifies, never rewrites .-> LR
    CLASS -. may request only by D3 policy .-> BR
```

**Relationship rules:** LearningResource is not CanonicalDocument, Book, or StudyPlan. ResourceRevision membership is not StudyMaterialAttachment selection. StudyPlan ordering is the existing ordered plan occurrence sequence; resource membership does not define that order. BookRevision remains a projection, while a Book attachment pins that exact projection only when Book-specific structure/content is selected. Teacher notes initially use a normal owned canonical source document/snapshot, not a new teacher resource class.

### 16.3 Lifecycle diagrams

```mermaid
flowchart TD
    INPUT[Source input] --> PROC[DocumentProcessingRun]
    PROC --> SOURCE[Persist immutable canonical snapshot]
    SOURCE --> COMPLETE[Publish source-processing result independently]
    SOURCE --> CL[Classification state]
    CL -->|automated output| CAND[Versioned candidate with evidence]
    CAND -->|authorized accept| AUTH[Authoritative classification decision]
    AUTH --> POLICY{D3 policy: accepted Book auto-trigger?}
    POLICY -->|yes| BOOKQ[Queue Book projection]
    POLICY -->|no| SOURCEONLY[No automatic Book projection]
    REQUEST[Authorized explicit Book request] --> BOOKQ
    CL -->|unknown, conflict, non-Book| SOURCEONLY
    BOOKQ --> ASSEMBLE[BookAssembler / BookPipeline]
    ASSEMBLE --> OUTCOME{Projection outcome}
    OUTCOME -->|published and exact READY assessment| AGENT[Book-specific agent eligibility check]
    OUTCOME -->|failed, provisional, degraded, or blocked| NOAGENT[No agent eligibility from projection alone]
    SOURCE --> ATTACH[May be attached to a StudyPlan by exact snapshot]
```

```mermaid
flowchart TD
    PLAN[StudyPlan vN<br/>existing document-keyed anchor] --> UNITS[Ordered Lessons / LearningUnits]
    UNITS --> ATTACH[Add ordered StudyMaterialAttachment]
    ATTACH --> TARGET{Exact target type}
    TARGET --> SNAP[CanonicalSourceSnapshot ID]
    TARGET --> BOOK[BookRevision ID]
    SNAP --> SELECT{Selection}
    BOOK --> SELECT
    SELECT --> WHOLE[Whole target]
    SELECT --> NODE[Exact canonical node UUID in snapshot]
    SELECT --> KEY[Stable structure/content key in BookRevision]
    WHOLE --> VALIDATE[Validate target, selector, and owner access]
    NODE --> VALIDATE
    KEY --> VALIDATE
    VALIDATE -->|valid| FINGERPRINT[Include attachment in semantic fingerprint]
    FINGERPRINT --> NEW[Append/reuse immutable StudyPlanVersion]
    NEW --> CURRENT[Current run artifact selects exact version]
    REPROCESS[Source reprocessing creates new snapshot] --> OLD[Old attachment remains pinned]
    EDIT[Attachment or teacher-note edit] --> NEXT[Create new StudyPlanVersion]
```

### 16.4 Repository impact inventory

| Decision | Current paths/symbols to account for | Change boundary after approval |
|---|---|---|
| D1 | `models/document.py:CanonicalDocument,DocumentEnvelope`; `core/source_identity.py:document_id_for_path`; persistence `models/processing_run.py:DocumentProcessingRunRow,CanonicalSourceSnapshotRow`; `models/book.py:BookRow,BookShelfRow,BookShelfDocumentRow`; `models/book_revision.py:BookRevisionManifest`; `repositories/document.py:stage_source_snapshot`; `repositories/book.py:propagate_shelf_links`; document APIs keyed by `doc_id`. | New resource/revision/membership persistence and resource-facing APIs only after cardinality and migration authorization. Do not repurpose the envelope or shelf. |
| D2 | `models/document.py:DocumentMetadata.file_type`; `core/source_identity.py:detect_source_type`; `CanonicalDocumentRow.source_type`; run `provenance_json`; current callers in document and process repositories. | Add provenance-bearing classification decision/candidate independently of source snapshots. Keep vocabulary open and D3 trigger separate. |
| D3 | `services/document_persister.py:_persist_outputs`; `infrastructure/persistence/repositories/book_process.py`; `poller.py:BookProcessPoller`; `pipeline/book_pipeline.py:BookPipeline.run`; `pipeline/document/runner.py`; `pipeline/document/structure.py:attach_book`; `pipeline/pagewise/attach.py:attach_completed_units`; `services/book_studyplan_integrity.py`; `models/processing_run.py:DocumentProcessingRunArtifactRow`; `repositories/agent_process.py`; `api/routes/documents_write.py:_enqueue_agents_only`; AgentProcessPoller/AgentPipeline. | Add explicit projection decision at all automatic/direct paths; preserve source publication; ensure provisional/failed projection does not enqueue agents. |
| D4 | `models/sequence.py:StudyPlan,Lesson`; `models/learning_unit.py:LearningUnit,LearningUnitIdentity,NodeRef`; `models/book.py:BookRevision`; persistence `models/sequence.py:StudyPlanRow,LessonRow`; `models/processing_run.py:CanonicalSourceSnapshotRow,DocumentProcessingRunArtifactRow`; `repositories/sequence.py:_semantic_fingerprint,StudyPlanRepository`; `repositories/document.py:delete_document_cascade`; `api/schemas.py:StudyPlanResponse,LessonResponse`; `api/routes/documents_read.py:view_study_plan`; `api/routes/documents_common.py:authorize_persisted_document_owner`. | Add minimal attachment persistence/response and owner/selector checks; preserve current `doc_id` anchor and Book plans; retain history. No general resource API/readiness/authoring framework. |
| D5 | `stages/book_assembler/assembler.py:_TYPE_DEPTH,_plan_heading_candidates,_analyze_heading,_draft_depth`; `models/book.py:BookStructureNode,BookRevision.validate_revision_contract`; tests `test_book_structure_phase2.py`, `test_book_domain_models.py`, `test_book_assembler_boundaries.py`. | Semantic PART parent planning and type validation plus focused tests; no arbitrary depth or migration presumed. |
| D6 | P2-05 paths above; P2-12 `BookAssembler.assemble,_ordered_nodes,_collect,_preflight_source_inventory`, `BookSourceDisposition`, `BookValidationReport`, `validate_book_revision_readiness`, structural/domain/readiness tests. | Separate implementation branches/scopes and separate test reports; no shared generic-resource changes. |

### 16.5 Migration and rollout implications

| Decision | Migration/backfill/rollout implications | Current authorization |
|---|---|---|
| D1 | Add stable resource identity, immutable resource revision, and composite membership rows referencing exact existing snapshot/run/document tuples. Backfill legacy documents only if owner approves a deterministic mapping; never infer shared resources or collections from shelves/envelopes. Add owner/access semantics and API lookup before enabling multi-document consumers. | Not authorized. |
| D2 | Add append-only candidate/decision history with vocabulary version, authority, actor, timestamps, evidence, classifier/run provenance. Existing file/source types must not be reinterpreted as educational classifications. | Not authorized. |
| D3 | Change enqueue/attach decisions consistently across persister, direct/pagewise paths, and pollers; retain exact source artifact selection even when Book columns are null. Roll out with source-only completion and consumer refusal tests before enabling automatic accepted-Book triggers. | Not authorized. |
| D4 | Add immutable attachment rows and target-specific FKs to existing StudyPlan version/plan occurrence and exact source snapshot or Book revision; add attachment-aware fingerprints and response fields. Do not fabricate attachments for legacy plans. Prevent use of `delete_document_cascade()` for reprocessing while history is required; any hard purge policy is a separate owner decision. | Not authorized. |
| D5 | Existing Book structure rows already hold revision, parent, type, and order; domain validation should be sufficient for the recommended initial invariant. Add a migration only if an approved DB-level constraint is proven necessary. | Not authorized. |
| D6 | No migration is expected for either proposed application-level correction. P2-12 may persist diagnostics in current JSON/report fields; new persistence requires separate evidence and approval. Run each focused suite independently. | Both blocked; neither authorized. |

**Dependency and rollout order:** D2 authority must be decided before D3 can use accepted Book classification as an automatic trigger. D1 is required before a resource revision can contain multiple documents or a multi-document Book projection is designed, but D3 can first route a single document snapshot. D4 can attach existing exact snapshots/Book revisions without waiting for D1's new resource tables, and D3 routing does not determine whether an existing snapshot can be attached. D5 is Book-only. D6 P2-05 and P2-12 are independently actionable inside the existing single-document Book boundary and do not depend on D1–D4.

### 16.6 Adversarial acceptance matrix and cross-decision consistency

Detailed test IDs and oracles are in `docs/chatgpt/validation/book-creation-validation-plan.md` §§8.6–8.8. The required adversarial groups are:

- **D1:** one resource/multiple snapshots; one snapshot explicitly reused; membership revision changes; reprocessing old member; independent resources in a future collection; no inferred order/continuity; foreign or stale snapshot rejection.
- **D2:** trusted assertion, untrusted source, automation candidate not accepted, authorized acceptance/override, conflicting authoritative claims, vocabulary extension, reclassification with preserved history.
- **D3:** complete source run/no Book; accepted Book trigger; explicit request; unknown/conflicting/non-Book no-auto route; direct and pagewise path consistency; projection failure after successful source snapshot; provisional/degraded output cannot enqueue agents; exact readiness remains required.
- **D4:** no-Book plan; mixed Book section and teacher note; multiple non-Book attachments; same material reused across LearningUnits; Book section key and source node selection exactness; owner mismatch denial; reprocess/edit retains old target; old Book-based plan retrieval; no new generalized readiness or LMS behavior.
- **D5:** PART without numeric level; BOOK→PART→CHAPTER; direct BOOK chapter; evidence-backed mixed siblings; direct typed content; empty/ambiguous PART unresolved; disagreement; non-Book title mentioning “Part”.
- **D6:** run P2-05 test population alone and P2-12 population alone; strict xfail only transitions after the corresponding authorized fix passes; standalone, unsupported, unresolved, duplicate, overlap, orphan, foreign, and deterministic replay cases remain covered.

| Cross-decision check | Result/recommendation |
|---|---|
| D1 identities support D4 attachments | Yes: D4 pins existing exact source snapshots/Book revisions first; later D1 resource revisions may be added without conflating them. |
| D2 classification does not silently force D3 | Yes: automated candidates never trigger projection; only accepted authority plus the owner-selected trigger policy can do so. |
| D3 projection does not control D4 attachability | Yes: an exact source snapshot can be attached without a Book projection; a Book selector requires the exact BookRevision. |
| D4 LearningUnits avoid Book hierarchy | Yes: the existing ordered StudyPlan occurrence references a LearningUnit; attachment has no BookLesson parent identity. |
| D5 is isolated from non-Book processing | Yes: PART exists only inside Book projection; no non-Book routing or StudyPlan rule depends on it. |
| D6 is independent | Yes: neither Book-local fix requires D1–D4. |
| Reprocessing preserves history | Yes by snapshot, resource-revision, Book-revision, StudyPlan-version, and attachment pinning; however, document deletion cascade must not be used for reprocessing. |
| Access is enforced | Must validate every member and attachment target; initial D4 permits same-owner only and does not treat shelf/course membership as access. |
| Existing Book StudyPlans remain valid | Yes: keep `document_id`, plan versions, LearningUnit IDs, and BookReadinessAssessment tuple; add no required attachment to legacy plans. |
| Lifecycle boundaries stay distinct | Yes: document processing/source snapshot, classification, optional Book projection, StudyPlan/attachment integrity, and Book-specific readiness are separately versioned; no general readiness service is added. |

### 16.7 Owner decision register

| ID | Proposed default | Owner confirmation required | Implementation authorization |
|---|---|---|---|
| D1 | M:N explicit resource-revision-to-snapshot membership; whole snapshots initially; defer collections and source ranges. | Cardinality, shared snapshots, membership scope/order, and collection need. | No. |
| D2 | Trusted assertions authoritative under policy; automation remains candidate; append-only decisions and open vocabulary. | Trusted sources, role permissions, vocabulary/conflict process, classification trigger association. | No. |
| D3 | Optional Book; accepted Book classification may trigger by policy; explicit request; unknown/conflict/non-Book no automatic Book; source run independent. | Auto-trigger default, request authorization, provisional policy, failure/publication behavior. | No. |
| D4 | Minimal attachment row to existing exact source snapshot or BookRevision selector; keep current plan anchor/API; same-owner access; reuse canonical teacher-note content. | Supported selectors/types, cross-resource plan, teacher-note path, versioning, status display, order/role, access and owner anchor. | No. |
| D5 | Non-nested PART, Chapter children, evidence-based direct Book chapters and mixed siblings; explicit typed direct content only; childless unresolved. | Nested/direct policy, minimum cardinality, mixed sibling support. | No. |
| D6 | Separate P2-05 and P2-12 work packages. | Explicitly authorize P2-05, P2-12, both, or neither, each by exact files/tests. | Neither authorized. |

### 16.8 Validation status

This document records approved contracts separately from runtime qualification. The Phase 2 result of 70 passed/1 strict xfailed and the D1–D6 recommendation checkpoint are historical; current P2 and Phase 3 implementation evidence is recorded in validation §§9.10–9.11. The configured full suite retains the documented `a2_p06` render-pin baseline failure, and overall B1–B6 remains unqualified.

## Final owner decisions — D1–D6 (2026-12-02)

**Authority:** These are the owner's decisions after review of Luna's proposals. They supersede conflicting proposals and open confirmation questions. D1–D5 are architectural approvals, not proof of implementation. D6 authorizes only P2-05 and P2-12 within their separate scopes.

### D1 — Resource identity and membership: APPROVED

Keep LearningResource, ResourceRevision, source document, DocumentProcessingRun, canonical source snapshot, and optional BookRevision as distinct identities. Use explicit many-to-many membership from ResourceRevision to exact source snapshots. Every membership pins the exact document, run, and snapshot; never resolve through a mutable latest pointer. A snapshot may be reused by multiple resource revisions. Membership changes create a new ResourceRevision and do not rewrite history.

Initial membership is whole-snapshot only. Defer source-range membership and collections. If composition is genuinely ordered, membership carries explicit order; otherwise do not manufacture order. Never infer order from insertion time or IDs. Membership alone implies neither semantic continuity, Book structure, ownership transfer, nor learner sequence. This is a target contract, not a claim that these entities/tables already exist.

### D2 — Classification authority: APPROVED

An explicit classification by the resource owner is authoritative. An upstream assertion is authoritative only if that source is explicitly trusted under an owner-approved policy. No provider is trusted merely because it supplies metadata. Automated classification remains a versioned candidate until accepted by an authorized actor.

Preserve source/classifier identity and version, actor/role, evidence, confidence where available, vocabulary identity/version, conflicts, and history. Do not infer educational kind from extension, MIME type, page count, TOC, headings, or exercises. Do not resolve competing authoritative claims with last-write-wins. Reclassification appends a decision and preserves earlier history. Do not introduce a closed local resource-type enum in this initial scope.

### D3 — Optional Book projection: APPROVED

Source ingestion, extraction, canonicalization, source-fidelity validation, and immutable snapshot publication are independent of Book assembly. Trigger a Book projection only from accepted authoritative BOOK classification or an explicit request by an authorized actor. Unknown, candidate-only, conflicting, and accepted non-Book classifications do not auto-trigger Book work. An explicit request does not make classification authoritative or bypass Book validation/readiness.

Book assembly failure does not invalidate a successful source run or its valid canonical snapshot. Record projection failure/degraded state separately. Provisional, degraded, or structurally invalid Books cannot authorize downstream agents. Consumers pin the exact BookRevision and require the existing Book-specific readiness/eligibility result for the exact context.

One policy must cover every entry point: DocumentPersister._persist_outputs(), BookProcessPoller/BookPipeline, direct structure.attach_book(), pagewise attach_completed_units(), run-artifact publication, and downstream agent enqueue. No direct/pagewise bypass is permitted.

### D4 — Minimal resource-neutral StudyPlan: APPROVED

The initial contract is deliberately small:
- StudyPlan: title, description, status, ordered LearningUnits.
- LearningUnit: title, description, explicit sequence, attached materials.
- StudyMaterialAttachment: exact target identity, whole-target reference or stable selection only where existing source identity supports it, and explicit order within its LearningUnit.

A unit may have multiple attachments; a material may be reused across units. Materials may include a Book, supported Book section/excerpt, PDF/document, teacher notes, worksheet, or image/diagram. Teacher notes use the existing canonical document/snapshot ingestion path. Create a separate teacher-authored resource abstraction only if repository evidence proves the existing path cannot provide identity, revision, provenance, and access; stop for owner approval before expanding.

Attachments pin an immutable source snapshot or exact BookRevision; never follow a mutable latest pointer. Reprocessing/editing cannot silently redirect historical attachments. Retain document_id as the initial API/provenance anchor, not as the identity of every attachment. Initial access is same-owner only. Whole-target references are the default; stable existing source keys may be used only where durable and verifiable. Do not create a generalized selector language or role taxonomy.

Learner-facing presentation is StudyPlan title/description, ordered LearningUnits with title/description, and attached materials. A read-only status may be derived from the current published run/artifact pointer; do not create a second mutable publication lifecycle. Attachment target, pinned revision, selection, and order must participate in semantic version/fingerprint identity when attachments are implemented. Preserve existing Book-based plans.

Explicitly out of scope: generalized LMS, enrollment, progress tracking, adaptive learning, objectives/competency/mastery, activity/assessment frameworks, AI sequencing, generalized teacher authoring, external-resource/media-library frameworks, generalized readiness, and ResourceReady. BookReadinessAssessment remains Book-specific. D4 architecture approval does not authorize production implementation or migrations.

### D5 — PART semantics: APPROVED

PART is a semantic type, not numeric heading depth. Initially PART is a non-nested direct child of BOOK and has one or more CHAPTER children. Direct BOOK→CHAPTER remains valid. Mixed direct BOOK chapters and BOOK parts are allowed only when source/TOC evidence supports that grouping. A childless PART candidate remains unresolved/degraded and is not materialized as a valid PART. Direct content references under PART are not permitted initially; do not add a direct-content exception or new content-reference mechanism to solve P2-05.

### D6 — P2-05 and P2-12: BOTH AUTHORIZED INDEPENDENTLY

**P2-05 — semantic PART candidate/parent planning.** Authorized files:
- src/learning_platform/stages/book_assembler/assembler.py: _TYPE_DEPTH, _HeadingAnalysis, _plan_heading_candidates, _analyze_heading, and narrowly necessary PART parent planning.
- src/learning_platform/models/book.py: BookRevision.validate_revision_contract() and focused hierarchy validation if needed.
- Focused tests in tests/unit/test_book_structure_phase2.py, tests/unit/test_book_domain_models.py, and directly relevant boundary tests.

Acceptance: exact-TOC/source-backed PART accepted without numeric level; no artificial depth; no assertion because valid PART lacks reliable_level; PART is non-nested BOOK child with at least one CHAPTER; direct BOOK chapters remain valid; mixed siblings require evidence; childless PART remains unresolved/degraded; no direct PART content. Preserve the strict xfail's no-numeric-level oracle. Its valid PART fixture must include a supported CHAPTER; add a separate childless-PART unresolved test. Do not weaken/remove the strict xfail.

**P2-12 — post-candidate source reconciliation.** Authorized files:
- assembler.py: assemble(), _ordered_nodes()/_collect(), _preflight_source_inventory(), and a distinct reconciliation pass after candidate analysis and before publication.
- book.py: BookSourceDisposition, BookRevision.validate_revision_contract(), BookValidationReport.
- book_revision_readiness.py only if findings must flow into existing readiness.
- Focused source-coverage/domain/readiness tests, independent of P2-05.

Acceptance: inspect original source occurrences before UUID deduplication; distinguish valid aliases/shared references from conflicting duplicate identities; reconcile source inventory, dispositions, content lineage, structural owners, standalone/unresolved content, and LearningUnit mappings; detect missing, duplicate, overlapping, orphaned, invalid, and unexplained assignments; preserve legitimate standalone content without manufacturing hierarchy; unresolved mappings never become authoritative through order/proximity; prefer existing report/disposition persistence. No new table or migration without returning for owner approval.

### Approval versus implementation

D1–D5 are approved architecture, not proof of implementation. D1–D4 production changes remain unauthorized under this package. D5 production correction was authorized and is verified under P2-05. D6 authorized P2-05 and P2-12 independently; both are implemented and verified in validation §9.10. Phase 3 was subsequently authorized on 2026-12-02 and is implemented/verified in validation §§9.11–9.12. Phase 4 was approved to start after commit `0747516`; the kickoff and incomplete inventory are recorded in validation §9.13. Phase 5 is complete within its authorized inventory in validation §9.18; Phases 6–7 remain pending or not fully qualified, with tests and evidence scoped independently.

## 17. Phase 3 content and asset implementation result — 2026-12-02

Phase 3 preserves the existing canonical-to-Book boundary without adding persistence tables or public endpoints. The complete canonical discriminator mapping is recorded in `docs/chatgpt/implementation/book-creation-remediation-plan.md` under the Phase 3 live inventory. Supported semantic payloads remain typed through the normalized `BookContentBlock.payload` JSON path; `WorkedExample` is now an explicit canonical discriminator mapped to `WorkedExampleContent`, not inferred from callout text. Unsupported named types and future unknown discriminators preserve their original payload and source lineage with validation findings.

Ordered `BookContentRelationship` records represent source-anchored nested content, list continuation, figure-caption, and explicit content-to-figure reference edges. The relationships persist in the existing Book content metadata JSON and are validated for source lineage, target identity, and nested-cycle rejection. Missing explicit relationship targets remain unresolved with an ERROR finding.

Image bytes remain snapshot-scoped in `lp_document_images`. Book figure payloads carry `sha256:<digest>`, the figure source node, and the exact `source_snapshot_id`; no bytes or arbitrary `image_uri` are copied into Book JSON. The primary Book pipeline and both pagewise attach paths pass the inventory from the exact hydrated snapshot. Corrupt bytes are detected through the existing Pillow decoder; missing/unverified/corrupt states feed readiness. `DocumentImageRepository.resolve_book_asset()` requires exact document/snapshot/node/digest and callers must authorize the document owner before access. No migration, dependency, public route, or storage table was added.

Phase 3 scope tests, the full configured suite result, skipped optional PDF test, and residual baseline status are recorded in `docs/chatgpt/validation/book-creation-validation-plan.md` §9.11. The scoped Phase 3 criteria are VERIFIED; this does not close the Phase 4–7 work or overall B1–B6 qualification.

## 18. Phase 4 owner-approved design constraints — 2026-12-02

**Status:** The original P4-01–P4-07 implementation and scoped qualification were recorded under validation §9.16 and committed/pushed as `a6975bec67dd7d1d797445de80ffb84d7a129c2b` on `feat/book-redesign`, parent `0747516dac7fd5dea89b247dfa3273403af7b049`. The subsequent A6975BE adversarial review reopened P4-06/P4-07; remediation and guarded LP015 SQLite/PostgreSQL qualification are now verified in validation §9.17. Phase 4 is complete within its scoped inventory. No production/shared migration or deployment occurred. Any additional schema migration or broad public API change requires separate explicit approval.

No `docs/dev/architecture.md` exists in this project. This document remains the current canonical Book architecture reference; Phase 4 decisions and implementation evidence must also be reconciled in the live plan and validation record.

### 18.1 Revision-owned semantic relationships

The immutable `BookRevision` owns a finite, typed set of objective, concept, and prerequisite relationship edges. Edges reference existing LearningUnit logical identities and Concept semantic identities; they never create or own LearningUnits or Concepts. Each edge records source evidence, derivation provenance, confidence where available, and an explicit resolution state. Accepted, inferred, and unresolved edges remain distinct; inferred/unresolved relationships never authorize downstream eligibility. Domain and repository validation check endpoint presence, type compatibility, source-evidence membership, exact revision ownership, and prerequisite cycles. Prerequisite direction and meaning must be explicit; document order, section order, proximity, or a numbering sequence alone cannot establish prerequisites.

The approved finite relationship contract, implemented under P4-06, is:

| Type | Direction and meaning | Required target identity |
|---|---|---|
| `SUPPORTS_OBJECTIVE` | A Book structure/content target supports an objective evidenced for a LearningUnit. | Existing LearningUnit logical identity; retain the exact objective text/annotation and source evidence in the edge evidence. No standalone Objective entity is introduced. |
| `COVERS_CONCEPT` | A Book structure/content target covers an existing Concept. | Existing Concept semantic identity. |
| `LEARNING_UNIT_PREREQUISITE_OF` | The prerequisite LearningUnit points to the dependent LearningUnit. | Existing LearningUnit logical identities at both endpoints. Normalize the existing dependent-side `prerequisite_ids` declaration to this explicit direction. |
| `CONCEPT_PREREQUISITE_OF` | The prerequisite Concept points to the dependent Concept. | Existing Concept semantic identities at both endpoints. Normalize the existing ConceptRelationship `PREREQUISITE` convention (`source` depends on `target`) to this direction. |

The finite type and endpoint matrix is an internal domain contract, not a new public API. `BookRevision` validation rejects incompatible endpoint combinations, missing accepted endpoints, evidence outside the canonical source inventory, and cycles in prerequisite subgraphs. Missing or ambiguous targets remain explicit unresolved edges and diagnostics rather than fabricated links.

### 18.2 Identity and persistence assessment

LearningUnit references use the existing logical identity (`lp_learning_unit_identity.id`), never an immutable run-version row ID. Concept domain IDs are represented by `Concept.semantic_id`; the relationship domain retains that semantic ID, while persistence pins the exact `ConceptRow.id` storage version and its producing `processing_run_id`. `ConceptRow` already has a unique `(id, processing_run_id)` key, so each Concept endpoint can use a composite FK to the exact row/run pair. The edge must not resolve a semantic ID against another run during hydration. No global Concept identity table or parallel identity registry is authorized.

The additive LP014 migration adds a finite typed `lp_book_semantic_relationship` table with `book_id`, `source_document_id`, `book_revision_id`, and `processing_run_id`; a finite `relationship_type`; explicit resolution status; confidence; evidence JSON; derivation-provenance JSON; and typed logical endpoints. Logical IDs/keys remain distinct from nullable endpoint FK columns: `book_target_key` retains a missing revision-local key while structure/content FKs bind only when the exact target exists; LearningUnit semantic IDs remain separate from stable identity FKs; Concept semantic IDs and version digests remain separate from exact `ConceptRow.id` storage FKs. Accepted/inferred edges require all compatible endpoint FKs; unresolved edges may retain candidate IDs/keys with missing FK columns and cannot authorize downstream use. Composite FKs prove: (a) `(book_revision_id, book_id)` belongs to one exact revision; (b) `(source_document_id, book_id)` is the Book's document; (c) `(source_document_id, processing_run_id)` is that document's run; (d) structure/content row IDs belong to `book_revision_id`; (e) LearningUnit identity FKs belong to `source_document_id`; and (f) each Concept storage row ID belongs to the edge's exact `processing_run_id`. Repository validation checks that every nonnull FK corresponds to the retained logical ID/key and exact version digest. Database `CHECK` constraints enforce the finite relationship-type endpoint matrix; repository/domain validation rejects missing accepted endpoints, evidence outside the canonical source inventory, duplicate edges, and prerequisite cycles.

Revision reuse is permitted only when both relationship digests match. `semantic_relationship_digest` hashes semantic edge identity, relation type, semantic endpoints, canonical Concept-version payload digests, evidence, derivation provenance, confidence, and resolution status; it excludes storage row UUIDs and ProcessingRun IDs that exist only to bind exact persisted versions. `semantic_relationship_binding_digest` hashes the exact Concept storage-row/run bindings and each edge's source ProcessingRun provenance. Both digests are included in the new `revision_fingerprint`; hydration recomputes both. Repeated assembly using the same semantic content and the same exact Concept rows/run may reuse a revision. A different run's Concept storage row produces a different binding digest and therefore a new BookRevision even when the semantic Concept ID is unchanged. The repository must not return an existing revision or copy/reuse its binding digest when the candidate binding differs. This ensures no historical edge is silently rebound to another run.

Add `semantic_relationship_digest`, `semantic_relationship_binding_digest`, and `semantic_relationship_version` to `lp_book_revision`. Canonical semantic serialization uses a versioned JSON envelope, UTF-8, `ensure_ascii=False`, `sort_keys=True`, and compact separators; edge records and evidence records are sorted by canonical semantic keys before serialization. SHA-256 over those bytes is the digest. Binding serialization includes every Concept storage row UUID and exact ProcessingRun ID, plus source-run provenance for each edge. The empty-edge digest is SHA-256 of the version-1 canonical envelope with an empty relationship list; migration initializes existing revisions with that value for both digests and version 0. Hydration recomputes and verifies both digests. Legacy version-0 `revision_fingerprint` values retain their historical algorithm; new version-1 fingerprints include both semantic and binding digests.

LP014 is forward-only and additive; LP001–LP013 are unchanged. Existing revisions receive an empty edge set only—no inferred edge or historical Concept provenance is fabricated. LP014 migration and SQLite/PostgreSQL qualification were completed on dedicated isolated test databases; production/shared migration and deployment remain unauthorized. The owner expanded authorization to remaining Phase 4 requirements on 2026-12-02; P4-02–P4-05 and P4-07 were qualified under §18.4/validation §9.16 and are represented by commit `a6975bec67dd7d1d797445de80ffb84d7a129c2b`. The subsequent A6975BE review requires forward-only LP015 remediation; that schema qualification is tracked separately and is not implied by the historical LP014 result.

### 18.3 Derived navigation and cross-references

Navigation is a deterministic, read-only view derived from one exact resolved `BookRevision`; the persisted structure tree remains the sole source of hierarchy, ordering, and stable identity. No second TOC/navigation persistence model, schema migration, or broad public API redesign is authorized. Each projection is revision-pinned and uses stable structure/content keys, parent key, semantic type, order/depth, available canonical source-node anchors, and available source/page locations. Existing resolved nodes only are authoritative navigation targets; unresolved/rejected candidates remain visible as diagnostics or unresolved entries, never promoted into the TOC.

Displayed numbering is derived only where supported by explicit accepted numbering evidence and the resolved semantic hierarchy. Preserve source numbering as evidence and distinguish it from any generated label. PART remains a semantic grouping type, not a numeric heading depth. Do not synthesize ordinal numbers from source order alone; when no supported numbering semantics exist, the display number is absent rather than guessed.

Source Reference/Link targets are resolved against source-node anchors materialized in the same revision and converted to stable structure/content keys. The projection distinguishes source-authored references from generated parent/navigation links. Missing, unsupported, ambiguous, and cross-revision targets remain explicit unresolved entries with diagnostics; no target may resolve by title, display number, or proximity. The projection must preserve the revision ID, source anchors, source/page locations where available, and enough evidence to explain number/link derivation.

### 18.4 Phase 4 implementation and qualification boundary

The derived navigation view is a read-only typed projection from a hydrated, exact `BookRevision`, with no schema change. The original regressions cover deterministic output, same-revision target existence, title/number changes with stable identity, PART/direct CHAPTER behavior, source/page anchors, source versus generated links, unresolved/ambiguous targets, and cross-revision refusal. P4-02–P4-05 and P4-07 were implemented and qualified in the original Phase 4 tree recorded by commit `a6975bec67dd7d1d797445de80ffb84d7a129c2b` under validation §9.16. The later A6975BE review reopened exact heading-evidence attribution and related Phase 4 contracts; those findings are now addressed and verified under §18.5/validation §9.17. No second TOC table or broad public interface was introduced. Any additional public interface or schema expansion requires separate owner approval. Overall B1–B6 remains unqualified.

### 18.5 A6975BE review remediation — LP015 and versioned evidence

LP015 adds exact source provenance to new `BookRevision` rows: source document, producing ProcessingRun, canonical source-snapshot ID and digest, plus an explicit provenance version. Composite foreign keys bind revision→Book/document, revision→run/document, and revision→snapshot/run/document; semantic-edge rows carry the revision run and are constrained to the exact run recorded on the revision. New assembly requires a typed source-provenance input and verifies the canonical snapshot payload. Save and hydration repeat the persisted identity/digest checks. Pagewise asset hydration can annotate shared Figure models (for example, with decoded dimensions), so assembly now uses a deep copy of the pre-hydration canonical snapshot; enrichment cannot mutate the source payload whose digest the revision records. The revision fingerprint includes the exact source run/snapshot identity and semantic binding digest so a different run cannot silently reuse stale source or Concept bindings.

Legacy revisions remain provenance version 0 with null source identities; historical LP014 relationship rows remain explicitly legacy/unbound. LP015 does not infer a producing run, backfill historical source provenance, repair digests, or relax existing identity constraints. New revisions and semantic edges use provenance version 1. LP001–LP014 remain unchanged; production/shared migration and deployment remain unauthorized.

Semantic evidence is versioned independently from source provenance. LP014 evidence remains legacy and non-authorizing. New schema-v2 semantic relationships use only the finite claim types `SUPPORTS_OBJECTIVE`, `COVERS_CONCEPT`, `LEARNING_UNIT_PREREQUISITE_OF`, and `CONCEPT_PREREQUISITE_OF`; each claim must match the relationship's exact typed endpoints. Objective evidence binds the LearningUnit, objective text, target, and source anchors that match the mapping evidence. It deliberately does not include revision-derived `BookLearningUnitMapping.id`, avoiding a fingerprint dependency cycle. Concept coverage anchors must match the target lineage and exact persisted Concept source inventory; Concept prerequisite anchors must match the exact run-scoped `ConceptRelationship` source/target and evidence-source metadata. LearningUnit prerequisites preserve the dependent-side declaration while expressing prerequisite→dependent direction.

Candidate evidence is anchored to its exact candidate heading unless a named multi-node comparison contract declares its complete anchors. Accepted heading-number evidence must agree with the canonical Heading payload and the resolved structure's source anchors. The navigation projection independently ignores and diagnoses malformed or misattributed evidence; it does not borrow a number from another candidate or nearby node. Unresolved semantic endpoints remain visible and non-authorizing, but every new edge still carries the exact revision run.

The remediation inventory and qualification evidence are recorded in `docs/chatgpt/implementation/book-creation-remediation-plan.md` and validation §9.17. The LP015 upgrade, all nine provenance constraints (six revision and three semantic-edge constraints), and three related indexes passed guarded qualification on the dedicated Docker PostgreSQL target, followed by a rollback-only server round-trip and wrong-run rejection test. SQLite/domain/repository qualification also passes. No production/shared database was accessed; the default suite and overall B1–B6 gates remain unqualified.

## 19. Phase 6 worker safety and adversarial qualification — 2026-12-02

### 19.1 Worker and readiness contracts verified

Agent job claims use a conditional database update from `pending`, and concurrent independent SQLite sessions demonstrate one winner for one pending row. Duplicate enqueue is idempotent for the exact `(processing_run_id, book_revision_id, study_plan_version_id, readiness_assessment_id)` tuple. Retries remain bounded by the existing attempt policy. These contracts do not establish crash-safe lease ownership or uniqueness across all active jobs for one revision.

`validate_and_record_book_study_plan()` persists the exact readiness assessment independently from agent enqueue. Enqueue requires READY authorization, publication of the exact current run, an exact artifact/assessment tuple, and `enqueue_agent=True`. Pagewise attach supplies `False`; the full document path forwards the explicit `run_agents` option. The explicit agents-only API, `AgentProcessRepository`, `AgentProcessPoller`, and `AgentPipeline` validate the revision/readiness identity before work. These are in-repository findings only; external consumers were not audited.

### 19.2 Qualification fixture contract

The 15 deterministic source fixtures in `tests/unit/test_book_qualification_fixtures.py` pin a `fixture://book-qualification/<fixture-id>` identity, canonical source digest, UUIDv5 source-node inventory, dispositions, semantic hierarchy and order, content types/assets, LearningUnit mappings, and expected readiness. Each fixture is assembled twice and compared by canonical semantic-output digest; each also passes through normalized SQLite revision persistence/hydration with source provenance and semantic digest verification. Ambiguous overlap, unresolved ownership, inconsistent typography, and corrupt/missing asset cases remain explicitly blocked rather than promoted to READY.

A single-node LearningUnit is not blocked solely because it contains one source node: Q6-F07 is READY because the source also contains an explicit Chapter and TOC evidence. A paragraph-only one-node source without structural evidence remains blocked. Q6-F11 tests same-level TOC entries with non-conflicting heading evidence and a fixed sibling hierarchy. These results validate fixture expectations and existing contracts; no assembler heuristic or readiness policy was changed in Phase 6.

### 19.3 Operational and educational boundaries

The owner authorized additive P6-02/P6-04 schema and migration work on 2026-12-03, limited to `book_redesign_agent_test`. LP016 adds lease owner/token/expiry, the lease-state check, expired-lease recovery support, and an active-per-revision partial unique index. Fenced lease and same-document publication-concurrency tests passed against an ephemeral local Docker scratch database with that exact database name at LP016; read-only pre/post checks showed no active jobs and confirmed the expected index/constraint. The scratch container was removed after testing. No production/shared database or deployment was used.

Human educational usability is not established by code or synthetic tests. On 2026-12-03, the owner replaced the B6 educational-review gate with a full-platform-behavior gate. The runtime candidate passed the configured suite, local OCR-backed render pins, live OCR smoke test, focused Book/API/performance/migration tests, and isolated PostgreSQL lease/concurrency tests with skips and deselections reconciled. A subsequent generated-packet status sync caused one test-only equality failure; the generator/artifact were synchronized and the affected fixture/packet plus formatted repository tests passed in a targeted 59-test run. Per owner direction, the doc-only follow-up did not trigger another full suite. B6 is PASS under validation §9.22. The educational review was deferred to platform testing as a separate activity, not a B6 acceptance criterion. No educational-suitability or source-fidelity claim is made by the revised gate. Performance evidence includes the synthetic per-Book 0/519/1519-row persistence sweep, bounded pending rows, and fixed-query hydration; it is not a production-capacity claim. No `docs/dev/architecture.md` exists in the repository; this canonical design and the linked validation plan remain the applicable architecture/evidence records.

The Phase 6 inventory and independent B1–B6 results are recorded in `docs/chatgpt/implementation/book-creation-remediation-plan.md` and validation §§9.19–9.22. B1–B4 retain their scoped pass dispositions; B5's in-repository operational criteria and revised B6 platform-behavior gate are PASS. No aggregate B1–B6 qualification, production readiness, educational suitability, source fidelity, external-consumer completeness, production/shared migration, or rollout is implied.
