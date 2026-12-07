# SD-13 — Image and Figure Region Identification

> **Solution Design — 2026-12-06**
>
> Identify source-backed raster-image and figure-region candidates, preserve their page-space geometry, and distinguish embedded image occurrences from vector and mixed graphical regions. A PyMuPDF image resource is not a figure, and a figure is not necessarily one image.

## Design status

| Field | Value |
|---|---|
| Parent Problem Definition | PD-13 — Image and Figure Region Identification |
| Group | Image and Figure Reconstruction (PD-13–PD-17) |
| Status | Solution design complete for raster occurrence inventory, vector/mixed region candidates, geometry, evidence fusion, and explicit uncertainty; source-specific visual adjudication and implementation qualification remain |
| Evidence baseline | PyMuPDF 2.2 artifacts; MuPDF 1.28.6; seven independent test pages |
| Implementation | No production changes authorized by this solution design |

## 1. Problem context and evidence boundary

A PDF figure may be a single raster image, a set of independently placed images, vector paths, text and labels, or a mixture of all of them. A page may also contain images that are not figures, vector graphics that are not figures, and extensive vector content that forms a chart or diagram without any embedded raster image.

The problem is to identify candidate image and figure regions and establish their source-backed page locations, extents, dimensions, component membership, and relationships to surrounding page content. The result must not collapse distinct source observations into one opaque rectangle or assert that a visual grouping is semantically a figure without sufficient evidence.

**A raster image occurrence and a figure region are different things.** An occurrence is a source-level placement of an image. A figure region is a derived spatial grouping that may contain one or more raster occurrences, vector observations, text observations, or other graphical components. One resource may have multiple placements; one figure may contain many resources; and some figures have no raster resources at all.

### 1.1 Evidence roles

Keep these claims separate:

1. **Original page observations:** page geometry, text and character observations, image occurrences, image resources, vector drawing observations, and other captured source facts with their original provenance.
2. **Native image-occurrence observations:** the occurrence-level records returned by PyMuPDF, including their bounding boxes, transforms, dimensions, image characteristics, digest, and resource reference where resolvable.
3. **Resource and payload observations:** image resource dictionaries, extracted payloads, masks, decoded pixmaps, and their independent success or failure outcomes.
4. **Rendered-page observations:** paint-order and bounding-box events, SVG/page-render outputs, and targeted visual inspection. These are independent corroborating views, not replacements for source observations.
5. **Figure-region candidates:** derived groupings of source observations with explicit component membership, page-space geometry, and the evidence supporting their association.
6. **Region disposition:** an accepted, rejected, or unresolved assessment that preserves alternatives and conflicts.

A resource inventory is not proof of visible placement. A placement bbox is not proof of figure identity. A drawing path is not proof of semantic purpose. A rendered image is not a source-native object inventory.

### 1.2 Ownership boundaries

- **PD-00:** source/page identity, page geometry, coordinate spaces, transformations, and capture context.
- **PD-01 and PD-23:** character identity and font evidence.
- **PD-02–PD-04:** text order, grouping, continuity, and text geometry.
- **PD-10–PD-12:** table regions, topology, and cell-content ownership. A table must not be reclassified as a figure merely because it contains many paths or images.
- **PD-13 / SD-13:** image and figure region candidates, component inventory, region geometry, and distinction between raster, vector, and mixed graphical regions.
- **PD-14 / SD-14:** image resource identity, payload representation, metadata, masks, transforms, and visual-content availability.
- **PD-15 / SD-15:** internal figure composition and relationships among components inside an established figure.
- **PD-16 / SD-16:** associations between figures, captions, labels, and prose references.
- **PD-17 / SD-17:** vector drawing primitives and their reconstruction.
- **PD-18:** broader page-level spatial organization and layout relationships.
- **PD-20–PD-22:** ambiguity, provenance, and completeness accounting.

SD-13 identifies candidate regions and preserves the evidence that defines their extent. It does not infer what a diagram depicts, reconstruct the internal semantics of a figure, assign caption ownership, or reconstruct the meaning of individual vector primitives.

## 2. PyMuPDF 2.2 capabilities and observed behavior

The investigation artifacts were captured with PyMuPDF **2.2** and MuPDF **1.28.6**. The following APIs were available in the captured runtime:

| API | Observation role | Important limitation |
|---|---|---|
| `Page.get_image_info(hashes=True, xrefs=True)` | Primary occurrence-oriented inventory. Each displayed occurrence can expose bbox, placement transform, pixel dimensions, colorspace, resolution, bits per component, digest, mask indication, paint sequence number, and xref when resolvable. | An occurrence may have `xref=0`; occurrence identity must not depend on a positive xref. |
| `Page.get_images(full=True)` | Resource-oriented inventory, including dimensions, colorspace, resource name, filter, and soft-mask reference. | It is not a visible-occurrence list. It may include unused resources, aliases, and mask resources. |
| `Page.get_image_rects(xref, transform=True)` | Additional resource-to-placement lookup, including placement transforms. | Its output must be reconciled with occurrence records. The observed artifacts show repeated placement lists across several resource xrefs; summing those lists would multiply-count placements. |
| `Page.get_text("dict", sort=False)` | Image blocks with placement bbox and image payload bytes, providing an independent occurrence/payload view. | Image blocks are not semantic figure boundaries and do not establish the relationship to surrounding prose. |
| `Page.get_bboxlog(layers=True)` | Paint-order events with operation type, bbox, and layer; `fill-image` events provide an independent view of painted image occurrences. | Events do not by themselves establish image resource identity or semantic grouping. |
| `Page.get_drawings(extended=True)` | Vector path observations, including geometry, path items, paint attributes, sequence number, and extended clipping/group information. | Extended results include `clip` and `group` records in addition to painted `fill` and `stroke` paths. These record types must not be counted as equivalent visible figure primitives. |
| `Page.get_svg_image(text_as_path=False)` | A page-level vector-oriented visual projection useful for visual inspection. | It is a derived rendering/export, not a source observation or a figure detector. |
| `Page.get_pixmap()` | Targeted rendered-page evidence for visual adjudication. | A page render is not a replacement for native image, drawing, text, and geometry evidence. |

The capture preserves native page coordinates and records the page rotation and transformation matrices separately. The seven investigated pages have page rotation zero. Some image occurrence transforms are nevertheless rotated or skewed within page space; these local placement transforms must not be discarded.

### 2.1 Evidence from the seven-page investigation

The focused and full records establish the following source-specific behavior:

| Fixture | Image occurrence evidence | Vector / paint evidence | Design consequence |
|---|---|---|---|
| `a2_p09.pdf` | 31 occurrence records; 16 distinct occurrence xrefs; 28 resource rows; 31 text-dictionary image blocks. | 1,021 extended drawing records; bbox log has 31 `fill-image` events. | A page can combine many repeated/tiny image occurrences with substantial vector content. Resource count, occurrence count, and drawing count are separate measures. |
| `a2_p19.pdf` | No image occurrences, resources, or image blocks. | 2,061 extended drawing records; 589 `fill-path` and 71 `stroke-path` paint events in the bbox log. | A complex page with no raster images still has extensive vector content. Raster-only detection is insufficient. |
| `bigler_p314.pdf` | 17 occurrence records across three distinct occurrence xrefs; seven resource rows; 17 image blocks. | 176 extended drawing records; 17 `fill-image` events. | Multiple image placements and vector annotations may contribute to one visually coherent explanatory figure. |
| `chem_p12.pdf` | 11 occurrence records, including an occurrence with `xref=0`; 13 resource rows; 11 image blocks. | 1,315 extended drawing records; bbox log has nine `fill-image` events. | An unresolved xref is not an absent occurrence. The difference between occurrence and paint-log counts must remain an explicit reconciliation issue. |
| `e_equations.pdf` | 17 occurrence records across three distinct occurrence xrefs; 15 resource rows; 17 image blocks. | 209 extended drawing records; 17 `fill-image` events. | Repeated resource references and multiple image occurrences must be preserved independently. |
| `t_periodic.pdf` | No image occurrences, resources, or image blocks. | 549 extended drawing records; 71 fill-path and 59 stroke-path paint events. | A spatial reference chart can be represented by vector graphics and text, with no raster image resource. |
| `t_quantities.pdf` | 16 occurrence records with one distinct occurrence xref; 16 image blocks; nine distinct resource xrefs in the resource inventory. | 1,225 extended drawing records; 16 `fill-image` events. | One image resource can be placed repeatedly, and resource-to-occurrence cardinality is not one-to-one. |

The counts above are observations from the supplied artifacts, not expected counts for arbitrary PDFs.

### 2.2 API findings that constrain the design

1. **Occurrence and resource inventories are not interchangeable.** `get_image_info()` is the occurrence-oriented view; `get_images(full=True)` is the resource-oriented view. A positive xref is useful for correlation but is not a required occurrence identity.
2. **Inline or unresolved images remain visible source observations.** The chemistry fixture contains an occurrence with xref zero. It still has a bbox, transform, dimensions, digest, and an image block.
3. **Repeated placements are first-class.** The quantities fixture has sixteen image occurrences associated with one occurrence xref. Preserve each placement separately even when payload identity is shared.
4. **Resource placement lookup can overstate counts if naively aggregated.** Several resource xrefs in the captured records return the same multi-rectangle placement list. Treat `get_image_rects()` as a corroborating lookup and reconcile its results against occurrence records rather than adding all returned rectangles as independent placements.
5. **Image paint events provide an independent cross-check, not a complete identity map.** Most fixtures have matching image-occurrence and `fill-image` counts; the chemistry fixture does not. Preserve that mismatch rather than silently dropping two occurrences or inventing paint events.
6. **Extended drawing output includes structural records.** Large `clip` counts explain why raw drawing-record totals substantially exceed painted path counts. Clipping/group records may constrain interpretation, but they are not equivalent to visible paths.
7. **A page may contain thousands of drawing observations.** The periodic table and the two-page electricity reference fixture show that raw path counts are not figure counts. Candidate grouping must be spatially and contextually supported.
8. **Native image extraction and raster preview are separate outcomes.** In the chemistry fixture, `extract_image()` succeeds for CMYK resources while `Pixmap.tobytes("png")` fails with an unsupported-colorspace error. A failed preview conversion does not mean the source payload is absent.
9. **Soft masks may not be directly composable with the extracted color pixmap.** In several fixtures, mask pixmaps are available but have dimensions different from the associated color pixmap, and direct pixmap composition fails. Preserve the color payload, mask payload, dimensions, and failure independently; do not stretch, crop, or silently discard a mask to manufacture a composite.
10. **Visual exports are useful corroboration.** Full-profile records include page SVG and page-render assets. They support visual adjudication but do not replace the occurrence/resource/drawing inventories.

## 3. Region-identification solution

### 3.1 Establish the page observation baseline

For each page, use the PD-00 page context and preserve the exact PyMuPDF/MuPDF runtime. Establish independent inventories for:

- raster image occurrences, including xref-zero occurrences;
- image resources and resource-to-mask references;
- image-block payload observations;
- vector drawing records, retaining both painted paths and extended clip/group records;
- text blocks, spans, and characters that may be embedded within or adjacent to graphical regions;
- paint-order bbox events, including image and path events;
- page geometry and every applicable page or occurrence transform.

Do not deduplicate the source inventory by xref, digest, bbox, or visual similarity. Those properties support correlation; none alone proves that two observations are the same placement or can be discarded.

### 3.2 Establish raster image occurrence candidates

Each occurrence returned by `get_image_info()` is an independent placement candidate. Preserve its occurrence sequence number, bbox, transform, dimensions, image characteristics, digest, mask indication, and xref value exactly as observed.

Correlate occurrence records with image blocks, resource rows, `get_image_rects()`, and `fill-image` paint events where possible. Record the correlation outcome as supported, ambiguous, conflicting, or unavailable. A resource xref may identify payload identity while the occurrence record identifies a particular placement; do not conflate these identity domains.

An xref of zero, missing resource row, unavailable payload, or failed preview must not erase a valid occurrence observation. The occurrence remains in the region inventory with the exact unavailable or unresolved facet.

### 3.3 Establish vector graphical-region candidates

Use painted vector observations as the source for vector-region candidates. Preserve each path's original bbox, item sequence, paint attributes, sequence number, and layer. Retain extended clipping/group records as contextual evidence, but distinguish them from painted paths.

A vector candidate may be supported by a spatially coherent set of paths, shared visual enclosure, repeated alignment, connected strokes, common paint sequence, or a combination of these observations. No single path-count threshold establishes a figure. Large path collections may instead be tables, chart grids, page decoration, text outlines, or other layout structures owned by another problem definition.

Where a candidate overlaps an established or competing table region, retain the table ownership evidence and do not create a competing figure classification solely from the same grid/border paths. A drawing observation may support more than one structural assessment, but its original source identity must remain singular.

### 3.4 Form mixed and composite region candidates

A figure-region candidate may combine:

- one or more image occurrences;
- one or more vector paths or coherent path groups;
- text or character observations embedded within the graphic;
- other source-backed graphical observations.

Group observations only where their spatial arrangement and independent context support a common region. Relevant evidence includes containment, alignment, repeated component layout, shared enclosure, common local orientation, and consistent paint sequence. Proximity alone is insufficient.

The region must retain its component membership. Do not replace the component inventory with only a single enclosing rectangle. A single logical figure may have discontiguous components, detached labels, or separated subfigures; retain the individual component bounds and their relationship to the region.

### 3.5 Establish region geometry and page relationships

All comparisons use a common page coordinate frame as defined by PD-00. Preserve original page-space bboxes and occurrence transforms. If a figure or image is locally rotated, retain the local placement transform as separate evidence; do not rewrite source bboxes into a locally normalized frame.

For each candidate preserve:

- the page-space extent supported by its components;
- the exact bbox of every contributing observation;
- the component-to-region membership evidence;
- any gaps or discontiguous components;
- the relationship to nearby text, paths, images, page edges, and other candidate regions;
- any overlap or boundary conflict with another structural candidate.

A single union bbox may be retained as a convenient envelope, but it must not imply that every point inside the envelope belongs to the figure. The component geometry remains authoritative.

Relationships to surrounding text are spatial/contextual observations at this stage. Caption identity, caption ownership, figure numbering, and prose-reference associations are determined by PD-16 / SD-16.

### 3.6 Adjudicate candidate regions

Each candidate receives one of these dispositions:

| Disposition | Meaning |
|---|---|
| **ACCEPTED_REGION** | Available source observations support a coherent image or figure region and its recorded component membership. |
| **REJECTED_CANDIDATE** | Evidence shows that the candidate is not an image/figure region within PD-13 scope, or belongs to another established structure such as a table. Preserve the rejection reason and source references. |
| **UNRESOLVED_REGION** | The available observations do not establish the candidate's boundary, component membership, or distinction from another structure. Preserve competing alternatives and the missing evidence. |

The region's modality is recorded independently as raster, vector, or mixed. Modality does not determine semantic type. Visual adjudication is required when material region boundaries or grouping cannot be established from structured observations alone.

## 4. Difficult cases and required handling

| Case | Required handling |
|---|---|
| One resource placed multiple times | Preserve each occurrence and transform; share resource/payload identity without merging placements. |
| Multiple resources in one figure | Preserve each resource and occurrence as a separate component; derive the common region only with grouping evidence. |
| Inline image with xref zero | Retain the occurrence and its available metadata/payload evidence; mark resource correlation unavailable. |
| Resource with no visible occurrence | Keep it in the resource inventory; do not create a visible figure region from the resource alone. |
| Repeated or aliased resource-placement results | Reconcile with occurrence records and paint events; do not sum duplicate placement lists. |
| Image occurrence and paint-log count mismatch | Preserve both inventories and record the discrepancy for adjudication. |
| CMYK or other preview conversion failure | Preserve extracted source payload and conversion failure separately; do not report the image as absent. |
| Soft mask with incompatible dimensions | Preserve mask and color observations independently; no implicit resize, crop, or composite. |
| Raster plus vector labels or arrows | Candidate may be mixed; retain each source component and its transform. |
| Vector-only chart or diagram | Build a candidate from supported painted-path clusters and related text; raster absence is not a negative figure signal. |
| Large vector table or grid | Respect SD-10/SD-11 table-region ownership; path density alone does not make a figure. |
| Text converted to outlines | Treat the path as vector evidence; do not claim character identity from the path without independent text evidence. |
| Clipping paths and groups | Retain as contextual drawing observations and distinguish them from painted paths. |
| Detached labels or multi-part figure | Preserve discontiguous components; do not force a single compact rectangle or discard detached parts. |
| Rotated/skewed image placement | Preserve the occurrence transform and page-space bbox; use a separate local frame only for derived spatial comparison. |
| Decorative logo, icon, or page furniture | Retain the image occurrence; do not automatically classify it as a semantic figure. |
| Candidate overlaps text, table, or another region | Preserve competing ownership and boundary evidence; resolve only with source support. |
| No structured observations for visible content | Mark the relevant modality/region unavailable or unresolved; visual evidence may be required, but no missing source observation is invented. |

## 5. Invariants

1. Every captured image occurrence remains individually addressable, including xref-zero occurrences.
2. Resource identity, occurrence identity, payload identity, and figure-region identity remain distinct.
3. Repeated placements are not deduplicated because they share an xref, digest, or payload.
4. Resource inventories are never treated as visible-occurrence inventories.
5. No figure region is accepted solely because an image resource exists or because a large number of drawing records occur nearby.
6. Raster-only detection is insufficient; vector-only and mixed regions remain discoverable.
7. Extended clip/group records are not counted as equivalent to painted vector paths.
8. Original bboxes and transforms remain immutable; coordinate normalization is a derived comparison, not a rewrite of evidence.
9. Region geometry preserves exact component bounds and discontiguous structure; a union envelope is not a filled-area claim.
10. A source observation is not silently assigned to multiple incompatible regions or discarded when ownership is uncertain.
11. Caption and prose-reference relationships are not inferred as settled facts by PD-13.
12. Payload, mask, decoding, rendering, and conversion failures remain explicit and do not erase successful independent observations.
13. No semantic description of a figure is inferred from its resource metadata, path geometry, or proximity alone.
14. All derived region claims remain traceable to their supporting and conflicting source observations and exact capture runtime.

## 6. Validation requirements

Validation must establish that candidate regions preserve source observations, placement geometry, component grouping, and modality distinctions. It must assess both raster-containing and vector-only pages. The seven supplied pages are useful regression evidence but are not sufficient by themselves to establish generality.

| Case | Required evidence |
|---|---|
| Single raster figure | One occurrence, its bbox/transform, payload/resource correlation, and visual extent agree with the source. |
| Repeated image placements | Every visible placement is retained exactly once, even when the resource is shared. |
| Multiple images in one region | Component membership is supported and all individual placements remain recoverable. |
| Inline/xref-zero image | Occurrence is retained without fabricating a resource xref. |
| Unused resource | No visible region is created solely from an unpainted resource. |
| Aliased resource references | Duplicate placement lookup results do not inflate occurrence or region counts. |
| Paint-log discrepancy | Occurrence and bbox-log inventories remain independently complete and the mismatch is visible. |
| Masked image | Color payload, mask payload, dimensions, and composition outcome remain independently traceable. |
| CMYK image | Source payload is preserved even if a chosen preview format cannot represent its colorspace. |
| Rotated/skewed image | Bbox and transform preserve the displayed placement without mutating page-space coordinates. |
| Vector-only figure | A supported figure candidate can be established without raster image resources. |
| Dense vector chart/table | Figure and table alternatives are not decided by raw path count or proximity alone. |
| Mixed raster/vector/text figure | Each modality remains represented and candidate membership is independently supported. |
| Discontiguous figure | Detached components remain associated only where evidence supports one logical region. |
| Decorative image | The occurrence is retained without an unsupported semantic figure claim. |
| Clip/group-heavy page | Structural drawing records are distinguished from painted path evidence. |
| Overlapping candidates | Competing region boundaries and source ownership remain explicit until adjudicated. |
| Negative page | No region is fabricated when the page has no supporting image or figure observations. |
| Serialization/reload | Region geometry, component membership, transforms, provenance, and unresolved dispositions survive round-trip unchanged. |

Measure separately:

- image-occurrence inventory completeness;
- resource-to-occurrence correlation coverage and ambiguity;
- placement bbox/transform fidelity;
- duplicate and missing occurrence rates;
- vector painted-path inventory fidelity;
- candidate-region precision and recall against independent visual adjudication;
- component-membership precision and unresolved rate;
- raster/vector/mixed modality classification accuracy;
- region-boundary and discontiguous-component fidelity;
- cross-modality source-observation accounting;
- false figure assignments in tables, page furniture, and ordinary layout;
- preservation of failures and unavailable modalities.

A matching image count, a successful `get_image_rects()` call, or a visually plausible union rectangle is not sufficient evidence of correct region reconstruction.

## 7. Resolved decisions and explicit deferrals

| Question | Decision | Disposition |
|---|---|---|
| Which API establishes visible image placements? | Use occurrence records from `get_image_info()` as the primary placement inventory; reconcile with image blocks and paint-log events. | Required now |
| Are image resources equivalent to image occurrences? | No. Preserve resource and occurrence inventories independently. | Required now |
| Can xref zero be ignored? | No. It is a valid occurrence with unresolved resource identity. | Required now |
| Is a figure always one raster image? | No. Figures may be raster, vector, or mixed and may contain discontiguous components. | Required now |
| Does a large drawing count imply a figure? | No. Grouping requires spatial/contextual evidence and must respect table/layout ownership. | Required now |
| Is `get_image_rects()` the primary occurrence inventory? | No. It is corroborating resource-placement evidence and must be reconciled to occurrence records. | Required now |
| Is a union bbox sufficient region geometry? | No. Preserve each component bbox and any gaps; the union is only an envelope. | Required now |
| Does an image payload establish semantic content? | No. Content availability and visual interpretation are separate claims. | Required now |
| Who owns captions and figure references? | PD-16 / SD-16. SD-13 records spatial context without settling caption association. | Required now |
| Who owns internal diagram composition? | PD-15 / SD-15. SD-13 records candidate component membership only. | Required now |
| Who owns vector primitive reconstruction? | PD-17 / SD-17. SD-13 uses vector observations as evidence without assigning primitive semantics. | Required now |

**Deferred**

- OCR or vision-model semantic interpretation of image contents. Trigger: a separately approved requirement for visual recognition with defined evidence and confidence criteria.
- Automatic domain classification of charts, scientific diagrams, icons, and illustrations. Trigger: a demonstrated consumer requirement with an independently established label authority.
- General-purpose arbitrary-shape segmentation beyond source-native observations. Trigger: a concrete source case where the existing image, drawing, text, and rendering observations cannot support the required region boundary.
- Cross-page figure continuation and multi-page figure grouping. Trigger: PD-19 evidence for a concrete cross-page case.
- A generalized figure-region schema beyond the minimum region/component evidence required by the current canonical contract. Trigger: a demonstrated consumer or serialization requirement.

These deferrals do not permit dropping captured observations, collapsing repeated placements, or certifying a region whose source evidence is incomplete.

## 8. Dependencies

- PD-00 page identity, geometry, and coordinate context.
- PD-01 and PD-23 character/font evidence where text is part of a graphical region.
- PD-02–PD-04 text sequence and geometry for spatial context.
- SD-10 table-region boundary and ownership decisions.
- PD-14 image source representation and payload availability.
- PD-15 internal figure composition.
- PD-16 caption, label, and prose-reference relationships.
- PD-17 vector drawing reconstruction.
- PD-18 page-level spatial organization.
- PD-20–PD-22 ambiguity, provenance, and completeness.

## 9. Change history

- **2026-12-06:** Initial solution design based on the PyMuPDF 2.2 / MuPDF 1.28.6 focused and full exploration artifacts for seven source pages. Established occurrence/resource separation, xref-zero handling, vector-only and mixed region support, duplicate-placement safeguards, component-preserving geometry, and explicit treatment of mask/conversion failures.


## 10. Adversarial review — visibility, source coverage, and learning presentation

The following clarifications close gaps found when testing the design against the complete student-facing objective: retain the original instructional material and its visual relationships. This is source reconstruction, not document redrafting or semantic figure interpretation.

### 10.1 Distinguish resource presence, occurrence, paint, and visible contribution

An occurrence record establishes a placement observation, not necessarily that the complete occurrence is visible in the final page appearance. A placement may be clipped, partly outside the page, covered by later paint, constrained by a transparency group, or affected by optional-content/layer state. Preserve these as separate facts:

- resource exists;
- occurrence/placement exists;
- corresponding paint event is or is not correlated;
- visible extent after applicable clipping, occlusion, and page bounds;
- appearance in the selected source/rendering state.

Do not discard an occurrence because its visible area is small or zero in one rendering state. Retain the source record and explain the visibility outcome. Conversely, do not present the full occurrence bbox as though all of it were visibly painted.

### 10.2 Keep candidate geometry honest

The axis-aligned bbox and a union envelope are convenient spatial indexes, not exact figure outlines. For rotated, skewed, clipped, partially off-page, or discontiguous content, retain the original component geometry and transforms and record the visible/rendered extent separately. A region envelope must never cause blank gaps or unrelated material inside the envelope to be treated as figure content.

Where a figure includes a detached key, legend, callout, or label, preserve it as a separate candidate component until SD-15/SD-16 establish its relationship. Do not enlarge the region merely to make a visually tidy rectangle.

### 10.3 Page paint and optional-content context

Capture the relevant page paint sequence and layer/optional-content context exposed by the source APIs. A layer-disabled rendering and a layer-enabled rendering may differ; do not treat one selected render as the only source truth. If the capture does not establish the active optional-content state or the visibility of a component, mark that facet unknown rather than silently omitting it.

Page.get_bboxlog() is corroborating paint-order/bbox evidence. It does not provide the full clipping, occlusion, or semantic membership explanation. Reconcile it with occurrence and drawing observations and retain unmatched events.

### 10.4 Student-facing preservation rule

The learning projection must retain the source figure at its original instructional position and preserve the relationship to the surrounding explanation, worked example, question, table, and page sequence. Region identification must not:

- replace a source figure with a generated interpretation;
- detach a diagram from the sentence or exercise that explains it;
- crop away labels, arrows, legends, or visual context merely to obtain a tighter image;
- reorder components to create a cleaner presentation;
- hide a component because its role or membership is unresolved.

An unresolved candidate remains available with its source context. The student-facing view may disclose that reconstruction is incomplete, but must not fabricate a replacement.

### 10.5 Additional qualification cases

Add explicit fixtures/assertions for clipped and partly occluded images, occurrences outside page bounds, optional-content/layer variants, rotated/skewed placements, discontiguous figure components with detached legends, and a graphic embedded within a table cell or worked exercise. Compare the reconstructed student view with the original page render and verify that all source observations remain traceable even when not displayed as standalone figure regions.

## 11. Change history

- **2026-12-06:** Adversarial review added explicit occurrence-versus-visible-paint distinctions, clipping/occlusion/layer-state handling, honest geometry for discontiguous regions, and student-facing source-context preservation requirements.
