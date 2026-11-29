# Phase 2 Table Reconstruction Architecture

## Status and scope

This document defines the target architecture for Phase 2 architecture and design. It is a design artifact, not an implementation report and not a readiness claim. No source, test, fixture, dependency, or render pin changes are authorized by this document.

The design is grounded in the existing document pipeline and the Phase 1 inventory. The central architectural gap is shared source-linked logical reconstruction and reconciliation across existing specialized table paths, not the absence of table detectors.

## Architectural constraints

1. No new independent table detector is introduced.
2. `TableTopology` remains the single physical/logical topology foundation.
3. `Block`, `MatrixedGroup`, existing lattice fields, and canonical table nodes remain compatibility contracts.
4. Existing detector acceptance criteria remain authoritative for their respective paths.
5. Evidence production, logical reconstruction, reconciliation, validation, and canonical projection are separate responsibilities.
6. Conservation is an acceptance invariant, not merely a report or confidence dimension.
7. Ambiguity is preserved explicitly; equal or conflicting evidence is never silently selected.
8. The separate Docling borderless path is integrated by evidence exchange or intentionally remains ingestion-specific; it is not duplicated without a demonstrated need.

## Target data flow

```mermaid
flowchart TD
    PDF[PDF page] --> CAP[Immutable extraction capture]
    CAP --> TXT[Text span word character evidence]
    CAP --> DRW[Drawing and ruling evidence]
    CAP --> NAT[Native table observations]
    CAP --> IMG[Image and OCR evidence]
    TXT --> LAT[Lattice adapter]
    DRW --> LAT
    TXT --> MAT[Matrixed adapter]
    DRW --> MAT
    TXT --> IG[Inferred-grid adapter]
    DRW --> IG
    TXT --> ROW[Row-only adapter]
    TXT --> ALN[Alignment proposal adapter]
    NAT --> EVID[Common table evidence]
    LAT --> EVID
    MAT --> EVID
    IG --> EVID
    ROW --> EVID
    ALN --> EVID
    EVID --> PHYS[Physical observation reconciliation]
    PHYS --> LOG[Detector-independent logical reconstruction]
    LOG --> TOPO[Validated TableTopology]
    TOPO --> CONS[Conservation and disposition enforcement]
    CONS --> PROJ[Source-to-canonical projection]
    PROJ --> EMIT[Existing canonical emission]
    CONS --> COMP[Completeness and verification]
```

## Stage A — Evidence normalization

Stage A is complete at the design level when every existing specialized path can describe its observations through one additive, source-linked envelope without becoming an accepted canonical table. Stage A does not reconstruct logical cells, reconcile competing candidates, move lines, or change detector acceptance.

The normalized envelope contains:

- Page number, table-region bbox, coordinate system, and original coordinates.
- Candidate identity, detector identity, strategy, status, and rejection/degradation reason.
- Explicit x/y boundary observations with evidence kind, source references, and detector provenance.
- Physical cell observations, when a detector or provider supplies them.
- Claimed source line/span IDs and an explicit record of unclaimed or unavailable source evidence.
- Native drawing/ruling references, frame identity, rule continuity, and geometry status.
- Detector-local confidence dimensions without collapsing them into one acceptance score.
- Competing candidate IDs and missing/conflicting evidence.

Stage A adapters preserve each path’s local contract:

| Existing path | Stage A normalized output | Stage A must not do |
| --- | --- | --- |
| Lattice | Region, rows/columns, cell boxes, horizontal/vertical rules, frame and drawing references, assigned source lines | Invent merges or replace strict-line acceptance. |
| Matrixed/open | Frame-scoped candidate lines, rule intersections, full-span row evidence, x-bands, ownership audit | Accept alignment-only grids or claim lattice-owned lines. |
| Inferred/hybrid | Existing row levels, tile edges, gutter signals, slot assignments, colspan/rowspan proposals, audit references | Run a second slot-inference algorithm or promote unsupported spans. |
| Row-only | Qualified row bands, one-column evidence, line ownership, veto reasons | Manufacture additional columns or absorb prose/art/bullets. |
| Text/alignment | Repeated row/column alignment proposal and contributing text evidence | Become an accepted table solely from recurring left edges. |
| Native capture | Provider cells, statuses, bboxes, source references, native merge facts if present | Assert inferred compatibility merges as native. |
| Docling | Ingestion-specific grid, source node references, normalized geometry, fallback diagnostics | Masquerade as PyMuPDF lattice evidence. |

### Stage A exit contract

Stage A is ready for Stage B only when these design and implementation checks are satisfied:

1. Every candidate has a stable ID and detector identity.
2. Every boundary used by a candidate is represented explicitly or marked unavailable.
3. Every claimed source line/span has a stable reference or an explicit unresolved disposition.
4. Every candidate records accepted, rejected, proposed, degraded, unresolved, or error status without conflating those states.
5. Existing detector outputs and acceptance decisions remain unchanged on the current fixture corpus.
6. Rejected and proposal-only observations remain available for reconciliation diagnostics.
7. Normalization is deterministic and does not transfer ownership.

Stage A does not require that all candidates agree. Disagreement is an expected input to Stage C reconciliation.

## Component responsibilities

### Immutable extraction capture

`document/extraction/capture.py` and `document/extraction/models.py` remain the source-evidence boundary. They own page geometry, text, words, characters, drawings, images, native table observations, stable source references, coverage, and capture failures. Capture must not assert inferred logical merges that the provider did not supply.

### Existing evidence producers

| Producer | Existing source | Evidence it contributes | Acceptance rule that remains local |
| --- | --- | --- | --- |
| Lattice | `tables.find_table_regions()` and `assign_cells()` | Region, native row/column dimensions, cell boxes, rule geometry, assigned lines | Strict line geometry and frame classification remain authoritative for accepted lattice regions. |
| Matrixed/open | `table_builder._matrixed_groups()` | Stub rows, frame ownership, rule intersections, compartments, line ownership | Rule intersection or qualifying full-span horizontal evidence remains required. Alignment alone cannot accept this path. |
| Inferred/hybrid | `table_builder._rebuild_inferred_grid()` and `inferred_grid.infer_slots()` | Ruled row bands, tile edges, recurring gutters, slots, colspans, scoped subrows and rowspans | Only invoked for the existing verified rows-only case; unsupported evidence remains pooled or unresolved. |
| Row-only | `segment._rowonly_groups()` | Contiguous row stack, row bands, single-column ownership, rhythm and lane evidence | Stub, lane, rhythm, prose, bullet, table-region, and art vetoes remain unchanged. |
| Text/alignment proposal | `tables._alignment_proposal()` and PyMuPDF text strategy | Candidate rows, columns, text boxes, repeated alignment evidence | Proposal-only until common reconstruction independently qualifies both dimensions and conservation. |
| Native capture | `capture._table_records()` | Provider cell observations, status, bbox, source span references, native dimensions | Native merge authority is accepted only when explicitly supplied; compatibility span proposals remain separate. |
| Docling borderless | `DoclingPyMuPDFMerger._recover_borderless_tables()` | Ingestion-specific text grid and fallback table structure | Existing Docling thresholds and page-with-existing-table guard remain until a shared evidence adapter is approved. |

### Common table evidence

The proposed common evidence layer is an additive normalization boundary, not a detector. It converts producer-specific observations into source-linked evidence records while retaining the original observation and detector identity. Proposed types and fields are specified in `table-reconstruction-phase2-data-model.md`.

### Physical reconciliation

Physical reconciliation groups observations that refer to the same page region and source elements. It does not choose logical spans. It records agreements, conflicts, missing evidence, and candidate relationships. A native table, lattice region, matrixed group, and alignment proposal may all remain attached to one reconciliation set.

### Logical reconstruction

Logical reconstruction operates on reconciled physical observations plus text and rule evidence. It derives row bands, column boundaries, cell ownership, occupancy, and spans independently of the producer that supplied the evidence. It may accept a hybrid structure only when the contributing evidence is independently recorded and conservation passes.

### Validation and projection

`TableTopology` becomes the validated handoff. Canonical emission consumes a validated topology projection rather than treating legacy `table_cells`, `table_cell_spans`, or `MatrixedGroup.cells` as an independent authority. Compatibility fields remain populated during migration and are checked against the topology projection.

## Pipeline integration

The existing public chain remains:

```text
segment_page() → detect_page() → resolve_page() → emit_nodes()
```

Phase 2 does not refactor stages for symmetry alone. The current inventory shows table inspection and grouping occur during `segment_page()`, `detect_page()` mainly confirms existing blocks, and `resolve_page()` folds lattice text and attaches topology. The first implementation slice should therefore add explicit evidence and reconstruction calls at existing boundaries, then measure whether moving grouping decisions is necessary.

The preferred migration is:

1. Preserve current segmentation outputs and detector behavior.
2. Add producer evidence capture alongside current compatibility objects.
3. Reconcile and reconstruct in `resolve_page()` where ownership already becomes authoritative.
4. Validate topology before emission.
5. Keep `emit.py` compatibility projections until topology and legacy projections agree under tests.
6. Remove or disable legacy authority only after migration gates pass.

Detection must not move or delete lines. Ownership transfer remains a resolve/reconstruction responsibility, preserving the existing matrixed-first, lattice-protected, row-only-last behavior.

## Ownership and conservation contract

The contract applies to every source line, span, physical table cell, drawing boundary, and image observation that is claimed by a table candidate.

```text
Each claimed source element has exactly one disposition.
Each emitted logical cell has one or more traceable source references, or an explicit unresolved status.
No source element is silently duplicated, dropped, or moved outside its evidence envelope.
Every physical observation is represented, transformed, explicitly empty, unsupported, failed, or unresolved.
Every logical coordinate is a logical cell, merged continuation, explicit logical absence, or unresolved.
```

The existing `snapshot_ink()` and `audit_ink()` reports are reusable accounting primitives. They must be supplemented by a topology-level disposition validator and an emission gate:

- Clean conservation plus valid structure permits normal successful emission.
- Clean conservation with unresolved geometry or cells permits degraded/unresolved emission only when the unresolved records are serialized.
- Dirty conservation, duplicate ownership, missing source evidence for claimed content, or invalid physical/logical mapping prevents successful table emission.
- Rejected candidates leave their unclaimed content in normal document flow and preserve the rejected observation.

## Occupancy and outcomes

The logical occupancy vocabulary is additive to the existing `CellState` vocabulary. A compatibility mapping is required rather than replacing existing values:

| Logical occupancy | Existing or mapped state | Meaning |
| --- | --- | --- |
| `POPULATED` | `OBSERVED_CONTENT` | Source content is assigned to the logical cell. |
| `EMPTY` | `PHYSICAL_EMPTY` or `LOGICAL_ABSENCE` | Empty is supported by physical observation or explicit logical structure. |
| `SPANNED` | `MERGED_CONTINUATION` | Coordinate is covered by another logical cell and owns no independent content. |
| `UNRESOLVED` | `UNRESOLVED`, `MISSING_GEOMETRY`, `GEOMETRY_UNCERTAIN`, or relevant failure | Evidence cannot safely distinguish the structure. |

The topology also records confidence dimensions separately: region, rows, columns, occupancy, spans, and reconciliation. Content conservation is never averaged into confidence.

## Reconciliation policy

Reconciliation is deterministic and evidence-preserving:

1. Exact source-region and source-reference agreement is stronger than bbox-only overlap.
2. Native physical observations establish observed cells but do not assert inferred merges.
3. Verified lattice rules outrank text-only boundaries for the same axis.
4. Verified matrixed rules establish compartments only within their frame and ownership scope.
5. Inferred-grid tile edges and recurring gutters may fill missing boundaries only when the path’s existing quorum and conservation rules pass.
6. Row-only evidence may establish a qualified single-column table but cannot manufacture additional columns.
7. A candidate with conflicting dimensions remains unresolved unless one observation is strictly stronger under the documented precedence.
8. Equal evidence remains unresolved and is serialized with candidate references.
9. Unassigned content remains document flow and is recorded as unassigned candidate evidence.

## Docling integration decision

Phase 2 should not duplicate `_recover_borderless_tables()`. The recommended first step is an ingestion-specific adapter that converts its accepted grid into common evidence with `detector="docling-borderless"`, source node references, normalized geometry, and the existing fallback’s rejection reasons. The common logical reconstruction and conservation gate then validate the resulting evidence before canonical projection where that path can provide sufficient source identity.

If Docling cannot provide stable source references or sufficient geometry, it remains an independent compatibility output with an explicit boundary and its own qualification status. Convergence is preferable, but it is not a prerequisite for the main pipeline’s first reconstruction slice.

## Non-goals

- Replacing PyMuPDF lattice detection.
- Weakening matrixed rule requirements to accept borderless prose.
- Creating a second canonical table hierarchy.
- Regenerating render pins without source evidence.
- Treating confidence as a substitute for conservation.
- Claiming borderless, rotated, nested, cross-page, shaded, or scanned-table support before qualification exists.

## Source traceability

The architecture is grounded in `tables.py` (`inspect_table_regions`, `assign_cells`, `find_frame_boxes`), `table_builder.py` (`_matrixed_groups`, `_rebuild_inferred_grid`, `audit_ink`, `subdivide_lattice_cell`), `inferred_grid.py` (`infer_slots`), `segment.py` (`_rowonly_groups`, topology attachment), `resolve.py` (`_fold_table_text` and lifecycle ordering), `models.py`, `table_topology.py`, `emit.py`, `completeness.py`, `verification/table_verify.py`, and the corresponding tests named in the Phase 1 inventory.
