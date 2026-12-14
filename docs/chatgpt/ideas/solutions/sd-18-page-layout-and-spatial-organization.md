# SD-18 — Page Layout and Spatial Organization

> **Solution Design — 2026-12-06**
>
> Establish a source-backed page-level map of content regions and their spatial relationships while preserving the page coordinate context and keeping spatial organization distinct from semantic grouping and reading order.

## Design status

| Field | Value |
|---|---|
| Parent Problem Definition | PD-18 — Page Layout and Spatial Organization |
| Group | Page and Cross-Region Organization |
| Status | Solution design complete for page-frame interpretation, region inventory, spatial relationships, and explicit uncertainty; visual qualification and non-zero page-rotation validation remain |
| Evidence baseline | PyMuPDF 2.2 / MuPDF 1.28.6; seven one-page source PDFs; independent English source descriptions |
| Implementation | Initial Stage 4_M page-layout inventory and review-gated membership contract implemented in Pipeline V1; corpus and visual qualification pending |
| Current authorization | Project owner authorized the Stage 4_M page-layout prerequisite on 2026-12-14; the initial inventory/review contract is implemented, while trusted review-artifact integration and corpus qualification remain pending |

## 1. Problem context and evidence boundary

A page is not a single linear text stream. It may contain multiple columns, headers and footers, margins, sidebars, tables, figures, diagrams, captions, labels, and content that wraps around or is spatially detached from related material. These regions can overlap, nest, share alignment, or be separated by meaningful whitespace. A page can also contain a structured chart whose spatial organization is not equivalent to ordinary prose order.

PD-18 establishes the page-level spatial organization in which the other reconstruction problems operate. It identifies source-backed page regions, preserves their geometry and component membership, and records spatial relationships that constrain downstream grouping and reading-order decisions.

**Spatial order is not reading order.** A top-to-bottom or left-to-right sort does not establish how a person reads a page. Text ordering remains with PD-02; text grouping and continuity remain with PD-03; text geometry remains with PD-04. PD-18 provides page-region and spatial context to those problems without replacing their decisions.

**A region envelope is not a filled-area claim.** A region may contain discontiguous components, internal whitespace, nested content, or exclusions. Preserve component geometry and relationships rather than treating every point inside a union bounding box as belonging to the region.

### 1.1 Evidence roles

Keep these claims separate:

1. **Page source context:** source/document identity, page identity, page boxes, page rotation, coordinate transforms, and capture runtime.
2. **Original page observations:** text blocks, lines, spans and characters; image occurrences and resources; drawing paths and extended clip/group records; native table candidates; and other available page observations.
3. **Region candidates:** derived spatial groupings of original observations, with their candidate bounds and component membership.
4. **Spatial relationships:** derived containment, overlap, alignment, adjacency, separation, column membership, and other page-local relationships.
5. **Layout assessment:** a supported, partial, competing, or unresolved interpretation of page regions and their relationships.
6. **Reading and semantic relationships:** independently owned conclusions about text sequence, figure/caption association, table structure, and content meaning.

The original observations remain authoritative evidence. Region candidates and spatial relationships are derived assessments and must retain references to the observations and rules that support them. The investigation used the original PDFs; a later consumer may have only captured observations, so no downstream conclusion may assume the original PDF remains accessible. If visual review is required but the source is unavailable, record that qualification as unavailable rather than substituting a derived rendering as source truth.

### 1.2 Ownership boundaries

- **PD-00:** source/page identity, page boxes, coordinate spaces, transformations, and capture context.
- **PD-01 / PD-23:** character identity and font/glyph evidence.
- **PD-02–PD-04:** text order, grouping/continuity, and text geometry.
- **PD-05–PD-09:** mathematical and scientific structures.
- **PD-10–PD-12:** table regions, topology, and cell content.
- **PD-13–PD-17:** image/figure regions, image representations, figure composition, captions/labels, and vector observations.
- **PD-18 / SD-18:** page-level region organization and spatial relationships among the observations supplied by those owners.
- **PD-19:** cross-region and cross-page continuity beyond the page-local layout map.
- **PD-20–PD-22:** ambiguity, provenance, and completeness.

SD-18 does not re-detect or reinterpret the internal structure owned by another problem. It consumes supported region/component evidence where available and records unresolved spatial relationships where upstream ownership is unresolved.

## 2. Available input and context

| Input / observation | PyMuPDF source or capture stage | Relevant fields / properties | Availability and constraints | Consumed by solution(s) |
|---|---|---|---|---|
| Page identity and source | Document/page capture | Source path/name/hash, page index, page count, runtime/version | Directly observed when captured; identity must remain stable | S1, S2 |
| Page geometry | Page properties | `rect`, `mediabox`, `cropbox`, rotation, transformation/rotation/derotation matrices | Directly observed; page display geometry and unrotated page coordinates are not interchangeable | S1 |
| Text hierarchy and geometry | `Page.get_text("dict")`, `"rawdict"`, and `"words"` | Block/line/span/character hierarchy, bboxes, origins, line direction, writing mode, source sequence | Directly observed where captured; extraction order is not automatically reading order | S2 |
| Text paint observations | `Page.get_texttrace()`, `Page.get_bboxlog()` | Character/span trace and paint-event geometry/order | Corroborating evidence; does not itself establish semantic grouping or reading order | S2 |
| Raster image occurrences | `Page.get_image_info()` | Occurrence bbox, transform, dimensions, colorspace, digest, xref, paint sequence | Occurrence-oriented; xref may be zero; repeated placements remain distinct | S2 |
| Image resources and placements | `Page.get_images(full=True)`, `Page.get_image_rects()` | Resource references, mask references, placement rectangles and transforms | Resource lists are not visible-occurrence lists; placement results require reconciliation with occurrence records | S2 |
| Vector observations | `Page.get_drawings(extended=True)` | Path bboxes/items, fill/stroke properties, sequence/layer, clip and group records | Path records, clip/group context, and paint operations are distinct; raw counts are not region counts | S2 |
| Native table candidates | `Page.find_tables()` and SD-10/SD-11 evidence | Candidate regions, cell/grid bounds, candidate attempt and disposition | Native candidates are hypotheses; SD-10 boundary disposition governs whether a table region is supported | S2 |
| Figure and graphical regions | SD-13–SD-17 evidence | Image/vector/mixed component regions, component bounds, captions/labels, composition relationships | Consume source-backed assessments; do not recreate their internal grouping | S2 |
| Visual page evidence | Original PDF or targeted `Page.get_pixmap()` render | Visible columns, whitespace, region boundaries, overlap, alignment, and ambiguous groupings | Required when structured observations cannot settle a material page-layout question; rendering is a derived view | S1, S2 |
| Independent page description | `docs/chatgpt/testdata/source_descriptions.en.md` | Human-readable page organization and relationships | Independent but provisional; original PDF remains authoritative for disputed visual details | S2 |

The seven supplied image-exploration records report PyMuPDF 2.2 and MuPDF 1.28.6. All seven pages have page rotation zero. Six pages use a page rectangle of approximately 595.32 × 841.92 points; `chem_p12.pdf` uses 612 × 783 points. This establishes useful page-space examples but does not qualify non-zero page rotation, crop-box offsets, or arbitrary transformed pages.

The full-profile records expose text-trace, paint-log, SVG, and page-render observations. The focused image records expose text-dictionary image blocks, image occurrences/resources, drawings, and coordinate context. These are complementary views, not a complete or semantically classified page-layout model.

## 3. Solution set

### 3.1 SD-18-S1 — Immutable page frame and coordinate interpretation

**Purpose:** Establish one explicit page coordinate context in which source observations can be compared without mutating their original geometry.

**Approach**

1. Preserve source identity, page index, page boxes, page rotation, transformation matrix, rotation matrix, and derotation matrix from the page context.
2. Record the coordinate frame used by every observation. PyMuPDF page methods commonly expose unrotated page coordinates, while `Page.rect` reflects page rotation. Never compare coordinates from different frames directly.
3. Preserve each source bbox, origin, point, and image/drawing transform exactly as captured.
4. When a comparison requires another frame, derive a separate transformed geometry and retain the matrix, direction of transformation, and source geometry reference.
5. Keep image-placement transforms and any component-local orientation distinct from page rotation. A locally rotated image, chart, or figure does not imply a rotated page.
6. Preserve MediaBox and CropBox separately. Do not silently replace one with the other or infer that page content outside the visible CropBox is absent.
7. Use a page render only as visual corroboration. Record its rendering parameters and do not substitute rendered pixel coordinates for original page-space observations without an explicit transform.

**Output**

A page-frame record containing the source/page identity, page boxes, rotation, coordinate-frame definitions, original matrices, and references to original observations. Derived transformed geometries remain separate and traceable.

**Lifecycle participation**

| Lifecycle stage | Participation | Available context | Responsibility / processing | Output or evidence | Flow behavior |
|---|---|---|---|---|---|
| Ingest | Applicable | Original PDF and page properties | Capture source/page identity, page boxes, rotation, and coordinate transforms | Immutable page-frame evidence | Pass-through and enrich |
| Segment | Not Applicable | Page-frame evidence | This solution does not partition page content | No region output | No action; S2 owns region candidates |
| Detect | Not Applicable | Page-frame evidence | Coordinate interpretation does not detect semantic regions | No candidate output | No action |
| Resolve | Applicable | Original and derived coordinate observations | Establish the common frame for a specific comparison; retain competing transform interpretations if unresolved | Traceable frame mapping or unresolved mapping | Resolve or abstain |
| Verify | Applicable | Original coordinates, derived mapping, and visual reference | Check transform consistency and compare selected points/bounds against the page frame | Verification evidence or explicit discrepancy | Verify or preserve conflict |
| Emit | Applicable | Page-frame record and provenance | Make page geometry and frame definitions available to page-local consumers | Page-frame context | Enrich |
| Structure | Applicable | Page-frame context and source references | Supply the coordinate basis for region/component relationships | Shared page coordinate context | Pass-through |
| Attach | Not Applicable | Page-local frame evidence | This solution establishes geometry, not cross-document attachment or persistence relationships | No attachment output | No action |

**Reprocessing and recursion:** Not Applicable. A page-frame mapping is derived once from the captured page context. If a later observation reveals a coordinate discrepancy, create a separately identified corrected/alternative mapping with its own evidence; never mutate the original observations or silently replace the prior mapping.

### 3.2 SD-18-S2 — Page region inventory and spatial relationship map

**Purpose:** Establish page-local regions and their spatial relationships while preserving the distinction between region geometry, source-component membership, and semantic/reading relationships.

**Inputs**

- The immutable page frame from SD-18-S1.
- Original text, image, and drawing observations.
- Supported table-region and figure-region assessments from SD-10–SD-17 where available.
- Text grouping and geometry evidence from PD-02–PD-04.
- The original page or a targeted rendering for material ambiguities.

**Region inventory**

1. Begin with source observations and supported region assessments. Do not use a single native extractor's block list as the complete page inventory.
2. Preserve existing table and figure region identities and component geometry. SD-18 supplies their page-level relationships; it does not recreate their internal topology or composition.
3. Identify additional page-local region candidates from coherent spatial groups of text blocks, lines, images, vector paths, and other source observations where an upstream owner has not already established the region.
4. Record region bounds as derived geometry and retain every contributing source reference. Where a logical region is discontiguous, preserve its component set and any convenient union envelope separately.
5. Distinguish content-bearing regions from whitespace and margins. Whitespace can separate regions or define a column gap; it is not itself a text or figure region.
6. Assess header, footer, sidebar, column, margin, and page-furniture roles only when repeated placement, alignment, typography, page-edge relationship, or source visual evidence supports the role. A region near the top or bottom of one page is not automatically a header or footer.
7. Preserve nested regions and overlaps. A figure can sit within a larger explanatory region; a caption can be a distinct text region associated with a figure; a table may be one component in a larger page region.
8. Do not force all observations into one mutually exclusive partition. A source observation may participate in multiple supported relationships, but its original identity remains singular and ownership conflicts remain explicit.

**Spatial relationship evidence**

Record only relationships supported by the observations, such as:

- containment or partial containment;
- intersection, overlap, or boundary crossing;
- adjacency or separation by a measured whitespace gap;
- shared alignment or baseline;
- repeated column or row alignment;
- above/below or left/right placement in the selected coordinate frame;
- spanning or crossing an apparent column boundary;
- component membership in a discontiguous region;
- page-edge or margin relationship;
- candidate wrapping or interleaving between text and graphical regions.

A relationship record retains the two region/component references, the measured geometric facts, the coordinate frame, the evidence source, and its disposition. A geometric relationship is not automatically a semantic relationship. For example, adjacency does not prove that a text block is a caption, and alignment does not prove that two blocks belong to the same reading sequence.

**Columns and reading regions**

- Identify candidate columns from repeated block alignment, consistent vertical extents, whitespace separation, and visual structure.
- Preserve each column/region as an independent spatial grouping when a global order is not established.
- Do not interleave columns by sorting all blocks by their top coordinate.
- Pass possible ordering constraints to PD-02 without asserting a total reading order.
- Preserve text that wraps around a figure or sidebar as separate region relationships; do not force it into a single rectangular text column.

**Page-level disposition**

| Disposition | Meaning |
|---|---|
| `SUPPORTED_REGION_MAP` | Page regions and the material spatial relationships have sufficient source support for the stated scope. |
| `PARTIAL_REGION_MAP` | Some regions or relationships are supported, but material observations or boundaries remain unresolved. |
| `CONFLICTING_REGION_MAP` | Competing region boundaries, memberships, or spatial interpretations remain plausible. |
| `INSUFFICIENT_EVIDENCE` | Available observations cannot establish the relevant region or relationship. |
| `OBSERVATION_UNAVAILABLE` | A required source modality or page context was not captured or could not be accessed. |

The page-level disposition does not imply that every region has the same confidence or completeness. Preserve the individual region and relationship dispositions.

**Output**

A page-local region map containing:

- stable page-scoped region identity;
- region role as supported, candidate, or unresolved;
- original source observation references;
- page-space component bounds and any derived envelope;
- parent/child or component membership where supported;
- spatial relationship records and their evidence;
- unresolved alternatives, exclusions, and missing observations;
- references to the upstream table/figure/text owners;
- page-frame and capture provenance.

**Lifecycle participation**

| Lifecycle stage | Participation | Available context | Responsibility / processing | Output or evidence | Flow behavior |
|---|---|---|---|---|---|
| Ingest | Applicable | Page-frame and original observations | Preserve the page observation inventory and source hierarchy | Region-candidate inputs | Pass-through |
| Segment | Applicable | Text, image, drawing, table, and figure observations | Form candidate page regions and retain their source-component membership | Page-local region candidates | Branch into independent region candidates |
| Detect | Applicable | Candidate region geometry and page context | Identify supported columns, margins, headers/footers, sidebars, and other spatial groups only where evidence supports them | Candidate spatial roles and relationships | Enrich |
| Resolve | Applicable | Candidate boundaries, relationships, and upstream region assessments | Reconcile overlap, nesting, discontiguous components, and competing memberships; abstain when unresolved | Supported/partial/conflicting region map | Resolve, preserve alternatives, or defer |
| Verify | Applicable | Region map, original PDF, and targeted visual evidence | Check material boundaries and relationships against source appearance and original observations | Verified findings or unresolved discrepancies | Verify or abstain |
| Emit | Applicable | Region map and evidence references | Make page-local spatial relationships available without flattening source hierarchy | Page region map | Enrich |
| Structure | Applicable | Region map and upstream structural identities | Provide page-level organization to reading-order, figure, table, and document-structure consumers | Spatial context and region relationships | Pass-through and relate |
| Attach | Not Applicable | Page-local region map | This solution does not decide cross-page or document-level attachment | No attachment output | No action; PD-19 owns cross-page continuity |

**Reprocessing and recursion**

| Concern | Design |
|---|---|
| Trigger / condition for another pass | A material boundary or membership conflict remains after the initial region map, and a targeted source observation can resolve it. |
| Target of reprocessing | Only the affected page region or relationship; never the entire page by default. |
| Input evidence and state carried into the next pass | Original observations, current candidate map, conflicting alternatives, page frame, and the precise unresolved question. |
| Processing operation(s) repeated or newly invoked | Re-examine the affected geometry, consult an already available modality, or obtain a targeted source rendering. |
| Scope isolation | Unrelated regions, original observations, page identity, and accepted relationships remain unchanged. |
| Identity and provenance across passes | Preserve region and observation identities; record each alternative and the evidence that produced it. |
| Progress condition / convergence criterion | A previously unresolved boundary or relationship becomes supported, rejected, or explicitly remains unresolved with no new evidence. |
| Termination condition and maximum bound | Stop when the targeted question is resolved or no new independent evidence is available. Do not loop through alternate geometric tolerances. |
| Duplicate, conflicting, or superseded outputs | Keep prior candidate results and mark their disposition; do not silently overwrite or duplicate accepted region identities. |
| Behavior when no further progress is possible | Retain `PARTIAL_REGION_MAP`, `CONFLICTING_REGION_MAP`, or `INSUFFICIENT_EVIDENCE` and identify the missing evidence. |

### 3.3 Solution interactions and dependencies

| Producer / dependency | Evidence or contract consumed | Consumer / dependent solution | Required relationship and constraints |
|---|---|---|---|
| PD-00 | Source/page identity, page boxes, rotation, transforms | SD-18-S1 and S2 | Use the same explicit page frame; preserve original coordinates. |
| PD-02–PD-04 | Text order, grouping, line direction, text geometry | SD-18-S2 | Use as evidence for spatial groups; do not replace text order or grouping decisions. |
| SD-10 / SD-11 / SD-12 | Supported table regions, components, topology, and cell content | SD-18-S2 | Preserve table ownership and identity; page layout only records spatial placement and relationships. |
| SD-13–SD-17 | Figure/image/vector regions, components, captions, and labels | SD-18-S2 | Preserve source component membership and distinguish figure-internal from page-level relationships. |
| PD-18 / SD-18-S2 | Page-local region map and spatial relations | PD-02, PD-16, PD-19 and document structure | Consumers may use spatial constraints but must make their own semantic and reading-order decisions. |
| PD-20–PD-22 | Ambiguity, provenance, completeness | S1 and S2 | Carry uncertainty and source references through every derived region and relationship. |

## 4. Limitations and uncertainty

| Limitation / ambiguity | Evidence or algorithmic reason | Impact | Handling / uncertainty representation |
|---|---|---|---|
| Page rotation and CropBox variants are not represented by the seven fixtures | All seven captured pages report rotation zero and matching MediaBox/CropBox | Non-zero rotation and crop-offset behavior is not qualified | Preserve all boxes and matrices; require dedicated source cases and visual verification |
| Native page coordinates and display coordinates differ | `Page.rect` reflects rotation while many page observations use unrotated coordinates | Incorrect comparisons can shift or transpose region geometry | Keep original frames explicit and derive transformed geometry separately |
| Text extraction hierarchy is not a complete semantic layout model | Blocks/lines/spans reflect extraction structure, not necessarily human regions | Columns, sidebars, and wrapped text can be grouped incorrectly | Use multiple observations and visual adjudication; preserve alternatives |
| Drawing bboxes overstate visible path extent | Path bboxes do not encode all clipping, fill, or compositing effects | Region boundaries based on bbox alone can be misleading | Retain path items and clip/group context; compare with paint log and rendering |
| Image resources do not equal visible image regions | Resource inventories may include unused/aliased entries; occurrences may repeat or have xref zero | Resource counts can produce false region counts | Use occurrence evidence and reconcile resource/placement records |
| Discontiguous logical structures | A logical chart or figure may have separated page components | A single envelope would incorrectly include intervening whitespace | Preserve component sets and explicit spatial relationships |
| Spatial proximity does not establish semantic attachment | Captions, labels, prose, and graphics can be adjacent without belonging together | False caption, column, or figure relationships | Defer semantic associations to their owning PD and retain candidate links |
| Region candidates overlap or nest | Page content is not necessarily a mutually exclusive partition | Forcing a partition can discard valid relationships | Preserve overlapping/nested region candidates and unique source identities |
| Visual rendering is derived | SVG and raster page renders are API-generated views | Rendering can corroborate but cannot replace source evidence | Retain rendering parameters and source observation references |
| Source descriptions are provisional | Human-readable descriptions do not adjudicate every exact boundary or coordinate | Some expected region boundaries remain uncertain | Use descriptions as independent references; original PDF is authoritative |
| Cross-page continuity is outside PD-18 | A header, figure, or section may continue across pages | Page-local grouping cannot establish cross-page identity | Emit page-local facts; defer continuity to PD-19 |

## 5. Examples

| Source PDF / page / region | Lifecycle stage(s) | Input observations and context | Processing / candidate solution | Result and evidence classification | What the example establishes (or does not establish) |
|---|---|---|---|---|---|
| `chem_p12.pdf`, printed page 13, Section 1.3 Assessment | Segment, Detect, Resolve, Verify | Independent description identifies two assessment columns at the bottom; text and drawing observations provide page geometry | S2 preserves two column candidates and their separate text groups | **Evidence-supported** at source-description level; exact boundaries require visual adjudication | Establishes a two-column page region; does not establish the reading order algorithm, which belongs to PD-02 |
| `a2_p19.pdf`, printed page 623, Tables JJ, KK, LL | Segment, Resolve, Verify | Three distinct tables: JJ left, KK upper right, LL below KK; native table attempts have competing/over-merged candidates | S2 preserves three independent spatial region candidates and their separations; consumes only supported SD-10 table boundaries | **Evidence-supported** by independent description; native candidate geometry is conflicting | Establishes that page-level layout must preserve multiple adjacent regions; does not accept the 51×13 layout-gated table candidate as one logical table |
| `t_periodic.pdf`, printed page 619, Figure CC | Segment, Resolve, Structure | Main 18×7 grid and detached 14×2 component; page rotation zero; chart-area text has a component-local orientation | S2 preserves a discontiguous chart region with two components and their spatial relationship | **Evidence-supported** for two page-local components; logical chart association is source-described and visual qualification remains | Establishes that a page region may be discontiguous; does not convert the detached component into the main grid's bounding rectangle |
| `bigler_p314.pdf`, printed page 314, Sample problem 2 | Segment, Detect, Resolve | Problem prose, free-body diagram, image occurrences, and vector paths occupy related but distinct page areas | S2 records separate text and graphical regions and their spatial relation; SD-15/SD-16 own internal figure and problem relationships | **Evidence-supported** by independent description; exact geometry requires source review | Establishes a mixed text/figure page; does not infer a caption where none is established |
| `e_equations.pdf`, printed page 198, derivation and diagram | Segment, Resolve, Structure | Formula/prose regions and a small explanatory diagram; text trace and paint observations are available | S2 retains formula, prose, and diagram as distinct page regions with source-backed spatial relations | **Evidence-supported** by independent description; reading sequence remains PD-02/PD-08 | Establishes that page layout can relate mathematical and graphical regions without flattening them into one text block |
| `a2_p09.pdf`, printed page 613, Tables M–P and circuit symbols | Segment, Resolve, Verify | Multiple table regions, circuit-symbol images, 31 image occurrences, 1,021 extended drawing records | S2 consumes table/figure region evidence and preserves the page's distinct content groups | **Evidence-supported** for multiple structures; exact boundaries depend on SD-10 and visual adjudication | Establishes that dense drawing/image observations must not be mistaken for one page-wide figure or table |
| `t_quantities.pdf`, printed page 607, Table C | Detect, Resolve, Verify | Source description identifies five columns and shared unit cells; layout-gated candidate is 39×8 while line attempts return none | S2 records the page-level table candidate region only as unresolved until SD-10 boundary evidence supports it | **Conflicting / unresolved** | Establishes that a native region candidate does not settle the page layout or table boundary |

## 6. Validation

The following validation is designed but has not been executed as part of this solution design. The seven supplied PDFs are regression evidence, not a sufficient generalization corpus.

| Test / case | Solution and lifecycle stage | Source PDF and region | Expected result established from source evidence | Validation method | Status / result |
|---|---|---|---|---|---|
| Ordinary single-column page | S1, S2 — Ingest through Structure | A source page with one primary text region | Page frame is preserved and one coherent text region is represented without unnecessary subdivision | Compare source geometry, region map, and page render | Designed; not executed |
| Two-column region | S2 — Segment, Detect, Resolve | `chem_p12.pdf`, Section 1.3 Assessment | Two columns remain distinct; no alternating-line interleaving is introduced | Independently inspect source page and compare region bounds and membership | Designed; not executed |
| Multiple adjacent tables | S2 — Segment, Resolve, Verify | `a2_p19.pdf`, Tables JJ/KK/LL | Three separate table regions remain distinct | Compare source description, original page, SD-10 boundaries, and candidate map | Designed; not executed |
| Discontiguous logical chart | S1, S2 — Resolve, Structure | `t_periodic.pdf`, main grid and detached series | Two page-local components remain distinct and are not replaced by a whitespace-spanning rectangle | Compare component bounds, local orientation, and source page image | Designed; not executed |
| Text with adjacent figure | S2 — Segment, Resolve | `bigler_p314.pdf`, Sample problem 2 | Problem text and diagram remain distinct regions with traceable spatial association | Compare source observation references and original page | Designed; not executed |
| Figure adjacent to mathematical derivation | S2 — Resolve, Structure | `e_equations.pdf`, explanatory diagram | Formula/prose and figure regions remain distinct; no reading order is inferred from proximity | Compare page regions with source description and text-order evidence | Designed; not executed |
| Dense vector and image page | S2 — Detect, Resolve | `a2_p09.pdf` | Many paths and image placements do not collapse into one semantic region | Compare region inventory with SD-10–SD-17 ownership and visual source | Designed; not executed |
| Unresolved table candidate | S2 — Resolve, Verify | `t_quantities.pdf`, Table C | 39×8 native candidate is not promoted to a supported page/table region without boundary evidence | Inspect candidate against source page and independent column description | Designed; not executed |
| Non-zero page rotation | S1 — Ingest, Resolve, Verify | A controlled PDF with non-zero `/Rotate` and nontrivial CropBox | Original page coordinates remain immutable and transformed comparisons align with rendered appearance | Compare known points/bounds in each frame with page rendering | Not yet available; qualification gap |
| CropBox offset | S1 — Ingest, Resolve, Verify | A controlled PDF with MediaBox/CropBox differences | Both boxes and transform relationship remain explicit | Compare original PDF page boxes and coordinate transforms | Not yet available; qualification gap |
| Repeated header/footer | S2 — Segment, Detect, Resolve | Multi-page source with recurring page furniture | Page-local header/footer candidates are identified without claiming cross-page identity | Compare repeated positions and defer identity continuity to PD-19 | Not yet available; qualification gap |
| Overlap and nested regions | S2 — Resolve, Verify | A page with figure, caption, and text overlap/wrapping | Nested/overlapping regions remain representable without destructive partitioning | Compare source geometry and visual appearance | Designed; not executed |
| Source identity and provenance | S1, S2 — Ingest through Emit | All seven supplied fixtures | Every region and relationship points to original observations and exact page frame | Trace each derived record to source identity, coordinate frame, and capture version | Designed; not executed |
| Targeted re-examination termination | S2 — Resolve, Verify | Any unresolved region from the supplied corpus | A targeted pass affects only the unresolved region and stops when no new evidence is available | Compare before/after region identities and unchanged unrelated regions | Designed; not executed |

Validation must report page-frame correctness, region-boundary support, region/component completeness, false grouping, missed region observations, spatial-relationship precision, unresolved rate, and source-reference integrity separately. A visually plausible page map or a successful coordinate transform is not sufficient evidence that all page regions and relationships are correct.

## 7. Design decisions and open questions

| ID | Decision / question | Alternatives and evidence considered | Current disposition | Rationale / next investigation |
|---|---|---|---|---|
| D18-01 | Which coordinate frame is authoritative for source observations? | Native page-method coordinates versus rotated display coordinates | **Required now:** preserve original API coordinates and explicit frame metadata; derive transformed geometry separately | Prevents incorrect comparison across page, display, and component-local frames |
| D18-02 | Is a page a mutually exclusive partition of regions? | Exclusive tiling versus overlapping/nested region relationships | **Required now:** permit nested and overlapping region candidates with unique source identities | Figures, captions, text, tables, and panels can overlap or be nested |
| D18-03 | Does a union bbox define region membership? | One enclosing rectangle versus component-preserving region set | **Required now:** preserve component bounds; union bbox is descriptive only | Periodic chart and multi-part figures demonstrate discontiguous structures |
| D18-04 | Does spatial order establish reading order? | Geometric sorting versus owner-specific ordering evidence | **Required now:** no; PD-02 owns reading order | Two-column and mixed text/figure layouts make global geometric sorting unsafe |
| D18-05 | Can headers and footers be identified from page-edge proximity? | Fixed page bands versus repeated/structural evidence | **Required now:** require corroborating evidence such as repetition, alignment, typography, or visual confirmation | A single page's top/bottom content is not necessarily page furniture |
| D18-06 | Should SD-18 re-detect tables and figures? | Independent page-wide detection versus consuming upstream region assessments | **Required now:** consume SD-10–SD-17 region evidence; detect only additional page-level groupings not owned elsewhere | Avoids duplicate detectors and conflicting region identities |
| D18-07 | How should unresolved region relationships be handled? | Forced assignment versus explicit alternatives | **Required now:** preserve competing relationships and a scoped unresolved disposition | A plausible layout is not sufficient evidence |
| D18-08 | Should every whitespace gap become a region? | Full page tessellation versus preserving only meaningful spatial relationships | **Deferred:** do not model arbitrary whitespace polygons | No demonstrated consumer requires a complete whitespace partition; revisit only if a concrete layout consumer needs it |
| D18-09 | Should arbitrary projective/dewarping transforms be supported? | General transform engine versus current page and component coordinate context | **Deferred:** preserve known page matrices and observed local transforms | No supplied fixture demonstrates a need for arbitrary projective correction; revisit with a concrete skew/dewarping source case |
| D18-10 | Should page furniture be linked across pages here? | Page-local candidates versus cross-page identity | **Deferred to PD-19:** SD-18 emits page-local evidence only | Cross-page continuity is a separate ownership boundary |

**Required now**
- Immutable page geometry and explicit coordinate-frame interpretation.
- Page-local region candidates with source references and component geometry.
- Spatial relationships that preserve overlap, nesting, discontiguous regions, and unresolved alternatives.
- Separation of spatial organization from semantic grouping and reading order.
- Explicit incomplete/unsupported outcomes and source provenance.

**Extensibility seam**
- A page-local relationship record can be consumed by text, table, figure, and document-structure owners without introducing a universal layout engine.

**Deferred**
- Arbitrary whitespace tessellation, generalized projective correction, and cross-page region identity. Each requires a concrete source case and a separately established acceptance oracle.

## 8. Dependencies

- PD-00 for source/page identity, page boxes, coordinate spaces, and transformations.
- PD-02–PD-04 for text sequence, grouping, and geometry.
- SD-10–SD-12 for table-region and cell ownership evidence.
- SD-13–SD-17 for image/figure/vector region and component evidence.
- PD-19 for cross-page continuity.
- PD-20–PD-22 for ambiguity, provenance, and completeness.

## 9. Change history

- **2026-12-06:** Initial complete solution design. Established immutable page-frame interpretation, page-local region inventory, component-preserving and overlapping region geometry, spatial relationships, lifecycle participation, bounded targeted re-examination, ownership boundaries, source-grounded examples, validation requirements, and explicit deferrals. Visual qualification and non-zero rotation/CropBox validation remain open.

## 10. Adversarial review amendments — 2026-12-06

The following clarifications close design gaps found in the pre-implementation review. They refine the existing solution set; they do not authorize production implementation or expand SD-18 into a semantic layout engine.

### 10.1 PyMuPDF API semantics and capture requirements

The API names in §2 are valid for the inspected PyMuPDF 2.2 / MuPDF 1.28.6 evidence baseline, but their outputs must not be treated as interchangeable inventories:

- `Page.get_text("dict")` exposes text blocks, spans and image blocks; `"rawdict"` exposes character-level text detail; `"words"` is a word-oriented projection. These are alternative extraction views over the same page, not independent source atoms. Preserve the capture mode, flags and relevant options with each observation.
- `Page.get_texttrace()` and `Page.get_bboxlog()` provide paint/display-list-oriented evidence. The `seqno` / bbox-log index describes appearance construction order, not human reading order. The bbox log reports paint-event bounding boxes and types; it is not a complete inventory of semantic regions or a replacement for text, image and drawing observations.
- `Page.get_drawings(extended=True)` includes clipping and group path records (the `extended` option was added in PyMuPDF 1.22.0). Preserve the record type and path items. Clip/group records are context, not automatically visible content regions; path bboxes alone do not establish visible extents or semantic grouping.
- `Page.get_image_info()` is occurrence-oriented. Requesting `xrefs=True` also requests hash computation and can be materially more expensive; an xref of zero is a valid outcome for inline or unidentifiable image occurrences. `Page.get_images(full=True)` is resource-oriented and can include resources that are not visibly painted. `Page.get_image_rects()` may return multiple placements for one resource. Do not equate resource count, occurrence count, placement count or logical figure count.
- Where paint sequence matters, correlate only documented sequence identifiers (for example, `get_bboxlog()` indexes with drawing/text-trace `seqno` where exposed). Do not infer a universal sequence number for image metadata if that field is absent.
- `Page.get_pixmap()` is a rendered visual view, not a source observation. Preserve matrix/DPI, colorspace, alpha, clip and annotation-rendering options used for each qualification render.

The pinned runtime is authoritative for availability and shape. Before relying on any field or method, record the actual runtime version and verify the field against a captured fixture. Current online documentation may describe newer additions and must not silently expand the pinned API contract.

### 10.2 Coordinate-frame correction and explicit transform chain

The coordinate-frame rule in S1 is mandatory for every observation type, not only text. In PyMuPDF, most page-method geometry is in the unrotated MuPDF page coordinate system; `Page.rect` and `Page.bound()` reflect page rotation. The PDF-to-MuPDF `Page.transformation_matrix`, page `rotation_matrix`, and inverse `derotation_matrix` serve different transformations and must not be substituted for one another.

For every comparison or visual overlay, identify the source frame and destination frame and record the complete transform chain. In particular:
- PDF user space to MuPDF page space uses `Page.transformation_matrix` (and its inverse for the reverse direction);
- unrotated page space to rotated display space uses `Page.rotation_matrix`;
- rotated display space back to unrotated page space uses `Page.derotation_matrix`;
- page-space geometry to pixmap pixels additionally uses the render scale/DPI and any render clip/origin offset.

A pixmap has pixel dimensions, not an implicit page-space origin. A crop render therefore needs its clip origin and scale retained when mapping pixel findings back to page geometry. Do not apply the page rotation twice. Preserve the original API coordinates even when a transformed overlay is more convenient.

### 10.3 Additional page-layout cases and failure controls

The initial seven fixtures are all single-page and rotation-zero. They do not establish multi-page page-frame consistency, crop offsets, or all page layout forms. Add explicit qualification cases for:
- landscape pages, 90/180/270-degree rotation, non-zero MediaBox origins, CropBox offsets, and pages whose MediaBox/CropBox dimensions differ;
- pages containing clipped, hidden, overpainted, optional-content-layer or transparency-group drawing content;
- text with non-horizontal writing direction, vertical writing mode, rotated spans, and mixed orientation;
- repeated image resources with multiple placements, inline images, soft masks, image clipping and image occurrences whose xref is zero;
- vector-only figures, shading, clipping paths, nested transparency groups, and a single logical graphic composed of many paths;
- annotations/widgets overlapping content, while keeping page-content paint evidence distinct from annotation appearance;
- full-width figures/tables interrupting multi-column text, text wrapping around a figure, sidebars, marginalia, and columns with unequal heights;
- blank pages, pages with no extractable text, image-only/scanned pages, and pages where capture of one modality fails while others remain available.

A page-region inventory must distinguish: observed source content; observed but visually occluded/non-displayed paint; annotation/widget overlays; and unavailable/unobserved modalities where the capture profile can establish that distinction. Do not classify absence from one extractor as source absence.

### 10.4 Region-map completeness and student-facing fidelity

The page map is a spatial aid to reconstruction, not a replacement for the original material. It must not discard source observations merely because they are not assigned a confident semantic role. Every captured source observation relevant to the declared page inventory must remain either associated with one or more region candidates or explicitly accounted for as unassigned, excluded by a documented rule, unavailable, or unresolved. Apply SD-21/SD-22 disposition semantics; do not create a second accounting system.

For the student experience:
- preserve source order and original component locations when a region is rendered or reflowed;
- do not turn whitespace envelopes into content or hide content that falls inside a coarse union bbox;
- retain the ability to inspect the original page/crop for a region whose reconstructed spatial grouping is uncertain;
- do not silently suppress repeated page furniture or overlapping source elements from the evidence inventory;
- keep page-local region identity distinct from any cross-page identity proposed by SD-19.

### 10.5 Revised qualification gates

Before SD-18 behavior is described as qualified, the evidence must include at least one multi-page source, non-zero rotation, CropBox/MediaBox offset, clipped/overpainted vector content, rotated text, multi-column interruption by a full-width object, and a modality-incomplete page. Assertions must compare original source observations, transformed geometry and rendered appearance using independently established expected coordinates and component membership.

The current seven-page examples remain useful design evidence only. No visual qualification, non-zero-rotation validation, or end-to-end student presentation test is claimed by this amendment.



## 11. Initial Pipeline V1 implementation status — 2026-12-14

The Stage 4_M page-layout prerequisite has an initial implementation in
`src/learning_platform/pipeline/v1/specialists/page_layout.py`. It consumes the
existing `PageSpatialMap` view over sealed P1/P2 observations and does not open
the PDF, rerun capture, or create source-observation identities.

The current implementation deliberately stops short of asserting page layout:

- Candidate regions are limited to P1-native source-hierarchy groupings: text
  blocks with their spans/RAWDICT characters, drawings with their captured
  components, and individual image occurrences. Image resources remain
  separately accounted and are not treated as visible placements.
- Candidate component bounds remain individually addressable. A union envelope
  is emitted only when all grouped components have bounds in one declared
  coordinate frame, and remains descriptive rather than a filled-area claim.
- Component-level bounds intersection, containment, and touch relationships are
  recorded in a shared coordinate frame; region envelopes are never used as
  filled-area or overlap evidence. Independent comparison and relationship
  caps fail closed rather than returning a partial map.
- Reviewed regions carry a typed layout role, optional parent-region nesting,
  overlapping component membership, and alternative-group identity. Parent
  references are checked for missing nodes and cycles. Reviewed page columns
  remain separate from table-local column topology.
- Alignment, whitespace separation, adjacency, and automatic column-candidate
  generation are not implemented in this initial slice; they remain SD-18 work.
- Every page observation is accounted for as grouped by source hierarchy or
  unassigned. Unassigned observations are not discarded.
- No page columns, semantic region roles, or reading order are inferred.
- `PageLayoutReview` binds a reviewed region/column assessment to the exact
  archive, P2 index, page, candidate map, and source-visual review evidence
  identifier. It must account for every archived observation as region-member,
  explicitly excluded with a reason, or unresolved with a reason. Non-supported
  region/column memberships and page-level dispositions retain explicit
  reasons. Overlapping region membership is allowed; supported page columns
  have disjoint observation membership and remain independent of table-local
  column indexes.
- The review payload is not a trusted artifact: its visual-evidence identifier
  is caller supplied and no producer/registry verifies that the original page
  was reviewed. `qualify_page_layout_scope` therefore fails closed even for a
  structurally complete review. Global notation resolution remains blocked
  until a trusted review-artifact producer/registry is implemented and
  independently qualified.

The current P1 archive preserves the displayed page rectangle, MediaBox,
CropBox, rotation, and text coordinate-space label. It does not preserve the
complete PDF/MuPDF/page-rotation/derotation transform chain. The new
`PageFrameEvidence` retains the available values and explicitly records that
the transform chain was not captured. Comparisons are restricted to matching
declared coordinate spaces; no missing transform is reconstructed by guesswork.

This is not SD-18 corpus qualification. No independent source-visual review
artifact has yet been applied to the production page-layout map, and the
seven-page source-description set does not satisfy the revised qualification
gate in §10.5. The review contract validates internal references and complete
observation accounting, but it does not authenticate the referenced visual
artifact; a trusted review-artifact producer/registry remains required before
review records can be treated as operationally trusted. The initial
implementation also does not yet consume SD-10–SD-17 table/figure region
assessments as first-class page regions. Those remain explicit gaps rather than
inferred ownership.

The next qualification work must add representative reviewed cases for
single-column, multi-column, full-width interruption, discontiguous components,
overlap/nesting, incomplete modalities, non-zero rotation and CropBox/MediaBox
offsets. Any missing capture capability must be handled only through a
separately approved, versioned P1 extension; Stage 4_M must not reopen PDFs or
create a parallel evidence stream.
