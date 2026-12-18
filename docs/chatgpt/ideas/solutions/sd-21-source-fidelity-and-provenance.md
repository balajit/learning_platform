# SD-21 — Source Fidelity and Provenance

> **Solution Design — 2026-12-07**
>
> Preserve the student's original learning material throughout PDF processing. Keep the original PyMuPDF observations unchanged, retain a simple link from reconstructed content to those observations, and record enough information about changes and failures to diagnose where content was lost, altered, or misplaced.

## Design status

| Field | Value |
|---|---|
| Parent Problem Definition | PD-21 — Source Fidelity and Provenance |
| Target contract | `docs/chatgpt/designs/canonical-document-contract-v1.md`, especially §§8–10, 19.4 and 21 |
| Status | Solution design aligned to the CanonicalDocument contract; implementation and real-PDF behavioral qualification remain outstanding |
| Primary purpose | Preserve learning content and make PyMuPDF processing defects diagnosable |
| Implementation | Design only; no production implementation is authorized by this document |

## 1. Purpose and scope

Learning Platform processes students' PDFs to create useful learning experiences. The important outcome is that the material in the original document remains available and is represented accurately enough that students do not lose text, mathematical content, tables, figures, reading order, or meaningful physical context.

PD-21 therefore has a practical purpose:

**When reconstructed content differs from the original PDF, an engineer must be able to find the original observation, see what the pipeline did to it, and identify where the difference arose.**

This is not a forensic document-authentication system, archival preservation platform, or commercial-document audit system. It does not need a general provenance framework, a full PDF object-history model, or elaborate authenticity claims.

The target CanonicalDocument contract already establishes the authoritative boundaries:

- The initial PyMuPDF capture creates the immutable source template (source mould). Do not run PyMuPDF a second time solely to create another copy of it.
- The extraction archive is the authoritative immutable record of captured source evidence.
- The existing extraction evidence models and archive provide source references, coordinates, transformations, coverage, warnings, failures, digests, and content-addressed assets.
- PageLayout and later reconstruction structures are derived working interpretations. They must not overwrite the source template.
- CanonicalDocument references the evidence archive; it must not duplicate all raw source evidence in canonical nodes.
- The original extracted element must remain available as-is for triage and debugging, not as a second canonical content representation.

PD-21 defines the minimum preservation and diagnostic behavior around these existing capabilities. It does not create a competing evidence model or replace the canonical contract.

## 2. What must be preserved

The fidelity requirement is about preserving what the source contains and where it appears—not requiring every PDF detail to become a separate canonical content node.

| Source information | What must remain available |
|---|---|
| Text | Original captured text and character/span boundaries; reconstructed text must be traceable to its source observations |
| Mathematical content | Original text/drawing observations and their positions; reconstructed mathematical structure must not silently replace or discard the source |
| Tables | Original cell/content observations, source positions, and table ownership/topology evidence |
| Figures and images | Image resource and page occurrence/placement evidence, plus associated labels/captions where captured |
| Layout | Original geometry, page identity, coordinate system, orientation and source order |
| Reading order | Original observation order remains distinguishable from any reconstructed reading sequence |
| Source context | Source digest, extraction identity, page, source reference and capture context |
| Processing changes | Meaningful normalization, joining, splitting, classification, relocation, correction, exclusion or unresolved decisions |

The source template is the comparison baseline. A reconstructed result can legitimately organize content differently—for example, combine several spans into a paragraph or recognize an equation inside a paragraph or table cell. Such changes are acceptable only when the original observations remain intact and the derived result can be related back to them.

**Never make the reconstructed value the only surviving copy of source content.**

## 3. Minimum provenance model

Reuse the current extraction and canonical contracts. The following is the minimum information needed to answer routine processing-triage questions.

### 3.1 Source and extraction identity

Use the identity already established by the extraction archive:

- Source document identity and SHA-256 digest of the original PDF bytes.
- Extraction identity and archive/manifest identity.
- Processing run identity.
- PyMuPDF/MuPDF and relevant runtime versions, plus the effective capture configuration already recorded by the archive.
- Capture outcome, page outcomes, warnings and failures.

These identify which PDF and which capture produced the observations. The filename and PDF metadata are descriptive only; they are not source identity.

Do not add PDF signature validation, incremental-revision forensics, external attestations, or author identity checks to the normal learning-material workflow. Reconsider only if a concrete product requirement requires them.

### 3.2 Source observation reference

Use the existing `SourceReference` and evidence archive as the source locator. A source reference must resolve within the exact extraction and identify, as available:

- Page.
- Element/evidence type.
- Native position or observation locator.
- Stable source reference ID.
- Original geometry and coordinate system when the evidence has geometry.

Keep the original source address distinct from the current PageLayout or logical reconstruction location. A block moved into a different paragraph, cell, column, or semantic structure must still point to where it was observed in the PDF.

Do not invent PDF object-level addresses where PyMuPDF does not expose them. The existing source reference and geometry are sufficient for the intended debugging workflow.

### 3.3 Original extracted element for triage

Preserve the original extracted element exactly as captured, in the immutable extraction archive. It must be retrievable through its source reference.

The retained element is for:
- comparing source observation with the working interpretation and final canonical output;
- inspecting original text, geometry, ordering and relevant API attributes;
- determining whether a defect first appeared during capture or a later processing stage;
- supporting reproducible regression fixtures.

It is not a second canonical content representation and is not exposed as learning content to downstream consumers.

Do not copy the full raw element into every PageLayout or CanonicalDocument node. Store references; retrieve the original from the archive when needed.

### 3.4 Transformation record

Reuse the existing `TextTransformation` and other typed transformation records in the extraction evidence model. Record a transformation when it changes source content or its meaningful representation.

A useful transformation record identifies:

- transformation ID and reason/type;
- algorithm or processing stage and version, including grammar, geometry-rule, joint-solver and convention-profile versions;
- exact input source-reference, candidate-graph node/edge IDs, packed-root IDs and parent element ID(s);
- resulting value/evidence, accepted/rejected/unresolved constraint decisions and child element ID(s);
- stable output discriminator for each child and the iteration/decision that produced it;
- relevant configuration/parameters and resource-limit outcomes where needed to reproduce the result.

Every baseline element receives an origin ID. Every meaningful transformation creates a new derived ID carrying the complete origin-to-output lineage. A split creates multiple child IDs from one parent; a merge creates an output whose parent set contains every contributing input. Each later stage extends, rather than replaces, the lineage. The composite ID is Base64URL encoding of a canonical serialization of the complete lineage DAG. Keep the typed transformation records as queryable provenance; do not rely on decoding IDs as the only audit mechanism.

This is not a requirement to log every internal function call. Record changes that matter to fidelity or diagnosis: for example, text normalization, span joining, character correction, content splitting, relocation, or exclusion.

For a transformation that does not change text but changes ownership or location, retain the source reference and the resulting logical location/owner in the existing processing or provenance record. Do not introduce a universal event graph solely for this purpose.

### 3.5 Canonical binding

Follow CanonicalDocument §8:

- `DocumentMetadata.ExtractionBinding` identifies the evidence archive.
- Each source-backed canonical node has a typed binding to the source references that support it.
- The binding resolves to the exact extraction, page, native locator, geometry/coordinate system where available, and relevant transformation IDs.
- The binding identifies the canonical node receiving the derived content.
- The producing stage/algorithm and version are available through the existing processing context; every derived element ID resolves to its complete parent/transformation lineage.

The extraction archive remains authoritative for original observations. Canonical nodes carry references, not copies of the evidence archive.

## 4. Processing rules

These rules apply across capture, segmentation, detection, resolution, verification, emission and canonical construction.

1. **Capture once, preserve the result.** The initial PyMuPDF capture is the source template. Do not introduce another extraction pass just to construct a second baseline.
2. **Never mutate source observations.** Segmentation, grouping, classification, specialization, correction and relocation operate on derived working data.
3. **Keep both locations.** Preserve the original source address and geometry separately from the current logical PageLayout/canonical location.
4. **Keep source and reconstructed order distinct.** Reconstructed reading order may differ from extraction order, but must not overwrite it.
5. **Keep ownership traceable.** Every reconstructed source-backed element identifies the source observations and parent element IDs from which it came. For text flow, each terminal `TextRunAtom` has exactly one disposition; an explicit split may point that disposition to multiple child IDs only when the child source portions form a complete, non-overlapping partition.
6. **Record meaningful changes.** If content is joined, split, normalized, corrected, moved, excluded or left unresolved, preserve the source link and the reason/outcome using existing contracts.
7. **Do not silently drop content.** If content cannot be interpreted or represented, retain the source evidence and use the applicable explicit disposition/failure outcome.
8. **Keep evidence independent of interpretation.** A failed or incomplete PageLayout reconstruction must not destroy the source template or make capture evidence unavailable.
9. **Keep the archive verifiable.** Archive/manifest and asset digest validation must continue to establish that the captured evidence being inspected is the evidence originally stored.

These rules support the CanonicalDocument source-mould and provenance requirements (EC-01 and EC-07). They also preserve the source evidence needed to qualify mathematics, tables, paragraphs and canonical emission under EC-04–EC-06.

## 5. Minimal issue-triage checks

PD-21 needs a small set of checks that quickly separates capture problems from reconstruction problems. These checks use existing archive, evidence, transformation, disposition and completeness contracts.

| Check | Question answered | Failure signal / triage direction |
|---|---|---|
| **Source identity** | Does the archive refer to the intended original PDF? | Digest or source identity mismatch: investigate ingestion/source selection before PyMuPDF processing |
| **Capture outcome** | Did capture complete for the document and relevant page/facet? | Page failure, warning or incomplete coverage: investigate capture/API behavior; do not treat missing observations as absent content |
| **Evidence integrity** | Can the original observation and any referenced asset be loaded and do their digests validate? | Missing reference or digest mismatch: investigate archive creation, storage or reload |
| **Source-reference resolution** | Does each reconstructed source link resolve to the expected observation in the same extraction and page? | Dangling, foreign-extraction or wrong-page reference: investigate source binding or later processing |
| **Source preservation** | Is the original extracted element unchanged and retrievable? | Original value/geometry/order changed or missing: source-mould preservation defect |
| **Transformation trace** | If the output differs, is the meaningful change recorded with input and output linkage? | Unexplained content or location difference: identify the first stage that changed or detached the evidence |
| **Source disposition** | Is each authoritative source atom accounted for exactly once under the applicable ownership contract? | Missing, duplicate, invalid-target or silently discarded source atom: projection/reconciliation defect |
| **Canonical binding** | Does every source-backed canonical node resolve through its extraction binding to its supporting evidence? | Node without valid provenance: canonical projection/binding defect |

A failed check should identify the affected source reference/page and the earliest stage at which the invariant no longer holds. The diagnostic outcome should be specific enough to distinguish:

- capture did not observe the content;
- capture observed it, but the working interpretation lost or altered it;
- reconstruction retained the content but assigned the wrong structure, order or location;
- canonical emission or persistence failed to carry the derived content or its source binding;
- evidence is unavailable, so the cause cannot yet be established.

Do not add a separate scoring system or a large diagnostic framework. Existing warnings, failures, source dispositions, transformation records and completeness findings should carry these outcomes.

## 6. Fidelity assessment

Fidelity is assessed against the original observations and visible source, using the dimensions relevant to the content being processed. It is not one universal score.

| Dimension | Practical question |
|---|---|
| Content | Is the original learning content retained without unexplained omissions, additions or substitutions? |
| Geometry and placement | Can the original position and coordinate context be recovered, and is any relocation explainable? |
| Order and continuity | Is the source order retained, and is any reconstructed reading order justified? |
| Structure and ownership | Does the content remain associated with the right paragraph, equation, table, cell, figure or other owner? |
| Traceability | Can the output be followed back to its original source observation and meaningful transformations? |

A source observation can be faithfully preserved even when its semantic interpretation is unresolved. Conversely, a plausible-looking paragraph or table is not faithful if source text, math, cell content or layout has disappeared.

Use the CanonicalDocument disposition vocabulary rather than inventing PD-21-specific statuses:

- represented;
- transformed;
- excluded;
- unsupported;
- unresolved;
- failed / extraction_failure;
- absent;
- unavailable;
- not_applicable.

These outcomes must remain distinct. In particular, no extracted text is not proof that the source region contains no text; an unavailable observation is not an absent source element; and an unresolved interpretation is not permission to discard the original evidence.

PD-20 owns ambiguity and confidence. PD-22 owns completeness and information-loss accounting. PD-21 ensures that both can refer to the actual source observations.

## 7. Lifecycle responsibilities

| Stage | PD-21 responsibility |
|---|---|
| **Capture** | Establish source/extraction identity; preserve original PyMuPDF observations, source addresses, geometry, API context, page outcomes and capture failures in the archive |
| **Segment** | Retain links to original observations while creating working regions and blocks; do not replace source locations with segmented locations |
| **Detect** | Ensure each candidate identifies the observations that triggered it; a candidate classification is not a new source fact |
| **Joint interpretation** | Preserve source membership/order while grammar and geometry hypotheses constrain one another; retain packed alternatives, solver iterations, rejected constraints and unresolved component assignments |
| **Resolve / Emit** | Group, split, specialize, correct or relocate content only after joint interpretation; record meaningful transformations and canonical bindings |
| **Verify** | Check source links, preservation, ownership/disposition and unexplained differences against the source template |
| **Emit / Structure** | Bind canonical content to its supporting source references and transformations; do not copy the full archive into canonical nodes |
| **Completeness / persistence** | Reconcile source dispositions and verify archive references and assets remain resolvable after persistence/reload |

The same source observation can support more than one intermediate candidate. Final ownership and disposition must nevertheless follow the relevant canonical contract; in particular, the authoritative terminal text inventory must not be duplicated across canonical targets.

## 8. Validation requirements

PD-21 validation must show that original learning material survives the actual processing workflow and that failures can be localized. Tests should use the existing source fixtures and archive/canonical contracts rather than inventing a separate provenance test framework.

| Test level | Minimum behavioral evidence |
|---|---|
| Unit / mechanics | Original observations are not mutated by representative grouping, normalization, relocation and correction operations; source references remain intact |
| Component / contract | Archive references resolve; archive and asset digests validate; transformations identify their inputs and outputs; invalid or foreign references are rejected |
| Workflow / integration | Source links survive segmentation, detection, resolution, verification, emission and canonical construction |
| End-to-end / real PDF | Representative PDFs retain independently checked text, math, table and figure content, source placement/order context and traceability through the canonical output |
| Regression | A demonstrated loss, substitution, relocation or provenance defect remains covered by a fixture and an assertion against independently established source evidence |

Required behavioral assertions:

1. The original extracted element can be retrieved unchanged from the archive after downstream processing.
2. A reconstructed output can be traced to the correct source digest, extraction, page and source reference.
3. A meaningful output change has a corresponding transformation and a new derived ID carrying the complete parent lineage.
4. Split outputs have distinct deterministic child IDs and account for non-overlapping source portions; merged outputs retain all contributing parent IDs.
5. Original geometry and source order remain available even when the reconstructed location/order differs.
5. Missing or failed capture evidence is reported as such and is not silently represented as absent content.
6. Every authoritative source atom is accounted for according to the CanonicalDocument ownership contract.
7. Canonical source bindings still resolve after persistence and reload.
8. When an output mismatch is introduced in a processing stage, the checks can identify the affected source observation and narrow the defect to capture, interpretation, emission or persistence.

Follow CanonicalDocument EC-08 and EC-09 and repository `AGENTS.md` §4.3 for fixture selection, independently established expected results, real-PDF workflow coverage, exact test commands and honest reporting of execution results. Unit and seam tests alone do not establish end-to-end fidelity.

Validation status is **designed, not executed**. The source fixtures, expected results and actual workflow results must be qualified before claiming behavioral verification.

## 9. Scope decisions

| Classification | Decision |
|---|---|
| **Required now** | Reuse source digest and extraction identity; preserve immutable initial PyMuPDF observations; resolve source references; retain original geometry/order; record meaningful transformations; reconcile source dispositions; preserve canonical evidence bindings; provide the minimal triage checks above |
| **Existing capability to reuse** | Extraction evidence models, `SourceReference`, coordinate systems/bounding boxes, `TextTransformation`, coverage/warnings/failures, evidence digests, extraction archive/manifest, content-addressed assets, `ExtractionBinding`, typed canonical provenance, completeness/reconciliation |
| **Extensibility seam** | Keep original source address distinct from current logical location; extend existing typed transformation contracts with composite output IDs and complete parent/child lineage |
| **Deferred** | PDF digital-signature validation, incremental-revision forensics, C2PA or external attestations, archival preservation workflows, generalized provenance ontologies beyond the bounded transformation-lineage DAG, universal fidelity scores, per-operation event logging, duplicate raw-evidence copies in canonical nodes |

Reconsider a deferred capability only when a concrete learning-platform requirement or observed PDF fixture demonstrates that the existing source digest, archive, references, transformations and capture diagnostics cannot answer the required question.

## 10. Design conclusion

PD-21 is satisfied at the design level when Learning Platform can preserve the original PyMuPDF capture unchanged, trace reconstructed learning content to that capture, explain meaningful changes, and identify whether a content defect arose during capture, reconstruction, canonical emission or persistence.

The smallest sufficient solution is the existing immutable extraction archive and source template, stable source references, existing transformation records, canonical evidence bindings, source dispositions and a focused set of triage checks.

**Keep the student's source material. Keep the evidence needed to explain what happened to it. Do not build a forensic provenance platform around it.**


## 11. Adversarial review addendum — PyMuPDF capture and source-reference boundaries

**Review date:** 2026-12-06  
**Review disposition:** Revised; implementation remains unauthorized.

The preservation model is intentionally small and appropriate for learning material. The key gap to close before implementation is precision about what PyMuPDF actually exposes, which observations are distinct, and what a source reference can honestly locate. The following clarifications supplement §§2–5.

### 11.1 Preserve the original PDF and the initial API observations as different things

There are two related preservation layers:

1. **Original source:** retain the original PDF bytes (or a stable source object) and its digest. This is the ultimate visual/source reference.
2. **Initial capture evidence:** retain the immutable outputs and capture outcomes actually produced by the one authorized PyMuPDF capture, including the exact API family, parameters/flags, version and coordinate context.

The capture archive is not a byte-for-byte copy of every PDF content-stream operator. PyMuPDF's extracted records are observations exposed by the library. Do not describe them as the complete PDF object graph or as a lossless decoding of every PDF operator. If a later defect requires evidence not exposed by the initial capture, record the gap and use the original PDF for a separately authorized, versioned investigation; do not silently mutate or retroactively redefine the original capture.

### 11.2 PyMuPDF observation families to preserve when included in the capture profile

| API family | Source observation to retain | Important limitation for provenance |
|---|---|---|
| `Page.get_text("rawdict")` / TextPage raw-dict | Text blocks, lines, spans and character-level values/geometry/style exposed by the selected flags | Character records are extraction observations, not PDF object IDs; sorting and clipping alter the returned view |
| `Page.get_texttrace()` | Low-level text trace, character/glyph codes, font/style/geometry and paint sequence | Trace sequence and glyph IDs are extraction-scoped; they are not durable cross-document identities |
| `Page.get_bboxlog()` | Ordered paint-operation category and bounding box; optional-content layer name where available | Sequence index is meaningful in the corresponding capture/version; it does not identify every underlying PDF object |
| `Page.get_drawings(extended=True)` | Vector path items, style, bounds, sequence and exposed grouping/clip/layer information | A path is not automatically a semantic figure component or table boundary |
| `Page.find_tables()` | Table candidates, candidate bounds, rows/cells and extraction results if the capture uses them | Candidate topology is derived interpretation, not immutable source truth |
| `Page.get_image_info()` | Each displayed image occurrence and its geometry/transform and optional digest/xref data | An occurrence is distinct from its underlying image resource; xref may be unavailable or zero |
| `Page.get_images(full=True)` / `Document.get_page_images()` | Referenced image resources and referencer information | May include resources not actually displayed; preserve separately from displayed occurrences |
| `Page.get_fonts()` / `Document.get_page_fonts(full=True)` and `Document.extract_font()` | Referenced font resources, referencers and available extracted font-program bytes/metadata | Resource lists may be supersets of actual uses; font bytes can be unavailable or empty |
| `Page.get_links()`, `Page.annots()`, `Page.widgets()` | Link, annotation and widget observations, including available destinations, bounds and properties | These are distinct source facets; a page's text extraction does not account for them |
| `Document.get_toc()`, `Document.get_page_labels()` | Outline entries, destinations and page-label definitions | These are source navigation metadata, not proof of visible heading hierarchy or complete index coverage |
| `Document.to_json()`, `to_markdown()`, `to_text()`, `to_chunks()` | Exact higher-level derived outputs if used during initial capture | Preserve as derived observations with their configuration/version; never substitute them for lower-level evidence |

The capture profile declares which families were actually collected. This table is not an instruction to call every API or to add a second capture pass. If a family was not collected, the archive must say so; a missing record must not be presented as a captured empty result.

### 11.3 Source references must be honest about locator strength

A stable `SourceReference` is an address within one extraction, not a claim that PyMuPDF returned a permanent PDF object identifier for every element.

- Use native xref/referencer values only for APIs that actually expose them, and retain their scope (document, page, resource, XObject).
- For character, span, path, image-occurrence or table-candidate observations without native object IDs, use a deterministic extraction-scoped locator based on the captured family and occurrence/sequence context. Retain the original geometry and relevant API sequence/index.
- Do not use bbox alone as identity: distinct overprinted objects can share or overlap bounds.
- Do not use a resource xref as the identity of every occurrence that displays that resource.
- Do not treat a glyph ID as a stable identity outside its font/resource context.
- Preserve original page number and coordinate basis separately from later logical owner, reading order or relocated region.
- If the API cannot disambiguate two observations, preserve both with distinct capture occurrence identities where available, or record the locator ambiguity. Do not invent an object address.

### 11.4 Capture configuration and rendering context

For every captured page/family, retain enough context to reproduce the meaning of the observation: PyMuPDF and MuPDF versions; API and output mode; extraction flags; clip/sort options; OCR language and settings if OCR is part of the declared profile; page rotation/CropBox/MediaBox and coordinate transform; optional-content configuration where relevant; and render DPI/colorspace/annotation visibility for visual references.

In particular:
- `Page.get_text(sort=True)` is a coordinate-based ordering option, not proof of human reading order.
- `Page.get_pixmap(annots=...)` changes whether annotations appear in the reference render; record the setting rather than treating the render as context-free.
- Optional-content layers can change visible content. Preserve the effective layer configuration when a render or observation depends on it.
- Clipping, flags and OCR settings can change what the API returns. An empty result under one configuration is not proof of source absence.

### 11.5 Minimal source-preservation regression cases

The existing §8 test requirements should explicitly cover:
1. One displayed image resource used multiple times: resource identity remains shared while each placement remains separately addressable.
2. Referenced-but-not-displayed image/font resources: they are not mislabeled as visible occurrences or actual text uses.
3. Overprinted/covered text and drawing paths: original observations remain retrievable even if the rendered result obscures them.
4. Rotated pages, non-default CropBox and clipped extraction: source geometry and coordinate transform survive reload.
5. Same bbox for distinct observations: source locators do not collapse them.
6. Text trace glyph/code disagreement with raw-dict Unicode: both captured facts and their API provenance remain available.
7. TOC, page labels, links, annotations and widgets: non-text navigation/interaction evidence survives independently of text extraction.
8. Capture warnings, empty outputs, unavailable APIs and page-level failures: outcome is retained and is not rewritten as observed absence.
9. Serialization/archive reload: exact captured values, source locators, API context, assets and digests remain stable.

**References:** [PyMuPDF Page API](https://pymupdf.readthedocs.io/en/latest/page.html), [TextPage API](https://pymupdf.readthedocs.io/en/latest/textpage.html), [Document API](https://pymupdf.readthedocs.io/en/latest/document.html), [PyMuPDF functions](https://pymupdf.readthedocs.io/en/latest/functions.html), [PyMuPDF change log](https://pymupdf.readthedocs.io/en/latest/changes.html). Documentation checked 2026-12-06; the exact repository-pinned PyMuPDF/MuPDF build and its focused fixtures govern qualification.

### 11.6 Review completion

The source-preservation contract now distinguishes original PDF bytes from PyMuPDF's initial observations, resource identity from page occurrence, and native PDF locators from extraction-scoped locators. This prevents overclaiming that the archive is a complete PDF object graph while preserving a simple, practical path to diagnose content loss.

## 12. Semantic-oracle provenance and fixture revision — EQB-09

A semantic expectation is a separate reviewed artifact, never a field inferred from recognizer output or source-oracle candidate lists. Bind every adjudication row to immutable case ID plus fixture revision; source PDF SHA-256, generator/source-spec revision and source TeX hash where applicable; capture profile/version, P1 archive ID, P2 source-index hash and exact nested observation locators; page/region and canonical owner path/type (or explicit not-established reason); ordered source atom/token identities and supported alternatives; production/grammar/rule versions and expected disposition; human reviewer identity/qualification/date, independent-review status and second-review/owner resolution where required.

AI self-adjudication and prior AI independent-review reports remain separately labelled recommendations. Do not overwrite historical review artifacts or relabel them as human approval. When a fixture is corrected, preserve the original PDF and expected result, create a new fixture revision with new hashes and rerun P1/P2 correspondence; do not mutate a source hash under a stable case ID without recording the revision.
