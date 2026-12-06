# SD-11 — Table Topology Reconstruction

> **Working Solution Design — 2026-12-05**
>
> Reconstruct and preserve the row, column, and cell organization reported by PyMuPDF, including irregular and unresolved structures. Native topology is evidence from a versioned detector; it is not permission to regularize the source into a convenient grid.

## Design status

| Field | Value |
|---|---|
| Parent Problem Definition | PD-11 — Table Topology Reconstruction |
| Group | Table Reconstruction (PD-10–PD-12) |
| Status | Proposed; native capability inventory established; validation remains |
| Implementation | No production changes authorized |

## 1. Problem context and evidence boundary

PD-11 starts with table-region candidates and boundary evidence from SD-10. It establishes how those candidates are organized into rows, columns, cells, spans, headers, and irregular structures.

PyMuPDF 2.2's `Table` exposes `row_count`, `col_count`, `rows`, `cells`, and `header`; `find_tables()` also provides optional grid refinement and layout/line candidate fusion. Preserve and assess those native outputs before considering any additional topology reconstruction.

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
| `find_tables(refine=True)` | Optional native grid refinement using page text and background shading; can split merged rows/columns and reconstruct merged cells and headers. |
| `find_tables(union=True)` | Optional fusion of layout-analyzer grids and line-based candidates. |

Framework reference: [PyMuPDF Page API — Tables and Related Classes](https://pymupdf.readthedocs.io/en/latest/page.html).

The documentation describes `TableHeader.external` as indicating whether header cells are outside the table body. When external, those header cells are not part of the cells identified by the table finder; when false, the first table row is the header. Preserve this native distinction rather than assuming all headers occupy the first row.

## 3. Topology reconstruction algorithm

### 3.1 Preserve the native topology exactly

For each SD-10 table candidate and each native detection attempt:

1. Preserve `row_count` and `col_count`.
2. Preserve the native ordered `rows` collection.
3. Preserve each row's bounding box and ordered cell entries.
4. Preserve every cell rectangle and every `None` entry at its original row/column position.
5. Preserve the native `Table.cells` collection separately; do not assume it can replace the row-oriented structure.
6. Preserve header bounds, header cell bounds, names, and `external` state.
7. Preserve the exact PyMuPDF version, arguments, and relationship to the SD-10 candidate.

Materialize the result while the owning Page is valid. Do not retain live TableFinder/Table objects as the canonical representation.

### 3.2 Preserve baseline and refined topologies as alternatives

When `refine=True` is evaluated:

- Retain the baseline topology from the same candidate/configuration without refinement.
- Retain the refined topology independently.
- Record which row/column boundaries were added, removed, or moved, and which cells were split or reconstructed.
- Preserve differences in header metadata and `None` slots.
- Do not overwrite the baseline or assume the refined result is correct merely because it is more regular.

Likewise, topology from `union=True` remains attributable to the union attempt. Do not silently merge its cells into another attempt's grid.

### 3.3 Interpret cell slots conservatively

A slot with a cell rectangle establishes that the native result reports a cell region at that position. A `None` slot establishes only that the native result has no cell rectangle there.

Do not automatically interpret `None` as any one of the following:

- a merged-cell continuation;
- an intentionally absent cell;
- a geometrically missing cell;
- an empty cell;
- a detection failure.

Those interpretations require additional evidence. Preserve the raw slot and record a separate assessment when source geometry or a refined native result supports one.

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
- row and column indices as reported;
- cell bounds and adjacency/overlap relationships;
- gaps and irregular extents;
- cells spanning multiple apparent row/column positions where native evidence establishes them;
- nonuniform row heights and column widths;
- unresolved or conflicting boundaries.

Do not invent a regular grid from a few aligned text positions. Do not split or merge cells merely to produce a rectangular matrix.

### 3.5 Header treatment

Preserve PyMuPDF's header object without treating its text as semantic proof:

- `header.names` are the native header strings.
- `header.cells` are the associated header cell bounds.
- `header.bbox` is the header extent.
- `header.external` distinguishes an external header from a header represented by the first table row.

A column label, repeated row label, section title, or first data row may be visually or structurally ambiguous. SD-11 records the native header assessment and any conflict; it does not infer business meaning or hierarchy from wording.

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

## 7. Open questions

1. Which topology cases are sufficiently handled by PyMuPDF 2.2 `refine=True`, and which remain unresolved?
2. What source evidence is sufficient to distinguish a merged cell from an absent cell or detector omission?
3. How should the canonical topology represent a cell that overlaps or conflicts with another native cell candidate?
4. Does the canonical contract need explicit header hierarchy, or is preserving native header metadata and source geometry sufficient initially?

## 8. Dependencies

PD-00, PD-02–PD-04, PD-10, PD-12, PD-20–PD-22. SD-11 provides traceable topology; it does not own cell content.
