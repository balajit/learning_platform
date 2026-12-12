# 15 — Pipeline V1 End-to-End Blueprint: PDF to CanonicalDocument

> **Architecture decision update — 2026-12-08 (authoritative):** This design follows the two-CanonicalDocument model: direct mapping of captured PyMuPDF observations produces immutable baseline A; all pipeline specialists collectively construct one specialized CanonicalDocument B. Specialists produce intermediate stage artifacts, not separate CanonicalDocuments. The mapper/builder is a dumb construction utility (setters/getters); interpretation and reconstruction belong to specialists. Structural hierarchy, reading order and spatial position are independent. A's original evidence and positions are never overwritten. B may enrich and reorganize but must remain traceable to A. Failed/uncertain transformations remain explicit. Final reconciliation is B directly against A. This decision supersedes conflicting stage-snapshot language below. Keep the model minimal; defer broader semantic/spatial frameworks until concrete specialist needs arise.


> **Decision update — 2026-12-08 (authoritative; supersedes conflicting statements below):** This blueprint covers only PDF admission, capture, interpretation, reconstruction, assembly, validation and canonical output. The successful output is a quality-gated CanonicalDocument; application/Book integration is a later phase and is not part of this plan. V1 is a new implementation under `pipeline/v1/`. The existing `pipeline/document/` implementation remains untouched until V1 is fully validated, except that the direct mapper is V1 work and has been moved into `pipeline/v1/mapper/`. It consumes the exact typed PyMuPDF observations from the sealed capture archive; it does not perform a second extraction pass. Capture-to-A mapping fidelity is checked separately from final A-to-B pipeline reconciliation. Do not copy existing modules wholesale or create a parallel port of their code. Inspect existing logic, selectively borrow sound algorithms, and recreate them against V1-owned contracts. No production migration or compatibility layer is required. Evolve the existing `models/v1` canonical contract and its content types; do not create a competing canonical envelope. The container/content composition is now resolved and implemented in `models/v1/document.py`: one typed element hierarchy, V1-owned typed payloads, structural containers with ordered children, and explicit parent-child validation. Table cells and list items can own both direct inline elements and heterogeneous block elements. The entity is named `CanonicalDocument`; versioning remains in `schema_version` and the `models/v1` namespace. OCR is out of scope. Use hybrid, stage-specific parallelism rather than assuming all page work belongs in process workers. Diagnostic artifact persistence is off by default, but must support enabling complete serializable traces for a selected page; math and tables receive particularly detailed trace coverage. 

**Status:** Target architecture and implementation blueprint — V1 model-contract evolution, PyMuPDF mapper relocation/adaptation and focused unit tests authorized; remaining pipeline stages and downstream integration remain gated  
**Branch:** `feat/dev_canonical_model_impl`  
**Baseline:** Parts 08–14, Canonical Document Contract v1, current source tree at `b7e6ce9731e1de6a10f446da0cd852256f3482d9`  
**Purpose:** Define the end-to-end stage graph, data contracts, transformation boundaries, quality gates, page parallelism, document-wide context and final assembly.

---

## Development-phase clean-design rule

This blueprint follows [Canonical Document Contract v1 §0.5](../canonical-document-contract-v1.md). Pipeline V1 has no production persisted data or archive corpus requiring migration. Do not preserve obsolete V1 code paths, stage contracts, archive formats, or internal APIs for backward compatibility. Change the current V1 contract directly and update all affected producers, consumers, tests, fixtures, and documentation in the same implementation sequence. Delete superseded code. Do not add adapters, shims, dual paths, fallback behavior, or migration machinery solely to keep previous development iterations running.

This rule does not weaken the immutable-source requirements: original source identities and captured evidence never change; derived structures get new deterministic identities based on their source lineage. External production integration is a later, separately approved concern.

## 1. Executive decision

Build one document pipeline with two execution scopes:

- **Page scope:** capture and interpret each physical page independently where possible. Work is bounded, source-addressed, restartable and parallelizable.
- **Document scope:** infer document context, classify recurring page furniture without losing its source evidence, establish sections/units, resolve references and destinations, reconcile all source inventories, and complete the single pipeline-produced CanonicalDocument B.

The pipeline retains immutable baseline CanonicalDocument A, produced directly by the PyMuPDF mapper. All specialist stages collectively construct one specialized CanonicalDocument B under the same V1 contract. Specialists may emit page/family-scoped intermediate artifacts, but not additional CanonicalDocuments. B is reconciled directly against A; document-wide work establishes the global hierarchy, reading order and required contextual relationships in B.

**Core rule:** parallelize extraction and local interpretation; serialize decisions that require global context; then run independent validation and reconciliation before publication.

**Phase ownership:** the Inventory stage indexes captured observations and capture coverage only. It does not invent family terminal units. A P4 specialist declares the family-specific terminal unit, cardinality, disposition and split/merge lineage when it has concrete typed outputs; the first integrated specialist is the first real consumer of the P2 index/result. P2-R04/R05/R07–R11 transfers and their P4 acceptance IDs are tracked in Parts 18 and 20.

This blueprint is deliberately source-first. PyMuPDF observations are not semantic truth. A PDF's physical page order, text extraction order, outline tree, link annotations, printed table of contents, running headers, section structure and intended student reading path are distinct evidence sources and must not be collapsed into one guessed ordering.

## 2. Verified repository baseline and design constraints

The current branch contains:
- existing PyMuPDF capture and evidence code in `pipeline/document/extraction/` as historical reference for the V1 recreation;
- the existing immutable archive implementation as reference material, not a module to copy wholesale;
- the V1 source-to-canonical mapper in `pipeline/v1/mapper/pdfmapperpmp_to_cd_mapper.py`;
- existing page-layout specialist modules such as `segment.py`, `detect.py`, `resolve.py`, `verify.py`, table contracts/topology/builders and math helpers;
- a current V1 envelope in `models/v1/document.py`, with roots, flat node inventory, page records, native objects and scoped reading-order sequences;
- completeness reconciliation in `pipeline/document/completeness.py`;
- a legacy pagewise runner and downstream Book/persistence paths.

The V1 envelope now owns its typed payload vocabulary and does not import the legacy `ContentBlock` union. The `pipeline/v1/` package has been created with the V1 mapper; the remaining paths in §11 are target names, not claims that those stages already exist.

**Reuse policy:** reuse the existing immutable extraction archive and capture facts; reuse specialist algorithms only after their contract is assessed; do not copy the legacy pagewise pipeline into a second implementation; do not create a second source archive, second canonical tree or duplicate completeness framework.

## 3. Logical architecture

One PyMuPDF capture operation produces the authoritative, typed observations
that are sealed in the immutable capture archive. The archive-backed capture
bundle is the single source of captured facts for the direct mapper, source
observation inventory and pipeline specialists. The direct mapper must consume
those exact typed observations; it must not independently reopen the PDF or
repeat PyMuPDF extraction calls. This makes mapping loss measurable rather
than confounding it with differences between separate extraction runs.

Both construction workflows use the same canonical builder; the builder
performs only construction and access operations. It does not interpret source
structures.

~~~text
                         [Original PDF]
                               |
                      [PyMuPDF capture]
                               |
                 [Typed capture observations]
                               |
                  [Seal immutable archive]
                               |
             +-----------------+-------------------+
             |                 |                   |
             v                 v                   v
      [Direct mapper]   [Source observation] [Pipeline specialists]
      [archive-backed]   [inventory derived]  [same immutable evidence]
             |                 |                   |
      [Map observations]      |          [Interpretation, reconstruction,
             |                 |           claims and intermediate results]
      [Shared canonical       |                   |
       builder]               |          [Shared canonical builder]
             |                 |                   ^
             v                 |                   |
      [CanonicalDocument A]   |        [CanonicalDocument B]
      [immutable baseline]    |        [single specialized output]
             |                 |                   |
             +---- [Capture-to-A mapping fidelity]|
                           [reconciliation]        |
                                                  v
                                  [Reconcile B directly against A]
                                                  |
                                                  v
                                  [Structural, reading-order,
                                   spatial and evidence gates]
                                                  |
                                                  v
                                  [Qualified CanonicalDocument B]
~~~

A is the immutable direct-mapped baseline. B is the one specialized
CanonicalDocument constructed by the pipeline. The archive, not A, remains
the authoritative record of what the declared capture profile observed.
The source observation inventory is derived from the sealed archive, never
from a second extraction or from A.

Text, table, figure, notation and document-context specialists do not produce
separate CanonicalDocuments; they produce scoped intermediate results and
contribute to B through the shared builder. They consume the same immutable
archive-backed observations and qualified upstream specialist artifacts.
A dependent specialist may consume an earlier specialist's qualified
intermediate artifact. This does not change the single B output or the
requirement that final B is reconciled directly against A.

Capture-to-A fidelity reconciliation is separate from A-to-B reconciliation.
It answers whether every observation covered by the direct mapper's declared
contract was mapped into A or received an explicit disposition. A-to-B
reconciliation then measures deviations introduced by specialist
interpretation, reconstruction and assembly.

The builder's responsibilities are limited to creating and accessing canonical
elements, setting payloads and properties, and establishing the requested
relationships and ordering. It does not interpret PyMuPDF structures, select
element types, infer meaning, reconstruct content, or assess quality.
Specialists own those decisions. Where PyMuPDF has no equivalent for a richer
canonical structure, a specialist may direct canonical-to-canonical
construction through the same builder.

Structural hierarchy, reading order and spatial position remain independent.
The direct mapping workflow preserves observed source order and positions
without claiming provider enumeration is necessarily logical reading order.
B may establish richer hierarchy, reading order and essential contextual
relationships, but must preserve traceability to A's original evidence and
positions. A failed or uncertain transformation remains explicit; it does not
discard or overwrite the source evidence.

## 4. Stage contracts and hand-off data

Names in this table are **logical contract names**. They may map onto existing types or require a contract change after P0 audit; do not create duplicate Pydantic models simply to match these names.

| Stage | Input contract | Output contract | Mutation rule | Required gate |
|---|---|---|---|---|
| Admission | source bytes/path + processing profile | verified source identity + admission outcome | no source mutation | digest/size/page limits; private verified copy where required |
| Capture | verified source + capture profile | immutable `DocumentExtraction` / `PageExtraction` + archive manifest/assets | append/create once; immutable after archive seal | every requested page has captured/failed/unavailable outcome; asset and evidence digests verify |
| Inventory | archive + manifest | authoritative source observation index, archive-scoped identity resolution and profile-relative capture coverage | derived index only; archive unchanged | stable unique source refs; exact reverse resolution; no silent drops; distinguish resource observations, occurrences and deduplicated assets |
| Page normalization | page evidence + page geometry | coordinate-normalized views and explicit transformation records | derived values only | all bounds declare coordinate space; transformations preserve inputs and output lineage |
| Page context | normalized page facts + document context snapshot | page role/region candidates + furniture candidates | hypotheses only | no content deletion; no global claim from one page |
| Specialists | immutable evidence slice + accepted upstream contracts | typed family result, claims, alternatives, bindings, transformation records | isolated output namespace | source identity, exact ownership, bounded ambiguity, domain-specific invariants |
| Page verification | family results + source inventory slice | page validation findings + eligible page result | may reject/flag, not repair source | geometry, topology, atom accounting, graph invariants, claim evidence |
| Document context | all page summaries + archive-wide facts | page roles, section/unit candidates, repeated-furniture patterns, global indexes | derived context snapshot | stable page identities; hypotheses carry evidence and scope |
| Relationship resolution | context + page results + navigation inventory | typed relationships and unresolved candidates | no endpoint mutation | endpoint exists, relation class is explicit, no invented target |
| Source baseline mapping | sealed archive's exact typed capture observations | immutable source-grounded baseline A + mapping-fidelity report | sole baseline producer; consumes captured observations; never reopens PDF or reruns PyMuPDF extraction | every observation in the declared mapper contract has an explicit mapping disposition and canonical target refs where mapped |
| Capture-to-baseline mapping reconciliation | sealed archive observations + A + mapping-fidelity report | read-only mapping coverage and fidelity findings | read-only; does not alter archive or A | no unexplained mapper-contract observation loss; capture failures/unavailable facets remain distinct from mapper omissions |
| Specialist stage contribution | baseline A + prior qualified specialist artifacts + scoped evidence | intermediate specialist result applied to B through the shared builder | updates B without mutating A or overwriting original source evidence | stage scope/coverage explicit; every derived element traces to baseline evidence or a declared transformation |
| Document-context/assembly projection | baseline A + qualified specialist artifacts + page results + global context/relationships | updates to the single pipeline-produced CanonicalDocument B | updates B without mutating A or overwriting original source evidence | stable global hierarchy/order/relationships; all stage outputs retain lineage; direct baseline reconciliation passes |
| Baseline reconciliation (A-to-B) | immutable A + final B + specialist artifact manifest | evidence-aware comparison findings and family accounting | read-only | no unexplained pipeline deviation, duplication, unsupported invention or malformed structure; compare B directly with A |
| Certification | final CanonicalDocument B + direct reconciliation against A + profile | per-capability certification result | read-only | required profile gates pass; unsupported/unavailable facets stay explicit |
| Canonical output | final specialized CanonicalDocument B + run identity | deterministic serialized CanonicalDocument and quality result | immutable output; baseline and source archive unchanged | reload/digest parity; source bindings, stage lineage and structural invariants validate |

### 4.1 Minimum page-result envelope

A page result should carry:
- source archive ID and page extraction ID;
- capture-to-A mapping dispositions and canonical target references for the page;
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


A normalization step may improve search/display text, but it must not overwrite the source text representation. Geometry aggregation must not replace the original component geometry. A join does not erase the original page fragments.

**Element identity follows the full transformation path.** Every element entering baseline A receives an origin ID. Every meaningful transformation that changes content, structure, ownership or location creates a derived ID carrying all prior transformations. Splits create distinct children from one parent; merges create an output with all contributing parents. The full lineage DAG is canonically serialized and Base64URL-encoded as the composite element ID; it is not replaced by a hash-only ID. Stable output discriminators, operation/algorithm versions and configuration digests make the identity repeatable. Run/process IDs remain provenance, not transformation identity inputs. See Canonical Document Contract v1 §4.2.1 and Part 14 §6.5.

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
9. Produce the validated CanonicalDocument and its quality/reconciliation result. Application integration is a subsequent phase.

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
- **Inventory:** unique archive-scoped source identities, exact reverse resolution, profile-relative coverage and complete observation census. Family-specific terminal cardinality is gated within the relevant P4 specialist and reconciliation slice.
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

Use a hybrid, stage-specific execution model. Keep capture and coordination sequential where that simplifies PyMuPDF document ownership or preserves deterministic archive construction. Parallelize only independent, sufficiently expensive stages after profiling. If a stage uses process isolation, each worker owns its document handle and receives/returns serializable data; never share live `fitz.Document` or `Page` objects. P0 records the concurrency choice and evidence for each parallelized stage. The coordinator merges outputs deterministically by stable source identity.

Bound concurrency by CPU, memory, source size, image payload and configured extraction limits. Avoid one process per page for large books. Support cancellation, timeout, worker crash isolation, retry with the same processing identity where deterministic, and explicit failed page outcomes. Do not publish a partial result as complete.

## 10. Canonical content coverage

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

## 11. Proposed target package layout — aligned to this repository

The V1 pipeline's owned implementation belongs under **`src/learning_platform/pipeline/v1/`**. Do not create a second `pdf/` root beneath it and do not place database persistence code inside the pipeline package. The V1 pipeline is a versioned application/domain workflow; PyMuPDF is one source adapter within it.

The direct PyMuPDF-observation-to-canonical mapper is V1 work and belongs in `pipeline/v1/mapper/`, not `pipeline/document/`. Its input is the exact typed observations in the sealed capture archive, not a live `fitz.Document`. Capture owns all PyMuPDF document access and extraction calls. The mapper projects the archive-backed observations into V1-owned elements, payloads and native-evidence records to create baseline A; it does not independently reopen the PDF or repeat extraction APIs. It is the reference mould for specialized stage outputs, not a disposable adapter. The immutable capture archive remains the authoritative raw-evidence/asset record. A separate capture-to-A mapping-fidelity report measures how each observation covered by the mapper contract is represented in A. Do not replace this direct mapping role with a mapper that only consumes a later specialized result.

This is the target organization for V1-owned code. The names are proposed and must be reconciled with existing imports/tests during P0.

```text
src/learning_platform/pipeline/
  v1/
    __init__.py

    application/
      __init__.py
      document_pipeline.py          # public V1 orchestration entry point
      pipeline_plan.py              # stage DAG and dependency declarations
      run_context.py                # immutable processing identity/config/profile
      stage_executor.py             # stage execution, retries and barriers

    contracts/
      __init__.py
      stage_contracts.py            # typed stage input/output protocols
      source_contracts.py           # source identity and source references
      capture_contracts.py          # document/page capture hand-off
      page_contracts.py             # PageWorkItem and PageResult
      document_contracts.py         # document-context and assembly inputs
      transformation_contracts.py  # transformation input/output lineage
      relationship_contracts.py     # typed endpoints and relation kinds
      claim_contracts.py            # claims, evidence, alternatives
      quality_contracts.py          # gate outcomes and findings
      artifact_contracts.py         # immutable intermediate artifact references

    admission/
      __init__.py
      source_admission.py
      source_identity.py
      processing_limits.py

    capture/
      __init__.py
      pymupdf/
        __init__.py
        document_capture.py         # document-level PyMuPDF facts
        page_capture.py             # page evidence capture
        page_worker.py              # isolated worker entry point
        capture_coordinator.py      # bounded scheduling and deterministic merge
      extraction_models.py          # V1-owned capture contract (if migration approved)
      archive.py                    # immutable archive build/load boundary

    inventory/
      __init__.py
      source_observation_index.py
      family_inventory.py
      terminal_accounting_units.py

    mapper/
      __init__.py
      pdfmapperpmp_to_cd_mapper.py # typed capture-observation-to-canonical projection

    normalization/
      __init__.py
      coordinate_normalizer.py
      text_representation_normalizer.py
      transformation_recorder.py

    page/
      __init__.py
      page_work_item.py
      page_context.py
      page_region_inventory.py
      page_processor.py
      page_result.py
      page_quality_gate.py

    context/
      __init__.py
      document_feature_extractor.py
      page_role_classifier.py
      recurring_furniture_classifier.py
      section_boundary_detector.py
      document_context_builder.py

    specialists/
      __init__.py
      text/
        __init__.py
        text_flow_analyzer.py
        paragraph_composer.py
        list_reconstructor.py
      tables/
        __init__.py
        table_region_detector.py
        table_topology_reconstructor.py
        table_cell_content_assigner.py
        table_quality_gate.py
      figures/
        __init__.py
        image_resource_inventory.py
        figure_composer.py
        graphic_structure_analyzer.py
        caption_reference_resolver.py
      notation/
        __init__.py
        notation_tokenizer.py
        script_attachment_analyzer.py
        expression_structure_builder.py
        inline_math_composer.py
        display_math_composer.py

    relationships/
      __init__.py
      native_outline_index.py
      native_link_index.py
      destination_resolver.py
      printed_toc_candidate_matcher.py
      cross_reference_candidate_matcher.py
      cross_page_continuation_resolver.py
      relationship_validator.py

    structure/
      __init__.py
      document_section_assembler.py
      canonical_id_allocator.py
      canonical_document_assembler.py
      reading_order_assembler.py

    integrity/
      __init__.py
      claim_evidence_index.py
      source_binding_validator.py
      transformation_validator.py
      completeness_reconciler.py
      certification_evaluator.py

    profiles/
      __init__.py
      document_archetype_profile.py
      quality_profile.py
      fixture_matrix.py

    observability/
      __init__.py
      pipeline_events.py
      pipeline_metrics.py
      failure_classifier.py
```

### 11.1 Ownership and dependency direction

- `application/` owns orchestration, stage ordering, run-scoped context and barriers. It coordinates stages; it does not contain PDF parsing or SQL.
- `contracts/` owns stable typed hand-offs. Stage implementations depend on contracts, not on each other's private models.
- `admission/` owns source identity and resource policy before capture.
- `capture/pymupdf/` owns the PyMuPDF adapter and page-worker boundary. Capture emits immutable source evidence; it does not create learning nodes.
- `inventory/` and `integrity/` own evidence accounting and validation. They do not mutate captured source facts.
- `normalization/` creates derived views and transformation records; it never overwrites archive evidence.
- `page/` owns page-scoped work and result envelopes.
- `context/`, `relationships/` and `structure/` own document-scoped reasoning and final assembly.
- `specialists/` own family-specific reconstruction. Each specialist consumes typed page evidence and returns typed results/claims.
- `profiles/` defines document archetypes, required capabilities and qualification fixtures.
- `observability/` emits stage events/metrics and classifies failures; it does not become a second persistence system.

Dependency direction is inward toward contracts and immutable evidence. Specialists must not import the application orchestrator, persistence repositories, SQLAlchemy models or Book ORM rows. The application/service boundary may coordinate pipeline execution with repository operations.

### 11.2 Existing code: inspect for ideas; recreate under V1

The current implementation is not already located under `pipeline/v1`. Verified source paths include:

- `pipeline/document/extraction/capture.py`, `extraction/models.py`, `extraction/archive.py` — existing PyMuPDF capture, evidence models and immutable archive.
- `pipeline/v1/mapper/pdfmapperpmp_to_cd_mapper.py` — V1-owned direct PyMuPDF-to-CanonicalDocument mapper (moved out of the legacy package).
- `pipeline/document/completeness.py` — current completeness/reconciliation implementation.
- `pipeline/document/segment.py`, `detect.py`, `resolve.py`, `verify.py`, `structure.py`, `table_contracts.py`, `table_topology.py`, `table_builder.py` and math modules — existing specialist/legacy pipeline logic to assess individually.
- `models/v1/document.py` — canonical V1 document contract.

P0 must classify existing logic as **useful algorithm to selectively recreate**, **useful concept but redesign required**, or **do not carry forward**. Do not modify, move, adapt or copy whole modules from `pipeline/document/` during V1 development. The old implementation remains intact until V1 has passed full qualification.

### 11.3 Persistence stays in the existing infrastructure boundary

There is deliberately **no `pipeline/v1/persistence/` package**. The verified persistence organization is:

```text
src/learning_platform/infrastructure/persistence/
  models/
    base.py
    document.py
    document_process.py
    processing_run.py
    ...
  repositories/
    base.py
    document.py
    document_process.py
    processing_run.py
    ...
  session.py
  engine.py
```

The existing pattern is SQLAlchemy `*Row` models under `models/` plus `*Repository` classes under `repositories/`, built on `BaseRepository` and passed an explicit session. Relevant existing lifecycle elements include `DocumentProcessingRunRow`, `DocumentProcessingRunArtifactRow`, `CanonicalSourceSnapshotRow`, `CanonicalDocumentRow`, `DocumentRepository` and `ProcessingRunRepository`.

The V1 pipeline must return serializable results and immutable artifact references; it must not import ORM rows, repositories, `AsyncSession` or session factories. The application/service layer owns the unit of work and calls the existing repositories to:
1. create/transition a processing run;
2. persist/select the canonical source snapshot with its source archive identity;
3. persist/retrieve the canonical output and any enabled diagnostic artifacts.

P6 should first prove whether existing run provenance/detail fields and the current artifact/snapshot rows can reference the required immutable archive and derived artifact manifests. Prefer **no schema change** if existing fields and content-addressed artifact storage meet the reload/query requirements. If a gap is demonstrated, make the smallest additive change to the existing row/repository pair and migration. Do not introduce a parallel repository family or generic artifact table by default. Book/application integration is explicitly deferred until after the PDF-to-canonical pipeline has passed its quality gates.

## 11.4 Existing implementation boundary

The existing `pipeline/document/` implementation is not a migration source to be moved or adapted during V1 development. It remains untouched until V1 passes full validation. P0 inspects it and its tests to understand prior decisions and identify useful algorithms. V1 implementations are recreated under `pipeline/v1/` against V1-owned contracts; selectively borrow a sound algorithm only after review, never copy a module wholesale. No compatibility re-exports or dual active implementations are planned. Replacement/retirement of the old pipeline is a separate step after V1 acceptance.

## 12. Canonical output contract

The pipeline produces exactly two canonical documents: direct-mapped baseline A and final specialized output B. Specialist stages produce intermediate artifacts and findings, not additional CanonicalDocuments. B is accompanied by its transformation lineage, baseline comparison, source archive reference and reconciliation/quality result. The pipeline does not create Book revisions, LearningUnits, concepts, objectives or StudyPlans. Those consumers may be integrated only after this pipeline has passed its offline qualification gates.

## 13. Cross-cutting invariants

1. One immutable source archive per source-processing identity; no second capture pass for reconciliation.
2. The direct PyMuPDF mapper creates the immutable source-grounded baseline CanonicalDocument; it is never overwritten.
3. All specialist stages contribute to one pipeline-produced CanonicalDocument B through the shared builder; intermediate stage results are artifacts, not additional CanonicalDocuments.
4. Specialist artifacts declare scope/coverage. Dependent specialists may consume prior qualified artifacts, but final B is always reconciled directly against immutable baseline A.
5. Source order, paint order, reading order, hierarchy and semantic relationships are separate.
6. Source observations are never overwritten by normalized or inferred content.
7. Every transformation records inputs, outputs, algorithm/version/configuration and scope.
8. Every material claim has evidence, owner, scope, alternatives/disposition and dependency references.
9. Every declared terminal accounting item has exactly one terminal disposition under its family cardinality rules.
10. Repeated furniture is classified, not deleted.
11. TOC and cross-reference matches remain candidates until endpoint resolution passes explicit gates.
12. A and B have distinct artifact identities; every A element has an origin ID and every transformed B element has a lineage-complete derived ID. Element correspondence is established through origin IDs and explicit transformation lineage.
13. All global relationships reference stable lineage-bearing endpoints and retain unresolved outcomes.
14. Partial success is explicit; no false document-wide certification.
15. Deterministic ordering and stable identity do not depend on worker completion order; split discriminators and merge-parent ordering are deterministic.
16. The source archive and original baseline remain immutable and are sufficient to diagnose/reprocess any stage result.
17. Every derived element ID preserves the complete origin-to-output transformation path, including multi-parent joins.

## 14. Implementation sequence and approval gates

Follow Part 14 P0–P7. The order is intentionally not the old Phase 2 → 3 → 4 → 5 → Phase 6 ordering:
- P0 freezes stage contracts, package ownership, source inventory and profile gates.
- P1 establishes capture/source identity and page-worker boundary.
- P2 and P3 establish minimum accounting and claim contracts before qualified specialist output.
- P4 proves one vertical capability end-to-end; then adds remaining families one at a time.
- P5 completes document-wide reconciliation and certification.
- P6 validates canonical-output persistence/reload and optional diagnostic artifacts.
- P7 qualifies the pipeline against an independently adjudicated offline corpus.

SD-18 page context can be pulled forward when page specialists need region context; SD-19 global relationships follow stable endpoints. Do not wait for all content families before proving one vertical slice, and do not build a universal framework without a working slice.

## 15. Open decisions for P0

- Qualify the capture-to-A mapping-fidelity report and its observation dispositions/target references.
- Qualify the A/B artifact identity, transformation lineage, scope/coverage and direct B-to-A reconciliation contract.
- Define V1-owned content types and the boundary between container, nodes, typed content payloads and relationships.
- Inspect existing extraction, specialist and completeness logic for ideas worth selectively recreating; do not modify or copy modules from `pipeline/document/`.
- Choose hybrid concurrency independently for each stage based on measured cost and ownership constraints.
- Define the evidence-driven specialist probe and how multiple specialists can apply to one page/region.
- Define opt-in page-targeted diagnostic artifact capture, including detailed math/table traces and retention limits.
- Select fixtures and acceptance criteria for text-first integrated flow, followed by tables.

**Approval rule:** this blueprint is an architectural target, not an implementation ticket. Each proposed contract and path must be confirmed against repository source and tests during P0.


## 13. CanonicalDocumentMould: baseline and pipeline initialization

The mapper is not fixed by its current implementation. The stable boundary is its versioned input/output contract. Capture is the only owner of PyMuPDF access and produces the sealed typed observation archive. The mapper consumes a serializable archive-backed observation view; it never opens the PDF or invokes PyMuPDF APIs.

**CanonicalDocumentMould** invokes the established mapper and validates its output. It is used twice, independently, with the same sealed observation set and mapper contract:

1. Create CanonicalDocument A, produce its mapping-fidelity report, validate it, and seal it.
2. Create a distinct CanonicalDocument B from the same observations. B starts the specialist pipeline and may be transformed; A remains sealed and is the reconciliation reference.

A and B are not created by sharing or copying mutable object graphs. The two mould invocations must produce equivalent initial canonical content, origin identities, source bindings and mapping-fidelity results, while retaining distinct artifact identities. B's later transformations derive new lineage-complete identities; they do not rewrite origin IDs or A.

### Independent mapper execution and testing

The mapper is a separately executable component. It accepts a versioned, serializable capture-observation input contract that can be supplied by (a) a production adapter reading the sealed archive or (b) deterministic fixture builders in unit tests. It does not require a live PyMuPDF document, pipeline orchestration, persistence, or a database. The fixture path exercises the same mapping implementation and schema validation as production; it is not a second mapper implementation.

Required independent mapper tests cover: deterministic output for identical input and mapper version; stable origin IDs; source-reference preservation; typed element/page projection; explicit zero/one/many mapping dispositions; reverse observation-to-element and element-to-observation lookup; malformed/partial input outcomes; and independent object graphs for repeated mould invocations. Archive-adapter integration tests verify exact observation hand-off separately.

The mould owns the lifecycle around mapper invocation: input validation, mapper version selection, output validation, mapping-fidelity report association, independent artifact identity, and A sealing. It does not perform semantic interpretation or specialist reconstruction.
