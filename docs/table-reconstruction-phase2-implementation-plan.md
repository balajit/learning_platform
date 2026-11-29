# Phase 2 Table Reconstruction Implementation Plan

## Status

This is a proposed implementation sequence. It is not authorization to begin source changes. The current phase ends with adversarial review and explicit approval of the open decisions.

## Baseline and known checkpoint

The Phase 1 inventory recorded a focused table checkpoint of 56 passed, 4 failed, and 7 warnings. That result is historical and was not rerun during Phase 2 design. It must not be presented as the current baseline.

The more recent qualification record in `docs/reviews/table-equation-reconstruction-qualification.md` records 90 passed and 6 warnings for its focused selection, 27 failed and 1,619 passed in the full configured suite, and overall readiness `NOT READY`. The two selections are not interchangeable: the focused selection and full suite have different test membership. WP0 must record the exact revision, command, selection, environment, duration, and warning state before implementation.

The four recorded failures were:

1. `test_geometry_cell_splits_into_four_evidenced_columns`: recorded hypothesis only — lattice subdivision may receive incomplete cell-line ownership at the production fold/resolution boundary. WP0 must trace the actual ownership and evidence records.
2. `test_ee_and_ff_pass_every_check`: recorded hypothesis only — table verification may report a phantom/duplicate lattice condition for the FF/EE area. WP0 must compare print geometry, viewer fence, product cells, and emitted node inventory.
3. `test_dd_ink_holds_but_emit_split_convicted`: recorded hypothesis only — title/source-envelope ownership may cause the expected DD table lookup mismatch. WP0 must establish whether the defect is bbox selection, title routing, node emission, or verifier matching.
4. `test_report_counts_present`: recorded hypothesis only — verification may count an extra table node. WP0 must identify the producer and distinguish duplicate emission from expected title/header decomposition.

These are investigation hypotheses, not established causes. They directly inform Phase 2 acceptance and must be retested before implementation claims.

## Stage A — Evidence normalization design completion

Stage A corresponds to the architecture guidance flow from existing specialized detection paths into a common evidence-normalization boundary. In this Phase 2 document, Stage A is complete as a design when WP1 and WP2 specify the following without changing source behavior:

- Candidate identity and detector identity.
- Page-local geometry and original coordinate preservation.
- Explicit row/column boundary evidence.
- Physical cell observations and source line/span relationships.
- Drawing/ruling/frame references.
- Detector-local acceptance, rejection, proposal, degradation, and error states.
- Missing evidence, conflicts, competing candidates, and diagnostics.
- Deterministic serialization and no ownership transfer.

Stage A does not include logical row/column reconstruction, cross-path precedence, canonical emission, or conservation enforcement. Those belong to later stages and work packages.

### Stage A design exit criteria

The Stage A implementation gate must prove that every existing path can emit the normalized envelope while preserving its existing result:

1. Lattice remains strict-line and frame-aware.
2. Matrixed remains rule-verified and frame-scoped.
3. Inferred-grid remains the only slot inference implementation for its existing path.
4. Row-only remains a qualified one-column path with its current vetoes.
5. Alignment remains proposal-only until Stage B/C qualification.
6. Native merge facts are not fabricated.
7. Docling evidence is labeled as ingestion-specific.
8. No line or span moves during normalization.

WP1 and WP2 below are the implementation work packages for this Stage A design.

## Conceptual stage mapping

The architecture uses conceptual responsibilities rather than new pipeline stages:

| Stage | Responsibility | Existing participation |
| --- | --- | --- |
| A | Evidence normalization | `segment_page()` candidate inspection, `tables.py`, `table_builder.py`, `inferred_grid.py`, extraction capture, row-only grouping, native capture, and the Docling adapter. |
| B | Logical reconstruction | Existing lattice assignment, inferred-grid rebuild, matrixed cell grouping, and a shared reconstruction boundary that consumes normalized evidence. |
| C | Cross-path reconciliation | Existing lattice protection, frame ownership, matrixed-first/row-only-last ordering, native matching, and the proposed deterministic reconciliation contract. |
| D | Conservation and topology validation | `audit_ink()`, topology validation, disposition accounting, completeness, and the mandatory emission gate. |
| E | Canonical projection and verification | `emit.py`, `verify.py`, `table_verify.py`, and completeness/status propagation. |

These responsibilities may remain within existing functions/modules. No new pipeline stage is required solely to mirror the conceptual diagram.

## Work package sequence

### WP0 — Rebaseline and failure confirmation

**Files read or exercised:** focused table tests, `test_ledger.md`, current qualification reports, `segment.py`, `resolve.py`, `table_builder.py`, `tables.py`, `table_verify.py`.

**Work:** rerun the focused cluster and full suite without changing assertions or pins; capture exact failure output, environment, commit, duration, and warning state. Trace each failure to a function-level cause. Add no code in this package unless a diagnostic-only test is explicitly approved.

**Acceptance:** a current failure ledger distinguishes reproduced, changed, fixed, environment-dependent, and stale failures. No readiness claim is made.

### WP1 — Additive evidence contracts

**Primary files:** `document/models.py`, `document/table_topology.py`, `document/extraction/models.py`, `document/tables.py`, `document/table_builder.py`, `document/segment.py`.

**Work:** add structured boundary evidence, candidate IDs, detector identity, source line/span IDs, physical observation links, and deterministic missing/conflicting evidence records. Preserve existing observation summaries and serialization.

**Acceptance:** direct model tests prove backward-compatible serialization, stable ordering, source-reference validation, explicit unresolved behavior, immutable candidate snapshots, global ownership-scope identifiers, qualified physical-observation/logical-cell/coverage IDs, explicit-empty versus absence/unresolved coverage, the document-wide FlowAssignment cardinality matrix, candidate-preserving transition lineage, required-evidence outcome flags, and structural evidence/obligation records. Existing table tests remain unchanged and pass.

**Dependency:** WP0 current baseline. This package defines contracts only; it does not implement detector adapters or reconstruction.

### WP2 — Evidence adapters for existing paths

**Primary files:** `tables.py`, `table_builder.py`, `inferred_grid.py`, `segment.py`, extraction capture, parser2 Docling merger.

**Work:** expose each existing path’s evidence through the common contract without changing acceptance. Lattice exports rules/cells/source links; matrixed exports frame/rule/line ownership; inferred-grid exports row/column boundary evidence; row-only exports row evidence; alignment exports proposal-only evidence; native and Docling paths export provider-specific observations and limitations.

**Acceptance:** adapter tests show that accepted/rejected/proposed decisions remain identical to the pre-adapter behavior on existing fixtures. Rejected evidence remains available for diagnostics.

**Stage A exit evidence:** one normalized evidence record can be serialized for each lattice, matrixed, inferred-grid, row-only, alignment-proposal, native, and Docling observation, including at least one rejected/proposed and one unavailable-source case.

**Dependency:** WP1. The Docling adapter remains independently testable and is not yet shared reconstruction convergence.

### WP3 — Detector-independent logical reconstruction

**Primary files:** likely `table_topology.py` and existing reconstruction boundaries; a new module is not presumed necessary.

**Work:** implement row-band, column-boundary, cell occupancy, span, and source mapping reconstruction over common evidence. Reuse existing inferred-grid and lattice geometry helpers where their semantics match. Do not copy their heuristics into a new subsystem.

**Acceptance:** synthetic and source-backed tests prove deterministic reconstruction, explicit physical empty versus logical absence versus unresolved positions, wrapped-line ownership, bounded spans, executable provisional/reconciled/final ownership transitions with preserved candidate lineage, bidirectional table/scope-qualified physical/logical/coverage mappings, role-constrained structural support, exact missing-obligation geometry, document-wide flow cardinality, required-evidence gating, geometry edge behavior, and unresolved results when evidence is insufficient.

**Dependency:** qualified WP2 normalized evidence and WP8 guard definitions/interfaces. This package consumes existing lattice/inferred-grid outputs and must not reimplement their detector algorithms or bypass resource guards.

### WP4 — Cross-path reconciliation

**Primary files:** topology lifecycle in `segment.py`/`resolve.py`, candidate observation models, `table_topology.py`.

**Work:** reconcile candidate regions by source references and geometry, apply documented precedence, preserve competing candidates, and reject equal-evidence destructive choices. Native physical cells remain distinct from inferred logical merges.

**Acceptance:** detector-agreement, detector-disagreement, equal-confidence, partial-boundary, native-versus-reconstructed, incomplete-source, shared-boundary, and competing-ownership fixtures all produce stable reconciliation records and no silent folding. Final ownership is validated across the complete reconciliation group, candidate IDs order records only, and equal structural evidence remains unresolved.

**Dependency:** WP3 provisional topology output, WP1 identity/ownership contracts, and WP8 comparison-budget interfaces.

### WP5 — Enforce conservation before canonical success

**Primary files:** `table_builder.py`, `resolve.py`, `table_topology.py`, `emit.py`, `verify.py`, `completeness.py`.

**Work:** promote existing `snapshot_ink()`/`audit_ink()` and topology dispositions into a mandatory gate. Define normal success, degraded success, unresolved, and rejection. Ensure canonical emission cannot report a successful table when source ownership is dirty or a claimed cell lacks source evidence.

**Acceptance:** failure-injection tests prove dropped, duplicate, foreign, moved, overflow, unknown-physical, missing-coordinate, rejected-to-flow, physical-empty/absence conflict, table-plus-flow double emission, missing/duplicate flow links, and compatibility-mismatch cases cannot pass as successful tables. Outcome selection applies the truth table: contradictory flags, dirty conservation, and unsafe state reject; incomplete conservation or validation degrades; both successful outcomes require complete required evidence, verified source identity, clean validation, and agreeing shadow comparison; degraded tests assert only invariants established before the validation stop.

**Dependency:** WP3 reconstruction, WP4 reconciliation, and WP8 resource-limit enforcement. This package owns the acceptance gate, not detector selection.

### WP6 — Pipeline integration decision and migration

**Primary files:** `segment.py`, `detect.py`, `resolve.py`, `runner.py`, `emit.py`.

**Work:** first integrate evidence production without moving ownership. Then evaluate whether accepted logical reconstruction should move from segmentation to resolve. If moved, preserve matrixed-first and lattice-protected ownership by carrying immutable candidate evidence into resolve.

**Acceptance:** both runner paths produce equivalent topology, document-wide flow ledger, and conservation results for eligible tables; stage-boundary changes have before/after ownership traces and no source atom receives multiple document representations.

**Dependency:** WP4 reconciliation, WP5 conservation contracts, and WP8 production guards. Any move from segmentation to resolution is optional and requires evidence that current ownership precedence is preserved; integration cannot bypass a resource guard by using legacy fields.

### WP7 — Docling evidence adapter and later convergence decision

**Primary file:** `stages/parser2/docling_pymupdf_merger.py` plus common evidence adapter.

**Work:** first define and, after approval, qualify a Docling evidence adapter with explicit detector identity and source limitations. Decide convergence into shared reconstruction only after adapter evidence is stable; do not copy its borderless heuristic into the main pipeline.

**Acceptance:** existing Docling tests pass unchanged; a cross-path test proves that Docling output does not silently masquerade as PyMuPDF lattice evidence.

**Dependency:** WP1 identity/evidence contracts. Full convergence additionally depends on WP3–WP5.

### WP8 — Resource limits and degraded results

**Primary files:** topology/reconstruction boundary, extraction limits, `PageLayout` diagnostics.

**Work:** define and enforce budgets across candidate collection, boundary normalization, detector adapters, reconciliation, spatial comparison, reconstruction, topology validation, serialization, and canonical emission. The occupancy cap takes precedence over the row/column product: if `R*C > max_occupancy_cells`, do not allocate or truncate the matrix; return structured degraded/unresolved evidence. Retain excess inputs as bounded IDs/references and limit findings rather than silently discarding them. Use an active-interval comparison budget of 1,000,000 comparisons per candidate as the initial bounded guardrail, subject to WP0 corpus measurement.

**Acceptance:** limit-injection tests terminate deterministically, preserve available source evidence and bounded excess-input references, emit a reason code, and do not crash or claim success. Every Stage A–E entry point rejects or propagates a missing guard contract.

### WP9 — Qualification and source comparison

**Primary files:** tests and qualification reports only after implementation packages pass.

**Work:** execute the T01–T24 matrix, property-based tests, full corpus regression, performance tests, and source-to-canonical comparison. Keep historical reports immutable and add new evidence files rather than overwriting old scorecards.

**Acceptance:** all mandatory gates have current evidence; unresolved cases remain explicit; readiness remains `NOT READY` until the user approves release criteria.

## Package and file impact

| Package | Expected impact | Not authorized yet |
| --- | --- | --- |
| Extraction models/capture | Add structured table evidence links and preserve native status | Any provider behavior change |
| `tables.py` | Export evidence from existing lattice/proposal paths | New detection heuristic |
| `table_builder.py` | Export existing formation/rebuild/split evidence and enforce audits | Relaxed rule gates |
| `inferred_grid.py` | Expose existing boundary decisions | Second inference algorithm |
| `models.py` | Add typed references to topology/evidence where required | New canonical hierarchy |
| `table_topology.py` | Extend physical/logical/reconciliation/occupancy contracts | Duplicate topology module |
| `segment.py`/`resolve.py` | Integrate lifecycle and ownership gates | Symmetry-only refactor |
| `emit.py` | Project validated topology and retain compatibility checks | Emitting unresolved content as successful |
| `verify.py`/`completeness.py` | Propagate gate outcomes and dispositions | Report-only success |
| parser2 Docling merger | Adapter or explicit independent boundary | Duplicated borderless detector |
| Tests/fixtures | Add missing qualification and failure injection | Weakening existing assertions or pins |

## Migration strategy

1. Add models and serializers with no production decision changes.
2. Add observation adapters and compare adapter output with current objects.
3. Build topology in shadow mode and compare it with legacy grids.
4. Fail closed only for newly covered conservation violations, preserving unresolved output rather than dropping content.
5. Route emission through topology after compatibility projections agree on the existing corpus.
6. Remove legacy authority only after a reviewed migration gate proves it is redundant.

## Dependencies and sequencing

WP0 precedes all implementation. WP1 precedes WP2 and defines identity/serialization and the guard interface. WP2 precedes WP3. WP8 guard definitions and bounded-input interfaces are required before WP3, and WP8 enforcement must be qualified before WP4, WP5, or WP6 can process production evidence. WP3 precedes WP4. WP4 precedes WP5. WP5 and WP8 precede WP6; topology-authoritative emission cannot be integrated without both. WP7a (Docling adapter) depends on WP1 and WP8 and can proceed in parallel with WP2 only as a bounded adapter; WP7b (shared reconstruction convergence) depends on WP3–WP5 and WP8. WP9 is last and qualifies the integrated system, not isolated design contracts.

```mermaid
flowchart LR
    WP0[WP0 baseline] --> WP1[WP1 contracts]
    WP1 --> WP2[WP2 path adapters]
    WP2 --> WP3[WP3 reconstruction]
    WP1 --> WP8[WP8 resource contracts]
    WP8 --> WP3
    WP3 --> WP4[WP4 reconciliation]
    WP4 --> WP5[WP5 conservation gate]
    WP8 --> WP4
    WP8 --> WP5
    WP5 --> WP6[WP6 pipeline migration]
    WP8 --> WP6
    WP1 --> WP7A[WP7a Docling adapter]
    WP8 --> WP7A
    WP3 --> WP7B[WP7b Docling convergence decision]
    WP5 --> WP7B
    WP6 --> WP9[WP9 qualification]
    WP7A --> WP9
    WP7B --> WP9
    WP8 --> WP9
```

WP7a is evidence adaptation only; it is not shared reconstruction convergence. WP7b is optional convergence and cannot block the main pipeline’s Stage A–E contract unless its source limitations affect a shared canonical path.

## Acceptance criteria for Phase 2 design

- All existing detector paths and their acceptance gates are named.
- `TableTopology` is extended rather than duplicated.
- Source-to-physical-to-logical-to-canonical traceability is explicit.
- Conservation has an enforceable success/degraded/rejected contract.
- Reconciliation precedence and ambiguity behavior are deterministic.
- The separate Docling path has an explicit convergence boundary.
- T01–T24 have qualification coverage plans.
- The four stale failures have a retest and root-cause plan.
- No implementation begins before adversarial review and explicit approval.
