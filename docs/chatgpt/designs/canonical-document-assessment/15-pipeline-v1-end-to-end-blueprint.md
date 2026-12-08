# 15 — Pipeline V1 End-to-End Blueprint: PyMuPDF to Learning-Ready Canonical Document

**Status:** Target architecture and implementation blueprint — design only; no production implementation authorization  
**Branch:** `feat/dev_canonical_model_impl`  
**Baseline:** Parts 08–14, Canonical Document Contract v1, current source tree at `b7e6ce9731e1de6a10f446da0cd852256f3482d9`  
**Purpose:** Define the end-to-end stage graph, data contracts, transformation boundaries, quality gates, page parallelism, document-wide context and final assembly.

---

## 1. Executive decision

Build one document pipeline with two execution scopes:

- **Page scope:** capture and interpret each physical page independently where possible. Work is bounded, source-addressed, restartable and parallelizable.
- **Document scope:** infer document context, remove recurring page furniture from learning content without losing its source evidence, establish sections/units, resolve references and destinations, reconcile all source inventories, and assemble one canonical document.

The output is one authoritative `CanonicalDocumentV1` (or its formally approved successor under the Canonical Document Contract). It is not a list of independent page documents. Page results are immutable intermediate artifacts; document assembly owns final canonical identity, hierarchy, global order and cross-page relationships.

**Core rule:** parallelize extraction and local interpretation; serialize decisions that require global context; then run independent validation and reconciliation before publication.

This blueprint is deliberately source-first. PyMuPDF observations are not semantic truth. A PDF's physical page order, text extraction order, outline tree, link annotations, printed table of contents, running headers, section structure and intended student reading path are distinct evidence sources and must not be collapsed into one guessed ordering.

## 2. Verified repository baseline and design constraints

The current branch contains:
- PyMuPDF capture and evidence models in `pipeline/document/extraction/capture.py` and `extraction/models.py`;
- immutable archive construction/reload in `extraction/archive.py`;
- the source-to-V1 mapper in `pipeline/document/mapper/pdfmapperpmp_to_cd_mapper.py`;
- existing page-layout specialist modules such as `segment.py`, `detect.py`, `resolve.py`, `verify.py`, table contracts/topology/builders and math helpers;
- a current V1 envelope in `models/v1/document.py`, with roots, flat node inventory, page records, native objects and scoped reading-order sequences;
- completeness reconciliation in `pipeline/document/completeness.py`;
- a legacy pagewise runner and downstream Book/persistence paths.

The V1 envelope still imports the legacy `ContentBlock` union. The new design must not mistake the existence of the envelope for a fully qualified learning-content contract. The repository does not currently contain the proposed `pipeline/v1/pdf` package. All new paths below are target names, not claims about existing files.

**Reuse policy:** reuse the existing immutable extraction archive and capture facts; reuse specialist algorithms only after their contract is assessed; do not copy the legacy pagewise pipeline into a second implementation; do not create a second source archive, second canonical tree or duplicate completeness framework.

## 3. Logical architecture

```text
SOURCE BYTES + PROCESSING REQUEST
             |
             v
[Admission / identity / resource limits]                 DOCUMENT
             |                                            SCOPE
             v
[One immutable PyMuPDF capture archive]
             |
             +---------------------+
             |                     |
             v                     v
[Document/page inventory]   [Native navigation inventory]
             |
             v
[Page work manifest + bounded scheduler]
             |
       +-----+-----------------------------------------------+
       |                     PAGE SCOPE                      |
       |                                                     |
       v                                                     v
[Page evidence slice]                                  [Page frame]
       |                                                     |
       v                                                     v
[Normalization / coordinate views / source index]            |
       |                                                     |
       v                                                     |
[Page-local context + region candidates] <-------------------+
       |
       +--------------------+---------------------+
       |                    |                     |
       v                    v                     v
[Text/flow specialist] [Table specialist] [Figure/graphic specialist]
       |                    |                     |
       +--------------------+---------------------+
                            |
                 [Notation specialist]
                            |
                            v
             [Page result + claims + lineage]
                            |
                   [Page quality gates]
                            |
                   immutable page results
                            |
       +--------------------+---------------------+
       |            DOCUMENT SCOPE                 |
       v                                           v
[Cross-page context]                         [Navigation resolver]
- recurring furniture                         - PDF outlines
- page roles                                  - native links
- section/unit starts                         - destinations/labels
- columns/sidebars                            - TOC/index candidates
- continuation candidates                     - internal references
       |                                           |
       +--------------------+----------------------+
                            |
                            v
                [Global structure resolver]
                - chapter/section hierarchy
                - document reading order
                - cross-page joins and splits
                - relationship endpoints
                            |
                            v
                [Canonical document assembler]
                            |
                            v
                [Identity-level reconciliation]
                            |
                            v
                [Structural + profile quality gates]
                            |
                            v
                [Immutable canonical snapshot]
                            |
                            v
                [Book projection / student navigation]
```

The specialist branches may execute concurrently when they read the same immutable evidence and write disjoint typed result namespaces. They must not mutate shared page layouts or make competing canonical IDs. A coordinator merges their results deterministically.

## 4. Stage contracts and hand-off data

Names in this table are **logical contract names**. They may map onto existing types or require a contract change after P0 audit; do not create duplicate Pydantic models simply to match these names.

| Stage | Input contract | Output contract | Mutation rule | Required gate |
|---|---|---|---|---|
| Admission | source bytes/path + processing profile | verified source identity + admission outcome | no source mutation | digest/size/page limits; private verified copy where required |
| Capture | verified source + capture profile | immutable `DocumentExtraction` / `PageExtraction` + archive manifest/assets | append/create once; immutable after archive seal | every requested page has captured/failed/unavailable outcome; asset and evidence digests verify |
| Inventory | archive + manifest | authoritative source observation index and family inventory declarations | derived index only; archive unchanged | stable unique source refs; no silent drops; distinguish resources from occurrences |
| Page normalization | page evidence + page geometry | coordinate-normalized views and explicit transformation records | derived values only | all bounds declare coordinate space; transformations preserve inputs and output lineage |
| Page context | normalized page facts + document context snapshot | page role/region candidates + furniture candidates | hypotheses only | no content deletion; no global claim from one page |
| Specialists | immutable evidence slice + accepted upstream contracts | typed family result, claims, alternatives, bindings, transformation records | isolated output namespace | source identity, exact ownership, bounded ambiguity, domain-specific invariants |
| Page verification | family results + source inventory slice | page validation findings + eligible page result | may reject/flag, not repair source | geometry, topology, atom accounting, graph invariants, claim evidence |
| Document context | all page summaries + archive-wide facts | page roles, section/unit candidates, repeated-furniture patterns, global indexes | derived context snapshot | stable page identities; hypotheses carry evidence and scope |
| Relationship resolution | context + page results + navigation inventory | typed relationships and unresolved candidates | no endpoint mutation | endpoint exists, relation class is explicit, no invented target |
| Canonical assembly | accepted page results + global context + relationships | one canonical document envelope | sole canonical ID/hierarchy owner | deterministic root/node inventory, explicit order, no duplicate canonical identity |
| Reconciliation | archive + declared inventories + canonical projection | identity-level completeness report/findings | read-only | every declared terminal accounting item receives exactly one valid terminal disposition |
| Certification | canonical snapshot + reconciliation + profile | per-capability certification result | read-only | required profile gates pass; unsupported/unavailable facets stay explicit |
| Publication | certified snapshot + run identity | immutable snapshot reference + consumer projection | append-only / compare-and-swap at existing publication boundary | reload/digest parity; Book does not silently discard required distinctions |

### 4.1 Minimum page-result envelope

A page result should carry:
- source archive ID and page extraction ID;
- physical page index and source page geometry;
- source-addressed region inventory;
- specialist outputs by family;
- page-local order sequences with origin/status (source order, geometric candidate, verified reading order);
- source bindings and transformation references;
- claim assessments and alternatives;
- family-specific inventory/disposition references;
- quality findings and processing identity (code/config/provider versions).

Do not store PyMuPDF objects, open file handles, mutable provider dictionaries or unversioned opaque payloads in this envelope. Persist only serializable typed facts and references to archive assets.

## 5. Transformation policy

Every transformation is explicit, versioned, and traceable to exact inputs and outputs. The source archive is never rewritten.

| Transformation | Allowed stage | Examples | Provenance / gate |
|---|---|---|---|
| Coordinate conversion | normalization | PDF bottom-left to MuPDF top-left; unrotated to displayed | input/output coordinate systems, matrices, page frame, round-trip tolerance |
| Text normalization | text specialist | whitespace repair, ligature mapping, dehyphenation | preserve raw atoms; record normalized text and exact atom lineage |
| Region grouping | page context/specialist | paragraph, table, figure, equation, sidebar | source members, group claim, alternative groups, no unowned source atom |
| Furniture classification | document context | repeated header/footer/running title/page number | keep original region; mark disposition/role; evidence from repeated pages and section changes |
| Cross-page composition | document resolver | continued table, paragraph, derivation, figure | preserve fragments and per-page bounds; explicit join claim and transformation |
| Link resolution | relationship resolver | PDF destination to page/region; TOC entry to candidate target | original action/destination retained; resolved endpoint plus resolution evidence |
| Canonical projection | builder | specialist result to typed node and hierarchy | exact canonical target IDs and source bindings |
| Book projection | downstream consumer | canonical hierarchy into BookRevision | mapping manifest and loss report; no silent structural collapse |

A normalization step may improve search/display text, but it must not overwrite the source text representation. Geometry aggregation must not replace the original component geometry. A join does not erase the original page fragments.

## 6. Document context: preprocessing and post-processing

### 6.1 Preprocessing before page workers

1. Verify exact source bytes and compute source digest.
2. Read document-level metadata, page count, page labels, outline tree and native link/annotation inventory where supported.
3. Establish page identity, page geometry, rotation, crop/media boxes and coordinate transforms.
4. Create the immutable evidence archive and per-page outcome manifest.
5. Build a work manifest keyed by immutable page extraction identity, not a transient list index.
6. Derive lightweight page summaries: dimensions, text density, image/drawing counts, font/style signatures, dominant regions and page-edge signals.
7. Build an initial document context snapshot. It contains candidates only; it does not make final section or furniture decisions.

### 6.2 Document-wide post-processing after page workers

1. Compare recurring page-edge content across pages to identify running headers, footers, page numbers, watermarks and publisher furniture.
2. Detect page-role transitions: cover/title, copyright, preface, contents, chapter opener, body, exercise, appendix, references, index, blank/advertisement.
3. Infer section/unit boundaries from multiple signals: typography, numbering, outline/bookmarks, TOC candidates, page layout changes, repeated templates, headings and content patterns.
4. Resolve cross-page continuation candidates for paragraphs, lists, tables, figures, equations, footnotes, sidebars and code.
5. Resolve native PDF links/outlines to actual page/region endpoints using destination coordinates and page labels; keep unresolved actions.
6. Match printed TOC/index entries to headings/page labels as *candidate relationships*. Promote only with explicit evidence and profile policy; never treat matching page numbers as proof by themselves.
7. Establish canonical hierarchy and reading-order sequences. Physical page order is a constraint/evidence source, not a universal semantic order.
8. Reconcile all source inventories and certify per capability.
9. Publish a canonical snapshot and produce a Book projection with a mapping/loss manifest.

### 6.3 Page furniture is a disposition, not deletion

Repeated title, author, chapter header, page number, running footer, watermark and publisher marks remain in the source archive and page region inventory. If classified as non-learning furniture, they receive an explicit source disposition such as excluded-from-learning-content / retained-as-page-context (exact vocabulary must reuse the approved contract). They are not emitted as ordinary paragraph content, but can remain available to provenance, page rendering, navigation and citation. A chapter opener's title is not furniture merely because it appears near the top; the page-role and section-start context changes the interpretation.

Use repetition plus contextual exception handling. A title repeated on pages 1–4 may be a running header; the same text on a new chapter opener may be a real heading. Never suppress solely because text appears at a repeated y-coordinate.

## 7. Navigation and document relationships

Maintain distinct relationship classes:
- native PDF outline/bookmark entry → destination;
- native link annotation → destination/action;
- printed TOC entry → candidate section target;
- printed index entry → candidate content target;
- textual cross-reference ("see §3.2", "Figure 4", "Example 2") → candidate canonical endpoint;
- page continuation (fragment A continues as B);
- semantic containment/section membership;
- citation/reference → bibliographic target.

Each relationship has a stable ID, typed source/target endpoint, relation kind, evidence references, resolution status, and ambiguity assessment. Endpoints can be pages, regions, canonical nodes or external URI references. Keep page index, printed page label and destination coordinates as different fields. External URI links are data, not instructions to fetch. Do not execute arbitrary PDF actions.

## 8. Quality gates and failure semantics

Quality gates are stage-local and profile-aware. A failed optional facet should not invalidate unrelated certified content. A mandatory page capture failure blocks only the profile claims that require that page/facet, but the document snapshot may still be retained as partial and explicitly uncertified.

Required gate families:
- **Admission:** source integrity, file/page/size/time budgets, encrypted/unsupported outcome.
- **Capture:** page outcome coverage, extraction schema, asset digest and coordinate declarations.
- **Inventory:** unique source identities, family-specific cardinality and complete observation census.
- **Page interpretation:** no unsupported source mutation, atom conservation, geometry validity, table topology, graphic resource/occurrence distinction, notation token ownership.
- **Context:** furniture/section claims evidence-backed and alternatives retained.
- **Relationships:** endpoint existence, relation type, target confidence/disposition, no fabricated link.
- **Canonical graph:** node identity uniqueness, one owner per node, acyclic hierarchy, ordered roots, valid reading-order scopes, valid relationship endpoints.
- **Reconciliation:** one terminal disposition per declared terminal accounting item; no count-only reconciliation.
- **Persistence/consumer:** deterministic serialization, reload/digest equality, Book mapping/loss report.
- **Certification:** profile-specific mandatory requirements; separate capture, projection, structural, reconciliation and certification statuses.

Gate outcomes should be `pass`, `pass_with_findings`, `blocked`, `unsupported`, `unavailable` or `not_applicable` (final enums must align with existing contracts). Never turn a warning into a pass by dropping the affected source item.

## 9. Parallel execution model

### 9.1 Parallelizable work

- page capture tasks after source identity and document-level inventory;
- page normalization and source indexing;
- independent text/table/figure/notation analyses over immutable page evidence;
- independent page quality checks;
- document-context feature extraction over page summaries;
- family-specific reconciliation checks after immutable inputs are available.

### 9.2 Serialized or barriered work

- archive sealing and manifest creation;
- global furniture and section-boundary decisions;
- cross-page continuation and TOC/link resolution;
- canonical ID allocation, hierarchy construction and root ordering;
- final document-wide reconciliation/certification;
- snapshot publication.

### 9.3 Worker isolation and determinism

Use bounded process workers for PyMuPDF operations as the default candidate, with each worker opening its own document handle from the verified source copy/bytes. Do not pass live `fitz.Document` or `Page` objects between processes or share mutable provider objects. Verify the exact pinned PyMuPDF/MuPDF version and concurrency guarantees during P0; if the supported runtime requires a different execution model, record that decision. Workers receive immutable page IDs/ranges and return serializable page evidence. The coordinator sorts results by stable page identity before archive assembly.

Bound concurrency by CPU, memory, source size, image payload and configured extraction limits. Avoid one process per page for large books. Support cancellation, timeout, worker crash isolation, retry with the same processing identity where deterministic, and explicit failed page outcomes. Do not publish a partial result as complete.

## 10. Learning-ready canonical organization

The canonical representation must preserve source structure before it can support learning. At minimum it should express:
- document metadata and ordered content roots;
- front matter, units/chapters/sections/subsections and appendices;
- headings, paragraphs, lists, examples, definitions, objectives, callouts, exercises, worked solutions and references when source evidence supports those roles;
- tables with row/column topology and mixed cell content;
- figures/images/diagrams/graphs with components, labels, captions and source representation;
- inline/display math and scientific notation;
- footnotes/endnotes and citations;
- page and region provenance, physical/printed page identities and reading-order sequences;
- native and inferred relationships with evidence and resolution status.

Do not infer pedagogical meaning from typography alone. "Definition", "Example", "Exercise", "Learning objective" are semantic roles only when source wording, explicit labels or sufficiently qualified evidence supports them. The canonical source document is not itself a generated study plan, concept graph or lesson sequence. Those are downstream learning products and must consume the canonical structure with their own qualification.

## 11. Proposed target package layout

The following is a **proposed target layout**, not the current repository tree. P0 must reconcile it with the actual code and approved module ownership before implementation.

```text
src/learning_platform/pipeline/v1/pdf/
  __init__.py
  application/
    document_pipeline.py
    pipeline_plan.py
    run_context.py
    stage_protocols.py
    stage_registry.py
  admission/
    source_admission.py
    source_identity.py
    processing_limits.py
  capture/
    pymupdf_document_session.py
    page_capture_worker.py
    page_capture_coordinator.py
    capture_archive_builder.py
    capture_result_merger.py
  inventory/
    source_observation_index.py
    family_inventory.py
    terminal_accounting_units.py
  normalization/
    coordinate_normalizer.py
    text_representation_normalizer.py
    transformation_recorder.py
  context/
    document_feature_extractor.py
    page_role_classifier.py
    recurring_furniture_detector.py
    section_boundary_detector.py
    document_context_builder.py
  page/
    page_work_item.py
    page_result.py
    page_region_inventory.py
    page_quality_gate.py
  specialists/
    text/
      text_flow_analyzer.py
      paragraph_composer.py
      list_reconstructor.py
    tables/
      table_region_detector.py
      table_topology_reconstructor.py
      table_cell_content_assigner.py
      table_quality_gate.py
    figures/
      image_resource_inventory.py
      figure_composer.py
      graphic_structure_analyzer.py
      caption_reference_resolver.py
    notation/
      notation_tokenizer.py
      script_attachment_analyzer.py
      expression_structure_builder.py
      inline_math_composer.py
      display_math_composer.py
  relationships/
    native_outline_index.py
    native_link_index.py
    destination_resolver.py
    printed_toc_candidate_matcher.py
    cross_reference_candidate_matcher.py
    cross_page_continuation_resolver.py
    relationship_validator.py
  structure/
    document_section_assembler.py
    canonical_id_allocator.py
    canonical_document_assembler.py
    reading_order_assembler.py
  integrity/
    claim_contracts.py
    claim_evidence_index.py
    source_binding_validator.py
    transformation_validator.py
    completeness_reconciler.py
    certification_evaluator.py
  persistence/
    canonical_snapshot_writer.py
    canonical_snapshot_loader.py
    book_projection_adapter.py
    projection_loss_report.py
  observability/
    pipeline_metrics.py
    stage_events.py
    failure_classifier.py
```

The existing `pipeline/document/extraction`, archive, completeness and specialist modules are candidates for reuse/adaptation, not blindly copied into this tree. The implementation can retain existing locations if P0 determines that moving them would create unnecessary churn. File names describe data flow; avoid giant `utils.py`, `common.py`, `manager.py` or a monolithic `pipeline.py`.

## 12. Canonical output and Book consumer contract

The canonical document is the source-faithful structural model. Book is a downstream pedagogical/presentation projection. It must consume canonical roots, section hierarchy, content family nodes, relationships and source dispositions. It must not rebuild document structure from page numbers or flatten content in a way that loses table cells, equations, figure labels, footnotes, section membership or unresolved links.

For each projection, produce a deterministic mapping manifest:
- canonical node ID → Book entity/section/content target(s);
- source disposition and transformation references;
- relationships preserved, projected, intentionally omitted or unsupported;
- any loss/flattening reason;
- consumer schema/profile version.

A Book projection can be useful even when some optional source facets are unresolved, but it must expose those limitations. LearningUnit generation, concept extraction, objectives and StudyPlan generation are separate downstream processes; do not fold them into PDF canonicalization.

## 13. Cross-cutting invariants

1. One immutable source archive per source-processing identity; no second capture pass for reconciliation.
2. Page results are intermediate artifacts, never independent canonical documents.
3. Source order, paint order, reading order, hierarchy and semantic relationships are separate.
4. Source observations are never overwritten by normalized or inferred content.
5. Every transformation records inputs, outputs, algorithm/version/configuration and scope.
6. Every material claim has evidence, owner, scope, alternatives/disposition and dependency references.
7. Every declared terminal accounting item has exactly one terminal disposition under its family cardinality rules.
8. Repeated furniture is classified, not deleted.
9. TOC and cross-reference matches remain candidates until endpoint resolution passes explicit gates.
10. Canonical IDs/hierarchy are created only at document assembly; specialist IDs are not canonical IDs.
11. All global relationships reference stable endpoints and retain unresolved outcomes.
12. Partial success is explicit; no false document-wide certification.
13. Deterministic ordering and stable identity do not depend on worker completion order.
14. The source archive remains immutable and is sufficient to diagnose/reprocess a page result.

## 14. Implementation sequence and approval gates

Follow Part 14 P0–P7. The order is intentionally not the old Phase 2 → 3 → 4 → 5 → Phase 6 ordering:
- P0 freezes stage contracts, package ownership, source inventory and profile gates.
- P1 establishes capture/source identity and page-worker boundary.
- P2 and P3 establish minimum accounting and claim contracts before qualified specialist output.
- P4 proves one vertical capability end-to-end; then adds remaining families one at a time.
- P5 completes document-wide reconciliation and certification.
- P6 integrates snapshot persistence and Book projection.
- P7 qualifies corpus coverage and staged rollout.

SD-18 page context can be pulled forward when page specialists need region context; SD-19 global relationships follow stable endpoints. Do not wait for all content families before proving one vertical slice, and do not build a universal framework without a working slice.

## 15. Open decisions for P0

- Whether the target package remains `pipeline/v1/pdf` or is nested under the existing `pipeline/document` boundary.
- Which current capture, mapper, completeness and table contracts are reusable without semantic change.
- Exact PyMuPDF/MuPDF concurrency model for the pinned runtime and deployment environment.
- Canonical V1 content union and relationship schema qualification.
- Persistence location and lifecycle for page results, claim assessments and document-context artifacts.
- Which profile(s) define minimum student-ready certification for books, guides, course packs and slide-like PDFs.
- Whether native TOC/outline metadata and printed TOC matching have separate qualification profiles.
- Pilot corpus and first vertical slice (table candidate only; choose from corpus evidence).

**Approval rule:** this blueprint is an architectural target, not an implementation ticket. Each proposed contract and path must be confirmed against repository source and tests during P0.
