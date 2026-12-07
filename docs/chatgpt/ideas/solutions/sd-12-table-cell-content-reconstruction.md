# SD-12 — Table Cell Content Reconstruction

> **Solution Design — 2026-12-06**
>
> Associate original page observations with supported table cells and preserve each cell's complete, ordered, mixed content. PyMuPDF's `Table.extract()` is a useful native text projection, but it is neither a complete inventory of cell content nor proof of source-element ownership.

## Design status

| Field | Value |
|---|---|
| Parent Problem Definition | PD-12 — Table Cell Content Reconstruction |
| Group | Table Reconstruction (PD-10–PD-12) |
| Status | Solution design complete for evidence-preserving assignment, mixed-content composition, ordering, discrepancy accounting, and abstention; source-specific visual qualification remains |
| Evidence baseline | Captured PyMuPDF 1.28.2 table and page-observation records |

## 1. Problem context and evidence boundary

PD-12 begins only after SD-10 has established a source-supported logical table region and its page-local region components, and SD-11 has established a supported or explicitly unresolved cell topology for those components. PD-12 determines which original page observations belong to each supported cell and preserves the ordered content represented by those observations.

A cell is not just a string. Its content may comprise characters, styled text runs, multiple paragraphs, lists, mathematical/scientific structures, vector marks, image placements, or combinations of these. Some visible content is absent from `Table.extract()`; some extracted text may be incomplete, incorrectly ordered, or not traceable to a unique source observation. The cell's content record must therefore retain source observations and their relationships, not replace them with a flattened string.

**Entry contract**

- SD-10 supplies the logical table identity, source-supported region components, immutable page-space geometry, and any component-local orientation frame.
- SD-11 supplies the selected or competing native topologies, positional cell-slot identity, cell geometry, span hypotheses, and topology dispositions.
- The page evidence supplies original text, character/span geometry, drawing observations, image placements, and capture/provenance information.
- Native cell extraction is retained as a separate observation associated with its exact table candidate and native attempt.

A cell whose topology is missing, conflicting, or unresolved is not eligible for definitive content ownership. Source observations in that area remain associated with the unresolved table region or topology alternatives until the upstream evidence supports a cell.

### 1.1 Evidence roles

Keep these claims distinct:

1. **Original page observations:** text characters/spans, drawing paths, image placements, and other captured source elements with their original hierarchy, geometry, and provenance.
2. **Native cell-text projection:** the exact strings and null/empty entries returned by `Table.extract()` for one table candidate and one native attempt.
3. **Cell-assignment evidence:** the geometric, structural, and visual facts that relate an original source observation to one or more candidate cells.
4. **Cell ownership assessment:** the supported unique owner, competing candidate owners, or explicit unresolved/unassigned disposition for that source observation.
5. **Cell content structure:** ordered text and non-text content composed using the owning reconstruction rules.
6. **Convenience serialization:** Markdown, DataFrame, or other derived views; these are not source evidence and do not replace the cell content structure.

Neither the native extraction string nor geometric overlap alone proves that all visible content has been captured or that a source element belongs to a particular cell.

### 1.2 Ownership boundaries

- **PD-10 / SD-10:** logical table-region identity, source-supported boundaries, discontiguous region components, and component-local orientation.
- **PD-11 / SD-11:** row/column/cell topology, positional slots, merged-cell spans, and topology alternatives.
- **PD-12 / SD-12:** association of original source observations with supported cells; ordered, mixed cell content; cell-level completeness and discrepancy accounting.
- **PD-01 / PD-23:** character identity and font evidence.
- **PD-02–PD-04:** text order, grouping, line/paragraph continuity, and text geometry within a cell.
- **PD-05–PD-09:** mathematical and scientific structures inside a cell.
- **PD-13–PD-17:** image, figure, and vector-content evidence and their internal structure.
- **PD-18:** page-level spatial organization and relationships outside a cell's internal content.
- **PD-20–PD-22:** ambiguity, provenance, and completeness evidence.

SD-12 composes and associates the owning content structures. It does not recreate their recognition rules, infer cell topology, or assign semantic meaning to table values. A table-like component that SD-15 establishes as graph-internal remains faithfully represented here as source-backed cell content when cell reconstruction is required; SD-12 does not decide whether that content is emitted as an independent table. The graph-data association and the decision not to duplicate the same grid as a top-level table belong to the graph/figure composition and document-output relationship, and must never delete or mutate the source cell observations.

## 2. Available observations and constraints

| Input / observation | Source | Relevant evidence | Constraint |
|---|---|---|---|
| Native table extraction | PyMuPDF `Table.extract()` | Row/cell-indexed strings, null entries, empty strings, exact table attempt | Text projection only; no character-level source identity and no guarantee of visual completeness |
| Native cell geometry | SD-11 topology derived from `Table.rows`, `Table.cells`, and supported span evidence | Row-slot identity, cell bounds, span geometry, topology disposition | `Table.cells` is not a positional matrix; a missing slot is not an empty cell |
| Character and span observations | `Page.get_text("rawdict")`, with `dict` / `words` where relevant | Character text, character bbox/origin, span bbox, font, size, flags, color, line direction, writing mode, hierarchy | A span may cross a cell boundary; preserve character-level identity when a derived split is necessary |
| Text geometry and sequence | Raw text hierarchy and PD-02–PD-04 evidence | Character/span geometry, baseline direction, line and block membership, source order | Content-stream or extraction order is not automatically cell reading order |
| Vector observations | `Page.get_drawings()` | Path items, geometry, sequence number, fill/stroke, width, opacity, layer | A drawing may be a cell border, background, symbol, illustration, or a path crossing several cells |
| Image observations | `Page.get_images()`, `get_image_info()`, and `get_image_rects()` | Image reference, placement bbox, transform, dimensions, digest, mask and resource identity where available | An image resource is not the same thing as a placement; a placement bbox does not establish semantic content or cell ownership |
| Page and component coordinate context | PD-00 and SD-10 | Page geometry, rotation, transformation context, component-local frame | All comparisons must use a common frame; local orientation must not mutate original page-space geometry |
| Visual source evidence | Original page or a targeted page rendering | Visible glyphs, marks, image content, cell boundaries, overlap and grouping | Required when structured observations cannot settle material ownership or completeness; a text description is not a substitute for the source image |
| OCR observations, if independently available | Separately identified OCR source | Recognized text, geometry, confidence, engine/version, image/source reference | OCR is not native PDF text and must retain separate provenance and uncertainty |

### 2.1 Evidence availability

The examined 1.28.2 table-exploration records cover seven one-page source documents. Each records 57 native table attempts, of which 49 succeeded and eight were skipped because required explicit inputs were not supplied. These attempts are not independent source observations: aliases and derived configurations must not be counted as separate confirmation.

The associated page-observation records contain full RAWDICT character/span hierarchies, drawing observations, image references and image placements. The table-exploration records contain the native extraction projections and table geometry. These are complementary evidence sets; neither should be mistaken for the other.

The English source descriptions are useful independent reading references, but are explicitly a first transcription baseline rather than a fully adjudicated golden oracle. Original page evidence remains authoritative for disputed glyphs, image content, graphical symbols, exact values, and spatial relationships.

The evidence examined here is version-specific to PyMuPDF 1.28.2. The existence of corresponding table topology observations in another version does not establish cross-version equivalence of extracted cell text, character mapping, image placement, or drawing observations. Such equivalence requires matched source and attempt comparisons.

## 3. Solution set

### 3.1 SD-12-S1 — Evidence-backed source-element-to-cell assignment

**Purpose:** Establish which original source observations belong to each supported cell without losing source identity or forcing ambiguous ownership.

**Inputs**

- Supported cell geometry and positional identity from SD-11.
- SD-10 page-space and component-local coordinate context.
- Original text, drawing, and image observations, including their source hierarchy and provenance.
- Native cell-text extraction as a comparison observation, not as an assignment oracle.

**Assignment procedure**

1. **Establish the eligible cell set.** Use only cells with a supported topology disposition. Preserve unresolved topology alternatives separately. A `None` slot or absent cell rectangle is not a cell to which content can be assigned.
2. **Preserve source identity.** Give every source observation a stable reference to its original page observation and parent hierarchy. Retain its original geometry, coordinate frame, content, and capture provenance.
3. **Normalize only for comparison.** Map source geometry into the same page frame as the cell geometry. Where SD-10 establishes a component-local frame, derive the corresponding local geometry for spatial comparison while retaining the original page-space observation unchanged.
4. **Generate candidate relationships.** Use intersection with supported cell geometry to identify possible cell owners. Record the actual geometric relation: contained, intersects, touches, crosses, or lies outside. For image placements, retain the placement transform and transformed footprint; do not rely on an axis-aligned bbox where it misrepresents the placement.
5. **Assess uniqueness.** A unique assignment requires a single supported cell candidate, compatible source structure, and geometry that supports ownership without a competing cell or material boundary conflict. Full containment is strong evidence, but is not sufficient where the element is a table rule, background, shared annotation, or otherwise structurally unrelated to cell content.
6. **Retain ambiguity.** If an observation intersects multiple cells, crosses a boundary, has uncertain geometry, or has competing structural interpretations, preserve all candidate cell relationships and the evidence for each. Do not choose by centroid, nearest cell, largest overlap, or an arbitrary overlap percentage alone.
7. **Preserve unassigned content.** An observation inside a logical table region but outside all supported cells remains table-region content with an explicit reason. Content outside the table region is not pulled into a nearby cell.
8. **Keep external headers distinct.** An external header remains a separate source structure linked through SD-11 header evidence; it is not silently absorbed into the first body row.
9. **Account for every observation.** Each in-scope source observation receives an explicit disposition: assigned to a cell, structural boundary, cell appearance/background, linked non-owning observation, unassigned table-region content, unresolved, or outside the table region.

**Character-level splitting**

A source span may cover multiple lines or cross a cell boundary. Preserve the original span unchanged. Where its character observations have independent geometry and a character-level partition is supported, derive cell-local fragments that reference the exact contributing character observations. Do not rewrite or split an indivisible character, infer missing characters, or discard the original span. If the character evidence does not establish a safe partition, retain the entire span as a multi-cell ownership conflict.

**Drawings and cell boundaries**

A path that represents a table rule, cell border, or region boundary is structural evidence, not ordinary cell content. A path that represents a symbol, diagram, mark, or meaningful fill may be cell content or cell appearance. A path bbox intersecting a cell does not determine which role applies. Preserve path items and paint attributes, compare them with SD-10/SD-11 boundary evidence, and retain an unresolved role where the source does not distinguish structural linework from content.

**Image placements**

Keep image-resource identity separate from each placement. A repeated resource may have several placements; a placement may include a transform, mask, or clipping relationship. Associate the placement with a cell only when its transformed footprint and source context support that relationship. Do not infer that a small image resource, mask, or repeated placement is a distinct semantic object without source evidence.

**Output**

For each source observation, retain:

- original observation reference and parent hierarchy;
- original geometry and coordinate frame;
- candidate cell references and measured spatial relationships;
- selected owner, if uniquely supported;
- assignment disposition and the rule/evidence supporting it;
- any derived character/path fragment references, without replacing the original;
- provenance and capture availability for the relevant modality.

**Status:** Required now. This is the only permitted basis for definitive source-element ownership by a cell.

### 3.2 SD-12-S2 — Ordered mixed-content composition within a cell

**Purpose:** Preserve the cell as an ordered content region rather than a flattened extraction string.

**Inputs**

- Uniquely assigned source observations and unresolved candidate relationships from SD-12-S1.
- Text ordering/grouping evidence from PD-02–PD-04.
- Mathematical/scientific structures from PD-05–PD-09.
- Image, figure, and vector structures from PD-13–PD-17.
- Cell geometry, span information, and component-local orientation from SD-10/SD-11.

**Required behavior**

1. Retain source text at its original character/span hierarchy. Preserve font, size, style flags, color, writing mode, direction, baseline, and character geometry where available.
2. Compose text into lines, paragraphs, lists, labels, and other established groups using PD-02–PD-04. Keep original extraction order distinct from any derived cell reading order.
3. Preserve mathematical/scientific content as the structured result and source relationships supplied by PD-05–PD-09. Do not replace formulas with their native flattened strings or infer mathematical meaning from cell position.
4. Preserve images, vector marks, and figures through their source references and owning structures. A text-only native extraction cannot represent these modalities completely.
5. Preserve source-provided links, annotations, and form widgets as distinct native objects. Associate one with a cell only when its source rectangle or explicit target/relationship supports that association. Retain link destinations, annotation content/appearance, and widget field/value/options where available; do not flatten them into cell text or discard them as decoration. They may carry a reference, teacher note, exercise instruction, or interactive learning content.
6. Preserve meaningful appearance where it carries source information, including color, fill, stroke, line style, and spatial placement. Do not treat every drawing as content: table rules and cell backgrounds retain their structural/appearance roles.
7. Preserve mixed ordering. Where text and graphics form one compound item, record the supported relationship among their source observations; do not create a false sequence by sorting all objects solely by their top-left coordinates or content-stream sequence number.
7. Preserve multiple independent content groups within one cell. A cell may contain a heading, explanatory prose, an equation, a list, and a figure; do not flatten them into one undifferentiated string.
8. Retain unresolved and unassigned observations alongside the supported content. A cell with some assigned content and some unresolved source observations is partial, not complete.

**Cell-local reading order**

Use the direction and grouping evidence established by the text owners and the component-local frame established by SD-10. Page-axis row/column indices remain SD-11 facts; cell-internal sequence is a separate relationship. For rotated components, derive the local reading axes without transposing original page-space geometry or changing native row/column indices.

When a cell contains several independent columns, labels, or spatial groups, preserve separate ordered groups unless source evidence establishes a single sequence. Do not force a total order over unrelated content. Where two sequences remain plausible, retain alternatives or mark the affected group unresolved.

**Content shared across structural positions**

A merged cell is one content-owning region as described by SD-11. Its content must not be copied into each covered row/column slot. Where a source observation is explicitly shared or referenced by more than one structural position, preserve one source identity and represent the supported relationships separately from ownership. If a source element appears to span multiple distinct cells and no supported shared relationship or safe character-level partition exists, preserve the competing assignments as unresolved.

**Output**

Each cell retains an ordered set of content groups and source-backed child observations, with explicit links to source identities, cell ownership, derived ordering, modality, and uncertainty. A cell may also retain unresolved candidate content and references to related table-region observations.

**Status:** Required now.

### 3.3 SD-12-S3 — Native/source content comparison and completeness accounting

**Purpose:** Expose omissions, corruption, misassignment, and unavailable modalities without silently correcting either the native extraction or the original observations.

**Comparison procedure**

1. Preserve the exact `Table.extract()` result for its table candidate, attempt, version, and row/cell position. Preserve null and empty-string values exactly as returned.
2. Compare native cell strings with source-backed text associated with the corresponding supported cell.
3. Record exact agreement and separately classify whitespace/line-break differences, ordering differences, missing source text, unmatched native text, likely character/glyph mapping differences, and text assigned to a different cell.
4. Record non-text observations that have no representation in `Table.extract()`, including drawings, image placements, meaningful fills, and mixed text/graphic structures.
5. Do not repair the native extraction from source text, or rewrite source text to match the native extraction. Any normalized comparison is a derived view; both original observations remain available.
6. Do not treat `to_markdown()`, `to_pandas()`, or other convenience projections as canonical cell content. In particular, a projection that fills empty slots to approximate spans must not erase the distinction between an empty cell, a span, and missing geometry.

**Per-cell content dispositions**

- `CELL_CONTENT_COMPLETE` — all in-scope observations for the declared and available modalities have been accounted for, ownership and internal relationships are supported, and no material source content remains unresolved.
- `CELL_CONTENT_PARTIAL` — some content is assigned, but other observations, modalities, or relationships remain unresolved or unavailable.
- `CELL_CONTENT_UNRESOLVED` — material ownership, grouping, or sequence cannot be uniquely established.
- `CELL_EMPTY_OBSERVED` — supported cell geometry exists and the relevant source modalities have been examined with sufficient coverage to establish that no content is present.
- `CELL_CONTENT_UNAVAILABLE` — required source observations or modality data are absent or inaccessible.
- `CELL_EXTRACTION_FAILED` — a relevant observation operation failed; retain the failure and its scope.
- `CELL_GEOMETRY_MISSING` — inherited from SD-11 when the positional slot has no supported cell geometry; this is not an empty cell.

An empty string from `Table.extract()`, a null slot, or the absence of captured text does not establish `CELL_EMPTY_OBSERVED`. Empty status requires evidence that the relevant modalities were available and examined. If the source includes a graphical mark, image, fill, or other non-text content, text extraction alone cannot establish emptiness.

**Modality accounting**

For each cell, record whether text, drawings, image placements, visual evidence, and any separately supplied OCR observations are available, partial, unavailable, failed, or not applicable. The overall cell disposition cannot be stronger than the evidence coverage permits. Missing image payload, absent visual review, incomplete drawing capture, or an unavailable source page must remain visible as a qualification limit.

**Table-region accounting**

Every captured source observation within a logical table region must be accounted for as cell-owned, structural boundary, cell appearance, linked non-owning evidence, unassigned table-region content, or unresolved. No observation may disappear merely because it did not fit a native cell rectangle.

**Status:** Required now.

## 4. Difficult cases and required handling

| Case | Required behavior |
|---|---|
| Ordinary text cell | Preserve character/span provenance and the source-supported line/group sequence; compare with native extraction without replacing either. |
| Multi-line or paragraph cell | Preserve line and paragraph boundaries, line direction, and supported reading sequence. |
| Multiple text groups or columns in one cell | Preserve separate ordered groups unless a single sequence is source-supported. |
| Mixed font/style cell | Retain source span and character style/geometry; style changes do not create new cells. |
| Superscripts, subscripts, Greek letters, symbols, and mathematical notation | Preserve source characters, glyph/font evidence, positional attachments, and owning structured result; do not trust a flattened string as the sole representation. |
| Lists or repeated records in one cell | Preserve item boundaries and sequence; do not turn line breaks into unrelated cells. |
| Vector symbol or diagram inside a cell | Preserve drawing path observations and supported grouping; distinguish content from table rules and backgrounds. |
| Image inside a cell | Preserve each image placement and its resource reference/transform; do not infer its meaning from the resource identifier. |
| Link, annotation, or form widget inside/overlapping a cell | Preserve it as a separate native object with its destination, content, field data and geometry; associate it with the cell only when source evidence supports the relationship. Do not turn annotation text or widget values into ordinary source prose. |
| Color or fill carries meaning | Preserve source paint attributes and cell appearance separately from text content. |
| Empty native extraction with visible graphics | Do not classify as empty; associate graphics/images where supported. |
| Empty visual cell | Require supported geometry and adequate examination of relevant modalities before declaring observed empty. |
| Merged cell | Associate content once with the supported span region; do not copy it into covered slots. |
| Source element crosses a cell boundary | Preserve competing cell candidates; split only at independently identified source-atom boundaries with traceable derived fragments. |
| Content outside all cells but inside table bounds | Retain as unassigned table-region content with its source reference and reason. |
| External header | Keep separate from body-cell content and retain the native header relationship. |
| Cell boundary or grid line | Preserve as structural evidence, not as repeated content in adjacent cells. |
| Native/source text disagreement | Retain both, classify the discrepancy, and abstain from automatic correction. |
| OCR-only content | Keep OCR provenance, geometry, confidence, and uncertainty distinct from native PDF text. |
| Rotated table/chart component | Use the SD-10 local frame for comparison and sequence; retain original page-space observations and SD-11 native indices. |
| Unsupported or unresolved topology | Do not assign content to invented cells; retain observations at the region or topology-alternative level. |
| Nested or irregular content | Preserve supported internal groupings and unresolved relationships; do not flatten or regularize. |

## 5. Invariants

1. Original page observations and their hierarchy, geometry, and provenance remain unchanged and recoverable.
2. Native `Table.extract()` output is preserved exactly and separately from source-backed cell content.
3. Cell ownership requires supported SD-10 region identity and SD-11 cell geometry/topology.
4. A source observation is never silently dropped, duplicated, rewritten, or copied between cells.
5. A derived fragment retains references to the exact original source atoms; the original observation is never replaced by the fragment.
6. A `None` slot, absent cell rectangle, empty native string, and observed empty cell remain distinct.
7. Text, mathematics, drawings, images, and meaningful appearance retain their respective evidence and ownership contracts.
8. Native extraction order, source order, and derived cell reading order remain distinguishable.
9. A merged cell owns its content once; covered positional slots do not receive copied content.
10. Table rules and boundaries are not mistaken for cell content; meaningful vector marks are not discarded as decoration.
11. A cell is not declared complete when relevant source modalities or material observations remain unavailable or unresolved.
12. Markdown, DataFrame, and other convenience exports are derived projections, never canonical source evidence.
13. Every assignment, grouping, ordering, discrepancy, and unresolved relationship is traceable to source observations and the exact native attempt where applicable.
14. No content semantics, formula meaning, or value correction is inferred merely from a cell's position or neighboring values.

## 6. Source-evidence examples

The following examples are drawn from the captured PyMuPDF 1.28.2 observations and independent source descriptions. They demonstrate design constraints; they do not constitute complete visual qualification.

| Source region | Direct observation | SD-12 consequence | Evidence boundary |
|---|---|---|---|
| `a2_p09.pdf`, Table M, formula cells | Native extraction contains multi-line formula strings. The corresponding source observations contain many character spans with font and positional differences, including mathematical symbols and script-like placement. | Preserve source characters and their geometry; compose the formula structures through PD-05–PD-09; compare the native string without treating it as a faithful formula serialization. | The extracted string and source spans are both evidence; exact formula structure requires the owning mathematical evidence and, where ambiguous, visual review. |
| `a2_p09.pdf`, Table O, symbol columns | The two symbol cells have empty native extracted strings. The source page observations nevertheless contain image placements and numerous drawing observations intersecting those cells. The intersecting drawing counts include structural linework and are not counts of semantic symbols. | This is a direct counterexample to treating empty `Table.extract()` output as empty cell content. Preserve image placements, vector paths, component-name text, and the source-supported pairing between each name and its graphical symbol. | Exact symbol appearance and the grouping of path fragments require source-image review; a placement or path bbox alone does not identify the symbol. |
| `a2_p09.pdf`, Table N, resistor color code | Cells contain ordered lists of color names, digits, multipliers, and tolerance entries. Multiplier text includes raised exponent characters in the source. | Preserve the lists and character-level positional evidence; do not flatten each cell into an unordered string or infer missing values for gold/silver rows. | Source typography and any color appearance must remain distinct from the text projection. |
| `a2_p09.pdf`, Table P, resistivities | Three category groups contain multi-line substance/value lists, scientific notation, and units. The extracted hard-rubber range appears with repeated endpoints in the independent transcription baseline. | Preserve each source text run and exponent relationship; report the apparent value discrepancy rather than silently correcting it. | The independent description is provisional; the original page image must adjudicate the disputed value. |
| `t_quantities.pdf`, Table C | The source description identifies five columns and shared unit cells, including a joule cell associated with several energy quantities. A 1.28.2 mixed-strategy candidate returns a 42×5 result, while other attempts produce materially different or unusable projections. | Preserve the candidate text and source observations, but do not assign definitive content to a topology until SD-11 accepts the relevant cell boundaries and spans. A supported shared cell owns its content once and retains its row relationships. | The 42×5 candidate is a topology hypothesis, not proof that every row/cell boundary or shared-cell relationship is correct. |
| `t_periodic.pdf`, main and detached series regions | The source contains element entries composed of atomic number, symbol, name, and mass. The logical chart has a main grid and a detached series component with a component-local orientation. | Preserve each element's constituent observations and their within-cell grouping. Use the SD-10 local frame for spatial interpretation; retain the two region components and their source-backed logical relationship. | The independent description does not transcribe every mass and group coordinate; exact per-element content needs source-image adjudication. |
| `a2_p19.pdf`, Tables JJ and KK | The source inventory identifies tables that the default native attempt does not return as separate candidates. | Do not manufacture cells or assign observations to unsupported topology. Keep relevant source observations with the unresolved source region until SD-10/SD-11 evidence supports cell ownership. | Absence of a native candidate does not mean absence of source content. |
| `bigler_p314.pdf` and `e_equations.pdf`, framed panels | Some native attempts produce table-like candidates over framed page panels that are not semantic tables. | SD-12 does not reconstruct cell content merely because a native candidate exposes rows/cells. It requires an SD-10 accepted logical table region first. | Candidate geometry is not proof of a table or of cell ownership. |

### 6.1 Observed limits of the 1.28.2 evidence

- The 1.28.2 records preserve native table extraction results and source page observations, but a successful native extraction does not establish that every source glyph, graphical mark, image, or cell relationship is represented.
- The source-observation record may expose image placement metadata without making the image's semantic content self-evident. Resource identity, placement, and visible interpretation remain separate facts.
- Drawing bboxes can overlap a cell because they represent grid rules, borders, or paths extending through several regions. Intersection counts must not be reported as counts of cell content objects.
- A source description may identify a plausible reading but remain provisional. It cannot resolve an exact glyph or visual value where the original page is the authority.
- The captured 1.28.2 cell-text observations do not by themselves establish equivalent text extraction or source-to-cell assignment behavior in another PyMuPDF version.

## 7. Validation requirements

Validation must establish source-to-cell ownership, mixed-content preservation, ordering, completeness accounting, and abstention. Controlled synthetic documents should isolate specific cases; diverse independently sourced documents should assess generality. Previously examined examples may be regression cases but must not be the sole evidence.

| Case | Required evidence |
|---|---|
| Ordinary text | Source characters/spans map to the supported cell; native extraction is retained and discrepancies are classified. |
| Multi-line and paragraph content | Line/paragraph boundaries and source order remain recoverable; derived reading order is separately evidenced. |
| Mixed typography and glyphs | Character identity, font/style evidence, and positional attachments survive; no unsupported normalization occurs. |
| Mathematical/scientific content | Formula structure and source references remain traceable; flattened extraction is not treated as the canonical expression. |
| Lists and repeated records | Item membership and sequence remain intact within the cell. |
| Vector symbol content | Meaningful paths are retained and grouped only with source support; grid lines are not duplicated as content. |
| Image content | Placement identity, transform, resource reference, and any mask relationship are preserved; missing image payload remains unavailable rather than guessed. |
| Color/fill content | Meaningful appearance is preserved independently of text and boundary geometry. |
| Empty cell | Observed empty is distinguished from empty native text, missing geometry, unavailable modalities, and failed capture. |
| Merged/shared cell | Content is owned once by the supported span and is not copied into covered slots. |
| Boundary-crossing source element | Competing ownership is preserved; any character-level fragment retains exact source references. |
| Unassigned table-region content | Content inside the logical region but outside cells remains visible and accounted for. |
| External header | Header content and body content remain separate with their source relationship. |
| Rotated component | Cell assignment and internal order use the local frame without mutating page-space observations or native indices. |
| Unresolved topology | No definitive cell assignment or invented content structure is emitted. |
| Native/source discrepancy | Missing, unmatched, reordered, glyph-mapped, whitespace, and non-text differences are separately reported. |
| Modality unavailable or failed | The cell cannot be marked complete; the unavailable/failed modality and affected region are explicit. |
| Negative table candidate | A framed non-table region does not receive cell content merely because a native attempt returned a candidate. |
| Serialization | Markdown/DataFrame projections do not mutate or replace source observations or ordered cell content. |

Measure separately:

- source-element-to-cell assignment precision and unresolved-assignment rate;
- source observations accounted for, including unassigned and structural observations;
- content completeness by modality;
- duplicate ownership and lost-observation rates;
- text ordering and grouping fidelity;
- mathematical/graphic/image preservation and relationship fidelity;
- native/source text discrepancy categories;
- false cell-content assignment in non-table or false-positive regions.

A matching extracted string or rendered Markdown table is not sufficient evidence of cell-content fidelity.

## 8. Resolved design decisions and explicit deferrals

| Question | Decision | Disposition |
|---|---|---|
| Is `Table.extract()` the canonical cell content? | No. Preserve it exactly as a native text projection and compare it with source-backed content. | Required now |
| Does an empty native string establish an empty cell? | No. Empty status requires supported cell geometry and adequate examination of all relevant source modalities. | Required now |
| What establishes cell ownership? | A supported SD-10 region and SD-11 cell, plus unique source-backed geometric and structural evidence. Overlap alone is insufficient. | Required now |
| Can one source span be assigned to multiple cells? | Preserve the original span once. Derive fragments only from independently identified source atoms; otherwise retain competing assignments as unresolved. | Required now |
| How are merged cells handled? | One content owner for the supported span region; no copying into covered positional slots. | Required now |
| How are vector paths and images treated? | Preserve source paths, image resources, and placements separately. Distinguish content from cell rules/backgrounds; require source support for semantic grouping. | Required now |
| Which order is authoritative? | Preserve native/source order and derive cell reading order separately from PD-02–PD-04 evidence and cell-local geometry. | Required now |
| How are mathematical and graphical structures represented? | Consume the owning PD structures and retain source references; do not reconstruct their internal semantics in SD-12. | Required now |
| When is cell content complete? | Only when every in-scope observation and relevant modality is accounted for and no material ownership or sequence conflict remains. | Required now |
| Can content be assigned when topology is unresolved? | No. Retain it at region/topology-alternative level until a supported cell exists. | Required now |
| Does 1.28.2 evidence establish behavior in another version? | No. The evidence is version-bound; matched source-to-cell comparisons are required before claiming parity. | Evidence limitation |

**Deferred**

- OCR-based discovery or interpretation of content not represented in the captured source modalities. Trigger: an explicitly scoped source case whose required content is unavailable from the existing observations.
- Automatic semantic interpretation or correction of table values, units, formulas, or domain-specific labels. Trigger: a separately owned requirement with independent source evidence and a defined semantic authority.
- Automatic grouping of ambiguous vector fragments into symbols or diagrams. Trigger: a concrete source case where existing drawing/image observations and visual evidence do not establish the grouping.
- General-purpose inference of reading order for arbitrary two-dimensional cell layouts. Trigger: a demonstrated cell layout that cannot be handled by the owning text-order and geometry evidence while preserving alternatives.
- Cross-page cell-content joining. Cross-page continuity remains with PD-19; SD-12 retains page-local content and provenance.
- Arbitrary non-orthogonal or projective cell transforms. Trigger: a concrete source example not covered by SD-10's established page/component coordinate model.

These deferrals do not permit loss of source observations or silent promotion of incomplete content to complete.


### 8.1 Adversarial review — instructional completeness and bounded cell ownership (2026-12-07)

This solution exists to preserve the material a student is expected to study. A cell may contain more than a string: explanatory prose, worked examples, equations, lists, symbols, diagrams, images, meaningful appearance, or source-provided navigation. Preserve these source-backed elements and their relationships, but do not manufacture a semantic interpretation merely to make a table look regular. The smallest sufficient result is the original evidence plus supported cell ownership and a usable within-cell grouping/order; unresolved content remains visible as unresolved.

**Review finding SD12-R1 — native interactive objects were not explicit in the cell-content contract.** SD-11 captures links, annotations and widgets, but SD-12's modality inventory did not explicitly say how they participate in cell ownership and completeness. The S2 behavior and difficult-case matrix now require preserving these as separate native objects and associating them only where their own geometry or explicit relationship supports it. This protects links to referenced material, annotations/teacher notes, and interactive exercise fields without merging them into ordinary cell prose.

**Review finding SD12-R2 — do not over-require visual review.** Visual evidence is necessary when it is the only available way to resolve material image/vector content, appearance, glyph ambiguity, or a disputed boundary/relationship. It is not a universal prerequisite for every ordinary text-only cell when the captured source modalities and ownership evidence are otherwise sufficient. Cell completeness is bounded by the modalities relevant to that cell and the declared capture coverage; an unavailable or failed relevant modality still prevents a complete disposition.

**Review finding SD12-R3 — preserve context without inventing cell content.** A table's title, caption, external header, footnote, axis/group label, and explanatory prose may be essential to learning while remaining outside the cell grid. SD-12 must preserve their source identity and the relationship established by the owning PD-16/PD-18/PD-19 rules, not copy them into cells or drop them because they fall outside the table bbox. Cross-page continuation remains with PD-19.

**Review finding SD12-R4 — cell order is not the whole study sequence.** Preserve the distinction among native extraction order, cell-local reading order, row/column topology, and the table's position in page/document reading order. A rotated component changes the spatial comparison frame, not native page geometry or native row/column indices. When independent cell groups have no supported total sequence, retain the groups rather than forcing a false linear order.

**Disposition:** SD-12 now explicitly covers ordinary and mixed instructional content, links/annotations/widgets, source-supported cell ownership, contextual relationships, modality-aware completeness, and abstention. It remains dependent on SD-10 boundary/region evidence and SD-11 capture coverage. Source-specific visual review and end-to-end student-facing qualification remain open; this design update does not claim those activities have been performed or authorize runtime implementation.

## 9. Change history

- **2026-12-05:** Initial proposal covering native cell-text preservation, source-element association, mixed content, and open questions.
- **2026-12-06:** Completed the solution decisions for unique cell ownership, character-level partitioning, vector/image content, merged/shared cells, cell-local ordering, modality completeness, native/source discrepancy accounting, and explicit abstention. Added source-grounded 1.28.2 examples and version/evidence limitations.

- **2026-12-07:** Adversarial review added explicit handling for links, annotations and form widgets; clarified modality-aware visual evidence, instructional context, and the distinction between cell-local and document reading order.
