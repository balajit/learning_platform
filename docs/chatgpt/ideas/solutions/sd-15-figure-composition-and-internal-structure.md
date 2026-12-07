# SD-15 — Figure Composition and Internal Structure

> **Solution Design — 2026-12-06**
>
> Reconstruct the observable composition of a figure from its source-backed image placements, vector paths, text, and other graphical observations. Preserve components and their spatial relationships without reducing a multi-part figure to one opaque image or assigning unsupported semantic meaning to its parts.

## Design status

| Field | Value |
|---|---|
| Parent Problem Definition | PD-15 — Figure Composition and Internal Structure |
| Group | Image and Figure Reconstruction (PD-13–PD-17) |
| Status | Solution design complete for multimodal component inventory, subfigure/panel structure, spatial relationships, and evidence-backed composition; source-specific visual adjudication and implementation qualification remain |
| Evidence baseline | PyMuPDF 2.2; MuPDF 1.28.6; seven source pages and independent human-readable source descriptions |
| Implementation | No production changes authorized by this solution design |

## 1. Problem context and evidence boundary

A figure may be composed of multiple independently represented parts: raster images, vector paths, arrows, shapes, text labels, annotations, panels, subfigures, or combinations of these. The PDF may encode those parts in separate content streams and resource objects, and the order in which PyMuPDF returns observations is not necessarily the logical order in which a person interprets the figure.

PD-15 begins with a candidate figure region from SD-13 and determines how its observed components are organized. It must preserve component identity, modality, geometry, and source relationships. It must also preserve uncertainty where the available evidence does not establish whether nearby components belong together.

**A figure is not necessarily one image, and a drawing path is not necessarily one meaningful component.** The design must avoid both extremes: flattening the entire region into one image-like object and over-segmenting every path, glyph, or pixel into an independent semantic part.

### 1.1 Evidence roles

Keep these claims separate:

1. **Source observations:** original image occurrences and resources, vector drawing records, text/character observations, annotations, page geometry, transforms, and capture provenance.
2. **Observed component candidates:** bounded source observations or source-backed groups that may contribute to the figure.
3. **Composition relationships:** evidence-backed containment, alignment, connection, ordering, repetition, enclosure, or panel relationships among component candidates.
4. **Figure composition assessment:** a derived organization of components and subfigures, including alternatives and unresolved relationships.
5. **Visual adjudication:** comparison with the original PDF and a targeted page rendering to decide whether the proposed component organization matches the visible figure.
6. **Semantic interpretation:** what the figure depicts or what its parts mean. This is not established by PD-15 unless a separately owned, explicit source fact supplies the label.

A spatially nearby text span is not automatically a figure label. A path that looks like an arrow is not automatically a directed relationship. A group of paths inside one rectangle is not automatically a subfigure. Each relationship must retain its supporting observations.

### 1.2 Ownership boundaries

- **PD-00:** page identity, page coordinate systems, rotation, and transforms.
- **PD-01 / PD-23:** character identity and font evidence.
- **PD-02–PD-04:** text order, grouping, continuity, and character/text geometry.
- **PD-05–PD-09:** mathematical and scientific notation structure where it occurs within a figure.
- **PD-10–PD-12:** table region, topology, and cell content. Table grids and cell relationships remain table-owned.
- **PD-13 / SD-13:** image and figure region candidates, component inventory, and region geometry.
- **PD-14 / SD-14:** image payload, resource, mask, and placement representation.
- **PD-15 / SD-15:** internal figure component organization and spatial relationships.
- **PD-16 / SD-16:** caption, label, and prose-reference associations, including figure numbering and caption ownership.
- **PD-17 / SD-17:** vector primitive evidence and reconstruction.
- **PD-18:** broader page spatial organization and relationships among page-level regions.
- **PD-20–PD-22:** ambiguity, provenance, and completeness.

SD-15 does not re-extract or reinterpret source characters, rebuild mathematical expressions, reconstruct vector primitive geometry, infer caption relationships, or create a new semantic diagram language. It composes references to the evidence and structures owned by the corresponding problem definitions.

## 2. PyMuPDF evidence available for composition

| Observation | Composition use | Constraint |
|---|---|---|
| `Page.get_image_info(hashes=True, xrefs=True)` | Image occurrence identity, placement bbox, transform, dimensions, and repeated-placement evidence. | Resource and occurrence identity remain separate; xref zero is valid. |
| `Page.get_text("rawdict")` / `"dict"` | Text spans and characters, line direction, writing mode, font/size, and text geometry that may appear within the figure. | Text extraction order is not automatically figure-internal reading order or label association. |
| `Page.get_drawings(extended=True)` | Path items, path bbox, fill/stroke, width, color, opacity, sequence number, layer, clipping, and group context. | `clip` and `group` records must be distinguished from painted paths; path records are not semantic components. |
| `Page.get_bboxlog(layers=True)` | Independent paint-order and bbox evidence for text, paths, images, and shading. | Paint order is not necessarily reading order or semantic sequence. |
| `Page.get_texttrace()` | Character-level rendering sequence and geometry for comparison with text blocks and figure labels. | Trace observations are another projection, not independent semantic recognition. |
| `Page.get_svg_image(text_as_path=False)` | Visual inspection of vector paths, images, and text as a combined page projection. | It is a derived export and may not preserve all original source distinctions. |
| `Page.get_pixmap()` | Visual adjudication of panel boundaries, arrows, labels, overlaps, and composite appearance. | A rendered page does not replace source component identity or provenance. |

The supplied full-profile artifacts show that drawing records can be numerous and include extended structural records. For example, `t_periodic.pdf` has 549 extended drawing records but only 71 fill-path and 59 stroke-path paint events in the bbox log; `a2_p19.pdf` has 2,061 extended drawing records but 589 fill-path and 71 stroke-path paint events. Raw drawing-record count is not a measure of figure-component count.

## 3. Composition solution

### 3.1 Entry conditions and region scope

Use the SD-13 region candidate as the spatial envelope for composition. Preserve its disposition and component inventory.

- An accepted SD-13 region can proceed to composition assessment.
- An unresolved SD-13 region can have alternative component groupings recorded, but no definitive composition is asserted.
- A rejected SD-13 candidate is not promoted into a figure by internal path grouping alone.

The region's exact page-space geometry and component bounds remain unchanged. A figure may contain multiple panels or separated components; its composition is not forced to fit a single connected rectangle.

### 3.2 Build a modality-preserving component inventory

Within the region, identify source-backed component candidates from:

- raster image occurrences and their resource/payload references;
- painted vector paths and path-item sequences;
- text spans and character observations;
- source annotations or other captured graphical objects;
- clipping/group observations that constrain how other components are displayed.

Retain the source hierarchy and provenance for every candidate. A component candidate may reference an entire image occurrence, one path observation, a supported group of related paths, or an existing text structure. Do not split a source observation merely because a finer segmentation seems visually convenient.

Keep three distinctions explicit:

1. **Observed primitive:** what the source API directly exposes (image occurrence, text span, path, line, curve, rectangle, etc.).
2. **Grouped component:** a set of source observations with evidence that they form one visible unit.
3. **Interpreted role:** a proposed role such as label, connector, panel border, legend key, or annotation. This role is an assessment and must not overwrite the observed primitive.

### 3.3 Establish component relationships

Create composition relationships only when supported by source geometry, visual evidence, or explicit source structure. Relevant evidence includes:

- containment within a panel or enclosing shape;
- shared alignment, baseline, spacing, or repeated grid position;
- connection or endpoint contact between paths;
- a path/shape that visibly encloses or points toward another component;
- repeated visual form or a consistent row/column arrangement;
- common local orientation or placement transform;
- consistent paint order or shared clipping/group context;
- explicit labels or panel markers visible in the original source.

Preserve the relationship type and its evidence. Do not infer a relationship solely from a nearest-neighbor calculation or fixed distance threshold. A component may be adjacent to another without belonging to it; an arrow may cross a region without connecting the nearest objects.

Where evidence supports several plausible groupings, preserve the alternatives and their source references. Do not resolve ambiguity by choosing the grouping that yields the simplest tree.

### 3.4 Preserve hierarchy, panels, and subfigures

When a figure contains visibly distinct panels or subfigures, preserve their boundaries and internal component membership. A panel marker such as “a” or “b” is a source observation; its relationship to a panel is a separate assessed association.

A composition may contain:

- a parent figure region;
- one or more panel/subfigure regions;
- components within each panel;
- shared components that span multiple panels;
- detached labels or annotations that remain associated with the parent figure.

Do not force every component into exactly one panel when the source shows a shared or spanning component. Preserve a shared relationship without duplicating the underlying source observation.

The order of panels is recorded from explicit source markers, stable spatial layout, or other evidence. Do not assume that top-to-bottom or left-to-right order is universally the semantic sequence.

### 3.5 Preserve embedded text and mathematical content

Text appearing inside a figure remains linked to its original character/span evidence. Preserve:

- exact character identities and source geometry;
- text direction and writing mode;
- original text grouping and source sequence;
- any derived relationship to a component or panel;
- unresolved text-to-component associations.

A text span may be a label, a title, an axis tick, a legend entry, a formula, or unrelated nearby prose. Its role must not be inferred from proximity alone.

When text is mathematical or scientific notation, refer to the owning PD-05–PD-09 structure and preserve its source linkage. SD-15 does not flatten a formula into ordinary text or reconstruct its internal mathematical semantics.

### 3.6 Preserve connectors, arrows, and graphical relationships

Retain the source path observations for lines, curves, connectors, and arrow-like shapes. Where a connector's endpoints and visible geometry support a relationship between two components, record that geometric relationship with its evidence.

Do not assert direction, causality, force, flow, or other semantic meaning from a line or arrow-like path alone. A visual arrowhead may support a direction assessment, but the underlying path and arrowhead observations remain independently addressable. PD-17 / SD-17 owns the detailed reconstruction of the vector primitives used to establish these facts.

### 3.7 Separate internal composition from caption/label association

SD-15 may preserve text and markers visibly contained within the figure region and may identify candidate component-to-panel relationships. It does not determine which external text block is the figure caption, whether a prose reference points to this figure, or whether a numbered label belongs to the figure.

Those associations belong to PD-16 / SD-16. Preserve the nearby text observations and spatial context so SD-16 can evaluate them without requiring SD-15 to pre-judge caption ownership.

### 3.8 Adjudicate composition and retain uncertainty

A composition assessment has one of these dispositions:

| Disposition | Meaning |
|---|---|
| **SUPPORTED_COMPOSITION** | The component grouping and material internal relationships are supported by source observations and visual comparison. |
| **PARTIALLY_SUPPORTED_COMPOSITION** | Some component groupings are supported, but one or more material memberships or relationships remain unresolved. |
| **UNRESOLVED_COMPOSITION** | Available evidence does not establish a reliable internal organization; preserve source components and competing alternatives without asserting a definitive composition. |

A composition may be partially supported even when the overall figure region is accepted. Component identity, component membership, panel membership, and semantic role are separately assessed claims.

### 3.9 Associate chart data with its graph without duplicating table output

**Purpose:** Preserve data that is visibly or structurally presented as part of a graph while making the graph the primary emitted representation. A chart-associated data grid is not automatically an independent document table.

**Distinguish three source situations before assigning ownership:**

1. **Graph-internal data presentation:** values, category labels, series names, or a data grid are visibly integrated into the chart's visual composition (for example, a chart with a data table beneath its plot area). Treat the grid/text as graph-associated components.
2. **Separate source table associated with a graph:** a separately bounded table supplies, summarizes, or supports the graph but remains an independent table in the source. Preserve both structures and link them; do not suppress the table merely because it is nearby or contains similar values.
3. **Underlying non-visible chart data:** the PDF contains an actual embedded source object or attachment from which chart data may be recovered. Preserve that object and its provenance separately. Do not assume that a PDF chart's original spreadsheet/workbook data is recoverable from its rendered paths, labels, or image payload. If no such source object is available, record the data as unavailable rather than inventing values by reverse-engineering the plot.

**Association evidence**

A data component may be associated with a graph when a combination of the following supports the relationship:

- it is enclosed by or visually integrated into the graph's figure boundary;
- it shares a chart title, figure identifier, legend, series names, category labels, or axis units;
- its row/column labels correspond to the graph's plotted series and categories;
- the source layout and visual appearance present it as the chart's data table or data labels;
- explicit PDF structure or source-object references connect the data to the graph;
- visual adjudication confirms that the grid is part of the graph composition rather than a neighboring independent table.

Proximity, matching numbers, or a shared page region alone is insufficient. Preserve competing graph/table interpretations when evidence is ambiguous.

**Representation and output contract**

- Preserve every original text, character, drawing, image, and cell observation under its existing source identity and provenance.
- When the data is tabular, SD-10–SD-12 may establish its region, topology, and cell content as needed for faithful capture. This does not by itself make it an independently emitted table.
- Create a graph-data relationship that references the graph identity and the exact source observations/cells supplying each series, category, value, unit, or label. Preserve row/column order, missing values, spans, and uncertainty.
- Keep the graph visual and graph dataset as related but distinct representations. Do not replace the original graph with a regenerated chart unless a separate consumer explicitly requests that transformation.
- Mark a supported graph-internal data presentation as a graph component, not a second top-level table. The document output projection emits the graph as the primary content and does not emit the same data grid again as an independent table.
- A genuinely separate source table remains independently representable, with an explicit relationship to the graph. Similarity or duplication of values is not sufficient reason to suppress it.
- If the graph association or data extraction is unresolved, retain the observations and alternatives; do not silently discard the table or promote it to an independent table by default.

**Relationship dispositions**

| Disposition | Meaning |
|---|---|
| `GRAPH_DATA_ASSOCIATION_SUPPORTED` | Source evidence establishes that the data is part of, or is the source representation for, the identified graph. |
| `GRAPH_DATA_ASSOCIATION_PARTIAL` | Some data components or series are associated, while material parts remain unresolved. |
| `GRAPH_DATA_ASSOCIATION_CONFLICTING` | Both graph-internal and independent-table interpretations remain plausible. |
| `GRAPH_DATA_ASSOCIATION_UNRESOLVED` | Available evidence does not establish the data-to-graph relationship. |
| `GRAPH_DATA_UNAVAILABLE` | The graph is present, but no source-backed dataset can be recovered from available PDF observations or embedded source objects. |

This association is not a claim that the recovered dataset exactly reproduces every plotted pixel. Plot geometry, axis transforms, interpolation, error bars, uncertainty bands, and visual styling remain source-backed graph observations. Data extraction and visual graph reconstruction must be validated independently.

## 4. Difficult cases and required handling

| Case | Required handling |
|---|---|
| One image with multiple labels and arrows | Keep image, text, and vector observations separate; derive relationships only where supported. |
| Multiple images form one diagram | Preserve each occurrence and placement; group only with evidence of one figure composition. |
| Vector-only diagram | Build composition from painted path and text observations without requiring raster resources. |
| Text embedded in a figure | Retain character/span source identity and separately assess its component/panel role. |
| Text outlined as vector paths | Preserve path observations; do not fabricate Unicode character identity from outlines. |
| Multiple panels/subfigures | Preserve panel boundaries, markers, and component membership; do not flatten into one undifferentiated group. |
| Shared component across panels | Retain one source observation and explicit shared relationships; do not duplicate it. |
| Detached label or annotation | Keep it as a separate component candidate; associate only with supporting evidence. |
| Crossing or overlapping connectors | Preserve geometry and alternatives; do not infer endpoint ownership from nearest proximity. |
| Arrow-like path | Record shape and endpoint evidence; semantic direction/meaning remains unresolved unless supported. |
| Clipping and nested groups | Preserve clip/group context and its relation to painted content; do not count it as a painted component. |
| Dense vector chart | Preserve repeated spatial organization; distinguish chart/table structure from a generic figure composition. |
| Graph with an integrated data grid | Associate the grid/cell observations with the graph when source evidence establishes graph-internal presentation; retain structured values but do not emit a duplicate standalone table. |
| Graph with a separate adjacent table | Preserve both graph and table identities and link them; do not suppress a genuinely independent table. |
| Graph with unavailable underlying workbook/data | Preserve graph observations and record data unavailability; do not infer exact values from plotted pixels without an independently qualified reconstruction. |
| Mathematical formula within a diagram | Reference the owning mathematical structure; do not flatten or re-recognize it in SD-15. |
| Region includes unrelated nearby prose | Preserve source text and candidate context; do not force it into the figure. |
| Components extend beyond region envelope | Preserve the conflict and candidate alternatives; do not clip or truncate source observations silently. |
| Repeated symbols or icon instances | Preserve each placement; shared payload or path geometry does not imply one occurrence. |
| Unclear subfigure sequence | Retain alternatives and unresolved ordering; do not assume reading order from page coordinates. |
| Image payload unavailable | Composition may use occurrence geometry and visual evidence, but must record the missing payload facet and cannot claim full modality completeness. |

## 5. Source-grounded composition examples

The following examples come from the independent source descriptions and the corresponding PyMuPDF 2.2 artifacts. They establish the kinds of structure the design must preserve; they do not by themselves qualify an automated composition result.

### 5.1 Scientific model with two stages — `chem_p12.pdf`

The independent description identifies Figure 1-13 as a two-stage model, with stages marked “a” and “b”, named substances, and an explanatory caption. The page artifact contains eleven image occurrences, eleven image blocks, 1,315 extended drawing records, and nine `fill-image` bbox-log events.

The composition must preserve the two stages and their internal labels as distinct observations, while retaining the figure as one parent composition where supported. The caption's relationship to the figure is owned by SD-16. The two-occurrence difference between image and paint-log inventories remains a capture discrepancy, not a reason to omit components.

### 5.2 Free-body diagram — `bigler_p314.pdf`

The independent description identifies a free-body diagram with two opposing horizontal pulls, force labels, and directions. The page artifact contains seventeen image occurrences across three occurrence xrefs, seven image-resource rows, 176 extended drawing records, and seventeen image paint events.

The design must retain the source image placements and any vector/text observations separately, then establish which observations form the diagram and how labels and force arrows relate. It must not infer the force values or directions from path geometry if those facts are not present in the source text or visible evidence.

### 5.3 Diagram associated with a mathematical derivation — `e_equations.pdf`

The page contains seventeen image occurrences and 209 extended drawing records. Its source description identifies an explanatory diagram associated with a mathematical derivation.

The diagram and the mathematical expression remain distinct source structures with an evidence-backed relationship. SD-15 preserves the diagram's internal composition; PD-05–PD-09 own the mathematical expression; SD-16 owns any external caption/reference association.

### 5.4 Spatial reference chart — `t_periodic.pdf`

The page has no raster image resources or image occurrences. It has 549 extended drawing records, 71 fill-path and 59 stroke-path paint events, and 545 text paint events. The source description identifies a periodic table arranged into periods and groups, with detached lanthanide and actinide rows and meaningful gaps.

This is evidence that a complex visual reference structure can be composed entirely from vector and text observations. Its spatial organization must not be flattened into ordinary prose or inferred from raster-image presence. Table-like cell semantics and page-level layout remain owned by PD-11 and PD-18 where applicable; SD-15 does not claim that every vector chart is a figure.

### 5.5 Circuit symbols among tabular content — `a2_p09.pdf`

The source description identifies a table pairing component names with graphical circuit symbols. The page has 31 image occurrences, 28 resource rows, and 1,021 extended drawing records.

This example exercises the ownership boundary: graphical symbols inside a table remain associated with the table and its cells through SD-10–SD-12. The existence of image and path components does not authorize SD-15 to reclassify the table as a figure. The table may reference graphical components without transferring ownership of its topology or cell content.

## 6. Invariants

1. Every component candidate remains traceable to its original source observation and capture provenance.
2. Source observations are not replaced by derived component groups.
3. Observed primitive, grouped component, and interpreted role remain distinct.
4. Raster, vector, text, annotation, and other modalities remain independently represented.
5. Component grouping requires evidence beyond proximity or raw path count.
6. One source observation is not duplicated merely to force a tree-shaped composition.
7. Shared and spanning components remain explicitly shared where the source supports that relationship.
8. Panel/subfigure hierarchy and internal component membership are preserved without inventing a universal reading order.
9. Embedded text retains exact character/span identity and is not silently reclassified as a caption or label.
10. Mathematical/scientific content retains its owning structure and is not flattened by figure composition.
11. Connector geometry is preserved without unsupported claims about direction, causality, or domain meaning.
12. Clip/group records remain distinct from painted graphical components.
13. Table, figure, and page-layout ownership remain separate; shared evidence does not imply shared structural identity.
14. A graph-associated data grid may be retained as graph-internal structured content without being emitted as a second top-level table. Suppression is an output-projection decision backed by an explicit graph-data association, never deletion of source observations.
14. Unsupported or conflicting component memberships remain explicit alternatives.
15. Visual adjudication does not overwrite original source observations or their provenance.

## 7. Validation requirements

Validation must establish that a composed figure preserves visible components, their geometry, modality, panel structure, and supported relationships. It must include raster-only, vector-only, and mixed figures, as well as negative examples where nearby content must not be grouped.

| Case | Required evidence |
|---|---|
| Single raster with labels | Image occurrence, labels, transforms, and component relationships match the original figure. |
| Multi-image composition | All placements remain distinct and supported membership is preserved. |
| Vector-only diagram | Painted paths and text form a supported composition without raster evidence. |
| Mixed raster/vector diagram | Each modality is retained and component membership matches visual evidence. |
| Embedded text | Text characters and grouping survive; role assignment is independently supported. |
| Panel/subfigure structure | Panel boundaries, markers, and component membership agree with the original page. |
| Shared component | The component is represented once with supported relationships to each applicable panel. |
| Connector endpoints | Geometric endpoint relationships are correct; no nearest-neighbor false connection is introduced. |
| Arrow-like shape | Primitive geometry and any supported direction evidence are preserved without semantic overclaim. |
| Clipping/group structure | Clip/group records are not mistaken for visible components or discarded when they affect appearance. |
| Text outlined as paths | Vector evidence remains available without invented character identity. |
| Table containing symbols | Table ownership and cell associations are preserved; no false figure promotion occurs. |
| Dense chart | Spatial organization and repeated structures survive without flattening or unsupported figure classification. |
| Chart with an integrated data grid | The grid's cells/values remain linked to the chart as structured data; the grid is not emitted as a duplicate standalone table. |
| Chart with a genuinely separate adjacent table | The independent table remains separately represented and is linked to the chart without accidental suppression. |
| Graph with integrated data grid | Values and cell provenance remain accessible through the graph relationship; the same grid is not independently emitted as a table. |
| Graph with a separate data table | Both source structures remain represented and linked without accidental suppression. |
| Detached annotation | Membership is supported or remains unresolved; no forced attachment. |
| Overlapping components | Original geometry and competing memberships remain recoverable. |
| Incomplete image payload | Missing payload is explicit and composition completeness is downgraded appropriately. |
| Round-trip persistence | Component identities, source links, geometry, relationships, alternatives, and dispositions survive serialization/reload. |

Measure separately:

- source-observation coverage by modality;
- component segmentation precision and recall against independent visual adjudication;
- component-to-region and component-to-panel membership precision;
- connector/relationship precision and unresolved rate;
- panel/subfigure boundary and ordering fidelity;
- duplicate component and lost-observation rates;
- text-to-component association accuracy;
- shared-component representation fidelity;
- false composition rate for tables, page furniture, and unrelated nearby content;
- preservation of unresolved alternatives and source provenance.

A plausible diagram rendering or a count of expected component types is not sufficient evidence of correct composition.

## 8. Resolved decisions and explicit deferrals

| Question | Decision | Disposition |
|---|---|---|
| Does one figure equal one image? | No. Preserve raster, vector, text, and mixed components independently. | Required now |
| Are all paths separate semantic components? | No. Preserve primitives and group only with evidence. | Required now |
| Can proximity establish membership? | No. It is one contextual signal and cannot establish membership alone. | Required now |
| How are subfigures handled? | Preserve explicit panel/subfigure boundaries and shared components; do not force a simple tree. | Required now |
| How are labels handled? | Preserve text source identity and assess internal label relationships; external captions/references belong to SD-16. | Required now |
| How are mathematical structures handled? | Retain references to the owning PD-05–PD-09 structures. | Required now |
| How are arrows/connectors interpreted? | Preserve vector geometry and supported endpoint relations; semantic meaning is not inferred from shape alone. | Required now |
| Can tables be promoted to figures due to graphics? | No. Preserve SD-10–SD-12 ownership and shared evidence. | Required now |
| When is a data grid part of a graph rather than an independent table? | Require graph/data association evidence; preserve source observations and cell structure, but suppress duplicate standalone table emission only for a supported graph-internal data presentation. | Required now |
| Should a separate table be suppressed because its values match a graph? | No. Preserve independent table identity unless the source establishes it as graph-internal. | Required now |
| What if composition is ambiguous? | Preserve partial support or unresolved alternatives; do not fabricate a definitive grouping. | Required now |

**Deferred**

- Automatic domain-specific interpretation of diagrams, flowcharts, circuit schematics, chemical mechanisms, and physical free-body diagrams. Trigger: a separately approved semantic-recognition requirement with an independent domain oracle.
- General-purpose visual segmentation of arbitrary raster pixels into semantic objects. Trigger: a demonstrated source case where source-native observations are insufficient and a visual segmentation consumer is approved.
- Automatic graph inference from all connector-like paths. Trigger: a concrete diagram family with explicit endpoint and relationship rules.
- Animation or temporal interpretation of multi-panel figures. Trigger: an actual source format and consumer requiring temporal semantics.
- Generalized 3D scene reconstruction. Trigger: a concrete supported PDF representation and a consumer requirement.

These deferrals do not permit flattening the source figure, losing component identity, or promoting an uncertain composition to a complete one.

**Qualification gap:** The seven examined fixtures do not establish a graph with an explicitly integrated data grid or a PDF containing recoverable embedded chart-workbook data. The contract above is a design requirement, not a claim that PyMuPDF 2.2 automatically exposes a chart's original dataset. Dedicated source PDFs and visual/source-object adjudication are required before claiming extraction coverage.

## 9. Dependencies

- PD-00 page geometry and coordinate context.
- PD-01 / PD-23 character and font evidence.
- PD-02–PD-04 text ordering and geometry.
- PD-05–PD-09 mathematical/scientific structures embedded in figures.
- SD-10–SD-12 table-region and cell ownership.
- SD-13 image and figure region identification.
- SD-14 image payload and source representation.
- PD-16 / SD-16 caption, label, and prose-reference relationships.
- PD-17 / SD-17 vector drawing reconstruction.
- PD-18 page-level spatial organization.
- PD-20–PD-22 ambiguity, provenance, and completeness.

## 10. Change history

- **2026-12-06:** Initial solution design based on PyMuPDF 2.2 / MuPDF 1.28.6 artifacts and the independent fixture descriptions. Established modality-preserving components, evidence-backed grouping, panels/subfigures, embedded text, connector relationships, table/math ownership boundaries, and explicit partial/unresolved composition outcomes.
- **2026-12-06:** Added graph-data association, distinction between graph-internal data grids and independent tables, non-duplicative output requirements, and explicit evidence/qualification limitations.


## 11. Adversarial review — composition fidelity and instructional context

The composition model correctly distinguishes a figure from its component observations. The following requirements make that distinction operational for a learning platform: preserve the student's original visual explanation and its relationship to the surrounding instructional sequence, including when the internal structure is only partly understood.

### 11.1 A composition is an overlay on source evidence, not a replacement

The original page observations remain authoritative. A figure composition is a derived relationship view over those observations; it must not consume, rewrite, or relocate the underlying text, image, drawing, or annotation records. Every component keeps its original page, source address, geometry, sequence, and modality. A component may participate in more than one supported relationship without being duplicated as a new source object.

If a composition cannot be reconstructed completely, preserve the known components and the unresolved membership. Do not drop the entire figure, substitute an empty placeholder, or flatten it into a single opaque image merely because one connector, panel boundary, or label is uncertain.

### 11.2 Preserve visible and pedagogical grouping separately

Distinguish:

- source-visible grouping, established by enclosure, alignment, connector, shared panel structure, or other visual evidence;
- instructional association, such as a diagram explaining a worked step, example, question, or paragraph;
- semantic interpretation, such as what a scientific process or physical force means.

The first two may be represented when source evidence supports them. The third must not be invented by the reconstruction. In particular, do not infer scientific correctness, causal direction, or the meaning of a symbol from visual arrangement alone.

### 11.3 Student-facing composition rules

The student view must preserve the original figure's placement in the lesson flow and retain all visible components, labels, legends, arrows, annotations, panels, and meaningful whitespace. Do not reorder panels, move detached labels next to a guessed target, remove repeated symbols, crop a diagram to its largest image, or redraw a cleaner figure as a substitute. Any enhanced or simplified rendering is a separate optional learning aid and must remain distinguishable from the source representation; it is not part of this reconstruction design.

A vector-only chart or diagram must remain presentable even when no raster image exists. A mixed figure must preserve both raster and vector contributions. If a source render is the only faithful complete representation, retain it as the display fallback while keeping all available structured observations and their unresolved states.

### 11.4 Bound shared, overlapping, and reused components

A component can be shared by multiple panels, overlap another component, or be reused by reference. Preserve one source identity and represent the supported many-to-many relationships explicitly. Do not force a tree by cloning shared components or by assigning each component to its nearest panel. When overlapping membership cannot be resolved, preserve both alternatives and the original geometry.

### 11.5 Graph data and table ownership qualification

The graph/data-grid decision added earlier is a presentation projection, not deletion or loss of the source table observations. Preserve the original table/cell evidence, source order, values, missing cells, and cell provenance whether the grid is classified as graph-internal or independently table-owned. Only a supported graph-internal relationship may suppress duplicate standalone table presentation. If classification is partial or conflicting, preserve the grid and both alternatives; do not silently hide it from the student.

### 11.6 Additional qualification cases

Add end-to-end source comparisons for a vector-only diagram, a mixed figure with repeated image placements, shared components across panels, overlapping connectors, detached labels, an incomplete/ambiguous composition, a figure embedded in a worked example, and a chart with both integrated and adjacent independent data tables. Verify component coverage, original placement, reading sequence, and student-visible fidelity, not only component counts or successful serialization.

## 12. Change history

- **2026-12-06:** Adversarial review clarified composition as a non-destructive overlay, separated visible grouping from instructional association and semantic interpretation, strengthened student-view fidelity, and made graph/table ambiguity non-destructive.
