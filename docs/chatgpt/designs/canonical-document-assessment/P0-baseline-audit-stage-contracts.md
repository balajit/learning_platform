# P0 — Baseline Audit and Stage Contracts

**Status:** Repository baseline audited; proposed V1 stage contracts and execution boundaries documented. P0 design deliverable only; P0 exit review remains open for the explicit decisions listed below.  
**Branch:** `feat/dev_canonical_model_impl`  
**Audited HEAD:** `22162730e12b8dfbc41109e1419514592082c3bb` — `fix: harden PyMuPDF exploration output and relationships`  
**Audit date:** 2026-12-09  
**Scope:** PDF admission, PyMuPDF evidence capture, baseline mapping, specialist interpretation, canonical assembly, reconciliation and canonical output.  
**Authoritative design inputs:** Parts 15–23 in this directory, Canonical Document Contract v1, and SD-01 through SD-23 in `docs/chatgpt/ideas/solutions/`.

---

## 1. Executive summary

P0 is a repository inspection and contract-freeze phase. It must distinguish actual implementation from historical/legacy behavior, design proposals and missing V1 work. It does not authorize production code, model migrations, API changes, behavior changes or edits to the remaining legacy `pipeline/document/` implementation.

### 1.1 Verified current state

At the audited branch head:

- The V1 canonical contract exists in `src/learning_platform/models/v1/document.py`.
- The V1 direct PyMuPDF mapper exists in `src/learning_platform/pipeline/v1/mapper/pdfmapperpmp_to_cd_mapper.py`.
- The V1 package contains only package initializers and that mapper. There is no V1 capture coordinator, admission service, stage-contract package, orchestrator, inventory, claim system, page processor, specialist implementation, document-context resolver, reconciliation stage or certification evaluator yet.
- The existing extraction models, capture code, archive, legacy page-layout stages, table algorithms, math algorithms and completeness reconciliation live under `pipeline/document/`. They are reference material for selective recreation against V1 contracts, not active V1 modules to copy wholesale.
- Existing persistence has durable processing-run, canonical-source-snapshot and run-artifact-selection records, with Repository methods for run and snapshot lifecycle.
- The repository has 316 PDF fixtures: 69 PDFs directly under `tests/unit/fixtures/pdfs/` and 247 one-page PDFs under `m6_source_pages_20261130/`. The fixture corpus is useful but is not, by its count alone, proof of complete archetype coverage or independent adjudication.

### 1.2 Governing architecture decisions

The following 2026-12-08 decisions are authoritative and override conflicting historical text in earlier design sections:

1. **Two canonical documents only.** Direct PyMuPDF mapping produces immutable baseline A. All specialists collectively construct one specialized CanonicalDocument B. Specialists produce intermediate artifacts, not additional CanonicalDocuments.
2. **One V1 canonical contract.** Evolve `models/v1`; do not introduce another canonical envelope, parallel tree or legacy ContentBlock dependency.
3. **Dumb builder.** The canonical builder creates/accesses elements, sets typed payloads/properties and establishes requested relationships/order. It does not interpret PyMuPDF, infer meaning, reconstruct content or decide quality. Specialists own those decisions.
4. **Independent dimensions.** Structural hierarchy, reading order and spatial position are separate. Source order is not automatically reading order.
5. **Immutable source evidence.** A and the source archive are not rewritten by specialists. B may enrich and reorganize but remains traceable to A. Failed and uncertain transformations remain explicit.
6. **Direct reconciliation.** Final B is reconciled directly against A.
7. **V1 isolation.** New pipeline work belongs under `src/learning_platform/pipeline/v1/`. Existing `pipeline/document/` remains untouched until V1 is fully qualified. Do not copy modules wholesale or create compatibility shims.
8. **Scope boundary.** The implementation ends at a quality-gated CanonicalDocument. Book projection, application integration, downstream learning workflows, production migration and rollout are later work.
9. **OCR excluded.** Scanned/image-only pages retain their captured image/resource evidence and receive explicit unavailable/unsupported text outcomes. No OCR recognition is part of V1.
10. **Hybrid parallelism.** Concurrency is chosen by stage and evidence/measurement, not by a blanket process-per-page rule.
11. **Diagnostics opt-in.** Normal diagnostic artifact capture is off. It must be possible to retain a complete serializable trace for a selected page, with particularly detailed math and table traces.

### 1.3 P0 conclusion

The current V1 implementation is an initial model-and-mapper foundation, not an end-to-end pipeline. The highest-risk P1 prerequisite is a single, unambiguous identity and evidence-reference chain connecting verified source bytes, the immutable capture archive, page extraction records and baseline A. The current mapper and legacy archive models do not yet share that identity contract directly.

The P0 contract baseline is documented below. Before P1 implementation begins, the owner should approve the identity/capture decisions in §13 and the remaining P0 exit conditions in §16.

---

## 2. Repository baseline and ownership map

### 2.1 V1-owned implementation already present

| Concern | Verified path | Current responsibility | P0 assessment |
|---|---|---|---|
| Canonical model | `src/learning_platform/models/v1/document.py` | V1 element hierarchy, typed payload union, page/native-object records, source addresses, order sequences, extraction binding and graph validation | Exists; contract needs source-binding and immutability qualification |
| Direct mapper | `src/learning_platform/pipeline/v1/mapper/pdfmapperpmp_to_cd_mapper.py` | Maps a PyMuPDF Document-like object to baseline CanonicalDocument | Exists; currently performs its own PyMuPDF reads and is not bound to the extraction archive |
| Mapper tests | `tests/unit/pipeline/v1/mapper/test_pdfmapperpmp_to_cd_mapper.py` | Mapper behavior and source-observation tests | Exists; no V1 capture/archive integration test suite |
| Model tests | `tests/unit/models/v1/test_document.py` | Typed hierarchy, valid/invalid parent-child relationships and serialization | Exists |

The V1 mapper currently maps page metadata/geometry, text blocks and spans, image blocks, table candidates, words, raw characters, text-trace summaries, paint-operation summaries, image resources/occurrences, links, annotations, widgets, drawings and document outline entries. It keeps provider block order distinct from verified reading order and leaves table candidates unresolved rather than projecting duplicate table text.

Important mapper limitations are recorded in §4. The mapper is a source projection, not a specialist pipeline.

### 2.2 Existing legacy implementation — reference only

| Concern | Existing path(s) | Verified behavior available for study | V1 treatment |
|---|---|---|---|
| Source verification and runner | `pipeline/document/runner.py` | Verified private source copy for receipt-backed integrity, source hashing, per-unit execution and resume behavior | Recreate only required admission/run behavior under V1 contracts |
| Extraction contracts | `pipeline/document/extraction/models.py` | Frozen evidence models, source references, page/document extraction, coverage, transformations and inventories | Reuse concepts selectively; V1 owns its contract types |
| PyMuPDF capture | `pipeline/document/extraction/capture.py` | Page geometry, rawdict/dict/words, image resources/occurrences, drawings, tables, links, annotations and widgets | Recreate/extend under V1 capture ownership; do not make this legacy path a second active V1 writer |
| Archive | `pipeline/document/extraction/archive.py` | Manifest, page outcomes, content-addressed image assets, atomic write, digest validation and reload | Reuse proven archive semantics through a V1-owned boundary |
| Resource budgets | `pipeline/document/extraction/limits.py` | Extraction and table-reconstruction bounds | Define V1 processing-profile limits from measured family needs |
| Page segmentation | `pipeline/document/segment.py` | Text atom/line/block segmentation, geometry and provisional grouping | Algorithm reference only |
| Detection | `pipeline/document/detect.py` | Table, figure, OCR and math candidate detection with provider seams | Algorithm reference only; OCR excluded in V1 |
| Resolution | `pipeline/document/resolve.py` | Conflict resolution and page-local repair/grouping | Algorithm reference only |
| Verification/emission | `pipeline/document/verify.py`, `emit.py`, `structure.py` | Page checks and legacy canonical projection | Contract and algorithm reference only |
| Table algorithms | `pipeline/document/tables.py`, `table_contracts.py`, `table_topology.py`, `table_builder.py`, `inferred_grid.py` | Candidate inspection, physical/logical topology, ownership, cardinality and table construction | Selectively recreate against V1 types; no wholesale copy |
| Math algorithms | `pipeline/document/math_helper.py`, `math_reconstruction.py`, `markers.py` | Tokenization, symbol vocabulary, structural parsing and explicit reconstruction outcomes | Selectively recreate against V1 types; no wholesale copy |
| Completeness | `pipeline/document/completeness.py` | Archive identity, inventory, source-reference, transformation, topology and projection reconciliation | Reuse the invariants; do not create a second active completeness framework |
| Pagewise runner | `pipeline/pagewise/worker.py`, `pipeline/pagewise/layout.py` | Legacy prescan, page/unit persistence and layout processing | Reference only; not the V1 orchestrator |

The legacy implementation is substantial and contains valuable domain knowledge. Its size or test coverage does not make it a V1 implementation. V1 must preserve the proven invariants while changing ownership and contracts deliberately.

### 2.3 Persistence boundary already present

Verified entities and repositories:

- `DocumentProcessingRunRow`, `CanonicalSourceSnapshotRow`, `DocumentProcessingRunArtifactRow` in `infrastructure/persistence/models/processing_run.py`.
- `CanonicalDocumentRow` in `infrastructure/persistence/models/document.py`.
- `ProcessingRunRepository` and `DocumentRepository` under `infrastructure/persistence/repositories/`.

The run row stores source/input digests, source archive ID and provenance/detail JSON. The canonical source snapshot stores source digest/archive ID and serialized canonical source data. The run artifact row selects a source snapshot and optional Book revision/study-plan version; it is not a generic arbitrary stage-artifact blob store. Repository methods provide run creation/transitions, snapshot creation, artifact selection and guarded publication.

**Boundary decision:** V1 stages return typed serializable results and artifact references. They must not import ORM rows, repositories, SQLAlchemy sessions or session factories. Persistence remains in the application/service boundary. P6 decides whether the current storage/artifact facilities can also support opt-in page-targeted diagnostic traces; do not assume the run-artifact selection row itself stores those traces.

---

## 3. Current-state behavior trace

### 3.1 Admission and source identity

**Verified legacy behavior**

- The legacy runner has a private-copy helper that hashes the exact bytes copied and checks an expected SHA-256 for receipt-backed resource processing.
- The processing-run schema records source and input digests, source archive identity and provenance.
- The mapper accepts a caller-provided document ID or derives a fallback ID from the supplied source string.

**Gap for V1**

The V1 mapper's fallback hash is over the source string, not the verified PDF bytes. A path/URL is a locator, not a content digest. V1 admission must hash the exact immutable bytes that are subsequently opened and processed. Logical document identity, processing-run identity, source content identity and capture identity must remain separate.

### 3.2 Capture and archive

**Verified legacy behavior**

- `capture_page()` creates a typed page capture from rawdict, dict and words; records page boxes, rotation and coordinate transforms; captures image resources and occurrences, drawings, table candidates/cells, links, annotations and widgets; and records provider/engine versions, coverage, failures and deterministic extraction identity.
- `capture_document()` captures document metadata, outline/TOC, embedded-file names, named destinations, optional-content information, security facts and page evidence when supplied.
- `build_extraction_archive()` externalizes image payloads to content-addressed assets and records source/evidence digests, runtime versions and extraction configuration.
- Archive writing is atomic and refuses an existing destination. Reload verifies the evidence digest and each externalized asset digest/size.

**Gaps for V1**

- There is no V1 capture package or V1 archive coordinator yet.
- The legacy page capture does not currently capture every evidence family described by the SD set. In particular, the inspected capture path does not persist full text-trace character/glyph observations, bbox-log paint events, a page font-resource inventory/font-program evidence, or the extended drawing clipping/group records and non-path paint events described by SD-17/SD-23. The V1 mapper separately records only a summary of text-trace runs and bbox-log operations; that is not equivalent to a complete capture archive for those families.
- The capture path calls rawdict, dict and words as separate page extraction operations. The uppercase `SD-11-pymupdf-capture-api-and-flags.md` recommends using one explicitly configured TextPage where applicable so related text views share the same flags/configuration. P1 must resolve this against the pinned PyMuPDF 2.2 API and the exact required evidence; do not add a second hidden extraction pass.
- SD-02/SD-03 also identify PyMuPDF 2.2 integrated layout outputs (`Document.to_json()`, `to_markdown()` and `to_text()`) as separate derived interpretations. They must not replace direct `sort=False` page observations or be mislabeled as raw source evidence. P1 must decide which output is needed and record its origin/configuration separately.
- The current legacy coverage vocabulary has observed/absent/partial/unsupported/failed. P2 requires a richer distinction including unavailable, not applicable and not checked. V1 must not encode these states as an empty successful result.

These are V1 capture design requirements, not authorization to change the legacy capture module.

### 3.3 Baseline mapper A

**Verified behavior**

- The mapper iterates physical pages and maps source-backed text spans into paragraph/text-segment hierarchy.
- It records source block order as a page-scoped sequence and explicitly says this is provider extraction order, not verified visual reading order.
- It compares rawdict and dict block count/type/geometry alignment and marks alignment unverified when they do not match.
- It preserves table candidates and cell geometry as unresolved native objects; original page text remains the text projection until cell ownership is established.
- It maps native observations and outline entries into V1 records.
- It uses deterministic UUID5 node IDs derived from a positional source address.

**Verified gaps**

1. The mapper receives a live PyMuPDF document and re-queries page APIs; it does not consume a sealed archive or a shared typed capture bundle.
2. V1 `SourceAddress` contains provider, document ID, page, element type, native position and stable ID, but no extraction ID/archive reference. Legacy `SourceReference` includes an extraction ID. Their stable-ID schemes are not interchangeable.
3. The mapper's default document ID is derived from the source string, not source bytes.
4. The V1 `ExtractionBinding` exists, but the inspected mapper does not populate it from an archive manifest.
5. A failed page load becomes a diagnostic string and the mapper continues; the resulting page inventory does not itself carry the archive's per-page captured/failed/unavailable outcome.
6. Text-trace and paint-order records are summaries, not complete raw trace/paint evidence.
7. The mapper directly constructs elements; no shared dumb V1 canonical builder exists yet.
8. The canonical model is a mutable Pydantic model by default. Baseline A's immutability is currently an architectural lifecycle rule, not enforced by the model's object graph.

**P0 decision:** baseline A must be mapped from the same source-addressed capture facts used to build the immutable archive. If A requires a PyMuPDF facet not yet captured, add that facet to the declared capture contract rather than silently performing an independent second extraction. The archive and A must share source/page/extraction identity and be cross-checkable.

### 3.4 Legacy specialist behavior

The legacy runner currently runs page work through segment → detect → resolve → verify, with document/unit context sampled before page processing and emitted layouts persisted per page. The V1 plan deliberately does not reuse this runner or its legacy PageLayout as the V1 stage contract.

Existing specialist algorithms are candidates for selective recreation. Their output types, mutation behavior, global state, concurrency assumptions and source-lineage behavior must be audited individually before any algorithm is adopted.

---

## 4. Canonical V1 contract assessment

### 4.1 Strengths already implemented

The current V1 model establishes:

- One typed `DocumentElement` hierarchy with a discriminated typed payload union.
- Explicit parent and ordered child IDs.
- Structural containers that may have no payload.
- Heterogeneous block and inline content in table cells and list items.
- Explicit page records, geometry, source addresses, native-object records and order sequences.
- A separate reading-order object whose status can remain `not_established`.
- Graph validation for unique IDs, exact root membership, parent/child consistency, allowed child types, cycles, reachability and order-sequence references.
- An `ExtractionBinding` / `ExtractionCompleteness` vocabulary in the V1 model.

This resolves the earlier container/content composition question. Do not reopen it by creating a second tree or wrapper hierarchy.

### 4.2 Contract gaps to close through V1 evolution

| Gap | Evidence | Required contract decision |
|---|---|---|
| Archive-to-canonical binding | `ExtractionBinding` exists but mapper does not populate it | Bind A and B to the exact manifest/archive/evidence/source digests and page extraction outcomes |
| Source reference scope | V1 SourceAddress omits extraction ID; legacy SourceReference includes it | Define one stable source-address mapping that identifies the exact capture and native position |
| Source content identity | Mapper fallback hashes a source string | Use verified source-byte SHA-256; keep logical document ID separate |
| Baseline immutability | Pydantic model and nested collections are mutable by default | Define a sealed snapshot boundary (immutable serialized artifact / defensive immutable view); do not rely on naming alone |
| Coordinate provenance | V1 PageGeometry/SpatialBounds declare a coordinate space but are smaller than the legacy transform record | Preserve page boxes, rotation, original/normalized/display frames and transform matrices wherever used; never compare unlike frames |
| Generic dictionaries | Text style, element metadata and native-object payload use dictionaries | Keep provider evidence at the adapter boundary; introduce typed fields only where an SD or concrete specialist invariant requires them; avoid a speculative metadata framework |
| Typed claims/transforms | No V1 claim or transformation contracts yet | Define under P3 with stable IDs, version/config, exact input/output refs and explicit uncertainty |
| Page outcomes | Mapper diagnostics do not replace per-page outcome records | Canonical binding must reflect every requested page's captured/failed/unavailable outcome |
| Canonical construction | No shared builder implementation yet | Add the smallest dumb builder when V1 stage construction starts; interpretation remains in specialists |

The model already permits the one-hierarchy composition required by SD-12 mixed table-cell content. That is a strength, not a reason to add a second table-cell content model.

---

## 5. Proposed V1 stage contracts

These are logical contract boundaries, not a commitment to create one Python file/class for every name. P0 should freeze ownership and semantics first; implementation can combine contracts when that avoids unnecessary abstractions.

| Contract | Producer | Consumers | Required content and invariants |
|---|---|---|---|
| `SourceAdmission` | Admission boundary | Capture coordinator | Exact source SHA-256 and byte size; immutable verified source handle/path; logical document ID; access/processing profile; admission outcome and resource-limit findings. A path is not a digest. |
| `CaptureArchive` | Capture coordinator/archive builder | Mapper, inventory and specialists | One immutable archive ID; manifest/evidence digest; provider/engine/schema/config identity; assets by content digest; explicit page outcomes; source-addressable observations. One authoritative raw evidence archive. |
| `SourceObservationIndex` | P2 inventory stage | Page processors, specialists, reconciler | Derived only from sealed archive; stable source refs; family and scope; capture status; no source mutation or silent omissions. |
| `PageWorkItem` | Work-manifest builder | Page workers | Archive ID, page extraction ID, physical page index, geometry/context refs, processing profile/config digest, bounded work scope and deterministic work identity. Printed page labels are separate. |
| `PageAnalysisResult` | Page coordinator/specialists | Document context, relationship resolution, B builder | Page identity/geometry, region inventory, family results, page-local order sequences with origin/status, claims, alternatives, source bindings, transformations, accounting refs and quality findings. No live PyMuPDF objects. |
| `DocumentContext` | Document-context stage | Relationship resolver and B builder | Versioned page summaries, page-role hypotheses, recurring-furniture candidates, section/unit candidates, page labels, navigation indexes and unresolved context findings. Hypotheses retain evidence/scope. |
| `RelationshipSet` | Relationship specialists/resolver | B builder, verifier | Typed relation kind, exact source/target endpoint refs, owner, evidence, resolution status and uncertainty. Continuation, containment, reading order, source link, printed reference and proximity are distinct. |
| `SpecialistStageArtifact` | Each specialist | Dependent specialists, B builder, diagnostics | Stage ID/version, schema version, input artifact refs/digests, scope, coverage, claims, alternatives, transformation manifest, findings and deterministic artifact digest. It is not a CanonicalDocument. |
| `CanonicalDocument A` | Direct PyMuPDF mapper | Specialists and final reconciler | Immutable, source-grounded baseline under the existing V1 contract; exact archive binding; original positions and provider observations; source order not promoted to reading order without evidence. |
| `CanonicalDocument B` | Shared builder, directed by specialists/assembler | Reconciler, certifier and output boundary | One specialized document under the same V1 contract; derived hierarchy/order/relationships; all derived elements trace to A/archive via bindings and transformations; A is never mutated. |
| `ReconciliationReport` | Integrity stage | Certifier and output boundary | Identity-level comparison of B directly against A; per-family dispositions/cardinality, unsupported/unavailable coverage, loss/duplication/unsupported-invention findings and exact evidence refs. |
| `CertificationResult` | Certification evaluator | Canonical output boundary | Profile-scoped capability statuses for capture, preservation, projection, structure, reconciliation and serialization. No single unqualified “PDF supported” boolean. |

For every implemented contract, record schema version, required/optional fields, ownership/mutability, stable identity, serialization, error semantics, retry/replay semantics and producer/consumer. Prefer typed fields and explicit unions to generic dictionaries for claims, dispositions and transformations.

### 5.1 Identity domains

Do not overload one ID for several purposes. The contract must distinguish:

1. **Logical document ID:** stable application identity for the document.
2. **Source content ID:** SHA-256 of exact verified PDF bytes.
3. **Processing-run ID:** one execution/configuration attempt.
4. **Archive ID and evidence digest:** one immutable captured evidence package.
5. **Page extraction ID:** one page capture under a specific capture/config/runtime identity.
6. **Source reference:** exact provider observation locator, scoped to the page extraction/archive.
7. **Canonical element ID:** deterministic identity of a projected element within the baseline/specialized output rules.
8. **Stage artifact ID:** deterministic identity of a specialist result and its inputs/configuration.
9. **Claim ID and transformation ID:** stable, scoped identities for material decisions and derived changes.

Physical page index, printed page label, provider enumeration index, PDF xref, resource identity and visible occurrence identity are distinct facts. Do not use xref, digest, bbox or visual similarity alone as a universal occurrence ID.

---

## 6. Stage dependency graph and execution barriers

The target graph is a DAG with page and document scopes. The diagram below is logical; it does not prescribe a specific orchestration library.

~~~text
SourceAdmission
      |
      v
DocumentOpenAndDocumentFacts
      |
      v
PageWorkManifest
      |
      v
PageCaptureWorkers  <---- bounded, isolated, independently restartable
      |
      v
CaptureArchiveSealAndReloadCheck
      |
      +-----------------------------+
      |                             |
      v                             v
BaselineMapperA              SourceObservationIndex
      |                             |
      +--------------+--------------+
                     |
                     v
       CoordinateNormalization / PageSummaries
                     |
                     v
        InitialDocumentContextSnapshot
                     |
                     v
       P3 Claim / Evidence Contracts Available
                     |
                     v
         Page-Local Specialist DAG (P4)
        /       |        |        \
       v        v        v         v
     Text     Tables   Figures  Notation
       \        |        |         /
        +-------+--------+--------+
                     |
                     v
             PageQualityGates
                     |
                     v
          Document-Wide Context (P5)
                     |
                     v
         Global Relationship Resolution
                     |
                     v
       Shared Builder Assembles Canonical B
                     |
                     v
         Reconcile Final B Directly to A
                     |
                     v
      Structural / Evidence / Profile Gates
                     |
                     v
       Deterministic Canonical Serialize/Reload
                     |
                     v
        Qualified CanonicalDocument Output
~~~

### 6.1 Dependency rules

- Admission and exact source identity precede any PyMuPDF read.
- Document-level facts and page manifest precede page work.
- Each page worker consumes one immutable source identity and returns plain serializable data. It does not share live PyMuPDF objects with another worker.
- The archive is sealed and verified before inventory/specialist consumers treat it as authoritative.
- Baseline A and source inventory derive from the same capture identity/evidence. They may be scheduled independently only after the shared capture facts are available.
- P2 inventories are derived from the sealed archive, not from B or a semantic PageLayout.
- P3 claim/evidence contracts are available before specialist output can be qualified.
- Page-local specialists may run independently where their evidence dependencies permit. A specialist may consume a qualified intermediate artifact from an earlier specialist; this dependency must be explicit.
- Table work follows SD-10 candidate region/boundary assessment → SD-11 topology → SD-12 cell content ownership/composition.
- Notation work follows the declared dependencies among SD-05 recognition, SD-06 script-position evidence, SD-07 expression structure, SD-08 inline interleaving and SD-09 display layout. Neutral geometry evidence must not be mislabeled as mathematical meaning.
- Figure work preserves modality and ownership: SD-13 region candidates, SD-14 source representation, SD-15 composition, SD-16 caption/reference associations and SD-17 vector/paint evidence. Exact ordering is dependency-driven, not destructive.
- SD-18 page spatial context can be pulled forward as shared page context, but cannot override specialist structure or claim semantic reading order from geometry alone.
- Document-wide page roles, recurring furniture, section boundaries, cross-page continuation, printed TOC/index candidates and navigation resolution wait for stable page/region endpoints and page summaries.
- Final B assembly consumes qualified specialist artifacts. It does not rerun extraction or specialist recognition.
- Final reconciliation compares B directly with immutable A, not merely with the most recent intermediate result.
- Serialization/reload and certification occur after B is assembled and reconciled.

### 6.2 First integrated vertical slice

P4 has two activities:

1. Independently implement and validate all required specialist components and the evidence-driven specialist probe. The probe may select multiple applicable specialists for one page/region, explains its evidence/reasons and uncertainty, and is not semantic proof.
2. Build the first integrated vertical slice using text flow and paragraphs. Tables are the first complex specialist slice.

Do not start by building a generic plugin framework. A fixed DAG and explicit typed protocols are preferred unless real dynamic registration requirements emerge.

---

## 7. Transformation registry

Every transformation that changes content, grouping, hierarchy, position interpretation, order or relationship must be recorded. It must identify:

- transformation ID and schema version;
- owner/stage and exact algorithm/version;
- configuration/profile digest and provider/runtime identity where relevant;
- exact input source/artifact refs and output refs;
- transformation type, reason and assessment;
- coordinate-frame inputs/outputs and transform chain where geometry is affected;
- whether content, grouping, hierarchy, ownership, order or relationships changed;
- claim IDs, alternatives and unresolved status where interpretation is material;
- deterministic/idempotency identity and replay behavior.

| Transformation family | Examples | Required guard |
|---|---|---|
| Coordinate conversion | PDF bottom-left to MuPDF top-left; unrotated to displayed; local table/figure basis | Preserve original geometry; name both frames and matrices; compare only compatible frames |
| Text normalization | whitespace/ligature normalization, dehyphenation, display text | Preserve raw text and exact atom lineage; never use normalized output as baseline evidence |
| Text grouping | character/span/line → text run/paragraph/list | Preserve atom identities and original sequence; uncertain joins/splits remain explicit |
| Reading-order derivation | provider order → region/page candidate order | Keep source extraction, text-trace paint and derived reading sequences separate |
| Table reconstruction | region boundary, topology, physical-to-logical slots, cell content assignment | Preserve competing topologies, empty/merged/unresolved slots and exact source ownership |
| Image/figure reconstruction | resource/occurrence association, panels, component grouping, captions | Resource, occurrence, payload, decoded pixels and figure composition remain distinct |
| Vector reconstruction | path grouping, primitive/paint interpretation | Retain raw path and paint evidence; do not claim complete vector coverage from get_drawings alone |
| Notation reconstruction | tokenization, script attachment, fraction/radical/matrix structure, inline/display grouping | Preserve lexical source atoms and neutral geometry; position does not prove mathematical role |
| Page/document structure | page role, furniture disposition, section hierarchy | Keep source content; classification is a claim with document-wide evidence |
| Cross-page relationships | continuation, TOC/index candidate, link destination | Physical adjacency or matching page number alone is not proof |
| Canonical projection | specialist result → B element/relationship | Exact target IDs, source bindings, claim and transformation lineage; A unchanged |

A failed or uncertain transformation does not erase its inputs. A repair creates a new versioned result with a link to the original result and repair operation.

---

## 8. Source-family inventory and terminal accounting

The capture observation inventory and family-specific terminal accounting inventory are separate.

- **Capture observation inventory:** every observation/facet the declared capture profile reports, including failures, partial results and unavailable/unsupported APIs.
- **Terminal accounting inventory:** the units a particular specialist/reconciliation contract promises to account for. One observation may contribute to several hypotheses; several observations may compose one canonical element. Do not assume one observation maps to one node.

Each terminal accounting item receives exactly one terminal disposition for its declared contract. The disposition may map to zero, one or many canonical targets according to an explicit family cardinality policy. Counts alone are not sufficient; reconcile identities and links.

| Source family / SDs | Capture observations to preserve | Candidate terminal accounting unit | Cardinality and non-loss rule |
|---|---|---|---|
| Character/text identity and fonts (SD-01, SD-23) | Raw Unicode/character observations, text runs/spans, font/style fields, font resources/uses, glyph IDs/metrics when available | TextRunAtom for text-flow accounting; separate resource/use/glyph units where the font contract requires them | Character, glyph, font resource and Unicode value are distinct. Do not infer a missing character code/CID or join font resources by loose name matching. |
| Text order/grouping/geometry (SD-02–SD-04) | Rawdict/dict/words, line/span hierarchy, source sequence, text-trace sequence where captured, bbox/origin/direction/writing mode and coordinate context | Source text atom plus explicit order/grouping claims | Multiple order sequences remain separate. Grouping may be many-to-one; every source atom remains traceable. Geometry is not semantic meaning. |
| Mathematical/scientific notation (SD-05–SD-09) | Character/run evidence, font/style, geometry, drawings and paint evidence, line/paragraph context | Notation token/atom and supported expression components/relationships | Many-to-many composition; preserve unresolved lexical alternatives. Script position is not exponent semantics. Inline math consumes only its exact source atoms; display lines remain individually traceable. |
| Tables (SD-10–SD-12) | Candidate regions, boundary strategies, native rows/cells, extracted text projection, cell geometry, page text atoms and drawings | Candidate region; physical slot; accepted logical cell; source text ownership unit | Keep native/alternative topology. Empty, merged, missing-geometry, extraction-failed and unresolved slots are distinct. Cell content may be heterogeneous; text ownership must be evidence-backed and reconciled. |
| Images and figures (SD-13–SD-16) | Image resources, each occurrence, encoded payload, decoded pixels, masks, transforms, vector/text components, labels/captions/references | Resource, occurrence, figure region/component, panel and relationship units | A resource may have many occurrences; a figure may have many modalities; one occurrence is not automatically a figure. Do not deduplicate by xref/hash/bbox alone. |
| Vector/paint (SD-17) | Drawing records/items, paint attributes/order, clipping/group records, bbox-log paint events and non-path paint events | Source drawing/primitive/paint event and qualified component group | Grouping/splitting is many-to-many with lineage. get_drawings alone is not total page-graphics coverage. |
| Page spatial organization (SD-18) | Page boxes, rotation, frames, region candidates, geometry and spatial relationships | Page and region facets; spatial relation claims | Spatial position, hierarchy and reading order are independent. Preserve discontiguous regions and coordinate frames. |
| Cross-region/cross-page relationships (SD-19) | Native links/actions, outlines/destinations, page labels, printed references/TOC/index, page/region endpoints | Each native navigation item and each declared relationship/endpoint resolution | Source link, printed mention, proximity and continuation are distinct. Unresolved targets remain accounted for; do not invent hyperlinks. |
| Ambiguity/evidence (SD-20) | Evidence class, positive/negative/counter evidence, independence and scope | Material claim and each materially distinct alternative | Claim-level uncertainty; no universal confidence scalar or majority vote over correlated APIs. Abstention is a valid outcome. |
| Provenance (SD-21) | Exact source/archive/page refs, original observations, canonical bindings and transformations | Source observation, transformation and canonical binding | Preserve original observations and positions; source locator strength must be honest. Do not create a second source archive. |
| Completeness (SD-22) | Capture coverage, inventory identity, source dispositions, canonical targets and failures | Family-specific terminal accounting item | Exactly one terminal disposition per item under its family policy; report capture, preservation, projection and certification separately. |
 
### 8.1 Coverage vocabulary

V1 coverage must distinguish at least:

- observed and checked;
- checked and absent;
- partially observed;
- capture failed;
- capability unsupported;
- capability unavailable;
- not applicable;
- not checked.

A missing candidate after a successful check is not the same as a failed API. A failed page is not an empty page. A document-level success must not conceal a page/facet failure.

### 8.2 Existing vocabulary and required evolution

Legacy extraction coverage currently has observed/absent/partial/unsupported/failed. Legacy completeness has accounting outcomes represented/transformed/excluded/unsupported/failed/unresolved/not_applicable and statuses complete/complete_with_warnings/partial/failed. These are useful references, but P2 must define the V1-owned coverage and disposition types, including unavailable and not-checked states. Do not persist generic dictionary values as the authoritative contract.

---

## 9. Claims, evidence and ambiguity contract baseline

P3 is gated on P0–P2 and uses SD-20 as the authority. Persist material claims that can change canonical meaning, ownership, hierarchy, order, navigation or student interpretation. Do not turn every low-level heuristic score into a durable claim.

A material claim must identify:

- stable claim ID and schema version;
- claim type and domain owner;
- scope (source, page, region, node, relationship or document);
- typed subject/predicate/object or domain payload;
- supporting evidence references and evidence class;
- method, algorithm/version and configuration identity;
- dependencies on other claims;
- alternatives and counter-evidence;
- qualitative assessment and disposition;
- unresolved/abstention/review reason;
- affected outputs and transformation references.

Evidence quality is multidimensional. Distinguish observation certainty, interpretation support, alternative ambiguity, capture coverage, decision disposition and calibration validity. Uncertainty belongs to the claim it affects and propagates only along declared dependencies. A numeric confidence value is allowed only after task/population-specific calibration. Agreement among correlated PyMuPDF APIs is not independent corroboration.

Required dispositions must support established, tentative/qualified, contradicted, unresolved, abstained and review-required outcomes as finalized by the P3 contract. A specialist must not convert uncertainty into an invented structure merely to produce a complete-looking tree.

---

## 10. Quality gates and failure semantics

A gate is a named invariant with stage, inputs, evidence, finding codes, severity and pass/blocked semantics. Do not implement gates as scattered booleans or arbitrary aggregate scores.

### 10.1 P0 design gates

| Gate | Pass condition | Block condition | Audit status |
|---|---|---|---|
| P0-G1 Source trace | Every target stage maps to a verified current behavior or an explicit gap | Invented or unverified capability | **Pass** — current-state map in §§2–4 |
| P0-G2 Contract ownership | One owner and authoritative source for each artifact | Duplicate archive/tree/inventory or unclear mutation owner | **Pass with P1 identity work** — contract catalog in §5; archive/source-reference seam remains a P1 blocker |
| P0-G3 Stage DAG | Dependencies, barriers and page/document scopes are explicit and acyclic | Hidden dependency or completion-order-dependent result | **Pass** — §6 |
| P0-G4 Transformation lineage | Every allowed transformation has exact input/output provenance requirements | Untraceable normalization, grouping, join or reordering | **Pass** — §7 |
| P0-G5 Accounting | Family-specific terminal units/cardinality and coverage states are defined | Count-only reconciliation or universal 1:1 assumption | **Pass at design level** — §8; P2 implements and qualifies it |
| P0-G6 Quality semantics | Stage gates and failure scope are explicit | Warning silently treated as pass or uncertainty silently discarded | **Pass at design level** — §10.2 |
| P0-G7 Parallelism | Worker isolation, bounded resources and deterministic merge are defined and runtime-validated | Shared live PyMuPDF handles, unbounded work or nondeterministic merge | **Open** — policy defined in §11; benchmark/qualification required before P1 concurrency is frozen |
| P0-G8 Global context | Furniture, page roles, units, TOC/link resolution and continuation have evidence rules | Page-local guess presented as document truth | **Pass at design level** — §§6 and 8; P5 implementation later |
| P0-G9 Consumer boundary | Canonical output boundary and deferred consumers are explicit | Book/application behavior silently enters the PDF pipeline | **Pass by scope correction** — Book projection is explicitly later work, superseding the older Part 16 consumer-mapping gate |
| P0-G10 Rollout/compatibility | V1 isolation, schema identity and non-destructive branch strategy are explicit | Assumed production migration or legacy mutation | **Pass by scope correction** — no production migration/compatibility layer in this plan; production replacement is a separate future activity |

### 10.2 Runtime stage gates

| Stage | Required gate examples |
|---|---|
| Admission | Exact source digest/size; verified bytes; page/size/resource limits; encrypted/malformed handling explicit |
| Capture | Every requested page has captured/failed/unavailable outcome; each requested facet has coverage; provider/engine/config recorded |
| Archive | Evidence and asset digest/size parity; deterministic serialization; atomic seal/reload; no mutation after seal |
| Inventory | Stable unique source refs; observation inventory derived only from archive; family declarations and terminal units explicit |
| Normalization | Every bound declares coordinate space; transform chain and round-trip tolerance retained; inputs never overwritten |
| Specialist | Exact source ownership; domain invariants; bounded ambiguity; alternatives/abstention; resource limits; deterministic output |
| Page verification | Geometry/topology/atom accounting/graph invariants and claim evidence pass for the declared capability |
| Document context | Global claims cite multi-page/context evidence; furniture retained as source content with explicit disposition |
| Relationships | Endpoints exist; relation kind is explicit; source links differ from textual mentions; unresolved targets remain explicit |
| Assembly | One B only; all derived elements have lineage to A/archive; builder performs construction only |
| Reconciliation | No unexplained loss, duplication, unsupported invention or malformed structure; family cardinality reconciles |
| Certification | Profile-specific capability results; optional unsupported facets do not silently become certified |
| Output | Deterministic serialization/reload; digest and graph parity; source bindings and stage lineage preserved |

Warnings, partial outcomes, unsupported capability and hard failure must remain distinct. An optional capability failure need not block an unrelated capability unless the selected profile declares it mandatory.

---

## 11. Parallelism and resource-boundary decision record

### 11.1 What exists today

The legacy runner uses `asyncio.to_thread()` for page work. Each page task opens its own PyMuPDF document handle, captures the page and runs segment/detect/resolve/verify. Results are returned in the input page order by `asyncio.gather()`. The runner processes document units sequentially. This is evidence of an existing thread-based pattern, not proof that it is the correct or safe V1 concurrency policy.

The inspected unit worker gathers all pages in a unit without an explicit per-page semaphore. Unit partitioning can bound work when max_pages is configured, but the page gather itself is not an independently bounded worker queue.

### 11.2 V1 policy

| Work | Scope | Initial policy | Reason / qualification |
|---|---|---|---|
| Source verification and document metadata | Document | Sequential | Establish one verified byte identity and one document-level context |
| PyMuPDF page capture | Page | Isolated workers, bounded chunks; compare thread and process execution on pinned PyMuPDF/MuPDF | Never share live Document/Page/pixmap objects; each worker opens its own handle; do not choose process-per-page without measurement |
| Archive assembly/seal | Archive/document | One coordinator/writer | Single authoritative manifest, stable page order, deduplicated content-addressed assets and atomic seal |
| Baseline A projection | Page facts/document output | Deterministic mapping from the same captured evidence; merge by physical page index | No second independent capture pass; canonical ID allocation is not a page-worker responsibility |
| Pure specialist analysis | Page/family | Parallel where inputs are immutable/serializable and benchmarks justify it | Specialist output must be deterministic independent of worker completion order |
| Document context and cross-page relationships | Document | Barrier then document-level resolution | Requires the complete page set and stable endpoints |
| Canonical B assembly | Document | Deterministic coordinator/builder | One B, stable IDs and ordered merge |
| Reconciliation/certification | Document/profile | Independent read-only pass after B | Avoid validating while output is still mutating |

### 11.3 Required resource controls

- Bounded worker count and bounded queued page work.
- Chunking; no process-per-page fan-out.
- Explicit page count, text bytes, image bytes/pixels, drawing/path count, table candidates/cells, math depth/tokens/nodes, recursion/decompression and wall-clock budgets.
- Backpressure for large binary assets; avoid accumulating all decoded images in coordinator memory.
- Per-page timeout, cancellation, retry and failure isolation.
- Stable merge order by physical page index and stable source reference, never worker completion order.
- Worker results are plain serializable typed data. No live PyMuPDF or mutable provider objects cross the boundary.
- A worker failure marks its page outcome; sibling pages continue where policy permits.
- Retry identity includes source digest, capture schema, provider/engine versions and effective configuration digest.

**P0-G7 remains open until the pinned runtime has a measured concurrency decision.** The V1 design should initially support isolated page workers and a bounded coordinator, while the thread-versus-process choice is qualified against the pinned runtime and representative memory-heavy PDFs.

---

## 12. Fixture and document-archetype baseline

### 12.1 Verified repository fixtures

| Evidence set | Verified inventory | Useful coverage | Limitation / qualification note |
|---|---|---|---|
| General PDF fixtures | 316 PDFs total: 69 top-level plus 247 in `m6_source_pages_20261130/` | Real-world page variety and broad regression material | The 247-page manifest says processed; it does not by itself provide adjudicated expected structure for every SD |
| A2 Physics reference tables | 20 one-page PDFs, `a2_p01.pdf`–`a2_p20.pdf`, with 20 expected JSON files | Text/table content, layout, equation/table interaction and transcribed values | Fixture README notes several entries still require zoom verification; expected JSON is not automatically independent ground truth |
| Additional source table set | `source_table_01.pdf`–`source_table_06.pdf`; 12 source pages total | Multi-page tables and source diversity | Fixture manifest reports the table battery emits 113 tables; each fixture still needs page-level adjudication for the V1 contract |
| SD-10 adversarial evidence set | Seven focused pages: `a2_p09.pdf`, `a2_p19.pdf`, `t_quantities.pdf`, `t_periodic.pdf`, `e_equations.pdf`, `bigler_p314.pdf`, `chem_p12.pdf` | Eight conventional tables, one structured table-like periodic chart with two disjoint grid components, and negative examples where candidate APIs return false positives | The review shows default `find_tables()` misses valid tables and alternate strategies can over-merge or produce page-wide false positives; native candidate output is not a complete table census or semantic proof |
| Synthetic table cases | Dense cells, lattice columns, picture cell, radical cell, separator column, shaded banner negative, split columns, stacked fraction, two-lane order, wide box | Controlled edge cases for topology and mixed cell content | Synthetic cases isolate algorithms; they do not prove generalization |
| Text/prose/math | `n_cornell.pdf`, `n_prose_a.pdf`, `n_prose_b.pdf`, `n_worksheet.pdf`, `s5_p301.pdf`, `e_equations.pdf`, `m_derivation.pdf`, `t_*.pdf` | Text flow, prose/math interleaving, derivations, notation | Must add independently adjudicated source atoms and acceptable alternatives for qualification |
| Figure/graphic examples | `chem_p12.pdf`, `chem_p17.pdf`, `bigler_p314.pdf`, `t_periodic.pdf`, `t_planetary.pdf`, A2 pages with diagrams | Raster/vector/mixed diagrams, labels, captions and spatial references | Source-specific visual adjudication remains necessary |
| Longer documents | `albert_50p.pdf`, `AP_Physics_1_Review2.pdf` and selected AP page extracts | Multi-page context and longer document behavior | Need explicit expected page roles, furniture, TOC/outline, page-label and continuation annotations |

### 12.2 Existing relevant test suites

The repository includes focused tests for:

- V1 model hierarchy and mapper.
- Legacy extraction, archive, source-reference and completeness behavior.
- Text/prose/math fixtures and math contracts/helpers.
- Page layout and pagewise stages.
- Table contracts, topology, row ownership, operators, adversarial cases, synthetic end-to-end reconstruction and transcription.
- A2 row-integrity and PyMuPDF exploration/verifier behavior.

These tests establish that significant legacy algorithms have been exercised. They do not establish V1 stage-contract integration or end-to-end V1 qualification.

### 12.3 Missing/weakly evidenced qualification coverage

The P0 archetype matrix must explicitly track independently adjudicated fixtures for:

- Born-digital, scanned/image-only and hybrid PDFs (scanned pages are capture-only; OCR is excluded).
- Tagged/untagged, encrypted and malformed documents.
- Mixed page sizes, rotated/cropped/landscape pages and non-zero rotation.
- Front matter, copyright, preface, printed TOC/index, Roman/Arabic page labels and offsets.
- Running headers/footers, chapter/unit openers, appendices, references and blank/advertisement pages.
- Multi-column layouts, sidebars, callouts, footnotes/endnotes and content wrapping around figures.
- Native outlines, internal/external/remote links, named destinations and malformed targets.
- Multi-page paragraph, table, figure, equation and derivation continuation.
- Multi-panel figures, vector-only figures, masks/transparency, shading and text-as-outline/font edge cases.
- Contradictory evidence, ambiguous grouping, unavailable APIs and resource-limit refusal.

The existing corpus contains useful candidates, but the audit has not found sufficient evidence to call every item above independently adjudicated. P7 must keep tuning fixtures separate from held-out qualification fixtures and record source digest, license/retention, capability profile, adjudication version, known ambiguity and acceptable alternatives.

### 12.4 First vertical-slice selection

Select **text flow and paragraphs** as the first integrated slice, per P4. It is the simplest end-to-end proof of source identity, source atom ownership, transformations, order, canonical projection and B-to-A reconciliation.

Use tables as the first complex specialist slice because they stress candidate regions, boundary evidence, physical/logical topology, empty/merged slots, mixed cell content and exact source ownership. Do not build a generic specialist framework before these slices prove the shared contracts.

---

## 13. Decisions and open questions

| ID | Decision / issue | P0 recommendation | Owner phase / blocking effect |
|---|---|---|---|
| D-01 | Source identity across mapper and archive | Define one source-address contract containing exact page-extraction/capture identity and mapping to archive refs. Use SHA-256 of verified bytes; never derive content identity from path text. | P1 blocker |
| D-02 | Mapper/archive extraction duplication | Baseline A must project from the same captured facts used by the archive. Add required observations to capture contract rather than silently re-running an independent extraction pass. | P1 blocker |
| D-03 | Page failures in A | A's page records/binding must reflect archive page outcomes, including failed/unavailable pages; diagnostics alone are insufficient. | P1 |
| D-04 | Capture evidence gaps | Decide which SD-required text-trace, bbox-log, extended-drawing/paint, font-resource/glyph and image facets belong in the capture profile. Capture only justified facets, but represent every declared facet's coverage. | P1 |
| D-05 | Canonical baseline immutability | Define a sealed snapshot boundary and prevent downstream mutation of A. A mutable in-memory Pydantic object must not be treated as immutable by convention alone. | P1 / model contract |
| D-06 | Shared builder | Implement the smallest V1 builder/access utility once contracts are frozen. It must not infer, classify or reconstruct. | P4 assembly prerequisite |
| D-07 | Coverage and disposition | V1 types must distinguish observed/absent/partial/failed/unsupported/unavailable/not-applicable/not-checked; P2 defines family terminal units and cardinality. | P2 |
| D-08 | Claims and alternatives | Use SD-20 and P3 contract; claim-level qualitative evidence, explicit alternatives, dependency-aware scope and abstention. No universal confidence scalar. | P3 |
| D-09 | Parallelism | Benchmark isolated threads versus processes on pinned PyMuPDF/MuPDF using representative text-, image-, drawing- and table-heavy PDFs; bound workers and assets. | P1 blocker for frozen runtime policy |
| D-10 | Diagnostic artifact persistence | Normal intermediate persistence is off; recompute from archive/config by default. Selected-page traces are opt-in. P6 must verify existing artifact storage and add the smallest storage support only if required. | P6 |
| D-11 | Book/application consumer | Explicitly deferred. The current Book path is a later consumer; no Book assembler, API or learning workflow is part of this V1 pipeline. | Later phase; not a P0 implementation gate |
| D-12 | Rollout/migration | No production migration, compatibility layer or rollout in P0–P7. Existing legacy pipeline remains untouched until V1 qualification; replacement is a separate later decision. | Later phase |
| D-13 | Fixture adjudication | Convert existing fixtures into a stratified manifest with independent expected inventories/acceptable alternatives and held-out qualification split. | P7 |
| D-14 | SD-11 naming collision | Two different files share the SD-11 number: uppercase `SD-11-pymupdf-capture-api-and-flags.md` is the capture/API design; lowercase `sd-11-table-topology-reconstruction.md` is table topology. Cite full filenames to avoid ambiguity. | Documentation convention |

### 13.1 Explicitly deferred design concerns

- OCR recognition and OCR/native reconciliation as a V1 capability.
- A universal semantic/spatial graph or general-purpose relationship framework.
- Generic plugin registration absent multiple real dynamic producers/consumers.
- A second canonical envelope, parallel source archive or duplicate completeness system.
- Book projection, application/API integration and downstream learning intelligence.
- Production rollout, migration and retirement of the legacy pipeline.

---

## 14. Compatibility and migration strategy

There is no production migration in this plan.

- Keep existing `pipeline/document/` and `pipeline/pagewise/` behavior untouched while V1 is implemented and qualified.
- Do not move legacy files, add compatibility re-exports or run both legacy and V1 implementations as competing owners of the same output.
- Inspect legacy tests and algorithms to understand expected behavior and edge cases; selectively recreate only what V1 needs.
- Evolve the existing `models/v1` contract in place. Do not introduce a second CanonicalDocument envelope.
- Keep persistence outside `pipeline/v1/` behind existing Row/Repository conventions.
- V1 can be developed and reviewed on the feature branch without changing the active legacy runtime path.
- After P7, a separate decision must determine whether/when the legacy pipeline is replaced. That future decision owns migration, rollout, compatibility and rollback if needed.

---

## 15. Prioritized recommendations

1. **Resolve source identity and capture ownership before P1.** This is the most important architectural seam. Without one exact identity chain, A-to-archive reconciliation cannot be trusted.
2. **Close the capture-facet inventory.** Reconcile SD-01–SD-23 with actual PyMuPDF 2.2 runtime capabilities and decide the smallest evidence profile that supports the planned specialists.
3. **Freeze the V1 hand-off contracts, not the target filenames.** Keep the logical contract set in §5; do not create empty packages/classes merely to mirror a proposed directory tree.
4. **Keep the source archive authoritative and immutable.** All derived indexes, claims and page results are reproducible views over it.
5. **Use identity-level family accounting.** Avoid global counts and universal one-to-one assumptions.
6. **Treat claims and uncertainty as first-class before specialists qualify.** Abstention is preferable to unsupported structure.
7. **Use text/paragraphs as the first integrated slice and tables as the first complex slice.**
8. **Choose concurrency by benchmark and resource profile.** The existing thread-based runner is evidence to compare, not a V1 mandate.
9. **Keep P5 document-global decisions behind a page-result barrier.** Do not let page workers infer document-wide section/furniture truth.
10. **Keep normal diagnostics lean and targeted traces opt-in.** Avoid creating a new persistence subsystem before P6 demonstrates the need.

---

## 16. P0 deliverables and exit checklist

| P0 work package | Result in this document | Status |
|---|---|---|
| P0.1 Repository baseline and behavior trace | §§2–4 and §12 | **Complete as audit** |
| P0.2 Typed stage contracts | §5 | **Defined at logical-contract level; source identity binding must be approved before P1** |
| P0.3 Stage DAG and transformation registry | §§6–7 | **Defined** |
| P0.4 Quality-gate matrix | §10 | **Defined** |
| P0.5 Archetype/fixture matrix | §12 | **Existing fixtures inventoried; adjudication gaps and first slice recorded** |
| P0.6 Persistence/observability decision | §§2.3 and 13 D-10 | **Default persistence policy decided; diagnostic backing-store mechanism deferred to P6** |

P0 is ready for owner review. It is **not** a claim that P1 runtime concurrency or source identity has already been implemented or qualified.

P0 exit requires explicit acceptance of:

- [ ] D-01 through D-04: shared source identity, mapper/archive hand-off and capture-facet profile.
- [ ] D-05 and D-06: baseline sealing and minimal builder ownership.
- [ ] D-09: pinned-runtime concurrency benchmark plan and resource bounds.
- [ ] The stage contract catalog and DAG in §§5–6.
- [ ] The family terminal-unit/cardinality policy in §8, to be implemented in P2.
- [ ] The first vertical slice and fixture/adjudication plan in §12.
- [ ] The persistence default and opt-in diagnostic policy in §13 D-10.

No production code, model migrations, API changes or behavior changes are included in this P0 deliverable.

---

## 17. Source documents reviewed

### Canonical-document-assessment design set

- `README.md` — design map and P0–P7 sequence.
- `09-pipeline-v1-independent-architecture.md` — V1 ownership and independent architecture.
- `10-pipeline-v1-phase-2-table-reconstruction.md` — table reconstruction phase.
- `11-pipeline-v1-phase-3-figure-image-graphic-reconstruction.md` — figure/image/vector phase.
- `12-pipeline-v1-phase-4-mathematical-scientific-notation.md` — notation phase.
- `13-pipeline-v1-phase-5-page-layout-and-cross-page-relationships.md` — page/global relationship phase.
- `14-pipeline-v1-phase-6-ambiguity-fidelity-and-completeness.md` — SD-20/21/22 integrity rules.
- `15-pipeline-v1-end-to-end-blueprint.md` — authoritative two-document architecture and stage graph.
- `16-pipeline-v1-p0-baseline-and-stage-contracts.md` — P0 work packages and gates.
- `17-pipeline-v1-p1-source-capture-and-page-parallelism.md` — source identity, archive and worker isolation.
- `18-pipeline-v1-p2-source-inventory-and-accounting.md` — observation inventory and terminal accounting.
- `19-pipeline-v1-p3-claims-evidence-and-ambiguity.md` — claim/evidence contracts.
- `20-pipeline-v1-p4-specialist-vertical-slices.md` — specialist probe and vertical slices.
- `21-pipeline-v1-p5-document-context-relationships-and-certification.md` — document-wide context and B reconciliation.
- `22-pipeline-v1-p6-persistence-book-consumer-integration.md` — canonical persistence and opt-in diagnostics; Book integration is deferred.
- `23-pipeline-v1-p7-corpus-qualification-and-rollout.md` — offline corpus qualification; production rollout is deferred.
- `canonical-document-contract-v1.md` — V1 element hierarchy, identity, source binding, reconciliation and serialization contract.

### Solution designs

All requested lowercase `sd-01-*.md` through `sd-23-*.md` files were reviewed:

- SD-01 character extraction and identity.
- SD-02 text ordering and reading sequence.
- SD-03 text grouping and continuity.
- SD-04 text geometry and baseline reconstruction.
- SD-05 mathematical content recognition.
- SD-06 subscript and superscript reconstruction.
- SD-07 mathematical expression structure.
- SD-08 inline mathematics and prose interleaving.
- SD-09 display mathematics and equation layout.
- SD-10 table detection and boundary reconstruction.
- SD-10 adversarial evidence review (`sd-10-adversarial-evidence-review-20261206.md`), including the seven-page source inventory, missed candidates, false positives and alternate-strategy over-merging.
- SD-11 table topology reconstruction.
- SD-12 table-cell content reconstruction.
- SD-13 image and figure region identification.
- SD-14 image content and source representation.
- SD-15 figure composition and internal structure.
- SD-16 captions, labels and figure relationships.
- SD-17 vector graphics and drawing reconstruction.
- SD-18 page layout and spatial organization.
- SD-19 cross-region and cross-page relationships.
- SD-20 structural ambiguity and confidence.
- SD-21 source fidelity and provenance.
- SD-22 completeness and information loss.
- SD-23 font resource and glyph characterization.

Also reviewed uppercase `SD-11-pymupdf-capture-api-and-flags.md` as the cross-cutting PyMuPDF capture/API design, and the current V1 mapper/model, legacy extraction/archive/completeness/specialist code, persistence entities/repositories, tests, dependency declaration and PDF fixture manifests.

**Design-status caution:** The SDs define requirements and bounded algorithms, not proof that their behavior is implemented or empirically qualified. Several notation and capture decisions still require version-specific or source-specific validation. This audit treats them as design inputs and does not silently promote proposals to current-state capabilities.
