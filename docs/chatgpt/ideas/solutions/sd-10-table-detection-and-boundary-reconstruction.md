# SD-10 — Table Detection and Boundary Reconstruction

> **Working Solution Design — 2026-12-05**
>
> Establish table-region candidates and their source-supported boundaries using PyMuPDF's native table detection before considering any additional reader logic. A detected table is evidence produced by a framework algorithm, not proof that every region is a semantic table.

## Design status

| Field | Value |
|---|---|
| Parent Problem Definition | PD-10 — Table Detection and Boundary Reconstruction |
| Group | Table Reconstruction (PD-10–PD-12) |
| Status | Proposed; native capability inventory established; validation remains |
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
| `use_layout`, `union`, `refine` | Native layout-analysis, candidate-fusion, and grid-refinement options in the locked PyMuPDF 1.28.2 version. |
| `Page.get_drawings()` | Independent vector evidence for assessing candidate boundaries and missed/false candidates. |
| `Page.get_text("rawdict")` / `"words"` | Independent text and geometry evidence; not a replacement table detector. |
| `Page.get_pixmap()` | Targeted visual comparison when structured observations cannot resolve a material boundary question. |

PyMuPDF documents that `find_tables()` can detect line-based and text-aligned tables without an intermediate image conversion. It also notes that background-color-only tables and unusual structures may be difficult.

Framework references:
- [Page.find_tables() and TableFinder API](https://pymupdf.readthedocs.io/en/latest/page.html)
- [How to Extract Table Content from Documents](https://pymupdf.readthedocs.io/en/latest/recipes-text.html)
- [Page.get_drawings()](https://pymupdf.readthedocs.io/en/latest/page.html)
- [PyMuPDF change log](https://pymupdf.readthedocs.io/en/latest/changes.html)

### 2.1 Version constraint

The repository currently declares `pymupdf>=1.28.0` and its `uv.lock` resolves PyMuPDF 1.28.2. The `use_layout`, `union`, and `refine` arguments were added in 1.28.2. Treat them as available in the locked environment, but do not assume they exist in every environment allowed by the declared lower bound. Any decision to raise the package minimum is outside this design.

## 3. Detection and boundary algorithm

### 3.1 Establish the observation baseline

For each page:

1. Preserve the page/source identity, coordinate context, and capture version from PD-00.
2. Preserve the independent text, drawing, and image observations needed by downstream table work.
3. Invoke `Page.find_tables()` using its documented default configuration as the baseline native attempt.
4. Materialize the returned table candidates, bounds, cell bounds, row/column counts, header metadata, and extraction output while the owning page remains valid. PyMuPDF documents that TableFinder and Table objects have the page's lifetime.
5. Record the exact PyMuPDF version, arguments, and outcome. Do not store only a boolean or a rendered table string.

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

PyMuPDF 1.28.2 adds:

- `union=True`: fuses layout-analyzer table grids with line-based candidates. Documented behavior includes replacing a one-to-one matching grid, splitting candidates contained in a layout table, and appending other candidates.
- `refine=True`: refines a detected cell grid using page text and background shading; it can split rows/columns that a line grid merged and reconstruct merged cells and header rows.

These are native capabilities and should be evaluated before custom topology logic is considered. Preserve the unmodified baseline result and the union/refined result as separate evidence. A refined result is still an algorithmic interpretation, not original PDF geometry. Do not overwrite the baseline or assume refinement is always more accurate.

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

Validation must use controlled synthetic documents for isolated construction cases and diverse, independently sourced documents for generalization. Repository fixtures are regression cases only.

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

## 7. Open questions

1. Which native `find_tables()` configurations are necessary for the initial reader, based on controlled tests rather than exhaustive parameter sweeps?
2. What evidence is sufficient to distinguish a table from aligned prose, lists, diagrams, or charts?
3. Can OCR-derived text provide a supported input path for table detection in the deployed PyMuPDF version, or does raster-table handling require a separately authorized capability?
4. Which boundary conflicts should remain unresolved rather than be adjudicated by additional rules?

## 8. Dependencies

PD-00, PD-01, PD-02–PD-04, PD-11, PD-17, PD-18, PD-20–PD-22. SD-10 provides candidate regions and boundary evidence; it does not own topology or cell content.
