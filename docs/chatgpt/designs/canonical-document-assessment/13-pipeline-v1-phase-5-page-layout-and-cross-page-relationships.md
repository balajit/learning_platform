# 13 — Pipeline V1 Phase 5: Page Layout and Cross-Region Relationships

**Status:** Architecture/design proposal — not implementation authorization  
**Branch:** feat/dev_canonical_model_impl  
**Inputs:** SD-18 page layout and spatial organization; SD-19 cross-region and cross-page relationships; Pipeline V1 architecture (Part 09); Phases 2–4 (Parts 10–12); Canonical Document Contract v1  
**Scope:** Page-frame interpretation, page-local region inventory, spatial relationship mapping, cross-region/cross-page continuity, native PDF navigation, page labels, and source-faithful student navigation.


> **Cross-cutting identity rule:** Every canonical element entering baseline A receives an origin ID. Any meaningful family-specific transformation creates a new Base64URL composite ID carrying the complete lineage through all prior splits, joins, merges and other transformations. Split outputs require distinct stable child discriminators; merge outputs retain every parent lineage. Preserve the typed transformation records and source accounting rules. See Canonical Document Contract v1 §4.2.1 and Part 14 §6.5; family-specific designs must not define competing identity schemes.

---

## 1. Executive decision

Phase 5 adds page-level organization and document-wide relationship capabilities to the independent PDF Pipeline V1. It establishes how source-backed content is arranged on each page and how supported logical content, navigation targets, and references connect across regions and physical pages.

**Decision:** implement two coordinated but independently owned capabilities over the immutable Phase 1 source mould:

1. **SD-18 — page-local layout:** establish a common page frame, inventory page regions, preserve component membership, and record spatial relationships without asserting semantic ownership or reading order.
2. **SD-19 — cross-region/document relationships:** evaluate content-specific continuation, preserve multi-page source bindings, capture and resolve native PDF navigation, and maintain page-label identity without manufacturing links or targets.

This is not a universal document graph or a single page-layout classifier. Outputs are typed page-region maps and evidence-backed relationship decisions consumed by the canonical builder. Stages derive deterministic lineage-complete IDs for transformation outputs under the shared identity contract; the canonical builder remains the only authority that materializes canonical elements, hierarchy, and canonical relationship projections.

**Governing rule:** spatial organization is not reading order; adjacency is not continuity; a textual mention is not a hyperlink; and a PDF page index is not a printed page number.

| Design | Responsibility | Does not own |
|---|---|---|
| SD-18-S1 | Immutable page frame and coordinate interpretation | Region detection, reading order, semantic grouping |
| SD-18-S2 | Page-region inventory, columns, spatial relationships, page-local disposition | Table/figure internals, caption semantics, global reading order, cross-page joins |
| SD-19 continuity | Content-family-specific continuation across regions/pages | Adjacency-based merging or semantic correctness |
| SD-19 navigation | Native outlines, links, destinations, page labels, target resolution | Invented links, printed TOC/index auto-linking, arbitrary PDF action execution |
| Canonical builder/reconcile/certify | Typed canonical projection, source binding, accounting and validation | Re-reading the PDF or inventing source facts |

Phase 5 consumes Phases 2–4 and Phase 1 evidence. It does not repeat table topology, figure composition, notation recognition, or text extraction.

## 2. Scope and non-goals

### In scope

- Immutable page-frame context: source/page identity, MediaBox, CropBox, rotation, coordinate frames and transforms.
- Explicit distinction between unrotated page, rotated/display, destination-view, and rendered-pixel coordinates.
- Page-local region candidates built from source observations and accepted upstream regions.
- Region identity, component membership, discontiguous geometry, nested/overlapping regions, and derived envelopes.
- Spatial relationships: containment, overlap, alignment, adjacency, separation, column membership, spanning, and page-edge relationships.
- Evidence-backed candidate roles for columns, headers, footers, sidebars, margins, page furniture, and mixed regions.
- Cross-region/cross-page continuity for prose, lists, tables/cells, figures/captions, equations/derivations, headings/sections, notes/footnotes, code/preformatted content, exercises/proofs/examples, callouts/sidebars, and multi-column flow.
- Preservation of original fragment boundaries, source atoms, per-page locations, and exact transformations when logical content is reconstructed.
- Native PDF outline/bookmark inventory, link annotations, destination/action kinds, page labels, including malformed/unsupported/unresolved observations.
- Distinction between PDF outlines and printed TOCs; source links and visible link text; physical page indices and printed labels; internal, external, remote, and launch actions.
- Canonical source bindings for content supported by multiple pages/regions.
- Student navigation behavior for verified source targets, including return-to-origin context.
- Typed evidence, uncertainty, provenance, reconciliation, completeness, serialization/reload, and Book projection requirements.

### Explicitly out of scope

- Replacing Phase 1 PyMuPDF capture, mapper, source mould, or observation index.
- Re-extracting text, images, drawings, tables, equations, or glyphs.
- Reconstructing table topology/cell ownership (Phase 2), figure internals/captions (Phase 3), or notation/within-page display layout (Phase 4).
- Replacing PD-02 reading-order decisions with geometric sorting.
- General semantic interpretation, concept extraction, knowledge graphs, or learner-specific learning plans.
- Inferring source hyperlinks from prose, matching headings, page labels, proximity, or numbering.
- Automatically converting printed TOC/index page references into canonical links under Canonical Document Contract v1.
- Universal printed-page-number resolver, semantic bibliography matching, generated backlinks, or a reconstructed PDF-outline substitute.
- Arbitrary PDF action execution, external URI fetching, remote document retrieval, or local filesystem path resolution.
- Cross-document relationships, a general relationship discovery engine, or OCR/vision reconstruction of image-only content.
- Production implementation, persistence migrations, API changes, or runtime rollout in this deliverable.

## 3. Current-state assessment and architectural implications

### 3.1 Verified V1 model baseline

The current src/learning_platform/models/v1/document.py defines:
- CanonicalDocumentV1 with pages, roots, nodes, reading order, native objects, and diagnostics.
- PageRecord with page number, PageGeometry, and a source address.
- PageGeometry with width, height, rotation, coordinate-space label, MediaBox, and CropBox.
- SpatialBounds with numeric bounds and a coordinate-space string.
- DocumentNodeV1 with one optional bounds value and source addresses.
- OrderSequence and ReadingOrder for distinct scoped order sequences.
- NativeObjectRecord with a generic kind and payload dictionary.

The file imports the existing legacy ContentBlock union. This design does not assume the V1 content contract is complete merely because the V1 envelope exists.

### 3.2 Confirmed gaps relevant to Phase 5

The current V1 envelope is a useful starting point, but does not yet express Phase 5 invariants as typed, validated contracts:

1. **Page frame:** PageGeometry records boxes and a coordinate-space label but does not fully model transform graph, units, axis direction, origin, page/surface identity, transform direction, or derivation provenance.
2. **Region inventory:** no dedicated page-region map with stable page-scoped identity, candidate/accepted disposition, component membership, discontiguous geometry, alternatives, and upstream owner references.
3. **Spatial relationships:** bounds and node geometry do not represent measured relationships between regions/components with evidence, coordinate frame, disposition, and provenance.
4. **Page roles:** no typed distinction between candidate spatial roles and accepted region classifications.
5. **Native navigation:** generic NativeObjectRecord payload is insufficient as a canonical contract for link kinds, outline hierarchy, named destinations, source hot spots, action targets, page labels, or destination view parameters.
6. **Page identity:** PageRecord.page_number alone does not distinguish physical zero-based index, stable source-page identity, PDF-defined label, visibly printed label, and student display numbering.
7. **Cross-page binding:** SourceAddress.page_number and node source-address lists are a foundation, but do not specify ordered fragments, original region membership, boundary markers, continuation transformations, and exact terminal-source-atom accounting.
8. **Relationship ownership:** hierarchy and reading order exist, but typed boundaries are needed to prevent spatial facts, inferred continuity candidates, native navigation, and semantic references from collapsing into one collection.

These are contract gaps, not a requirement to put every value on CanonicalDocumentV1. Extend existing evidence/canonical contracts where the concept belongs; introduce a new typed value only for a distinct identity, lifecycle, invariant, or relationship.

### 3.3 Consequences if unresolved

- Comparing coordinates from different frames creates false region overlap, incorrect destinations, and corrupted source crops.
- A single bounding rectangle can absorb whitespace or unrelated content between discontiguous components.
- Sorting blocks by top coordinate can interleave columns.
- Merging adjacent page fragments can join unrelated paragraphs/tables/equations and lose source locations.
- Treating a page label as a physical index can navigate to the wrong page.
- Treating all PDF actions as URLs/internal links creates unsafe or invalid navigation.
- Generic dictionaries prevent schema-level validation and stable consumer behavior.
- A visually plausible document can remain incomplete if native links, outlines, page labels, or source fragments are unaccounted for.

## 4. Ownership and dependency model

### 4.1 One source inventory, multiple interpretations

Phase 1 remains the sole capture authority. Its immutable source mould/archive must include the qualified observations required by Phase 5, or the capture profile must be explicitly extended and qualified first.

Inputs include source/document/extraction identity; page boxes, rotation and matrices; raw text hierarchy, characters, direction and writing mode; extraction/paint/reading order as distinct dimensions; image occurrences/resources; drawings and clip/group context; native table candidates and Phase 2 region/topology evidence; Phase 3 figure/image/vector/caption evidence; Phase 4 notation/display evidence; source links/outlines/destinations/page labels where captured; and original page bytes or an independently retained render only under the declared review policy.

Phase 5 must not reopen the PDF to create competing observation identities. A missing API/field is a capture-contract dependency, not a reason for isolated second capture.

### 4.2 Responsibility boundaries

| Owner | Owns | Phase 5 interaction |
|---|---|---|
| Phase 1 / PD-00 | Source/page identity, immutable observations, coordinate systems/transforms | Authoritative page/source evidence |
| PD-01 / PD-23 | Character identity and font/glyph characterization | Reference text labels and typography evidence |
| PD-02 | Reading order | Consume spatial constraints; make independent ordering decisions |
| PD-03 / PD-04 | Text grouping/continuity and text geometry/baselines | Supply text group and geometry evidence |
| Phase 2 / SD-10–12 | Table region, topology, cell ownership/content | Preserve table identity/components; do not rebuild internals |
| Phase 3 / SD-13–17 | Image/figure regions, payloads, composition, captions, vectors | Preserve figure/component identities |
| Phase 4 / SD-05–09 | Notation, expression structure, inline/display layout | Preserve equation identity and within-page grouping |
| Phase 5 / SD-18 | Page-local spatial organization | Establish page-region map and spatial relations |
| Phase 5 / SD-19 | Cross-region/page continuity and native navigation | Establish supported logical continuity and source target resolution |
| PD-20–22 | Ambiguity, provenance, completeness | Apply common contracts, not parallel versions |
| Canonical builder | Canonical IDs, hierarchy, typed content and projection | Consume accepted decisions; sole canonical construction authority |
| Reconcile/certify | Exact source accounting and invariants | Validate fragments, relationships and declared capability |

### 4.3 No duplicate semantic ownership

A page region may contain a table, figure, equation, paragraph, or several independent elements. Phase 5 records where structures occur and how they relate spatially; it does not reclassify table cells, figure panels, equation symbols, or paragraph text.

One source observation keeps one source identity even if multiple region/relationship assessments reference it. Overlap and shared membership are permitted when supported; observations are not cloned to force exclusive ownership.

## 5. Phase 5 pipeline

The dependency order is:

- Phase 1 source session and immutable source mould
- PD-00 page-frame context
- SD-18-S1 page frames
- SD-18-S2 page-region maps and spatial relationships
- Phase 2–4 accepted local content/region assessments
- SD-19 family-specific continuity
- SD-19 destination resolution for links, outlines and page labels
- typed V1 canonical projection
- reconcile, completeness and certification
- Book/student navigation projection

Detailed stages:

1. **Capture qualification:** verify Phase 1 profile has page boxes/transforms, source observations, and native navigation facets required by the target capability.
2. **Freeze page frames (SD-18-S1):** preserve original page coordinate facts and establish explicit frame mappings without mutating source geometry.
3. **Build page observation index:** reference original text/image/drawing/table/figure/equation/navigation observations by stable source address.
4. **Inventory regions (SD-18-S2):** form page-local candidates from coherent observations and accepted upstream structures.
5. **Measure spatial relations:** record containment, overlap, alignment, adjacency, gaps, columns, spanning and page-edge relationships in a named frame.
6. **Resolve page-local map:** retain supported, partial, conflicting, insufficient-evidence or unavailable outcomes.
7. **Capture native navigation:** inventory document outlines, page links, annotation/widget cross-checks, destinations/actions and page-label definitions as separate facets.
8. **Assess continuity (SD-19):** evaluate candidate joins separately for each content family using page maps and owning specialist evidence.
9. **Resolve targets:** map native destinations to captured physical pages and supported page/content locations without overclaiming precision.
10. **Canonical projection:** emit typed nodes, source bindings, spatial annotations and source-provided navigation through the single V1 builder.
11. **Reconcile/certify:** account for source observations, relationship decisions, fragments, links, outline entries and page-label facets.
12. **Student projection:** expose verified navigation and logical continuity while retaining source-page inspection and return-to-origin behavior.

Page-map partiality must not block an individually supported table or figure. An outline parse failure must not block prose reconstruction. An unresolved paragraph continuation must not block a valid source link. These capabilities have independent outcomes.

## 6. SD-18-S1 — Immutable page frame and coordinate interpretation

### 6.1 Required facts

For each physical page preserve:
- stable source page identity and zero-based physical page index;
- page rectangle and its coordinate frame;
- MediaBox and CropBox as distinct source facts;
- page rotation and original transformation/rotation/derotation matrices where exposed;
- coordinate-system identifier, unit, origin, axis direction and page/surface identity;
- capture API/runtime/profile provenance;
- page-label rule and resolved-label references, separately from geometry;
- render dimensions and rendering parameters as derived evidence only.

Do not replace the source frame with a normalized rectangle. Do not assume MediaBox equals CropBox or that content outside the CropBox is absent.

### 6.2 Coordinate rules

Distinguish source-native/unrotated page coordinates, rotated/display coordinates, destination-view coordinates, and rendered pixels. A coordinate is not comparable across frames without an explicit transform. Each derived geometry records input frame, output frame, transform identity/direction and derivation provenance. Apply a transform exactly once.

Page rotation differs from local image/figure/chart/text orientation. A locally rotated image does not imply a rotated page. Preserve component-local transforms independently.

### 6.3 Verification and qualification gap

The SD-18 evidence baseline includes seven one-page PDFs, all reporting zero page rotation. This is useful page-space evidence but does not qualify non-zero rotation, nontrivial CropBox offsets, or arbitrary transformed pages.

Before claiming these capabilities:
- add controlled fixtures with non-zero /Rotate;
- add CropBox/MediaBox offset fixtures;
- validate known points/bounds in each frame against the original PDF and a parameterized render;
- verify destination points and source crops after transformation;
- preserve unsupported/inconsistent mappings as unresolved.

Rendering is corroborating evidence, not source-native truth. Record render profile/version, page box, rotation, resolution, colorspace and transform whenever used for verification.

## 7. SD-18-S2 — Page region inventory and spatial relationship map

### 7.1 Region inventory

Build the region inventory from all relevant source observations and accepted specialist regions. A single text extractor's block list is not the page inventory.

Candidates may include text/prose groups and columns; accepted Phase 2 table regions; accepted/unresolved Phase 3 figure/image/vector regions; Phase 4 mathematical/display regions; sidebars, callouts, marginal notes, page furniture; and mixed regions containing several content families.

For each region preserve:
- stable page-scoped identity;
- role and candidate/accepted/rejected/unresolved disposition;
- original source observation references;
- component identities and per-component bounds;
- derived union envelope separately from component set;
- parent/child or nested membership where supported;
- upstream specialist owner and region identity;
- alternative boundaries/memberships and evidence;
- page-frame and transform references;
- disposition and reason.

A union bounding box is a spatial convenience, not a claim that every point inside belongs to the region. Discontiguous figures, detached legends, multi-column structures and nested content retain component geometry.

### 7.2 Region roles

Candidate roles include primary text region, column, header, footer, sidebar, margin, page furniture, figure/table/equation-containing region, and mixed region. A top/bottom location on one page does not prove header/footer. Accept a role only when repeated placement, alignment, typography, page-edge relationship, source structure or visual evidence supports it.

Whitespace/margins may explain separation or column gaps but are not content nodes. Preserve measured gaps where useful.

### 7.3 Spatial relationship vocabulary

Record evidence-backed page-local relations:
- containment/partial containment;
- intersection, overlap and boundary crossing;
- adjacency and measured whitespace separation;
- shared alignment, baseline, row or column alignment;
- above/below and left/right in the declared frame;
- column membership and candidate column boundary;
- spanning/crossing an apparent column boundary;
- component membership in a discontiguous region;
- page-edge/margin relationship;
- candidate wrap/interleaving between text and graphical regions.

A relation identifies endpoints and kinds, coordinate frame, measured geometry/gap/alignment, evidence, method/configuration and disposition. A bare label such as “near” or “overlaps” is insufficient without its measurements and frame.

### 7.4 Overlap, nesting and columns

Page content is not necessarily a mutually exclusive partition. Preserve overlapping and nested candidates. A caption can be its own text region and spatially associated with a figure; a figure can be contained in an explanatory region; a column can contain multiple paragraphs and a table.

Identify candidate columns using repeated alignment, vertical extent, whitespace separation, writing direction and visual structure. Do not interleave columns by sorting blocks by top coordinate. Pass constraints to PD-02; it remains the reading-order owner. Spatial order does not decide which region is read first.

### 7.5 Page-map dispositions and reprocessing

| Disposition | Meaning |
|---|---|
| SUPPORTED_REGION_MAP | Regions and material spatial relationships are supported for the declared scope |
| PARTIAL_REGION_MAP | Some regions/relations supported; material boundaries or membership unresolved |
| CONFLICTING_REGION_MAP | Competing boundaries, memberships or interpretations remain plausible |
| INSUFFICIENT_EVIDENCE | Available evidence cannot establish the requested region/relation |
| OBSERVATION_UNAVAILABLE | Required source modality or page context was not captured/accessed |

Keep per-region and per-relation outcomes even when the page map is partial. Reprocess only an affected region when new independent evidence can answer a specific question. Preserve prior candidates; stop when supported, rejected, or unresolved with no new evidence. Do not loop through arbitrary tolerances or rerun the entire page.

## 8. SD-19 — Cross-region and cross-page continuity

### 8.1 Continuity is content-specific

Continuity is a reconstruction decision, not a consequence of adjacency, similar geometry, matching typography or sequential numbering. Each content family requires its own evidence and owner.

A candidate records source fragment identities/order; page and region identities; content family and owning specialist; boundary type; supporting/conflicting evidence; proposed transformation and exact inputs/outputs; ambiguity disposition; canonical target assigned only by the builder; and source-atom accounting result.

When uncertain, preserve fragments separately and mark the candidate unresolved. Do not join content merely to improve readability.

### 8.2 Prose and paragraphs

Evidence may include a visibly cut sentence/paragraph, explicit continuation cues, line-end hyphenation evidence, compatible typography/indentation, matching text-group sequence, and absence of intervening content that explains a new start. No single cue is universally sufficient: lack of punctuation, lowercase next-page opening, or matching font is not proof.

For an accepted logical paragraph preserve all original text atoms and identities, per-fragment page/region geometry and order, page/column boundary facts, original hyphens/soft hyphens/whitespace/punctuation, and exact reversible transformations for the student-readable view. Do not remove hyphens or insert spaces based only on a plausible suffix.

### 8.3 Lists and nested items

Require consistent marker/numbering sequence, indentation, hierarchy, typography and source reading-order evidence. Numbering continuity alone is insufficient. Preserve markers, indentation, item order, nesting and fragment locations. Do not manufacture missing markers or flatten nested items. If canonical list-item content cannot preserve heterogeneous children and multiple locations, keep fragments separate and record the model gap.

### 8.4 Tables and cells

Evidence may include explicit “continued” labels, repeated table number/title, compatible schema, repeated headers, aligned columns after coordinate normalization, row sequence and source context. Repeated headers are evidence, not proof; similar geometry is weak evidence.

Preserve repeated headers as source observations even if a compact student view suppresses them. A table may split mid-row or cell content may continue across pages; preserve row/cell fragment ownership and locations. Do not invent rows, merge ambiguous cells, or coerce a new table into an existing table based on column similarity. Phase 2 owns table topology/content; Phase 5 decides whether separately reconstructed fragments are one logical table.

### 8.5 Figures, captions, panels and legends

A figure may continue across pages or have a caption/legend elsewhere. Use source structure, explicit numbering/continued labels, established component relationships and qualified layout evidence. Preserve Phase 3 resource/occurrence/component identities. Page adjacency alone does not associate a caption. Matching numbers are evidence, not a universal join rule.

### 8.6 Equations and derivations

Preserve equation identity, ordered lines, alignment anchors, operators, labels and per-line source locations. Do not join independent equations because labels are consecutive or alignment is similar. Phase 4 owns within-page notation/display grouping; Phase 5 joins only after stable local equation/line identities exist. If canonical notation cannot represent one logical equation with multiple locations and line boundaries, retain fragments and record the gap.

### 8.7 Headings, page furniture, notes

A heading at page bottom may precede content on the next page. Use hierarchy, heading level/numbering, source sequence and section context; proximity alone does not establish containment. Running headers/footers and page numbers are page furniture, not duplicate content headings.

Footnote/endnote association requires matching marker/label and source context, not nearest-position matching. Preserve marker/note text, superscript/style evidence, order and geometry. Ambiguous note-body matches remain unresolved.

### 8.8 Code, examples, exercises, proofs and callouts

Preserve indentation and line breaks for code, pseudocode, commands and preformatted blocks. Worked examples, exercises, problem statements, solution steps, proofs, definitions, theorems and answer keys retain content-family boundaries and ordered steps. A detached callout/sidebar/marginal note needs explicit markers, connector/leader evidence, source structure or qualified visual review—not proximity alone.

For a full-width figure/table interrupting multi-column flow, preserve column fragments and spanning object separately. PD-02 resolves reading sequence; Phase 5 supplies spatial constraints and candidate continuity.

### 8.9 Outcomes

Use PD-20 ambiguity states, not a new numeric confidence system. Distinguish source-structured/directly observed; strongly supported reconstruction; tentative candidate; unresolved; rejected; unsupported by capability; unavailable due to missing evidence; and failed operation. A strong reconstruction remains distinct from a source-provided relationship.

## 9. SD-19 — Native PDF navigation and page identity

### 9.1 Separate source facets

Capture/account separately:
1. document outline/bookmark entries and hierarchy;
2. page link annotations and hot-spot rectangles;
3. ordinary annotation and widget/form-field entries;
4. destination/action dictionaries and named-destination observations;
5. page-label rule definitions;
6. resolved per-page labels;
7. visible printed TOC/index/reference text through normal content capture.

A link annotation and text under its hot spot are different facets. A PDF outline is not a printed TOC. Page links, ordinary annotations and widgets are separate PyMuPDF APIs/iterators. Where full /Annots accounting is required, reconcile typed iterators with annotation xref/type inventory. A mismatch is a finding, not permission to omit an item.

### 9.2 Outline capture

Where supported, use the detailed outline API (for example, Document.get_toc(simple=False)) and retain order, hierarchy level, title, page field/indexing semantics, destination kind/raw data, target page/point/zoom, filename/remote target or named destination, xref/locator, supported open/collapsed state, and malformed/unsupported/unresolved outcome.

Do not treat a simplified page field as the complete destination. An outline item without an in-document target may remain a useful non-navigable label. The PDF outline is navigation metadata, not the document's complete semantic section hierarchy.

### 9.3 Link and annotation capture

Use the qualified page-link API (for example, Page.get_links() or Page.links()) for link dictionaries. Keep ordinary annotations and widgets separately inventoried. Preserve source page/identity, hot-spot rectangle/frame, link/action kind, original URI/filename/remote target/internal destination, target page/point/zoom, named destination, raw destination and provider outcome.

Fields differ by link kind. Keep missing, empty, malformed, unsupported, outside-document and unresolved distinct. Do not coerce remote GoTo or launch actions into internal page links or web URLs. Distinct annotations with identical targets remain distinct.

### 9.4 Page labels

Keep separate:
- physical zero-based page index;
- stable source-page identity;
- PDF-defined page label;
- visibly printed page label, if reconstructed;
- destination view;
- student display number, which is a UI convention.

Capture page-label rules and resolved labels independently. Labels may repeat or be non-unique. Do not assume printed “12” means physical index 11; do not synthesize a source label when absent.

### 9.5 Target resolution precision

Resolve only to the narrowest level supported:
1. exact native destination/page/location;
2. canonical node at that location only when geometry and ownership mapping are reliable;
3. page-only target when only page is established;
4. unresolved/unsupported when target cannot be mapped.

Preserve original PDF destination and normalized canonical mapping separately. Validate target page bounds and apply coordinate transforms exactly once. A page-only link stays page-only; do not guess a paragraph or heading.

### 9.6 Printed TOC, index and textual references

Printed TOCs, indexes, citations, footnotes and cross-reference wording remain source content with their own geometry, text, style and reading order.

Under Canonical Document Contract v1:
- do not turn printed TOC page numbers into canonical links;
- do not convert index labels/ranges into verified targets;
- do not resolve bibliography citations by author/year matching;
- do not turn “see Section 4.2” or “Figure 7” into a source link without a source-provided target.

A derived search/navigation index may locate canonical content, but is a rebuildable presentation projection, not a source relationship or second source of truth. Clickable printed-reference resolution requires a separately approved typed contract distinguishing inferred from source-provided navigation.

### 9.7 Safe student navigation

The learning application is a reader, not a PDF action executor. Internal source links navigate to validated page/location. External links follow explicit product/security policy. Remote targets remain distinct. Launch actions and local file paths are not executed. Extraction never fetches external/remote targets. Unresolved/unsupported targets are not working links. Retain the referring source/canonical location so the student can return to the exact context.

## 10. Canonical V1 contract and target design

### 10.1 Reuse existing contracts

Canonical Document Contract v1 already separates hierarchy/containment, scoped reading-order sequences, spatial annotations/relationships, source-provided links/references, typed Figure/Reference/Link/TableOfContents content, figure-caption association, evidence bindings, transformation provenance and source dispositions. Phase 5 must use these rather than add a parallel relationship graph.

### 10.2 Minimal typed contract extensions to define

Before implementation, close these precise gaps:

**Page-frame contract**
- coordinate-system identity (unit, origin, axis direction, page/surface identity);
- typed transform reference with source/target frame, matrix/direction and provenance;
- immutable original geometry plus separately derived transformed geometry.

**Page-region contract**
- stable page-scoped region identity;
- candidate/accepted/rejected/unresolved disposition and supported role;
- component membership with source references and per-component geometry;
- derived envelope separate from component geometries;
- nested/overlap relations and upstream owner references;
- evidence, alternatives and method/configuration provenance.

**Spatial relationship contract**
- typed relation kind and endpoint identities/kinds;
- measured facts (overlap, gap, alignment, relative position) and coordinate frame;
- evidence and derivation provenance;
- supported/partial/conflicting/unresolved disposition;
- no automatic conversion to semantic relationships or reading-order edges.

**Cross-page fragment/source binding**
- ordered source fragments with source addresses, page/region identities, geometry and boundary facts;
- exact source atom membership and one terminal disposition per atom;
- typed transformation with all inputs/outputs and reversible display transformation where required;
- multiple source fragments may support one canonical node only when the content/provenance contract preserves every original location;
- canonical IDs assigned solely by the builder.

**Native navigation contract**
- typed source link/action kind, original destination, source hot-spot geometry and identity;
- typed outline entry with source order/hierarchy and destination state;
- typed page-label rule and resolved-label facets;
- target-resolution outcome and exact page/location mapping;
- source-provided vs derived/inferred distinction;
- consumer-safe action disposition; never store an executable action as an instruction to run.

These are proposed typed capabilities, not prescribed class names or a mandate to put every value in document.py. Reuse immutable extraction evidence types where they already express the source facet. Canonical content references the evidence archive through the established extraction binding rather than copying provider dictionaries.

### 10.3 No generic relationship graph

Do not introduce a universal edge type for spatial, semantic, navigation and continuity relations. It duplicates hierarchy, reading sequences, spatial annotations, typed Link/Reference content and provenance.

For V1:
- containment uses canonical hierarchy;
- reading order uses scoped sequences;
- spatial placement uses node annotations and typed spatial relations where needed;
- source navigation remains owned by its source element/link/outline contract;
- figure/caption and other typed associations use their existing contracts;
- accepted cross-page logical content is one canonical item with complete source bindings only when supported;
- tentative continuity remains in interpretation diagnostics/provenance;
- if a real case requires a typed continuation relation between separate nodes, propose the smallest extension after a corpus case demonstrates it.

### 10.4 Builder, reconciliation and certification

The builder consumes accepted region/continuity/navigation decisions and source references. It does not reopen the PDF, create observations, guess page labels/targets, assign ownership from proximity, merge unresolved fragments, or turn textual mentions into links.

Reconciliation validates:
- every in-scope observation/navigation facet has one documented disposition (or explicitly permitted multi-facet relationship);
- every multi-page canonical node has all source fragment bindings;
- every source atom has exactly one terminal disposition;
- no source text is duplicated/lost by joining;
- every link/outline/page-label facet is accounted for, including malformed/unsupported entries;
- every target resolves to a captured page or is explicitly outside/unresolved;
- every geometry comparison uses a declared frame/transform;
- no reading order is inferred from spatial order alone.

Certification is capability-profile-specific. Region mapping can be supported while continuity/navigation remains partial. Certification is not a claim of perfect semantic understanding.

## 11. Student-facing projection

### Primary reading experience
- Present reconstructed content in verified hierarchy and reading order from owning contracts.
- Keep original page/region context available for every content item.
- Present a logical multi-page item only when continuity is established and all source locations remain accessible.
- Avoid exposing extraction fragments as separate student content when one logical item is qualified.
- Keep uncertain fragments separate.
- Preserve source-page inspection for a fragment, equation line, table row/cell, figure panel or note.

### Navigation panel and links
Where a PDF outline is valid, preserve its order/nesting and navigate to supported destinations. Untargeted entries are non-navigable labels. Identify it as PDF-provided navigation, not reconstructed semantic hierarchy. Internal links navigate to verified targets; external links follow explicit policy; remote/launch actions remain distinct and unsupported unless explicitly approved.

Textual references without source targets remain text, while ordinary search may still find matching material. Returning from a destination restores the referring source/canonical location, not merely the first page.

### Page labels and reflow
Expose PDF-defined or visibly printed labels without confusing them with physical index/UI numbering. Reflow, responsive layout, font scaling and accessibility settings must not change canonical identity, source page identity, link targets, source order or continuity decisions.

## 12. Implementation sequence (design proposal)

**5.0 — Contract and capture qualification**
- Audit source mould for page boxes/transforms, navigation facets, and region references.
- Verify exact PyMuPDF/MuPDF behavior against pinned runtime.
- Define typed page-frame, region, spatial-relation, fragment-binding and navigation contracts.
- Close Canonical Document Contract v1 compatibility gaps.

**5.1 — Page frame**
- Implement immutable frame records and transform validation.
- Add non-zero rotation, CropBox offset, local component rotation and render-coordinate fixtures.
- Preserve original and derived geometries separately.

**5.2 — Page-region inventory**
- Build candidates from source observations and accepted Phase 2–4 regions.
- Preserve component identities, nested/overlapping membership and discontiguous bounds.
- Retain unresolved/rejected alternatives.

**5.3 — Spatial relationship map**
- Emit typed page-local relations and measurements.
- Identify candidate columns, spanning regions, sidebars, margins and page furniture.
- Pass constraints to PD-02 without creating global reading order.
- Verify material boundaries with targeted source review.

**5.4 — Native navigation capture**
- Inventory detailed outlines, page links, annotation/widget cross-checks, destinations/actions and page labels.
- Preserve malformed/unsupported/unresolved facets and duplicate annotations.
- Reconcile source inventory views and identities.

**5.5 — Cross-region continuity**
- Start with one content family at a time and its owning specialist.
- Implement boundary evidence, candidate/accepted/rejected decisions and source-fragment bindings.
- Preserve reversible transformations and all page/region locations.
- Keep uncertain cases separate.

**5.6 — Destination resolution and canonical projection**
- Resolve source destinations to page/location only to supported precision.
- Add canonical-node targets only when mapping is reliable.
- Project source navigation and accepted multi-page content through the single builder.
- Keep inferred/printed-reference resolution out of source-link contracts.

**5.7 — Reconciliation, certification and student behavior**
- Validate source accounting, atom cardinality, geometry frames, targets, reload and Book projection.
- Verify navigation round-trip and return-to-origin behavior.
- Qualify each capability independently.

## 13. Testing and qualification strategy

Validation is designed, not executed. API success, counts or visually plausible output are insufficient.

### 13.1 Page-frame and spatial fixtures

Include ordinary single-column and two-column pages; full-width objects interrupting columns; adjacent tables that must remain distinct; nested/overlapping regions; discontiguous charts/figures; text wrapping around graphics; detached legends/captions and marginal notes; repeated headers/footers; dense drawing/image pages; non-zero rotation; MediaBox/CropBox offsets; locally rotated/scaled components; invalid/missing geometry and unsupported transforms.

Assertions:
- original geometry is unchanged;
- transformed geometry maps correctly;
- comparisons name the coordinate frame;
- components remain separately recoverable;
- envelopes do not claim whitespace as content;
- identities/membership are deterministic;
- spatial relations retain measurements/evidence;
- no reading order is inferred by top-coordinate sorting.

### 13.2 Native navigation fixtures

Include nested/untargeted outlines; internal links with page and point/zoom destinations; named destinations; URI, remote GoTo and launch actions; malformed/out-of-range targets; duplicate links with different source rectangles; links overlapping text/figures/page furniture; zero-area hot spots; /Annots entries not normalized by one iterator; decimal, Roman, prefix/suffix, restarted and repeated page labels; absent/partial navigation; restricted/encrypted inputs where supported.

Compare source objects, hot-spot geometry, action kind, raw target, resolved physical page, destination view, label definitions, resolved labels and explicit failure dispositions. Distinct annotations must not be deduplicated because targets match.

### 13.3 Continuity fixtures

Include paragraph continuation and hyphenation; new paragraph at a sentence boundary; lists/nested items; code/preformatted blocks; worked examples/exercises/proofs; tables with repeated headers, explicit continuation, similar-but-distinct tables, mid-row splits and split cells; figures/captions/subfigures/legends across pages; multi-line equations/derivations; page-bottom headings; running headers/footers; footnotes with ambiguous matches; detached callouts/sidebars; full-width objects interrupting columns; scanned/OCR pages with uncertain boundaries.

Compare exact source atoms, fragment order, page/region locations, hierarchy, ownership, transformation inputs/outputs, decisions and unresolved outcomes. Node counts alone are insufficient.

### 13.4 End-to-end and student behavior

Run representative PDFs through capture → region map → continuity/navigation → canonical builder → reconciliation/certification → snapshot reload → Book/student projection.

Verify source-location inspection; qualified logical continuity; outline order/hierarchy; correct internal navigation; explicit external/remote/launch policy; return-to-origin; readable unchanged printed TOC/index; no synthesized textual links; distinct page labels/physical indices; reflow/accessibility stability; accounting for malformed/unavailable facets; and reload preservation.

Use independently adjudicated expected outputs and source visual inspection. Report commands, environment, fixture identities/hashes, PyMuPDF/MuPDF versions, capture profile, expected-result provenance, actual results, skips and limitations. The seven-page SD-18 corpus is regression evidence, not general qualification; its zero-rotation coverage leaves known gaps.

## 14. Migration and backward compatibility

Phase 5 belongs to independent V1 and must not make legacy canonical structures a runtime dependency.

1. Approve V1 typed page-frame, region, spatial, source-binding and navigation contracts before processors.
2. Version the immutable extraction archive/capture profile when new observations are required; never rewrite existing archives in place.
3. For historical archives lacking facets, distinguish unavailable evidence from absent source content. Re-capture only from verified original source where permitted; never fabricate links/labels/geometry.
4. Use legacy outputs only as shadow diagnostics, not ground truth where they conflict with source evidence.
5. Version V1 snapshots and validate deterministic reload. Never silently reinterpret old PageGeometry, SpatialBounds, NativeObjectRecord or page-number semantics.
6. Adapt Book/student projections to typed V1 region/navigation data and source context. Derived search indexes remain rebuildable/non-authoritative.
7. Cut over only after source fidelity, frame, continuity, navigation, certification, persistence and student behavior gates pass.
8. Retire legacy canonical writes/runtime paths under the overall V1 migration plan; retain only bounded historical read support if required.

No dual-write canonical authority is introduced. DDL/API migration details require a separately approved implementation plan after the contract and consumer inventory are closed.

## 15. Alternatives and trade-offs

| Alternative | Decision | Reason |
|---|---|---|
| Sort all blocks top-to-bottom/left-to-right for reading order | Reject | Interleaves columns and confuses spatial order with reading order |
| Use one page-wide bounding box or exclusive partition | Reject | Loses discontiguous, nested, overlapping and whitespace-separated structure |
| Re-run extraction inside page layout | Reject | Duplicates capture, identities and coordinate semantics |
| Merge adjacent pages by matching typography/geometry | Reject | Weak evidence creates false continuity |
| Keep every fragment separate forever | Reject as universal policy | Prevents faithful logical reading when continuity is established |
| Generic graph for all spatial, semantic, navigation and continuation links | Reject | Duplicates hierarchy, reading order, typed links, spatial annotations and provenance |
| Printed TOC/index labels as canonical hyperlinks | Defer | Current contract limits represented links to source-provided targets |
| Convert every PDF action to URL | Reject | Loses action kind and creates unsafe/invalid navigation |
| Store all region/navigation data in generic dictionaries | Reject as target | Cannot validate type-specific invariants |
| Capture once, derive typed maps and family-specific decisions | Adopt | Preserves source fidelity, ownership, uncertainty and bounded implementation |

## 16. Risks and decisions to close before implementation

### Risks
1. Coordinate-frame mismatch across unrotated, rotated, crop, display and pixel coordinates.
2. False region boundaries from extractor blocks or drawing bboxes.
3. False column order from geometric sorting.
4. Loss of legitimate nested/overlapping membership through exclusive partitioning.
5. False continuation from adjacency, typography, numbering or repeated headers.
6. Source atom duplication/loss during joins.
7. Insufficient typed V1 contracts for native objects, regions and multi-page bindings.
8. PyMuPDF/MuPDF API variation.
9. Unsafe normalization/execution of external, remote and launch actions.
10. Missing, repeated, restarted or conflicting page labels.
11. Incomplete ordered fragment/provenance semantics.
12. Corpus bias: seven-page zero-rotation corpus does not qualify navigation or continuity.
13. Excessive scope if all content-family continuity is implemented at once.

### Decisions required
- Coordinate frame names, units, transform direction and schema.
- Stable region identity scope across retries/reprocessing.
- Region role vocabulary and disposition contract.
- Spatial relation vocabulary and measurements required per kind.
- Persistence boundary for region maps (evidence archive, interpretation artifact, canonical projection).
- Source mould representation for outlines, links, annotation xrefs, widgets and labels.
- Pinned PyMuPDF/MuPDF API qualification.
- Ordered fragment/multi-source-location representation.
- Content-family acceptance thresholds and adjudication owner.
- Viewer destination coordinate and return-state contract.
- External URI policy and remote/launch handling.
- Future printed TOC/index resolution policy (outside current scope).
- Snapshot schema versioning, archive retention and historical re-capture policy.

## 17. Acceptance gates and prioritized recommendations

### Must be true before implementation
1. Phase 1 capture profile is qualified for page boxes/transforms and required navigation facets.
2. Typed V1 page-frame, region, spatial relation, fragment binding and navigation contracts are approved.
3. Canonical builder remains sole creator of canonical IDs/hierarchy and consumes accepted decisions only.
4. PD-02 remains reading-order owner.
5. Phase 2–4 identities are stable enough for Phase 5 to reference.
6. PD-20–22 ambiguity, provenance and completeness contracts are reused.
7. Representative corpus and independent expected results are approved per capability.
8. Student target precision, external-action policy and return behavior are explicit.

### Recommended priority
1. Page-frame correctness.
2. Page-region inventory.
3. Spatial relationship map.
4. Native navigation capture/accounting.
5. Cross-page continuity one content family at a time.
6. Canonical projection and student behavior after binding/target invariants pass.

Resist a universal layout/relationship engine. The enduring value is in contracts, ownership boundaries, evidence accounting and bounded family-specific processors—not a large generic graph or heuristic classifier.

## 18. Phase boundary and authorization

Phase 5 completes the proposed PDF Pipeline V1 design coverage for page-local spatial organization and cross-region/document relationships. It supplies layout context to Phases 2–4 and connects accepted content across page boundaries without changing specialist ownership.

**Design only.** This does not authorize production code, model/mapper changes, tests, migrations, persistence/API contracts, viewer behavior changes or runtime configuration. Implementation requires explicit approval of the V1 contract deltas, capture qualification plan, first vertical slice and acceptance corpus.

## 19. Repository and solution sources reviewed

**Solution designs**
- docs/chatgpt/ideas/solutions/sd-18-page-layout-and-spatial-organization.md
- docs/chatgpt/ideas/solutions/sd-19-cross-region-and-cross-page-relationships.md
- docs/chatgpt/ideas/solutions/pd-00-page-level-source-information-and-observation-context.md

**Pipeline V1 and prior phase designs**
- docs/chatgpt/designs/canonical-document-assessment/09-pipeline-v1-independent-architecture.md
- docs/chatgpt/designs/canonical-document-assessment/10-pipeline-v1-phase-2-table-reconstruction.md
- docs/chatgpt/designs/canonical-document-assessment/11-pipeline-v1-phase-3-figure-image-graphic-reconstruction.md
- docs/chatgpt/designs/canonical-document-assessment/12-pipeline-v1-phase-4-mathematical-scientific-notation.md
- docs/chatgpt/designs/canonical-document-contract-v1.md

**Repository model baseline**
- src/learning_platform/models/v1/document.py

**Status note:** Design documentation only. No Pipeline V1 production modules, model code, mapper code, tests, migrations, persistence/API contracts or runtime configuration are created or changed by this deliverable.
