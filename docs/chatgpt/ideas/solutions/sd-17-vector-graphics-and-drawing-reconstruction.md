# SD-17 — Vector Graphics and Drawing Reconstruction

> **Solution Design — 2026-12-06**
>
> Preserve and reconstruct the observable vector drawing primitives and their paint attributes, sequence, clipping, and grouping context. Treat vector paths as source evidence, not as self-describing semantic objects; distinguish painted paths from clipping/group records and from other paint operations such as shading.

## Design status

| Field | Value |
|---|---|
| Parent Problem Definition | PD-17 — Vector Graphics and Drawing Reconstruction |
| Group | Image and Figure Reconstruction (PD-13–PD-17) |
| Status | Solution design complete for path/primitive preservation, paint attributes, clipping/group context, paint-order corroboration, and explicit coverage gaps; M1-C C3 capture-only preservation is authored, while source-specific visual adjudication and full SD-17 implementation qualification remain open |
| Evidence baseline | PyMuPDF 2.2; MuPDF 1.28.6; seven independent test pages |
| Implementation | M1-C C3 authors profile-v6 capture of extended drawings and layered bbox-log events, plus neutral P2-backed clip/group observations. C4 authors page-wide, P2-backed positive-area paint-order overlap candidates. Owner validation and visual adjudication remain pending. Vector reconstruction, compositing evaluation and semantic classification are not implemented |

## 1. Problem context and evidence boundary

PDF pages frequently express diagrams, charts, tables, borders, connectors, mathematical marks, and decorative elements as vector drawing operations. These operations are not necessarily exposed as one object per visible shape. A single drawing record can contain multiple path items; a path can contain lines, curves, rectangles, or quadrilaterals; and extended drawing output also contains clipping and group records that constrain how content is painted.

The problem is to preserve and reconstruct the vector structures that PyMuPDF exposes, including their geometry, paint attributes, ordering, and display context. The result must remain faithful to the original observations and must not assign semantic purpose to a primitive without supporting context.

**A drawing record is not necessarily a visible semantic component.** Conversely, not every visible vector-like paint operation is represented by a `get_drawings()` path. The supplied chemistry fixture demonstrates shading events in the paint log that do not appear as fill/stroke drawing records.

### 1.1 Evidence roles

Keep these claims separate:

1. **Original drawing observations:** path records and their ordered path items, bboxes, paint attributes, sequence numbers, layers, and extended context.
2. **Extended structural observations:** clipping paths and transparency groups that constrain the appearance of other drawing or page content.
3. **Paint-log observations:** ordered paint events, including fill-path, stroke-path, fill-shade, fill-image, and fill-text events where present.
4. **Derived geometric interpretation:** normalized or grouped primitive geometry, connectivity, enclosure, and candidate relationships.
5. **Semantic assessment:** whether a primitive functions as a border, connector, arrow, symbol, chart grid, mathematical mark, or decorative element. This requires independent context and is not established by geometry alone.
6. **Visual adjudication:** comparison with the original PDF or a targeted rendering to confirm that the derived path representation preserves visible appearance.

A path's bbox is not its full geometry. A fill color is not proof that the path is a background. A line segment is not automatically a connector. A clipping path is not a painted shape.

### 1.2 Ownership boundaries

- **PD-00:** page identity, coordinate systems, page rotation, and transformations.
- **PD-10–PD-12:** table boundaries, topology, and cell content. Table rules and borders remain table-owned when they contribute to a table.
- **PD-13 / SD-13:** image/figure region candidates and source component inventory.
- **PD-14 / SD-14:** image payload and source representation.
- **PD-15 / SD-15:** composition of vector, image, and text components within a figure.
- **PD-16 / SD-16:** label, leader-line, caption, and prose-reference relationships.
- **PD-17 / SD-17:** vector drawing observations, primitive geometry, paint attributes, and vector reconstruction.
- **PD-18:** page-level spatial organization and layout.
- **PD-05–PD-09:** mathematical structures that may use vector bars, radicals, delimiters, or other drawing marks.
- **PD-20–PD-22:** ambiguity, provenance, and completeness.

SD-17 preserves and reconstructs vector evidence. It does not independently decide whether a path is a table border, figure component, mathematical operator, connector, or page decoration. Those roles are established by the owning structural problem using the vector evidence.

## 2. PyMuPDF 2.2 drawing and paint APIs

The supplied artifacts report PyMuPDF **2.2** and MuPDF **1.28.6**. `Page.get_drawings(extended=True)` was available with signature `(extended: bool = False) -> list`. The returned records expose the following shapes:

| Record type | Observed fields | Interpretation boundary |
|---|---|---|
| Painted fill path (`type="f"`) | `items`, `rect`, `fill`, `fill_opacity`, `even_odd`, `seqno`, `layer`, `level`, and path closure/context fields. | Fill style is a source paint attribute; it does not identify the semantic role of the filled area. |
| Painted stroke path (`type="s"`) | `items`, `rect`, `color`, `width`, `lineCap`, `lineJoin`, `dashes`, `stroke_opacity`, `seqno`, `layer`, and closure/context fields. | Stroke appearance and path geometry are preserved independently from any connector/outline interpretation. |
| Combined fill/stroke path | Where returned, preserve both fill and stroke attributes and the exact record type. | Do not infer that a fill/stroke path is two independent source objects. |
| Clip record (`type="clip"`) | Clipping path `items`, `scissor`, `even_odd`, `closePath`, `level`, and `layer`. | A clip constrains painting; it is not itself a visible painted primitive. |
| Group record (`type="group"`) | Group `rect`, `isolated`, `knockout`, `blendmode`, `opacity`, `level`, and `layer`. | A group defines compositing context; it is not a drawing path. |

The observed path-item codes in the supplied records are:

| Item code | Geometry exposed | Required preservation |
|---|---|---|
| `l` | Line segment endpoints. | Both endpoints and their order. |
| `c` | Cubic Bézier control/end points. | All control points and endpoint order; do not replace with a straight line. |
| `re` | Rectangle and orientation value. | Exact rectangle coordinates and orientation. |
| `qu` | Quadrilateral geometry. | All four corners and their order. |

The artifacts also record `Page.get_bboxlog(layers=True)`, which exposes a paint-order log with event types and bboxes. The log includes `fill-path`, `stroke-path`, `fill-shade`, `fill-image`, and `fill-text` events in the supplied pages. This is an independent paint-event view, not a substitute for the detailed path geometry.

### 2.1 Observed behavior across the seven pages

The counts below distinguish extended drawing records from painted path records and bbox-log events:

| Fixture | Extended drawing records | Extended record types | Painted path events in bbox log | Other relevant paint events |
|---|---:|---|---:|---|
| `a2_p09.pdf` | 1,021 | 554 clip, 458 fill, 8 stroke, 1 group | 458 fill-path; 8 stroke-path | 559 fill-text; 31 fill-image |
| `a2_p19.pdf` | 2,061 | 1,401 clip, 589 fill, 71 stroke | 589 fill-path; 71 stroke-path | 1,122 fill-text |
| `bigler_p314.pdf` | 176 | 162 clip, 6 fill, 7 stroke, 1 group | 6 fill-path; 7 stroke-path | 210 fill-text; 17 fill-image |
| `chem_p12.pdf` | 1,315 | 71 clip, 1,234 fill, 10 stroke | 1,234 fill-path; 10 stroke-path | 23 fill-text; 9 fill-image; 2 fill-shade |
| `e_equations.pdf` | 209 | 184 clip, 11 fill, 13 stroke, 1 group | 11 fill-path; 13 stroke-path | 268 fill-text; 17 fill-image |
| `t_periodic.pdf` | 549 | 419 clip, 71 fill, 59 stroke | 71 fill-path; 59 stroke-path | 545 fill-text |
| `t_quantities.pdf` | 1,225 | 668 clip, 513 fill, 43 stroke, 1 group | 513 fill-path; 43 stroke-path | 564 fill-text; 16 fill-image |

For these seven pages, the count of `fill` and `stroke` drawing records matches the corresponding `fill-path` and `stroke-path` paint-log counts. This is useful corroboration for the investigated fixtures, not a universal guarantee for all PDFs or every paint operation.

The number of extended records is much larger than the number of painted paths on several pages because clipping and group context are included. In `t_periodic.pdf`, for example, 419 of 549 records are clipping paths. Raw record count must not be interpreted as the number of visible vector objects.

### 2.2 Path-item evidence from the fixtures

- `a2_p09.pdf`: 978 rectangle items and 144 line items.
- `a2_p19.pdf`: 1,952 rectangle items and 223 line items.
- `bigler_p314.pdf`: 163 rectangle items and 27 line items.
- `chem_p12.pdf`: 53 rectangle items, 2,124 line items, and 3,342 cubic Bézier items.
- `e_equations.pdf`: 178 rectangle items and 90 line items.
- `t_periodic.pdf`: 28 rectangle items, one quadrilateral item, and 1,903 line items.
- `t_quantities.pdf`: 1,136 rectangle items and 223 line items.

These are path-item totals, not semantic-object counts. One drawing path may contain many items, and multiple items may jointly form one visible shape or border.

## 3. Vector reconstruction solution

### 3.1 Preserve the complete drawing record

For every drawing record, preserve:

- record type;
- original ordered `items` list and all point/rectangle/quad coordinates;
- record bbox;
- fill color and fill opacity;
- stroke color and stroke opacity;
- stroke width, line caps, line joins, and dash pattern;
- path closure and fill-rule information;
- sequence number and layer;
- extended nesting level and any clip/group context.

Do not replace the original path-item sequence with a simplified polyline or inferred shape. Any derived geometric projection remains separate and traceable to the original record.

### 3.2 Preserve primitive geometry and item order

Interpret each path item according to its returned geometry:

- line segments retain both endpoints and their order;
- cubic Bézier segments retain all control points and endpoints;
- rectangles retain their exact coordinates and orientation;
- quadrilaterals retain all four vertices and their order.

A drawing record may contain multiple items of different types. Preserve their order as one source path. Do not split the path into unrelated objects unless an independently supported structural boundary exists.

Do not convert curves to straight segments, merge adjacent lines, normalize path direction, or close an open path as a source fact. Any geometric simplification must be a derived view with its own parameters and fidelity evidence.

### 3.3 Preserve fill and stroke appearance

Fill and stroke are distinct paint properties. Retain their colors, opacity, width, line caps, joins, dash patterns, and fill rule.

The following distinctions matter:

- fill-only, stroke-only, and combined fill/stroke paths;
- open and closed paths;
- even-odd and nonzero fill rules where exposed;
- transparent or partially opaque paint;
- dashed and solid strokes;
- cap/join differences that affect line endpoints and corners;
- rectangle/quad orientation.

Do not infer semantic meaning from color or style alone. A red filled path may be a diagram component, a highlight, a background, or page decoration.

### 3.4 Preserve clipping and transparency-group context

For extended drawing output, preserve clipping paths and group records separately from painted path records.

A clip record defines a region through which subsequent content is visible. Its `scissor`, path items, fill rule, closure, nesting level, and layer can materially change the rendered appearance of a path. A group record may establish isolation, knockout behavior, blend mode, opacity, and extent.

Do not count clips or groups as painted drawing primitives. Do not discard them merely because they are not painted paths. Where a path's visible extent depends on clipping or group compositing, retain the context needed to explain the difference between its geometric path bbox and visible painted appearance.

### 3.5 Reconcile path records with the paint log

Use `Page.get_bboxlog(layers=True)` as an independent sequence of page paint events. Correlate fill/stroke path events with drawing records using available sequence, bbox, layer, and ordering evidence.

The seven supplied fixtures show matching counts between fill/stroke path records and corresponding bbox-log events. Preserve this as a regression expectation for these exact inputs, not as an unconditional contract for every document.

The paint log also exposes operations that are not represented as ordinary drawing paths. The chemistry fixture has two `fill-shade` events. These events must remain in the page paint inventory as non-path graphical observations; SD-17 must not report vector coverage as complete merely because every `get_drawings()` path has been accounted for.

Image and text paint events are retained as independent modalities. Do not reconstruct image/text content from path geometry or count those events as vector paths.

### 3.6 Preserve coordinate context

All drawing bboxes and path coordinates remain in the page coordinate frame returned by PyMuPDF. Preserve the PD-00 page geometry, rotation, transformation matrices, and local component frames.

When comparing a path with a rotated page view, image placement, text baseline, or locally oriented figure, first establish a common comparison frame. Keep original coordinates immutable. Do not infer path orientation from its axis-aligned bbox alone.

### 3.7 Support structural consumers without taking ownership

Vector observations may contribute to:

- table borders, row/column rules, and cell boundaries;
- figure outlines, arrows, connectors, and internal shapes;
- mathematical fraction bars, radicals, delimiters, and notation marks;
- chart axes, gridlines, tick marks, and plot boundaries;
- page frames, separators, and decorative layout.

The owning problem determines the role. SD-17 supplies source-backed geometry and paint evidence and preserves the links to the original observations. A single path may be relevant to more than one candidate interpretation; do not duplicate or reclassify its source identity.

### 3.8 Adjudicate derived vector interpretations

A derived vector interpretation can be:

| Disposition | Meaning |
|---|---|
| **SUPPORTED_GEOMETRY** | The path geometry and paint properties are faithfully preserved and corroborated by available page observations. |
| **PARTIALLY_SUPPORTED_GEOMETRY** | Some path/context facts are available, but one or more paint operations or relationships remain unavailable or ambiguous. |
| **UNRESOLVED_GEOMETRY** | The source observations do not establish a reliable geometric interpretation or the relevant operation is not represented by the captured path API. |

This disposition concerns the fidelity of the geometric reconstruction, not the semantic role of the path.

## 4. Difficult cases and required handling

| Case | Required handling |
|---|---|
| Path contains many items | Preserve the original ordered item sequence; do not equate item count with object count. |
| Multiple item types in one path | Retain one source path with all item types and order. |
| Cubic Bézier curve | Preserve all control points; do not flatten as source geometry. |
| Rectangle or quadrilateral orientation | Preserve exact coordinates and orientation. |
| Open path | Retain open/closed state; do not close it to create a plausible shape. |
| Fill and stroke both present | Preserve both paint channels and their independent properties. |
| Even-odd fill rule | Preserve the fill rule; do not infer filled area from bbox alone. |
| Dashed stroke | Preserve dash pattern, phase, cap, join, and width. |
| Transparency | Preserve opacity and group context; do not flatten alpha into a guessed background. |
| Clip path | Preserve clip geometry and nesting; do not count it as a painted component. |
| Transparency group | Preserve isolated/knockout/blend/opacity facts; do not treat it as a path. |
| Fill-shade event | Retain as a distinct paint event; do not claim `get_drawings()` covers it. |
| Path partially clipped | Preserve original path bbox and clip context separately from visible rendered extent. |
| Large vector chart | Preserve path and text observations; do not use raw path count as a figure/table detector. |
| Table grid/border | Preserve path evidence while retaining SD-10/SD-11 table ownership. |
| Mathematical mark | Preserve path geometry for PD-05–PD-09; do not infer mathematical role from shape alone. |
| Text outlined as paths | Preserve vector paths; do not fabricate character identity or Unicode text. |
| Duplicate-looking paths | Preserve each source path and sequence; do not deduplicate by bbox or visual similarity. |
| Layered/overlapping paths | Preserve sequence, layer, and group context; visual order is not semantic order. |
| Unsupported paint operator | Preserve bbox-log or other available observation and mark path reconstruction incomplete. |
| Page rotation/local transform | Preserve source coordinate frame and transform separately; do not mutate geometry. |

## 5. Source-grounded vector examples

### 5.1 Chemistry model page — `chem_p12.pdf`

The page has 1,234 fill paths, ten stroke paths, 71 clip records, and two `fill-shade` paint events. Its path-item inventory includes 3,342 cubic Bézier items and 2,124 line items.

This fixture demonstrates both high path complexity and a paint operation outside the ordinary fill/stroke path inventory. A vector reconstruction that reports all graphical content captured solely because all 1,244 fill/stroke paths were represented would be incomplete; the two shading events must remain visible in the paint inventory.

### 5.2 Periodic table — `t_periodic.pdf`

The page has 71 fill paths, 59 stroke paths, 419 clip records, and 545 text paint events. Its drawing items include 1,903 line segments, 28 rectangles, and one quadrilateral.

The chart's spatial structure is built from a combination of text and vector marks. Its stepped shape, cell boundaries, detached series, and labels depend on preserving geometry and layout relationships. The chart is not a raster image, and its path count alone does not identify semantic cells or elements.

### 5.3 Electricity reference pages — `a2_p09.pdf` and `a2_p19.pdf`

The two pages contain 458/589 fill paths and 8/71 stroke paths respectively, in addition to hundreds of clipping records. The source descriptions include graphical circuit symbols and multiple table structures.

This evidence reinforces the need to keep vector source observations separate from table topology and cell content. A path can be a circuit symbol, a table border, a decorative frame, or another mark; SD-10–SD-12 and SD-15 determine the owning structure.

### 5.4 Worked free-body diagram — `bigler_p314.pdf`

The page has six fill paths, seven stroke paths, 162 clip records, and seventeen image occurrences. The source description identifies a free-body diagram with opposing pulls and labels.

The small number of painted paths relative to clipping records illustrates why extended record totals are not primitive counts. Path geometry and image/text observations must be composed by SD-15, while the force-label and component relationships are associated under SD-16.

## 6. Invariants

1. Every drawing record and path item retains its original identity, order, geometry, and provenance.
2. Path-item coordinates and order are not rewritten by simplification or normalization.
3. Fill and stroke properties remain distinct and complete.
4. Path closure, fill rule, opacity, width, line caps, line joins, and dash pattern are preserved where exposed.
5. Clip and group records remain separate from painted path records and are retained when they affect appearance.
6. Paint-log events outside ordinary drawing paths, including fill-shade, remain visible in the evidence inventory.
7. Drawing-record count, path-item count, and visible paint-event count are separate quantities.
8. Bboxes are not treated as a substitute for path geometry or visible clipped extent.
9. Sequence number and layer are preserved; neither is silently converted into semantic reading order.
10. No semantic role is assigned from shape, color, position, or path count alone.
11. Table, figure, mathematical, and page-layout ownership remain with their respective problem definitions.
12. Unsupported or unavailable vector operations remain explicit and prevent false completeness.
13. Original page-space coordinates and transformations remain immutable.
14. Derived geometric simplifications remain separate from the source path observations and require fidelity evidence.

## 7. Validation requirements

Validation must establish geometric fidelity, paint fidelity, clipping/group preservation, and coverage of non-path paint operations. It must compare structured drawing observations with the original PDF and independent visual rendering.

| Case | Required evidence |
|---|---|
| Line segment | Endpoints, orientation, and bbox match the source. |
| Cubic curve | All control points and endpoints are preserved; rendered curve agrees with source. |
| Rectangle/quad | Coordinates, vertex order, and orientation are preserved. |
| Mixed path | Item type and order remain unchanged across serialization/reload. |
| Fill-only/stroke-only/combined | Paint channels and style attributes match the source. |
| Dash/cap/join | Stroke appearance is preserved at line ends, corners, and dash intervals. |
| Even-odd fill | Resulting visible filled area matches source including holes. |
| Clip path | Clipped appearance and source clip geometry remain consistent. |
| Transparency group | Isolation, knockout, blend mode, opacity, and composited appearance are preserved. |
| Shading | Fill-shade operations are accounted for even though they are not ordinary drawing paths. |
| Path sequence | Drawing sequence and corresponding paint order remain traceable. |
| Layered content | Layer identity and visible compositing remain consistent. |
| Dense chart/table | Paths are preserved without false semantic classification or lost structural relationships. |
| Mathematical vector marks | Source geometry is retained and mathematical interpretation remains with PD-05–PD-09. |
| Outlined text | Path evidence is preserved without invented character identity. |
| Unsupported operation | Coverage is explicitly incomplete; no successful path inventory is presented as total vector coverage. |
| Round-trip persistence | All geometry, styles, context, sequence, layers, and failure states survive serialization/reload. |

Measure separately:

- path-record inventory completeness;
- path-item type and geometry fidelity;
- fill/stroke attribute fidelity;
- clipping/group context completeness;
- bbox-log-to-drawing correlation coverage;
- non-path paint-event coverage;
- visual rendering fidelity;
- duplicate/lost path rates;
- semantic-role false-positive rate in downstream consumers;
- preservation of unsupported operations and uncertainty.

A matching path count, a successful `get_drawings()` call, or a visually similar SVG is not sufficient evidence of complete vector reconstruction.

## 8. Resolved decisions and explicit deferrals

| Question | Decision | Disposition |
|---|---|---|
| Are extended drawing records all painted primitives? | No. Clip and group records are structural context and must be separated from painted paths. | Required now |
| Is each path item a separate source object? | No. Preserve the original path record and its ordered item list. | Required now |
| Does `get_drawings()` cover every vector-like paint operation? | No. The supplied chemistry page has fill-shade events in the paint log. | Required now |
| Are fill/stroke paths enough to establish vector completeness? | No. Reconcile against the paint log and preserve unsupported paint operations. | Required now |
| Can path geometry be simplified as source truth? | No. Any simplification is a derived view with independent fidelity evidence. | Required now |
| Can a path's semantic role be inferred from its shape? | No. Preserve geometry and let the owning structural problem assess role. | Required now |
| Are raw drawing counts useful for figure detection? | Not alone. Counts include clips/groups and many non-figure structures. | Required now |
| Who owns table borders and math marks? | PD-10–PD-12 and PD-05–PD-09 respectively; SD-17 supplies their vector evidence. | Required now |

**Deferred**

- General-purpose semantic classification of paths as arrows, connectors, symbols, table rules, chart axes, or decorative marks. Trigger: a concrete consumer requirement with an independent visual/domain validation oracle.
- Automatic topology repair or curve simplification. Trigger: a demonstrated fidelity or consumer requirement with an explicit error bound.
- Full interpretation of arbitrary shading, mesh, pattern, and transparency operators beyond the source facts exposed by the current observation set. Trigger: a reproducible source case and an approved completeness requirement.
- Conversion of all vector graphics into a universal editable scene graph. Trigger: a concrete downstream consumer that requires such a representation.
- Semantic interpretation of vector text outlines. Trigger: a separately approved OCR/glyph-recognition requirement with character-level validation.

These deferrals do not permit discarding unsupported paint operations or claiming complete vector coverage from `get_drawings()` alone.

## 9. Dependencies

- PD-00 page geometry and coordinate context.
- PD-05–PD-09 mathematical/scientific structures that consume vector marks.
- PD-10–PD-12 table boundaries, topology, and cell content.
- PD-13 / SD-13 image and figure region identification.
- PD-14 / SD-14 image source representation.
- PD-15 / SD-15 multimodal figure composition.
- PD-16 / SD-16 captions, labels, and component relationships.
- PD-18 page-level spatial organization.
- PD-20–PD-22 ambiguity, provenance, and completeness.

## 10. Change history

- **2026-12-06:** Initial solution design based on PyMuPDF 2.2 / MuPDF 1.28.6 full-profile artifacts. Established primitive geometry and style preservation, separate clip/group context, paint-log reconciliation, fill-shade coverage limitation, and ownership boundaries for table, figure, mathematical, and page-layout consumers.


## 11. Adversarial review — complete paint accounting and faithful display

The primitive-preservation rules are necessary but do not by themselves establish complete vector/graphic reconstruction. PyMuPDF exposes detailed path records and a broader paint-event view; those views have different coverage. The design must preserve the difference rather than treating a successful get_drawings() call as a complete page-graphics inventory.

### 11.1 Maintain a page paint ledger beyond drawing paths

For every page, reconcile the extended drawing records with the bbox log and retain every unmatched or unsupported paint event. The ledger must distinguish at least fill-path, stroke-path, fill-shade, fill-image, fill-text, and any additional event types returned by the installed PyMuPDF version. Do not assume that this observed list is exhaustive for every PDF or future version.

The chemistry fixture's two fill-shade events are a concrete counterexample to equating drawing-path coverage with graphical-paint coverage. A bbox-log event may identify the existence, sequence, and approximate extent of a shading operation without exposing enough data to reconstruct its full gradient/pattern geometry or color behavior. Preserve the event and mark its detailed reconstruction unavailable; do not fabricate a path from its bbox.

### 11.2 Treat correlation as evidence, not positional coincidence

Correlate drawing records and paint-log events using the fields actually exposed by the API and the observed fixture behavior. Do not assume that list indices, seqno values, bbox equality, or event order are universally interchangeable identifiers. Establish the mapping for each capture/version and preserve ambiguous, one-to-many, and unmatched cases. Count agreement across the seven fixtures is a regression observation, not a universal API guarantee.

### 11.3 Preserve the full paint context needed for appearance

Clipping and transparency-group records are not visible primitives, but they may determine whether and how a path contributes to the rendered page. Preserve nesting level, layer, scissor/clip geometry, isolation, knockout, blend mode, opacity, and the association to affected paint where the source exposes them. If the API does not establish which later operations a clip/group affects, retain the ordered context and mark the association uncertain rather than applying an invented scope.

A path's geometric bbox and its visible painted extent are distinct. Preserve both where available. Do not discard a path because it is fully or partly clipped in one view; it remains a source observation even if it contributes no visible pixels in that state.

### 11.4 Keep unsupported paint operations visible to downstream consumers

A complete page representation must not silently omit non-path paint operations simply because SD-17 cannot reconstruct them as editable vector primitives. Retain their page, event type, sequence, bbox, layer, capture status, and exact unsupported reason. This allows the student-facing page render to preserve the original appearance while the structured vector view honestly reports a coverage gap.

Where source rendering is the only faithful way to show a shading, pattern, transparency effect, or unsupported operator, use the original page/region rendering as a display fallback. Keep it distinct from reconstructed vector geometry and do not claim that the fallback is an editable vector reconstruction.

### 11.5 Do not alter instructional graphics for convenience

Do not simplify curves, merge repeated marks, remove decorative-looking strokes, change colors, flatten transparency against a guessed background, or reinterpret arrows and symbols to make a diagram easier to render. Such changes can alter the meaning of a student's scientific or mathematical material. A derived simplification, if ever required by a separate consumer, must remain separate from the source-fidelity representation and carry its own transformation record and visual qualification.

### 11.6 Additional qualification cases

Add explicit checks for fill-shade events, unsupported paint types, partially/fully clipped paths, nested clip/group contexts, non-default layers, transparency/knockout, repeated-looking paths, and a page whose original appearance is preserved only by rendering fallback. Verify that the paint ledger accounts for every returned event, that unmatched events remain visible as gaps, and that the student-facing output does not silently lose or alter the source graphic.

## 12. Change history

- **2026-12-06:** Adversarial review added page-wide paint accounting beyond get_drawings(), cautious event correlation, preservation of clip/group scope uncertainty, unsupported-operation fallback, and explicit student-facing graphic fidelity constraints.


## 13. M1-C C4 — bounded paint-order overlap candidates

C4's first implementation increment consumes the archived P2-backed `PageSpatialMap` paint-log events. It emits a neutral candidate only when two events have a usable event type, exact paint sequence position, finite positive-area bbox, and a positive-area rectangle intersection. Candidate direction follows the earlier-to-later paint sequence.

The output preserves both exact P2 bbox-log locators, event types, bounds, intersection geometry, sequence delta and available layer values. A layer comparison is descriptive; it does not evaluate optional-content visibility. The producer requires capture profile v6 and abstains when the page/profile/paint evidence is unavailable. It uses a bounded x-interval sweep and fails closed when the configured geometry-comparison budget is exceeded.

**Interpretation boundary:** a later paint event whose bbox overlaps an earlier event is only a possible visual-interaction candidate. Bbox intersection does not establish that the later operation covers the earlier operation's actual painted pixels. The current evidence does not establish clip/group scope for each event, transparency/knockout effects, optional-content state, or final composited appearance. C4 therefore emits no visible/occluded status and performs no render adjudication. It does not correlate a paint event to a specific drawing path or semantic component.

The producer is deliberately separate from notation/equation relationship edges and does not change P1/P2, capture profile, source identity, canonical ownership or SD-18. Existing profile-v5 archives remain readable, but this producer abstains on them because this increment requires profile v6.

**Owner validation:** `tests/unit/pipeline/v1/specialists/test_page_paint_relationships.py` contains synthetic contract tests and a generated-PDF capture/archive/P2 integration control. These tests are authored, not yet owner-run. Full clip/group scoping, compositing, unsupported paint reconstruction, and independent pixel-level visual adjudication remain deferred qualification work.
