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

Readiness identity is run-scoped: `unit_set_digest` is SHA-256 over the canonical sorted StudyPlan logical LearningUnit identity multiset, and `readiness_rules_version` identifies the assessment policy. The complete assessment key is `(processing_run_id, book_revision_id, study_plan_version_id, unit_set_digest, rules_version)`, with an explicit no-plan branch allowed only for non-READY assessments. A StudyPlan-only change within a run retains the same BookRevision and creates a new assessment. A full reprocessing run always creates a new assessment even when the semantic BookRevision and StudyPlanVersion are reused, so a historical READY result cannot authorize new processing.

Each structural/content node has a deterministic `stable_key` derived from document identity, node/content kind, source-node anchors, and logical parent/occurrence. Database UUIDs identify stored rows within a revision; `stable_key` is the cross-revision logical anchor. If source anchors do not establish correspondence, the validator records unresolved remapping rather than guessing by title/order. The owner states no current Book data or student-reference migration is required; this policy protects future references and reassembly.

### 13.5 Content, asset, source, and mapping contracts

The content union must preserve paragraphs, headings, definitions, notes, callouts, references, exercises, questions, worked examples, figures, tables/cells/spans/styles, equations including available LaTeX/MathML, code metadata, nested lists, forms, and links. Unknown persisted item discriminators round-trip as an explicit `UnknownContentBlock` with original type/payload and a validation finding; they cannot return `None` or vanish.

Source variants that are not regular teaching content still receive a disposition. `LinedFieldGroupBlock` and visible `MetadataBlock` are unsupported-preserved until a typed payload is justified. `PageBreak`, repeated headers/footers, and source TOCs may be non-content only with an explicit reason/evidence; TOC entries remain available as structural-analysis evidence. Context-dependent blocks are not dropped based solely on discriminator.

Every content block links to one or more canonical source-node IDs and source locations. Every canonical source node has exactly one primary disposition per revision. Structural or unit ambiguity remains `UNRESOLVED`/`AMBIGUOUS`; order-only mapping may be retained as `INFERRED` for presentation but, per the current prompt, never satisfies learning readiness.

Book image payloads contain stable asset/source-node references only. The existing document-image repository resolves bytes at read/render time. Missing/corrupt references remain explicit and block publication when the asset is required by the content policy.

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
