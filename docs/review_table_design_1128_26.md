# **Implementation design: table structure reconstruction in&#x20;**`learning_platform`

Target: `src/learning_platform/pipeline/document` · Design basis: existing GitHub repository, current `main` branch

## **1. First architectural finding: the repository already has much of the foundation**

After inspecting the existing package, I would change the implementation strategy slightly from my previous recommendation.

**We should not introduce a new table-detection subsystem. We should evolve the existing table geometry and extraction implementation.**

The repository already contains:

| Existing component          | Current responsibility                                            | Design implication                                                |
| --------------------------- | ----------------------------------------------------------------- | ----------------------------------------------------------------- |
| `document/tables.py`        | PyMuPDF lattice detection through `find_tables()`                 | Retain as the explicit lattice detection entry point              |
| `document/inferred_grid.py` | Infer column slots from text boxes and horizontal-rule tile edges | Extend as the implicit/hybrid structural inference engine         |
| `document/grid.py`          | Page-level geometric row/column bands for segmentation            | Preserve its distinct page-layout responsibility                  |
| `document/detect.py`        | Detection stage, including table-related annotations              | Integrate table candidate evidence here                           |
| `document/segment.py`       | Text segmentation and layout construction                         | Avoid moving table recognition into this stage                    |
| `document/models.py`        | Existing pipeline models                                          | Extend only where the canonical contract requires it              |
| `document/extraction/`      | Extraction capture and provenance models                          | Reuse its source evidence and provenance                          |
| `document/resolve.py`       | Conflict resolution and block roles                               | Integrate accepted table structure without duplicating resolution |
| `document/runner.py`        | Pipeline orchestration                                            | Preserve the existing segment → detect → resolve → verify chain   |

There are already two particularly important architectural decisions in the code:

- `tables.py` deliberately uses `lines_strict` for both axes. Its documented rationale is that text-based table detection can mistake wrapped text for phantom rows and columns.
- `inferred_grid.py` uses a columns-first approach, strict-majority consensus, content gutters, and horizontal-rule tile edges. It explicitly supports colspan detection and iterative sub-column inference.

These are valuable existing design decisions. We should preserve them and address their limitations rather than replace them.

The existing `grid.py` is not a competing table detector. Its stated responsibility is page-level geometric grouping of lines, without reading text. Keep that separation.

## **2. Target architecture and package boundaries**

I recommend retaining the existing package structure and introducing only a small number of focused modules if the existing files cannot accommodate the additional responsibilities cleanly.

**Existing document pipeline**

`extraction/`

Native PDF text, spans, word boxes, drawings and provenance

`tables.py`

Candidate regions and explicit lattice evidence

`inferred_grid.py`

Implicit boundaries, column slots, spans

`grid.py`

Existing page-level geometry

**Proposed focused additions**

- `table_evidence.py` — common evidence structures
- `table_structure.py` — logical grid and cell reconstruction
- `table_reconcile.py` — candidate reconciliation and validation

**Existing pipeline integration**

`detect.py` → `resolve.py` → `verify.py` → canonical document emission

### **Proposed file responsibilities**

| File                 | Responsibility                                                            |
| -------------------- | ------------------------------------------------------------------------- |
| `tables.py`          | Explicit lattice extraction, table-region identification, PyMuPDF adapter |
| `inferred_grid.py`   | Text-driven row/column inference and slot generation                      |
| `table_evidence.py`  | Immutable evidence and candidate types                                    |
| `table_structure.py` | Logical rows, columns, cell occupancy, rowspan/colspan                    |
| `table_reconcile.py` | Merge lattice and implicit evidence, score and validate                   |
| `models.py`          | Public canonical table contract, if it belongs with existing models       |
| `detect.py`          | Produce table detection annotations                                       |
| `resolve.py`         | Apply accepted table structure to document layout                         |
| `verify.py`          | Enforce structural and content-preservation invariants                    |

These three additions are proposals, not claims that the repository currently lacks all their functionality. Before creating them, the implementation agent should check whether equivalent types and functions already exist in `models.py`, `tables.py`, and the existing table-related code.

## **3. Existing implementation: important findings and required evolution**

There is a significant implementation detail that changes the design: the repository also has `table_builder.py`, which is the actual center of matrixed table reconstruction.

Relevant source files:

- [tables.py](https://github.com/balajit/learning_platform/blob/main/src/learning_platform/pipeline/document/tables.py?utm_source=chatgpt.com)
- [table_builder.py](https://github.com/balajit/learning_platform/blob/main/src/learning_platform/pipeline/document/table_builder.py?utm_source=chatgpt.com)
- [inferred_grid.py](https://github.com/balajit/learning_platform/blob/main/src/learning_platform/pipeline/document/inferred_grid.py?utm_source=chatgpt.com)
- [segment.py](https://github.com/balajit/learning_platform/blob/main/src/learning_platform/pipeline/document/segment.py?utm_source=chatgpt.com)
- [models.py](https://github.com/balajit/learning_platform/blob/main/src/learning_platform/pipeline/document/models.py?utm_source=chatgpt.com)
- [emit.py](https://github.com/balajit/learning_platform/blob/main/src/learning_platform/pipeline/document/emit.py?utm_source=chatgpt.com)

### **3.1 Existing three table-recognition paths**

The existing implementation has three distinct paths:

| Path              | Existing mechanism                 | Evidence                                              |
| ----------------- | ---------------------------------- | ----------------------------------------------------- |
| Lattice           | `tables.find_table_regions()`      | PyMuPDF strict line geometry                          |
| Open/matrixed     | `table_builder._matrixed_groups()` | Verified rule intersections and compartment structure |
| Implicit row-only | `segment._rowonly_groups()`        | Repeated row positions and stub geometry              |

There is also a fourth important operation:

`table_builder._rebuild_inferred_grid()`

It reconstructs columns for ruled-row tables that lack interior vertical lines.

This means the existing implementation already recognizes the distinction between:

- Fully ruled tables.
- Partially ruled tables.
- Tables with horizontal rules only.
- Single-column row stacks.

The missing architectural capability is not simply another detector. It is a consistently validated logical structure across all these paths.

### **3.2 Existing ownership model must be preserved**

The code has an important invariant:

> A line belongs to exactly one structural owner.

The matrixed-group implementation snapshots ink, checks ownership, and audits the result. The lattice implementation similarly assigns lines to cells using geometric ownership.

The existing `test_table_contract.py` explicitly protects against the matrixed and row-only paths claiming the same lines.

I would make this a non-negotiable invariant of the new design:

\\[ \forall s \in SourceSpans,\quad OwnershipCount(s) \leq 1 \\]

For successfully reconstructed table content:

\\[ OwnershipCount(s)=1 \\]

Unassigned content must remain in the normal document flow. Never discard it just because a table detector cannot place it.

### **3.3 Existing canonical representation**

The repository already has:

- `BlockKind.TABLE`
- `BlockKind.MATRIXED_GROUP`
- `MatrixedGroup`
- `table_cells`
- `table_cell_lines`
- `table_cell_spans`
- `table_cell_rowspans`
- `x_bands`
- `row_bands`
- `grid_rows`
- `cell_items`
- `cell_bars`

The emitter already translates these into canonical table nodes.

**Do not introduce a second&#x20;**`CanonicalTable`**&#x20;hierarchy without first proving that the existing&#x20;**`Block`**&#x20;and&#x20;**`MatrixedGroup`**&#x20;contracts cannot represent the required semantics.**

I recommend treating the existing canonical document node as the external contract and enriching its internal evidence and structural validation.

## **4. Concrete algorithm design**

I recommend a three-stage reconstruction algorithm.

### **Stage A — Identify structural evidence**

Each detector produces evidence, not an authoritative table.

**A1. Lattice evidence**

Continue using `tables.find_table_regions()`.

Retain:

- Table bounding box.
- PyMuPDF row/column dimensions.
- Cell boxes.
- Horizontal and vertical boundaries.
- Rule continuity.
- Source drawing references.

Extend it to retain explicit boundary evidence independently of the PyMuPDF `Table` object.

**A2. Open-grid evidence**

Continue using `_matrixed_groups()` in `table_builder.py`.

Preserve the current requirements:

- Candidate lines must be outside existing lattice ownership.
- Rule intersections must be verified.
- Frame geometry scopes candidate detection.
- Text alignment alone cannot prove a ruled matrixed table.

**A3. Implicit evidence**

Extend `inferred_grid.py` and the existing row-only path.

There are two distinct cases:

1. Horizontal-rule rows with missing vertical boundaries.
2. Completely borderless tables where both dimensions must be inferred from text geometry.

The first case is substantially supported by the existing `_rebuild_inferred_grid()`.

The second case needs additional qualification. It must not accept a collection of aligned paragraphs merely because their left edges recur.

For borderless candidates, require independent evidence of both:

- Repeated horizontal row structure.
- Repeated horizontal column alignment or gutter structure.

### **Stage B — Reconstruct logical structure**

This stage should be independent of the detector that produced the evidence.

**B1. Establish the table coordinate system**

Normalize all geometry to the page coordinate system already used by PyMuPDF.

Preserve:

- Page number.
- Table bounding box.
- Source coordinate system.
- Original coordinates.

Do not introduce a second coordinate convention.

**B2. Establish row bands**

Use explicit horizontal rules where available.

Otherwise:

1. Sort text boxes by vertical center/baseline.
2. Cluster boxes by vertical overlap and baseline distance.
3. Identify wrapped continuation lines.
4. Determine whether continuation lines belong to an existing cell.
5. Retain empty logical rows where explicit ruling establishes them.

The important distinction is that visual text lines are not always logical table rows.

**B3. Establish column boundaries**

Apply the following precedence:

1. Verified interior vertical rules.
2. Recurring horizontal-rule tile edges.
3. Recurring text gutters.
4. Recurring left/right alignment anchors.
5. Right-aligned and decimal-aligned numeric columns.

Use the existing strict-majority consensus in `inferred_grid.py` as the starting point.

Do not introduce arbitrary majority percentages that conflict with its current consensus policy.

**B4. Determine cell occupancy**

Construct an occupancy matrix:

\\[ M \in \mathbb{R}^{R \times C} \\]

Each logical cell has:

```
TableCell:    row_index: int    column_index: int    bbox: BBox    text: str    source_line_ids: list[int]    row_span: int    column_span: int    occupancy: CellOccupancy
```

Suggested occupancy states:

- `POPULATED`
- `EMPTY`
- `SPANNED`
- `UNRESOLVED`

The `SPANNED` state represents a grid position covered by another cell. It must not be confused with a genuinely empty cell.

**B5. Reconstruct merged cells**

Retain the existing `cell_spans` and `row_spans` conventions.

Add validation that:

- Spans remain within table dimensions.
- Spans do not overlap.
- Covered cells have no independent content.
- The originating cell owns the complete text.
- A missing boundary is not sufficient by itself to prove a merge.

### **Stage C — Reconcile and validate**

Combine evidence from the three detection paths.

| Situation                                            | Decision                                         |
| ---------------------------------------------------- | ------------------------------------------------ |
| Explicit lattice and implicit geometry agree         | Accept high-confidence structure                 |
| Lattice has rows, implicit geometry supplies columns | Hybrid reconstruction                            |
| Matrixed rules establish compartments                | Accept matrixed structure                        |
| Row-only evidence establishes one column             | Accept one-column table when qualified           |
| Borderless geometry establishes both dimensions      | Accept if independent evidence passes            |
| Detectors disagree on column count                   | Preserve ambiguity and avoid destructive folding |
| Text cannot be assigned                              | Leave it in document flow and report it          |

Do not allow the emitter to invent structure to compensate for an unresolved detector result.

## **5. Data structures and contracts**

I recommend a small internal evidence model, rather than replacing the current Pydantic models.

Proposed types:

```
from dataclasses import dataclass, fieldfrom enum import StrEnumBBox = tuple[float, float, float, float]class EvidenceKind(StrEnum):    LATTICE = "lattice"    RULE_INTERSECTION = "rule_intersection"    RULE_TILE = "rule_tile"    TEXT_ALIGNMENT = "text_alignment"    TEXT_GUTTER = "text_gutter"    ROW_BAND = "row_band"class CellOccupancy(StrEnum):    POPULATED = "populated"    EMPTY = "empty"    SPANNED = "spanned"    UNRESOLVED = "unresolved"@dataclass(frozen=True)class BoundaryEvidence:    axis: str                 # x or y    coordinate: float    start: float    end: float    kind: EvidenceKind    source_id: str | None    confidence: float@dataclassclass TableCandidate:    bbox: BBox    evidence: list[BoundaryEvidence] = field(default_factory=list)    row_boundaries: list[float] = field(default_factory=list)    column_boundaries: list[float] = field(default_factory=list)    source_methods: set[str] = field(default_factory=set)@dataclassclass CellStructure:    row: int    column: int    bbox: BBox    occupancy: CellOccupancy    row_span: int = 1    column_span: int = 1    source_line_ids: list[int] = field(default_factory=list)
```

These are proposed internal contracts. Existing `MatrixedGroup`, `Block`, and Pydantic serialization should remain authoritative wherever possible.

### **Confidence model**

Do not average confidence values from different detectors blindly.

Instead, calculate independent structural dimensions:

```
@dataclassclass TableConfidence:    region_confidence: float    row_confidence: float    column_confidence: float    occupancy_confidence: float    span_confidence: float    content_conservation: float
```

Content conservation is a hard invariant, not a soft confidence score.

A candidate with lost text must fail validation regardless of its geometric confidence.

## **6. Complexity targets**

Let:

- \\(N\\) = number of text boxes/lines.
- \\(D\\) = number of drawing primitives.
- \\(R\\) = number of logical rows.
- \\(C\\) = number of logical columns.
- \\(K\\) = number of candidate table regions.

These are engineering targets, not measured repository benchmarks.

| Operation                      | Target complexity    | Notes                              |
| ------------------------------ | -------------------- | ---------------------------------- |
| Extract page geometry          | O(N + D)             | Once per page                      |
| Normalize and sort coordinates | O(N log N + D log D) | Sorting                            |
| Cluster row positions          | O(N log N)           | Sorted scan                        |
| Cluster column positions       | O(N log N)           | Sorted scan                        |
| Lattice reconstruction         | O(D log D + RC)      | Boundary and occupancy indexing    |
| Cell assignment                | O(N log(RC))         | Spatial indexing or binary search  |
| Span reconstruction            | O(RC)                | Occupancy validation               |
| Candidate reconciliation       | O(K log K + N)       | Spatial overlap indexing           |
| Canonical validation           | O(N + RC)            | Conservation and structural checks |

### **Existing implementation performance concern**

There is one specific optimization opportunity in `inferred_grid.py`.

`gap_mids_filtered()` currently examines gaps against boxes in other rows using nested iteration.

Its worst-case behavior is approximately:

\\[ O(R^2 B G) \\]

where \\(B\\) is the number of boxes per row and \\(G\\) is the number of gaps per row.

I recommend building a sorted interval index per row and using binary search to find boxes intersecting candidate gutters.

The expected target becomes approximately:

\\[ O(N\log N + G\log N + Q) \\]

where \\(Q\\) represents actual interval-overlap comparisons.

Also inspect `_try_sub_split()` and the repeated full slot scans in `infer_slots()`. Their iterative nature should have an explicit termination bound.

### **Resource constraints**

Proposed initial guardrails:

- Maximum candidate regions: configurable, bounded.
- Maximum logical rows: 2,000 per candidate.
- Maximum logical columns: 256 per candidate.
- Maximum occupancy cells: 100,000 per candidate.
- Maximum reconstruction iterations: 32.
- No unbounded pairwise comparisons.
- No repeated PDF extraction inside individual detectors.

Exceeding a limit should produce a structured degraded result, not crash the document pipeline or silently truncate content.

## **7. Adversarial test fixtures**

The repository already has a substantial table test foundation.

In particular, `test_table_contract.py` protects canonical node conformance, table ownership, and figure separation. `test_table_regions.py` tests single-row tables, page frames, and line assignment.

The new work should extend these tests, not replace them.

### **7.1 Required fixture matrix**

| ID  | Fixture                              | Expected result                                     | Priority |
| --- | ------------------------------------ | --------------------------------------------------- | -------- |
| T01 | Fully ruled 3×4 table                | 3 rows, 4 columns                                   | P0       |
| T02 | Horizontal rules only                | Infer columns                                       | P0       |
| T03 | Vertical rules only                  | Infer rows                                          | P0       |
| T04 | Borderless 4×3 table                 | Infer both dimensions                               | P0       |
| T05 | Mixed lattice/text boundaries        | Hybrid reconstruction                               | P0       |
| T06 | Merged header across 3 columns       | Correct colspan                                     | P0       |
| T07 | Tall cell across multiple rows       | Correct rowspan                                     | P0       |
| T08 | Empty interior cells                 | Preserve empty positions                            | P0       |
| T09 | Wrapped description                  | Keep continuation in same cell                      | P0       |
| T10 | Right-aligned numeric columns        | Correct column boundaries                           | P0       |
| T11 | Decimal-aligned financial values     | Correct numeric column                              | P1       |
| T12 | Multiple tables on one page          | Independent structures                              | P0       |
| T13 | Table adjacent to figure             | No ownership collision                              | P0       |
| T14 | Two aligned prose columns            | Reject as table                                     | P0       |
| T15 | Bullet list with aligned numbers     | Reject as table                                     | P0       |
| T16 | Broken and fragmented rules          | Reconstruct when supported                          | P1       |
| T17 | Slightly skewed lines                | Tolerant clustering                                 | P1       |
| T18 | Rotated table                        | Correct coordinate handling or explicit degradation | P1       |
| T19 | Nested tables                        | Preserve hierarchy or report ambiguity              | P1       |
| T20 | Table split across pages             | Detect continuation                                 | P1       |
| T21 | Shaded table without stroked borders | Detect if text geometry supports it                 | P1       |
| T22 | Scanned image-only table             | OCR-assisted path or explicit unsupported status    | P1       |
| T23 | Single-row quantity table            | Preserve as a table                                 | P0       |
| T24 | Single-column row stack              | Correct one-column representation                   | P0       |

### **7.2 Particularly important adversarial examples**

**Fixture A: Borderless table versus aligned prose**

**Actual table**

| Name   | Quantity | Price |
| ------ | -------- | ----- |
| Apple  | 10       | 2.50  |
| Orange | 20       | 3.00  |
| Banana | 15       | 1.75  |

**Prose that must not become a table**

The first section discusses the subject of the document.

The second section provides additional background information.

The third section describes the implementation details.

Expected: only the first structure is a table

**Fixture B: Missing data versus merged cells**

```
+-------------+----------+---------+
| Product     | Qty      | Price   |
+-------------+----------+---------+
| Apple       | 10       | 2.50    |
+-------------+----------+---------+
| Orange      |          | 3.00    |
+-------------+----------+---------+
| Total                5.50       |
+-------------------------------+
```

The missing quantity must remain empty. The final row must be recognized as a spanning cell only if its geometry supports that interpretation.

**Fixture C: Wrapped text**

```
+----------------------+----------+--------+
| Description          | Quantity | Total  |
+----------------------+----------+--------+
| A long product       | 10       | 25.00  |
| description that     |          |        |
| wraps onto lines     |          |        |
+----------------------+----------+--------+
```

Expected:

- Three logical columns.
- One logical data row.
- Three lines of description in the same cell.
- No phantom rows.

**Fixture D: Partial ruling**

```
--------------------------------------
Product       Quantity       Price
--------------------------------------
Apple         10             2.50
Orange        20             3.00
Banana        15             1.75
--------------------------------------
```

Expected: horizontal lattice evidence establishes rows; recurring text alignment establishes columns.

### **7.3 Property-based tests**

I would add Hypothesis-based tests for the structural algorithms.

Important invariants:

```
def test_cell_occupancy_never_exceeds_grid(table):    assert all(        0 <= cell.row < table.row_count        and 0 <= cell.column < table.column_count        for cell in table.cells    )def test_spans_do_not_overlap(table):    assert no_overlapping_spans(table)def test_every_source_line_has_single_owner(result):    assert result.ownership_violations == []def test_reconstruction_preserves_source_ink(result):    assert result.before_ink == result.after_inkdef test_inferred_boundaries_are_deterministic(page):    first = infer_table_structure(page)    second = infer_table_structure(page)    assert first == second
```

Also generate randomized:

- Missing boundaries.
- Boundary displacement.
- Empty cells.
- Text overlap.
- Spans.
- Variable font sizes.
- Different column alignments.

## **8. Integration sequence**

I recommend implementing this in four controlled phases.

1. **Phase 1 — Existing implementation inventory**
   - Map every table-related function.
   - Identify duplicate responsibilities.
   - Document existing invariants.
   - Establish fixture baseline.
   - Measure current performance.

   Must precede code changes
2. **Phase 2 — Structural evidence and inference**
   - Formalize boundary evidence.
   - Improve row and column inference.
   - Optimize `inferred_grid.py`.
   - Support borderless tables.
   - Add deterministic confidence and ambiguity handling.
3. **Phase 3 — Reconstruction and reconciliation**
   - Unify cell occupancy.
   - Validate merged cells.
   - Reconcile lattice and implicit evidence.
   - Preserve single-owner semantics.
   - Integrate into existing `Block` and `MatrixedGroup` models.
4. **Phase 4 — Canonical output and qualification**
   - Verify emitter compatibility.
   - Verify content conservation.
   - Run existing and new fixture batteries.
   - Benchmark complexity and memory.
   - Produce a before/after regression report.

### **Required pipeline integration**

The intended pipeline remains:

```
EXTRACTION
    |
SEGMENT
    |
DETECT
    |-- Lattice detection
    |-- Matrixed-grid detection
    |-- Implicit-grid detection
    |
RESOLVE
    |-- Reconcile ownership
    |-- Reconstruct logical cells
    |-- Resolve spans
    |
VERIFY
    |-- Structural validation
    |-- Ink conservation
    |-- Ownership uniqueness
    |
STRUCTURE
    |
EMIT CANONICAL DOCUMENT
```

One important constraint: detection should not start moving or deleting lines. The existing separation between segment, detect, and resolve must remain intact.

## **9. Definition of done**

I would not consider this implementation complete merely because it can extract a few more tables.

| Qualification                | Required outcome                      |
| ---------------------------- | ------------------------------------- |
| Existing fixture regression  | No unexplained regressions            |
| Explicit lattice detection   | Qualified                             |
| Implicit detection           | Qualified                             |
| Hybrid reconstruction        | Qualified                             |
| Borderless tables            | Qualified                             |
| Merged cells                 | Qualified                             |
| Empty-cell preservation      | Qualified                             |
| Single-owner invariant       | 100%                                  |
| Source ink conservation      | 100%                                  |
| Deterministic reconstruction | 100%                                  |
| Canonical model validation   | 100%                                  |
| Performance                  | Within established budgets            |
| Ambiguous candidates         | Explicitly degraded, never fabricated |

## **10. Final architectural decisions**

My recommendations are:

1. Keep `tables.py` as the lattice detector.
2. Keep `table_builder.py` as the central matrixed reconstruction engine.
3. Extend `inferred_grid.py` for implicit and hybrid column inference.
4. Preserve `grid.py` as page-level layout geometry.
5. Keep `Block` and `MatrixedGroup` as the internal structural contracts unless a demonstrated limitation requires a model change.
6. Preserve existing canonical emission and ownership semantics.
7. Add borderless table detection without relaxing the existing matrixed-grid verification rules.
8. Make structural confidence and unresolved geometry explicit.

**One particularly important distinction:** the existing open/matrixed detector requires rule evidence. That is a defensible rule for that detector. Do not weaken it to recognize borderless tables. Implement a separate evidence-qualified implicit path and reconcile its output with the existing matrixed path.

## **11. What I would ask the implementation agent to do first**

Before authorizing implementation, I would require an adversarial inventory of the entire table-related code, not just the files discussed here.

In particular, inspect:

- `table_builder.py`
- `tables.py`
- `inferred_grid.py`
- `segment.py`
- `detect.py`
- `resolve.py`
- `models.py`
- `emit.py`
- All table-related unit fixtures and tests.


**I would make Phase 1 a hard gate.** The agent must demonstrate which proposed capabilities already exist, which are incomplete, and which are genuinely missing. It must not create another implementation of something already present.

That is the safest way to improve the learning platform's canonical document extraction without destabilizing its existing table processing.
