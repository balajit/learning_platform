# SD-10 — Table Detection and Boundary Reconstruction

> **Working Solution Design — 2026-12-05**
>
> Establish table-region candidates and their source-supported boundaries using PyMuPDF's native table detection before considering any additional reader logic. A detected table is evidence produced by a framework algorithm, not proof that every region is a semantic table.

## Design status

| Field | Value |
|---|---|
| Parent Problem Definition | PD-10 — Table Detection and Boundary Reconstruction |
| Group | Table Reconstruction (PD-10–PD-12) |
| Status | Proposed; amended after 2026-12-06 adversarial evidence review; source visual adjudication and validation remain |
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


---

## 9. Adversarial evidence review amendments — 2026-12-06

The following requirements amend and take precedence over any less-specific wording in §§3–6. The evidence basis and per-document findings are recorded in [SD-10 Adversarial Evidence Review](sd-10-adversarial-evidence-review-20261206.md).

### 9.1 Source inventory is independent of native candidates

Before assessing detector recall or candidate precision, establish a source-table inventory from the original page evidence. The inventory must identify:

- each logical source table or structured table-like chart;
- its page-local grid/region components;
- nearby non-table structures likely to trigger native detection (framed panels, prose columns, figures, diagrams, assessment columns);
- source tables that have no corresponding native candidate.

The inventory is an evidence-review/adjudication record, not an instruction to build a second production table detector. Native candidates must be matched to the inventory; they do not define it.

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

For a ruled edge, record the source drawing geometry and coordinate frame. For a borderless edge, record the repeated alignment and spatial separation that support it. If the observations do not identify a unique edge, retain \`INSUFFICIENT_EVIDENCE\` or \`BOUNDARY_CONFLICT\`; do not select an edge by an unvalidated tolerance or by preferring the most regular candidate.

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

- \`BASELINE\` — the default native \`find_tables()\` attempt.
- \`ALTERNATE\` — a bounded, source-motivated alternate native strategy.
- \`DERIVED\` — a result that reuses or transforms existing evidence, including captured \`paths\`, \`union\`, \`refine\`, and virtual \`add_lines\`/\`add_boxes\` inputs.
- \`PARAMETER_PROBE\` — a deliberate parameter experiment with a stated hypothesis and controlled comparison.

An attempt is not an independent source observation merely because it is a separate API call. In particular:
- captured \`paths\` reuse the same drawing evidence;
- \`union\` fuses native candidate sources and is not independent source confirmation;
- \`refine\` transforms a native grid using page evidence and belongs primarily to PD-11 topology adjudication;
- strategy aliases and explicit-default tolerance probes must not be counted as independent votes.

Use the baseline first. Run an alternate only when an observed source construction gives a reason to investigate a specific missed/degraded dimension. Do not run an exhaustive strategy/parameter matrix as the default workflow. Non-default tolerance experiments require an explicit hypothesis and must not be generalized from one fixture.

### 9.6 Review adjudication is distinct from runtime detection outcomes

The existing runtime outcomes (\`TABLE_CANDIDATE\`, \`BOUNDARY_SUPPORTED\`, \`BOUNDARY_CONFLICT\`, \`PARTIAL_CANDIDATE\`, \`NO_TABLE_IDENTIFIED\`, \`INSUFFICIENT_EVIDENCE\`, \`DETECTION_FAILED\`, and \`UNSUPPORTED\`) remain attempt/evidence outcomes.

For source-review records, additionally distinguish:
- \`SOURCE_TABLE_CONFIRMED\`;
- \`SOURCE_TABLE_ABSENT\`;
- \`CANDIDATE_FALSE_POSITIVE\`;
- \`CANDIDATE_PARTIAL\`;
- \`CANDIDATE_OVER_MERGED\`;
- \`SOURCE_TABLE_MISSED\`;
- \`SOURCE_BOUNDARY_UNRESOLVED\`.

These are review dispositions, not new CanonicalDocument enum values. \`NO_TABLE_IDENTIFIED\` continues to mean only that a particular native attempt returned no candidate; it never means \`SOURCE_TABLE_ABSENT\`.

### 9.7 Titles and labels remain separate from data-grid boundaries

A table title, caption, axis label, group label, or explanatory note may be associated with a table/chart while lying outside the data-grid boundary. Record the association separately. Candidate inclusion or exclusion of such text does not by itself establish a correct or incorrect grid boundary.

### 9.8 Visual adjudication is required for unresolved material edges

When structured source observations cannot distinguish competing outer edges or logical grouping, render the original page with \`Page.get_pixmap()\` and record the visual evidence used. Rendering is a targeted adjudication step; it does not replace or mutate the original text, drawing, and image-placement observations.

### 9.9 Seven-document evidence disposition

The current source-only review provisionally identifies:
- four conventional tables on \`a2_p09.pdf\`;
- three conventional tables on \`a2_p19.pdf\`;
- one structured periodic-table chart with two grid components on \`t_periodic.pdf\`;
- Table C on \`t_quantities.pdf\`;
- no semantic tables on \`e_equations.pdf\`, \`bigler_p314.pdf\`, or \`chem_p12.pdf\`.

The default attempt misses Tables JJ and KK on \`a2_p19.pdf\` and Table C on \`t_quantities.pdf\`. It returns false-positive framed-panel candidates on \`e_equations.pdf\` and \`bigler_p314.pdf\`. The \`text\` strategy returns page-wide candidates on all seven fixtures. Mixed strategies also produce false positives and over-merged candidates.

This inventory remains qualified by the absence of direct page rendering in the review. Table JJ's exact lower/right boundary, Table KK's unruled outer edge, and the periodic chart's full visual grouping remain open until the original PDFs are rendered and adjudicated.

## 10. Change history

- **2026-12-05:** Initial proposed SD-10 design; native capability inventory and boundary-evidence responsibilities defined.
- **2026-12-06:** Amended after the seven-document adversarial evidence review. Added independent source inventory, per-edge support, image-placement comparison, discontiguous logical-region handling, attempt-family provenance, review-only adjudication labels, caption/grid separation, and required visual abstention for unresolved edges. No production implementation authorized.
