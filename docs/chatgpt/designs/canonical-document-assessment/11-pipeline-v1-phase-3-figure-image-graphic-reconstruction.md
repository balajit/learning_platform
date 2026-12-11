# 11 — Pipeline V1 Phase 3: Evidence-First Figure, Image, Drawing and Graph Reconstruction

**Status:** Architecture/design proposal — not implementation authorization  
**Branch:** `feat/dev_canonical_model_impl`  
**Inputs:** SD-13 through SD-17; Pipeline V1 architecture (Part 09); Phase 2 table design (Part 10)  
**Scope:** Raster image and figure-region discovery, image source representation, multimodal figure composition, captions/labels/references, vector drawing reconstruction, and chart/graph preservation.


> **Cross-cutting identity rule:** Every canonical element entering baseline A receives an origin ID. Any meaningful family-specific transformation creates a new Base64URL composite ID carrying the complete lineage through all prior splits, joins, merges and other transformations. Split outputs require distinct stable child discriminators; merge outputs retain every parent lineage. Preserve the typed transformation records and source accounting rules. See Canonical Document Contract v1 §4.2.1 and Part 14 §6.5; family-specific designs must not define competing identity schemes.

---

## 1. Executive decision

Phase 3 adds an evidence-first image and graphical-content capability to the independent PDF Pipeline V1. It must reconstruct and preserve source-backed pictures, raster images, vector drawings, diagrams, charts and graphs without treating them as interchangeable objects.

**Decision:** build one page-source observation inventory, then derive distinct but linked interpretations for (1) image occurrences and resources, (2) figure/graph region candidates, (3) vector paint and path geometry, (4) figure composition, and (5) text-to-figure relationships. Emit one V1 canonical document whose typed figure/graphic content references those observations and preserves the original source context.

The phase has five solution-design responsibilities:

| Design | Phase 3 responsibility | Does not own |
|---|---|---|
| SD-13 | Identify raster, vector and mixed figure-region candidates; preserve component geometry and region alternatives | Image payload decoding, internal figure semantics, caption ownership |
| SD-14 | Preserve image occurrence/resource identity, encoded bytes, decoded pixels, masks, colorspaces and transforms | Figure classification or caption association |
| SD-15 | Compose figure components, panels, subfigures, connectors and graph-internal structure | Source primitive capture, caption matching, semantic interpretation of what a diagram means |
| SD-16 | Associate titles, captions, panel markers, labels, legends, source credits and prose references | Rewriting text or manufacturing source hyperlinks |
| SD-17 | Preserve vector drawing primitives, paint properties, clip/group context and page-wide paint accounting | Deciding whether a path is a table border, equation mark, figure component or page decoration |

A raster image is not a figure. A figure is not necessarily an image. A graph is not necessarily a table. A vector path is not necessarily a meaningful semantic component. Those distinctions are foundational, not implementation details.

**No OCR-based figure reconstruction is introduced.** The phase consumes source-native text and character evidence from the Phase 1 mapper and existing text specialists. Cross-page figure continuity remains a separate PD-19 concern. Phase 3 does not introduce an AI vision model as an authoritative source extractor; visual review is an adjudication aid and the original page/region render remains a fidelity fallback.

---

## 2. Scope and non-goals

### In scope

- Independent page-level inventories for image occurrences, image resources, drawing records, page paint events, text/character observations, annotations and relevant source geometry.
- Raster image and mixed/vector figure-region candidate discovery and boundary evidence.
- Exact image payload capture, decoded pixel evidence, masks/transparency, colorspace, resource dictionaries and occurrence transforms.
- Vector path geometry and appearance, including clipping, transparency groups, non-path paint events and unsupported operations.
- Figure composition: components, panels, subfigures, shared components, connectors, axes, legends and embedded labels.
- Graph/chart structure as a visual composition, including supported relationships between axes, plotted marks, labels, legends and graph-internal data grids.
- Caption, title, panel marker, internal label, legend, source-credit and prose-reference associations.
- Typed V1 canonical content, native observation references, provenance, uncertainty and modality-specific completeness.
- Student-facing source-fidelity and original-context validation.

### Explicitly out of scope

- OCR-based reconstruction of image text or vector-outlined glyphs.
- Semantic interpretation of scientific meaning, causal direction, correctness of a diagram, or the real-world objects depicted.
- New general-purpose visual-language-model inference as a replacement for source observations.
- Cross-page figure merging, continuation or caption resolution; defer to PD-19.
- General page layout/column reconstruction; consume PD-18 outputs when available.
- Table detection/topology/cell ownership; Phase 2 / SD-10–SD-12 remain authoritative.
- Mathematical expression reconstruction; consume PD-05–PD-09 output and preserve the source geometry.
- Learning-unit, concept, annotation, study-plan or student knowledge-graph generation.
- Replacing the PyMuPDF mapper with a second capture implementation.
- Production implementation, persistence migrations, API changes or runtime rollout as part of this design deliverable.

---

## 3. Governing evidence and ownership model

### 3.1 One source inventory, multiple derived interpretations

Phase 1's immutable source session, mapper, source mould and observation index are the only source-capture authority. Phase 3 processors must not independently call PyMuPDF to create competing identities or subtly different coordinate systems. Any API not captured by the Phase 1 source profile must first be added to that capture contract and qualified.

The source inventory is complete before figure detection is attempted. It records what was observed whether or not a detector later classifies it as a figure.

Maintain distinct evidence classes:

1. **Page context:** source/document identity, page geometry, coordinate frames, page rotation and transformation context.
2. **Image occurrence:** one placement/paint candidate, with occurrence identity, bbox, transform, sequence and available characteristics.
3. **Image resource:** addressable PDF object/resource, dictionary, resource name, filters, colorspace, masks and page/Form resource context.
4. **Encoded payload:** exact bytes returned by a source API, byte length and digest.
5. **Decoded pixels:** pixmap samples, dimensions, colorspace, channels, alpha and decode outcome.
6. **Mask/transparency evidence:** source mask identity, dictionary, dimensions, samples and any separately derived composition.
7. **Vector observation:** original drawing record, ordered path items, paint attributes and extended clip/group context.
8. **Page paint event:** ordered page paint operation, including image, text, path, shading and other exposed event types.
9. **Text observation:** exact source text/character references, geometry, typography and source order from the owning text capture.
10. **Rendered evidence:** page/region render, SVG or visual review artifact with its rendering state and provenance.
11. **Derived interpretation:** candidate region, component grouping, panel hierarchy, caption association or chart composition, each with supporting evidence and disposition.

These are not interchangeable. Resource presence does not prove placement; placement does not prove visible contribution; visible contribution does not prove figure membership; a decoded preview does not replace encoded source bytes; a path bbox does not equal its visible clipped extent; and proximity does not prove a caption relationship.

### 3.2 Ownership and reuse

- **Phase 1 / PD-00:** source identity, page geometry, capture profile, coordinate systems, transformations and immutable evidence archive.
- **PD-01–PD-04:** text/character identity, text geometry, grouping and reading order. Phase 3 references their observations; it does not reconstruct text again.
- **PD-05–PD-09:** mathematical notation and equations that appear inside figures.
- **Phase 2 / PD-10–PD-12:** table region, topology and cell content. Graph-internal grids may relate to table evidence, but must not delete or silently duplicate it.
- **Phase 3 / PD-13–PD-17:** image/figure candidates, image representation, composition, figure relationships and vector observations.
- **PD-18:** page-level spatial organization and layout.
- **PD-19:** cross-page relationships and continuity.
- **PD-20–PD-22:** ambiguity, provenance and completeness/certification.

A source observation has one source identity even if multiple specialist interpretations reference it. A path may support a table border, chart gridline and figure-region hypothesis simultaneously. The owning structural assessment determines its role; the original observation is not cloned or reassigned to manufacture exclusive ownership.

### 3.3 Source, visibility and presentation are separate claims

For each image/vector event preserve separately:
- source object or occurrence exists;
- a paint operation is observed or correlated;
- source geometry and transform;
- clipping/occlusion/page-boundary context;
- visibility in a named rendering/optional-content state;
- whether the student-facing display is a source render, source asset, or derived reconstruction.

A small, fully clipped, off-page or hidden-layer occurrence remains in source evidence. Conversely, its full source bbox must not be represented as though every point was visibly painted.

---

## 4. Phase 3 pipeline

The proposed order is a dependency graph; independent payload and vector capture work can run concurrently after the mapper has established the page context.

```text
Phase 1 source session + mapper + immutable source mould
                         |
             page observation inventory
        (images, resources, drawings, paint,
          text/characters, links, annotations)
             /            |             \
       SD-14 assets     SD-17 vector    text evidence
       and masks        + paint ledger  from PD-01..04
             \            |             /
              SD-13 region candidates
                         |
              SD-15 composition graph
             (components, panels, graph)
                         |
                SD-16 relationships
         (captions, labels, legends, refs)
                         |
          typed V1 figure/graphic projection
                         |
       reconcile -> completeness -> certification
                         |
      student projection + source-render fallback
```

Detailed stages:

1. **Capture and freeze:** Phase 1 mapper records the complete qualified source inventory and runtime profile.
2. **Normalize observations:** assign stable source addresses; preserve provider positions and raw values; do not normalize away source distinctions.
3. **Image representation:** SD-14 extracts source payloads and records decode/mask/preview outcomes independently.
4. **Vector and paint ledger:** SD-17 preserves drawing records and every page paint event, including events that are not represented by ordinary paths.
5. **Region discovery:** SD-13 creates raster, vector and mixed candidates with component membership, boundaries and alternatives.
6. **Composition:** SD-15 organizes accepted/partially supported region components into figures, panels, subfigures and graph compositions.
7. **Text relationships:** SD-16 assesses caption/title/label/legend/prose-reference candidates against established figure and component targets.
8. **Canonical projection:** V1 builder emits a typed figure/graphic representation that references evidence rather than copying opaque provider objects.
9. **Reconciliation and certification:** account for every source observation and each modality's availability, derivation, exclusion or unresolved state.
10. **Student projection:** preserve original position and source appearance; use a faithful source render where structured reconstruction is incomplete.

A failure in image payload decoding must not block vector reconstruction. A caption association failure must not discard a figure. An unresolved vector component must not prevent the rest of the figure from being represented, provided the unresolved evidence remains accessible and the student-facing source fallback is retained.

---

## 5. SD-13 — Image and figure region identification

### 5.1 Separate occurrences, resources and figure regions

Use occurrence-oriented records as the anchor for placements. Keep resource-oriented inventories separate. Preserve xref-zero occurrences and occurrences whose resource/payload cannot be resolved. One resource may have many placements; one figure may contain multiple resources; and a figure may contain no raster resource at all.

Do not deduplicate source observations by xref, digest, bbox, dimensions or visual similarity. These are correlation attributes, not universal identities.

Correlate occurrence observations with:
- image blocks from text-dictionary extraction;
- resource rows and resource-to-mask references;
- resource placement lookup results;
- page paint events such as `fill-image`;
- rendered page/region evidence.

Record correlation outcomes as supported, ambiguous, conflicting or unavailable. Preserve unmatched observations and count mismatches as reconciliation findings; never repair them by dropping occurrences or manufacturing events.

### 5.2 Raster, vector and mixed candidates

Candidate modality is independent of semantic classification:
- **raster:** one or more image occurrences;
- **vector:** coherent painted path observations and/or other vector-like paint evidence;
- **mixed:** raster plus vector and/or text components.

A resource with no visible occurrence is not a figure candidate by itself. A complex path collection is not automatically a figure. Tables, equation marks, page decoration, chart grids and diagrams may all contain vector paths.

### 5.3 Boundary and component geometry

Use PD-00's common page coordinate frame. Preserve every source component bbox, exact path geometry and image transform. A union bbox is only a spatial index/envelope; it is not the exact figure outline and does not make blank gaps or unrelated content inside the envelope part of the figure.

Retain:
- original component geometry and local transforms;
- candidate region extent and its supporting components;
- discontiguous components and detached legends/keys;
- overlap with table, equation, text or page-layout candidates;
- clipped/occluded/off-page extent separately from visible extent;
- alternative groupings and the evidence supporting each.

Proximity alone is insufficient to group components. Use enclosure, alignment, shared panel structure, repeated composition, connector/leader evidence, common orientation and visual confirmation as appropriate.

### 5.4 Candidate dispositions

Use explicit dispositions such as:
- `ACCEPTED_REGION`: source observations support the region and its component membership;
- `REJECTED_CANDIDATE`: evidence shows the candidate is outside figure/image scope or belongs to another established structure;
- `UNRESOLVED_REGION`: boundary, membership or competing ownership remains unclear.

Disposition and modality are separate. A vector-only region can be accepted; a raster occurrence can be retained without being accepted as a figure. Preserve rejection reasons and competing alternatives.

### 5.5 Required adversarial cases

Qualify xref-zero and inline images, repeated placements, unused resources, duplicated/aliased resource-rectangle lookups, paint-count mismatch, tiny images, rotated/skewed placements, clipped and partially occluded images, off-page images, optional-content/layer variants, detached legends, discontiguous figures, and graphics embedded in tables or worked exercises.

---

## 6. SD-14 — Image content and source representation

### 6.1 Occurrence-first identity

The occurrence is the identity anchor for a displayed placement. Preserve its source sequence, bbox, transform, dimensions, colorspace facts, resolution, bits per component, size, digest, mask indication and xref exactly as exposed. Xref zero is valid evidence and must not be replaced with a guessed resource.

Repeated placements remain distinct even when their resource xref and payload digest are identical.

### 6.2 Resource and PDF-object evidence

For addressable resources preserve original resource rows/multiplicity and the relevant dictionary facts:
- object/stream identity and resource name/context;
- dimensions, bits per component and colorspace declaration;
- filters and decode parameters;
- soft-mask/image-mask references;
- indexed colorspace lookup and other relevant references;
- interpolation and other exposed image dictionary properties.

A resource inventory can include unused resources and aliases. A deduplicated payload store is acceptable only if all original resource rows and occurrence-to-resource relationships remain recoverable.

### 6.3 Encoded payloads are immutable evidence

For each successful resource extraction retain the exact returned byte sequence, byte length, cryptographic digest, reported extension and API metadata. Do not re-encode the source payload before archival.

For xref-zero occurrences, capture text-dictionary image-block bytes where available as a separate payload observation. Do not assume they are byte-identical to resource extraction bytes. Correlate using page, occurrence order, geometry, dimensions and digest only when the bytes were actually captured.

**Raw-payload archival is an acceptance gate.** Metadata, a copied digest, an availability flag or a preview does not prove payload persistence. Reload the stored asset and verify byte-for-byte equality and digest.

### 6.4 Decoded pixels and preview conversion

Record pixmap construction, sample access and serialization as separate operations. When decoding succeeds retain width, height, colorspace, channels, alpha state, stride, sample length and sample digest.

Any colorspace conversion, resampling or output-format serialization is a derived display asset with explicit parameters and provenance. A PNG conversion failure does not imply that source extraction or pixmap construction failed. Preserve CMYK/indexed source evidence even when the chosen preview format cannot encode it.

### 6.5 Masks, transparency and transforms

Preserve soft masks, image masks and existing alpha channels as distinct evidence. Record mask identity, dictionary, dimensions, colorspace/channels, decoded samples and source relationship. Attempt composition only when geometric alignment, dimensions, channel/alpha preconditions and source semantics are established.

Do not stretch, crop, tile or resample an incompatible mask to force a composite. Keep original color and mask assets separately when composition is unresolved or fails.

Preserve occurrence transforms and coordinate frames exactly. The same resource placed at different scales or orientations has one payload identity and multiple placement identities. Do not bake placement transforms into a rewritten source payload.

### 6.6 Availability is multi-dimensional

Track at least:
- resource addressability;
- encoded payload availability;
- decoded-pixel availability;
- mask availability;
- mask-composition availability;
- preview-conversion availability;
- page-render/visible-paint evidence.

Each facet has its own operation, input identity, outcome and error. One failure must not erase successful facts in another facet.

---

## 7. SD-17 — Vector graphics and page paint reconstruction

### 7.1 Preserve complete source drawing records

For each drawing record preserve:
- record type and original ordered item list;
- exact line endpoints, Bézier control points/endpoints, rectangle coordinates and quadrilateral vertices/order;
- original bbox and coordinate frame;
- fill/stroke colors and opacity;
- stroke width, line caps, line joins and dash pattern;
- closure and fill-rule facts where exposed;
- sequence number, layer and extended nesting;
- clip/group context and source address.

A single source drawing record may contain multiple ordered items. Do not split it into unrelated semantic objects or simplify curves/paths in the source representation. Any simplified geometry is a separate derived view.

### 7.2 Fill, stroke and paint appearance

Keep fill and stroke independent. Preserve fill-only, stroke-only and combined operations, open/closed paths, transparency, dashed strokes, line cap/join differences, orientation and fill rule. Color/style is not semantic meaning.

### 7.3 Clip and transparency-group context

Preserve clip and group records separately from painted path records. Retain scissor/clip geometry, path items, fill rule, nesting, layer, isolation, knockout, blend mode, opacity and extent where exposed.

Do not count clip/group records as visible vector primitives, but do not discard them: they may materially affect visible appearance. If the API does not establish the scope of a clip/group over later paint, preserve ordered context and mark affected association uncertain.

Keep geometric path bbox and visible painted extent separate.

### 7.4 Page-wide paint ledger

`get_drawings()` is not the complete page paint inventory. Capture the page paint log (including layers where supported) and retain every event type and sequence, including image, text, fill/stroke path, shading and other non-path operations.

Correlate drawing records with paint events using the fields actually exposed by the qualified runtime. Do not assume list index, `seqno`, bbox equality or event order is a universal identifier. Preserve one-to-many, unmatched and ambiguous correlations. Matching counts on the investigation fixtures are regression observations, not a universal API guarantee.

Unsupported paint operations remain explicit ledger entries with page, event type, sequence, bbox, layer, capture outcome and unsupported reason. A pipeline cannot claim complete graphical coverage merely because every `get_drawings()` record was processed.

### 7.5 Structural consumers do not lose ownership boundaries

Vector evidence can support table borders, equation marks, figure outlines, arrows, chart axes, gridlines and page decoration. SD-17 supplies source geometry/appearance; the owning specialist determines structural role. A path may be referenced by multiple candidate structures without cloning its source identity.

Where source rendering is the only faithful representation of shading, patterns, unsupported operators, transparency or complex paint, retain it as a distinct display fallback. Do not claim the fallback is editable vector reconstruction.

---

## 8. SD-15 — Figure composition, panels and graphs

### 8.1 Composition is a non-destructive overlay

Start with SD-13 region candidates and link to source image occurrences, vector records, text/character observations, annotations and other source components. A composition graph organizes those references; it does not replace or mutate the observations.

Avoid both extremes: flattening an entire figure into one opaque image, and treating every path/glyph/pixel as a semantic component.

### 8.2 Component inventory and relationships

A figure composition may contain:
- raster image occurrences/resources;
- vector paths or source-backed path groups;
- text labels and mathematical content;
- annotations, callouts, symbols and connectors;
- panels, subfigures and repeated visual motifs;
- axes, tick marks, plotted marks, legends and graph grids.

Represent relationships such as containment, alignment, connection, overlap, repetition, enclosure, ordering, panel membership and shared-component membership only when supported. A path that looks like an arrow is not automatically a directed semantic relation. Preserve connector geometry and arrowhead evidence separately from any interpretation.

### 8.3 Panels, subfigures and shared components

Support parent figure → panel/subfigure hierarchy without requiring every component to belong to exactly one panel. A component can be shared across panels, overlap another component or be reused by reference. Preserve one source identity and explicit many-to-many relationships; do not clone shared components to force a tree.

Retain unresolved panel boundaries and alternative memberships. One uncertain panel must not invalidate the rest of the composition.

### 8.4 Embedded text and mathematics

Consume exact text/character observations and mathematical structures from PD-01–PD-09. Preserve text source spans, geometry, writing direction, typography and order. Do not OCR the figure or synthesize Unicode from nearby pixels/paths. Outlined text remains vector paint evidence unless a separately qualified text recovery process owns it.

Text inside a figure is not automatically an internal label; SD-16 assesses its role and target.

### 8.5 Graphs and charts

A graph/chart is a figure composition, not a synonym for a table or a generic vector drawing. Preserve source-backed visual components:
- plot area and axes;
- axis labels, tick labels and tick marks;
- data marks (points, bars, lines, bands, areas, error bars);
- legend and symbol/color encodings;
- gridlines and reference lines;
- annotations and callouts;
- any integrated data grid/table and its relationship to the plot.

Do not infer numeric data values, series names, units, scales, statistical meaning or causal relationships from appearance alone. Preserve extracted text and geometry as source observations. Any structured chart-data interpretation is a derived hypothesis and must retain the evidence and uncertainty that supports it.

**Graph/table boundary:** Phase 2 remains the owner of table topology and cell evidence. A table visually integrated into a graph may have a supported graph-internal presentation relationship, but its table observations are not deleted or rewritten. Only a supported relationship may suppress duplicate standalone presentation in a consumer projection. If the classification is partial or conflicting, preserve the table and both alternatives.

### 8.6 Visible grouping versus pedagogical/semantic meaning

Distinguish:
- source-visible grouping (enclosure, alignment, connector, panel);
- instructional association (figure explains a paragraph, worked step or exercise);
- semantic interpretation (what a scientific process or symbol means).

The first may be established by source geometry; the second may be represented when source reading/layout evidence supports it; the third is not invented by this reconstruction phase.

### 8.7 Composition adjudication

Record supported, partially supported, competing or unresolved composition relationships with evidence references and reasons. Visual adjudication compares the candidate composition with the original page/region rendering; it does not authorize redrawing, simplifying, moving or reinterpreting the source.

---

## 9. SD-16 — Captions, labels and figure relationships

### 9.1 Candidate text comes from the text owner

Use PD-01–PD-04 text/character observations. Preserve exact text, character/span references, bbox, direction, typography, block/line hierarchy, page and source order. Candidate cues such as “Figure”, “Fig.”, identifiers, panel letters and caption-like phrasing are discovery signals, not proof.

Do not normalize, paraphrase, renumber or correct source capitalization, punctuation, spelling, abbreviations, mathematical notation or line breaks.

### 9.2 Typed textual roles

The relationship assessment should distinguish:
- figure title;
- figure number/identifier;
- caption body;
- panel marker;
- panel caption;
- internal label;
- axis/tick label;
- legend/key entry;
- source credit/attribution;
- prose reference;
- contextual text;
- unresolved text role.

One source text observation can contain multiple roles (for example, figure number plus title). Preserve the text once and represent role spans/assessments as relationships, not duplicate source text nodes.

### 9.3 Association evidence

Evaluate each proposed text-to-target relationship using:
1. explicit identifier match;
2. explicit prose reference;
3. spatial position, orientation, alignment and distance;
4. typography and local document conventions;
5. PD-02/PD-03 reading-sequence evidence;
6. component anchor, leader line, connector, axis or enclosure;
7. visual confirmation where structured evidence is insufficient.

No single proximity score establishes caption ownership. A caption can be above, below, beside or separated from its figure. Nearby text may relate to another column, table, heading or figure.

### 9.4 Relationship cardinality and dispositions

Support one caption for a multi-panel figure, panel-specific captions, multiple labels per component, one legend entry applying to multiple components, one prose reference naming multiple figures, and multiple references to one figure. Do not force one-to-one cardinality by duplicating source text.

Use explicit dispositions:
- `SUPPORTED_ASSOCIATION`;
- `COMPETING_ASSOCIATIONS`;
- `UNRESOLVED_ASSOCIATION`;
- `REJECTED_ASSOCIATION`.

A text role can be supported while its target remains unresolved. Preserve the candidate and its alternatives in either case.

### 9.5 Source links versus derived navigation

Preserve PDF link/annotation identity, rectangle, subtype, action kind, URI/destination, named destination and page target where exposed. A prose reference such as “see Figure 3” is not proof of a clickable PDF link. Any future platform navigation affordance derived from a relationship must be distinguishable from a source hyperlink and carry its own provenance.

Cross-page caption/reference candidates remain unresolved or deferred to PD-19; do not manufacture a local relationship. Preserve the original text location and reading sequence even when the UI exposes a relationship/navigation aid.

---

## 10. V1 model and canonical builder integration

### 10.1 Verified current model baseline

At the inspected branch:
- `models/v1/document.py` defines `CanonicalDocumentV1`, `DocumentNodeV1`, `SourceAddress`, `PageRecord`, `NativeObjectRecord`, reading-order records and graph validation.
- V1 `DocumentNodeV1.content` imports the legacy `ContentBlock` discriminated union from `models/document.py`.
- The legacy `Figure` payload has `image_uri`, `alt_text`, caption fields, dimensions, format/mimetype, storage key, byte size and optional in-memory `image_base64`.
- The existing Figure does not define a typed inventory of multiple image occurrences/resources, vector path components, paint events, masks, figure composition/panels, graph axes/series, or typed text-to-figure relationships.
- V1 `NativeObjectRecord` has a generic `kind` and `payload: dict[str, Any]`. That is useful as an initial inventory envelope but is not a sufficient long-term typed contract for the source facets and relationships defined in SD-13–SD-17.

Therefore, reusing the existing single-image Figure unchanged would lose the distinctions required by these solution designs. Putting all details into `metadata` or `NativeObjectRecord.payload` would defer schema validation and create a second informal model.

### 10.2 Recommended target contract

Extend the V1 content/evidence contract deliberately. Do not introduce a parallel canonical document envelope.

The target should include the following typed concepts (exact names and field-level schemas are a Phase 3.0 model decision, not assumed existing classes):

**A. Figure/graphic content node**
- figure/graphic identity and modality (raster, vector, mixed);
- region geometry plus component geometries and transforms;
- references to component and source-observation identities;
- ordered composition/panel hierarchy and explicit many-to-many component relationships;
- caption/title/identifier associations and internal label/legend associations;
- graph/chart classification only when supported;
- region/composition disposition, alternatives and evidence;
- faithful display fallback reference and rendering state.

**B. Image occurrence and resource records**
- separate occurrence and resource identities;
- occurrence bbox, transform, sequence and page;
- resource dictionary/resource-context facts;
- occurrence-to-resource correlation and its disposition;
- exact source-payload asset reference, digest, length and encoding metadata;
- decoded-pixel facts and sample digest;
- mask relationships and separate availability outcomes;
- preview/derived asset references and conversion provenance.

**C. Vector and paint records**
- exact source drawing record and ordered path items;
- typed line, Bézier, rectangle and quadrilateral geometry;
- fill/stroke/opacity/dash/cap/join/fill-rule properties;
- clip/group context;
- page paint event ledger, including unsupported non-path events;
- drawing-to-paint correlation records and unmatched event dispositions.

**D. Composition and relationship records**
- component membership, parent/panel relationships and shared membership;
- connector/overlap/alignment/containment/repetition relations with evidence;
- typed text-role and text-to-figure/component associations;
- chart axes/marks/legend/grid/table relationships without inventing data semantics;
- explicit alternative targets and relationship dispositions.

**E. Completeness and reconciliation**
- per-observation source disposition;
- per-modality capture/extraction/decode/render status;
- candidate and relationship outcomes;
- unmatched paint events and unresolved correlations;
- source-render fallback availability;
- qualification profile and certification result.

Prefer source assets in the content-addressed immutable evidence archive, referenced by typed asset IDs/digests. Do not embed large base64 payloads in canonical node JSON or duplicate the same resource bytes for every placement. A canonical figure references a source payload once while retaining every placement relationship. The original page render may be retained as a derived visual asset, separately identified and reproducible from its rendering parameters.

### 10.3 Identity and graph constraints

- Source addresses are stable within the extraction; they are not cross-run semantic identities.
- Image resource identity and image occurrence identity are distinct.
- Vector drawing-record identity and paint-event identity are distinct.
- Figure/panel/component IDs are derived interpretation identities with explicit lineage to source observations.
- A component may have multiple composition relationships and may be shared by panels.
- Caption/label source text is not duplicated to satisfy relationship cardinality.
- Relationship targets must resolve within the same canonical snapshot or be explicitly marked external/deferred.
- Deterministic same-run retries must reproduce stable IDs from extraction identity, source addresses and emission role.
- Canonical graph validation must reject dangling references and invalid hierarchy cycles without rejecting valid many-to-many relationships.

### 10.4 Canonical emission rules

1. Emit a standalone Figure/Graphic content node only when region evidence supports a coherent region. Preserve unresolved candidates in the evidence inventory and diagnostics without pretending they are accepted figures.
2. Preserve the original figure's page and source position. Do not move a caption or label into the content hierarchy in a way that destroys its original text position.
3. Emit references to source observations and assets; do not copy provider objects or untyped raw API dictionaries into canonical content.
4. Keep the source render separate from reconstructed editable vector/image components.
5. Preserve all source components even when one is unresolved, clipped, hidden or unsupported by a structured renderer.
6. Do not create inferred chart values or semantic descriptions as source facts.
7. Reconciliation must account for each image occurrence, resource, drawing record and paint event under its owning contract.
8. A canonical snapshot is not certified for complete graphical fidelity if raw payload round-trip, paint ledger coverage or required student-view comparison gates fail.

### 10.5 Relationship to Phase 2 tables

Phase 2 table observations and cell ownership remain authoritative. Phase 3 may reference table/cell identities from a graph composition. It must not copy table cell values into a second graph-owned data table as an independent source of truth. A graph's display may include an integrated table projection, but that is a consumer view over the same canonical table evidence.

---

## 11. Proposed Pipeline V1 package boundaries

Proposed package layout, subject to Phase 1 package naming and ownership decisions:

```text
pipeline/v1/pdf/
  source/                 # Phase 1 mapper, source session and observation index
  images/
    contracts.py          # typed occurrence/resource/payload/decode/mask records
    capture.py            # consumes captured source; no independent PyMuPDF capture
    payloads.py           # immutable asset archive integration and byte verification
    decode.py             # pixmap/decode/preview outcomes
    correlation.py        # occurrence/resource/block/paint correlation
    completeness.py       # image facet accounting
  graphics/
    contracts.py          # drawing, path item, paint event and clip/group types
    inventory.py          # normalized views over captured drawing/paint evidence
    correlation.py        # drawing-to-paint reconciliation
    completeness.py
  figures/
    contracts.py          # region/component/composition/panel/relationship records
    regions.py            # SD-13 candidate boundaries and dispositions
    composition.py        # SD-15 composition graph and chart composition
    relationships.py      # SD-16 captions, labels, references and link targets
    review.py             # targeted visual review evidence and dispositions
    completeness.py
  canonical/
    builder.py            # typed V1 projection
    reconcile.py          # source-to-canonical dispositions
    certify.py            # declared qualification gates
```

Boundaries:
- `images.capture` and `graphics.inventory` consume the Phase 1 observation index. They do not create a second source session or silently re-call PyMuPDF.
- `figures.regions` consumes image/vector/text evidence and emits hypotheses with explicit evidence.
- `figures.composition` references source observations and derived component groups; it does not own payload decoding or vector primitive capture.
- `figures.relationships` consumes source text and reading-order evidence; it does not extract or rewrite text.
- `canonical.builder` is the only producer of V1 canonical figure/graphic content.
- `reconcile` and `certify` own coverage accounting and certification, not individual detectors.
- Visual review is an evidence/adjudication input, never a replacement source inventory.

---

## 12. Implementation sequence and vertical slices

Phase 3 must not begin until Phase 1's source profile/mapper/archive contracts and the Phase 3 typed V1 model delta are approved. The following is a proposed sequence after authorization.

### Phase 3.0 — Model and source-evidence contract

- Define typed image occurrence/resource/payload/decode/mask contracts.
- Define typed drawing/path/paint/clip/group contracts.
- Define figure/component/panel/composition and text-relationship contracts.
- Decide asset archive reference shape, retention, byte verification and source-render storage.
- Extend V1 content union and validation without creating another canonical envelope.
- Add deterministic identity, serialization/reload and graph-integrity tests.

**Exit:** model can represent raster-only, vector-only, mixed figures, panels, shared components, unresolved associations and graph/table relationships without opaque metadata or embedded duplicate payloads.

### Phase 3.1 — Image occurrence and payload vertical slice (SD-14)

- Consume a small qualified source inventory.
- Preserve repeated placements and xref-zero occurrences.
- Capture addressable resource payloads and text-block payloads independently.
- Persist exact bytes and verify byte-for-byte reload/digest.
- Record decode, mask and preview failures independently.

**Exit:** no source occurrence disappears; payload archival proof exists; preview failure does not erase source evidence.

### Phase 3.2 — Vector and page paint ledger (SD-17)

- Preserve full drawing records and ordered path geometry.
- Preserve fill/stroke and clip/group context.
- Capture and account for every page paint event, including non-path events.
- Reconcile drawing records with paint events without positional assumptions.
- Retain unsupported events and original render fallback.

**Exit:** every returned drawing record and paint event has an explicit disposition; no unsupported operation is silently dropped.

### Phase 3.3 — Region candidate discovery (SD-13)

- Build raster/vector/mixed region candidates from the inventories.
- Preserve boundary support, discontiguous components and overlap alternatives.
- Distinguish unused resources from visible occurrences.
- Add targeted visual review for ambiguous regions.

**Exit:** candidate component membership and geometry are traceable; rejected/unresolved candidates remain in evidence.

### Phase 3.4 — Composition and graph structure (SD-15)

- Compose panels, subfigures, shared components, connectors and labels as references.
- Add graph-specific composition for axes, plotted marks, legends and integrated data grids.
- Keep graph/table ownership alternatives non-destructive.
- Validate composition against source renders.

**Exit:** source component coverage and panel membership are accounted for; no inferred numeric data or semantic meaning is promoted to source fact.

### Phase 3.5 — Captions, labels and references (SD-16)

- Discover role candidates from source text observations.
- Match identifiers, spatial/typographic evidence and reading sequence.
- Support shared captions, panel captions, many-to-many labels and prose references.
- Preserve source hyperlinks separately from derived navigation.

**Exit:** every accepted relationship has evidence; ambiguous roles/targets retain alternatives; original text position and wording remain unchanged.

### Phase 3.6 — Canonical integration and corpus qualification

- Emit typed V1 figure/graphic nodes and references.
- Reconcile image, drawing, paint, text and region observations.
- Validate persistence reload and Book/student projection.
- Run source-to-student-view visual comparisons on the qualification corpus.
- Certify only declared supported capabilities; retain explicit unsupported/unresolved facets.

**Exit:** V1 is the sole canonical output; graphical source coverage is accounted for; fidelity and archive gates pass for the declared profile.

---

## 13. Testing and acceptance strategy

### 13.1 Model and identity tests

- Typed model round-trip for raster-only, vector-only, mixed, multi-panel and graph compositions.
- Stable same-run IDs for source observations, assets, figure regions and relationships.
- Repeated image resource with multiple distinct placements.
- Shared component referenced by multiple panels without duplication.
- Caption/label source text retained once with multiple role/target relationships.
- Dangling source/asset/node references rejected; valid many-to-many edges accepted.
- Serialization and reload preserve transforms, exact source payload references, path-item order, paint sequence and dispositions.

### 13.2 Image tests

- xref-zero occurrence with and without block payload.
- Positive xref resource extraction and byte-for-byte persistence/reload.
- Same resource placed repeatedly with different transforms.
- Duplicate/aliased resource rows and unused resource inventory.
- CMYK and indexed colorspaces.
- Soft mask with mismatched dimensions; image mask; pre-existing alpha plus mask.
- Pixmap construction succeeds while PNG serialization fails.
- Decode fails while source payload extraction succeeds.
- Payload exists while preview conversion is unsupported.
- Original page render compared against selected student display for color, transparency, orientation and crop.

### 13.3 Vector and paint tests

- Ordered line, cubic Bézier, rectangle and quadrilateral items.
- Fill-only, stroke-only, combined fill/stroke, dash, cap/join, alpha and fill-rule variants.
- Nested clip/group, isolation, knockout, blend mode, layer and partial/total clipping.
- Shading and non-path paint events.
- Drawing-to-paint correlation ambiguity, unmatched events and one-to-many candidates.
- Geometry bbox versus clipped visible extent.
- Unsupported operation retained and represented by original render fallback.

### 13.4 Region, composition and relationship tests

- Vector-only diagram/chart with no raster image.
- Mixed figure with multiple resources and repeated image placements.
- Discontiguous figure with detached legend/key.
- Overlapping components and shared panel component.
- Multi-panel figure with shared and panel-specific captions.
- Connector/arrow whose direction is not inferable.
- Graph with axes, ticks, marks, legend, grid and integrated data table.
- Graph with adjacent independent table; partial/conflicting graph-table classification.
- Figure embedded in table cell, worked example, exercise or mathematical derivation.
- Caption above/below/beside; multi-line caption; title plus figure number in one block.
- Text near multiple figures; explicit and unnumbered prose references.
- Source hyperlink, internal GoTo, named destination and unrelated nearby annotation.
- Caption with no detected figure and figure with no caption.
- Cross-page reference deferred to PD-19.

### 13.5 Acceptance gates

| Gate | Required evidence |
|---|---|
| Source inventory completeness | Every returned occurrence/resource/drawing/paint/text observation is retained or explicitly dispositioned. |
| Payload fidelity | Exact encoded bytes reload byte-for-byte with matching digest. |
| Geometry fidelity | Original bboxes, path coordinates, transforms and coordinate frames round-trip unchanged. |
| Paint accounting | Every paint event is correlated or retained as unmatched/unsupported; no silent omission. |
| Composition coverage | Every component in an accepted composition references source evidence; unresolved membership remains explicit. |
| Relationship integrity | Accepted captions/labels/references have evidence-backed targets; alternatives remain represented. |
| Graph/table integrity | Table evidence remains authoritative and recoverable; no invented chart values. |
| Student-view fidelity | Original instructional position and visible content are preserved; fallback is used when reconstruction is incomplete. |
| Certification honesty | Certification names the tested profile and does not imply support for unqualified capabilities. |

Counts alone are not sufficient acceptance criteria. The independent oracle is the source PDF/page render plus source observation inventory and targeted human visual review.

---

## 14. Difficult cases and required behavior

| Case | Required behavior |
|---|---|
| Image resource with no visible placement | Retain resource; do not invent a figure occurrence. |
| xref-zero/inline image | Retain occurrence and any independent block payload; resource correlation may remain unavailable. |
| One resource, many placements | One payload identity; one occurrence identity per placement and transform. |
| Several resources form one picture | Preserve each resource/occurrence and derive a shared region only with evidence. |
| Figure is vector-only | Discover and represent without requiring a raster image. |
| Figure is mixed raster/vector/text | Preserve all modalities and source links. |
| Complex clip/group or shading | Preserve context and paint event; use source-render fallback if not faithfully reconstructable. |
| Path contributes to table and graph candidate | Keep one source path; retain both structural hypotheses and ownership evidence. |
| Graph contains a data grid | Preserve Phase 2 table/cell evidence and a supported graph-internal relationship. |
| Caption is near multiple figures | Preserve alternatives; do not assign to nearest target by default. |
| Label is detached or leader line unclear | Keep label candidate and unresolved target(s). |
| Figure spans pages | Keep page-local observations and defer cross-page continuity to PD-19. |
| Payload extraction fails | Retain occurrence/resource metadata and exact failure; render fallback may remain available. |
| Preview conversion fails | Retain encoded payload/decoded state; do not report source extraction failure. |
| Source text is outlined or rasterized | Preserve vector/image evidence; do not fabricate Unicode text. |
| Component membership uncertain | Keep source component and alternatives; do not hide it or force a tidy composition. |

---

## 15. Risks, alternatives and decisions to close

### Risks

1. **V1 contract gap:** current Figure is too narrow and V1 still imports legacy ContentBlock. Extending it without a deliberate schema boundary can entrench legacy assumptions.
2. **Evidence volume:** exact image payloads, decoded samples, page renders and large drawing inventories can materially increase archive/storage size.
3. **Capture/runtime drift:** PyMuPDF API shape and event correlation are version-sensitive; the seven-page investigation is not a universal API contract.
4. **False grouping:** proximity/path-count heuristics can merge unrelated page elements or split one composite figure.
5. **Paint accounting gaps:** `get_drawings()` alone misses non-path paint operations such as shading.
6. **Image fidelity:** colorspace and mask conversion can alter the instructional source appearance.
7. **Graph/table duplication:** separate graph data and table structures can drift or double-present the same source values.
8. **Text relationship errors:** proximity-only caption matching can attach labels/captions to the wrong figure.
9. **Overclaiming semantics:** vector geometry and visual arrangement do not prove scientific meaning or numeric data.
10. **Cross-page boundary:** a local phase can incorrectly force associations that require PD-19 continuity.

### Alternatives considered

| Alternative | Decision | Reason |
|---|---|---|
| Treat each image resource as a figure | Reject | Resource is not placement or semantic region; misses vector-only figures. |
| Store one rendered screenshot per figure only | Reject as canonical model | Loses component identity, payload provenance, editability and source distinctions; retain as fallback. |
| Flatten all components into one image | Reject | Destroys panel/component relationships and source modality. |
| Treat each vector path as a canonical figure child | Reject | Raw path count is not semantic component count; composition needs evidence-backed grouping. |
| Use one generic metadata dictionary for all graphics | Reject | Defers schema, validation and identity; difficult to reconcile/certify. |
| Re-extract PyMuPDF data in each specialist | Reject | Creates divergent capture facts and identities; mapper/source mould owns capture. |
| Infer chart values from visual pixels | Defer/reject for source reconstruction | Values/series semantics require a separately qualified interpretation with explicit uncertainty. |
| Extend V1 typed contracts and keep original render fallback | Adopt | Preserves one canonical authority and source fidelity while enabling structured composition. |

### Decisions required before implementation

- Exact typed V1 figure/image/vector/paint/relationship model and schema evolution policy.
- Whether figure components are canonical nodes, typed component records, or a hybrid; shared components must not be duplicated merely to satisfy tree containment.
- Asset archive API, maximum payload/render sizes, retention and content-addressing policy.
- Which decoded sample facts are persisted versus reproducibly derived.
- Qualified PyMuPDF version, flags and page paint capture profile.
- Paint-event correlation algorithm and treatment of unsupported event types.
- Visual review record schema, reviewer authority and reproducibility.
- Chart-data extraction scope: this phase preserves graph composition; structured numeric data extraction requires its own acceptance decision.
- Student-facing fallback policy when only a page render is faithful.
- Corpus selection and numeric/visual acceptance thresholds.
- Integration contract with Phase 2 table IDs and PD-18/PD-19 relationships.

---

## 16. Dependencies and phase boundary

**Required:** approved Phase 1 source session/mapper/source mould/archive; V1 canonical model and builder; Phase 2 table contracts and stable references; SD-13–SD-17; PD-00–PD-04; PD-05–PD-09 for in-figure mathematics; PD-20–PD-22 for ambiguity, provenance and completeness.

**Consumed but not owned:** PD-18 page layout; PD-19 cross-page continuity.

Phase 3 implementation must not start until:
1. Phase 1 model/mapper/source-capture contracts are approved and qualified;
2. the V1 figure/image/vector/paint model delta is approved;
3. the Phase 2 table identity and mixed-content interfaces are stable enough for references;
4. asset archival and byte-for-byte reload behavior are defined;
5. the visual qualification corpus and student-view oracle are approved.

This document is a design deliverable only. It does not authorize production code, model changes, tests, migrations, persistence changes, API changes or runtime configuration.

---

## 17. Repository and solution sources reviewed

**Solution designs**
- `docs/chatgpt/ideas/solutions/sd-13-image-and-figure-region-identification.md`
- `docs/chatgpt/ideas/solutions/sd-14-image-content-and-source-representation.md`
- `docs/chatgpt/ideas/solutions/sd-15-figure-composition-and-internal-structure.md`
- `docs/chatgpt/ideas/solutions/sd-16-captions-labels-and-figure-relationships.md`
- `docs/chatgpt/ideas/solutions/sd-17-vector-graphics-and-drawing-reconstruction.md`

**Pipeline V1 and prior phase designs**
- `docs/chatgpt/designs/canonical-document-assessment/09-pipeline-v1-independent-architecture.md`
- `docs/chatgpt/designs/canonical-document-assessment/10-pipeline-v1-phase-2-table-reconstruction.md`
- `docs/chatgpt/designs/canonical-document-contract-v1.md`

**Repository model/source baseline**
- `src/learning_platform/models/v1/document.py`
- `src/learning_platform/models/document.py`
- `src/learning_platform/pipeline/document/mapper/pdfmapperpmp_to_cd_mapper.py`
- `src/learning_platform/pipeline/document/extraction/models.py`

**Status note:** This deliverable changes design documentation only. It does not create Pipeline V1 production modules, model code, mapper code, tests, migrations, persistence/API contracts or runtime configuration.
