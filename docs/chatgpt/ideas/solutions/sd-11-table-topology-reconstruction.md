# SD-11 — Table Topology Reconstruction

> **Working Solution Design — 2026-12-05**
>
> Reconstruct and preserve the row, column, and cell organization reported by PyMuPDF, including irregular and unresolved structures. Native topology is evidence from a versioned detector; it is not permission to regularize the source into a convenient grid.

## Design status

| Field | Value |
|---|---|
| Parent Problem Definition | PD-11 — Table Topology Reconstruction |
| Group | Table Reconstruction (PD-10–PD-12) |
| Status | Solution design complete for topology preservation, span evidence, and orientation-aware indexing; visual source adjudication and implementation qualification remain |
| Implementation | No production changes authorized |

## 1. Problem context and evidence boundary

PD-11 starts with table-region candidates and boundary evidence from SD-10. It establishes how those candidates are organized into rows, columns, cells, spans, headers, and irregular structures.

PyMuPDF 1.28.2 and 2.2 expose the same core Table topology surfaces used here: row_count, col_count, rows, cells, and header. Both captured versions also expose refined placements, header_rows, and section_rows when refinement populates them. The material version difference in the seven-page comparison is primarily candidate selection under the 2.2 layout-gated default, not a change in the captured pure-line or refined topology structures. Preserve each native attempt and its exact version/configuration.

The objective is not to force every candidate into a complete rectangular grid. Empty cells, missing cell geometry, merged cells, and unresolved topology are distinct conditions.

### 1.1 Evidence roles

Keep these separate:

1. **Source geometry:** original drawing paths, text positions, fills, and page coordinates.
2. **Native topology:** rows, columns, cell rectangles, `None` slots, header metadata, and refined results reported by PyMuPDF.
3. **Derived topology assessment:** explicit relationships or alternatives supported by comparison of native results and source observations.
4. **Canonical topology:** a traceable representation that preserves irregularity and unresolved slots.

A cell rectangle is not a source object in the PDF. It is a geometric result of table detection. A row/column index is a structural position in that result, not semantic meaning.

### 1.2 Ownership boundaries

- PD-10 owns table candidate discovery and table-region boundary evidence.
- PD-11 owns row, column, cell, span, and header topology.
- PD-12 owns content-to-cell association and cell-internal content.
- PD-02–PD-04 own text ordering, grouping, and geometry within cells.
- PD-05–PD-09 own mathematical/scientific notation inside cells.
- PD-13–PD-17 own image, figure, and vector content evidence.
- PD-20–PD-22 own ambiguity, provenance, and completeness.

SD-11 must not reconstruct cell text or decide the semantic meaning of a header.

## 2. PyMuPDF capabilities

| Capability | Native information to preserve |
|---|---|
| `Table.row_count` / `col_count` | Number of rows and columns in the detected table. |
| `Table.rows` | Ordered row objects; each row exposes a bounding box and its cells. |
| `Table.cells` | Cell bounding boxes; entries may be `None`. |
| `Table.header` | Header bounding box, per-column header cell bounds, names, and `external` state. |
| Refined `placements`, `header_rows`, `section_rows` | Optional refine-derived attributes observed in both captures but not listed in the documented public Table attribute contract. When available, placements is a row-major SpanCell structure with bounds, text projection, colspan, rowspan, and tag; row widths may vary. Preserve each field and its availability state, but do not make these attributes prerequisites or assume they are stable across versions. |
| `find_tables(refine=True)` | Optional native grid refinement using page text and background shading; can split merged rows/columns and reconstruct merged cells and header/span placements. |
| `find_tables(union=True)` | Optional fusion of layout-analyzer grids and line-based candidates. Its output is a derived attempt, not independent source confirmation. |
| `Table.to_markdown()` and observed `to_html()` | Convenience projections. Preserve when available, but do not use as canonical slot topology or infer source semantics from markup. `to_html()` is captured as an optional observed method, not assumed as part of the documented public Table contract. |

Framework reference: [PyMuPDF Page API — Tables and Related Classes](https://pymupdf.readthedocs.io/en/latest/page.html).

The documentation describes `TableHeader.external` as indicating whether header cells are outside the table body. When external, those header cells are not part of the cells identified by the table finder; when false, the first table row is the header. Preserve this native distinction rather than assuming all headers occupy the first row.

## 3. Topology reconstruction algorithm

### 3.1 Preserve the native topology exactly

For each SD-10 table candidate and each native detection attempt:

1. Preserve `row_count` and `col_count`.
2. Preserve the native ordered `rows` collection.
3. Preserve each row's bounding box and ordered cell entries.
4. Preserve each row's ordered cell-slot array, including every `None` entry at its original row/column position. This is the positional slot view.
5. Preserve the native `Table.cells` sequence separately. It may be a compact list of non-null rectangles and its ordering is not a stable row/column index; never reconstruct slot positions from this sequence.
6. Preserve header bounds, header cell bounds, names, and `external` state, plus header_rows and section_rows when exposed.
7. Preserve refined placements independently when populated, including row widths and each SpanCell's bbox, colspan, rowspan, tag, status, and text projection. Also preserve header_rows and section_rows when exposed. Record AVAILABLE, NOT_POPULATED, UNAVAILABLE, and FAILED distinctly; do not treat an absent optional attribute as an empty structure. Do not overwrite rows or Table.cells with placements.
8. Preserve the exact PyMuPDF version, arguments, and relationship to the SD-10 candidate.

Materialize the result while the owning Page is valid. Do not retain live TableFinder/Table objects as the canonical representation.

### 3.2 Preserve baseline and refined topologies as alternatives

When `refine=True` is evaluated:

- Retain the baseline topology from the same candidate/configuration without refinement.
- Retain the refined topology independently, including placements, header_rows, and section_rows.
- Record which row/column boundaries were added, removed, or moved, and which cells were split or reconstructed.
- Preserve differences in row slot arrays, Table.cells ordering, header metadata, None slots, and explicit span attributes.
- Do not overwrite the baseline or assume the refined result is correct merely because it is more regular. Refinement can increase row/column counts while damaging text grouping.

Likewise, topology from `union=True` remains attributable to the union attempt. Do not silently merge its cells into another attempt's grid. The public Page/Table API reference documents bbox, cells, rows, counts, header, extract, and Markdown/Pandas projections, but does not document placements, header_rows, section_rows, or to_html(); treat those additional fields as optional observed extensions until their public stability is documented ([Page API](https://pymupdf.readthedocs.io/en/latest/page.html)).

### 3.3 Interpret cell slots conservatively

A slot with a cell rectangle establishes that the native result reports a cell region at that position. A `None` slot establishes only that the native result has no cell rectangle there.

Do not automatically interpret `None` as any one of the following:

- a merged-cell continuation;
- an intentionally absent cell;
- a geometrically missing cell;
- an empty cell;
- a detection failure.

Those interpretations require additional evidence. Preserve the raw slot and record a separate assessment when source geometry supports one. A populated placements entry with colspan or rowspan is a native span hypothesis, not independent source evidence; verify it against the original drawing/text geometry before accepting a span.

An observed example demonstrates why the projections must remain separate: A2 page 9 Table M reports row_count=3 and col_count=3. Its rows contain three row-major slot arrays of width three, while Table.cells contains only six non-null rectangles. After refine, placements has row widths [1, 3, 2], a title cell with colspan=3, and a body cell with rowspan=2. The flattened Table.cells order also changes between baseline, union, and refined attempts. The row slot arrays preserve positional None entries; placements supplies an explicit native span interpretation; neither alone proves source semantics. Do not zip Table.cells to row/column indices.

Similarly, distinguish:

- **Geometric cell with no extracted text** — a cell region exists, but no text was returned.
- **No cell geometry** — no rectangle was returned for the slot.
- **Text outside reported cells** — text exists in the table candidate region but has no established cell owner.
- **Unobserved or unavailable content** — capture did not establish whether content exists.
- **Failed extraction** — the relevant observation operation failed.

Never fill a missing cell by copying a neighboring value. PyMuPDF's Markdown export can optionally fill `None` values to approximate row/column spans; that convenience projection is not canonical topology.

### 3.4 Establish row and column relationships

Use the native row/cell ordering and geometry as primary evidence. Compare the row and cell rectangles with independent source geometry when needed.

Preserve:
- row and column indices as reported in the native page-axis frame;
- cell bounds and adjacency/overlap relationships;
- gaps and irregular extents;
- cells spanning multiple apparent row/column positions where native placement metadata and source evidence support them;
- nonuniform row heights and column widths;
- unresolved or conflicting boundaries.

Consume the component-local orientation frame established by SD-10. Keep native page-axis row/column indices and geometry immutable. If the local frame rotates the component axes, record a separate mapping from native page-axis rows/columns to local structural axes; do not transpose or renumber the native arrays in place. For the periodic chart, the page-axis 18×7 main grid and 14×2 detached grid map under the quarter-turn local frame to the described seven-period/eighteen-group and two-by-fourteen series organization. That mapping is derived and traceable; it is not a change to the native table indices.

Do not invent a regular grid from a few aligned text positions. Do not split or merge cells merely to produce a rectangular matrix.

### 3.5 Header treatment

Preserve PyMuPDF's header object without treating its text as semantic proof:

- `header.names` are the native header strings.
- `header.cells` are the associated header cell bounds.
- `header.bbox` is the header extent.
- `header.external` distinguishes an external header from a header represented by the first table row.

A column label, repeated row label, section title, or first data row may be visually or structurally ambiguous. Preserve header_rows and section_rows as native annotations alongside the header object, but do not equate them with semantic heading hierarchy. SD-11 records the native header assessment and any conflict; it does not infer business meaning or hierarchy from wording.

### 3.6 Outcomes

Use explicit states such as:

- `TOPOLOGY_PRESERVED` — native row/cell organization retained.
- `TOPOLOGY_REFINED` — a separate native refined topology is available.
- `TOPOLOGY_IRREGULAR` — native output contains nonuniform or missing cell geometry.
- `TOPOLOGY_CONFLICT` — baseline, refined, or source evidence disagree.
- `TOPOLOGY_PARTIAL` — only part of the candidate has supported cell organization.
- `TOPOLOGY_UNRESOLVED` — available evidence cannot establish a unique topology.
- `TOPOLOGY_UNAVAILABLE` / `TOPOLOGY_FAILED` — native topology is unavailable or the operation failed.

Do not convert unresolved topology into a regular grid with guessed cells.

## 4. Difficult cases and required handling

| Case | Required behavior |
|---|---|
| Regular grid | Preserve native rows, columns, and cell geometry. |
| Merged cells | Preserve baseline and refined results; represent spans only when supported. |
| Missing or `None` cell slots | Preserve slot position and unresolved meaning; do not fill values. |
| Empty cells | Keep geometric presence distinct from absent cell geometry and absent text. |
| Unequal row heights/column widths | Preserve actual geometry; do not normalize dimensions. |
| Borderless table | Preserve text-strategy topology and its provenance. |
| Multi-level or external header | Preserve header cells, bounds, names, and external state without inventing hierarchy. |
| Repeated row labels or section rows | Preserve as cell content; do not automatically reclassify as headers. |
| Ragged/irregular table | Preserve missing geometry and nonuniform rows rather than impose a rectangular grid. |
| Nested table candidate | Preserve overlapping candidate/topology evidence; do not flatten nested structures without support. |
| Table split across pages | Keep page-local topology; cross-page association belongs to PD-19. |
| Conflicting strategies/refinement | Retain each topology and explicit differences; abstain from unsupported selection. |
| Flattened Table.cells order differs | Preserve the sequence exactly as a separate native projection; use rows[].cells for positional slots and never align by array index. |
| Refined placements with spans | Preserve row-major placements and span fields as a separate native hypothesis; accept spans only with source support. |
| Rotated chart component | Preserve page-axis topology and apply SD-10's local-frame mapping as a separate derived axis interpretation. |
| Layout-gated candidate changes | Treat the changed candidate set as an SD-10 region-selection issue; do not use its dimensions to rewrite a previously preserved pure-line topology. |

## 5. Invariants

1. Native row, column, cell, and header output is preserved exactly before interpretation.
2. `None`, empty geometry, empty text, unavailable content, and extraction failure are distinct.
3. Baseline and refined topologies are never destructively merged.
4. No cell, row, column, span, or header is invented to regularize output.
5. A header label is not semantic meaning.
6. No convenience export that fills empty cells is used as the canonical source.
7. Every derived topology relationship traces to native output and/or source observations.

## 6. Validation requirements

Use controlled synthetic documents to isolate topology cases and diverse independent documents to assess generalization. Previously encountered examples may supplement validation as regression cases, but must not be its sole evidence.

| Case | Evidence required |
|---|---|
| Regular grid | Row/column counts and cell bounds compared with source construction. |
| Merged cells | Baseline/refined differences and span correctness recorded. |
| `None` slots | Slot preserved; no unsupported fill or copied content. |
| Empty vs missing cell | Distinction preserved in canonical output. |
| Irregular topology | No forced rectangular completion. |
| Multi-level/external header | Native header bounds, names, and external state retained. |
| Unequal dimensions | Actual cell geometry retained without normalization. |
| Text/drawing disagreement | Conflict represented without silently selecting one topology. |
| Cross-page fragments | Page-local topology remains separate. |
| Version/configuration change | Native topology tied to exact PyMuPDF version and invocation. |

Measure cell-boundary agreement, row/column assignment, span reconstruction, and false cell creation separately. A regular-looking grid is not evidence of fidelity.

## 7. Resolved design decisions and explicit deferrals

| Question | Decision | Disposition |
|---|---|---|
| Is refine=True authoritative for merged-cell topology? | No. Preserve baseline and refined structures independently. Accept a span only when the refined placement claim is supported by source geometry; otherwise retain TOPOLOGY_CONFLICT or TOPOLOGY_UNRESOLVED. | Required now |
| How is a merged cell distinguished from an absent cell or detector omission? | A None slot alone is insufficient. Use row-slot position, explicit refined colspan/rowspan when available, adjacent cell geometry, source ruling/whitespace, and visual evidence. If these do not establish one interpretation, preserve the slot as unresolved. | Required now |
| Which native representation owns positional slot identity? | rows[].cells is the positional row-major slot view. Table.cells is preserved separately as a native geometry sequence, never treated as a slot-indexed matrix. placements is a separate span-aware refined view. | Required now |
| How are overlapping/conflicting cell candidates represented? | Retain each candidate topology and the overlap/conflict relation. Do not merge, clip, or choose one merely to create a valid matrix. The selected topology remains unresolved until source evidence distinguishes them. | Required now |
| Is semantic header hierarchy reconstructed here? | No. Preserve header, header_rows, section_rows, and source geometry. Do not infer hierarchy from label wording or row position; semantic interpretation belongs outside PD-11. | Required now |
| How are rotated table axes represented? | Keep native page-axis indices and geometry; consume SD-10's component-local frame through a separate axis mapping. Never mutate or transpose the native observations. | Required now |
| What does cross-version agreement establish? | It establishes only that the captured 1.28.2 and 2.2 pure-line baseline/refined projections match on these seven pages. It does not establish corpus-wide equivalence or visual correctness. | Evidence limitation |

**Deferred:** automatic semantic header hierarchy; automatic span inference when native placement metadata and source geometry conflict; arbitrary non-orthogonal/projective table transforms; and cross-page topology joining. Each requires a concrete source case and belongs to the owning problem boundary before it is added.


## 8. Dependencies

PD-00, PD-02–PD-04, PD-10, PD-12, PD-20–PD-22. SD-11 provides traceable topology; it does not own cell content.


## 9. Matched 1.28.2 and 2.2 topology evidence — 2026-12-06

The 1.28.2 full artifacts and 2.2 focused artifacts share a directly comparable pure-line path. Across all seven pages, the 1.28.2 default table outputs and 2.2 pure-line outputs match across every materialized topology/content projection captured: bbox, row_count, col_count, cells, rows, header, extract, to_markdown, placements, header_rows, section_rows, and to_html. The 1.28.2 and 2.2 refined pure-line outputs also match across those fields. This establishes fixture-bounded structural continuity for the pure-line path, not source correctness or general cross-version compatibility.

The 2.2 default layout-gated path is not topology-equivalent to the 1.28.2 default:
- A2 page 9 returns only Tables O/P rather than all four source tables M/N/O/P.
- A2 page 19 returns one 51×13 page-spanning candidate, while the 1.28.2 and 2.2 pure-line path returns only Table LL at 10×2.
- The periodic chart returns only the 18×7 main component and misses the detached 14×2 component.
- The quantities page returns a 39×8 candidate, while the source description identifies a five-column Table C and the line-based path returns none.
- The layout-gated path suppresses the framed-panel false positives on Bigler and equations that remain in the pure-line results.

These are SD-10 candidate-selection differences. SD-11 must not infer that the 51×13, 39×8, or other changed candidate dimensions are the correct source topology. Candidate matching and source-supported region boundaries are decided under SD-10 before a topology is selected here.

**Refinement evidence.** The same topology changes appear in both versions:
- A2 page 9 Table N changes from 4×3 to 14×6.
- A2 page 19 Table LL changes from 10×2 to 23×3.
- The periodic chart's main and detached components change from 18×7 + 14×2 to 19×14 + 20×4.

The periodic refined extraction contains the strings Er rbium and Fm rmium in both versions. This is evidence that refinement can degrade cell text grouping even when the structural projections are version-identical. Preserve the original extraction and every refined projection; PD-12 owns content interpretation and correction.

**Span and slot evidence.** A2 page 9 Table M is a concrete topology contract example:
- row_count=3 and col_count=3;
- three row records, each with three positional cell slots, including None;
- six non-null rectangles in Table.cells, which is not a nine-slot matrix;
- refined placements with row widths [1, 3, 2];
- a first-row title placement with colspan=3;
- a body placement with rowspan=2;
- header.external=false and header_rows=1.

The evidence shows that row-slot arrays, the flattened Table.cells sequence, header metadata, and refined placements are distinct native projections. The flattened sequence changes ordering under some union/refine attempts. Never infer positional indices from Table.cells; never infer a span from None alone; never promote the placements span to source truth without independent geometry support.

**Other unresolved topology examples.**
- A2 page 19's source inventory has three tables. The 1.28.2 full matrix does not isolate JJ and KK: the text strategy returns one page-wide candidate, while vertical-text/horizontal-lines returns two broad candidates. The 2.2 focused layout candidate merges the page region and the pure-line path still finds only LL. Keep JJ and KK as unresolved source components; do not synthesize their topology from the broad candidates.
- Table C on t_quantities is described as five columns. The 1.28.2 vertical-text/horizontal-lines attempt returns 42×5, while the 2.2 layout-gated default returns 39×8 and the pure-line path returns none. The five-column result is a candidate hypothesis, not an accepted topology; source edge/cell visual adjudication is still required.
- The periodic chart's page-axis grids are 18×7 and 14×2. The component-local orientation mapping described by SD-10 provides the separate semantic axis interpretation. The refined 19×14 and 20×4 grids are not accepted merely because they expose more cells.

The 1.28.2 full matrix contains 57 attempts per page; the 2.2 capture is focused and does not include the same mixed-strategy, lines_strict, tolerance, or paths-reuse matrix. Do not infer that an unrun 2.2 attempt failed or that a 1.28.2 mixed-strategy result will transfer to 2.2. The 2.2 release-note fixes for lines_strict phantom rows and to_pandas header mutation were not exercised in the focused capture; they remain targeted regression cases, not verified topology improvements.

**Topology acceptance rule:** accept a selected topology only when (a) its parent SD-10 region component and coordinate frame are supported, (b) row and column boundaries are independently supported or explicitly represented as unresolved, (c) each positional slot and any span claim is traceable to native output and source observations, and (d) header/section annotations remain distinct from semantic interpretation. Otherwise preserve the competing native topologies and report the precise unresolved rows, columns, cells, spans, or boundaries. No regularization is permitted to conceal the conflict.


## 10. Change history

- **2026-12-05:** Initial topology design; native rows, cells, headers, missing slots, and refinement alternatives defined.
- **2026-12-06:** Completed the topology decisions for positional row slots, flattened Table.cells handling, refined SpanCell placements, header/section annotations, and orientation-aware axis mapping.
- **2026-12-06:** Added matched 1.28.2/2.2 topology evidence, including exact pure-line and refined-output agreement across seven pages, refinement-induced topology changes, and unresolved A2 page 19 and quantities-table alternatives. Visual source qualification remains open.
