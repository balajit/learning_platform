# SD-10 — Table Detection and Boundary Reconstruction

> **Working Solution Design — 2026-12-05**
>
> Establish table-region candidates and their source-supported boundaries using PyMuPDF's native table detection before considering any additional reader logic. A detected table is evidence produced by a framework algorithm, not proof that every region is a semantic table.

## Design status

| Field | Value |
|---|---|
| Parent Problem Definition | PD-10 — Table Detection and Boundary Reconstruction |
| Group | Table Reconstruction (PD-10–PD-12) |
| Status | Solution design complete for boundary evidence, local orientation, and discontiguous region ownership; source-specific visual adjudication and implementation validation remain |
| Implementation | No production changes authorized |

## 1. Problem context and evidence boundary

PDF tables are commonly composed from ordinary text and graphical drawing operations rather than represented as a distinct table object. The reader must identify candidate table regions and preserve the evidence from which their boundaries were derived.

The objective is not to build a second general-purpose table detector. PyMuPDF already provides `Page.find_tables()`, including line-based and text-position-based strategies, candidate table bounds, cell geometry, and table topology. The reader should use those capabilities first and add only handling for demonstrated gaps.

A table candidate may be false, incomplete, or structurally degraded. Preserve the native result and its configuration; do not silently promote it to an unquestionable source fact.

### 1.1 Evidence roles

Keep these claims separate:

1. **Source observations:** original text, drawings, images, page geometry, and other captured page evidence.
2. **Native detection result:** the table candidates and boundaries returned by a specific PyMuPDF version and `find_tables()` configuration.
3. **Derived assessment:** comparison of candidate boundaries with independent page observations, including conflicts and omissions.
4. **Canonical table region:** a selected or unresolved representation that retains links to all supporting observations and native results.

A table candidate's bounding box is not itself proof that all enclosed content belongs to the table or that all table content lies inside it.

### 1.2 Ownership boundaries

- PD-00 owns page identity, coordinate spaces, transformations, and capture context.
- PD-01 and PD-23 own character and font evidence.
- PD-02–PD-04 own text ordering, grouping, and geometry.
- PD-10 owns table-region discovery and boundary evidence.
- PD-11 owns row, column, and cell topology.
- PD-12 owns content-to-cell association and cell-internal content reconstruction.
- PD-16 owns caption/label relationships.
- PD-17 owns vector drawing evidence.
- PD-18 owns page layout and spatial organization.
- PD-19 owns cross-page continuity.
- PD-20–PD-22 own ambiguity, provenance, and completeness.

SD-10 must not reconstruct cell topology or decide cell content ownership.

## 2. PyMuPDF capabilities

Use the framework's existing table and page-observation APIs. Do not implement another PDF drawing or text extractor.

| Capability | Use and limitation |
|---|---|
| `Page.find_tables()` | Primary native table-candidate discovery and topology entry point. |
| `strategy="lines"` | Uses vector graphics to detect table grid lines. |
| `strategy="lines_strict"` | Ignores borderless rectangle vector graphics that can create false rows/columns. |
| `strategy="text"` | Uses text positions to generate virtual row/column boundaries; useful for borderless tables. |
| `vertical_strategy`, `horizontal_strategy` | Permit independent treatment of the two dimensions. |
| `paths` | Reuse previously captured `Page.get_drawings()` paths instead of extracting them again. |
| `add_lines`, `add_boxes` | Supply virtual graphical evidence to the native detector. These are inputs to a detection attempt, not original source observations. |
| `use_layout`, `union`, `refine` | In PyMuPDF 2.2, `use_layout=True` gates line candidates with layout analysis; `False` runs pure line-based detection. `union=True` fuses layout table grids and line candidates; `refine=True` derives a revised cell grid using text and shading. These are distinct algorithmic attempts, not source evidence. |
| `Page.get_drawings()` | Independent vector evidence for assessing candidate boundaries and missed/false candidates. |
| `Page.get_text("rawdict")` / `"words"` | Independent text and geometry evidence; not a replacement table detector. |
| `Page.get_pixmap()` | Targeted visual comparison when structured observations cannot resolve a material boundary question. |
| PyMuPDF page-coordinate contract | Coordinates returned by page methods are in unrotated page space; `Page.rect` / `Page.bound()` reflect rotation. Use `Page.rotation_matrix` or `Page.derotation_matrix` only when crossing to/from a rotated display frame. Component-local table orientation is a separate transform within page space. |


**Coordinate-frame invariant:** never compare a table/drawing/text bbox in unrotated page space directly with a rotated `Page.rect`, screenshot, or display-space point. First normalize observations into the same page frame. Then, if a table/chart component is locally rotated, apply its own component-local basis as a separate derived mapping; do not rewrite the original page-space coordinates.
PyMuPDF documents that `find_tables()` can detect line-based and text-aligned tables without an intermediate image conversion. It also notes that background-color-only tables and unusual structures may be difficult.

Framework references:
- [Page.find_tables() and TableFinder API](https://pymupdf.readthedocs.io/en/latest/page.html)
- [How to Extract Table Content from Documents](https://pymupdf.readthedocs.io/en/latest/recipes-text.html)
- [Page.get_drawings()](https://pymupdf.readthedocs.io/en/latest/page.html)
- [PyMuPDF change log](https://pymupdf.readthedocs.io/en/latest/changes.html)

### 2.1 Version constraint

This solution targets the PyMuPDF 2.2 find_tables() behavior. The use_layout, union, and refine arguments were already introduced in PyMuPDF 1.28.2; they are not 2.2-only capabilities ([1.28.2 change log](https://pymupdf.readthedocs.io/en/latest/changes.html)). The seven-page 1.28.2 and 2.2 artifacts now permit a matched comparison of the default and pure-line paths. Record the exact runtime version and effective arguments for every attempt: identical arguments do not guarantee identical results across versions.

## 3. Detection and boundary algorithm

### 3.1 Establish the observation baseline

For each page:

1. Preserve the page/source identity, coordinate context, and capture version from PD-00.
2. Preserve the independent text, drawing, and image observations needed by downstream table work.
3. Record whether layout analysis is enabled. In PyMuPDF 2.2, the default `find_tables()` call uses `use_layout=True`; a default result is therefore layout-gated, not a pure line-only baseline. Keep the implicit-default attempt and an explicitly configured attempt distinguishable in provenance.
4. Invoke `Page.find_tables()` using its documented default configuration as the baseline native attempt.
5. Materialize the returned table candidates, bounds, cell bounds, row/column counts, header metadata, and extraction output while the owning page remains valid. PyMuPDF documents that TableFinder and Table objects have the page's lifetime.
6. Record the exact PyMuPDF version, arguments, and outcome. Do not store only a boolean or a rendered table string.

An empty result means that this detection attempt found no tables. It does not prove that the page contains no table.

### 3.2 Use alternate native strategies only as explicit attempts

When independent source evidence gives a reason to investigate a missed or degraded candidate, use a bounded alternate native attempt:

- Use `lines_strict` when borderless rectangle graphics appear to be creating false grid evidence.
- Use `text` when text alignment and spacing provide evidence of a borderless table.
- Use independent horizontal/vertical strategies only when the observed construction differs by dimension.
- Reuse captured drawings through `paths` where appropriate.
- Use `add_lines` or `add_boxes` only when the added geometry is explicitly recorded as derived detection input; never represent it as source drawing evidence.

Do not blindly run every parameter combination, tune tolerances to one fixture, or choose whichever attempt produces the most regular grid. Retain distinct native attempts and their configurations so conflicts remain inspectable.

### 3.3 Layout fusion and refinement

In the original 1.28.2 baseline and current 2.2 API:

- `union=True`: enables the layout+line fusion path; its matching, splitting and append behavior is described below.
- `refine=True`: refines a detected cell grid using page text and background shading; it can split rows/columns that a line grid merged and reconstruct merged cells and header rows.

These are useful, but distinct, candidate-generation paths. In 2.2, `use_layout=True` gates line-based candidates with the layout analyzer; `use_layout=False` deliberately bypasses that gate. `union=True` fuses layout table grids and line candidates: a one-to-one match can replace a layout grid, candidates contained in a layout table can split it, and other candidates are appended. It is not a promise of a monotonic superset or a semantic union of source tables. Preserve the unmodified layout-gated baseline, pure line result, union result, and refined result as separate attempts when source evidence motivates them. A refined result is still an algorithmic interpretation, not original PDF geometry. Do not overwrite the baseline or assume refinement is always more accurate. The seven-page 2.2 run in §9.14 demonstrates both additional candidate recovery and false-positive/over-merge risks.

### 3.4 Establish candidate boundaries

For each native candidate, preserve:

- Native table bounding box.
- Native cell bounding boxes and `None` entries.
- Native row and column counts.
- Native header bounds and whether the header is external.
- The exact detection attempt and configuration that produced it.

Compare the candidate with independent text and drawing observations. Record content outside the candidate bounds, source elements crossing its boundary, overlap with other candidates, and relevant conflicts. Do not automatically expand or shrink a table boundary merely to include nearby text or graphics.

If two attempts produce different boundaries, preserve both and record the geometric differences. Select a boundary only when the evidence and deterministic rule establish one; otherwise retain alternatives.

### 3.5 Outcomes

Use explicit outcomes such as:

- `TABLE_CANDIDATE` — a native detector returned a candidate.
- `BOUNDARY_SUPPORTED` — independent observations support the candidate boundary under a documented rule.
- `BOUNDARY_CONFLICT` — native attempts or source observations disagree.
- `PARTIAL_CANDIDATE` — evidence supports only part of a possible table.
- `NO_TABLE_IDENTIFIED` — attempted native detection returned no candidate; not a claim that no table exists.
- `INSUFFICIENT_EVIDENCE` — available observations cannot establish a boundary.
- `DETECTION_FAILED` / `UNSUPPORTED` — the attempt failed or the required input/capability was unavailable.

Do not collapse no-result, empty-page, unsupported, and failed states.

## 4. Difficult cases and required handling

| Case | Required behavior |
|---|---|
| Fully ruled table | Use native line strategy; retain the native grid and source drawing evidence. |
| Partially ruled table | Preserve the native result and investigate only the unsupported dimension with an alternate strategy. |
| Borderless, text-aligned table | Evaluate native text strategy; do not require visible borders. |
| Borderless rectangle/background graphics | Compare `lines` and `lines_strict`; retain the differing results. |
| Background-color-only table | Record as a known difficult case; do not invent boundaries from fill color alone. |
| Multiple tables on one page | Preserve separate candidates and overlapping/adjacent relationships. |
| Table-like diagram or chart | Do not equate clustered graphics or aligned labels with a table without supporting table evidence. |
| Prose or list aligned in columns | Retain as a possible false positive; alignment alone is not semantic proof. |
| Rasterized/scanned table | Do not claim native table topology from image metadata. OCR and visual evidence may be additional inputs, but their table-structure capability must be established separately. |
| Rotated or clipped table | Preserve the coordinate context and abstain where coordinate interpretation is unresolved. |
| Table near caption or prose | Keep region detection separate from caption association and prose ownership. |
| Table split across pages | Detect page-local candidates; cross-page joining belongs to PD-19. |
| Zero-cell or malformed native candidate | Preserve the returned state and diagnostics; do not assume `bbox` or cell iteration is safe merely because a Table object exists. |

## 5. Invariants

1. Source text, drawings, images, and page observations are immutable.
2. Native detection outputs are preserved with version and configuration.
3. Derived or virtual lines/boxes are never presented as original source graphics.
4. A table bounding box does not establish semantic table membership for every enclosed object.
5. No result from one strategy silently replaces a result from another.
6. No fixture-specific geometry or tolerance becomes a general rule without independent evidence.
7. No table candidate, boundary, or failed attempt silently disappears from the evidence record.

## 6. Validation requirements

Validation must use controlled synthetic documents for isolated construction cases and diverse, independently sourced documents for generalization. Previously encountered examples may supplement validation as regression cases, but must not be its sole evidence.

| Case | Evidence required |
|---|---|
| Ruled table | Candidate and boundary compared with source geometry. |
| Borderless text table | Detection evaluated with text strategy; false-positive rate reported. |
| Partial/missing rules | Boundary completeness and unresolved regions recorded. |
| Background fills | False rows/columns and missed boundaries measured. |
| Multiple adjacent tables | Candidates remain distinct or ambiguity is explicit. |
| Table-like non-table graphics | False-positive behavior measured. |
| Layout union | Baseline and fused candidates compared without discarding either. |
| Grid refinement | Baseline and refined topology compared; changes traceable. |
| Empty/zero-cell candidate | No crash or fabricated bounding box; explicit outcome. |
| Rotated/clipped page | Coordinate handling verified against PD-00. |
| Version differences | Behavior tied to exact PyMuPDF version and configuration. |

Report candidate precision/recall and boundary agreement separately. A visually plausible rectangle or a nonempty result is not sufficient evidence of correctness.

## 7. Resolved design decisions and explicit deferrals

| Question | Decision | Scope |
|---|---|---|
| Which native configurations are required? | Default find_tables() is the sole mandatory baseline. An alternate is permitted only in response to a recorded source-observation hypothesis naming the suspected miss/degradation and the dimension/strategy it targets. No exhaustive matrix or fixture-tuned tolerance search. | Required now |
| How is a table distinguished from aligned non-table content? | Semantic source inventory/adjudication is independent of detector output. Alignment, a framed rectangle, or a regular grid alone is insufficient; evidence must establish tabular relationships among repeated records/fields, not merely spatial columns. | Required now |
| How are raster tables detected? | SD-10 does not promise OCR-based table discovery. Preserve image placement and source identity; if a raster region is suspected to contain a table, report it as an unresolved source region and require a separately authorized OCR/table-structure capability. | Deferred; trigger: an approved raster-table use case |
| When must boundary conflicts remain unresolved? | Whenever any required edge lacks independent source support, multiple plausible edges remain, local orientation is ambiguous, or component membership cannot be supported. Preserve alternatives and request targeted visual adjudication; do not resolve by candidate preference or tolerance. | Required now |

These decisions introduce no additional detector, OCR-based table-discovery workflow, semantic table classifier, or generalized geometry engine.

## 8. Dependencies

PD-00, PD-01, PD-02–PD-04, PD-11, PD-17, PD-18, PD-20–PD-22. SD-10 provides candidate regions and boundary evidence; it does not own topology or cell content.


---

## 9. Adversarial evidence review amendments — 2026-12-06

The following requirements amend and take precedence over any less-specific wording in §§3–6. The evidence basis and per-document findings are recorded in [SD-10 Adversarial Evidence Review](sd-10-adversarial-evidence-review-20261206.md).

### 9.1 Source inventory is independent of native candidates

Before assessing detector recall or candidate precision, establish a source-table inventory from the original page evidence. The inventory must identify:

- each logical source table or structured table-like chart;
- its page-local grid/region components;
- nearby non-table structures likely to trigger native detection (framed panels, prose columns, figures, diagrams, assessment columns);
- source tables that have no corresponding native candidate.

The inventory is an evidence-review/adjudication record, not an instruction to build a separate table detector. Native candidates must be matched to the inventory; they do not define it.

Keep two separate questions:
1. Does the source region represent a table or structured table-like chart?
2. Does a candidate's geometry match the source-supported boundary?

A framed page panel may have an accurately detected rectangle and still be a false positive for semantic table extraction.

### 9.2 Boundary support is edge-specific

For every selected rectangular region, record support for each of its four edges. For a multi-region table/chart, do this for every component.

Permitted source evidence includes:
- vector drawing segments, stroked paths, filled border rectangles, or other explicit source edges;
- text extents and repeated row/column alignment;
- image-placement extents;
- stable spatial grouping and whitespace separation from adjacent content;
- separately recorded title/caption/axis-label relationships.

A native candidate bbox is algorithm output and is not independent edge support. A cell count, extraction string, regular-looking grid, or agreement between derived attempts is not sufficient by itself.

For a ruled edge, record the source drawing geometry and coordinate frame. For a borderless edge, record the repeated alignment and spatial separation that support it. If the observations do not identify a unique edge, retain `INSUFFICIENT_EVIDENCE` or `BOUNDARY_CONFLICT`; do not select an edge by an unvalidated tolerance or by preferring the most regular candidate.

### 9.3 Image placements participate in boundary adjudication

Section 3.4 is amended: compare candidate bounds with independent **text, drawing, and image-placement** observations. Record image placement rectangles that are contained by, intersect, or fall outside each candidate.

Image placement is source evidence even when its image payload is not available or its semantic content has not been interpreted. Do not treat image metadata as proof of cell ownership; PD-12 owns content-to-cell association. It is nevertheless necessary for detecting omitted or crossing source content at a candidate boundary.

### 9.4 Logical structures may contain discontiguous regions

Do not require every logical table/chart to be represented by one enclosing rectangle. A logical source structure may have multiple spatially separated grid components, linked by a source-supported relationship (for example, a main chart and a detached series block).

Represent the logical entity and its region components separately. Do not:
- merge the components into one large rectangle merely because one strategy returns a combined candidate;
- classify the components as unrelated tables merely because the native detector returns separate candidates;
- include titles, axis labels, or intervening whitespace in a data-grid bbox without separate evidence.

Caption/title association remains PD-16. Page layout and spatial organization remain PD-18. Cross-page continuity remains PD-19.

### 9.5 Native attempts have evidence families

Record every attempt as one of:

- `BASELINE` — the default native `find_tables()` attempt.
- `ALTERNATE` — a bounded, source-motivated alternate native strategy.
- `DERIVED` — a result that reuses or transforms existing evidence, including captured `paths`, `union`, `refine`, and virtual `add_lines`/`add_boxes` inputs.
- `PARAMETER_PROBE` — a deliberate parameter experiment with a stated hypothesis and controlled comparison.

An attempt is not an independent source observation merely because it is a separate API call. In particular:
- captured `paths` reuse the same drawing evidence;
- `union` fuses native candidate sources and is not independent source confirmation;
- `refine` transforms a native grid using page evidence and belongs primarily to PD-11 topology adjudication;
- strategy aliases and explicit-default tolerance probes must not be counted as independent votes.

Use the baseline first. Run an alternate only when an observed source construction gives a reason to investigate a specific missed/degraded dimension. Do not run an exhaustive strategy/parameter matrix as the default workflow. Non-default tolerance experiments require an explicit hypothesis and must not be generalized from one fixture.

### 9.6 Review adjudication is distinct from runtime detection outcomes

The existing runtime outcomes (`TABLE_CANDIDATE`, `BOUNDARY_SUPPORTED`, `BOUNDARY_CONFLICT`, `PARTIAL_CANDIDATE`, `NO_TABLE_IDENTIFIED`, `INSUFFICIENT_EVIDENCE`, `DETECTION_FAILED`, and `UNSUPPORTED`) remain attempt/evidence outcomes.

For source-review records, additionally distinguish:
- `SOURCE_TABLE_CONFIRMED`;
- `SOURCE_TABLE_ABSENT`;
- `CANDIDATE_FALSE_POSITIVE`;
- `CANDIDATE_PARTIAL`;
- `CANDIDATE_OVER_MERGED`;
- `SOURCE_TABLE_MISSED`;
- `SOURCE_BOUNDARY_UNRESOLVED`.

These are review dispositions, not native detector outcomes or runtime enumeration values. `NO_TABLE_IDENTIFIED` continues to mean only that a particular native attempt returned no candidate; it never means `SOURCE_TABLE_ABSENT`.

### 9.7 Titles and labels remain separate from data-grid boundaries

A table title, caption, axis label, group label, or explanatory note may be associated with a table/chart while lying outside the data-grid boundary. Record the association separately. Candidate inclusion or exclusion of such text does not by itself establish a correct or incorrect grid boundary.

### 9.8 Visual adjudication is required for unresolved material edges

When structured source observations cannot distinguish competing outer edges or logical grouping, render the original page with `Page.get_pixmap()` and record the visual evidence used. Rendering is a targeted adjudication step; it does not replace or mutate the original text, drawing, and image-placement observations.

### 9.9 Seven-document evidence disposition

The current source-only review provisionally identifies:
- four conventional tables on `a2_p09.pdf`;
- three conventional tables on `a2_p19.pdf`;
- one structured periodic-table chart with two grid components on `t_periodic.pdf`;
- Table C on `t_quantities.pdf`;
- no semantic tables on `e_equations.pdf`, `bigler_p314.pdf`, or `chem_p12.pdf`.

The default attempt misses Tables JJ and KK on `a2_p19.pdf` and Table C on `t_quantities.pdf`. It returns false-positive framed-panel candidates on `e_equations.pdf` and `bigler_p314.pdf`. The `text` strategy returns page-wide candidates on all seven fixtures. Mixed strategies also produce false positives and over-merged candidates.

This inventory remains qualified by the absence of direct page rendering in the review. Table JJ's exact lower/right boundary, Table KK's unruled outer edge, and the periodic chart's full visual grouping remain open until the original PDFs are rendered and adjudicated.


### 9.10 Orientation-aware spatial interpretation

All source observations remain in the immutable page coordinate space defined by PD-00. SD-10 MUST NOT rotate, rewrite, normalize in place, or otherwise mutate source coordinates to make a table appear axis-aligned. A page's /Rotate value and a component's local presentation orientation are different facts and MUST be recorded separately.

For boundary assessment, use a component-local oriented frame when the source construction is rotated relative to page axes:

1. Establish the component's source-space evidence set from relevant text baselines/direction vectors, drawing segments, image-placement transforms, and page transformation context. Do not infer orientation from the native candidate bbox.
2. Determine the dominant local axis from explicit source direction evidence. Use a perpendicular second axis for the other dimension. Resolve axis signs from source progression cues (for example, ordered labels, repeated element sequence, or explicit group/period labels); an unoriented principal axis alone determines an axis but not its semantic direction.
3. Record the local-frame origin and its two unit basis vectors as a transform from local coordinates to the unchanged page coordinate space. Retain the exact source observations used to estimate the frame and an orientation disposition (SUPPORTED, CONFLICT, or INSUFFICIENT_EVIDENCE).
4. Project source observation geometry into the local frame for spatial comparison. Transform all four corners of each source rectangle and retain the resulting polygon; do not transform only two corners and assume an axis-aligned rectangle. Candidate and source edges are compared in the same frame, while original page-space geometry remains authoritative and recoverable.
5. Evaluate edge support against the local frame's two axes. An edge may be visually vertical/horizontal in page coordinates but represent a row/column boundary in the component-local frame. Record both its page-space geometry and its local-frame coordinate/axis.
6. If evidence indicates multiple orientations within one apparent region, split the assessment into source-supported components with separate local frames. If no unique frame or sign can be established, preserve the candidate and mark the affected edge/orientation unresolved; do not guess a 90-degree rotation.

**Periodic-table application.** The t_periodic.pdf source-observation bundle captured with PyMuPDF 1.28.2 reports a portrait page (595.32 × 841.92 points, page rotation 0) and an identity page rotation matrix. Its rawdict contains 529 text lines: 518 have direction vectors approximately (0, -1), ten are (1, 0), and one is approximately (-1, 0). The dominant chart text direction is therefore vertical in page coordinates, not ordinary horizontal (1, 0). Captured drawing geometry describes the main grid in page axes as 18 bands by seven columns and the detached series grid as a separate 14-by-2 component to its right. This is evidence of a chart-local quarter-turn relative to the page, not evidence that the PDF page itself is landscape or rotated. The local-frame transform must reconcile page-space geometry with conventional period/group semantics using printed labels and element sequence. It must not transpose or rewrite source observations, nor assume that page-axis row/column labels are the semantic period/group axes.

For this chart, the solution is one logical chart with two page-space components. Its semantic map is evaluated in the chart-local frame: the seven-period/eighteen-group organization and detached inner-transition series are related by the chart's own labels and element sequence, not by page-axis orientation. The source description is not a geometry oracle; until the original page is rendered and checked, retain the observed page-space geometry and transcription discrepancy as a visual-adjudication item. This closes the design rule for orientation handling without claiming visual qualification of this particular PDF.

### 9.11 Discontiguous logical-region representation

A logical table/chart is not required to have one rectangular page-space bounding box. SD-10 MUST represent the logical entity as a set of one or more page-local region components, each with its own:
- source page identity and immutable page-space polygon/bounds;
- local orientation frame, where required by §9.10;
- per-edge support records for every boundary edge;
- native candidate/attempt references (zero, one, or several);
- component-level boundary disposition and unresolved conflicts.

The logical entity separately retains the evidence-backed association among its components. The association record identifies member components and cites the source observations that establish they belong to one logical table/chart (for example, explicit detached-series labels, matching visual conventions, and element/sequence continuity). Proximity, common page, similar grid dimensions, or a detector's merged candidate is not sufficient. Where the relationship is plausible but not established, keep components as separate unresolved source regions rather than asserting common ownership.

Do not create an enclosing rectangle or polygon spanning intervening whitespace. Such an envelope may be calculated transiently for coarse spatial indexing only if explicitly marked as a derived envelope, never as a source-supported boundary or content-ownership region. Content in the gap is not thereby included.

Component count and membership are boundary/region-ownership facts; row/column/cell topology remains PD-11, cell content ownership remains PD-12, and caption/title/axis-label associations remain PD-16/PD-18. The region-set rule does not authorize SD-10 to infer cell spans, fill missing cells, or decide semantic content.

**Periodic-table application.** Preserve the main element grid and detached lanthanide/actinide grid as two components of one logical chart, with the detached-series relationship supported by its labels and element sequence. Do not merge them into a whitespace-spanning rectangle and do not expose them as unrelated logical tables solely because find_tables() returns two candidates.

### 9.12 Boundary adjudication procedure and acceptance rule

For each logical source table/chart:

1. **Inventory:** identify the source structure independently of native candidates; identify likely non-table lookalikes.
2. **Decompose:** identify page-local region components. A component is a contiguous source-supported grid/region, not a semantic row or cell.
3. **Orient:** establish page coordinate context and, where needed, a component-local frame under §9.10.
4. **Collect attempts:** preserve the baseline and only source-motivated alternate/derived attempts, with provenance class and exact arguments.
5. **Match:** associate native candidates with source components without assuming one-to-one correspondence. Explicitly record missed, partial, and over-merged candidates.
6. **Support edges:** for each component, assess every outer edge independently using source drawing geometry, text/image extents and repeated alignment, stable spatial separation, and/or targeted visual evidence. Record evidence references, source-space geometry, local axis/coordinate, and whether evidence is direct or derived.
7. **Assess coverage/conflicts:** record source text, drawing, and image placements that are contained, intersect, cross, or lie outside the component. Do not treat content inclusion as proof of semantic table membership.
8. **Associate components:** establish logical grouping only from source-supported labels, sequence, conventions, or other explicit relationship evidence.
9. **Disposition:** select a component boundary only when every required outer edge is supported and no unresolved conflict changes the result. Select a logical region set only when component membership and their association are supported.

BOUNDARY_SUPPORTED is assigned per component, not to a whitespace-spanning logical envelope. A logical entity is boundary-supported only when all required components are individually supported and their association is supported. Otherwise preserve supported components and mark only the unresolved component/edge/association unresolved; do not downgrade independent supported evidence or silently promote the whole logical entity.

The minimum evidence record for each edge is: component ID; edge ID and local axis; page-space segment/polygon; local-frame coordinate (if used); evidence type; source-observation references; direct/derived provenance; support disposition; and conflict/abstention reason. BOUNDARY_SUPPORTED is not awarded from a candidate bbox, detector agreement, cell count, extraction text, grid regularity, or an enclosing envelope.

### 9.13 Required vs deferred design scope

**Required now**
- Immutable page-space geometry plus explicit page transformation context.
- Component-local orientation frames when source evidence demonstrates rotated content.
- Per-edge support and abstention.
- Image-placement coverage checks.
- Logical region sets with evidence-backed component association.
- Separate semantic/source inventory, detector candidates, and boundary adjudication.
- Preservation of native attempt provenance and conflicts.

**Extensibility seam**
- The local-frame representation is a small affine basis/origin mapping attached to a region component. It accommodates rotations and other orthogonal orientations without introducing a general-purpose coordinate transformation framework. Use a more general affine/projective model only if an approved source case demonstrates skew, perspective, or non-orthogonal distortion that current PDF coordinate transforms cannot represent.

**Deferred**
- OCR-based raster-table detection and semantic reconstruction.
- Generalized arbitrary-shape table boundaries beyond source-supported region polygons.
- Automatic semantic inference of chart coordinates where labels/sequence do not establish the mapping.
- Cross-page logical region grouping (PD-19).
- Any custom detector or generalized geometry engine.


### 9.14 PyMuPDF 2.2 focused-run findings — 2026-12-06

Seven focused artifacts were captured with PyMuPDF 2.2 / MuPDF 1.28.6, Python 3.13.15, on macOS 27.2.1 arm64. Each artifact contains one selected page, six find_tables() attempts (default layout-gated, explicit layout-enabled lines, pure lines, pure lines + refine, layout+line union, and union + refine), Document.to_json() and Document.to_markdown(page_chunks=True) outputs. OCR was disabled. All 42 table attempts and both layout serializers per page completed successfully. The matched 1.28.2 comparison is recorded in §9.15; these seven pages are not a universal recall/precision measurement.

| Fixture | Layout-gated `find_tables` | Pure lines (`use_layout=False`) | `union=True` | Material observation |
|---|---:|---:|---:|---|
| `a2_p09` | 2 | 4 | 4 | Layout-gated detection returns the Table O and P candidates. Pure lines and union also return the Table M and N candidates. `to_json()` classifies the upper region as `picture` and combines N/O into one 8×7 layout table; the line-based outputs split M/N/O/P into separate candidates. `to_markdown()` page boxes classify three regions as tables. These projections disagree and must not be treated as adjudication. |
| `a2_p19` | 1 | 1 | 1 | Layout-gated detection produces one page-spanning 51×13 candidate over the JJ/KK/LL area; `to_json()` produces one 52×8 table box over the same broad area. Pure lines and union instead return only the lower-right Table LL candidate (10×2). The run does not establish separate supported boundaries for JJ and KK and demonstrates substantial over-merge/miss behavior. |
| `bigler_p314` | 0 | 1 | 1 | Layout analysis classifies formula, text and picture regions and layout-gated detection returns no table. Pure lines and union produce a page-wide 1×2 candidate containing prose/formula content: a false positive. `to_markdown()` also labels a page box `table` where `to_json()` labels the corresponding region `formula`. |
| `chem_p12` | 0 | 0 | 0 | Layout output is composed of text, picture, section-header and list-item boxes; no table candidate is returned by any attempt. This is a useful negative control, not proof that all infographic/table hybrids are recognized. |
| `e_equations` | 0 | 1 | 1 | `to_json()` classifies the large region as `formula`; layout-gated detection returns no table. Pure lines and union produce a page-wide 1×2 candidate spanning formula content: a false positive. `to_markdown()` labels a page box `table`, again disagreeing with `to_json()`. |
| `t_periodic` | 1 | 2 | 2 | Layout-gated detection returns the main 18×7 grid but misses the detached 14×2 component. Pure lines and union return both components. `to_json()` represents the main region as an 18×2 table, not the 18×7 grid returned by `find_tables()`. This reinforces the SD-10 region-set and orientation-local-frame rules; no whitespace-spanning envelope is justified. |
| `t_quantities` | 1 | 0 | 0 | Layout-gated detection returns a 39×8 candidate; `to_json()` describes the table as 40×5. Pure lines and union return no table. Layout analysis therefore contributes candidate coverage that pure line detection misses, while the competing dimensions require topology adjudication. |

Across these seven pages, the default/layout-enabled attempts returned five candidates in total, versus nine from pure lines and nine from union. These totals are candidate counts only; they are not precision/recall scores. In this focused run, union=True returned the same candidate count, bounds, and row/column dimensions as pure lines on all seven pages. It did not add or split a candidate on these fixtures. The flattened Table.cells ordering differs between union and pure-line results on A2 page 9, A2 page 19, and the periodic chart; this is a projection-order difference, not evidence of additional table candidates or independent confirmation.

**Refinement is materially non-neutral.** In both the 1.28.2 and 2.2 pure-line artifacts, refine=True changes A2 page 9's Table N from 4×3 to 14×6, A2 page 19's Table LL from 10×2 to 23×3, and the periodic components from 18×7 + 14×2 to 19×14 + 20×4. The periodic refined extraction contains damaged element strings (for example, Er rbium and Fm rmium) in both versions. Preserve pre-refine and post-refine structures and independently verify cell geometry and content; refinement must never be accepted solely because it creates a denser grid.

**Layout serializers are separate derived views.** `Document.to_json()` exposes page boxes with unrounded floating-point coordinates and type-specific data such as table cells/extraction, text lines/spans and classes including `text`, `picture`, `table`, `formula`, `list-item`, headers and footers. `Document.to_markdown(page_chunks=True)` returns Markdown text plus page boxes whose `bbox` is rounded and whose `pos` indexes the corresponding substring in that page's Markdown. In the observed artifacts, the two serializers disagree on region classification (notably A2 page 9, Bigler and equations). Preserve both outputs with their own API/configuration provenance; do not reconcile by majority vote or treat their classifications as source semantics.

**SD-10 consequences:**
- Maintain an independent source-region inventory before comparing any 2.2 candidate. Candidate count changes do not establish source completeness.
- Treat `use_layout=True`, `use_layout=False`, `union=True`, and `refine=True` as distinct algorithmic hypotheses. The default 2.2 result is layout-gated; it is not equivalent to the old assumption of a purely native line detector.
- Compare candidate geometry, topology and extracted content to source text/drawing/image placements. A candidate may miss a component, merge unrelated tables, or classify a formula/picture as a table.
- Retain `to_json()` and `to_markdown()` as separately versioned layout projections. Their page classes and table grids are useful to locate disagreements, not to decide boundaries.
- For the periodic chart, keep the 18×7 main grid and 14×2 detached component as separate page-local regions; the 2.2 candidate outputs do not establish the logical association or the component-local semantic orientation.
- For A2 page 19, keep JJ, KK and LL as separate source-inventory entries pending visual adjudication. The 2.2 page-spanning candidate is an over-merge hypothesis, not evidence that they are one table.
- Preserve pre-refine topology as well as every refined variant. Refinement can alter row/column counts sharply and can degrade text grouping.

**Qualification boundary:** the matched version comparison in §9.15 establishes the behavior of the captured common attempts on these seven pages only. It does not establish corpus-wide capability, visual boundary closure, correct content-to-cell ownership, or performance. Table JJ/KK, the periodic chart's local-frame interpretation, and all material outer-edge disputes remain open pending direct visual adjudication.


### 9.15 Matched PyMuPDF 1.28.2 and 2.2 comparison — 2026-12-06

The earlier 1.28.2 artifacts contain the full documented-argument exploration; the 2.2 artifacts contain a focused comparison. They are not identical probe matrices, so only shared attempts are compared.

**Capture comparability**
- Both captures cover the same seven one-page source PDFs, with the same source filenames and the same page rectangles, page rotation values, and captured text/word/drawing/image counts.
- Both were captured with Python 3.13.15 on macOS 27.2.1 arm64.
- The earlier capture reports PyMuPDF 1.28.2 / MuPDF 1.28.2 and 57 attempts per page (49 succeeded; eight were skipped because caller-supplied explicit coordinates were not provided). It includes strategy aliases, independent vertical/horizontal strategy combinations, documented-default tolerance probes, and drawing-path reuse.
- The focused capture reports PyMuPDF 2.2 / MuPDF 1.28.6 and six attempts per page: default layout-gated, explicit layout-enabled lines, pure lines, pure lines + refine, layout/line union, and union + refine. It additionally captures Document.to_json() and Document.to_markdown(page_chunks=True) with OCR disabled. It does not run the full text/strict/mixed-strategy/tolerance/path-reuse matrix.
- All seven pages report page rotation 0. The periodic chart is a component-local orientation case, not a page-rotation test. No conclusion about non-zero /Rotate, crop-box transforms, skew, or arbitrary rotated tables is qualified by these seven pages.

| Source fixture | Independent source inventory | 1.28.2 default | 2.2 default (use_layout=True) | 2.2 pure lines (use_layout=False) |
|---|---|---:|---:|---:|
| a2_p09 | Four conventional tables M, N, O, P | Four candidates | Two candidates: O and P | Four candidates: M, N, O, P |
| a2_p19 | Three conventional tables JJ, KK, LL | One candidate: LL (10×2) | One broad page-spanning candidate (51×13), over-merging the JJ/KK/LL area | One candidate: LL (10×2) |
| bigler_p314 | No semantic table | One framed-panel false positive (1×2) | No candidate | Same framed-panel false positive (1×2) |
| chem_p12 | No semantic table | No candidate | No candidate | No candidate |
| e_equations | No semantic table | One framed-panel false positive (1×2) | No candidate | Same framed-panel false positive (1×2) |
| t_periodic | One logical chart with two page-local grid components | Two candidates: 18×7 and 14×2 | One candidate: main 18×7 grid; detached component missed | Two candidates: 18×7 and 14×2 |
| t_quantities | Table C, described as a five-column table | No candidate | One candidate (39×8) | No candidate |
| **Total native candidates** | Inventory is not a candidate count | **9** | **5** | **9** |

The source inventory is based on independent human-readable descriptions and remains provisional where the original page image has not been visually adjudicated. Candidate totals are not precision/recall scores. A2 page 19's 2.2 default candidate is one broad result, not three supported table boundaries; t_quantities' 39×8 result does not establish the five-column source topology.

**Matched pure-line equivalence is exact for the captured materialized outputs.** For every one of the seven pages, the 1.28.2 default result and the 2.2 strategy=lines, use_layout=False result match across all materialized table fields: bbox, row_count, col_count, cells, rows, header, extract, to_markdown, placements, header_rows, section_rows, and to_html. The 1.28.2 explicit use_layout=True and use_layout=False attempts also match its default result on all seven pages. This is a fixture-bounded observation, not a compatibility guarantee.

**The 2.2 default is the material behavior change.** Its layout-gated default suppresses the Bigler and equations framed-panel false positives, but also misses Tables M/N on A2 page 9 and the detached periodic-table component, and it produces an over-merged page-spanning candidate on A2 page 19. It does identify a candidate for Table C on t_quantities, which the line-based attempts miss. Therefore the 2.2 default is neither a universal improvement nor a safe replacement for retaining the pure-line result. Preserve both as distinct attempts when the source evidence motivates comparison.

**Union does not provide an independent vote in this sample.** In 1.28.2, union=True preserves the default candidate count, bounds, and row/column dimensions on all seven pages. In 2.2, union preserves the pure-line candidate count, bounds, and row/column dimensions on all seven pages. In both captures, the flattened Table.cells sequence changes for some pages even when the row-oriented topology does not. Relative to the layout-gated default, union can therefore expose components that the default misses; relative to the pure-line result in this matched sample, it does not add candidates or change candidate bounds/dimensions. Treat union as a derived attempt and preserve each returned projection; do not count it as independent source confirmation.

**Refinement is available in both versions and produces the same captured pure-line topology.** The 1.28.2 and 2.2 refined results match across the materialized fields listed above. The observed changes are:
- A2 page 9, Table N: 4×3 becomes 14×6.
- A2 page 19, Table LL: 10×2 becomes 23×3.
- Periodic chart: 18×7 + 14×2 becomes 19×14 + 20×4.
- The periodic refined extraction contains Er rbium and Fm rmium in both versions; the defect is not specific to the 2.2 focused capture.

The full 1.28.2 matrix adds useful negative evidence but does not authorize exhaustive probing as a normal procedure. Its text strategy returns a single page-wide candidate on all seven pages. On A2 page 19, vertical_strategy=text, horizontal_strategy=lines returns two broad candidates, not the three independently described tables JJ, KK, and LL. On t_quantities, that mixed strategy returns a 42×5 candidate, a plausible alternate topology because the source description identifies five columns; it is not accepted without edge and cell-boundary adjudication. The 2.2 focused capture did not run these mixed strategies, so no 2.2 equivalence claim is made for them.

**Release-note constraints.** PyMuPDF 1.28.2 introduced use_layout, union, and refine. PyMuPDF 2.2 records fixes for a phantom row from an opaque white fill/stroke rectangle under lines_strict (#5175), decimal-point corruption in Table.extract() from a 2.0 regression (#5198), and mutation of Table.header.names by Table.to_pandas() (#5241) ([2.2 change log](https://pymupdf.readthedocs.io/en/latest/changes.html)). The focused 2.2 artifacts do not exercise lines_strict or to_pandas(). The common pure-line extraction outputs match 1.28.2 on these seven pages, so the decimal-point fix is not independently demonstrated by this comparison. Keep these release-note cases as targeted regression requirements; do not report them as verified by the present artifacts.

**Design decision:** the mandatory baseline is the default find_tables() call for the selected runtime, recorded with its exact version and arguments. A pure-line attempt, layout/line union, text/mixed strategy, or refinement is a separate hypothesis and is permitted only when an independent source observation identifies the suspected miss or degradation. Never silently substitute a result from another version or strategy. For each source component, preserve the candidate alternatives and let the edge/topology evidence rules—not candidate count, regularity, or version recency—determine disposition.


### 9.16 Adversarial review — learning-material fidelity and decision closure (2026-12-07)

This design serves a learning platform that reconstructs students' source study material. The acceptance objective is that the student's original instructional content and its relationships remain available and understandable—not that the PDF be treated as a commercial record or that every visual detail be converted into a new semantic model. Keep the following distinction explicit:

- **Required source fidelity:** preserve the source observations and their original locations; identify the table/chart regions and components; preserve the boundaries needed to keep instructional content, labels, examples, equations, diagrams, and adjacent explanations associated correctly; retain uncertainty where a boundary or relationship is not established.
- **Student-facing reconstruction:** present the source-supported logical structure and reading relationships without silently dropping, moving, duplicating, or inventing material. Titles, captions, notes, axis labels, detached series, and explanatory text may be essential to understanding even when outside the data-grid boundary.
- **Not required:** create a universal semantic table classifier, reconstruct every decorative mark, or build a generalized geometric/audit framework. Capture and preserve source evidence already available; add interpretation only where a demonstrated learning-material case needs it.

**Review finding SD10-R1 — candidate/union evidence wording.** The matched comparison establishes that 2.2 union has the same candidate count, bounds, and row/column dimensions as the 2.2 pure-line attempt across the seven fixtures. It can differ from the layout-gated default and its flattened Table.cells projection can differ from pure lines. The distinction is now stated explicitly above; union is not an additional independent vote.

**Review finding SD10-R2 — boundary versus instructional context.** A grid boundary must not be expanded merely to absorb a nearby caption or note, but the student-facing reconstruction must not lose the association. Keep the grid boundary and title/caption/label/explanatory relationships separate, with source references. This is already within PD-16/PD-18 ownership and is required when that relationship is needed to understand the table/chart.

**Review finding SD10-R3 — qualification limits.** The seven-page comparison does not qualify non-zero page rotation, non-zero MediaBox origins, crop-box offsets, skew, or all local orientations. The local-frame design is specified, but source-specific visual adjudication remains outstanding for the named cases in §9.9 and the periodic chart. Do not describe the design rule as empirical qualification. The relevant fixtures and independent visual expectations must be added to the later qualification set; no new detector or geometry engine is authorized.

**Disposition:** SD-10 design rules are complete for source inventory, candidate comparison, per-edge support, component-local orientation, discontiguous region sets, and explicit abstention. Visual adjudication and implementation qualification remain open and are not design-completion blockers. No production implementation is authorized by this review.

## 10. Change history

- **2026-12-05:** Initial proposed SD-10 design; native capability inventory and boundary-evidence responsibilities defined.
- **2026-12-06:** Amended after the seven-document adversarial evidence review. Added independent source inventory, per-edge support, image-placement comparison, discontiguous logical-region handling, attempt-family provenance, review-only adjudication labels, caption/grid separation, and required visual abstention for unresolved edges.
- **2026-12-06:** Completed the solution rules for component-local orientation, page-space immutability, region-set ownership, per-component boundary support, and the bounded adjudication procedure. Periodic-chart orientation is specified as a local-frame mapping; direct visual qualification remains outstanding. No production implementation authorized.
- **2026-12-06:** Added matched 1.28.2/2.2 evidence (§9.15), corrected the union interpretation, established exact pure-line and refined-output equivalence across the seven captured pages, and documented the 2.2 layout-gated default's precision/recall trade-offs. Visual boundary qualification remains open.

- **2026-12-07:** Adversarial review clarified the 2.2 union-versus-pure-line comparison, reinforced separation of grid boundaries from instructional context, and recorded the remaining visual/coordinate qualification limits in the learning-material fidelity context.
