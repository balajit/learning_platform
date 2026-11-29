# Phase 2 Table Reconstruction Open Decisions

## Status

These decisions require adversarial review before implementation. Recommendations below are proposals, not accepted implementation changes.

## Stage A design decision

Stage A is defined as evidence normalization, not logical reconstruction. Its output is a deterministic, source-linked observation envelope for every existing detector/provider path. Stage A must not move lines, accept new table candidates, infer logical spans, or change current detector gates.

The recommended Stage A boundary is:

```text
specialized detector/provider result
    → normalized candidate evidence
    → Stage B detector-independent logical reconstruction
```

Stage A approval therefore authorizes only the evidence contract and adapter design. It does not authorize borderless-table promotion, topology-authoritative emission, or stage-boundary refactoring.

**Approval needed:** Confirm this narrow Stage A boundary before any implementation begins.

## OD1 — Exact evidence model placement

**Question:** Should structured boundary and candidate evidence live directly in `models.py`/`TableCandidateObservation`, in `table_topology.py`, or in a small focused evidence module?

**Alternatives:**

- Add all records to existing models and topology modules.
- Add `table_evidence.py` for immutable evidence records while keeping topology in `table_topology.py`.
- Create separate evidence and reconciliation packages.

**Recommendation:** Use a small `table_evidence.py` only if existing model boundaries become cyclic or unwieldy. Keep public candidate summaries in `models.py`, physical/logical topology in `table_topology.py`, and avoid three new modules by default.

**Approval needed:** Confirm whether a focused internal evidence module is acceptable if it avoids duplication.

## OD2 — Occupancy vocabulary compatibility

**Question:** Should the proposed `POPULATED`, `EMPTY`, `SPANNED`, and `UNRESOLVED` states replace `CellState`, or coexist?

**Trade-off:** Replacement is conceptually simpler but risks persisted-schema and native-state compatibility. Coexistence preserves distinctions such as `MISSING_GEOMETRY`, `EXTRACTION_FAILED`, and `PHYSICAL_EMPTY` but requires explicit mapping.

**Recommendation:** Coexist. Add logical occupancy while retaining `CellState` for physical/extraction outcomes. Make the mapping deterministic and serialized.

**Approval needed:** Confirm coexistence as the migration contract.

## OD3 — Topology authority migration

**Question:** When should `Block.table_cells` and `MatrixedGroup.cells` stop being logical authorities?

**Alternatives:** Immediate replacement, shadow comparison, or staged projection.

**Recommendation:** Shadow comparison first, then topology-authoritative emission after compatibility and topology agree on the existing corpus. Dirty disagreement must degrade or reject rather than silently choose the legacy grid.

**Approval needed:** Approve staged migration and fail-closed disagreement behavior.

## OD4 — Detection versus resolution boundary

**Question:** Should accepted matrixed and row-only groups move out of `segment_page()`?

**Recommendation:** Do not move them solely for architectural symmetry. First add common evidence at current boundaries. Move ownership decisions only if the shadow topology proves equivalent behavior and the existing matrixed-first/lattice-protected precedence can be carried intact.

**Approval needed:** Confirm that stage-boundary movement requires evidence of necessity, not design preference.

## OD5 — Conservation outcome semantics

**Question:** Can a table with unresolved cells still emit a canonical table?

**Recommendation:** Yes, only as explicitly degraded/unresolved output with source evidence and findings. Dirty ownership, duplicate claims, dropped content, invalid mappings, and compatibility disagreement must prohibit normal successful emission.

**Approval needed:** Confirm the distinction between degraded visibility and successful canonical status.

## OD6 — Borderless table promotion

**Question:** When may alignment proposals become accepted tables in the main pipeline?

**Recommendation:** Only when both row and column structure have independent evidence, the candidate passes false-positive guards, every claimed source element has one owner, and reconciliation has no unresolved dimension conflict. Text alignment alone must not weaken matrixed rule requirements.

**Approval needed:** Confirm these promotion gates and the required aligned-prose/bullet negative tests.

## OD7 — Docling convergence

**Question:** Should the Docling borderless recovery converge immediately with the main topology path?

**Alternatives:** Leave independent, emit common evidence through an adapter, or fully migrate it to shared reconstruction.

**Recommendation:** Adapter first. Preserve Docling’s existing behavior and tests, label its detector identity and limitations, and consume common reconstruction only when stable source references and geometry are available.

**Approval needed:** Confirm adapter-first convergence.

## OD8 — Native merge authority

**Question:** How should native provider merge facts be handled when absent or contradictory?

**Recommendation:** Accept only explicit native merge origins as native authority. Geometry-derived spans remain inferred with merge provenance. Contradictions remain unresolved and are not converted into native claims.

**Approval needed:** Confirm no compatibility span may be promoted to native authority.

## OD9 — Cross-page continuation

**Question:** Should Phase 2 implement table continuation across pages?

**Recommendation:** Design evidence hooks and explicit unsupported/degraded output, but defer successful continuation until a source fixture and ownership contract exist. Do not infer continuation from repeated headers alone.

**Approval needed:** Confirm deferral versus full Phase 2 scope.

## OD10 — Nested tables

**Question:** Should topology support nested table hierarchy now?

**Recommendation:** Preserve ambiguity and source evidence first. Do not add a second hierarchy or nested canonical contract until a real fixture demonstrates the required semantics.

**Approval needed:** Confirm explicit degraded handling for nested cases in this phase.

## OD11 — Rotated and scanned tables

**Question:** Are normalized rotation and OCR-assisted table structure mandatory Phase 2 capabilities?

**Recommendation:** Require capture-level coordinate preservation and explicit unsupported/degraded outcomes now; qualify successful rotated/OCR table reconstruction only with dedicated fixtures and providers.

**Approval needed:** Confirm this bounded scope.

## OD12 — Resource-limit values

**Question:** What initial budgets should implementation enforce?

**Proposed starting values:** 64 candidates per page, 2,000 logical rows, 256 logical columns, 100,000 occupancy cells, 32 reconstruction iterations, 32 subdivision iterations per cell, and bounded spatial comparisons proportional to source evidence.

**Trade-off:** Tight limits protect production but may degrade unusually dense tables; loose limits risk quadratic behavior.

**Approval needed:** Approve, adjust, or defer these proposed budgets before implementation.

## OD13 — Current failure checkpoint

**Question:** Should implementation begin before rerunning the stale four-failure focused checkpoint?

**Recommendation:** No. WP0 must rerun the focused cluster and full suite first. The recorded causes are architecture inputs, not current test evidence.

**Approval needed:** Confirm WP0 as a hard implementation gate.

## Recommended approval set

Before implementation, approve OD2, OD3, OD4, OD5, OD6, OD7, OD8, OD9, OD10, OD11, OD12, and OD13. OD1 can remain an implementation-time boundary decision if no new module is needed; if a new module is proposed, return for approval before adding it.

## Explicit unresolved assumptions

- The current full suite may have changed since the recorded 27-failure result; no current rerun was performed during design.
- The exact shape of source-line IDs must align with immutable extraction references and existing span provenance.
- The separate Docling path may not expose enough stable evidence for complete convergence.
- Successful qualification of rotated, nested, cross-page, shaded, and scanned tables requires source fixtures not yet identified in the Phase 1 corpus.
