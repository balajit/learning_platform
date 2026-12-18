# Canonical Document Contract v1

**Status:** Evolving V1 implementation contract — source-baseline and stage-snapshot decision recorded 2026-12-08; page-local footnote association added in schema 1.1 on 2026-12-13  
**Version:** 1.1  
**Repository:** `balajit/learning_platform`  
**Source inspection branch:** `intg/main_with_content_model`  
**Inspected HEAD:** `95eaaddfa32cf3b1ecac9aeff5d12a8beac2c776`  
**Owner authorization:** Evolve the V1 canonical model, direct PyMuPDF baseline mapper, and focused certification tests  
**Implementation authorization:** The V1 model and direct mapper/baseline are authorized; P4 Stage 3 footnote implementation was separately authorized on 2026-12-13; Stage 4 table implementation remains gated on its P1 capture extension and follow-up confirmation

## 0.1. Authoritative model decision — 2026-12-08

This decision supersedes conflicting historical proposals in this document about
reusing the legacy `ContentBlock` vocabulary, requiring every node to carry a
content payload, and the previously described downstream Book scope.

- The canonical entity is named **`CanonicalDocument`**. Contract versioning is
  carried by `schema_version` and the versioned Python namespace, not by suffixing
  the entity name (there is no `CanonicalDocumentV1` entity).
- The existing `models/v1` contract is evolved in place; no competing document
  envelope or parallel hierarchy is introduced.
- A canonical element has a stable identity, explicit `ElementType`, optional
  parent identity, ordered child identities, typed optional payload, page/spatial
  context, source addresses, and extensible metadata.
- Containers are typed structural elements. They own ordered children and need
  not carry a content payload. Content-bearing elements carry V1-owned typed
  payloads. An element may be both a container and payload-bearing.
- Container and content elements share one hierarchy. There is no separate
  container tree and no requirement that every element be a legacy
  `ContentBlock`.
- Parent-child composition is explicit and validated. Examples include
  `TABLE → TABLE_ROW → TABLE_CELL`, `TABLE_CELL → block elements`,
  `PARAGRAPH → inline elements`, and `LIST → LIST_ITEM`.
- Paragraphs, headings, and captions own ordered inline elements such as text
  segments, links, and inline equations. Table cells and list items can own
  heterogeneous block content and direct inline elements; for example, a cell
  may directly contain text segments and inline equations alongside a list or
  paragraph. A paragraph wrapper is available when the source has a meaningful
  paragraph boundary, but is not mandatory for every cell text sequence.
- Source evidence remains linked through the existing immutable capture
  archive/binding concepts. V1 owns its metadata and extraction-binding types;
  it does not import legacy content models to obtain them.
- The current scope is PDF-to-`CanonicalDocument` only: capture, interpretation,
  reconstruction, assembly, validation, reconciliation, and canonical output.
  Book projection, APIs, and downstream learning workflows are separate work.
- Existing `pipeline/document/` implementations remain reference-only and
  untouched, except that the PyMuPDF-to-canonical mapper is explicitly V1 work
  and is moved out to `pipeline/v1/mapper/`. No legacy payload shim is retained;
  the remaining legacy pipeline is replaced only after V1 qualification.

The implementation model is in `src/learning_platform/models/v1/document.py`.
The `v1` package namespace and `schema_version` preserve contract-version
identity without including a version suffix in the domain entity name.

## 0.2. Two-document architecture and reconciliation — 2026-12-08

Each PDF produces exactly two canonical documents under the V1 workflow:

- **Canonical A — baseline:** the direct PyMuPDF mapper builds this immutable,
  source-grounded representation. It preserves the source observations and
  evidence exposed by the declared mapper contract, including original
  positions, structural observations and ordering evidence. It is the reference
  for validation, not a semantic reconstruction.
- **Canonical B — specialized output:** the pipeline stages collectively build
  one specialized CanonicalDocument. Specialists interpret and reconstruct
  content; they do not each emit another CanonicalDocument. Intermediate
  specialist results, claims, evidence, diagnostics and transformation records
  are stage artifacts, not additional canonical documents.

The mapper/builder is a construction utility only: setters and getters for
canonical elements, payloads, relationships, ordering and source references.
It does not interpret PyMuPDF structures, select element types, infer
relationships, reconstruct content, or assess quality. The direct mapping
workflow and specialist workflows use the same builder operations. Specialists
own interpretation and decide what to construct. Canonical-to-canonical
construction/update operations are permitted where PyMuPDF has no equivalent
for a richer canonical structure.

Canonical A and B share the same source identity and immutable capture
evidence. A is never mutated by pipeline processing. B may group, split,
reclassify, organize and enrich content, but must preserve traceability to A's
source evidence and original positions. A failed, uncertain or unsupported
transformation must remain explicit and must not silently discard or overwrite
the evidence it could not transform.

B is reconciled directly against A. Reconciliation is evidence- and
transformation-aware, not node-for-node equality: B need not reproduce A's
element boundaries or tree shape. It must account for A's relevant evidence,
preserve original spatial and ordering references, and justify reconstructed
structure and contextual relationships. A previous specialist result may be
used as an input to a dependent stage, but it is an intermediate artifact; it
does not replace A as the reconciliation reference or create another
CanonicalDocument.

### Minimal order and position invariants

The following dimensions are independent and must not be collapsed:

1. **Structural hierarchy:** typed elements, containment, parent/child
   relationships and ordered children.
2. **Reading order:** the sequence in which source/document content is
   encountered. Preserve source ordering evidence separately from any
   specialist-established logical reading order.
3. **Spatial position:** original page identity and coordinates. B may have
   aggregate geometry for reconstructed elements, but it must not overwrite
   A's original positions or lose links to the source occurrences.

Essential contextual/semantic relationships must be representable where
needed—for example, an equation associated with its surrounding explanation,
or a figure associated with its caption and surrounding discussion. Do not
introduce a comprehensive semantic taxonomy or advanced relationship graph
now; add only the typed relationships required by concrete specialist cases.

The baseline mapper must preserve what it observes without claiming that
provider enumeration is necessarily logical reading order. Specialists may
establish richer reading order and semantic relationships, but those decisions
must remain traceable to A and must not silently invalidate its original
evidence.

### Identity and artifact rules

- CanonicalDocument.document_id identifies the logical PDF document and is
  shared by A and B.
- A and B have distinct immutable artifact identities outside document_id.
- Specialist stage artifacts record their producer/version, inputs, scope,
  findings and transformations. They do not carry a stage-specific
  CanonicalDocument identity.
- Every element entering baseline A receives an origin element ID. Every
  meaningful transformation that creates or changes an element in B or a later
  stage creates a new derived element ID carrying the complete transformation
  lineage from its origin.
- Cross-document correspondence between A and B is established through
  origin IDs and explicit transformation lineage, not assumed node-ID equality.
- The final pipeline output is B. It is reconciled directly against A and
  certified against the declared capability profile.

## 0.3. CanonicalDocumentMould and independently repeatable mapping — 2026-12-09

The direct mapper is an implementation of the capture-observation-to-canonical mapping contract, not a fixed architecture that downstream stages must preserve. It may be refactored or replaced while its input/output contract and fidelity behavior remain stable.

**CanonicalDocumentMould** is the factory boundary that invokes the established mapper against a supplied immutable capture-observation set and creates an independent CanonicalDocument instance.

- The mould does not capture PDFs and does not call PyMuPDF. Its input is a validated, archive-backed capture-observation document/view plus the source/archive binding needed for provenance.
- The same mapper contract and same sealed observations are used for both A and B initialization. The mould is invoked independently for A and for B; B is not a mutable copy of A, and A/B must not share mutable nested objects.
- A is sealed immediately after its successful mapping and mapping-fidelity report are produced. B is a separate instance, then enters specialist processing.
- The mapper must also be independently executable in tests and diagnostic tools using deterministic in-memory or serialized observation fixtures. Such fixtures implement the same input contract as the archive-backed production view; they do not require a live PyMuPDF document, a pipeline runner, persistence, or a database.
- Mapper unit tests verify deterministic mapping, source-address/origin-ID generation, page and element projection, dispositions, mapping-fidelity records, and repeatability. Integration tests separately verify that the archive adapter supplies the exact sealed observations.
- The mapper does not own specialist interpretation. Its output is the source-grounded baseline projection; richer reconstruction remains with specialist stages.

**A/B construction invariant:** for a given sealed capture identity and mapper contract version, independent mould invocations produce equivalent initial canonical content, origin IDs, source bindings and mapping-fidelity results. A and B have distinct artifact identities and independent object graphs. B transformations derive new lineage-complete IDs; A remains unchanged.

### Mapper input and output contract

The mapper input is a versioned, serializable capture-observation contract containing document/source identity, capture profile/runtime identity, page outcomes and geometry, typed native observations, source references, and asset references. It is not a live PyMuPDF Document, Page, or provider object. The mapper output is a CanonicalDocument plus a mapping-fidelity report that records each in-contract observation's disposition and zero/one/many canonical targets, with reverse lookup from canonical targets to supporting observations.

Non-element projection targets that directly represent captured source facts also receive deterministic origin IDs: PageRecord for physical-page identity/geometry and DocumentMetadata for document metadata. These IDs are canonical target identities, not DocumentElement IDs and do not create semantic content nodes. A mapped observation must name at least one canonical target ID; reverse lookup includes these envelope targets.

The capture layer owns every PyMuPDF API call. A test adapter may construct the mapper input directly from fixture data. A production archive adapter may deserialize/validate the sealed archive and expose the same contract. Neither adapter may introduce a second extraction pass.

### Baseline sealing

Sealing is a mould/output lifecycle boundary, not a special mapper mode. The mapper returns an independent mutable construction result; the mould validates it, creates the immutable snapshot/view and canonical digest, then exposes only the sealed A to comparison/diagnostic consumers. B receives a separate mould result. Deep immutability must cover nested payloads, metadata, lists and dictionaries; a shallow frozen outer model is insufficient. The canonical digest is verified before/after operations that claim not to modify A.

## 0.4. CanonicalDocument-owned page element consumption inventory — 2026-12-09

`CanonicalDocument` owns a lightweight `page_element_inventory` through composition. The inventory groups page-level source elements by page; each entry contains only:

- `source_id` — exactly the corresponding `SourceAddress.stable_id`. It is not a new identity.
- `type` — the source element type from the source address, not a semantic `ElementType` classification.
- `status` — `pending` or `consumed`, indicating whether canonical construction has handled the source element.

The page input contract carries an explicit `source_elements` list of `SourceAddress` values for the page's captured elements. It includes elements that are not otherwise represented by the mapper's typed input fields. The mapper validates that every typed page observation is present in this list, then projects the list into the canonical inventory without copying source payloads. It marks an entry `consumed` when that source element is handled during canonical construction, including when it is retained as a native observation or deliberately excluded. Elements not yet handled remain `pending`. Specialist processing may update the status as it consumes source elements.

This is a construction-progress index, not a copy of source observations. It does not replace the authoritative archive-derived capture observation inventory, family-specific terminal accounting, or the mapper's mapping-fidelity report defined in Part 18. The full source evidence remains in the immutable capture archive. Individual canonical elements do not carry document or inventory references; the `CanonicalDocument` owns the inventory.

## Development-phase clean-design rule — authoritative owner decision (2026-12-12)

This repository is in active development. There are no production CanonicalDocument V1 archives, snapshots, or persisted Pipeline V1 outputs that require migration or backward compatibility. Therefore:

1. **Design the correct current implementation.** Do not preserve an inferior or superseded implementation merely because it has already been written in this development branch.
2. **No implementation compatibility workarounds.** Do not add adapters, shims, dual code paths, deprecated aliases, fallback branches, compatibility serializers, or parallel implementations solely to keep earlier V1 code working.
3. **Change internal contracts directly and coherently.** When an internal V1 contract changes, update its in-repository producers, consumers, tests, fixtures, and documentation together. Remove obsolete code and tests.
4. **No development-artifact migrations.** Do not create migrations, archive readers, snapshot converters, backfills, or version-bridging logic for development-only artifacts or data that has no production consumer. Regenerate development fixtures and artifacts as needed.
5. **Real external compatibility is a separate future decision.** Only an actual external production consumer or persisted production dataset can justify compatibility work. Such work requires a separate, explicit integration decision and must not shape or complicate the development-time implementation by anticipation.

This rule applies to source code, internal APIs, serializers, tests, fixtures, and implementation documentation across CanonicalDocument V1 and Pipeline V1. It supersedes older statements that imply development-time compatibility with earlier V1 implementations or development artifacts.

## 1. Purpose and governing direction

This document defines the evolving V1 contract for the Learning Platform's canonical document representation. The authoritative 2026-12-08 decisions in §§0.1–0.2 supersede conflicting historical descriptions below. The PDF V1 contract produces one direct-mapped baseline (A) and one pipeline-produced specialized document (B), with evidence-aware B-to-A reconciliation. Downstream Book projection is outside the current scope.

The contract formalizes the target canonical document model by strengthening the existing production model. It does not introduce a second canonical document tree or replace the existing PDF specialist pipeline.

The governing separation is:

1. **Capture** records immutable facts and outcomes observed from the source.
2. **Interpretation** builds mutable, format-specific working structures from captured evidence.
3. **Verification** evaluates interpretation against evidence and explicit structural rules.
4. **Canonical emission** projects verified interpretation into the stable, format-neutral document contract.
5. **Reconciliation and certification** account for source evidence and validate the emitted canonical representation.
6. **Book projection** consumes the canonical representation while retaining source disposition and provenance.

For PDF V1, the direct PyMuPDF mapper creates baseline A. The specialist pipeline collectively builds one specialized CanonicalDocument B using the same builder and V1 contract; specialist stages do not each produce CanonicalDocuments. Historical sections describing other snapshot patterns remain reference material where they conflict with §§0.1–0.2.

### 1.1 Existing production contracts to preserve

| Existing module/type | Contract responsibility |
|---|---|
| `pipeline/document/extraction/models.py` | Immutable, typed source evidence; stable source references; coordinate systems; transformations; coverage and failures |
| `pipeline/document/extraction/archive.py` | Versioned immutable evidence archive, manifest, content-addressed assets, digest validation and reload |
| `pipeline/document/models.py` | Mutable PDF PageLayout and its page/column/block/line/span interpretation hierarchy |
| `segment.py` | Spatial segmentation |
| `detect.py` / `resolve.py` | Classification, candidate interpretation and structural reconstruction |
| `table_contracts.py` / `table_topology.py` | Table source ownership, physical/logical mappings, topology, coverage and flow reconciliation |
| `verify.py` | Structural verification of the resolved layout and emitted view |
| `emit.py` | Projection from verified PageLayout into existing canonical content nodes |
| `structure.py` | Canonical document construction, extraction binding and downstream integration |
| `completeness.py` | Evidence accounting, provenance reconciliation, findings and certification status |
| `models/document.py` | Existing CanonicalDocument, DocumentNode, DocumentMetadata and discriminated ContentBlock vocabulary |
| `DocumentRepository` | Immutable canonical source snapshots, deterministic snapshot digest, reload and current-run selection |

These responsibilities must not be duplicated in a new generic evidence model. New types are justified only where the contract identifies an actual semantic gap.

### 1.2 Explicit scope exclusions

This contract covers canonical source content and its evidence/provenance boundary, through Book consumption.

It does not design or authorize:
- LearningUnit generation or hierarchy redesign;
- Objective, Annotation, Concept, KnowledgeGraph or StudyPlan generation;
- the old `DocumentLoop` learning-stage chain or its resume/checkpoint model;
- Book readiness or ProcessingRun publication redesign;
- DOCX/HTML adapter implementation;
- OCR expansion or new PDF feature qualification;
- persistence migrations, API changes, runtime changes or production code.

Existing downstream learning types are compatibility dependencies only. Book remains the in-scope canonical-content consumer.

## 2. Terminology

**Source document** — the immutable input bytes or externally identified source whose identity is captured for a processing run.

**Extraction** — a versioned capture of source-native evidence and capture outcomes. It is not the canonical document.

**Source evidence** — a typed immutable observation, including source-native text, geometry, image/table/drawing/link/annotation/widget objects, coverage declarations, transformations and failures.

**PageLayout** — a mutable derived interpretation used by the PDF specialist pipeline. It is not source evidence and is not the canonical model.

**Canonical node** — a format-neutral content element represented by a `DocumentNode` and exactly one typed `ContentBlock` payload.

**Document root** — the logical document container that owns the complete set of top-level canonical nodes. It is not source-derived content.

**Canonical snapshot** — the immutable canonical payload selected for a particular document processing run.

**Source atom** — a terminal evidence unit included in an authoritative inventory for a particular reconciliation contract. For current PDF text-flow reconciliation, a captured `TextRunAtom` is the terminal text atom; its containing block/line and character/word projections are not additional terminal text ownership units.

**Disposition** — the explicit outcome that accounts for a source atom or source facet in canonical projection.

**Certification** — a claim that the evidence, projection, provenance and structural invariants required by a declared qualification profile have been satisfied. Certification is not synonymous with extraction completion.

## 3. Canonical document shape and root contract

### 3.1 Proposed root decision

**The `CanonicalDocument` envelope is the one logical document root. It owns an ordered forest of top-level `DocumentNode` instances. A synthetic `DocumentNode` is not introduced as a fake content node.**

The logical shape is:

```text
CanonicalDocument (document root/container)
├── DocumentMetadata
├── ExtractionBinding
├── Content roots (ordered)
│   ├── DocumentNode
│   │   ├── typed ContentBlock
│   │   └── child DocumentNodes
│   ├── DocumentNode
│   └── ...
├── Reading-order sequences
├── Semantic relationships
├── Spatial annotations/relationships
└── Certification and reconciliation reference
```

This refines the earlier synthetic-root recommendation. The document needs one unambiguous root, but a synthetic content node would have no source location, page geometry or natural `ContentBlock`. It would also be exposed to consumers that currently inventory all `DocumentNode` instances, potentially becoming a false source element in Book assembly and source accounting. The existing `CanonicalDocument` already serves as the aggregate envelope; formalize that role rather than inventing a content node.

A presentation layer may render a synthetic wrapper for UI convenience, but that wrapper is not persisted canonical content and must not enter the source-node inventory or Book projection.

### 3.2 Top-level roots and node inventory

- Every content node belongs to exactly one `CanonicalDocument`.
- A top-level content node has `parent_id = None`; this means its parent is the document container.
- Every non-root content node has exactly one existing parent node in the same canonical snapshot.
- Multiple top-level nodes are valid and expected. They are not an incomplete tree.
- `CanonicalDocument.nodes` remains the flat inventory/index of all content nodes, not a single-root pointer.
- The canonical root set is derived as the ordered set of nodes with no parent. It must be exposed explicitly by the domain/API projection; consumers must not infer that `nodes[0]` is the document root.
- The flat inventory and nested child representation are two views of the same node graph, not independent copies. Every node identity appears exactly once in the inventory.

### 3.3 Root ordering

Top-level content roots must have deterministic document order. The ordering contract must be independent of UUID lexical order and must not rely on incidental list insertion order.

The canonical contract requires an explicit ordered root sequence and explicit sibling order. Existing `seq` values and the order in `DocumentNode.children` are compatibility inputs, not sufficient proof of a document-wide reading order: PDF emission resets its local order per page and can produce multiple roots.

The formal model should represent the ordered roots and sibling ordering through the reading-order contract in §7. Until that contract is populated, the producer must preserve deterministic source order in the serialized root/node inventory and must not claim a globally verified reading order.

### 3.4 Current-state gap

The current `CanonicalDocument` has no `root` field. `rebuild_index()` supports multiple parentless nodes and retains orphans rather than rejecting them. The PDF emitter commonly emits parentless nodes. The `GET /documents/{doc_id}/tree` route chooses only `document.nodes[0]`, calculates `has_images` only in that subtree, and can therefore omit other roots while reporting `total_nodes` for the full inventory.

The canonical model's own docstrings describe a single root inconsistently with the actual multi-root behavior. The contract above resolves the domain semantics; it does not authorize changing the existing endpoint in this design-only stage.

## 4. Document and node identity

### 4.1 Identity domains

These identities have different lifetimes and must not be conflated:

| Identity | Meaning | Lifetime |
|---|---|---|
| `document_id` | Stable Learning Platform document aggregate identity | Across processing runs |
| `processing_run_id` | One processing attempt and publication candidate | One run |
| `extraction_id` | One capture identity for source evidence | One extraction |
| `SourceReference.stable_id` | Address of one source-native observation in one extraction | One extraction |
| `CanonicalSourceSnapshot.id` | Persisted canonical snapshot identity | Immutable snapshot |
| `DocumentNode.id` | Identity of one canonical content node in one snapshot | Immutable snapshot |
| `AssetReference.sha256` | Content identity for an extracted binary asset | Content-addressed |

A canonical node ID is not a learning-unit identity, concept identity, source object ID, or cross-run semantic identity.

### 4.2 Node identity rules

- Node IDs are unique within a canonical snapshot.
- Node IDs are immutable after snapshot staging.
- Every parent, child, reading-order entry and relationship target refers to the exact node ID in that snapshot.
- Node IDs must not be silently regenerated during serialization, reload, index rebuild or API projection.
- Same-run retries that stage the same canonical result must reproduce the same node IDs and canonical payload digest.
- Cross-run node identity continuity is **not** inferred by matching text,
  page position, geometry or UUID similarity. Origin IDs are extraction-scoped;
  a new extraction creates a new origin identity unless an explicit
  cross-extraction correspondence contract is introduced.
- Within one extraction and its A-to-B processing lineage, deterministic
  retries must reproduce origin and derived IDs. Run/process IDs and timestamps
  are provenance, not element-lineage inputs.
- Random fallback IDs are not sufficient for deterministic replay.

### 4.2.1 Transformation-lineage identity (normative)

Every element entering baseline A receives an **origin element ID**. Every meaningful transformation that creates or changes a canonical element produces a **new derived element ID** whose composite value carries the complete ancestry from the origin through every subsequent stage.

Use a versioned, deterministic composite format:

```text
ce1_<Base64URL(canonical UTF-8 serialization of the complete lineage DAG)>
```

The serialized value contains the origin descriptor (logical `document_id`, verified source digest, extraction identity, exact source-reference ID(s), canonical element type/role and stable origin discriminator), every transformation node in ancestry (stage/contract identity, operation type, algorithm/version, relevant configuration digest, parent lineage-node references and stable output discriminator), and the current output node.

The serialization is canonical: fixed field names/order, normalized scalar values, deterministic ordering of unordered parent sets and deterministic topological ordering of the lineage DAG. Shared ancestry is represented once and referenced by stable internal node references; do not recursively embed the full parent ID string at every step.

Rules:
1. A pass-through that does not change the element preserves its ID. A meaningful content, structure, ownership or location transformation creates a new ID.
2. A one-to-one transformation creates a child of its input ID. A split creates one child ID per output, all retaining the same parent and each carrying a distinct stable output discriminator. A merge creates one output whose parent set contains every contributing input ID. Later stages extend that lineage; they never replace or truncate it.
3. Parent order is canonicalized only when the operation is commutative. When order affects meaning (for example, concatenating text fragments), preserve the declared input order.
4. Output discriminators must be repeatable: prefer source ranges/locators or stable semantic output roles. Do not use random UUIDs, worker completion order or transient list positions. If an ordinal is unavoidable, assign it only after deterministic ordering by stable input/output facts.
5. Reprocessing the same extraction with the same transformation contracts and outputs must reproduce the same IDs. Run/process IDs and timestamps remain provenance fields, not transformation identity inputs. A new extraction has its own extraction-scoped origin identity; do not claim cross-extraction equivalence without explicit correspondence.
6. Encode the complete lineage, not only a hash of it. Base64URL is reversible encoding, not encryption; do not put raw text, filenames, private paths or secrets in the serialized identity. A digest may be stored as a separate index/lookup aid but is not a substitute for the composite ID.
7. Retain typed transformation records and explicit parent/child references alongside the ID for querying, validation and diagnostics. The ID is not the only provenance store.

Illustrative lineage:

```text
origin element: T-ID1

stage S1 / split:
  child A: origin T-ID1 + operation split + output "text-fragment-01"
  child B: origin T-ID1 + operation split + output "equation-fragment-02"

stage S2 / normalize child B:
  output: origin T-ID1 + S1 split/equation-fragment-02 + S2 normalize

stage S3 / merge child A with another element T-ID2:
  output parents: [T-ID1/S1/text-fragment-01, T-ID2]
  output operation: S3 merge
```

The displayed paths are the decoded lineage meaning; each actual element ID is the versioned Base64URL encoding of its complete canonical lineage DAG. The merge output includes both parent histories, and a later transformation appends to that merged ancestry.

The full lineage can grow as stages split and join elements. The canonical DAG serialization avoids repeating shared ancestors; if storage/index limits later require a compact lookup key, add a separate digest without discarding the full composite identity.

### 4.3 Document identity correction

The current `CanonicalDocument.id` has a UUID default, but snapshot hydration constructs a new `CanonicalDocument` without restoring that field. `save_document()` can also derive a document row ID from the first node when no explicit ID is passed. These behaviors make node ordering influence aggregate identity and can make the in-memory domain ID ephemeral after reload.

The target contract requires `document_id` to be the stable aggregate identity supplied by the repository/run context. It must never be derived from the first content node. Hydration must restore the stable document identity. Whether the public model retains `id` or renames it to `document_id` is a compatibility decision; its semantics are not optional.

## 5. Canonical node and typed content contract

### 5.1 Node envelope

A canonical node consists of:

- stable snapshot-local `id`;
- optional `parent_id` for a top-level root or exactly one parent node;
- ordered child-node references;
- exactly one discriminated `ContentBlock` payload;
- page/source compatibility coordinates;
- typed spatial annotation;
- typed provenance/evidence links;
- producer/interpretation diagnostics where qualified;
- namespaced, versioned extension metadata only where a typed field is not yet justified.

The node envelope owns identity, containment, source linkage and cross-content relationships. The `ContentBlock` owns the semantic payload. Provider-native Python objects must never be stored in canonical content.

### 5.2 Existing content vocabulary — reuse first

The current `ContentBlock` discriminated union already includes:

- `Paragraph`, `TextItem`, `Heading`;
- `ListBlock`, `FormAreaBlock`;
- `TableBlock`, `LinedFieldGroupBlock`;
- `Figure`, `Equation`, `CodeBlock`;
- `Exercise`, `Question`, `Definition`, `Note`, `Callout`;
- `Reference`, `MetadataBlock`, `Link`;
- `PageBreak`, `PageHeader`, `PageFooter`, `TableOfContents`.

This is the starting vocabulary. Do not introduce duplicate content types where an existing typed representation already expresses the required semantics. An Equation/notation node is the canonical owner-facing element; its detailed syntax/geometry interpretation is a source-addressed notation artifact referenced by that node, not a second document hierarchy.

### 5.3 Conceptual hierarchy mapping

| Conceptual content | Existing representation | Contract disposition |
|---|---|---|
| Section | No dedicated Section content variant; represented indirectly through node containment/headings | Structural section semantics need an explicit rule; do not assume a heading alone is a section |
| Heading | `Heading` | Reuse; preserve level, number, styled text and line evidence |
| Paragraph | `Paragraph` | Reuse; preserve ordered styled runs and positioned lines |
| TextRun | `TextRun` inside `StyledText` / table cells | Inline element, not a `DocumentNode` by default |
| Equation | `Equation` | Reuse; retain LaTeX/MathML/label and inline-vs-block distinction |
| InlineReference | No dedicated typed inline-reference object; `TextRun.link_target`, `Link`, and `Reference` partially cover it | Gap: define typed inline target semantics and validate target resolution |
| List / ListItem | `ListBlock` and embedded `ListItem`; nested lists use child `DocumentNode` instances | Reuse the existing type initially, but formalize item-to-child association and nested block ordering |
| Table / Row / Cell | `TableBlock`, `TableRow`, `CanTableCell` | Reuse topology and cell semantics; current cell content is only `list[TextRun]`, insufficient for nested paragraphs/lists/tables |
| Figure / Image | `Figure` | Reuse; image resource bytes are externalized from canonical snapshot; preserve occurrence/resource distinction and asset linkage |
| Caption | `Figure.caption_text` or sibling node via `caption_node_id` | Reuse with a validated caption relationship; inline and sibling caption forms must not conflict |
| Additional pages | `DocumentNode.page`, `PageBreak`, `PageHeader`, `PageFooter` | Page is source/spatial scope, not automatically a content section |

### 5.4 Recursive block content

The canonical hierarchy must support nested block content where the source semantics require it, including:
- multiple paragraphs and nested lists in one list item;
- paragraphs, lists, figures and nested tables in table cells;
- captions and explanatory content associated with figures;
- nested sections and headings without a fixed depth limit.

The existing `ListItem` and `CanTableCell` payloads do not fully express this requirement: list items currently contain one `StyledText`; table cells currently contain text runs only. This is a real model gap, not something to solve by flattening nested content into strings or opaque metadata.

**Owner decision — container model:** Structural containers describe what a structure is; they are not themselves the source content carried inside that structure. Containers provide typed organization and ordered ownership for their child content. Examples include sections, list items, table rows and table cells. Their child content remains independently typed and is not flattened into container text.

A structural container may have a stable identity when needed to preserve containment, ordering, provenance or references, but it does not have to be a `DocumentNode` or a content-bearing `ContentBlock`. Independently meaningful content elements remain content nodes. Inline values such as `TextRun` and formatting spans remain owned values unless independent identity is demonstrably required.

The model supports recursive composition of structural containers and heterogeneous nested content in explicitly permitted combinations—for example, a list item containing paragraphs and a nested list, or a table cell containing paragraphs, equations, lists or another table. Nested tables are therefore a supported model capability from the outset. This does not require every extraction or reconstruction path to implement nested-table handling initially. The exact allowed containment combinations and compatible encoding of the existing list/table payloads will be finalized incrementally from real document examples and source-pipeline capabilities. Recursion is a model capability, not permission for arbitrary unvalidated nesting.

### 5.5 Unknown, unsupported and unresolved content

- Unknown source structures must not be coerced into an unrelated known content type.
- Unsupported native evidence remains in the immutable extraction archive and receives an explicit disposition.
- An unresolved interpretation remains distinguishable from unsupported capability and extraction failure.
- A canonical placeholder may be emitted only when its type explicitly denotes an unresolved/unsupported representation and it retains the supporting evidence references.
- Lossless evidence retention does not imply that unsupported content is fully represented in the canonical content tree.
- The canonical model must not silently discard a source facet merely because no current `ContentBlock` variant exists.

## 6. Hierarchy and containment invariants

Hierarchy represents structural containment only.

For every canonical snapshot:

1. Every node ID is unique.
2. Every node is reachable from exactly one top-level root by following child links.
3. Every non-root node has exactly one parent.
4. Parent and child representations agree in both directions.
5. No node is its own ancestor; cycles are forbidden.
6. No child reference points to a missing or foreign node.
7. No node is reachable from two parents.
8. The flat node inventory contains each reachable node exactly once.
9. Top-level roots are exactly the nodes with no parent.
10. The canonical document may contain zero content nodes only when the extraction/projection outcome explicitly explains why; an empty node list is not proof of a valid empty source.
11. Child order is deterministic and preserved by serialization/reload.
12. A malformed hierarchy is rejected or marked non-certifiable; invalid orphans are not silently appended as though valid.

The current `rebuild_index()` is a compatibility reconstruction helper, not a validator. It can rebuild a forest from flat parent pointers, overwrite duplicate IDs in `node_map`, and retain orphans at the end. It does not establish the above invariants. The target contract requires validation to be a separate explicit operation; index rebuilding must not be treated as certification.

## 7. Relationship contracts

Containment, reading order, spatial relationships and semantic relationships are different concepts. They must not be collapsed into one untyped edge list.

### 7.1 Hierarchy relationships

Hierarchy is represented by the canonical parent/child structure in §6. It is acyclic and single-parent. It does not assert reading order across separate roots or unrelated branches.

### 7.2 Reading-order sequences

Reading order is an ordered sequence of canonical node IDs, independent of containment.

A reading-order sequence must define:
- sequence identity and scope (document, page, column, region or content container);
- ordered member node IDs;
- sequence origin (native order, layout inference, explicit structure, or qualified reconciliation);
- evidence and algorithm/configuration provenance;
- whether the order is verified, inferred, partial or unresolved.

A node may participate in more than one sequence when the sequences have distinct scopes or purposes. Sequence membership must not create additional source ownership. Missing, duplicate or foreign node IDs invalidate that sequence.

The existing `children` ordering and `DocumentNode.seq` remain useful compatibility data, but they do not alone establish a document-wide reading-order contract.

### 7.3 Spatial annotations and relationships

Every persisted spatial coordinate must declare:
- coordinate system identifier;
- unit;
- origin and axis direction;
- page/surface identity;
- transform/rotation context;
- whether coordinates are source-native, normalized or display-space.

The PDF evidence model already records coordinate systems and original/normalized/display page geometry. The canonical `BoundingBox` currently stores numeric values and page dimensions but does not carry an explicit coordinate-system object. The target canonical spatial contract must close that ambiguity.

Spatial annotations belong to nodes when they describe that node's placement. Spatial relationships (overlap, containment, alignment, proximity, continuation across regions) are explicit only when they carry meaning not safely derivable from geometry. Geometry alone must not be promoted into semantic ownership or table structure. A narrowly scoped notation-structure graph is permitted for source-backed expression component membership (for example numerator/denominator, radicand, script/base, delimiter scope, matrix row/cell and vector accent attachment). This is not a general semantic relationship graph: every edge is owned by one notation artifact, stays within its established canonical content owner, retains exact source endpoints and coordinate provenance, and is jointly supported by grammar and geometry where the relation is structural.

Coordinates must be finite, non-negative where the coordinate domain requires it, and valid against the declared page/surface transform. Unknown geometry remains unknown; zero-valued defaults must not be interpreted as a measured zero-size box.

### 7.4 Source-provided links and references

Only source-provided links and references are represented in this contract. The source must actually carry the link/reference information; a textual phrase such as “see Figure 3” is ordinary text unless the PDF provides an actual link or reference annotation/target. The pipeline must not infer, synthesize or generate references or semantic relationships from wording, proximity or document structure.

A source-provided link/reference remains associated with the content element that carries it and preserves the target information available from the PDF. A web link is a supported example. If the source does not provide link/reference metadata, the canonical representation is the text itself.

The source element owns its source-provided references. A document-wide lookup index may be derived for efficient lookup, but it is not a second source of truth. Do not introduce a general semantic relationship graph in v1.

### 7.5 Page-local footnote associations

A footnote association is a distinct typed relationship, not a generated hyperlink or generic cross-reference. It may be recorded only when the marker and note-body labels match exactly after comparison-only normalization, the marker has native superscript or independently supported raised-small-text evidence, source sequence and page geometry are consistent, and the page-local candidate pair is unique. A superscript/exponent candidate without these additional signals remains unresolved.

The canonical relation references the existing marker text segment and an existing note-body paragraph. It retains the marker's exact source-span identity and character range, the note paragraph's source identities, physical page, and evidence provenance. It does not duplicate or rewrite either text. Ambiguous, multiple, unpaired, and cross-page candidates remain in the specialist result/claims and do not become canonical associations. Cross-page and document-wide resolution belongs to P5.

This is one concrete typed relationship required by the P4 Stage 3 source contract; it does not introduce a general-purpose relationship graph. Source-provided links/references continue to follow §7.4 unchanged.

## 8. Source evidence and provenance

### 8.1 Evidence ownership boundary

The extraction archive remains the authoritative record of captured source evidence. It is immutable and independent of canonical content.

The current evidence model already provides:
- frozen evidence models with forbidden extra fields;
- stable `SourceReference` identities scoped by document, page, element type, native position and extraction ID;
- explicit `CoordinateSystem` and typed bounding boxes;
- typed raw text blocks, lines, text-run atoms, characters and words;
- image resources and image occurrences as separate concepts;
- drawings, tables/cells, links, annotations and widgets;
- text representations and deterministic `TextTransformation` records;
- extraction coverage, warnings and failures;
- page and document evidence digests.

The archive adds a versioned manifest, extraction/provider/runtime/configuration identity, page outcomes, evidence digest and content-addressed binary assets. Archive reload validates evidence and asset digests.

### 8.2 Canonical-to-evidence binding

Every source-backed canonical node must have a typed provenance binding to the exact evidence archive and the source references that support it.

The binding must be sufficient to resolve:
- document ID and source digest;
- processing run and extraction/archive identity;
- source reference stable ID;
- page and native locator;
- source geometry and coordinate system where present;
- transformation IDs and their input/output values;
- canonical node ID(s) receiving the derived result;
- the producer/stage/algorithm and version that created the projection.

The existing `ExtractionBinding` on `DocumentMetadata` is the document-level archive binding. Existing `DocumentNode.source`, `bbox`, and open `metadata` fields are compatibility projections; they are not by themselves a complete typed evidence-link contract.

The canonical model must not copy all raw evidence into each node. It references the immutable archive. It must also not rely on a metadata convention whose keys or payload shape are undocumented and unvalidated.

### 8.3 Source ownership and cardinality

The current document-flow contract establishes an important invariant: every source atom in the authoritative inventory receives exactly one final flow assignment; missing, duplicate, foreign or invalid-target assignments fail validation. Current PDF text ownership treats `TextRunAtom` as the terminal text-content atom, not its aggregate block/line or derived character/word views.

For Canonical Document v1:

- Many distinct source atoms may support one canonical node.
- Each terminal source atom has exactly one terminal disposition.
- A represented source atom may resolve to one or multiple canonical target nodes when an explicit, qualified split transformation defines those outputs.
- Multiple targets must be represented by one disposition with distinct child IDs and stable output discriminators; they are not duplicate flow assignments.
- A split must partition the source atom into non-overlapping, complete source portions (or another family-qualified partition) so no source content is lost or accidentally duplicated. Intentional duplication requires an explicit operation/disposition rule.
- A merge output retains every contributing parent element ID and its lineage.
- Non-text facets (image resources/occurrences, drawings, links, annotations, widgets, table topology, document metadata) have their own inventories and reconciliation rules; text-run cardinality must not be applied blindly to all evidence types.

### 8.4 Transformation provenance

A transformation is a deterministic, auditable change from captured evidence or prior derived elements to new derived content. It must identify:
- transformation ID and derived output element ID(s);
- transformation type and reason;
- algorithm and version;
- exact input evidence references and parent element IDs;
- exact output element IDs and their stable output discriminators;
- relevant parameter/configuration digest;
- confidence/diagnostics only when defined.

A split has one parent and multiple child IDs; a merge has multiple parent IDs and one or more explicitly identified outputs. Each child retains the complete ancestry of its parent(s). A later transformation extends that ancestry. The transformation record and composite element ID must agree about inputs and outputs.

Existing `TextTransformation` captures original and resulting text, reason, algorithm/version and optional confidence. Reuse and extend existing typed transformation records; do not create a competing transformation log or rely on the ID string as the only provenance record. A notation co-analysis transformation must also identify the grammar/geometry candidate graph, packed parse/structure alternatives, solver profile/version, accepted/rejected/unresolved constraints and any resource limit that stopped resolution.

## 9. Source disposition and uncertainty

The canonical pipeline must preserve the difference between:
- **represented** — source evidence has a valid canonical target;
- **transformed** — source evidence is represented through an explicit recorded transformation (not merely changed text);
- **excluded** — a named, versioned policy intentionally excludes it and records the reason;
- **unsupported** — the adapter does not support the source capability;
- **unresolved** — the source was captured but interpretation or ownership is ambiguous;
- **failed / extraction_failure** — capture or required processing failed;
- **absent** — the source facet was checked and is absent;
- **unavailable** — the source facet could not be observed or its evidence is unavailable;
- **not_applicable** — the facet does not apply to this source/profile.

These statuses are not interchangeable. In particular, absent is not failure; unsupported is not absent; unresolved is not unsupported; and a failed extraction must not be converted into an empty canonical node.

The current table flow and completeness contracts have overlapping but non-identical status vocabularies. The target canonical disposition vocabulary must be one controlled contract with explicit mappings from existing table-flow and completeness statuses. It must not silently coerce `empty`, `absent`, `excluded`, `unresolved`, `failed`, `extraction_failure` and `unsupported` into one generic outcome.

A source disposition must include scope, source identity, outcome, target (when represented), reason/policy (when excluded or unsupported), and evidence/producer identity. Every authoritative inventory item must be accounted for exactly once.

## 10. Completeness, validation and certification

### 10.1 Separate status dimensions

The contract separates:

1. **Capture status** — whether source evidence capture completed, partially completed or failed.
2. **Projection status** — whether captured evidence was projected into canonical content without structural/provenance defects.
3. **Structural validation status** — whether canonical hierarchy, IDs, relationships, ordering and typed content validate.
4. **Reconciliation status** — whether all authoritative source inventories have complete, valid dispositions.
5. **Certification status** — whether the declared qualification profile's required invariants are satisfied.

For a notation artifact, projection status is further reported through independent outcomes: lexical/grammar recognition, geometric candidate generation, joint structure resolution, owner interleaving, display layout and rendering. These are not collapsed into one notation-complete boolean. A complete text parse with unresolved fraction geometry remains a partial notation projection; a geometry-seeded candidate with unknown glyph identity remains visible but unresolved. A renderer success never upgrades either outcome.

A single `complete` boolean must not hide these dimensions. Existing `CompletenessReport` already distinguishes extraction, projection and certification status and records inventories, findings, accounting and reconciliation.

### 10.2 Certification preconditions

A canonical snapshot may be certified only when all mandatory conditions for its declared profile hold:

- exact source identity and source digest are established;
- extraction archive/manifest identity matches the canonical `ExtractionBinding`;
- evidence and external asset digests validate;
- expected pages/facets are inventoried, or a profile explicitly declares a facet optional/unavailable with an allowed disposition;
- required source inventories are authoritative and reconciled;
- every required source atom has exactly one valid terminal disposition;
- every represented target exists in the exact canonical snapshot;
- all canonical node IDs are unique and every node is reachable from exactly one top-level content root in the document's ordered forest;
- parent/child links are reciprocal, acyclic and single-parent;
- reading-order and source-provided link/reference targets validate against the information actually present in the source;
- spatial annotations declare coordinate basis and valid transform;
- required typed content is represented without silent flattening or loss;
- no required source facet remains failed, unresolved, unaccounted or unsupported;
- producer, adapter, algorithm and effective configuration identities needed for reproducibility are recorded.

A source facet explicitly declared optional may be unsupported or unavailable without blocking a profile, but that disposition must remain visible. A profile must not silently downgrade a required facet to optional.

### 10.3 Certification does not mean semantic perfection

Certification establishes conformance to a declared evidence and projection profile. It does not claim that every semantic inference is objectively correct or that a PDF's authoring intent can always be recovered. Interpretation confidence and unresolved findings remain explicit.

A captured source can be complete while canonical projection is partial or uncertified. A structurally valid canonical tree can remain uncertified if source evidence reconciliation is incomplete. A Book may preserve unresolved/unsupported source material without converting it into certified semantic content.

## 11. Serialization, snapshot and persistence contract

### 11.1 Deterministic canonical serialization

Canonical serialization must:
- use a declared canonical schema version;
- serialize typed payloads with stable discriminators;
- preserve node IDs, hierarchy, root ordering, sibling ordering, reading-order sequences, relationships and provenance references;
- use deterministic object-key ordering and stable numeric/string representations for digest computation;
- distinguish omitted, null, empty, absent and unavailable values where semantics differ;
- avoid serializing live provider objects;
- externalize binary assets and validate content digests;
- round-trip without losing unknown-but-preserved evidence or typed outcomes.

A schema version must be explicit in the canonical payload or snapshot envelope. The current canonical model has no explicit canonical schema version; extraction evidence has its own schema version. These versions are independent and must not be conflated.

### 11.2 Immutable snapshot behavior

The existing `DocumentRepository.stage_source_snapshot()` behavior is retained as the lifecycle boundary:
- one canonical source snapshot is associated with one document and one processing run;
- an identical repeat is idempotent;
- a different payload or archive identity for the same run is rejected;
- the snapshot digest covers source, source type, title, metadata and serialized nodes;
- image bytes are stripped from canonical node JSON and stored separately;
- historical snapshots are reconstructed from their exact stored payload;
- the current document read resolves through the published run and selected artifact when run history exists.

The canonical contract strengthens the payload invariants but does not redesign run publication.

### 11.3 Hydration and index rebuilding

Hydration must restore stable document identity, typed metadata, content nodes and evidence binding. It must then validate the canonical structure before consumers rely on it.

Index rebuilding is a derived operation. It must not:
- silently overwrite duplicate node IDs;
- silently retain orphan nodes as valid;
- invent missing parent relationships;
- reorder nodes using nondeterministic map iteration;
- convert multiple roots into a single arbitrary root.

Legacy snapshots that fail new invariants require an explicit compatibility classification. They must not be silently rewritten in place.

## 12. Consumer boundary: Book

Book assembly is the first in-scope downstream consumer of the canonical source-content contract.

The Book projection:
- consumes all canonical content roots/nodes, not only the first root;
- preserves source identity and node references needed for traceability;
- records represented, unsupported, unresolved and excluded source disposition;
- preserves typed content and hierarchy where the Book vocabulary supports it;
- does not promote unresolved or unsupported content to fully understood semantic content;
- must not depend on LearningUnit, Concept, KnowledgeGraph or StudyPlan generation as part of the canonical contract.

The current BookAssembler inventories all canonical nodes and creates Book structure/content/source disposition. Its current LearningUnit-based mapping input is a deferred integration seam, not an architectural requirement of the canonical document model. That seam must be revisited only in the separate future learning-intelligence/knowledge-management design.

## 13. API projection contract

The domain contract is authoritative; API trees are projections.

A future API projection must:
- expose all top-level roots, not just `nodes[0]`;
- preserve child ordering and all node IDs;
- distinguish the document container from source-derived content nodes;
- report total node count consistently with the returned roots;
- compute image presence across the entire document;
- expose provenance/disposition only through an explicitly versioned and authorized response shape.

The existing singular `DocumentTreeResponse.root` is a legacy compatibility shape. This design does not authorize changing it. A migration must define a versioned `roots[]` contract or a documented presentation wrapper and preserve existing clients during transition. It must never silently return only the first root while claiming the entire document tree is present.

## 14. Development compatibility and future external integration

The development-phase clean-design rule in §0.5 is authoritative. There is no production CanonicalDocument V1 archive or snapshot corpus to migrate, and no earlier development-only V1 contract is entitled to compatibility support.

- Do not retain legacy `ContentBlock` discriminators, obsolete V1 fields, or old internal APIs merely to keep superseded development code functioning.
- Do not add compatibility windows, snapshot converters, archive readers, fallback serializers, dual implementations, or migration/backfill machinery for development-only artifacts.
- When the V1 contract changes, update all in-repository producers and consumers together and remove the superseded implementation and tests.
- Deterministic serialization/reload is required for the current contract; backward compatibility with obsolete development snapshots is not.
- API, Book, and other real external-consumer compatibility is outside the CanonicalDocument V1 development contract. Address it only in a separately authorized future integration design if actual external consumers or persisted production data require it.
- Schema versioning describes the current serialized contract; it is not permission to maintain multiple development-time schema paths.

This section supersedes any conflicting historical compatibility or migration language elsewhere in this contract.

## 15. Required invariants — acceptance oracle for future implementation

The following are mandatory contract tests before production adoption.

### Identity and serialization
1. A canonical snapshot has one stable document ID, distinct from node IDs.
2. Node IDs are unique; duplicate IDs fail closed.
3. Same-run identical replay yields the same canonical digest and IDs.
4. Split outputs receive distinct deterministic child IDs that retain the original ID and operation; merged outputs retain every parent lineage.
5. Repeated stage transformations preserve the complete origin-to-output path, and Base64URL decoding reconstructs the canonical lineage DAG.
6. Snapshot serialization/reload preserves all typed content, root ordering, child ordering, relationships and evidence references.
7. Canonical schema version and extraction schema version are independently recorded.
8. Binary assets are content-addressed and digest-verified; canonical JSON does not embed uncontrolled image payloads.

### Hierarchy and root
9. Zero, one and multiple top-level content roots are valid when explicitly represented.
10. Every node appears exactly once in the flat inventory and is reachable from exactly one top-level root.
11. Parent/child links are reciprocal, single-parent and acyclic.
12. Missing parents, orphan nodes, duplicate children, duplicate IDs and cycles fail validation.
13. Root and sibling ordering is deterministic and independent of UUID values.
14. The document container is not emitted as a source content node.

### Typed content
15. Every node has exactly one valid discriminated ContentBlock.
16. Nested list/table content preserves order, identity and provenance without flattening.
17. Unsupported/unknown content retains evidence and an explicit disposition.
18. Source-provided links/references preserve their source target information; no inferred or generated references are introduced.
19. Figure caption relationships are consistent; image resource and occurrence identity are not conflated.

### Relationships and spatial data
20. Hierarchy, reading order, semantic and spatial relationships validate independently.
21. Reading-order sequences reject duplicate, missing and foreign node IDs.
22. Semantic relationship kind, directionality and cardinality are enforced.
23. Every spatial annotation declares its coordinate system, unit, origin, page/surface and transform context.
24. Invalid or unknown coordinates are not silently defaulted to measured geometry.

### Evidence and certification
25. Every required source atom has exactly one terminal disposition.
26. Every represented source atom targets a node in the exact snapshot.
27. Foreign, duplicate, missing or unaccounted source references block certification.
28. Excluded outcomes require a named versioned policy.
29. Unsupported, absent, unavailable, unresolved and failed remain distinct.
30. Evidence/archive/asset digest mismatches block certification.
31. A structurally valid tree with incomplete source reconciliation is not certified.
32. Required failed or unresolved evidence blocks certification under the declared profile.

### Consumer and API behavior
33. Book assembly receives all roots/nodes and preserves source disposition.
34. No synthetic document container is mistaken for source content.
35. Tree API projections expose all roots under the versioned contract.
36. Image presence and total-node counts are computed across the entire document.
37. Existing immutable snapshots and legacy API behavior remain unchanged until an approved migration.

## 16. Open decisions for adversarial design review

The owner decisions recorded in §19 close several exploratory questions. The following remain open and require focused design work:

1. **Allowed containment combinations:** recursive container composition is agreed as a model capability, including table-in-cell nesting. Define and validate permitted parent-child combinations from concrete document examples; implement extraction/reconstruction support incrementally as demonstrated needs arise. Do not add arbitrary unvalidated combinations.
2. **Container encoding:** determine the smallest compatible representation for section, list-item, table-row and table-cell containers, including when stable container identity is required. Containers are structural representation, not content-bearing `DocumentNode` payloads by default.
3. **Reading order:** define sequence scope and its relationship to sibling/container order. The column-major default is agreed, but full-width elements interrupting text flow across multiple columns remain an open technical problem.
4. **Canonical spatial model:** define the minimum format-neutral coordinate abstraction for page geometry, columns and layout regions without leaking PDF provider types.
5. **Provenance and triage evidence:** derive the minimal diagnostic evidence schema and capture controls from actual pipeline decision points. The original extracted element is retained as-is for triage, not as a second downstream content representation.
6. **Source-provided link/reference representation:** preserve only link/reference metadata actually carried by the source; do not infer or generate references. Define only the minimal representation required by the source evidence.
7. **Source-atom policy — resolved:** each source atom has exactly one terminal disposition, while that disposition may reference multiple derived targets when an explicit split defines distinct, complete and non-overlapping outputs. Merge outputs retain all contributing parent lineages. See §§4.2.1 and 8.3.
8. **Canonical schema versioning:** decide where the version lives and how Pydantic model evolution, old snapshots and API schemas are coordinated.
9. **Document identity hydration:** define the compatible correction for `CanonicalDocument.id` and the legacy first-node-derived persistence fallback.
10. **Certification profiles:** define required versus optional source facets per adapter and how optional unsupported/unavailable outcomes affect certification.
11. **Legacy tree API migration:** choose the versioned multi-root response and compatibility period.

### 16.1 Adversarial review disposition and implementation gates

The review confirms the core domain decisions in this contract: CanonicalDocument is the logical root over an ordered forest; hierarchy is single-parent and acyclic; source evidence remains immutable and separate from canonical content; Book consumes the full canonical inventory; and no synthetic content node is introduced.

The remaining items are not a reason to expand this design into a speculative general framework. They are explicit gates for the implementation slice that touches each capability:

| Open item | Review disposition | Required gate |
|---|---|---|
| 1. Allowed containment combinations | Keep recursive composition as a model capability, not an unrestricted extraction promise. | Before implementing each nested combination, define its allowed parent-child edge and validate it against a real source fixture. |
| 2. Container encoding | Defer the concrete encoding until the first nested-list/table implementation slice. | Before that slice, define stable identity, ordered child ownership, serialization and snapshot compatibility for the selected containers. |
| 3. Reading order | Keep root/sibling order distinct from reading-order sequences. Column-major is the default for supported multi-column interpretation; full-width interruption remains unresolved. | Before emitting or certifying a reading-order sequence, define its scope, evidence and partial/unresolved semantics. Do not claim a universal document order where evidence is insufficient. |
| 4. Canonical spatial model | Do not add a generic coordinate framework speculatively. Existing extraction coordinate evidence remains authoritative. | Before persisting new canonical spatial fields or making spatial certification claims, define the format-neutral coordinate basis and transforms. |
| 5. Provenance and triage evidence | Reuse SourceReference, TextTransformation, TransformationRecord, SpanProvenance, archive/page outcomes and completeness evidence first. Capture only material decisions such as split/join, classification, ownership, order, exclusion, fallback or unresolved outcome; do not create a general transformation engine. | Before adding diagnostics, map required facts to actual decision points and identify which facts cannot be recovered later. |
| 6. Source-provided links/references | The rule is closed: preserve only metadata actually carried by the source; never infer references from text or proximity. | Define a canonical typed representation only when a source-backed fixture demonstrates the need; preserve raw evidence meanwhile. |
| 7. Source-atom policy — resolved | One terminal disposition per source atom; that disposition may reference multiple derived targets under an explicit split/conservation contract. Many source atoms may support one target; merges retain all parents. | Apply §§4.2.1 and 8.3: deterministic child IDs, complete non-overlapping source partition, and exactly one disposition per atom. |
| 8. Canonical schema versioning | Required for durable v1 snapshot writes; do not conflate canonical and extraction schema versions. | Decide version placement and Pydantic/snapshot/API coordination before the first persistence implementation. |
| 9. Document identity hydration | Required invariant, not optional cleanup. | Restore stable repository/run-supplied document identity and remove first-node-derived identity before consumers rely on the new contract. |
| 10. Certification profiles | Certification remains profile-relative; optional facets must remain visible and cannot be silently downgraded. | Define the initial PDF profile and required/optional facets before claiming PDF adapter certification. |
| 11. Legacy tree API migration | Defer API migration; preserve the singular legacy response unchanged in the initial model work. | Before exposing multi-root behavior, define a versioned roots[] response, compatibility period and consumer tests. |

These gates are capability-specific. A first implementation increment may proceed only after closing the gates it crosses; it must not silently claim support for deferred capabilities. Concrete PDF examples, persisted-snapshot fixtures and consumer tests are required where indicated. Do not delegate unresolved design choices to an implementation agent as open-ended design work.

These decisions must be resolved with concrete PDF examples, persisted-snapshot fixtures and consumer tests. They must not be delegated to an implementation agent as open-ended design work.

## 17. Adversarial risks identified before implementation

- **False-root risk:** adding a synthetic `DocumentNode` would pollute content inventories and consumers. This contract instead uses `CanonicalDocument` as the root container.
- **Dual-tree drift:** maintaining nested children and a flat node index without strict reconciliation allows duplicate, orphaned or inconsistent nodes.
- **Order ambiguity:** page-local sequence values cannot prove document-wide reading order.
- **Identity drift:** UUID defaults and first-node-derived document IDs can undermine idempotent replay and stable aggregate identity.
- **Provenance dilution:** open metadata and `SourceLocation` alone do not guarantee resolvable source evidence.
- **Content flattening:** current list-item and table-cell payloads cannot fully represent nested block content.
- **Relationship ambiguity:** payload UUID fields can point to missing or foreign nodes unless validated.
- **Coordinate ambiguity:** canonical bounding boxes do not currently carry the explicit coordinate-system contract already present in extraction evidence.
- **Certification overclaim:** a complete-looking tree is not certified unless the authoritative source inventory and archive are reconciled.
- **Compatibility regression:** changing the canonical node shape can affect Book assembly, image persistence, historical snapshots and tree API clients.

## 18. Source inspection record

Inspected at branch HEAD `95eaaddfa32cf3b1ecac9aeff5d12a8beac2c776`. The following files were read for this contract; SHA values identify the inspected versions.

| File | Inspected blob SHA |
|---|---|
| `src/learning_platform/models/document.py` | `8c9d5a92eef0e80d431f909a503f752cc5d15e52` |
| `src/learning_platform/pipeline/document/extraction/models.py` | `dc6a0215d93d79d1bcd2fe2a232f2707c0691cdd` |
| `src/learning_platform/pipeline/document/extraction/archive.py` | `2bb15ef2a4b44cf520b0013161966cbe75eb5bf5` |
| `src/learning_platform/pipeline/document/models.py` | `a5efa9a0f9878edc2238656f1c9c19147e4a5788` |
| `src/learning_platform/pipeline/document/segment.py` | `b03e0f6f3c47ed870ca79de3db525b0720e6b552` |
| `src/learning_platform/pipeline/document/detect.py` | `f500d54ce0b888c15ad9337307537d0093369c11` |
| `src/learning_platform/pipeline/document/resolve.py` | `238fae03620e28bf9154af06cf609a6052f690b9` |
| `src/learning_platform/pipeline/document/table_contracts.py` | `03fe5dfa353cba6a00c64abb7b693a62de787c07` |
| `src/learning_platform/pipeline/document/table_topology.py` | `04218d02afdcc1c197929c62ae9d5cb572093612` |
| `src/learning_platform/pipeline/document/verify.py` | `3e2e0cc2077b91eec8dbc550b662d142c5a54c15` |
| `src/learning_platform/pipeline/document/emit.py` | `290f0d88fb03b6122b37a5087a8bd22b779e178a` |
| `src/learning_platform/pipeline/document/structure.py` | `d2cc65890e4bc3a0981eaa3e88e49b52ee6e0c5a` |
| `src/learning_platform/pipeline/document/completeness.py` | `b09262f90927f8d612cc5363257c169768d451d8` |
| `src/learning_platform/infrastructure/persistence/repositories/document.py` | `c6ed88e7dbcc8c57a82240c6baac6344b2814090` |
| `src/learning_platform/api/routes/documents_read.py` | `c220f19adf3e55ebb31981b90bb8e75ed30c0842` |
| `src/learning_platform/api/schemas.py` | `88870f442805384f546a2bdde3afb069ff3f7fc4` |

The inspection was static source review. No tests were executed for this design deliverable.

## 19. Owner decisions recorded during design review

The following decisions were confirmed after the initial contract draft. They supersede conflicting exploratory wording earlier in this document.

### 19.1 Content and structural containers

- Containers represent structure; they are not the content contained within them.
- Containers provide typed organization and ordered ownership for nested content. Examples include sections, list items, table rows and table cells.
- Content remains independently typed within those containers. It must not be flattened into container text.
- A container may have a stable identity when needed for containment, ordering, provenance or references, but it need not be a `DocumentNode` or content-bearing `ContentBlock`.
- Inline values such as text runs and formatting spans remain owned values by default.
- The model supports recursive container composition, including a table nested inside a table cell. Parent-child combinations remain explicitly permitted and validated; recursion does not mean arbitrary nesting.
- Extraction and reconstruction support for individual nested combinations is implemented incrementally when real documents demonstrate the need. A model capability does not imply immediate implementation of every extraction path.
- If extraction cannot reliably reconstruct a nested structure, preserve available source evidence and report the limitation rather than inventing structure.

### 19.2 Reading order and multi-column interruption

- The default multi-column reading order is column-major: top-to-bottom within the first column, then top-to-bottom within the next column.
- A full-width image or table may be associated with the column geography in which it is encountered. This association alone does not resolve how text flow in the other columns is interrupted and resumed.
- The full-width-element/multi-column-flow problem remains an open technical problem for pipeline design. The canonical contract must not pretend that a column assignment solves it.

### 19.3 Source-provided links and references

- Preserve links/references only when the source PDF actually carries the relevant information (for example, a web-link annotation/target).
- Do not infer or generate references from text such as “see Figure 3”, proximity or structural interpretation. Without source-provided reference information, represent the text as text.
- The source element owns its references. A document-wide lookup index may be derived, but is not another source of truth.

### 19.4 Original extracted element for triage

- Preserve the original extracted element as-is for triage and debugging.
- It is not a second canonical content representation and is not intended as downstream content for consumers.

## 20. Approval and implementation boundary

This document is the proposed Canonical Document Contract v1 design baseline. The adversarial review of the baseline is complete. Owner decisions recorded in §19 remain authoritative; §16.1 records the review disposition and capability-specific gates for unresolved details. This is not a blanket declaration that every capability is ready to implement: each implementation increment must close the gates it crosses in its separately approved plan.

**It does not authorize implementation.** Production changes, migrations, API changes, runtime behavior changes, or changes to the PDF qualification profile require a separately approved implementation plan.

## 21. Source fidelity and scan-to-emit processing requirements

The CanonicalDocument contract is dependent on the behavior of the complete source-processing path. For PDF, canonical emission is the result of PyMuPDF capture, segmentation, detection, resolution, verification, emission, canonical construction and source reconciliation. The canonical model must not be treated as ready independently of the processing behavior that populates it.

### 21.1 Immutable source template / mould

The initial PyMuPDF capture is the source of the immutable source template (also referred to as the source mould). It is created from the existing initial capture; a second PyMuPDF pass must not be introduced solely to create a separate template.

The source template preserves the original observations and addresses captured from the source, including original full-length span observations, character boundaries and locations. Later segmentation, joining, classification, specialization or relocation may change the pipeline's working representation, but must not rewrite the original source observations.

The template is not a second canonical content tree. It is the immutable source reference against which the evolving working interpretation and final emitted content can be reconciled.

The final assembly is constrained by the source mould. Any variance from the source's original structural context, reading order or physical placement must be justified and traceable. A semantic specialization (for example, recognizing an equation within a paragraph or cell) must not arbitrarily detach that content from its source context.

Keep original source address distinct from current/logical pipeline location. Composite element identity and transformation lineage are defined by §4.2.1. Exact typed source-locator fields and locator strength remain capability-specific; do not add speculative general transformation infrastructure.

### 21.2 Source observations as structural processing entry points

PyMuPDF structural observations establish evidence-backed processing entry points and source ownership. They are not necessarily final semantic classifications.

The processing model should provide common content-recognition capabilities to applicable bounded contexts while retaining specialized processors for structures that require them. A bounded table cell, for example, remains owned by its table topology while its content can be recognized as prose, list, equation or mixed content. Paragraph processing must likewise recognize special objects within paragraph content.

This is a common processing model with context-aware specialization, not unbounded recursion. Each delegation must have an explicit owner, permitted child/processor relationship, evidence handoff, resource/depth bound and termination condition. Only concrete, source-backed nesting combinations are required at each implementation increment.

### 21.3 Paragraph, inline equation and table semantics

A paragraph containing inline equations remains a paragraph. Its content composition must preserve the ordered relationship between prose and mathematical content, with mathematical identity retained. A paragraph without equations remains a paragraph with a different content composition. The exact typed encoding must be compatible with the existing canonical vocabulary and demonstrated consumer behavior; do not fragment paragraphs or flatten inline math to avoid that decision.

Table-cell content remains bounded by table ownership and topology. Existing rich-content behavior must be preserved. Equation handling is a known weak point in general and is materially worse inside table cells; the table path must be explicitly qualified against the general mathematical recognition/reconstruction contract. The current `CanTableCell.content` type or an intermediate dictionary alone is not sufficient evidence that content is or is not lost: trace the actual emitted, validated, persisted and reloaded representation.

### 21.4 CanonicalDocument entry criteria

The following entry criteria supplement the structural, identity, evidence, snapshot and consumer invariants elsewhere in this contract. They are proposed mandatory gates for the capability being implemented; they do not require every capability to be implemented in one increment.

| ID | Mandatory entry criterion |
|---|---|
| **EC-01 — Source fidelity** | Preserve captured PyMuPDF facts, geometry, original source addresses, full-length span observations, reading order and source context. The source mould is immutable; layout fidelity is non-negotiable. |
| **EC-02 — Structural entry points and ownership** | Identify the source observation establishing each processing unit, its owner, permitted delegates, evidence retained and termination conditions. |
| **EC-03 — Common processing with bounded specialization** | Make common recognition capabilities available in applicable contexts while preserving specialized table/math/figure/list handling. Bound recursion, delegation, nesting and resource use explicitly. |
| **EC-04 — Mathematical fidelity** | Preserve mathematical structure and meaning, including inline/display distinction, script/base ownership, fractions, grouping, unsupported outcomes and source provenance. LaTeX generation alone is not proof of correctness. |
| **EC-05 — Table fidelity** | Preserve topology, merged/split cells, headers, titles/captions, spans, cell ownership and existing rich-content behavior. Qualify equations and mixed content inside cells. |
| **EC-06 — Canonical representation** | Represent verified paragraph, inline math, table-cell and nested content without silent flattening, loss or opaque substitution. Verify serialization and reload. |
| **EC-07 — Provenance and accountability** | Retain immutable source references and make split/merge/classification/relocation/exclusion/unresolved decisions traceable. Keep original source address distinct from current logical location. |
| **EC-08 — Real-PDF regression qualification** | Establish representative source fixtures, independently trusted expected transcriptions/structures, source visual review, historical regression status and test-to-requirement traceability. |
| **EC-09 — Complete behavioral test evidence** | Prove complete relevant behavior, not merely component execution or seam contracts. Representative actual PDFs must traverse the relevant production workflow and assertions must compare emitted canonical content and relationships against independently established source expectations. |

### 21.5 EC-09 — Mandatory complete behavioral test evidence

EC-09 is mandatory and is consistent with repository `AGENTS.md` §4.3.

Tests must establish observable behavior and required invariants. A component being called, a boundary being crossed, a node being emitted, a method returning successfully, or a model serializing does not establish that the resulting document is correct.

For PDF-to-CanonicalDocument behavior, the test strategy must include representative actual PDF inputs traversing the relevant production workflow and assertions against independently established expected results. Assertions must cover applicable source content and mathematical meaning, paragraph continuity and prose/inline-math relationships, table topology and cell content, reading order, physical placement, source ownership/provenance, explicit unsupported/unresolved outcomes, and canonical persistence/reload or downstream consumption where in scope. Assertions limited to node counts/types or presence of LaTeX are insufficient.

The test plan must distinguish:
- **Unit/mechanics tests** — individual rules and algorithms.
- **Component/contract tests** — a component boundary and exchanged contract.
- **Workflow/integration tests** — cooperation across required processing stages.
- **End-to-end behavioral tests** — representative actual inputs through to independently asserted outputs.
- **Regression tests** — previously demonstrated behavior remains correct.

Not every requirement needs every level. However, whenever correctness depends on multiple collaborating stages or an actual input/output artifact, workflow or end-to-end evidence is mandatory. Existing seam tests remain valuable for isolation and diagnosis; classify and retain them rather than discarding them, but do not present them as proof of complete behavior.

Expected results must be independently established from source evidence, not copied from current implementation output and treated as truth. Use source visual inspection where layout or grouping is material. Include positive, negative, boundary, ambiguous and unsupported cases. Preserve historical regression intent and explain any correction to stale expected results.

A qualification report must identify the fixture/source set, expected-result provenance, assertions, test level, exact commands, environment, exit status, actual results, skips/deselections, failures and residual unverified behavior. Tests merely authored, collected, inspected, partially executed or reported by another agent must not be represented as executed and passing. Test quantity, code coverage and a green seam suite are not substitutes for behavioral evidence.

The detailed processing gap register and evidence limitations are recorded in [Canonical Document Processing Gap Review](../reviews/canonical-document-processing-gap-review-20261205.md).

## 22. Supplemental scan-to-emit source inspection record

This supplemental inspection supports §21 and the processing-gap review. It was performed against source revision `87f8dc068b250a3bc4d64789e535d5107a8a41d9`, which is the parent of the documentation-only CanonicalDocument baseline branch HEAD at the time of review. The following are source blob SHAs from that revision:

| File | Inspected blob SHA |
|---|---|
| `src/learning_platform/pipeline/document/runner.py` | `210fb077c3a8af7e5f376deddd86504427d54f5b` |
| `src/learning_platform/pipeline/document/segment.py` | `b03e0f6f3c47ed870ca79de3db525b0720e6b552` |
| `src/learning_platform/pipeline/document/detect.py` | `f500d54ce0b888c15ad9337307537d0093369c11` |
| `src/learning_platform/pipeline/document/resolve.py` | `238fae03620e28bf9154af06cf609a6052f690b9` |
| `src/learning_platform/pipeline/document/emit.py` | `290f0d88fb03b6122b37a5087a8bd22b779e178a` |
| `src/learning_platform/pipeline/document/math_reconstruction.py` | `e7c948db904aa7dd7293a7b3d1d184f2af55f846` |
| `src/learning_platform/pipeline/document/verify.py` | `3e2e0cc2077b91eec8dbc550b662d142c5a54c15` |
| `src/learning_platform/pipeline/document/structure.py` | `d2cc65890e4bc3a0981eaa3e88e49b52ee6e0c5a` |
| `src/learning_platform/pipeline/document/table_builder.py` | `eddcff354fad4204a3f61b209e51d607de8d2b0b` |
| `src/learning_platform/models/document.py` | `8c9d5a92eef0e80d431f909a503f752cc5d15e52` |

This was static inspection. It did not execute tests, establish a complete PDF fixture inventory, or prove the actual canonical persistence/reload behavior of every intermediate rich-content path. Those remain EC-08/EC-09 qualification work.
