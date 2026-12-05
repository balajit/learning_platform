# SD-12 — Table Cell Content Reconstruction

> **Working Solution Design — 2026-12-05**
>
> Associate original page observations with supported table cells while preserving each cell's complete content and internal structure. PyMuPDF's cell-text extraction is a useful native projection, but it is not a substitute for source-level text, geometry, graphics, or provenance.

## Design status

| Field | Value |
|---|---|
| Parent Problem Definition | PD-12 — Table Cell Content Reconstruction |
| Group | Table Reconstruction (PD-10–PD-12) |
| Status | Proposed; native capability inventory established; validation remains |
| Implementation | No production changes authorized |

## 1. Problem context and evidence boundary

PD-12 starts with table candidates and topology from SD-10 and SD-11. It establishes which source observations belong to each cell and reconstructs the cell's content without flattening or losing internal structure.

PyMuPDF provides `Table.extract()`, which returns cell text as a list of lists of strings. It also provides `to_markdown()` and `to_pandas()` convenience projections. These are useful native capabilities, but a string projection cannot by itself preserve the complete source hierarchy, character-level provenance, geometry, vector marks, images, or embedded mathematical structure.

The reader must retain the native extraction result and independently associate the original page observations with cells. It must not treat the extracted string as the sole canonical content.

### 1.1 Evidence roles

Keep these claims separate:

1. **Original page observations:** raw text/characters, spans, drawings, images, and other source elements with page coordinates and provenance.
2. **Native cell-text extraction:** strings returned by `Table.extract()` for a specific native table result.
3. **Cell assignment assessment:** deterministic geometric and structural evidence linking original observations to a cell, including unresolved or competing assignments.
4. **Cell content structure:** ordered content elements and nested structures reconstructed by their owning problem definitions.
5. **Serialization:** optional text/Markdown/table output derived from the preserved cell content.

A cell's extracted string is not proof that all visible content in the cell was extracted, nor that every character in the string has been assigned to the correct source object.

### 1.2 Ownership boundaries

- PD-10 owns table candidate and boundary evidence.
- PD-11 owns row, column, cell, span, and header topology.
- PD-12 owns source-element-to-cell association and the ordered content of each cell.
- PD-01 and PD-23 own character and font evidence.
- PD-02–PD-04 own text ordering, grouping, and geometry within a cell.
- PD-05–PD-09 own mathematical/scientific structures inside a cell.
- PD-13–PD-17 own image, figure, and vector content evidence.
- PD-18 owns page-level spatial organization.
- PD-20–PD-22 own ambiguity, provenance, and completeness.

PD-12 must not duplicate the text, mathematics, image, or figure reconstruction algorithms. It composes their source-backed results within cell boundaries.

## 2. PyMuPDF capabilities

| Capability | Use and limitation |
|---|---|
| `Table.extract()` | Native cell-text projection as a list of lists of strings. Preserve it as an independent result and compare it with source observations. |
| `Table.cells` / `Table.rows` | Supply the cell geometry and row organization used for candidate content assignment. |
| `Table.header` | Supplies header text and geometry, including external-header state; preserve separately from body cells when external. |
| `Page.get_text("rawdict")` | Supplies original character/span hierarchy and geometry for source-backed cell content. |
| `Page.get_text("dict")` / `"words"` | Additional span/word-level views where needed; do not replace raw source references. |
| `Page.get_drawings()` | Supplies vector marks and paths that may appear within cells. |
| `Page.get_images()`, `get_image_info()`, `get_image_rects()` | Supplies image references and placement evidence; image content itself may require separate access. |
| `Page.get_pixmap()` | Targeted visual comparison when cell ownership or completeness cannot be established from structured observations. |
| `Table.to_markdown()` / `to_pandas()` | Convenience serialization only; not canonical source evidence. |

Framework references:
- [PyMuPDF Table and TableHeader API](https://pymupdf.readthedocs.io/en/latest/page.html)
- [PyMuPDF table extraction guide](https://pymupdf.readthedocs.io/en/latest/recipes-text.html)
- [PyMuPDF text extraction](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- [PyMuPDF drawing extraction](https://pymupdf.readthedocs.io/en/latest/recipes-drawing-and-graphics.html)

## 3. Cell content reconstruction algorithm

### 3.1 Preserve native cell extraction

For each native table/topology attempt:

1. Capture the result of `Table.extract()` exactly as returned.
2. Preserve its row/cell indexing and association with the specific table and detection attempt.
3. Preserve null/empty values as returned; do not fill them from neighboring cells.
4. Preserve extraction exceptions or unavailable results as explicit states.
5. Do not use `to_markdown(fill_empty=True)` or another fill operation as canonical content. Such output can propagate values to approximate spans and conceal the original empty/unknown distinction.

The native extraction result is a useful comparison and pass-through path. It does not replace original page observations.

### 3.2 Establish source-element candidates for each cell

Use the cell geometry from SD-11 and the original page observations to identify candidate content elements.

For each source element, preserve:
- source observation reference and original extraction hierarchy;
- page and coordinate-space context;
- original geometry;
- original text, drawing, image, or other representation;
- the cell or cells it may belong to;
- the evidence and rule used for any assignment.

Use geometric containment and intersection as measurable evidence, not as semantic proof. Do not assume that a character, span, image, or drawing belongs to a cell solely because its bounding box touches or overlaps the cell boundary.

### 3.3 Assign conservatively

- Assign an element to one cell only when the configured deterministic rule establishes a unique supported owner.
- If an element overlaps a boundary or multiple cells, preserve the competing cell candidates and the measured overlap/containment evidence.
- Do not duplicate the original source element to make each candidate cell appear complete.
- Do not discard unassigned content inside the table boundary. Preserve it as unassigned table-region content with the reason.
- Do not force content outside the table boundary into a nearby cell.
- Keep external header content separate from body cells while preserving its native header relationship.

An element may legitimately contain multiple text lines or graphical components. Cell assignment does not authorize splitting or rewriting the source element; internal grouping is owned by the relevant reconstruction problem.

### 3.4 Reconstruct ordered cell content

For each cell:

1. Collect its uniquely assigned source elements and unresolved candidate relationships.
2. Use PD-02–PD-04 to establish text sequence, grouping, and geometry without losing original order or boundaries.
3. Use PD-05–PD-09 for mathematical/scientific content, retaining its structure and source relationships inside the cell.
4. Use PD-13–PD-17 for images, figures, and vector content, retaining their source references and internal structure where supported.
5. Preserve paragraphs, line breaks, lists, mixed text/graphics, and other internal layout when supported by observations.
6. Keep unresolved and unassigned elements visible in the cell/table evidence record; do not silently flatten or omit them.

Cell reading order is not necessarily equivalent to the order in which the table detector returns cell strings. The cell's internal sequence must be established by the text and geometry owners, not guessed from row/column position alone.

### 3.5 Compare native and source-backed content

Compare `Table.extract()` with the source-backed content assembled from original observations.

Record:
- text present in both;
- source text absent from native cell extraction;
- native extracted text that cannot be matched to a source observation;
- differences in whitespace, line breaks, or ordering;
- content assigned to a different cell by the source-backed assessment;
- non-text source elements not represented by the native text extraction.

Do not automatically "correct" one representation using the other. Differences are evidence requiring classification; preserve both.

### 3.6 Distinguish empty, absent, and unresolved content

At minimum, keep these states separate:

- `CELL_HAS_CONTENT` — source-backed content is assigned.
- `CELL_EMPTY_OBSERVED` — a geometric cell exists and no content was observed in the captured modalities.
- `CELL_CONTENT_UNRESOLVED` — content or ownership is ambiguous.
- `CELL_CONTENT_PARTIAL` — some content is assigned but other source elements remain unresolved or unobserved.
- `CELL_GEOMETRY_MISSING` — the topology has no cell geometry for the slot.
- `CELL_CONTENT_UNAVAILABLE` — required source observations were not captured or cannot be accessed.
- `CELL_EXTRACTION_FAILED` — an extraction operation failed.

An empty text string from `Table.extract()` alone does not establish `CELL_EMPTY_OBSERVED`.

## 4. Difficult cases and required handling

| Case | Required behavior |
|---|---|
| Ordinary text cell | Preserve native text extraction and source-backed characters/spans. |
| Multi-line or paragraph cell | Preserve line and paragraph structure using PD-02–PD-04; do not collapse without an explicit serialization request. |
| Mixed font/style cell | Preserve source spans and character provenance; style changes do not imply separate cells. |
| Mathematical/scientific cell | Preserve cell membership and delegate expression reconstruction to SD-05–SD-09. |
| List inside a cell | Preserve item boundaries and sequence where source evidence supports them. |
| Image inside a cell | Preserve image reference and placement; do not expect `Table.extract()` to represent image content. |
| Vector symbol or drawing inside a cell | Preserve drawing evidence and associate only when supported. |
| Empty visual cell | Distinguish observed empty cell from missing geometry or unavailable observations. |
| Merged cell | Associate content with the supported merged region; do not copy content into placeholder cells. |
| Text crossing cell boundary | Preserve unresolved/multi-cell candidates; do not duplicate or arbitrarily split source text. |
| Content outside all cells but inside table bounds | Retain as unassigned table-region content. |
| External header | Preserve separately and link through native header metadata. |
| Native/source text disagreement | Retain both and record the discrepancy. |
| OCR-only content | Preserve OCR provenance and uncertainty; do not represent OCR output as native PDF text. |
| Nested or irregular cell content | Preserve supported internal structure; do not flatten into a regular grid. |

## 5. Invariants

1. Original page observations are immutable and remain accessible after cell assignment.
2. Native `Table.extract()` output is preserved separately from source-backed cell content.
3. No content is silently dropped, duplicated, normalized, or copied between cells.
4. Cell ownership is evidence-backed; ambiguous assignments remain alternatives.
5. Empty, missing geometry, unavailable, partial, and failed states are distinct.
6. Text, mathematics, images, and drawings retain their owning reconstruction contracts inside cells.
7. Every canonical cell-content element traces to source observations or is explicitly marked as derived/unresolved.
8. Markdown and DataFrame exports are projections, not canonical evidence.

## 6. Validation requirements

Use controlled synthetic documents to isolate cell-content cases and diverse, independently sourced documents to assess generalization. Repository fixtures are regression cases only.

| Case | Evidence required |
|---|---|
| Ordinary text | Native extraction compared with source-backed characters and spans. |
| Multi-line cell | Line/paragraph order and boundaries preserved. |
| Mixed content | Text, mathematical, image, and drawing observations remain traceable. |
| Empty cell | No confusion with missing geometry or unavailable capture. |
| Merged cell | No duplicated/copied content across placeholder cells. |
| Boundary-crossing element | Ambiguous ownership preserved without loss or duplication. |
| External header | Header remains distinct from body cells and retains its relationship. |
| Text extraction discrepancy | Missing, unmatched, reordered, and whitespace differences reported. |
| OCR-only text | OCR provenance and confidence/limitations remain explicit. |
| Page lifetime | Canonical content remains valid after Page/TableFinder objects are released. |
| Serialization | Markdown/DataFrame output does not replace or mutate canonical content. |

Assess content completeness, source-to-cell assignment precision, duplicate assignment rate, unassigned-content rate, and ordering fidelity separately. A matching Markdown table alone is not proof of source fidelity.

## 7. Open questions

1. What is the minimum source-observation set required to establish complete cell content without reopening the original PDF?
2. Which geometric assignment rules can establish unique cell ownership, and which cases must remain ambiguous?
3. How should cell content represent a source element that legitimately spans multiple cells?
4. Does the canonical contract require cell-internal layout preservation beyond ordered content elements, and which consumers demonstrate that need?

## 8. Dependencies

PD-00–PD-04, PD-05–PD-11, PD-13–PD-18, PD-20–PD-22. SD-12 composes the owning content structures within table cells; it does not recreate them.
