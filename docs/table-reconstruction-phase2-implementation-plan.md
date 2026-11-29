# Phase 2 Table Reconstruction Implementation Plan

## Status

This is a proposed implementation sequence. It is not authorization to begin source changes. The current phase ends with adversarial review and explicit approval of the open decisions.

## Baseline and known checkpoint

The Phase 1 inventory recorded a focused table checkpoint of 56 passed, 4 failed, and 7 warnings. That result is stale and was not rerun during Phase 2 design. It must not be presented as current evidence.

The four recorded failures were:

1. `test_geometry_cell_splits_into_four_evidenced_columns`: lattice subdivision receives insufficient cell-line ownership at the production fold/resolution boundary, so expected evidenced subcells are absent.
2. `test_ee_and_ff_pass_every_check`: table verification reports a phantom/duplicate lattice condition for the FF/EE area.
3. `test_dd_ink_holds_but_emit_split_convicted`: the expected DD table is not found at the source title-envelope coordinates, indicating unresolved title/source-envelope ownership.
4. `test_report_counts_present`: table verification reports an extra table node/count disagreement.

The first is a reconstruction/ownership issue. The remaining three are verification/counting and source-envelope reconciliation issues. They directly inform Phase 2 acceptance and must be retested before implementation claims.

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

## Work package sequence

### WP0 — Rebaseline and failure confirmation

**Files read or exercised:** focused table tests, `test_ledger.md`, current qualification reports, `segment.py`, `resolve.py`, `table_builder.py`, `tables.py`, `table_verify.py`.

**Work:** rerun the focused cluster and full suite without changing assertions or pins; capture exact failure output, environment, commit, duration, and warning state. Trace each failure to a function-level cause. Add no code in this package unless a diagnostic-only test is explicitly approved.

**Acceptance:** a current failure ledger distinguishes reproduced, changed, fixed, environment-dependent, and stale failures. No readiness claim is made.

### WP1 — Additive evidence contracts

**Primary files:** `document/models.py`, `document/table_topology.py`, `document/extraction/models.py`, `document/tables.py`, `document/table_builder.py`, `document/segment.py`.

**Work:** add structured boundary evidence, candidate IDs, detector identity, source line/span IDs, physical observation links, and deterministic missing/conflicting evidence records. Preserve existing observation summaries and serialization.

**Acceptance:** direct model tests prove backward-compatible serialization, stable ordering, source-reference validation, and explicit unresolved behavior. Existing table tests remain unchanged and pass.

### WP2 — Evidence adapters for existing paths

**Primary files:** `tables.py`, `table_builder.py`, `inferred_grid.py`, `segment.py`, extraction capture, parser2 Docling merger.

**Work:** expose each existing path’s evidence through the common contract without changing acceptance. Lattice exports rules/cells/source links; matrixed exports frame/rule/line ownership; inferred-grid exports row/column boundary evidence; row-only exports row evidence; alignment exports proposal-only evidence; native and Docling paths export provider-specific observations and limitations.

**Acceptance:** adapter tests show that accepted/rejected/proposed decisions remain identical to the pre-adapter behavior on existing fixtures. Rejected evidence remains available for diagnostics.

**Stage A exit evidence:** one normalized evidence record can be serialized for each lattice, matrixed, inferred-grid, row-only, alignment-proposal, native, and Docling observation, including at least one rejected/proposed and one unavailable-source case.

### WP3 — Detector-independent logical reconstruction

**Primary files:** likely `table_topology.py` and existing reconstruction boundaries; a new module is not presumed necessary.

**Work:** implement row-band, column-boundary, cell occupancy, span, and source mapping reconstruction over common evidence. Reuse existing inferred-grid and lattice geometry helpers where their semantics match. Do not copy their heuristics into a new subsystem.

**Acceptance:** synthetic and source-backed tests prove deterministic reconstruction, explicit empty versus spanned positions, wrapped-line ownership, bounded spans, and unresolved results when evidence is insufficient.

### WP4 — Cross-path reconciliation

**Primary files:** topology lifecycle in `segment.py`/`resolve.py`, candidate observation models, `table_topology.py`.

**Work:** reconcile candidate regions by source references and geometry, apply documented precedence, preserve competing candidates, and reject equal-evidence destructive choices. Native physical cells remain distinct from inferred logical merges.

**Acceptance:** detector-agreement, detector-disagreement, equal-confidence, partial-boundary, native-versus-reconstructed, and incomplete-source fixtures all produce stable reconciliation records and no silent folding.

### WP5 — Enforce conservation before canonical success

**Primary files:** `table_builder.py`, `resolve.py`, `table_topology.py`, `emit.py`, `verify.py`, `completeness.py`.

**Work:** promote existing `snapshot_ink()`/`audit_ink()` and topology dispositions into a mandatory gate. Define normal success, degraded success, unresolved, and rejection. Ensure canonical emission cannot report a successful table when source ownership is dirty or a claimed cell lacks source evidence.

**Acceptance:** failure-injection tests prove dropped, duplicate, foreign, moved, overflow, unknown-physical, missing-coordinate, and compatibility-mismatch cases cannot pass as successful tables.

### WP6 — Pipeline integration decision and migration

**Primary files:** `segment.py`, `detect.py`, `resolve.py`, `runner.py`, `emit.py`.

**Work:** first integrate evidence production without moving ownership. Then evaluate whether accepted logical reconstruction should move from segmentation to resolve. If moved, preserve matrixed-first and lattice-protected ownership by carrying immutable candidate evidence into resolve.

**Acceptance:** both runner paths produce equivalent topology and conservation results for eligible tables; stage-boundary changes have before/after ownership traces.

### WP7 — Docling convergence boundary

**Primary file:** `stages/parser2/docling_pymupdf_merger.py` plus common evidence adapter.

**Work:** decide whether Docling fallback emits common evidence or remains ingestion-specific. Preferred first step is an adapter with explicit detector identity and source limitations. Do not copy its borderless heuristic into the main pipeline.

**Acceptance:** existing Docling tests pass unchanged; a cross-path test proves that Docling output does not silently masquerade as PyMuPDF lattice evidence.

### WP8 — Resource limits and degraded results

**Primary files:** topology/reconstruction boundary, extraction limits, `PageLayout` diagnostics.

**Work:** enforce candidate, row, column, cell, comparison, and iteration budgets. Return structured degraded/unresolved evidence when limits are exceeded; never silently truncate.

**Acceptance:** limit-injection tests terminate deterministically, preserve available source evidence, emit a reason code, and do not crash or claim success.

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

WP0 precedes all implementation. WP1 precedes WP2–WP5. WP2 and the Docling boundary can proceed independently after WP1. WP3 precedes WP4. WP5 must precede topology-authoritative emission. WP6 depends on WP4 and WP5. WP8 can begin after the common contract exists. WP9 is last.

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
